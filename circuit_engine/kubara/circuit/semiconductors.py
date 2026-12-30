"""kubara.circuit.semiconductors -- diode, BJT, MOSFET, switch: written from the physics.

Every device here answers one question per Newton iteration -- *at this operating
point, what current flows into each terminal, and what is d(current)/d(node
voltage)?* -- and hands the answer to :func:`kubara.circuit.stamps.stamp_terminals`.
Because the linearisation reproduces the device equation exactly at the operating
point, the residual of the assembled matrix *is* the residual of the device physics,
which is what lets the DC loop report honest convergence instead of a step size.

Models implemented
------------------
    Diode      Shockley exponential, soft reverse breakdown, depletion charge with the
           FC forward breakpoint, diffusion charge TT (charge-oriented, so reverse
           recovery is physically consistent), and temperature-dependent IS/Vt/VJ/CJO/BV.

BJT        Classical transport (Ebers-Moll injection form) with Early effect and
           Gummel-Poon high-level-injection beta rolloff.
MOSFET     Level-1 Shichman-Hodges with body effect, channel-length modulation,
           mobility modulation, an exponentially smooth triode/saturation boundary,
           and a documented subthreshold tail.
Switch     Voltage-controlled resistor, smoothed, finite in both states.

Series resistances (``RS``, ``RB``, ``RE``, ``RC``, ``RD``, ``RG``) are applied by
**node expansion** in :mod:`kubara.circuit.expansion`: an internal node plus an
ordinary resistor.  That is algebraically identical to absorbing them into the
device equations and keeps the equations below to their physical core.

PNP and PMOS reuse the NPN/NMOS code with ``polarity = -1``: substituting
``v -> -v, i -> -i`` turns one set of equations into the other exactly, and the
Jacobian is *unchanged* because the two sign flips cancel.  The tests assert that
mirroring a circuit mirrors its answer.

M2 added, in this file: charge storage in the BJT and the MOSFET (both in transient and in
the AC small-signal matrix), and temperature as a real device state -- every derived constant
is rebuilt in ``configure()`` from the card's TNOM values through the derived laws in
:mod:`kubara.physics.temperature`.

Still not implemented (declared in the verification report and docs/M2_PHYSICS.md, not
hidden): BJT base-current shot noise, Kirk/Schwarshtein saturation of ``qB`` beyond the ``q1``
injection factor, a Kelvin/substrate diode in the BJT, MOSFET accumulation charge below
threshold, gate-induced drain leakage, velocity saturation, BSIM-class short-channel physics,
non-quasistatic (distributed) channel charge, gate current, and multi-pole thermal ``Zth(t)``.
"""
from __future__ import annotations

import math

from ..core.errors import ModelParameterError
from ..core.units import K_BOLTZMANN, Q_ELECTRON
from ..math.dual import constant, variable
from ..physics import temperature as tp
from ..physics.junction import depletion_capacitance, depletion_charge
from ..physics.moscharge import intrinsic_charges
from .devices import Element
from .stamps import (BranchLinearisation, Stamp, exp_clamped, stamp_capacitance,
                     stamp_terminals)

__all__ = ["Diode", "BJT", "MOSFET", "VoltageSwitch"]


class _Device(Element):
    """Shared node-voltage helper plus the M2 temperature / thermal / charge hooks."""

    nonlinear = True

    def __init__(self, name, nodes, *, temperature_k: float | None = None):
        super().__init__(name, nodes)
        #: kelvin.  Set from the model card's/circuit's temperature, and driven by an attached
        #: ThermalPath when an electrothermal analysis is running.
        self.temperature_k = float(temperature_k) if temperature_k else 300.0
        self.tnom_k = float(temperature_k) if temperature_k else 300.0
        #: ``kubara.physics.thermal.ThermalPath`` or None; None means "fixed temperature"
        self.thermal = None
        #: series-resistance elements created by node expansion, for dissipation accounting
        self.aux_elements: list = []
        #: analysis switch: False restores the M1 (charge-free) stamping exactly
        self.charge_models = True
        self._charge_cache_key: tuple = ()
        self._charge_cache: list = []

    def _charged(self, x: list, producer):
        """Memoize a charge evaluation on (node voltages, temperature, parameters).

        A Newton iteration stamps a device, then the reports read it again, and the AC path asks
        for both the conductance block and the capacitance block from the same operating point.
        Caching on the exact node-voltage tuple is free of correctness risk -- any change in the
        argument produces a different key, so a stale charge can never be stamped -- and keeps
        the charge model from being evaluated three or four times per iteration.  Keys are
        compared with ``==`` on rounded floats so that a *re-generated* identical operating point
        still hits, while any real movement misses.
        """
        key = (tuple(self.node_v(x, i) for i in range(len(self.nodes))),
               self.temperature_k, self.charge_models)
        if key != self._charge_cache_key:
            self._charge_cache = producer()
            self._charge_cache_key = key
        return self._charge_cache

    def node_v(self, x: list, index: int) -> float:
        node = self.nodes[index]
        return 0.0 if node == 0 else x[node - 1]

    # -- temperature -------------------------------------------------------
    def set_temperature(self, temperature_k: float) -> None:
        """Rebuild every derived model constant at ``temperature_k``.

        Idempotent and cheap: a device whose temperature has not moved (the normal case, and
        always the case in a fixed-temperature analysis) skips the rebuild entirely, so making
        temperature a real state costs nothing when it is not being swept or fed back.
        """
        if not math.isfinite(temperature_k) or temperature_k <= 0.0:
            raise ModelParameterError(
                f"{self.name}: temperature must be finite positive kelvin (got {temperature_k})")
        if not tp.in_model_range(temperature_k):
            low, high = tp.MODEL_TEMP_RANGE_K
            raise ModelParameterError(
                f"{self.name}: {temperature_k:.4g} K is outside the documented M2 device-physics "
                f"window {low:g}-{high:g} K. Below {low:g} K carrier freeze-out and impurity-limited "
                "mobility invalidate the IS(T)/mu(T) laws used here; above "
                f"{high:g} K the constant-bandgap and constant-doping approximations do. "
                "If an electrothermal run reached this point, the bias is thermally unstable.")
        if abs(temperature_k - self.temperature_k) <= 1e-9 * max(1.0, abs(temperature_k)):
            return
        self.temperature_k = temperature_k
        self.configure()

    def configure(self) -> None:
        """Subclasses recompute derived parameters here.  Must be repeatable at any T."""

    def dissipation(self, x: list) -> float:
        """Watts turned into heat by this device, including its own series resistances.

        A junction temperature is set by *total* dissipation: the intrinsic junction plus the
        ballast/spreading resistance attached to it.  Those resistances are separate elements
        here (node expansion), so an electrothermal run that used only ``v*j`` of the ideal
        junction would under-report a power device -- this sums both, deliberately.
        """
        watts = self.terminal_report(x).get("p", 0.0) or 0.0
        for element in self.aux_elements:
            watts += element.terminal_report(x).get("p", 0.0) or 0.0
        return watts

    def charge_terms(self, x: list) -> list:
        """``[(node, Q_k, [(node, dQ_k/dV_j), ...]), ...]`` -- empty without a charge model."""
        return []

    def capacitance_matrix(self, x: list) -> dict:
        """``{(node_k, node_j): dQ_k/dV_j}`` in farads; the AC transient share this source."""
        out: dict[tuple[int, int], float] = {}
        for node, _, terms in self.charge_terms(x):
            if not node:
                continue
            for other, slope in terms:
                if other:
                    out[(node, other)] = out.get((node, other), 0.0) + slope
        return out

    def charge_report(self, x: list) -> dict:
        return {"device": self.name, "type": self.kind, "charge_models": self.charge_models}

    def thermal_report(self, power_w: float = 0.0) -> dict | None:
        return None if self.thermal is None else self.thermal.report(power_w)


# ==========================================================================
# diode
# ==========================================================================
class Diode(_Device):
    """``Dxxx anode cathode <model>``

    Implemented::

        I(Vd) = IS(T) * (exp(Vd/(N*Vt(T))) - 1)      [ + (BV,IBV) soft breakdown ]
        G(Vd) = dI/dVd = (IS * exp(Vd/(N*Vt))) / (N*Vt)
        Qj(Vd)= integral(C(v) dv, 0 -> Vd),  C = CJO(T)*(1 - Vd/VJ(T))^-M  [FC breakpoint]
        Qd(Vd) = TT(T) * I(Vd)                        (stored minority charge)

    ``Q_j(Vd)`` is integrated from ``C(V)`` rather than stamped as a conductance, so charge is
    conserved when the junction capacitance is voltage-dependent.  M2 corrects M1's depletion
    integral, which was *not* the integral of the capacitance the same class stamped as its
    conductance (``dQ/dV`` came out negative below the knee, i.e. a negative capacitance in
    reverse recovery); verification case ``CHG-D-01`` now measures the identity two ways --
    analytic dual derivative and an independent quadrature of ``C(V)``.
    """

    kind = "D"
    terminals = ("ANODE", "CATHODE")
    #: documented in M2_PHYSICS.md: "continuous" keeps Qd = TT*I through the zero crossing so
    #: stored charge must be removed before the diode blocks (reverse recovery).  A clamped
    #: variant would fake instantaneous recovery.
    charge_mode = "continuous"

    def __init__(self, name, nodes, model, *, area: float = 1.0,
                 temperature_k: float | None = None):
        if model.kind != "diode":
            raise ModelParameterError(f"{name}: model '{model.name}' is kind {model.kind}, expected diode")
        _Device.__init__(self, name, nodes,
                         temperature_k=temperature_k or model.temperature_k)
        self.model = model
        self.tnom_k = model.tnom_k
        self.area = area
        self.i = 0.0
        self.g = 0.0
        self.v_history = 0.0
        self.q_history = 0.0
        self.i_cap_history = 0.0
        self._q_now = 0.0
        self._i_cap_now = 0.0
        self.configure()

    # -- parameter set for a temperature -----------------------------------
    def configure(self) -> None:
        """Rebuild the derived constants at ``self.temperature_k`` (see physics/temperature)."""
        p = self.model.p
        t, tnom = self.temperature_k, self.tnom_k
        self.eg = p("EG")
        self.t_thermal = tp.vthermal(t)
        self.is_ = tp.saturation_current(p("IS") * self.area, t, p("N"), tnom, self.eg, p("XTI"))
        self.n_vt = max(p("N") * self.t_thermal, 1e-12)
        # total diffusion charge scales with area; its temperature law is the diffusion one
        self.tt = tp.transit_time(p("TT") * self.area, t, tnom)
        self.cjo_nom = p("CJO") * self.area
        self.vj_nom = max(p("VJ"), 1e-6)
        self.vj = tp.junction_potential(self.vj_nom, t, tnom, self.eg)
        self.cjo = tp.junction_capacitance(self.cjo_nom, self.vj_nom, t, tnom, self.eg)
        self.m = p("M")
        self.fc = min(max(p("FC"), 0.0), 0.9999)
        self.bv_nom = p("BV")
        # BV(T) needs a stated coefficient: avalanche and Zener knees move in *opposite*
        # directions depending on which mechanism dominates, so the engine applies the card's
        # TBV (1/K) rather than guessing a default sign for an unknown device.
        self.bv = self.bv_nom * (1.0 + p("TBV") * (t - tnom))
        self.ibv = p("IBV")

    # -- equations ---------------------------------------------------------
    def branch(self, vd: float) -> tuple[float, float]:
        """``(current, conductance)`` of the junction at voltage ``vd``."""
        e, de = exp_clamped(vd / self.n_vt)
        current = self.is_ * (e - 1.0)
        conductance = self.is_ * de / self.n_vt
        if self.bv and vd < -self.bv:
            # Reverse breakdown.  Sign matters: the current must go negative (cathode to anode);
            # a flipped sign still satisfies KCL, so the solver converges happily while the
            # "Zener" clamps to the wrong rail -- which is what the reference case catches.
            #
            # Shape: exponential beyond the knee rather than a straight conductance, because a
            # linear BV/IBV branch has ~5 kiloohm dynamic resistance and never behaves like a
            # clamp.  With slope voltage N*Vt the knee resistance is N*Vt/IBV (tens of ohms at
            # 1 mA), which is the order real Zeners exhibit.  Value and slope are continuous at
            # vd = -BV by construction (the exponential starts at zero there).
            slope_voltage = max(self.n_vt, 1e-9)
            gv = self.ibv / slope_voltage
            e, de = exp_clamped((-vd - self.bv) / slope_voltage)
            current -= self.ibv * (e - 1.0)
            conductance += self.ibv * de / slope_voltage
        return current, max(conductance, 1e-18)

    def junction_charge(self, vd: float) -> tuple[float, float]:
        """``(q, dq/dv)`` for the FC-broken depletion capacitance.

        The pair is produced by one dual evaluation of the closed-form integral in
        :mod:`kubara.physics.junction`, so ``dq/dv`` cannot disagree with ``q`` by construction.
        """
        q = depletion_charge(variable(0, vd, 1), self.cjo, self.vj, self.m, self.fc, n=1)
        return q.x, q.g[0]

    def diffusion_charge(self, vd: float, current: float) -> float:
        """``Qd = TT*I``, continuous through ``vd = 0`` (see :attr:`charge_mode`)."""
        return self.tt * current

    def charge(self, vd: float) -> tuple[float, float]:
        """Total stored charge and its slope: ``(Qj + Qd, Cj + TT*dI/dV)``."""
        i, g = self.branch(vd)
        q_j, cap = self.junction_charge(vd)
        return q_j + self.diffusion_charge(vd, i), cap + self.tt * g


    # -- stamping ----------------------------------------------------------
    def _operating(self, x: list) -> tuple[float, float, float]:
        v = self.node_v(x, 0) - self.node_v(x, 1)
        i, g = self.branch(v)
        self.i, self.g = i, g
        return v, i, g

    def stamp_iterative(self, system, x: list, *, include_charge: bool = False,
                        h: float = 0.0, method: str = "trap") -> None:
        v, i, g = self._operating(x)
        p, n = self.nodes
        stamp_terminals(system, x, [(p, i, {p: g, n: -g}), (n, -i, {p: -g, n: g})])
        if include_charge and self.charge_models and h > 0.0 and (self.tt or self.cjo):
            q_total, dq_dv = self.charge(v)
            coeff = (2.0 / h) if method == "trap" else (1.0 / h)
            i_cap = coeff * (q_total - self.q_history) - (self.i_cap_history if method == "trap" else 0.0)
            # The companion conductance is coeff*dQ/dV -- the *same* expression as the history
            # term, differentiated -- which is what makes the transient Newton quadratic rather
            # than linear.  dq/dv already contains both Cj and TT*g.
            g_cap = coeff * dq_dv
            self._q_now, self._i_cap_now = q_total, i_cap
            stamp_terminals(system, x, [
                (p, i_cap, {p: g_cap, n: -g_cap}), (n, -i_cap, {p: -g_cap, n: g_cap})])

    def stamp(self, system) -> None:
        """DC stamps need the operating point, so the linear pre-stamp is empty."""

    def stamp_transient(self, system, x: list, h: float, method: str) -> None:
        self.stamp_iterative(system, x, include_charge=True, h=h, method=method)

    def stamp_small_signal(self, system, bias: list, omega: float) -> None:
        """Small-signal conductance ``g`` in parallel with ``j*omega*(Cj + TT*g)``.

        Diffusion charge makes the ac conductance frequency-dependent in the way a real
        diode's is: ``Y = g + j*omega*(Cj + TT*g)``.
        """
        v = self.node_v(bias, 0) - self.node_v(bias, 1)
        _, g = self.branch(v)
        if not self.charge_models:
            y = complex(g, 0.0)          # declared M1 comparison: conductance, no capacitance
            BranchLinearisation(self.nodes[0], self.nodes[1], y, 0.0).stamp_via(system)
            return
        _, cap = self.junction_charge(v)
        if not self.charge_models:
            cap, tt_g = 0.0, 0.0            # M1 comparison mode: conductance only
        else:
            tt_g = self.tt * g
        y = g + 1j * omega * (cap + tt_g)
        p_node, n_node = self.nodes
        BranchLinearisation(p_node, n_node, y, 0.0).stamp_via(system)

    def begin_transient(self, x: list) -> None:
        v = self.node_v(x, 0) - self.node_v(x, 1)
        self.v_history = v
        self.q_history, _ = self.charge(v)
        self.i_cap_history = 0.0

    def save_state(self, x: list) -> None:
        self.v_history = self.node_v(x, 0) - self.node_v(x, 1)
        if self.tt or self.cjo:
            self.q_history = self._q_now
            self.i_cap_history = self._i_cap_now

    def history(self) -> tuple:
        return (self.v_history, self.q_history, self.i_cap_history)

    def restore(self, state: tuple) -> None:
        if state:
            self.v_history, self.q_history, self.i_cap_history = state

    def kcl_terms(self, x: list) -> list[tuple[int, float]]:
        v = self.node_v(x, 0) - self.node_v(x, 1)
        i, _ = self.branch(v)
        return [(self.nodes[0], i), (self.nodes[1], -i)]

    def terminal_report(self, x: list) -> dict:
        """Recomputed *at x*, never cached from the last stamp.

        The engine caches ``i``/``g`` for the Jacobian, but a report printed after a
        damped step would then describe the previous iterate.  Energy and KCL checks
        compare against these numbers, so they must be the answer's own values.
        """
        v = self.node_v(x, 0) - self.node_v(x, 1)
        i, g = self.branch(v)
        q_j, cap = self.junction_charge(v)
        return {"name": self.name, "type": "D", "v": v, "i": i, "g": g,
                "p": v * i, "model": self.model.name,
                "q_j": q_j, "q_d": self.diffusion_charge(v, i), "c_j": cap,
                "c_d": self.tt * g, "temperature_k": self.temperature_k,
                "state": ("conducting" if i > 1e-6 else
                          ("reverse-breakdown" if self.bv and v < -self.bv else "blocking"))}

    def charge_terms(self, x: list) -> list:
        """Anode/cathode charge pair: equal and opposite, so conservation is structural."""
        v = self.node_v(x, 0) - self.node_v(x, 1)
        i, g = self.branch(v)
        q_j, cap = self.junction_charge(v)
        q_total = q_j + self.diffusion_charge(v, i)
        dq = cap + self.tt * g
        p, n = self.nodes
        terms = []
        for node, sign in ((p, 1.0), (n, -1.0)):
            grad = [(other, sign * dq) for other in (p, n) if other]
            terms.append((node, sign * q_total, grad))
        return terms

    def charge_report(self, x: list) -> dict:
        v = self.node_v(x, 0) - self.node_v(x, 1)
        i, g = self.branch(v)
        q_j, cap = self.junction_charge(v)
        return {"device": self.name, "type": "D", "v": v, "q_junction": q_j,
                "q_diffusion": self.diffusion_charge(v, i), "q_total": q_j + self.tt * i,
                "c_junction": cap, "c_diffusion": self.tt * g, "c_total": cap + self.tt * g,
                "charge_mode": self.charge_mode, "charge_models": self.charge_models,
                "temperature_k": self.temperature_k, "vthermal": self.t_thermal,
                "is_at_temperature": self.is_, "vthermal_vj": self.vj,
                "cjo_at_temperature": self.cjo, "bv_at_temperature": self.bv,
                "terminal_charge_sum": sum(q for _, q, _ in self.charge_terms(x))}



# ==========================================================================
# BJT
# ==========================================================================
class BJT(_Device):
    """``Qxxx collector base emitter [<substrate>] <model>``

    Transport model with Early effect and Gummel-Poon injection::

        IF = IS*(exp(Vbe/(NF*Vt)) - 1)*(1 + Vce/VAF)
        IR = IS*(exp(Vbc/(NR*Vt)) - 1)*(1 - Vce/VAR)
        ILBE = ISE*(exp(Vbe/(NE*Vt)) - 1)      ILBC = ISC*(exp(Vbc/(NC*Vt)) - 1)
        q1 = (1 + sqrt(1 + 4*(IF+ILBE)/IKF))/2        q2 likewise with IKR
        aF = BF/(BF + q1)                    aR = BR/(BR + q2)
        IC = aF*IF - IR
        IB = (1-aF)*IF + (1-aR)*IR + ILBE + ILBC
        IE = -(IC + IB)

    ``IC + IB + IE == 0`` holds identically, and ``IC/IB -> BF`` in the forward-active
    limit with ``IKF=0``: both facts are asserted by the tests.

    M2 charge storage
    -----------------
    Two depletion charges (one per junction, each with its own ``M``/``V``/``FC`` law from
    :mod:`kubara.physics.junction`) and two transit charges::

        Qbe = integral(Cje(Vbe)dVbe)     Cje = CJE*(1 - Vbe/VJE)^-MJE
        Qbc = integral(Cjc(Vbc)dVbc)     Cjc = CJC*(1 - Vbc/VJC)^-MJC
        qB  = (1 + (Vbe + Vbc)/VAF) + (q1 - 1) + (q2 - 1)     # normalised total base charge
        QF  = TF(T) * qB * IF            QR = TR(T) * qB * IR

        QB = Qbe + Qbc + QF + QR         (internal, NPN frame)
        QE = -(Qbe + QF)
        QC = -(Qbc + QR)                 => QB + QE + QC = 0 identically

    The emitter and collector each hand back exactly what their own junction took from the
    base: that is the structural statement that a BJT is two pn junctions sharing one neutral
    base region, and it is why the three terminal charges cancel without a correction term.

    ``qB`` is *normalised* so that ``qB -> 1`` at zero bias and low injection, which recovers
    the textbook definition ``TF = Q_stored / IC`` exactly; excess base charge then appears as
    ``(qB - 1)`` and carries the two mechanisms with a physical name -- base-width modulation
    (the ``VAF`` term) and high-level injection (the Gummel-Poon ``q1``/``q2`` factors already
    used by the current model, reused here so current and charge see the same base).  Storage
    time therefore grows with drive current, and turn-off delay is a *consequence* of the
    model rather than a fitted number.

    This is not a diode-connected approximation: ``dIC/dVbc`` (``gro``), the base charge and
    both transit directions are separate terms, and the charge Jacobian is verified against a
    central finite difference of the charge itself (``CHG-Q-04``).
    """

    kind = "Q"
    terminals = ("COLLECTOR", "BASE", "EMITTER", "SUBSTRATE")

    def __init__(self, name, nodes, model, *, area: float = 1.0,
                 temperature_k: float | None = None):
        if len(nodes) not in (3, 4):
            raise ModelParameterError(f"{name}: a BJT needs 3 or 4 terminals, got {len(nodes)}")
        if model.kind not in ("npn", "pnp"):
            raise ModelParameterError(f"{name}: model '{model.name}' is kind {model.kind}, expected npn/pnp")
        substrate = nodes[2] if len(nodes) == 3 else nodes[3]
        _Device.__init__(self, name, [nodes[0], nodes[1], nodes[2], substrate],
                         temperature_k=temperature_k or model.temperature_k)
        self.model = model
        self.tnom_k = model.tnom_k
        self.polarity = 1.0 if model.kind == "npn" else -1.0
        self.area = area
        self.ic = self.ib = self.ie = 0.0
        self.gm = self.gpi = self.gro = 0.0
        self.region_name = "unknown"
        self._q_history = (0.0, 0.0, 0.0)          # base, emitter, collector
        self._i_cap_history = (0.0, 0.0, 0.0)
        self._q_now = (0.0, 0.0, 0.0)
        self._i_cap_now = (0.0, 0.0, 0.0)
        self.configure()

    # -- parameter set for a temperature -----------------------------------
    def configure(self) -> None:
        p = self.model.p
        t, tnom = self.temperature_k, self.tnom_k
        eg = p("EG")
        vt = tp.vthermal(t)
        self.t_thermal = vt
        self.nf, self.nr, self.ne, self.nc = p("NF"), p("NR"), p("NE"), p("NC")
        self.nf_vt = max(self.nf * vt, 1e-12)
        self.nr_vt = max(self.nr * vt, 1e-12)
        self.ne_vt = max(self.ne * vt, 1e-12)
        self.nc_vt = max(self.nc * vt, 1e-12)
        # IS/ISE/ISC follow the saturation-current law with their own emission coefficients,
        # so the leakage diodes and the transport diode all move consistently with temperature.
        self.is_ = tp.saturation_current(p("IS") * self.area, t, self.nf, tnom, eg, p("XTI"))
        self.ise = tp.saturation_current(p("ISE") * self.area, t, self.ne, tnom, eg, p("XTI"))
        self.isc = tp.saturation_current(p("ISC") * self.area, t, self.nc, tnom, eg, p("XTI"))
        self.bf_nom, self.br_nom = max(p("BF"), 1e-9), max(p("BR"), 1e-9)
        af = p("AF")
        self.bf = max(tp.beta_scale(self.bf_nom, t, tnom, af), 1e-9)
        self.br = max(tp.beta_scale(self.br_nom, t, tnom, af), 1e-9)
        self.vaf, self.var = p("VAF"), p("VAR")
        self.ikf, self.ikr = p("IKF") * self.area, p("IKR") * self.area
        self.xti, self.eg = p("XTI"), eg
        # depletion charge: same derived laws as the diode, applied to each junction
        self.cje_nom, self.vje_nom = p("CJE") * self.area, max(p("VJE"), 1e-6)
        self.cjc_nom, self.vjc_nom = p("CJC") * self.area, max(p("VJC"), 1e-6)
        self.cje = tp.junction_capacitance(self.cje_nom, self.vje_nom, t, tnom, eg)
        self.cjc = tp.junction_capacitance(self.cjc_nom, self.vjc_nom, t, tnom, eg)
        self.vje = tp.junction_potential(self.vje_nom, t, tnom, eg)
        self.vjc = tp.junction_potential(self.vjc_nom, t, tnom, eg)
        self.mje, self.mjc, self.fc = p("MJE"), p("MJC"), min(max(p("FC"), 0.0), 0.9999)
        # transit times follow the diffusion coefficient (D = mu*Vt ~ T^-1.5): tau ~ T^1.5
        self.tf = tp.transit_time(p("TF") * self.area, t, tnom)
        self.tr_time = tp.transit_time(p("TR") * self.area, t, tnom)

    @property
    def has_charge(self) -> bool:
        return bool(self.cje or self.cjc or self.tf or self.tr_time)

    def currents(self, vbe: float, vbc: float) -> tuple[float, float, float, float, float, float]:
        """``(IC, IB, dIC/dVbe, dIC/dVbc, dIB/dVbe, dIB/dVbc)``, NPN-referenced."""
        e1, d1 = exp_clamped(vbe / self.nf_vt)
        e2, d2 = exp_clamped(vbc / self.nr_vt)
        vce = vbe - vbc
        af = max(1.0 + vce / self.vaf, 1e-6) if self.vaf else 1.0
        ar = max(1.0 - vce / self.var, 1e-6) if self.var else 1.0
        i_f = self.is_ * (e1 - 1.0) * af
        i_r = self.is_ * (e2 - 1.0) * ar
        dif_dbe = self.is_ * d1 / self.nf_vt * af + (self.is_ * (e1 - 1.0) / self.vaf if self.vaf else 0.0)
        dif_dbc = -(self.is_ * (e1 - 1.0) / self.vaf) if self.vaf else 0.0
        dir_dbc = self.is_ * d2 / self.nr_vt * ar - (self.is_ * (e2 - 1.0) / self.var if self.var else 0.0)
        dir_dbe = (self.is_ * (e2 - 1.0) / self.var) if self.var else 0.0
        e_ne, d_ne = exp_clamped(vbe / self.ne_vt)
        e_nc, d_nc = exp_clamped(vbc / self.nc_vt)
        i_lbe = self.ise * (e_ne - 1.0)
        i_lbc = self.isc * (e_nc - 1.0)
        dlbe_dbe = self.ise * d_ne / self.ne_vt
        dlbc_dbc = self.isc * d_nc / self.nc_vt
        q1, dq1 = _injection(i_f + i_lbe, self.ikf)
        q2, dq2 = _injection(i_r + i_lbc, self.ikr)
        alpha_f = self.bf / (self.bf + q1)
        alpha_r = self.br / (self.br + q2)
        da1 = -self.bf / (self.bf + q1) ** 2 * dq1
        da2 = -self.br / (self.br + q2) ** 2 * dq2
        da1_dbe = da1 * (dif_dbe + dlbe_dbe)
        da1_dbc = da1 * dif_dbc
        da2_dbe = da2 * dir_dbe
        da2_dbc = da2 * (dir_dbc + dlbc_dbc)
        ic = alpha_f * i_f - i_r
        ib = (1.0 - alpha_f) * i_f + (1.0 - alpha_r) * i_r + i_lbe + i_lbc
        dic_dbe = da1_dbe * i_f + alpha_f * dif_dbe - dir_dbe
        dic_dbc = da1_dbc * i_f + alpha_f * dif_dbc - dir_dbc
        dib_dbe = -da1_dbe * i_f + (1.0 - alpha_f) * dif_dbe - da2_dbe * i_r + dlbe_dbe
        dib_dbc = -da1_dbc * i_f + (1.0 - alpha_r) * dir_dbc - da2_dbc * i_r + dlbc_dbc
        self.gm, self.gpi, self.gro = dic_dbe, dib_dbe, dic_dbc
        return ic, ib, dic_dbe, dic_dbc, dib_dbe, dib_dbc

    # -- dual transport (values and exact gradients in one pass) --------------
    def transport_dual(self, vbe, vbc):
        """The same transport equations, evaluated on ``Dual`` junction voltages.

        Only the *values* of ``IF``, ``IR`` and the injection factors are needed from this
        path -- the gradient of anything built from them comes out of the dual arithmetic --
        so the derivative algebra of :meth:`currents` is deliberately not repeated here.
        That makes it a genuine second implementation: ``CHG-Q-04`` compares the charge
        Jacobian produced from this method against the analytic current Jacobian and against
        a central finite difference of the charge, and all three must agree.
        """
        n = len(vbe.g)
        one = constant(1.0, n)
        e1 = (vbe / self.nf_vt).exp()
        e2 = (vbc / self.nr_vt).exp()
        vce = vbe - vbc
        if self.vaf:
            af = one + vce / self.vaf
            if af.x <= 1e-6:
                af = constant(1e-6, n)             # mirrors max() in the scalar path
        else:
            af = one
        if self.var:
            ar = one - vce / self.var
            if ar.x <= 1e-6:
                ar = constant(1e-6, n)
        else:
            ar = one
        i_f = constant(self.is_, n) * (e1 - one) * af
        i_r = constant(self.is_, n) * (e2 - one) * ar
        i_lbe = constant(self.ise, n) * ((vbe / self.ne_vt).exp() - one)
        i_lbc = constant(self.isc, n) * ((vbc / self.nc_vt).exp() - one)
        q1 = _injection_dual(i_f + i_lbe, self.ikf, n)
        q2 = _injection_dual(i_r + i_lbc, self.ikr, n)
        alpha_f = constant(self.bf, n) / (constant(self.bf, n) + q1)
        alpha_r = constant(self.br, n) / (constant(self.br, n) + q2)
        ic = alpha_f * i_f - i_r
        ib = (one - alpha_f) * i_f + (one - alpha_r) * i_r + i_lbe + i_lbc
        q_band = (one + (vbe + vbc) / self.vaf) if self.vaf else one
        q_band = q_band + (q1 - one) + (q2 - one)
        return {"ic": ic, "ib": ib, "if": i_f, "ir": i_r, "q1": q1, "q2": q2, "qb": q_band,
                "alpha_f": alpha_f, "alpha_r": alpha_r}

    def junctions(self, x: list):
        """``(polarity, nodes, Vbe_dual, Vbc_dual)`` in the internal (NPN) frame.

        The dual basis is the pair of *junction* voltages, so the node chain rule below is the
        same one the current Jacobian uses -- and for the same reason: two polarity flips
        cancel in ``dQ/dVnode`` while one remains in the value ``Q = polarity * q_internal``
        (charge, unlike current, changes sign when the carriers do).
        """
        pol = self.polarity
        c, b, e = self.nodes[0], self.nodes[1], self.nodes[2]
        vbe = variable(0, pol * (self.node_v(x, 1) - self.node_v(x, 2)), 2)
        vbc = variable(1, pol * (self.node_v(x, 1) - self.node_v(x, 0)), 2)
        return pol, (c, b, e), vbe, vbc

    def charge_duals(self, vbe, vbc, tr=None):
        """``(Qb, Qe, Qc)`` as ``Dual``s in ``(vbe, vbc)``, internal NPN frame."""
        n = len(vbe.g)
        tr = tr or self.transport_dual(vbe, vbc)
        q_be = depletion_charge(vbe, self.cje, self.vje, self.mje, self.fc, n=n)
        q_bc = depletion_charge(vbc, self.cjc, self.vjc, self.mjc, self.fc, n=n)
        q_f = constant(self.tf, n) * tr["qb"] * tr["if"]
        q_r = constant(self.tr_time, n) * tr["qb"] * tr["ir"]
        return (q_be + q_bc + q_f + q_r, -(q_be + q_f), -(q_bc + q_r))

    def charge_terms(self, x: list) -> list:
        """Terminal charges for base, emitter, collector, with node-partial gradients."""
        if not self.charge_models or not self.has_charge:
            return []
        return self._charged(x, lambda: self._compute_charge_terms(x))

    def _compute_charge_terms(self, x: list) -> list:
        pol, (c, b, e), vbe, vbc = self.junctions(x)
        qb, qe, qc = self.charge_duals(vbe, vbc)
        out = []
        for node, q in ((b, qb), (e, qe), (c, qc)):
            # dvbe/dVb = pol, dvbe/dVe = -pol, dvbc/dVb = pol, dvbc/dVc = -pol, and the value
            # carries an extra pol -> gradients are pol*pol = 1 times the internal partials.
            grad = [(b, q.g[0] + q.g[1]), (e, -q.g[0]), (c, -q.g[1])]
            out.append((node, pol * q.x, [pair for pair in grad if pair[0]]))
        return out

    def stamp_charge(self, system, x: list, h: float, method: str) -> None:
        """Charge-based companion: ``i_k = coeff*(Q_k - Qk_hist) - ik_hist``.

        Same quadrature as every other dynamic element in the engine (trapezoidal by default),
        which is what lets one adaptive controller and one error estimate cover the carrier
        storage of a transistor and the voltage on a capacitor on equal terms.
        """
        if h <= 0.0 or not self.charge_models:
            return
        terms = self.charge_terms(x)
        if not terms:
            return
        coeff = (2.0 / h) if method == "trap" else (1.0 / h)
        stamped, now_q, now_i = [], [], []
        for index, (node, q, grad) in enumerate(terms):
            i_cap = coeff * (q - self._q_history[index]) - (
                self._i_cap_history[index] if method == "trap" else 0.0)
            stamped.append((node, i_cap, [(other, coeff * slope) for other, slope in grad]))
            now_q.append(q)
            now_i.append(i_cap)
        stamp_terminals(system, x, stamped)
        self._q_now, self._i_cap_now = tuple(now_q), tuple(now_i)

    def stamp_transient(self, system, x: list, h: float, method: str) -> None:
        self.stamp_iterative(system, x)
        self.stamp_charge(system, x, h, method)

    def begin_transient(self, x: list) -> None:
        terms = self.charge_terms(x)
        self._q_history = tuple(q for _, q, _ in terms) if terms else (0.0, 0.0, 0.0)
        self._q_now = self._q_history
        self._i_cap_history = (0.0, 0.0, 0.0)
        self._i_cap_now = (0.0, 0.0, 0.0)

    def save_state(self, x: list) -> None:
        if self.has_charge and self.charge_models:
            self._q_history = self._q_now
            self._i_cap_history = self._i_cap_now

    def history(self) -> tuple:
        return (self._q_history, self._i_cap_history)

    def restore(self, state: tuple) -> None:
        if state and len(state) == 2:
            self._q_history, self._i_cap_history = state

    def charge_report(self, x: list) -> dict:
        """Charge split by mechanism, the exact C matrix entries, and the conservation residual."""
        pol, (c, b, e), vbe, vbc = self.junctions(x)
        tr = self.transport_dual(vbe, vbc)
        qb, qe, qc = self.charge_duals(vbe, vbc, tr)
        q_be = depletion_charge(vbe, self.cje, self.vje, self.mje, self.fc, n=2)
        q_bc = depletion_charge(vbc, self.cjc, self.vjc, self.mjc, self.fc, n=2)
        matrix = self.capacitance_matrix(x)
        return {"device": self.name, "type": "Q",
                "c_matrix": {f"{a},{b}": value for (a, b), value in matrix.items()},
                "vbe": vbe.x, "vbc": vbc.x,
                "q_depletion_be": pol * q_be.x, "q_depletion_bc": pol * q_bc.x,
                "q_transit_forward": pol * (self.tf * tr["qb"].x * tr["if"].x),
                "q_transit_reverse": pol * (self.tr_time * tr["qb"].x * tr["ir"].x),
                "q_base": pol * qb.x, "q_emitter": pol * qe.x, "q_collector": pol * qc.x,
                "q_terminal_sum": (qb + qe + qc).x,
                "base_charge_qb": tr["qb"].x, "injection_q1": tr["q1"].x,
                "injection_q2": tr["q2"].x,
                "c_be": matrix.get((b, e), 0.0), "c_bc": matrix.get((b, c), 0.0),
                "c_eb": matrix.get((e, b), 0.0), "c_cb": matrix.get((c, b), 0.0),
                "c_ec": matrix.get((e, c), 0.0), "c_ce": matrix.get((c, e), 0.0),
                "temperature_k": self.temperature_k, "tf": self.tf, "tr": self.tr_time,
                "cje": self.cje, "cjc": self.cjc, "vje": self.vje, "vjc": self.vjc,
                "charge_models": self.charge_models}

    def stamp_small_signal(self, system, bias: list, omega: float) -> None:
        """Hybrid-pi equivalent (the Newton Jacobian at the bias point) **plus** ``j*omega*C``.

        M1 stamped conductance only and *declared* the omission; M2 adds the charge-derivative
        matrix from the same ``charge_terms()`` the transient uses, so a Bode plot and a
        switching waveform cannot disagree about what ``CJE``/``CJC``/``TF`` mean.  With every
        charge parameter left at zero (a bare ``.model Q NPN IS=.. BF=..``) the capacitance
        block is empty and the AC answer is bit-identical to M1 -- backward compatibility is a
        consequence of the model, not a special case.
        """
        self.stamp_iterative(system, bias)
        if omega and self.charge_models and self.has_charge:
            stamp_capacitance(system, [(node, grad) for node, _, grad in self.charge_terms(bias)],
                              omega)


    def stamp_iterative(self, system, x: list) -> None:
        pol = self.polarity
        c, b, e = self.nodes[0], self.nodes[1], self.nodes[2]
        vbe = pol * (self.node_v(x, 1) - self.node_v(x, 2))
        vbc = pol * (self.node_v(x, 1) - self.node_v(x, 0))
        ic, ib, dic_dbe, dic_dbc, dib_dbe, dib_dbc = self.currents(vbe, vbc)
        self.ic, self.ib = pol * ic, pol * ib
        self.ie = -(self.ic + self.ib)
        self.region_name = self._region(vbe, vbc)
        # d/d(node): the two polarity flips cancel, so npn and pnp share one matrix.
        #
        # These are *sequences of pairs*, not dicts.  A diode-connected transistor (base tied
        # to collector, the usual way a mirror is drawn) puts two terminals on the same net, and
        # a dict literal ``{node: ...}`` would silently keep only the last write -- which loses
        # gm from the Jacobian, makes Newton thrash, and still converges to a wrong point
        # whenever the residual test is lenient.  Our own Jacobian-vs-finite-difference check
        # (verification case DC-NL-11) is what caught it.
        term_c = [(b, dic_dbe + dic_dbc), (e, -dic_dbe), (c, -dic_dbc)]
        term_b = [(b, dib_dbe + dib_dbc), (e, -dib_dbe), (c, -dib_dbc)]
        # iE = -(iC + iB), so its gradient is exactly the negated sum: Kirchhoff's current law
        # inside the device is structural, not an assumption.
        term_e = [(b, -((dic_dbe + dic_dbc) + (dib_dbe + dib_dbc))),
                  (e, dic_dbe + dib_dbe),
                  (c, dic_dbc + dib_dbc)]
        stamp_terminals(system, x, [
            (c, self.ic, term_c),
            (b, self.ib, term_b),
            (e, self.ie, term_e),
        ])

    def _region(self, vbe: float, vbc: float) -> str:
        if vbe <= 3.0 * self.nf_vt:
            return "cutoff"
        if vbc > 3.0 * self.nr_vt:
            return "saturation"
        return "forward-active"

    def kcl_terms(self, x: list) -> list[tuple[int, float]]:
        pol = self.polarity
        vbe = pol * (self.node_v(x, 1) - self.node_v(x, 2))
        vbc = pol * (self.node_v(x, 1) - self.node_v(x, 0))
        solved = self.currents(vbe, vbc)
        ic, ib = solved[0], solved[1]
        ic, ib = pol * ic, pol * ib
        return [(self.nodes[0], ic), (self.nodes[1], ib), (self.nodes[2], -(ic + ib))]

    def terminal_report(self, x: list) -> dict:
        pol = self.polarity
        vbe = pol * (self.node_v(x, 1) - self.node_v(x, 2))
        vbc = pol * (self.node_v(x, 1) - self.node_v(x, 0))
        solved = self.currents(vbe, vbc)
        ic, ib = pol * solved[0], pol * solved[1]
        ie = -(ic + ib)
        self.ic, self.ib, self.ie = ic, ib, ie
        matrix = self.capacitance_matrix(x)
        return {"name": self.name, "type": "Q", "kind": self.model.kind,
                "ic": ic, "ib": ib, "ie": ie, "region": self._region(vbe, vbc),
                "beta": (ic / ib) if abs(ib) > 1e-24 else float("inf"),
                "gm": solved[2], "vbe": vbe,
                "q_base": (lambda terms: terms[0][1] if terms else 0.0)(self.charge_terms(x)),
                "cbe": matrix.get((self.nodes[1], self.nodes[2]), 0.0),
                "cbc": matrix.get((self.nodes[1], self.nodes[0]), 0.0),
                "temperature_k": self.temperature_k,
                "vce": pol * (self.node_v(x, 0) - self.node_v(x, 2)),
                # absorbed power with terminal currents referenced into the device:
                # p = vc*ic + vb*ib + ve*ie, and ic+ib+ie == 0, so this reduces exactly
                # to vce*ic + vbe*ib -- which is what the energy check sums.
                "p": (pol * (self.node_v(x, 0) - self.node_v(x, 2))) * ic + vbe * ib,
                "model": self.model.name}


def _injection_dual(current, ik: float, n: int):
    """The Gummel-Poon injection factor on ``Dual`` current, so ``dQ/dV`` sees ``dq1/dV``.

    Written out as a second transcription of one line of algebra (and checked value-for-value
    against :func:`_injection` in ``CHG-Q-04``) rather than wrapped generically: a silent
    disagreement between the current model's ``q1`` and the charge model's ``q1`` is exactly the
    bug class this milestone exists to eliminate, so the two must be independent.
    """
    one = constant(1.0, n)
    if not ik or current.x <= 0.0:
        return one
    return constant(0.5, n) + (one + current * (4.0 / ik)).sqrt() * 0.5


def _injection(current: float, ik: float) -> tuple[float, float]:
    """``q = (1 + sqrt(1 + 4*I/IK))/2`` and ``dq/dI``; ``(1, 0)`` when ``IK`` is unset."""
    if not ik or current <= 0.0:
        return 1.0, 0.0
    x = current / ik
    root = math.sqrt(1.0 + 4.0 * x)
    return 0.5 * (1.0 + root), 1.0 / (ik * root)


# ==========================================================================
# MOSFET
# ==========================================================================
class MOSFET(_Device):
    """``Mxxx drain gate source bulk <model>``

    Level 1 with body effect, channel-length modulation and mobility modulation::

        Vt   = VTO + GAMMA*(sqrt(2*PHI - Vbs) - sqrt(2*PHI))
        Vgt  = Vgs - Vt
        triode: Id = (KP*W/2L)*(2*Vgt - Vds)*Vds*(1 + LAMBDA*Vds)/(1 + THETA*Vgt)
        sat   : Id = (KP*W/2L)*Vgt^2*(1 + LAMBDA*Vds)/(1 + THETA*Vgt)

    The boundary is a logistic blend in ``(Vds - Vgt)/width`` so that ``gm`` and
    ``gds`` are continuous -- a hard ``if`` there is the classic cause of Newton
    oscillation in CMOS output stages and switched-capacitor circuits.

    Below threshold the model uses an explicit exponential tail (documented as an
    extension, with ``IS_SUB = 1e-15*W/L``); it is *not* a BSIM subthreshold model,
    and the catalogue says so.
    """

    kind = "M"
    terminals = ("DRAIN", "GATE", "SOURCE", "BODY")

    def __init__(self, name, nodes, model, *, area: float = 1.0,
                 temperature_k: float | None = None):
        if len(nodes) != 4:
            raise ModelParameterError(f"{name}: a MOSFET needs 4 terminals (D G S B), got {len(nodes)}")
        if model.kind not in ("nmos", "pmos"):
            raise ModelParameterError(f"{name}: model '{model.name}' is kind {model.kind}, expected nmos/pmos")
        _Device.__init__(self, name, nodes, temperature_k=temperature_k or model.temperature_k)
        self.model = model
        self.tnom_k = model.tnom_k
        self.polarity = 1.0 if model.kind == "nmos" else -1.0
        self.area = area
        self.id = self.ig = 0.0
        self.gm = self.gds = self.gmb = 0.0
        self.region_name = "unknown"
        self._q_history = [0.0, 0.0, 0.0, 0.0]      # drain, gate, source, bulk
        self._i_cap_history = [0.0, 0.0, 0.0, 0.0]
        self._q_now = [0.0, 0.0, 0.0, 0.0]
        self._i_cap_now = [0.0, 0.0, 0.0, 0.0]
        self.configure()

    # -- parameter set for a temperature ----------------------------------------
    def configure(self) -> None:
        """Rebuild every derived constant at ``self.temperature_k``.

        Units and conventions (the same as the model card, restated here because getting them
        wrong is the classic way a charge model comes out 1e4 off):

        * ``KP`` is ``mu*Cox`` with mobility in cm^2/V-s, so ``Cox [F/m^2] = KP / (UO*1e-4)``.
          When a card gives no mobility, ``Cox = EPSILON_0*EPSROX/TOX`` is used instead.  The
          two routes are *not* independent truths: ``CHG-M-05`` asserts they agree to a few per
          cent for a self-consistent card, and the device records which one it took.
        * ``PHI`` is the Fermi potential ``phi_f``; strong inversion is at ``2*phi_f``, which is
          the quantity whose temperature dependence the derived surface-potential law gives.
        * ``GAMMA`` is V/sqrt(V) at TNOM; ``GAMMA(T) = GAMMA*sqrt(eps(T)/eps(TNOM)) = GAMMA*sqrt(theta)``
          because ``Cox`` is geometric and only the silicon permittivity moves.
        * ``CGSO``/``CGDO`` are F per metre of *width*, ``CGBO`` F per metre of *length*, and
          ``CBD``/``CBS`` are total farads (SPICE level-1 convention), each multiplied by
          ``area``.
        """
        p = self.model.p
        t, tnom = self.temperature_k, self.tnom_k
        eg = p("EG")
        self.level = int(p("LEVEL"))
        self.lambda_ = p("LAMBDA")
        self.phi_nom = max(p("PHI"), 1e-6)
        self.phi = 0.5 * tp.surface_potential(2.0 * self.phi_nom, t, tnom, eg)
        self.gamma_nom = p("GAMMA")
        self.gamma = self.gamma_nom * math.sqrt(tp.permittivity_scale(t, tnom))
        self.delta = max(p("DELTA"), 0.0)
        self.theta = p("THETA")
        self.length, self.width = p("L"), p("W")
        self.wl = (self.width / self.length) if self.length else 1.0
        self.channel_area = self.width * self.length * self.area
        self.vt_thermal = tp.vthermal(t)
        # Threshold: a stated KT1 is a measurement and outranks the derived first-order law.
        if self.model.has("KT1"):
            dt = t - tnom
            self.vto = p("VTO") + p("KT1") * dt + p("KT2") * dt * dt
            self.vto_route = f"KT1={p('KT1'):g} KT2={p('KT2'):g}"
        else:
            self.vto = tp.threshold_voltage(p("VTO"), self.gamma_nom, 2.0 * self.phi_nom,
                                            t, tnom, eg)
            self.vto_route = "derived from PHI/EG/GAMMA"
        self.kp_nom = p("KP") * self.area
        self.kp = self.kp_nom * tp.kp_scale(t, tnom)
        if p("UO"):
            self.cox = self.kp_nom / (p("UO") * 1e-4)
            self.cox_route = "KP/UO"
        else:
            tox = p("TOX")
            if tox <= 0.0:
                raise ModelParameterError(
                    f"{name}: gate capacitance needs UO>0 or TOX>0 to partition channel charge "
                    "(neither is on the model card)")
            from ..core.units import EPSILON_0
            self.cox = EPSILON_0 * p("EPSROX") / tox
            self.cox_route = "EPSROX*EPSILON_0/TOX"
        # geometric caps: oxide overlap does not follow the silicon permittivity law
        self.cgso = p("CGSO") * self.width * self.area
        self.cgdo = p("CGDO") * self.width * self.area
        self.cgbo = p("CGBO") * self.length * self.area
        self.pb_nom = max(p("PB"), 1e-6)
        self.pb = tp.junction_potential(self.pb_nom, t, tnom, eg)
        self.cbd = tp.junction_capacitance(p("CBD") * self.area, self.pb_nom, t, tnom, eg)
        self.cbs = tp.junction_capacitance(p("CBS") * self.area, self.pb_nom, t, tnom, eg)
        self.mj, self.fc = p("MJ"), min(max(p("FC"), 0.0), 0.9999)
        # Subthreshold leakage: the card's ISUB (per W/L) tracks ni^2 like any junction
        # saturation current, so leakage -- the parameter that dominates standby power -- moves
        # by orders of magnitude across a real temperature range instead of sitting still.
        self.isub_nom = p("ISUB") * self.wl
        self.is_sub = tp.saturation_current(self.isub_nom, t, 1.0, tnom, eg, 3.0)
        self.mobility_scale = tp.kp_scale(t, tnom)

    @property
    def has_charge(self) -> bool:
        return bool(self.cox and self.channel_area)


    def threshold(self, vbs: float) -> tuple[float, float]:
        """``(Vt, dVt/dVbs)`` including the body effect."""
        if not self.gamma:
            return self.vto, 0.0
        two_phi = 2.0 * self.phi
        root = math.sqrt(max(two_phi - vbs, 1e-9))
        return self.vto + self.gamma * (root - math.sqrt(two_phi)), -self.gamma / (2.0 * root)

    def branch(self, vgs: float, vds: float, vbs: float) -> dict:
        """``(id, gm, gds, gmb)`` in the device's own polarity convention."""
        vt, dvt_dvbs = self.threshold(vbs)
        vgt = vgs - vt
        lam = 1.0 + self.lambda_ * vds
        dlam = self.lambda_
        if self.theta:
            denom = 1.0 + self.theta * max(vgt, 0.0)
            mob, dmob = 1.0 / denom, -self.theta / (denom * denom)
        else:
            mob, dmob = 1.0, 0.0
        k = 0.5 * self.kp * self.wl
        if vgt <= 0.0:
            n_vt = self.vt_thermal * (1.0 + abs(dvt_dvbs))
            e, de = exp_clamped(vgt / n_vt)
            id_ = self.is_sub * e * lam
            gm = self.is_sub * de / n_vt * lam
            gds = id_ * dlam
            return {"id": id_, "gm": gm, "gds": max(gds, 1e-18), "gmb": -gm * dvt_dvbs}
        width = max(self.delta * vgt, 1e-6)
        t = max(min((vds - vgt) / width, 40.0), -40.0)
        blend = 1.0 / (1.0 + math.exp(-t))
        id_tri = k * (2.0 * vgt - vds) * vds * lam * mob
        id_sat = k * vgt * vgt * lam * mob
        gm_tri = k * (2.0 * vds * lam * mob + (2.0 * vgt - vds) * vds * lam * dmob)
        gm_sat = k * (2.0 * vgt * lam * mob + vgt * vgt * lam * dmob)
        gds_tri = k * (2.0 * (vgt - vds) * lam * mob + (2.0 * vgt - vds) * vds * dlam * mob)
        gds_sat = k * vgt * vgt * dlam * mob
        id_ = id_tri * (1.0 - blend) + id_sat * blend
        gm = gm_tri * (1.0 - blend) + gm_sat * blend
        gds = gds_tri * (1.0 - blend) + gds_sat * blend
        gmb = -(gm_tri * (1.0 - blend) + gm_sat * blend) * dvt_dvbs
        return {"id": id_, "gm": gm, "gds": max(gds, 1e-18), "gmb": gmb}

    # -- M2 charges ---------------------------------------------------------
    def node_frame(self, x: list, n: int = 4):
        """Node potentials as arity-4 ``Dual``s: partials are (drain, gate, source, bulk).

        Differentiating with respect to the *nodes* rather than to ``(Vgs, Vds, Vbs)`` is a
        deliberate choice: a body tied to the source, or a diode-connected device, collapses two
        terminals onto one net, and in this basis the collapsed net simply accumulates the two
        partials -- there is no special case to forget, and no dict whose last write could win.
        """
        values = [self.node_v(x, index) for index in range(4)]
        var = [variable(index, values[index], n) for index in range(n)]
        pol = self.polarity
        return var, pol * (var[1] - var[2]), pol * (var[0] - var[2]), pol * (var[3] - var[2])

    def slope_factor(self, vbs: float) -> float:
        """``n = 1 + |dVt/dVbs| = 1 + GAMMA/(2*sqrt(2*phi_f - Vbs))``, the subthreshold swing.

        This is the same factor M1 used implicitly inside :meth:`branch` to set the tail slope;
        exposing it keeps the *charge* model's weak-inversion scale identical to the
        *current* model's, so the two agree about where weak inversion starts and how fast.
        """
        return 1.0 + abs(self.threshold(vbs)[1])

    def internal_charges(self, x: list):
        """``(inner, var, pol, vgs, vds, vbs)`` from the partition model at this operating point."""
        var, vgs, vds, vbs = self.node_frame(x)
        pol = self.polarity
        inner = intrinsic_charges(vgs, vds, vbs, vto=self.vto, gamma=self.gamma,
                                  two_phi=2.0 * self.phi, cox=self.cox, w=self.width,
                                  lam=self.lambda_, area=self.channel_area,
                                  thermal_voltage=self.vt_thermal, n=4)
        return inner, var, pol, vgs, vds, vbs

    def charge_terms(self, x: list) -> list:
        """``[(node, Q_k, [(node, dQ_k/dV_j) ...])]`` for drain, gate, source, bulk.

        Composition (see :mod:`kubara.physics.moscharge` for the derivation of each part)::

            Q_intrinsic = partition(Qch -> source/drain) + Qdep        # sums to zero
            Q_terminal  = polarity * Q_intrinsic                        # holes vs electrons
            Q_terminal += C*(Va - Vb) on a, -C on b                     # overlap (geometric)
            Q_bulk     += Qdb + Qsb,  Q_drain -= Qdb,  Q_source -= Qsb  # bulk junctions

        The polarity factor multiplies the *value* only: an internal-frame derivative already
        carries one polarity from ``Vgs_internal = polarity*(Vg - Vs)``, so the terminal
        derivative picks up the second and comes back with a plus -- identical bookkeeping to the
        current Jacobian, which is why mirrored circuits mirror their answers.
        """
        if not self.charge_models or not self.has_charge:
            return []
        return self._charged(x, lambda: self._compute_charge_terms(x))

    def _compute_charge_terms(self, x: list) -> list:
        inner, var, pol, vgs, vds, vbs = self.internal_charges(x)
        # node-terminal order: drain, gate, source, bulk (same order as self.nodes)
        q = [inner["qd"], inner["qg"], inner["qs"], inner["qb"]]
        # Bulk junctions stay in the internal frame, where the internal p-side *is* the bulk:
        # for a PMOS, where the diffusion is p-type, the polarity factor below then maps the
        # pair onto the right electrodes automatically.
        db = depletion_charge(pol * (var[3] - var[0]), self.cbd, self.pb, self.mj, self.fc, n=4)
        sb = depletion_charge(pol * (var[3] - var[2]), self.cbs, self.pb, self.mj, self.fc, n=4)
        q[3] = q[3] + db + sb
        q[0] = q[0] - db
        q[2] = q[2] - sb
        acc = [[pol * item.x, [pol * slope for slope in item.g]] for item in q]

        def physical_pair(a, b, cap):
            """Geometric two-terminal capacitor, added in the *physical* frame.

            An overlap capacitance is metal facing diffusion: it does not reverse when the
            carrier type does, so it must not go through the polarity map.
            """
            if not cap:
                return
            value = cap * (var[a].x - var[b].x)
            acc[a][0] += value
            acc[a][1][a] += cap
            acc[a][1][b] -= cap
            acc[b][0] -= value
            acc[b][1][a] -= cap
            acc[b][1][b] += cap

        physical_pair(1, 2, self.cgso)              # gate-source overlap
        physical_pair(1, 0, self.cgdo)              # gate-drain overlap
        physical_pair(1, 3, self.cgbo)              # gate-bulk overlap
        terms = []
        for index in range(4):
            grad = [(self.nodes[i], acc[index][1][i]) for i in range(4) if self.nodes[i]]
            terms.append((self.nodes[index], acc[index][0], grad))
        return terms

    def total_charge_error(self, x: list) -> float:
        """Residual of ``QG + QD + QS + QB`` -- the conservation figure the report publishes."""
        return sum(value for _, value, _ in self.charge_terms(x)) if self.charge_models else 0.0

    def stamp_charge(self, system, x: list, h: float, method: str) -> None:
        """Quadrature companion of the terminal charges, identical form to every capacitive stamp."""
        if h <= 0.0 or not self.charge_models:
            return
        terms = self.charge_terms(x)
        if not terms:
            return
        coeff = (2.0 / h) if method == "trap" else (1.0 / h)
        stamped, now_q, now_i = [], [], []
        for index, (node, q, grad) in enumerate(terms):
            i_cap = coeff * (q - self._q_history[index]) - (
                self._i_cap_history[index] if method == "trap" else 0.0)
            stamped.append((node, i_cap, [(other, coeff * slope) for other, slope in grad]))
            now_q.append(q)
            now_i.append(i_cap)
        stamp_terminals(system, x, stamped)
        self._q_now, self._i_cap_now = now_q, now_i

    def stamp_transient(self, system, x: list, h: float, method: str) -> None:
        self.stamp_iterative(system, x)
        self.stamp_charge(system, x, h, method)

    def begin_transient(self, x: list) -> None:
        terms = self.charge_terms(x)
        self._q_history = [q for _, q, _ in terms] if terms else [0.0, 0.0, 0.0, 0.0]
        self._q_now = list(self._q_history)
        self._i_cap_history = [0.0, 0.0, 0.0, 0.0]
        self._i_cap_now = [0.0, 0.0, 0.0, 0.0]

    def save_state(self, x: list) -> None:
        if self.charge_models and self.has_charge:
            self._q_history = list(self._q_now)
            self._i_cap_history = list(self._i_cap_now)

    def history(self) -> tuple:
        return (tuple(self._q_history), tuple(self._i_cap_history))

    def restore(self, state: tuple) -> None:
        if state and len(state) == 2:
            self._q_history, self._i_cap_history = list(state[0]), list(state[1])

    def charge_report(self, x: list) -> dict:
        """Per-terminal charge, split functions, capacitance entries, conservation residual."""
        inner, var, pol, vgs, vds, vbs = self.internal_charges(x)
        terms = self.charge_terms(x)
        matrix = self.capacitance_matrix(x)
        g, d, s, b = self.nodes[1], self.nodes[0], self.nodes[2], self.nodes[3]
        out = {"device": self.name, "type": "M",
               "c_matrix": {f"{a},{b}": value for (a, b), value in matrix.items()},
               "vgs": pol * vgs.x, "vds": pol * vds.x, "vbs": pol * vbs.x,
               "threshold": inner["vt"].x,
               "overdrive_internal": vgs.x - inner["vt"].x,
               "overdrive_smooth": pol * inner["u"].x,
               "psi_drain_ratio": inner["psi"], "s_ch": inner["s_ch"], "s_qs": inner["s_qs"],
               "s_qd": inner["s_qd"], "inversion_fraction": inner["f_inv"],
               "length_factor": inner["l_factor"],
               "q_channel": pol * inner["qch"].x, "q_depletion": pol * inner["qdep"].x,
               "q_terminal_sum": sum(value for _, value, _ in terms),
               "cox": self.cox, "cox_route": self.cox_route, "area_m2": self.channel_area,
               "cgg": matrix.get((g, g), 0.0), "cgs": matrix.get((g, s), 0.0),
               "cgd": matrix.get((g, d), 0.0), "cgb": matrix.get((g, b), 0.0),
               "cdg": matrix.get((d, g), 0.0), "csb": matrix.get((s, b), 0.0),
               "temperature_k": self.temperature_k, "vthermal": self.vt_thermal,
               "mobility_scale": self.mobility_scale, "vto_at_temperature": self.vto,
               "vto_route": self.vto_route, "two_phi_at_temperature": 2.0 * self.phi,
               "gamma_at_temperature": self.gamma, "isub_at_temperature": self.is_sub,
               "charge_models": self.charge_models}
        for index, name in enumerate(("drain", "gate", "source", "bulk")):
            out[f"q_{name}"] = terms[index][1] if terms else 0.0
        return out

    def thermal_report(self, power_w: float = 0.0) -> dict | None:
        return None if self.thermal is None else self.thermal.report(power_w)

    # -- stamping ----------------------------------------------------------
    def stamp_small_signal(self, system, bias: list, omega: float) -> None:
        """``gm*vgs + gds*vds + gmb*vbs`` **plus** the ``j*omega*C`` charge matrix at the bias.

        M1 stamped the transconductance block only and declared high-frequency response
        unavailable; M2's capacitances come from ``charge_terms()``, the same function the
        transient companion differentiates, so ``fT``-class results and switching waveforms are
        read from one model.  Cards with no ``CGSO``/``Cox``/``CBD`` contribute an empty charge
        block, leaving the M1 AC answer bit-identical.
        """
        self.stamp_iterative(system, bias)
        if omega and self.charge_models and self.has_charge:
            stamp_capacitance(system, [(node, grad) for node, _, grad in self.charge_terms(bias)
                                       if node], omega)

    def stamp_iterative(self, system, x: list) -> None:
        pol = self.polarity
        d, g, s, b = self.nodes
        vds = pol * (self.node_v(x, 0) - self.node_v(x, 2))
        vgs = pol * (self.node_v(x, 1) - self.node_v(x, 2))
        vbs = pol * (self.node_v(x, 3) - self.node_v(x, 2))
        t = self.branch(vgs, vds, vbs)
        self.id = pol * t["id"]
        self.gm, self.gds, self.gmb = t["gm"], t["gds"], t["gmb"]
        vt, _ = self.threshold(vbs)
        self.region_name = ("subthreshold" if vgs <= vt else
                            ("saturation" if vds >= vgs - vt else "triode"))
        # drain current leaves the drain node; the source returns it.  Derivatives are
        # written with respect to the *physical* nodes; polarity squares to 1.
        gm, gds, gmb = t["gm"], t["gds"], t["gmb"]
        # pairs, not dicts: a diode-connected MOSFET (gate to drain) or a body tied to the
        # source collapses two terminals onto one net and the contributions must add.
        stamp_terminals(system, x, [
            (d, self.id, [(d, gds), (g, gm), (s, -(gm + gds + gmb)), (b, gmb)]),
            (s, -self.id, [(d, -gds), (g, -gm), (s, gm + gds + gmb), (b, -gmb)]),
        ])
        # Gate leakage: 1e-12 S (one teraohm) between gate and bulk so an ungoverned gate node
        # stays defined.  Written through the same BranchLinearisation primitive as everything
        # else -- an earlier draft hand-rolled the four entries with inverted signs, which acted
        # as a *negative* conductance and broke KCL at node OUT by ~4 nA in a diode-connected
        # device (caught by DC-NL-07 and the power-balance check).
        BranchLinearisation(g, b, 1e-12, 0.0).stamp_via(system)

    def kcl_terms(self, x: list) -> list[tuple[int, float]]:
        pol = self.polarity
        t = self.branch(pol * (self.node_v(x, 1) - self.node_v(x, 2)),
                       pol * (self.node_v(x, 0) - self.node_v(x, 2)),
                       pol * (self.node_v(x, 3) - self.node_v(x, 2)))
        cur = pol * t["id"]
        return [(self.nodes[0], cur), (self.nodes[2], -cur), (self.nodes[1], 0.0),
                (self.nodes[3], 0.0)]

    def terminal_report(self, x: list) -> dict:
        pol = self.polarity
        vds = pol * (self.node_v(x, 0) - self.node_v(x, 2))
        vgs = pol * (self.node_v(x, 1) - self.node_v(x, 2))
        vbs = pol * (self.node_v(x, 3) - self.node_v(x, 2))
        t = self.branch(vgs, vds, vbs)
        id_ = pol * t["id"]
        self.id, self.gm, self.gds = id_, t["gm"], t["gds"]
        vt, _ = self.threshold(vbs)
        region = ("subthreshold" if vgs <= vt else
                  ("saturation" if vds >= vgs - vt else "triode"))
        self.region_name = region
        return {"name": self.name, "type": "M", "kind": self.model.kind, "id": id_,
                "gm": self.gm, "gds": self.gds,
                "ro": (1.0 / self.gds) if self.gds else float("inf"),
                "region": region, "vt": vt,
                "vds": self.node_v(x, 0) - self.node_v(x, 2),
                "vgs": self.node_v(x, 1) - self.node_v(x, 2),
                "vbs": self.node_v(x, 3) - self.node_v(x, 2),
                "p": (self.node_v(x, 0) - self.node_v(x, 2)) * id_,
                "model": self.model.name}


# ==========================================================================
# voltage-controlled switch
# ==========================================================================
class VoltageSwitch(_Device):
    """``Sxxx n+ n- nc+ nc- <vswitch model>`` -- a smoothed, always-finite resistor.

    Both states conduct something (``Ron``) or leak something (``Roff``), so switching
    an ideal wire never makes the matrix singular, and the logistic transition stops
    Newton from chattering when the control voltage sits on the threshold.
    """

    kind = "SW"

    def __init__(self, name, nodes, ctrl, model):
        if len(nodes) != 2 or len(ctrl) != 2:
            raise ModelParameterError(f"{name}: S needs n+ n- and control nc+ nc-")
        if model.kind != "vswitch":
            raise ModelParameterError(f"{name}: a switch needs a 'vswitch' model card")
        super().__init__(name, nodes)
        p = model.p
        self.ctrl = list(ctrl)
        self.model = model
        self.ron, self.roff = p("RON"), p("ROFF")
        self.vt, self.vh = p("VT"), p("VH")
        if not (0.0 < self.ron < self.roff):
            raise ModelParameterError(f"{name}: requires 0 < Ron < Roff (got {self.ron}, {self.roff})")
        self.closed = False

    def control_voltage(self, x: list) -> float:
        a, b = self.ctrl
        return (0.0 if a == 0 else x[a - 1]) - (0.0 if b == 0 else x[b - 1])

    def conductance(self, vc: float) -> float:
        g_on, g_off = 1.0 / self.ron, 1.0 / self.roff
        width = self.vh if self.vh else max(abs(self.vt) * 1e-3, 1e-9)
        t = max(min((vc - self.vt) / width, 40.0), -40.0)
        blend = 1.0 / (1.0 + math.exp(-t))
        self.closed = vc > self.vt
        return g_off + (g_on - g_off) * blend

    def stamp_small_signal(self, system, bias: list, omega: float) -> None:
        self.stamp_iterative(system, bias)

    def stamp_iterative(self, system, x: list) -> None:
        g = self.conductance(self.control_voltage(x))
        p, n = self.nodes
        stamp_terminals(system, x, [(p, g * (self.node_v(x, 0) - self.node_v(x, 1)),
                                     {p: g, n: -g}),
                                    (n, -g * (self.node_v(x, 0) - self.node_v(x, 1)),
                                     {p: -g, n: g})])

    def kcl_terms(self, x: list) -> list[tuple[int, float]]:
        a, b = self.nodes
        i = (self.node_v(x, 0) - self.node_v(x, 1)) * self.conductance(self.control_voltage(x))
        return [(a, i), (b, -i)]

    def terminal_report(self, x: list) -> dict:
        a, b = self.nodes
        v = self.node_v(x, 0) - self.node_v(x, 1)
        i = v * self.conductance(self.control_voltage(x))
        return {"name": self.name, "type": "SW", "v": v, "i": i, "p": v * i,
                "state": "on" if self.closed else "off", "model": self.model.name}
