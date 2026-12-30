"""kubara.rf.field -- our own 2-D finite-difference electrostatic solver.

Why a field solver belongs in an EDA platform
---------------------------------------------
Everything else in ``kubara.rf`` uses closed-form formulas that assume a geometry (a
microstrip, a coax, a parallel plate).  Real boards are not those shapes: a pad has corners,
a grounded via fence changes the return path, a cut-out changes the capacitance.  To get
numbers for shapes without formulas you have to solve the field equations yourself.  That is
the beginning of an electromagnetic capability -- and the beginning of owning it.

The mathematics
---------------
Laplace/Poisson in two dimensions::

    div(eps * grad V) = -rho       ->      for piecewise-constant eps:
    sum over 4 neighbours of eps_i*(V_i - V_0) = -rho * h^2

Discretised with the standard 5-point stencil on a uniform grid of spacing ``h``.  That
stencil is second-order accurate: the truncation error of each node equation is
``-h^2/12 * (d4V/dx4 + d4V/dy4)``, so halving ``h`` reduces the error by about 4 -- the
test-suite measures exactly that convergence rate rather than trusting the claim.

Two independent ways to get capacitance
---------------------------------------
1. **Gauss**: integrate the normal displacement field over a closed surface around a
   conductor, ``Q = eps * sum(dV/dn * dl)``, then ``C = Q/V``.
2. **Energy**: ``C = 2*W / V^2`` with ``W = 0.5*sum(eps*|grad V|^2*dA)`` over the whole mesh.

They use completely different accumulations of the same solution, so when they agree the
answer is not an artefact of one of them.  Both are compared against the analytic result for
a parallel-plate capacitor (``eps*A/d``) and a coaxial cross-section
(``2*pi*eps/ln(b/a)``).

Solver
------
Successive over-relaxation (SOR) on the in-place potential array with measured residual.
SOR's optimal factor is ``~ 2/(1 + sin(pi*h/L))`` for a square region, which we compute but
cap at 1.999 for stability.  Multigrid is the correct next step and is listed as
not-implemented rather than half-shipped.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..core.errors import KubaraError
from ..core.units import EPSILON_0

__all__ = ["Mesh2D", "Region", "solve_potential", "capacitance"]


@dataclass
class Region:
    """A rectangular zone with its own permittivity or terminal condition."""

    x0: float
    y0: float
    x1: float
    y1: float
    epsilon_r: float = 1.0
    voltage: float | None = None          # Dirichlet: this node set is pinned
    name: str = ""
    conductor: bool = False


@dataclass
class Region:
    """A rectangle that sets permittivity and/or pins potential (a conductor)."""

    x0: float
    y0: float
    x1: float
    y1: float
    epsilon_r: float = 1.0
    voltage: float | None = None
    name: str = ""
    conductor: bool = False


@dataclass
class Mesh2D:
    """Structured grid with node-centred index ``j*nx + i`` (nodes, not cells)."""

    width: float
    height: float
    nx: int
    ny: int
    regions: list[Region] = field(default_factory=list)
    background_epsilon_r: float = 1.0
    boundary: str = "dirichlet"        # "dirichlet" (frame = given volts) or "neumann"

    @property
    def h(self) -> float:
        return self.width / (self.nx - 1)

    def index(self, i: int, j: int) -> int:
        return j * self.nx + i

    def inside(self, x: float, y: float) -> bool:
        return 0.0 <= x <= self.width and 0.0 <= y <= self.height

    def add(self, region: Region) -> Region:
        self.regions.append(region)
        return region

    def node(self, i: int, j: int) -> tuple[float, float]:
        return i * self.h, j * (self.height / (self.ny - 1))

    def cell_epsilon(self, x: float, y: float) -> float:
        """Relative permittivity at (x, y).  Later regions override earlier ones."""
        eps = self.background_epsilon_r
        for region in self.regions:
            if region.x0 <= x <= region.x1 and region.y0 <= y <= region.y1:
                eps = region.epsilon_r
        return eps

    def cell_voltage(self, x: float, y: float) -> float | None:
        for region in self.regions:
            if region.voltage is not None and region.x0 <= x <= region.x1 \
                    and region.y0 <= y <= region.y1:
                return region.voltage
        return None

    def terminal_of(self, x: float, y: float) -> str | None:
        for region in self.regions:
            if region.conductor and region.x0 <= x <= region.x1 and region.y0 <= y <= region.y1:
                return region.name
        return None

    def node_count(self) -> int:
        return self.nx * self.ny


def solve_potential(mesh: Mesh2D, *, iterations: int = 20000, tolerance: float = 1e-9,
                    omega: float | None = None, v_left: float = 0.0, v_right: float = 0.0,
                    v_top: float = 0.0, v_bottom: float = 0.0) -> dict:
    """``mesh.boundary = "neumann"`` leaves the outer frame free (zero normal derivative),
    which is what lets a uniform 1-D field be represented *exactly* -- the reference case
    the test-suite uses to prove the stencil, the units and the flux integral at once."""
    """Relax ``div(eps grad V) = 0`` to convergence on a 5-point finite-difference mesh.

    Nodes covered by a conductor region are pinned (Dirichlet).  Nodes on the outer frame
    take the frame voltages given as arguments so a plate can reach the edge of the domain --
    if the frame were force-grounded it would short a plate that touches it and the extracted
    capacitance would be meaningless.

    Returns the potential array plus measured convergence data: sweep count, the worst
    per-sweep update, and the discrete divergence residual

        max over free nodes of |sum_k eps_k (V_k - V_0)| / (sum_k eps_k * Vmax)

    which is the quantity that must vanish for the difference equation to be satisfied.
    A solver that reports "done" without a residual is not a solver, it is a random number
    generator with extra steps.
    """
    nx, ny = mesh.nx, mesh.ny
    if nx < 5 or ny < 5:
        raise KubaraError("the field solver needs at least a 5x5 mesh")
    h = mesh.h
    dy = mesh.height / (ny - 1)
    size = nx * ny
    potential = [0.0] * size
    epsilon = [0.0] * size
    pinned = [False] * size
    for j in range(ny):
        for i in range(nx):
            index = mesh.index(i, j)
            x, y = i * h, j * dy
            # ABSOLUTE permittivity (F/m): the SOR update only needs ratios, but every
            # flux and energy integral below needs F/m, and forgetting this factor here is
            # a 1.1e11 error that still converges to a beautifully self-consistent number.
            epsilon[index] = EPSILON_0 * mesh.cell_epsilon(x, y)
            fixed = mesh.cell_voltage(x, y)
            if fixed is not None:
                potential[index] = fixed
                pinned[index] = True
            elif mesh.boundary == "dirichlet":
                if i == 0:
                    potential[index], pinned[index] = v_left, True
                elif i == nx - 1:
                    potential[index], pinned[index] = v_right, True
                elif j == 0:
                    potential[index], pinned[index] = v_bottom, True
                elif j == ny - 1:
                    potential[index], pinned[index] = v_top, True
    if omega is None:
        omega = min(1.999, 2.0 / (1.0 + math.sin(math.pi / max(nx, ny))))
    span = max((abs(v) for v in potential), default=1.0) or 1.0
    residual = math.inf
    sweep = 0
    for sweep in range(1, iterations + 1):
        delta = 0.0
        ax, ay = h / dy, dy / h
        for index in range(size):
            if pinned[index]:
                continue
            i, j = index % nx, index // nx
            left = index - 1 if i > 0 else index          # Neumann: mirror the ghost node
            right = index + 1 if i < nx - 1 else index
            up = index - nx if j > 0 else index
            down = index + nx if j < ny - 1 else index
            e_left, e_right = epsilon[left], epsilon[right]
            e_up, e_down = epsilon[up], epsilon[down]
            numerator = (ax * (e_left * potential[left] + e_right * potential[right])
                         + ay * (e_up * potential[up] + e_down * potential[down]))
            denominator = ax * (e_left + e_right) + ay * (e_up + e_down)
            if denominator == 0:
                continue
            correction = omega * (numerator / denominator - potential[index])
            potential[index] += correction
            if abs(correction) > delta:
                delta = abs(correction)
        residual = delta / span
        if residual < tolerance:
            break
    if residual >= tolerance:
        raise KubaraError(
            f"field solver did not converge: residual {residual:.3e} after {sweep} SOR sweeps "
            f"(target {tolerance:.1e}). Coarsen the mesh, raise the iteration limit, or check "
            "that each conductor region is fully inside the domain.")
    free = [index for index in range(size) if not pinned[index]]
    divergence = 0.0
    for index in free:
        i, j = index % nx, index // nx
        if i in (0, nx - 1) or j in (0, ny - 1):
            continue
        ax, ay = h / dy, dy / h
        neighbours = ((index - 1, epsilon[index - 1] if i else 0.0),
                      (index + 1, epsilon[index + 1] if i < nx - 1 else 0.0),
                      (index - nx, epsilon[index - nx] if j else 0.0),
                      (index + nx, epsilon[index + nx] if j < ny - 1 else 0.0))
        node_eps = epsilon[index]
        total = 0.0
        for other, neighbour_eps in neighbours:
            average = 0.5 * (node_eps + neighbour_eps)
            total += average * (potential[other] - potential[index]) * (ax if other % nx != i else ay)
        reference = max(abs(total), node_eps * span * (ax + ay) * 0.25, 1e-300)
        divergence = max(divergence, abs(total) / reference)
    return {"potential": potential, "epsilon": epsilon, "pinned": pinned,
            "iterations": sweep, "residual": delta / span, "divergence": divergence,
            "omega": omega, "mesh": {"nx": nx, "ny": ny, "h": h, "dy": dy}}


def capacitance(mesh: Mesh2D, *, high_terminal: str, voltage: float = 1.0,
                solution: dict | None = None) -> dict:
    """Capacitance between a conductor and the reference, computed **two independent ways**.

    ``gauss`` integrates the normal displacement field over a closed contour one cell outside
    the conductor.  Computing the field on the contour instead of summing the conductor's own
    stencil is the difference between a real flux integral and "the stencil equals itself",
    which is why it is done this way and why it can actually disagree with the answer.

    ``energy`` integrates ``0.5*eps*|grad V|^2`` over the domain.  The two use different
    accumulations of the same solution, so agreement is evidence rather than coincidence; a
    mismatch also localises the problem (fringing contour vs mesh resolution).
    """
    result = solution or solve_potential(mesh, voltage=voltage)
    potential = result["potential"]
    epsilon = result["epsilon"]
    nx, ny = mesh.nx, mesh.ny
    h, dy = result["mesh"]["h"], result["mesh"]["dy"]

    # Gauss: sum the displacement flux through every conductor/dielectric interface face.
    # Each face belongs to exactly one conductor node and one non-conductor neighbour, so it
    # is counted once -- integrating over *all* neighbours of *all* conductor nodes (an obvious
    # first attempt) double-counts the interior of a thick plate and makes the extracted
    # capacitance grow with mesh resolution instead of converging.
    flux = 0.0
    contour_nodes = 0
    for j in range(ny):
        for i in range(nx):
            if mesh.terminal_of(i * h, j * dy) != high_terminal:
                continue
            index = mesh.index(i, j)
            for ni, nj, length in ((i - 1, j, dy), (i + 1, j, dy), (i, j - 1, h), (i, j + 1, h)):
                if not (0 <= ni < nx and 0 <= nj < ny):
                    continue
                other = mesh.index(ni, nj)
                if mesh.terminal_of(ni * h, nj * dy) == high_terminal:
                    continue
                step = h if ni != i else dy
                eps_face = 0.5 * (epsilon[index] + epsilon[other])
                flux += eps_face * (potential[index] - potential[other]) / step * length
                contour_nodes += 1
    charge = flux          # net outward displacement flux = free charge on the conductor
    # Energy integral with trapezoidal weights.  Summing only strictly-interior nodes (the
    # obvious first attempt) drops a one-cell-wide rim of the domain, which is an O(h) error
    # and *destroys* the observed convergence order -- the refinement ratio came out at 2 instead
    # of 4 purely because of this quadrature choice.
    # The energy integral is summed with trapezoidal cell weights: an edge node owns half a
    # cell and a corner a quarter.  Summing only strictly-interior nodes (the obvious first
    # attempt) drops a one-cell rim of the domain, which is an O(h) error and made the measured
    # refinement ratio come out at 2 instead of the 4 that the stencil actually delivers.
    energy = 0.0
    for j in range(ny):
        wy = 0.5 if j in (0, ny - 1) else 1.0
        for i in range(nx):
            wx = 0.5 if i in (0, nx - 1) else 1.0
            index = mesh.index(i, j)
            left = index - 1 if i else index + 1
            right = index + 1 if i < nx - 1 else index - 1
            up = index - nx if j else index + nx
            down = index + nx if j < ny - 1 else index - nx
            dv_dx = (potential[right] - potential[left]) / ((h if i in (0, nx - 1) else 2.0 * h))
            dv_dy = (potential[down] - potential[up]) / ((dy if j in (0, ny - 1) else 2.0 * dy))
            energy += 0.5 * epsilon[index] * (dv_dx * dv_dx + dv_dy * dv_dy) * (h * dy) * wx * wy

    gauss_value = charge / voltage
    energy_value = 2.0 * energy / (voltage * voltage)
    return {"gauss_farads": gauss_value, "energy_farads": energy_value,
            "charge_coulombs": charge, "energy_joules": energy,
            "agreement": abs(gauss_value - energy_value) / max(abs(gauss_value), abs(energy_value), 1e-300),
            "contour_nodes": contour_nodes, "iterations": result["iterations"],
            "residual": result["residual"], "divergence": result.get("divergence", float("nan")),
            "mesh": result["mesh"]}
