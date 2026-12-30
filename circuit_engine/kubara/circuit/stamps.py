"""kubara.circuit.stamps -- the stamping primitives every device is built from.

Modified Nodal Analysis asks one question of a device: *for each terminal, what
current flows from the node into the device, and how does it change with each node
voltage?*  Near an operating point ``x0`` that answer is affine,

    i_k(v) = i_k(x0) + sum_j g_kj * (v_j - x0_j)

and the whole job of this module is to write ``g_kj`` into the Jacobian and the
constant ``i_k(x0) - sum_j g_kj * x0_j`` into the right-hand side with the correct
sign.

Sign convention used everywhere in Kubara
-----------------------------------------
Positive terminal current means **current flows from the node into the device
terminal**.  Kirchhoff's current law is then ``sum(terminal currents) = 0`` per node,
which is what :meth:`PreparedCircuit.kcl_residual` verifies independently of the
matrix.  Get this convention wrong in one place and every power figure in the
project is wrong, so it is stated once, here, and tested directly.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

__all__ = ["Stamp", "BranchLinearisation", "newton_branch", "stamp_terminals",
           "stamp_capacitance", "exp_clamped"]


@dataclass
class Stamp:
    """Accumulator of ``(row, col, value)`` matrix entries and rhs contributions."""

    entries: dict[tuple[int, int], complex] = field(default_factory=dict)
    rhs: dict[int, complex] = field(default_factory=dict)

    def clear(self) -> None:
        self.entries.clear()
        self.rhs.clear()

    def add(self, row: int, col: int, value: complex) -> None:
        if row <= 0 or col <= 0 or value == 0:
            return
        key = (row, col)
        self.entries[key] = self.entries.get(key, 0) + value

    def source(self, row: int, value: complex) -> None:
        if row <= 0 or value == 0:
            return
        self.rhs[row] = self.rhs.get(row, 0) + value

    def apply(self, system) -> None:
        for (r, c), v in self.entries.items():
            system.add(r, c, v)
        for r, v in self.rhs.items():
            system.add_rhs(r, v)


@dataclass
class BranchLinearisation:
    """Two-terminal companion: ``i = g * (vp - vn) + offset``, current leaving ``p``."""

    p: int
    n: int
    g: complex
    offset: complex

    def stamp_via(self, system) -> None:
        """Write this companion straight into an MNASystem."""
        p, n, g, c = self.p, self.n, self.g, self.offset
        if g:
            system.add(p, p, g)
            system.add(n, n, g)
            system.add(p, n, -g)
            system.add(n, p, -g)
        if c:
            system.add_rhs(p, -c)
            system.add_rhs(n, c)

    def stamp(self, out: Stamp) -> None:
        p, n, g, c = self.p, self.n, self.g, self.offset
        if g:
            out.add(p, p, g)
            out.add(n, n, g)
            out.add(p, n, -g)
            out.add(n, p, -g)
        if c:
            out.source(p, -c)
            out.source(n, c)


def newton_branch(current: float, conductance: float, voltage: float) -> BranchLinearisation:
    """Companion form of ``i(v)`` at ``v0``: ``offset = i(v0) - g*v0``.

    Keeping ``offset`` derived this way makes the linear system's residual *equal*
    the device equation's residual, which is what allows the DC loop to report an
    honest convergence measure rather than a step size.
    """
    return BranchLinearisation(0, 0, conductance, current - conductance * voltage)


def stamp_terminals(system, x: list, terminals) -> None:
    """Stamp terminal currents from their Newton linearisation.

    ``terminals`` is a sequence of ``(node, current, derivatives)`` where
    ``current`` is the node-into-device current at ``x`` and ``derivatives`` maps a
    node index to ``d(current)/d(node voltage)`` at ``x``.

    Every nonlinear device in the analog engine goes through this function, so a
    single review covers the sign discipline of diodes, BJTs, MOSFETs and switches
    together -- and a single test (``test_stamp_terminals_balance``) proves
    ``sum(i) == 0`` for a device whose terminal currents are conservative.
    """
    # A dict keyed by node can silently lose entries when two terminals of one device are
    # wired to the same net -- exactly the diode-connected transistor case (collector tied to
    # base), and body-tied-to-source MOSFETs.  Accumulating per node instead of assigning is
    # therefore load-bearing, not stylistic.
    merged: dict[int, dict[int, complex]] = {}
    constants: dict[int, complex] = {}
    for node, current, derivatives in terminals:
        if not node:
            continue                      # ground: no row, and its current needs no equation
        bucket = merged.setdefault(node, {})
        constant = current
        pairs = derivatives.items() if isinstance(derivatives, dict) else derivatives
        for other, slope in pairs:
            if not slope:
                continue
            bucket[other] = bucket.get(other, 0) + slope
            if other:
                constant -= slope * x[other - 1]
        constants[node] = constants.get(node, 0) + constant
    for node, bucket in merged.items():
        for other, slope in bucket.items():
            system.add(node, other, slope)
    for node, constant in constants.items():
        system.add_rhs(node, -constant)


def stamp_capacitance(system, terminals, omega: float) -> None:
    """Add the small-signal charge companion ``i_k = j*omega * sum_j C_kj v_j``.

    ``terminals`` is a sequence of ``(node, derivatives)`` where ``derivatives`` is a
    sequence (or dict) of ``(other_node, dQ_k/dV_other)`` -- the *charge* Jacobian evaluated
    at the bias point, which **is** the capacitance matrix.  AC analysis must use the same
    ``dQ/dV`` that the transient companion uses; if the two were separately hand-written, a
    Bode plot and a switching waveform could disagree while each looked right alone.

    Because the charges sum to zero at every operating point, every *column* of ``C`` sums to
    zero, and the stamp conserves current by construction -- no extra term is needed to close
    KCL at the device.  Ground rows and columns are skipped by ``system.add``, so a capacitor
    leg hanging off the reference simply does not appear.
    """
    for node, derivatives in terminals:
        if not node:
            continue
        pairs = derivatives.items() if isinstance(derivatives, dict) else derivatives
        for other, slope in pairs:
            if other and slope:
                system.add(node, other, 1j * omega * slope)


def exp_clamped(x: float, limit: float = 40.0) -> tuple[float, float]:
    """``exp(x)`` continued along its tangent above ``limit``.

    Returns ``(value, derivative)``.  Below ``-limit`` both go to zero, matching a
    reverse-biased junction.  This is what prevents an exponential device model from
    producing ``inf``/``nan`` inside a Newton step, which is the single most common
    reason hand-written simulators fail to converge.
    """
    if x > limit:
        e = math.exp(limit)
        return e * (1.0 + (x - limit)), e
    if x < -limit:
        return 0.0, 0.0
    value = math.exp(x)
    return value, value
