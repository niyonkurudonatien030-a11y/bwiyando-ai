"""kubara.circuit.devices -- MNA primitives, built from the definitions.

Every element contributes to the system assembled by
:class:`kubara.circuit.mna.MNASystem`:

    A x = b      x = [node voltage 1 .. node voltage n, extra unknowns ...]

Conventions, applied identically everywhere in the engine
---------------------------------------------------------
* Nodes are ``1..n``; index ``0`` is ground and is never stamped.
* An element's *extra unknown* (the current through a voltage source, an
  inductor, ...) lives at an absolute 1-based row returned by
  ``system.reserve()``.
* ``i_v`` for a voltage source is the current flowing from the minus terminal,
  through the source, out of the plus terminal -- the current the source
  **delivers into the network**.  With that sign, delivered power is ``v * i_v``,
  which is what makes the energy-balance check in :mod:`kubara.verify` a real
  check rather than a tautology.
* A current source ``Ixxx n+ n- I`` injects ``+I`` into ``n+`` and removes it from
  ``n-`` (SPICE semantics).
* Two-terminal nonlinear/dynamic devices are stamped in Newton/companion form via
  :func:`stamp_branch`.  Writing that once means diodes, BJT junctions, MOSFET
  channels, capacitors and switches all get identical, testable treatment.

Branch stamping derivation
--------------------------
KCL at node ``p`` for a device whose current ``i`` leaves ``p``:

    sum(other leaving currents) + i = 0,   i = g*v + c,   v = vp - vn

    =>  A[p,p] += g ; A[p,n] -= g ; b[p] -= c
        A[n,n] += g ; A[n,p] -= g ; b[n] += c

For a nonlinear ``i(v)`` linearised at the current iterate ``v0`` the constant is
``c = i(v0) - g*v0``, so the stamped residual is zero exactly at the solution and
Newton's method converges quadratically.  :func:`newton_branch` computes ``c``.
"""
from __future__ import annotations

import math

from ..core.errors import TopologyError
from .stamps import BranchLinearisation, Stamp, stamp_terminals

__all__ = [
    "Element", "stamp_branch", "newton_branch",
    "Resistor", "Capacitor", "Inductor", "coupled_inductors",
    "VoltageSource", "CurrentSource", "Waveform",
    "VCCS", "CCCS", "VCVS", "CCVS",
]


# --------------------------------------------------------------------------
# stamping helpers
# --------------------------------------------------------------------------
def stamp_branch(system, p: int, n: int, conductance: float, offset: float) -> None:
    """Add ``i = conductance * (vp - vn) + offset`` to the system, current leaving p.

    Thin wrapper over :class:`kubara.circuit.stamps.BranchLinearisation`: there is
    exactly one implementation of the two-terminal stamp in the whole engine.
    """
    BranchLinearisation(p, n, conductance, offset).stamp_via(system)


def newton_branch(current: float, conductance: float, voltage: float) -> float:
    """The companion constant ``c = i(v0) - g*v0`` for a linearised branch."""
    return current - conductance * voltage


# --------------------------------------------------------------------------
# base class
# --------------------------------------------------------------------------
class Element:
    """Name, ordered terminal nodes, and the analysis hooks.

    M2 adds the temperature interface to the base class so that *every* element -- resistors
    and capacitors as well as semiconductors -- can participate in an electrothermal or
    temperature-sweep analysis through one mechanism:

    ``nominal_value``  the value at ``tnom_k`` (what the netlist stated)
    ``temperature_k``  the temperature this element's physics is being evaluated at
    ``tc1``, ``tc2``   fractional per-kelvin coefficients (SPICE ``TC1``/``TC2``)
    ``thermal``        an optional :class:`kubara.physics.thermal.ThermalPath`
    ``set_temperature`` re-derives the effective value; a no-op when no coefficients are given
    ``dissipation``    watts this element turns into heat, for the thermal feedback loop

    Nothing about the default path changes: an element with no ``TC`` and no thermal path is
    value-identical to its M1 self.
    """

    kind = "?"
    nonlinear = False
    dynamic = False
    ac_relevant = True

    def __init__(self, name: str, nodes: list[int]):
        self.name = name
        self.nodes = list(nodes)
        self.temperature_k = 300.0
        self.tnom_k = 300.0
        self.tc1 = 0.0
        self.tc2 = 0.0
        self.thermal = None

    # -- hooks ------------------------------------------------------------
    def allocate(self, system) -> None:
        """Reserve absolute row indices for internal unknowns."""

    def link(self, system) -> None:
        """Resolve references to other elements (control sources)."""

    def stamp(self, system) -> None:
        """DC operating-point contribution.  Also the AC small-signal default."""

    def stamp_iterative(self, system, x: list) -> None:
        """Operating-point-dependent contribution, called each Newton iteration."""

    def stamp_small_signal(self, system, bias: list, omega: float) -> None:
        """AC (small-signal) contribution at angular frequency ``omega``.

        The default is the DC stamp plus, for a nonlinear device, its Jacobian at the
        bias point -- which *is* the small-signal model.  Dynamic and independent
        elements override this because ``s = j*omega`` replaces the time axis for them.
        """
        self.stamp(system)
        if getattr(self, "nonlinear", False):
            self.stamp_iterative(system, bias)

    def stamp_transient(self, system, x: list, h: float, method: str) -> None:
        """Contribution to one integration step of size ``h``.

        The default is the DC stamp (correct for resistors and ideal sources, whose companion is
        themselves) *plus* the operating-point linearisation for a nonlinear device.  A subclass
        with real energy storage overrides this and is responsible for both parts.
        """
        self.stamp(system)
        if getattr(self, "nonlinear", False):
            self.stamp_iterative(system, x)

    def begin_transient(self, x: list) -> None:
        """Latch history from the DC solution (and IC= overrides) at t = 0."""

    def save_state(self, x: list) -> None:
        """Accept this converged time point into the device history."""

    def history(self) -> tuple:
        """Opaque snapshot of the device's integration history."""
        return ()

    def restore(self, state: tuple) -> None:
        """Put a previously snapshotted history back."""

    def terminal_report(self, x: list) -> dict:
        return {"name": self.name, "type": self.kind}

    def kcl_terms(self, x: list) -> list[tuple[int, float]]:
        """Currents leaving each node into this device.  Every element type must
        state them, because that is what KCL verification is made of."""
        raise NotImplementedError(f"{self.kind} does not declare its terminal currents")

    # -- shared helpers ----------------------------------------------------
    def v_at(self, x: list, index: int) -> float:
        node = self.nodes[index]
        return 0.0 if node == 0 else x[node - 1]

    def vp_vn(self, x: list) -> tuple[float, float]:
        return self.v_at(x, 0), self.v_at(x, 1)

    def conduction(self) -> float:
        return len(set(node for node in self.nodes if node))

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"{self.kind}({self.name}, nodes={self.nodes})"


# --------------------------------------------------------------------------
# passives
# --------------------------------------------------------------------------
class Resistor(Element):
    """``Rxxx n+ n- <resistance> [TC1=.. TC2=.. THJA=.. CTH=..]``

    M2 adds the temperature law, applied at build time and re-applied whenever an
    electrothermal loop moves the element's temperature::

        R(T) = R(TNOM) * (1 + TC1*(T - TNOM) + TC2*(T - TNOM)^2)

    Coefficients are per kelvin *difference* (numerically equal to per degree Celsius), which
    is the SPICE ``TC1``/``TC2`` convention: a chip resistor's datasheet "+100 ppm/C" is
    ``TC1=1e-4``.  A coefficient set that would drive the resistance through zero is refused
    rather than clipped, because a negative resistance is not a temperature effect.
    """

    kind = "R"

    def __init__(self, name, nodes, resistance: float, *, temperature_k: float = 300.0,
                 tnom_k: float = 300.0, tc1: float = 0.0, tc2: float = 0.0):
        if not math.isfinite(resistance) or resistance <= 0:
            raise TopologyError(f"{name}: resistance must be a finite positive value (got {resistance})")
        super().__init__(name, list(nodes))
        self.nominal_value = resistance
        self.tnom_k = tnom_k
        self.tc1 = tc1
        self.tc2 = tc2
        self.temperature_k = temperature_k
        self.resistance = self.scaled(resistance, temperature_k)

    def scaled(self, value: float, temperature_k: float) -> float:
        from ..physics.temperature import passive_coefficient
        return passive_coefficient(value, temperature_k, self.tnom_k, self.tc1, self.tc2)

    def set_temperature(self, temperature_k: float) -> None:
        if not math.isfinite(temperature_k) or temperature_k <= 0.0:
            raise TopologyError(f"{self.name}: temperature must be finite positive kelvin")
        try:
            value = self.scaled(self.nominal_value, temperature_k)
        except ValueError as exc:
            raise TopologyError(f"{self.name}: {exc}") from exc
        self.temperature_k = temperature_k
        self.resistance = value

    def dissipation(self, x: list) -> float:
        v = self.v_at(x, 0) - self.v_at(x, 1)
        return v * v / self.resistance

    @property
    def conductance(self) -> float:
        return 1.0 / self.resistance

    def stamp(self, system) -> None:
        stamp_branch(system, self.nodes[0], self.nodes[1], self.conductance, 0.0)

    def terminal_report(self, x: list) -> dict:
        v = self.vp_vn(x)[0] - self.vp_vn(x)[1]
        return {"name": self.name, "type": "R", "v": v, "i": v / self.resistance,
                "p": v * v / self.resistance, "value": self.resistance}



    def kcl_terms(self, x: list) -> list[tuple[int, float]]:
        i = (self.v_at(x, 0) - self.v_at(x, 1)) / self.resistance
        return [(self.nodes[0], i), (self.nodes[1], -i)]

class Capacitor(Element):
    """``Cxxx n+ n- <capacitance> [IC=<v0>]``.

    Defined through its charge, ``q = C*v``, and integrated with the same
    quadrature as the rest of the analysis:

        trapezoidal:  i_n = (2C/h)(v_n - v_p) - i_prev      (2nd order, A-stable)
        backward Euler: i_n = (C/h)(v_n - v_p)              (1st order, L-stable)

    Because the stamp goes through :func:`stamp_branch`, a voltage-dependent
    capacitance only has to replace ``C*v`` by ``Q(v)`` later on.
    """

    kind = "C"
    dynamic = True

    def __init__(self, name, nodes, capacitance: float, *, ic: float = 0.0,
                 temperature_k: float = 300.0, tnom_k: float = 300.0,
                 tc1: float = 0.0, tc2: float = 0.0):
        if capacitance < 0 or not math.isfinite(capacitance):
            raise TopologyError(f"{name}: capacitance must be >= 0 and finite")
        super().__init__(name, list(nodes))
        self.nominal_value = capacitance
        self.tnom_k = tnom_k
        self.tc1 = tc1
        self.tc2 = tc2
        self.temperature_k = temperature_k
        self.capacitance = self.scaled(capacitance, temperature_k)
        self.ic = ic
        self.v_prev = 0.0
        self.i_prev = 0.0
        self._h = 1.0
        self._method = "trap"

    def scaled(self, value: float, temperature_k: float) -> float:
        from ..physics.temperature import passive_coefficient
        return passive_coefficient(value, temperature_k, self.tnom_k, self.tc1, self.tc2)

    def set_temperature(self, temperature_k: float) -> None:
        if not math.isfinite(temperature_k) or temperature_k <= 0.0:
            raise TopologyError(f"{self.name}: temperature must be finite positive kelvin")
        try:
            value = self.scaled(self.nominal_value, temperature_k)
        except ValueError as exc:
            raise TopologyError(f"{self.name}: {exc}") from exc
        self.temperature_k = temperature_k
        self.capacitance = value

    def dissipation(self, x: list) -> float:
        # Ideal capacitor: dielectric loss is not modelled, so P = v*i is the exchange rate,
        # not heat.  Reported as 0 so an electrothermal loop never "heats" a lossless C.
        return 0.0

    def _branch(self, system, x, h, method) -> tuple[float, float]:
        p, n = self.nodes
        v = (0.0 if p == 0 else x[p - 1]) - (0.0 if n == 0 else x[n - 1])
        if method == "trap":
            g = 2.0 * self.capacitance / h
            c = -g * self.v_prev - self.i_prev
        else:
            g = self.capacitance / h
            c = -g * self.v_prev
        return g, c

    def stamp(self, system) -> None:
        """At DC a capacitor is an open circuit -- contributing nothing."""

    def stamp_small_signal(self, system, bias: list, omega: float) -> None:
        """Small-signal: ``Y = j*omega*C`` between the terminals, no history source."""
        p, n = self.nodes
        stamp_branch(system, p, n, 1j * omega * self.capacitance, 0.0)

    def stamp_transient(self, system, x, h, method) -> None:
        p, n = self.nodes
        # _h/_method must be latched *before* stamping: save_state() below rebuilds the
        # branch current from the same quadrature, and if it used a stale step size the
        # history would be inconsistent with the integration that produced the point --
        # a wrong-but-smooth waveform, which is the worst kind of simulator bug.
        self._h, self._method = h, method
        g, c = self._branch(system, x, h, method)
        stamp_branch(system, p, n, g, c)

    def begin_transient(self, x: list) -> None:
        self.v_prev = self.ic if self.ic else self.vp_vn(x)[0] - self.vp_vn(x)[1]
        self.i_prev = 0.0

    def save_state(self, x: list) -> None:
        """Accept the converged point: q and i must be consistent with whichever
        quadrature produced it, otherwise the next step is not an integration of the
        same differential equation (this is where naive transient code breaks)."""
        h, method = self._h, self._method
        v_next = self.vp_vn(x)[0] - self.vp_vn(x)[1]
        if method == "euler":
            self.i_prev = self.capacitance * (v_next - self.v_prev) / h
        else:
            self.i_prev = 2.0 * self.capacitance * (v_next - self.v_prev) / h - self.i_prev
        self.v_prev = v_next

    def stamp_initial(self, system) -> None:
        """Contribution to the *initial* condition solve.

        With ``IC=`` set, a capacitor is momentarily an ideal voltage source of that value: the
        node voltages at t=0 must honour it, and the resistive network re-arranges itself around
        it.  Without IC, a capacitor stays an open circuit at DC."""
        if self.ic:
            p, n = self.nodes
            row = system.reserve(f"{self.name}:ic", self)
            if p:
                system.add(p, row, -1.0)
                system.add(row, p, 1.0)
            if n:
                system.add(n, row, 1.0)
                system.add(row, n, -1.0)
            system.add_rhs(row, self.ic)

    def configure_step(self, h: float, method: str) -> None:
        self._h, self._method = h, method

    def history(self) -> tuple:
        return (self.v_prev, self.i_prev, self._h, self._method)

    def restore(self, state: tuple) -> None:
        if state:
            self.v_prev, self.i_prev, self._h, self._method = state

    def terminal_report(self, x: list) -> dict:
        v = self.vp_vn(x)[0] - self.vp_vn(x)[1]
        i = self.current_from(x)
        return {"name": self.name, "type": "C", "v": v, "i": i, "p": v * i,
                "q": self.capacitance * v, "value": self.capacitance}



    def current_from(self, x: list) -> float:
        """Terminal current at the last *accepted* instant.

        ``commit_history`` latches ``i_prev`` to the current implied by the integration step that
        produced the accepted point, and simultaneously moves ``v_prev`` onto that same point.  So
        ``i_prev`` **is** the current at ``x``; recomputing it as ``C*(v - v_prev)/h`` would give
        zero, and the KCL audit of a ring-down then reported a bogus 0.08 A imbalance.
        """
        return self.i_prev

    def kcl_terms(self, x: list) -> list[tuple[int, float]]:
        i = self.current_from(x)
        return [(self.nodes[0], i), (self.nodes[1], -i)]

class Inductor(Element):
    """``Lxxx n+ n- <inductance> [IC=<i0>]``.

    ``v = L di/dt`` needs the current as a variable, which is precisely why
    Modified Nodal Analysis adds element currents to the unknown vector.

        trapezoidal:      v_n = (2L/h)(i_n - i_prev) - v_prev
        backward Euler:   v_n = (L/h)(i_n - i_prev)
    """

    kind = "L"
    dynamic = True

    def __init__(self, name, nodes, inductance: float, *, ic: float = 0.0, series_r: float = 0.0,
                 temperature_k: float = 300.0, tnom_k: float = 300.0,
                 tc1: float = 0.0, tc2: float = 0.0, coupled_r: float = 0.0):
        if inductance <= 0 or not math.isfinite(inductance):
            raise TopologyError(f"{name}: inductance must be > 0")
        super().__init__(name, list(nodes))
        self.nominal_value = inductance
        self.tnom_k = tnom_k
        self.tc1 = tc1
        self.tc2 = tc2
        self.temperature_k = temperature_k
        self.inductance = self.scaled(inductance, temperature_k)
        self.ic = ic
        series_r = series_r or (1e-6 if ic else 0.0)
        self.nominal_series_r = series_r
        self.series_r = self.scaled(series_r, temperature_k) if series_r else series_r
        self.i_prev = ic
        self.v_prev = 0.0
        self.row = 0
        self.coupling: list[tuple["Inductor", float]] = []
        #: ``coupled_r`` is the winding's DC resistance used for loss/heating reports when the
        #: magnetic model itself is ideal; ``series_r`` stays the stamping resistance.
        self.winding_r = coupled_r or series_r

    def scaled(self, value: float, temperature_k: float) -> float:
        from ..physics.temperature import passive_coefficient
        return passive_coefficient(value, temperature_k, self.tnom_k, self.tc1, self.tc2)

    def set_temperature(self, temperature_k: float) -> None:
        if not math.isfinite(temperature_k) or temperature_k <= 0.0:
            raise TopologyError(f"{self.name}: temperature must be finite positive kelvin")
        try:
            value = self.scaled(self.nominal_value, temperature_k)
            sr = self.scaled(self.nominal_series_r, temperature_k) if self.nominal_series_r else 0.0
        except ValueError as exc:
            raise TopologyError(f"{self.name}: {exc}") from exc
        self.temperature_k = temperature_k
        self.inductance = value
        if self.nominal_series_r:
            self.series_r = sr

    def dissipation(self, x: list) -> float:
        """``i^2 * R_series`` -- the only real loss in an ideal inductor, and the one that heats."""
        i = x[self.row - 1] if self.row else 0.0
        return i * i * self.series_r

    def allocate(self, system) -> None:
        self.row = system.reserve(self.name, self)

    # -- magnetic coupling -------------------------------------------------
    def mutual_matrix_row(self) -> dict["Inductor", float]:
        """``{partner: M}`` including self-inductance.

        ``M = k*sqrt(L1*L2)`` is the only definition consistent with a symmetric, positive
        semi-definite inductance matrix for a two-winding pair, and it is what the transformer
        references measure: with ``k -> 1`` and an open secondary the voltage ratio becomes
        ``sqrt(L2/L1)``, i.e. the turns ratio, without any turns ratio appearing anywhere.

        The energy identity ``W = 0.5 * sum_k i_k * lambda_k`` (checked in ``MAG-T-03``) is the
        guard: an asymmetric or sign-flipped ``M`` breaks it immediately.
        """
        row: dict["Inductor", float] = {self: self.inductance}
        for partner, k in self.coupling:
            m = k * math.sqrt(self.inductance * partner.inductance)
            row[partner] = row.get(partner, 0.0) + m
        return row

    def flux_linkage(self, currents: dict) -> float:
        """``lambda_k = sum_j M_kj * i_j`` (currents keyed by inductor)."""
        return sum(m * currents.get(other, 0.0) for other, m in self.mutual_matrix_row().items())

    def _coeff(self, h: float, method: str) -> float:
        return (2.0 / h) if method == "trap" else (1.0 / h)

    def _voltage_equation(self, system, h, method) -> tuple[float, float]:
        """Diagonal companion resistance and the history term.

        Uncoupled this is algebraically identical to the v0.7 stamp (``r_eq = coeff*L`` and
        ``e_hist = -r_eq*i_prev - v_prev``), so every v0.7 inductor result is preserved bit for
        bit; with coupling, the history term must use the *total flux linkage* from the previous
        accepted instant, not ``L*i_prev``, or the transformer forgets the energy its partner put
        into it.
        """
        coeff = self._coeff(h, method)
        r_eq = coeff * self.inductance
        if self.coupling:
            currents = {other: other.i_prev for other in self.mutual_matrix_row()}
            lambda_prev = self.flux_linkage(currents)
        else:
            lambda_prev = self.inductance * self.i_prev
        e_hist = -coeff * lambda_prev - (self.v_prev if method == "trap" else 0.0)
        return r_eq + self.series_r, e_hist

    def _stamp_mutual_columns(self, system, h: float, method: str) -> None:
        """Off-diagonal ``-coeff*M_kj`` entries in this row's partner-current columns."""
        if not self.coupling:
            return
        coeff = self._coeff(h, method)
        for partner, k in self.coupling:
            m = k * math.sqrt(self.inductance * partner.inductance)
            if m and partner.row:
                system.add(self.row, partner.row, -coeff * m)

    def stamp(self, system) -> None:
        """DC: ``v = R_series * i`` -- an ideal inductor is a short."""
        self._row_eq(system, self.series_r, 0.0)
        self._kcl(system)

    def stamp_small_signal(self, system, bias: list, omega: float) -> None:
        """Small-signal: ``V_k = R_k I_k + j*omega*sum_j M_kj I_j``.

        Mutual coupling belongs in the AC matrix too -- otherwise a transformer would show up as
        two independent inductors and every coupled-resonance and reflected-impedance result
        would be wrong while the DC operating point still looked fine.
        """
        self._row_eq(system, self.series_r + 1j * omega * self.inductance, 0.0)
        if omega and self.coupling:
            for partner, k in self.coupling:
                m = k * math.sqrt(self.inductance * partner.inductance)
                if m and partner.row:
                    system.add(self.row, partner.row, -1j * omega * m)
        self._kcl(system)

    def stamp_transient(self, system, x, h, method) -> None:
        r_eq, e_hist = self._voltage_equation(system, h, method)
        self._row_eq(system, r_eq, e_hist)
        self._stamp_mutual_columns(system, h, method)
        self._kcl(system)

    def _row_eq(self, system, r, e) -> None:
        """Write only the inductor's own equation row: ``(vp - vn) - R*i = e``.

        The *transposed* coefficients -- how the branch current enters each node's KCL -- are
        added by :meth:`_kcl`, not here.  Writing both here used to double the coupling, which
        made every inductor behave as L/2: the series RLC overshoot and the RL time constant were
        both wrong by exactly a factor of two, and only the closed-form reference cases exposed it.
        """
        p, n = self.nodes
        row = self.row
        if p:
            system.add(row, p, 1.0)
        if n:
            system.add(row, n, -1.0)
        if r:
            system.add(row, row, -r)
        system.add_rhs(row, e)

    def _kcl(self, system) -> None:
        """The inductor current variable is defined p -> n (leaving n+), so it
        contributes +i to the KCL of node p and -i to node n."""
        p, n = self.nodes
        row = self.row
        if p:
            system.add(p, row, 1.0)
        if n:
            system.add(n, row, -1.0)

    def stamp_initial(self, system) -> None:
        """With ``IC=``, an inductor is momentarily an ideal current source of that value."""
        if self.ic:
            row = system.reserve(f"{self.name}:ic", self)
            self.row = row
            p, n = self.nodes
            if p:
                system.add(p, row, 1.0)
            if n:
                system.add(n, row, -1.0)
            system.add_rhs(row, self.ic)

    def begin_transient(self, x: list) -> None:
        self.i_prev = self.ic
        self.v_prev = 0.0

    def save_state(self, x: list) -> None:
        self.i_prev = x[self.row - 1]
        self.v_prev = self.vp_vn(x)[0] - self.vp_vn(x)[1]

    def history(self) -> tuple:
        return (self.i_prev, self.v_prev)

    def restore(self, state: tuple) -> None:
        if state:
            self.i_prev, self.v_prev = state

    def terminal_report(self, x: list) -> dict:
        v = self.vp_vn(x)[0] - self.vp_vn(x)[1]
        i = x[self.row - 1]
        currents = {other: (x[other.row - 1] if other.row else 0.0)
                    for other in self.mutual_matrix_row()}
        flux = self.flux_linkage(currents)
        return {"name": self.name, "type": "L", "v": v, "i": i,
                "p": i * i * self.winding_r, "flux": flux, "value": self.inductance,
                "self_flux": self.inductance * i,
                "coupled_to": [partner.name for partner, _ in self.coupling]}



    def kcl_terms(self, x: list) -> list[tuple[int, float]]:
        i = x[self.row - 1]
        return [(self.nodes[0], i), (self.nodes[1], -i)]

def coupled_inductors(l1: Inductor, l2: Inductor, coupling: float) -> None:
    """Register mutual inductance ``M = k*sqrt(L1*L2)`` between two windings.

    ``k`` must lie in [0, 1]: outside it the inductance matrix ``[[L1, M], [M, L2]]`` is
    indefinite, which is not a loose approximation but a machine that can deliver energy from
    nothing. The check is a hard refusal.

    Sign convention: the windings are coupled with the **dot orientation implied by the netlist
    node order** -- ``Lxxx n+ n-`` defines the positive current direction ``n+ -> n-``, so a
    negative ``k`` flips the dot. The stamping writes ``-coeff*M`` into the partner's current
    column, which is the transposed-coefficient form of the same coupling: the inductance matrix
    stays symmetric, and the stored magnetic energy is

        W = 0.5*L1*i1^2 + M*i1*i2 + 0.5*L2*i2^2

    which ``MAG-T-03`` integrates against the electrical power to machine precision.

    Implemented in M1-era v0.7 as a refusal for any ``k > 0``; the transient companion is
    re-derived around total flux linkage ``lambda_k = sum_j M_kj i_j`` rather than ``L_k i_k``,
    which is what makes it correct (and what makes an uncoupled inductor reduce to the previous
    stamp exactly).
    """
    if not math.isfinite(coupling) or not -1.0 <= coupling <= 1.0:
        raise TopologyError(
            f"coupling coefficient must be within [-1, 1] (got {coupling}): |k| > 1 makes the "
            "inductance matrix indefinite, i.e. an energy source rather than a transformer")
    if l1 is l2:
        raise TopologyError(f"{l1.name}: cannot couple an inductor to itself")
    for host, other in ((l1, l2), (l2, l1)):
        for existing, _k in host.coupling:
            if existing is other:
                raise TopologyError(
                    f"{host.name} and {other.name} already have a coupling coefficient")
        host.coupling.append((other, coupling))


# --------------------------------------------------------------------------
# independent sources
# --------------------------------------------------------------------------
class Waveform:
    """Time-domain source shape: ``DC``, ``PULSE``, ``SIN``, ``EXP``, ``PWL``.

    ``value(t)`` is exact for the analytic shapes; ``PWL`` uses our own
    piecewise-linear interpolation.  ``derivative`` is a central difference, which
    is fine for source terms because they enter the Jacobian only through b(t).
    """

    def __init__(self, kind: str = "dc", dc: float = 0.0, ac: complex | None = None,
                 params: dict | None = None):
        self.kind = (kind or "dc").lower()
        self.dc = dc
        self.ac = ac
        self.params = params or {}

    @property
    def ac_magnitude(self) -> float:
        return 0.0 if self.ac is None else abs(self.ac)

    @property
    def ac_phase(self) -> float:
        return 0.0 if self.ac is None else math.atan2(self.ac.imag, self.ac.real)

    def value(self, t: float) -> float:
        p = self.params
        if self.kind == "dc":
            return self.dc
        if self.kind == "pulse":
            # PULSE(V1 V2 TD TR TF PW PER), the published time layout:
            #
            #   [td,            td+tr)                  ramp V1 -> V2
            #   [td+tr,         td+tr+pw)               hold V2
            #   [td+tr+pw,      td+tr+pw+tf)            ramp V2 -> V1
            #   [td+tr+pw+tf,   td+per)                 hold V1, then repeat every PER
            #
            # An earlier release ramped at the end of the plateau and anchored the fall at
            # (PER - TF), so a 0..5 V, 1 us/1 us/20 us/40 us pulse stepped to 5 V instantly,
            # dipped to 0 V and back inside its own high phase, and injected a spurious 5 V
            # ramp at the end of every period. Stimulus timing is not a detail: a rectifier or
            # a gate driver simulated against that waveform was answering a different question
            # from the one the netlist asked.
            v1, v2 = p["v1"], p["v2"]
            td, tr, tf, pw, per = (p.get(k, 0.0) for k in ("td", "tr", "tf", "pw", "per"))
            if t < td:
                return v1
            width = tr + pw + tf
            cycle = (t - td) % (per if per > 0 else float("inf"))
            if per > 0 and per < width:
                # SPICE lets PER truncate the pulse: the edges keep their order, so a period
                # shorter than the pulse width is a duty-cycle request, not an error.
                cycle = cycle % width
            if cycle < tr:
                return v1 + (v2 - v1) * (cycle / tr if tr > 0 else 1.0)
            if cycle < tr + pw:
                return v2
            if cycle < width:
                return v2 + (v1 - v2) * ((cycle - tr - pw) / tf if tf > 0 else 1.0)
            return v1
        if self.kind == "sin":
            off, amp, freq = p.get("offset", 0.0), p.get("amp", 0.0), p.get("freq", 0.0)
            td, theta = p.get("td", 0.0), p.get("theta", 0.0)
            if t < td:
                return off
            x = 2.0 * math.pi * freq * (t - td)
            return off + amp * (math.exp(-theta * x) if theta else 1.0) * math.sin(x)
        if self.kind == "exp":
            v1, v2 = p.get("v1", 0.0), p.get("v2", 1.0)
            td1, tau1 = p.get("td1", 0.0), p.get("tau1", 1.0)
            td2, tau2 = p.get("td2", 0.0), p.get("tau2", 1.0)
            a = math.exp(-(t - td1) / tau1) if t > td1 else 0.0
            b = math.exp(-(t - td2) / tau2) if t > td2 else 0.0
            return v1 + (v2 - v1) * (a - b)
        if self.kind == "pwl":
            from ..math.scalars import linear_interp
            return linear_interp(p["times"], p["values"], t)
        raise TopologyError(f"unknown source waveform '{self.kind}'")

    def breakpoints(self, tstart: float, tstop: float, cap: int = 4000) -> list[float]:
        """Times inside [tstart, tstop] where this waveform changes behaviour.

        The integrator truncates its step at these instants.  Without that, a 1 ns edge in a
        20 ms simulation forces the error controller to shrink *every* step for the whole run,
        and the waveform is resolved by accident rather than by construction.  A linear ramp is
        integrated exactly by the trapezoidal rule once the step ends on the ramp's end, so
        truncation costs almost nothing in accuracy and a great deal in speed.
        """
        p = self.params
        marks: list[float] = []
        if self.kind == "pulse":
            td, tr, tf = p.get("td", 0.0), p.get("tr", 0.0), p.get("tf", 0.0)
            pw, per = p.get("pw", 0.0), p.get("per", 0.0)
            width = tr + pw + tf                      # same layout as Waveform.value()
            if per and per > 0:
                step = per if per >= width else width  # a short PER truncates the pulse
                k0 = max(0, math.floor((tstart - td) / step))
                k1 = math.ceil((tstop - td) / step) + 1
                if k1 - k0 > cap:                     # too many cycles: rely on the step controller
                    return []
                for k in range(k0, k1):
                    base = td + k * step
                    marks.extend([base, base + tr, base + tr + pw, base + width, base + step])
            else:
                marks.extend([td, td + tr, td + tr + pw, td + width])
        elif self.kind == "sin":
            td, freq = p.get("td", 0.0), p.get("freq", 0.0)
            if freq and freq > 0:
                period = 1.0 / freq
                k0 = max(0, math.floor((tstart - td) / period))
                k1 = math.ceil((tstop - td) / period) + 1
                if k1 - k0 <= cap:
                    # extrema of the sinusoid: where the second derivative is largest
                    for k in range(k0, k1):
                        marks.extend([td + k * period, td + (k + 0.5) * period])
                else:
                    return []
            marks.append(td)
        elif self.kind == "exp":
            marks.extend([p.get("td1", 0.0), p.get("td2", 0.0)])
        elif self.kind == "pwl":
            marks.extend(p.get("times", []))
        return sorted({m for m in marks if tstart < m <= tstop})

    def derivative(self, t: float) -> float:
        h = max(abs(t), 1.0) * 1e-7
        return (self.value(t + h) - self.value(t - h)) / (2 * h)

    def to_json(self) -> dict:
        return {"kind": self.kind, "dc": self.dc, "ac": self.ac_magnitude,
                "ac_phase_deg": math.degrees(self.ac_phase), "params": self.params}


class VoltageSource(Element):
    """``Vxxx n+ n- <waveform> [AC <mag> [<phase>>]]``."""

    kind = "V"
    nonlinear = False

    def __init__(self, name, nodes, waveform: Waveform):
        super().__init__(name, list(nodes))
        self.waveform = waveform
        self.row = 0
        self.time_value = waveform.dc
        self.scale = 1.0      # source stepping multiplies the declared value

    def allocate(self, system) -> None:
        self.row = system.reserve(self.name, self)

    def set_time(self, t: float) -> None:
        self.time_value = self.waveform.dc if t is None else self.waveform.value(t)

    def stamp(self, system) -> None:
        self._stamp(system, self.waveform.dc * self.scale)

    def stamp_transient(self, system, x, h, method) -> None:
        self._stamp(system, self.time_value * self.scale)

    def stamp_small_signal(self, system, bias: list, omega: float = 0.0) -> None:
        """Same incidence as DC, but the stimulus is the AC phasor, not the DC value.

        This is the whole reason AC analysis is a separate analysis rather than a
        transient at one frequency: the network is linearised about the DC point and the
        DC sources contribute nothing to the right-hand side.
        """
        self._stamp(system, 0.0)
        if self.waveform.ac is not None:
            system.add_rhs(self.row, complex(self.waveform.ac))

    def _stamp(self, system, value) -> None:
        p, n = self.nodes
        row = self.row
        # k (the source's MNA unknown) is the current delivered INTO the network
        # at n+, hence -1 in the n+ KCL row.
        if p:
            system.add(p, row, -1.0)
            system.add(row, p, 1.0)
        if n:
            system.add(n, row, 1.0)
            system.add(row, n, -1.0)
        system.add_rhs(row, value)

    @property
    def current(self) -> float:
        """Current delivered into the network (valid after a solve)."""
        return getattr(self, "_last_current", 0.0)

    def terminal_report(self, x: list) -> dict:
        i = x[self.row - 1]              # delivered into n+
        self._last_current = i
        v = self.time_value
        return {"name": self.name, "type": "V", "v": v, "i": i, "p": -v * i, "value": v}



    def kcl_terms(self, x: list) -> list[tuple[int, float]]:
        """Terminal currents in the KCL convention.

        The MNA unknown ``k`` for a voltage source is the current it *delivers into node n+*.
        KCL terms are expressed as current **leaving a node into the device**, so the signs are
        negated here.  Getting this backwards passes every voltage test (the linear solve is
        unaffected) and only shows up as a node-by-node current audit that refuses to sum to
        zero -- which is precisely why the audit exists.
        """
        k = x[self.row - 1]
        return [(self.nodes[0], -k), (self.nodes[1], k)]

class CurrentSource(Element):
    """``Ixxx n+ n- <waveform>`` -- injects into n+, out of n-."""

    kind = "I"

    def __init__(self, name, nodes, waveform: Waveform):
        super().__init__(name, list(nodes))
        self.waveform = waveform
        self.time_value = waveform.dc
        self.scale = 1.0

    def set_time(self, t: float) -> None:
        self.time_value = self.waveform.dc if t is None else self.waveform.value(t)

    def stamp(self, system) -> None:
        self._inject(system, self.waveform.dc * self.scale)

    def stamp_transient(self, system, x, h, method) -> None:
        self._inject(system, self.time_value * self.scale)

    def stamp_small_signal(self, system, bias: list, omega: float = 0.0) -> None:
        self._inject(system, 0.0)
        if self.waveform.ac is not None:
            self._inject(system, complex(self.waveform.ac))

    def _inject(self, system, value) -> None:
        """A positive value drives current into node n+ and out of node n-.

        This is the direction that makes a Norton source (I in parallel with R) equivalent to
        its Thevenin form without a sign flip, and it is asserted by the verification case
        DC-LIN-05 / DC-LIN-06 pair.
        """
        p, n = self.nodes
        if p:
            system.add_rhs(p, value)
        if n:
            system.add_rhs(n, -value)

    def terminal_report(self, x: list) -> dict:
        v = self.vp_vn(x)[0] - self.vp_vn(x)[1]
        i = self.time_value
        return {"name": self.name, "type": "I", "v": v, "i": i, "p": -v * i, "value": i}

    def kcl_terms(self, x: list) -> list[tuple[int, float]]:
        i = self.time_value
        return [(self.nodes[0], -i), (self.nodes[1], i)]



# --------------------------------------------------------------------------
# dependent sources
# --------------------------------------------------------------------------
class _Controlled(Element):
    def _control_voltage(self, x: list) -> float:
        cp, cn = self.ctrl
        return (0.0 if cp == 0 else x[cp - 1]) - (0.0 if cn == 0 else x[cn - 1])


class VCCS(_Controlled):
    """``Gxxx n+ n- nc+ nc- <gm>``: delivers ``gm*(v_nc+ - v_nc-)`` into node n+."""

    kind = "G"

    def __init__(self, name, nodes, ctrl, gm: float):
        super().__init__(name, list(nodes))
        self.ctrl = list(ctrl)
        self.gm = gm

    def stamp(self, system) -> None:
        # KCL row p must contain the *leaving* current -gm*vc, so the Jacobian coefficient
        # on the controlling nodes is -gm at p and +gm at n.
        p, n, cp, cn = self.nodes[0], self.nodes[1], self.ctrl[0], self.ctrl[1]
        g = self.gm
        for out, sign in ((p, -1.0), (n, 1.0)):
            if not out:
                continue
            if cp:
                system.add(out, cp, sign * g)
            if cn:
                system.add(out, cn, -sign * g)

    def kcl_terms(self, x: list) -> list[tuple[int, float]]:
        i = self.gm * self._control_voltage(x)
        return [(self.nodes[0], -i), (self.nodes[1], i)]

    def terminal_report(self, x: list) -> dict:
        vc = self._control_voltage(x)
        i = self.gm * vc
        v = self.vp_vn(x)[0] - self.vp_vn(x)[1]
        return {"name": self.name, "type": "G", "v": v, "i": i, "control_v": vc,
                "p": -v * i, "value": self.gm}


class CCCS(_Controlled):
    """``Fxxx n+ n- <vsrc> <beta>``: delivers ``beta * I(vsrc)`` into node n+."""

    kind = "F"

    def __init__(self, name, nodes, control_source: str, beta: float):
        super().__init__(name, list(nodes))
        self.control_source = control_source
        self.beta = beta
        self.control_row = 0

    def link(self, system) -> None:
        self.control_row = system.source_row(self.control_source)

    def stamp(self, system) -> None:
        p, n = self.nodes
        col = self.control_row
        for out, sign in ((p, -1.0), (n, 1.0)):
            if out:
                system.add(out, col, sign * self.beta)

    def current(self, x: list) -> float:
        return self.beta * x[self.control_row - 1]

    def kcl_terms(self, x: list) -> list[tuple[int, float]]:
        i = self.current(x)
        return [(self.nodes[0], -i), (self.nodes[1], i)]

    def terminal_report(self, x: list) -> dict:
        i = self.current(x)
        v = self.vp_vn(x)[0] - self.vp_vn(x)[1]
        return {"name": self.name, "type": "F", "v": v, "i": i,
                "control_i": x[self.control_row - 1], "p": -v * i, "value": self.beta}


class VCVS(_Controlled):
    """``Exxx n+ n- nc+ nc- <mu>``: ideal differential amplifier, own current unknown."""

    kind = "E"

    def __init__(self, name, nodes, ctrl, mu: float):
        super().__init__(name, list(nodes))
        self.ctrl = list(ctrl)
        self.mu = mu
        self.row = 0

    def allocate(self, system) -> None:
        self.row = system.reserve(self.name, self)

    def stamp(self, system) -> None:
        p, n, cp, cn = [*self.nodes, *self.ctrl]
        row = self.row
        if p:
            system.add(p, row, -1.0)
            system.add(row, p, 1.0)
        if n:
            system.add(n, row, 1.0)
            system.add(row, n, -1.0)
        if cp:
            system.add(row, cp, -self.mu)
        if cn:
            system.add(row, cn, self.mu)

    def terminal_report(self, x: list) -> dict:
        v = self.vp_vn(x)[0] - self.vp_vn(x)[1]
        i = x[self.row - 1]
        return {"name": self.name, "type": "E", "v": v, "i": i, "p": -v * i,
                "control_v": self._control_voltage(x), "value": self.mu}



    def kcl_terms(self, x: list) -> list[tuple[int, float]]:
        """Terminal currents in the KCL convention.

        The MNA unknown ``k`` for a voltage source is the current it *delivers into node n+*.
        KCL terms are expressed as current **leaving a node into the device**, so the signs are
        negated here.  Getting this backwards passes every voltage test (the linear solve is
        unaffected) and only shows up as a node-by-node current audit that refuses to sum to
        zero -- which is precisely why the audit exists.
        """
        k = x[self.row - 1]
        return [(self.nodes[0], -k), (self.nodes[1], k)]

class CCVS(_Controlled):
    """``Hxxx n+ n- <vsrc> <rm>``: current-controlled voltage source."""

    kind = "H"

    def __init__(self, name, nodes, control_source: str, rm: float):
        super().__init__(name, list(nodes))
        self.control_source = control_source
        self.rm = rm
        self.row = 0
        self.control_row = 0

    def allocate(self, system) -> None:
        self.row = system.reserve(self.name, self)

    def link(self, system) -> None:
        self.control_row = system.source_row(self.control_source)

    def stamp(self, system) -> None:
        p, n = self.nodes
        row, col = self.row, self.control_row
        if p:
            system.add(p, row, -1.0)
            system.add(row, p, 1.0)
        if n:
            system.add(n, row, 1.0)
            system.add(row, n, -1.0)
        system.add(row, col, -self.rm)

    def terminal_report(self, x: list) -> dict:
        v = self.vp_vn(x)[0] - self.vp_vn(x)[1]
        i = x[self.row - 1]
        return {"name": self.name, "type": "H", "v": v, "i": i, "p": -v * i,
                "control_i": x[self.control_row - 1], "value": self.rm}



    def kcl_terms(self, x: list) -> list[tuple[int, float]]:
        """Terminal currents in the KCL convention.

        The MNA unknown ``k`` for a voltage source is the current it *delivers into node n+*.
        KCL terms are expressed as current **leaving a node into the device**, so the signs are
        negated here.  Getting this backwards passes every voltage test (the linear solve is
        unaffected) and only shows up as a node-by-node current audit that refuses to sum to
        zero -- which is precisely why the audit exists.
        """
        k = x[self.row - 1]
        return [(self.nodes[0], -k), (self.nodes[1], k)]
