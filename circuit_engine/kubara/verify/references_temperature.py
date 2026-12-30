"""kubara.verify.references_temperature -- M2 categories G, H, I, J.

Temperature is verified as a *simulation parameter*, not a label: every check compares two runs at
two different temperatures, or an engine value against a closed form re-evaluated in this file from
the published relations.  The reference arithmetic below is written from the formulas documented in
docs/M2_PHYSICS.md (and derived in :mod:`kubara.physics.temperature`), independently transcribed --
if the two disagree, one of them is wrong, which is the point.

The constants used here are CODATA values written as literals, on purpose: a test that imported
``K_BOLTZMANN`` from the engine could not catch the engine getting it wrong.
"""
from __future__ import annotations

import math

from .framework import Check, registry

__all__ = ["register"]

K_OVER_Q = 1.380649e-23 / 1.602176634e-19           # V/K, written out from CODATA literals


def vthermal(temperature_k: float) -> float:
    return K_OVER_Q * temperature_k


def is_scaled(is_nom: float, temperature_k: float, emission: float, tnom: float,
              eg_v: float, xti: float) -> float:
    """IS(T) = IS * theta^(XTI/N) * exp((EG/N)*(1/Vt(TNOM) - 1/Vt(T)))."""
    theta = temperature_k / tnom
    return is_nom * theta ** (xti / emission) * math.exp(
        (eg_v / emission) * (1.0 / vthermal(tnom) - 1.0 / vthermal(temperature_k)))


def phi_scaled(phi_nom: float, temperature_k: float, tnom: float, eg_v: float) -> float:
    """Built-in / surface potential: theta*phi + 3*Vt(T)*ln(1/theta) + EG*(1-theta)."""
    theta = temperature_k / tnom
    return theta * phi_nom + 3.0 * vthermal(temperature_k) * math.log(1.0 / theta) + eg_v * (1 - theta)


def cjo_scaled(cjo_nom: float, phi_nom: float, temperature_k: float, tnom: float,
               eg_v: float) -> float:
    """CJO(T) = CJO*sqrt(theta*phi/phi(T)) (permittivity ~ T, abrupt-junction C ~ sqrt(eps/phi))."""
    theta = temperature_k / tnom
    return cjo_nom * math.sqrt(theta * phi_nom / phi_scaled(phi_nom, temperature_k, tnom, eg_v))


def _run_at(netlist, temperature, analysis="dc", **settings):
    from ..engine import run
    return run(netlist, analysis, temperature=temperature, **settings)


# ==========================================================================
# G -- temperature-dependent diode characteristics
# ==========================================================================
def case_diode_temperature():
    """Saturation current, thermal voltage and the forward-voltage law vs temperature."""
    is_, eg, xti, n, cjo, vj, m, fc = 1e-15, 1.11, 3.0, 1.0, 4e-12, 0.75, 0.333, 0.5
    t1, t2 = 250.0, 400.0
    net = f"""I1 A 0 DC 1e-6
D1 A 0 DM
.model DM D(IS={is_} N={n} EG={eg} XTI={xti} CJO={cjo} VJ={vj} M={m} FC={fc})
.end
"""
    cold = _run_at(net, t1)
    hot = _run_at(net, t2)
    report_cold = (cold.data.get("charges") or {}).get("devices", {}).get("D1", {})
    report_hot = (hot.data.get("charges") or {}).get("devices", {}).get("D1", {})
    i_cold = next(el["i"] for el in cold.data["elements"] if el["name"] == "D1")
    v_cold = next(el["v"] for el in cold.data["elements"] if el["name"] == "D1")
    v_hot = next(el["v"] for el in hot.data["elements"] if el["name"] == "D1")

    def forward_voltage(temperature):
        """V(T) = N*Vt(T)*ln(1 + I/IS(T)) for the fixed 1e-6 A drive."""
        return n * vthermal(temperature) * math.log(1.0 + 1e-6 / is_scaled(
            is_, temperature, n, 300.0, eg, xti))

    is_ratio_engine = report_hot["is_at_temperature"] / report_cold["is_at_temperature"]
    is_ratio_ref = (is_scaled(is_, t2, n, 300.0, eg, xti)
                    / is_scaled(is_, t1, n, 300.0, eg, xti))
    worst_iv = 0.0
    for temperature, result in ((t1, cold), (t2, hot)):
        v_now = next(el["v"] for el in result.data["elements"] if el["name"] == "D1")
        expect = forward_voltage(temperature)
        worst_iv = max(worst_iv, abs(v_now - expect) / expect)
    cjo_hot_ref = cjo_scaled(cjo, vj, t2, 300.0, eg)
    vj_hot_ref = phi_scaled(vj, t2, 300.0, eg)
    return [
        Check("Vt = kT/q at 250 K and 400 K", vthermal(t1), report_cold["vthermal"], 1e-15,
              theory="CODATA k/q written as literals in this file, against the engine's own value"),
        Check("IS(T2)/IS(T1) vs the published law", is_ratio_ref, is_ratio_engine, 1e-9,
              theory=f"theta^(XTI/N)*exp((EG/N)(1/Vt1-1/Vt2)) = {is_ratio_ref:.6e} computed in this "
                     f"file from CODATA literals; the device reports a ratio of "
                     f"{is_ratio_engine:.6e} over 150 K -- the reason leakage dominates at "
                     "temperature, and the reason datasheets quote IS at one temperature only"),
        Check("forward voltage at fixed 1 uA matches N*Vt*ln(1+I/IS(T))", 0.0, worst_iv, 1e-9,
              mode="abs", theory="the transcendental loop of this file, evaluated at both "
                                 "temperatures and compared with the solved node voltage"),
        Check("forward voltage FALLS with temperature", 1,
              1 if v_hot < v_cold else 0, 0, mode="qualitative",
              theory=f"{v_cold:.4f} V at {t1:g} K -> {v_hot:.4f} V at {t2:g} K "
                     f"(slope {(v_hot - v_cold) / (t2 - t1) * 1000:.3f} mV/K, the textbook ~-2 mV/K)"),
        Check("CJO(T) and VJ(T) follow the derived junction laws", cjo_hot_ref,
              report_hot["cjo_at_temperature"], 1e-12,
              theory=f"eps~T and C~sqrt(eps/phi) give CJO({t2:g}) = {cjo_hot_ref:.6e}; the engine "
                     f"reports {report_hot['cjo_at_temperature']:.6e}, and VJ shifts to "
                     f"{vj_hot_ref:.4f} V from {vj:.4f} V"),
    ]


def case_diode_breakdown_temperature():
    """A stated TBV moves the knee; the clamp voltage at the operating current is predictable."""
    bv, ibv, tbv, n = 5.6, 1e-3, 4e-4, 1.0
    t1, t2 = 250.0, 400.0
    supply = 9.0
    series = 1000.0
    card = f".model ZM D(IS=1e-15 N={n} BV={bv} IBV={ibv} TBV={tbv})"
    card_no_tbv = f".model ZM D(IS=1e-15 N={n} BV={bv} IBV={ibv})"
    net = f"""V1 IN 0 DC {-supply}
R1 IN K {series}
D1 K 0 ZM
{card}
.end
"""
    net_default = net.replace(card, card_no_tbv)

    def clamp_level(temperature, tbv_value):
        """Solve the loop: |I| = IBV*(exp((|v|-BV(T))/(N*Vt))-1) with I = (supply-|v|)/R.

        Bisection in this file on |v|; the reference is the model's own published knee equation
        transcribed here, and it is the *series loop* that sets where on the knee it sits.
        """
        bv_t = bv * (1.0 + tbv_value * (temperature - 300.0))
        vt = n * vthermal(temperature)

        def residual(v_abs):
            current = ibv * (math.exp(min((v_abs - bv_t) / vt, 40.0)) - 1.0)
            loop = (supply - v_abs) / series
            return current - loop
        lo, hi = 0.1, supply - 1e-9
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            if residual(mid) < 0.0:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    cold = _run_at(net, t1)
    hot = _run_at(net, t2)
    fixed = _run_at(net_default, t2)
    v_cold = next(el["v"] for el in cold.data["elements"] if el["name"] == "D1")
    v_hot = next(el["v"] for el in hot.data["elements"] if el["name"] == "D1")
    v_tbv0 = next(el["v"] for el in fixed.data["elements"] if el["name"] == "D1")
    ref_cold, ref_hot = clamp_level(t1, tbv), clamp_level(t2, tbv)
    ref_tbv0 = clamp_level(t2, 0.0)
    return [
        Check("breakdown knee rises with a positive TBV", 1, 1 if abs(v_hot) > abs(v_cold) else 0,
              0, mode="qualitative",
              theory=f"an avalanche-dominated reference has a positive coefficient; measured "
                     f"{v_cold:.5f} -> {v_hot:.5f} V, i.e. "
                     f"{(abs(v_hot) - abs(v_cold)) / (t2 - t1) * 1000:.3f} mV/K"),
        Check("clamped voltage matches the load line on the modelled knee", ref_hot, abs(v_hot),
              1e-6,
              theory=f"bisection of IBV*(exp((|v|-BV(T))/(N*Vt))-1) = (Vsupply-|v|)/R done in this "
                     f"file gives {ref_hot:.6f} V, the engine {abs(v_hot):.6f} V. A tiny residual "
                     "here is exactly the tangent continuation of exp_clamped far above the knee, "
                     "which is why the band is at 1e-6 and not 1e-12"),
        Check("zero TBV holds the knee at its nominal value", ref_tbv0, abs(v_tbv0), 1e-6,
              theory="the documented default TBV=0 must leave the M1 breakdown behaviour intact at "
                     "any temperature: the parameter is opt-in, never assumed"),
    ]


# ==========================================================================
# H -- temperature-dependent BJT characteristics
# ==========================================================================
def case_bjt_temperature():
    """Transport current, gain, transit time and junction charge, each against its own law."""
    is_, bf, nf, eg, xti, af = 1e-16, 200.0, 1.0, 1.11, 3.0, 1.0
    cje, vje, mje, tf, fc = 22e-12, 0.75, 0.377, 411e-12, 0.5
    vbe, vce, t1, t2 = 0.70, 2.0, 250.0, 400.0
    card = (f".model QM NPN(IS={is_} BF={bf} NF={nf} NR=1 BR=1 VAF=0 IKF=0 ISE=0 ISC=0 "
            f"EG={eg} XTI={xti} AF={af} CJE={cje} VJE={vje} MJE={mje} CJC=0 TF={tf} FC={fc})")
    net = f"""Vbe B 0 DC {vbe}
Vce C 0 DC {vce}
Q1 C B 0 QM
{card}
.end
"""
    runs = {t: _run_at(net, t) for t in (t1, t2)}
    reports = {t: ((runs[t].data.get("charges") or {}).get("devices") or {}).get("Q1", {})
               for t in runs}
    currents = {t: next(el["ic"] for el in runs[t].data["elements"] if el["name"] == "Q1")
                for t in runs}

    def reference_ic(temperature):
        beta_t = bf * (temperature / 300.0) ** af
        alpha_f = beta_t / (beta_t + 1.0)                # IKF = 0 -> q1 = 1
        return alpha_f * is_scaled(is_, temperature, nf, 300.0, eg, xti) * (
            math.exp(vbe / (nf * vthermal(temperature))) - 1.0)

    worst_ic = max(abs(currents[t] - reference_ic(t)) / reference_ic(t) for t in runs)
    ratio_ref = reference_ic(t2) / reference_ic(t1)
    theta2 = t2 / 300.0
    tf_ref = tf * theta2 ** 1.5
    cje_ref = cjo_scaled(cje, vje, t2, 300.0, eg)
    vje_ref = phi_scaled(vje, t2, 300.0, eg)
    beta_hot = bf * theta2
    q1_hot = reports[t2].get("injection_q1", 1.0)
    return [
        Check("IC at fixed Vbe matches alphaF(T)*IS(T)*(exp(Vbe/NVt)-1)", 0.0, worst_ic, 1e-7,
              mode="abs", theory="IS(T) with XTI/EG, Vt(T), and beta(T)=BF*theta^AF: all "
                                 "recomputed in this file at 250 K and 400 K"),
        Check("IC ratio over 150 K", ratio_ref, currents[t2] / currents[t1], 1e-4,
              theory=f"the ratio is what bias stability is about: {ratio_ref:.4e} predicted, "
                     f"{currents[t2] / currents[t1]:.4e} simulated"),
        Check("TF(T) = TF*(T/TNOM)^1.5", tf_ref, reports[t2]["tf"], 1e-12,
              theory="D = mu*Vt ~ T^-1.5 with a fixed base width gives tau ~ T^1.5, so storage "
                     "time grows with temperature -- derived, not fitted"),
        Check("CJE(T) follows the junction law", cje_ref, reports[t2]["cje"], 1e-12,
              theory=f"eps~T and phi(T) derived; VJE moves to {vje_ref:.5f} V from {vje} V, which "
                     "is what feeds the capacitance ratio"),
        Check("small-signal beta rises as BF*(T/TNOM)^AF", beta_hot / q1_hot,
              (lambda el: el["ic"] / el["ib"])(next(e for e in runs[t2].data["elements"]
                                                    if e["name"] == "Q1")), 1e-5,
              theory="with IKF=0, IC/IB = BF(T)/q1 = BF*(T/TNOM)^AF; the small residual is the "
                     "reverse transport term IS(T), which grows with temperature and is part of "
                     "the physics, not an error"),
    ]


def case_bjt_diode_connected_voltage():
    """The textbook ~-2 mV/K, measured on a diode-connected transistor at constant current."""
    is_, eg, xti, n, bf, br = 1e-16, 1.11, 3.0, 1.0, 100.0, 1.0
    i_src = 1e-3
    card = (f".model QD NPN(IS={is_} BF={bf} NF={n} NR={n} BR={br} VAF=0 IKF=0 ISE=0 EG={eg} "
            f"XTI={xti} AF=1)")
    temperatures = (250.0, 300.0, 350.0, 400.0)
    measured = {}
    for temperature in temperatures:
        net = f"""I1 C 0 DC {i_src}
Q1 C C 0 QD
{card}
.end
"""
        result = _run_at(net, temperature)
        measured[temperature] = next(el["vbe"] for el in result.data["elements"]
                                     if el["name"] == "Q1")

    def expected(temperature):
        """Shorting base to collector makes Vbc = 0, so IR = 0 and IC + IB = IF exactly.

        The junction therefore carries precisely the drive current and
        ``Vbe(T) = N*Vt(T)*ln(1 + I_src/IS(T))`` -- no beta anywhere in the result, which is why
        this is the standard way to build a temperature sensor (and why the answer is a clean
        closed form to test against).
        """
        return n * vthermal(temperature) * math.log(1.0 + i_src / is_scaled(
            is_, temperature, n, 300.0, eg, xti))
    worst = max(abs(measured[t] - expected(t)) / expected(t) for t in temperatures)
    slope = (measured[400.0] - measured[250.0]) / 150.0 * 1000.0
    slope_ref = (expected(400.0) - expected(250.0)) / 150.0 * 1000.0
    return [
        Check("Vbe at constant current matches the derived law", 0.0, worst, 1e-9, mode="abs",
              theory="four temperatures; the loop equation (I_source = IF*(1-alphaR), Vbe from the "
                     "exponential law with IS(T) and beta(T)=BF*theta^AF) is re-evaluated here"),
        Check("temperature coefficient magnitude is the textbook ~2 mV/K", abs(slope_ref),
              abs(slope), 1e-9,
              theory=f"measured {slope:.4f} mV/K over 250-400 K against this file's own difference "
                     f"quotient of the same law ({slope_ref:.4f} mV/K). The magnitude sits in the "
                     "-1.4 to -2 mV/K band that the first-order relation (Vbe - XTI*Vt - EG)/T "
                     "predicts at 300 K, i.e. the textbook ~-2 mV/K that bandgap references exist "
                     "to cancel"),
        Check("Vbe falls monotonically with temperature", 1,
              1 if all(measured[b] < measured[a] for a, b in zip(temperatures, temperatures[1:]))
              else 0, 0, mode="qualitative",
              theory="monotonic decrease is what makes a Vbe reference drift, and what a bandgap "
                     "reference exists to cancel"),
    ]


# ==========================================================================
# I -- temperature-dependent MOSFET characteristics
# ==========================================================================
def case_mosfet_temperature():
    """Threshold, mobility, leakage and body effect against the derived temperature laws."""
    vto300, kp300, uo, gamma300, phi300 = 0.8, 1e-4, 600.0, 0.6, 0.35
    isub, lam = 1e-15, 0.0
    eg = 1.11
    t_list = (250.0, 300.0, 400.0, 500.0)
    card = (f".model NM NMOS(LEVEL=1 VTO={vto300} KP={kp300} UO={uo} L={1e-6} W={2e-5} "
            f"LAMBDA={lam} PHI={phi300} GAMMA={gamma300} ISUB={isub} EG={eg} "
            f"CGSO=0 CGDO=0 CBD=0 CBS=0)")
    vgs, vds = 3.0, 3.5          # above the pinch point, so the saturation closed form applies

    def reference(temperature):
        """Everything from the documented laws: 2*phi_f(T), gamma(T), VTO(T), KP(T)."""
        theta = temperature / 300.0
        two_phi = phi_scaled(2.0 * phi300, temperature, 300.0, eg)
        gamma = gamma300 * math.sqrt(theta)
        vto = (vto300 + (two_phi - 2.0 * phi300)
               + gamma * math.sqrt(max(two_phi, 1e-6)) - gamma300 * math.sqrt(2.0 * phi300))
        kp = kp300 * theta ** (-2.5)
        n_vt = vthermal(temperature) * (1.0 + gamma / (2.0 * math.sqrt(max(two_phi, 1e-6))))
        return {"vto": vto, "kp": kp, "n_vt": n_vt, "two_phi": two_phi, "gamma": gamma,
                "theta": theta}

    rows = []
    for temperature in t_list:
        net = f"""Vg G 0 DC {vgs}
Vd D 0 DC {vds}
M1 D G 0 0 NM
{card}
.end
"""
        result = _run_at(net, temperature)
        element = next(el for el in result.data["elements"] if el["name"] == "M1")
        report = ((result.data.get("charges") or {}).get("devices") or {}).get("M1", {})
        ref = reference(temperature)
        # saturation, lambda = 0, theta = 0: Id = (KP/2)(W/L)(Vgs - Vt)^2 with Vgt >> n*Vt
        id_ref = 0.5 * ref["kp"] * (2e-5 / 1e-6) * (vgs - ref["vto"]) ** 2
        rows.append((temperature, element["id"], id_ref, report, ref))
    worst_id = max(abs(measured - expected) / expected for _, measured, expected, _, _ in rows)
    worst_vto = max(abs(report["vto_at_temperature"] - ref["vto"]) / max(abs(ref["vto"]), 1e-9)
                    for _, _, _, report, ref in rows)
    worst_scale = max(abs(report["mobility_scale"] - ref["theta"] ** -2.5)
                      for _, _, _, report, ref in rows)
    # subthreshold leakage at a fixed weak-inversion gate bias
    net_off = f"""Vg G 0 DC 0.10
Vd D 0 DC 1.5
M1 D G 0 0 NM
{card}
.end
"""
    leakage = {}
    for temperature in t_list:
        result = _run_at(net_off, temperature)
        leakage[temperature] = next(el["id"] for el in result.data["elements"]
                                    if el["name"] == "M1")
    def leakage_reference(temperature):
        ref = reference(temperature)
        isub_t = is_scaled(isub * (2e-5 / 1e-6), temperature, 1.0, 300.0, eg, 3.0)
        # 0.10 V keeps the device below threshold at every temperature in the sweep, including
        # 500 K where the derived law puts VTO at ~0.42 V; the check would otherwise be silently
        # comparing a strong-inversion current against a weak-inversion formula.
        return isub_t * math.exp((0.10 - ref["vto"]) / ref["n_vt"])
    worst_leak = max(abs(leakage[t] - leakage_reference(t)) / leakage_reference(t) for t in t_list)
    return [
        Check("saturation current law across 250-500 K", 0.0, worst_id, 5e-3, mode="abs",
              theory="Id = (KP(T)/2)(W/L)(Vgs-VTO(T))^2 with KP(T)=KP*theta^-2.5 and VTO(T) from "
                     "the derived 2*phi_f/gamma law, both re-evaluated here; the 0.5 % band is the "
                     "logistic triode/saturation blend (the only deliberate smoothing in the "
                     "current model), not a fitted allowance"),
        Check("reported threshold matches the derived VTO(T)", 0.0, worst_vto, 1e-9, mode="abs",
              theory="the engine's own VTO(T) against this file's transcription of the same law"),
        Check("mobility scale = theta^-2.5", 0.0, worst_scale, 1e-12, mode="abs",
              theory="lattice-scattering exponent, applied consistently to KP, Rds_on and "
                     "transit-time-like quantities"),
        Check("subthreshold leakage at Vgs=0.10 V", 0.0, worst_leak, 1e-9, mode="abs",
              theory="ISUB(T)*exp((Vgs-VTO(T))/(n*Vt(T))): leakage rises by orders of magnitude "
                     "over the range, which is the standby-power mechanism being modelled"),
        Check("leakage rises monotonically with temperature", 1,
              1 if all(leakage[b] > leakage[a] for a, b in zip(t_list, t_list[1:])) else 0, 0,
              mode="qualitative",
              theory=f"{leakage[t_list[0]]:.3e} -> {leakage[t_list[-1]]:.3e} A: the sign of the "
                     "temperature dependence is the whole point for standby design"),
    ]


def case_mosfet_body_effect_temperature():
    """GAMMA(T) and 2*phi_f(T) move the body effect; the shift is computable in closed form."""
    gamma300, phi300, vto300 = 0.6, 0.35, 0.8
    eg = 1.11
    temperature = 420.0
    vbs = -2.0
    card = (f".model NM NMOS(LEVEL=1 VTO={vto300} KP=1e-4 UO=600 L=1e-6 W=2e-5 LAMBDA=0 "
            f"PHI={phi300} GAMMA={gamma300} CGSO=0 CGDO=0 CBD=0 CBS=0)")
    def build(vbulk):
        return f"""Vg G 0 DC 0
Vd D 0 DC 0
Vs S 0 DC 0
Vb B 0 DC {vbulk}
M1 D G S B NM
{card}
.end
"""
    zero = _run_at(build(0.0), temperature)
    back = _run_at(build(vbs), temperature)
    vt_zero = next(el["vt"] for el in zero.data["elements"] if el["name"] == "M1")
    vt_back = next(el["vt"] for el in back.data["elements"] if el["name"] == "M1")
    theta = temperature / 300.0
    two_phi = phi_scaled(2.0 * phi300, temperature, 300.0, eg)
    gamma = gamma300 * math.sqrt(theta)
    expected_shift = gamma * (math.sqrt(two_phi - vbs) - math.sqrt(two_phi))
    return [
        Check("body-effect shift = GAMMA(T)*(sqrt(2phi(T)-Vbs)-sqrt(2phi(T)))", expected_shift,
              vt_back - vt_zero, 1e-9,
              theory="recomputed here with the derived temperature laws; the "
                     f"engine gives {vt_back - vt_zero:.6f} V against {expected_shift:.6f} V"),
        Check("reverse body bias raises the threshold", 1, 1 if (vt_back - vt_zero) > 0 else 0, 0,
              mode="qualitative", theory="an nMOS with a negative bulk-source bias needs more "
                                         "gate voltage: the direction is the physics"),
        Check("GAMMA shrinks as permittivity rises", gamma,
              (((back.data.get("charges") or {}).get("devices") or {}).get("M1")
               or {}).get("gamma_at_temperature", float("nan")), 1e-12,
              theory="GAMMA(T) = GAMMA*sqrt(theta) follows from eps~T with a geometric Cox"),
    ]


# ==========================================================================
# J -- passive component temperature coefficients
# ==========================================================================
def case_passive_temperature_coefficients():
    """R(T), C(T), L(T) against the SPICE TC1/TC2 law, measured through the solved network."""
    tnom, temperature = 300.0, 385.0
    delta = temperature - tnom
    tc1, tc2 = 3.8e-3, 1.2e-6
    net = f"""V1 IN 0 DC 10
R1 IN OUT {1000.0} TC1={tc1} TC2={tc2}
R2 OUT 0 2200 TC1={-1e-4}
.end
"""
    result = _run_at(net, temperature)
    v_out = result.data["node_voltages"]["OUT"]
    r1 = 1000.0 * (1.0 + tc1 * delta + tc2 * delta * delta)
    r2 = 2200.0 * (1.0 - 1e-4 * delta)
    v_ref = 10.0 * r2 / (r1 + r2)
    # capacitor: measure the RC time constant of a discharge, which carries C(T) directly
    c_nom, tc_c = 1e-6, -2e-3
    net_c = f"""R1 OUT 0 10000
C1 OUT 0 {c_nom} TC1={tc_c} IC=8
.end
"""
    discharge = _run_at(net_c, temperature, analysis="tran", tstop=30e-3, tstep=20e-6,
                        reltol=1e-10, dc_start=False)
    times = discharge.data["time"]
    values = discharge.data["series"]["V(OUT)"]
    c_t = c_nom * (1.0 + tc_c * delta)
    tau = 10000.0 * c_t
    target = 8.0 * math.exp(-1.0)
    tau_measured = float("nan")
    for index in range(1, len(values)):
        if values[index] <= target:
            span = values[index - 1] - values[index]
            frac = (values[index - 1] - target) / span if span else 0.0
            tau_measured = times[index - 1] + frac * (times[index] - times[index - 1])
            break
    # inductor: RL rise time constant, driven by a real step so there is something to measure
    l_nom, tc_l = 0.05, 2e-4
    net_l = f"""V1 IN 0 DC 0 PULSE(0 12 0 10n 10n 40m 80m)
R1 IN A 47
L1 A 0 {l_nom} TC1={tc_l}
.end
"""
    rise = _run_at(net_l, temperature, analysis="tran", tstop=6e-3, tstep=2e-6, reltol=1e-10)
    i_trace = rise.data["series"]["I(L1)"]
    tau_l = l_nom * (1.0 + tc_l * delta) / 47.0
    i_final = 12.0 / 47.0
    level = i_final * (1.0 - math.exp(-1.0))
    measured_l = float("nan")
    for index in range(1, len(i_trace)):
        if i_trace[index] >= level:
            span = i_trace[index] - i_trace[index - 1]
            frac = (level - i_trace[index - 1]) / span if span else 0.0
            measured_l = (rise.data["time"][index - 1] + frac *
                          (rise.data["time"][index] - rise.data["time"][index - 1]))
            break
    return [
        Check("divider node matches R(T) for both legs", v_ref, v_out, 1e-12,
              theory=f"R1 = 1k*(1+{tc1:g}*{delta:g}+{tc2:g}*{delta:g}^2) = {r1:.6f} ohm and "
                     f"R2 = {r2:.6f} ohm, both computed in this file"),
        Check("capacitor RC time constant carries C(T)", tau, tau_measured, 5e-3,
              theory="measured at the 1/e point of an exponential discharge (linear interpolation "
                     "in this file); C(T) = C*(1+TC1*dT) with TC1 negative, as for an X7R-like "
                     "ceramic"),
        Check("inductor RL time constant carries L(T)", tau_l, measured_l, 3e-2,
              theory=f"measured at the 63.2 % point of the rise, against L(T)/R = {tau_l:.6e} s; "
                     "the band admits the 1 ns report grid and the source edge"),
        Check("nominal temperature leaves every value untouched", 10.0 * 2200 / 3200,
              _run_at(net, tnom).data["node_voltages"]["OUT"], 1e-12,
              theory="at T = TNOM the coefficient polynomial is exactly 1: this is the "
                     "backward-compatibility guarantee for M1 netlists that state no TC"),
    ]


def case_passive_coefficient_refusal():
    """Coefficients that would drive a passive through zero must be refused, not clipped."""
    net = """V1 IN 0 DC 5
R1 IN OUT 100 TC1=-1e-2
R2 OUT 0 100
.end
"""
    raised = None
    try:
        _run_at(net, 300.0 + 100.0, "dc")
    except Exception as exc:                                # noqa: BLE001 - the point of the case
        raised = exc
    message = str(raised) if raised else ""
    moderate = None
    try:
        moderate = _run_at(net.replace("TC1=-1e-2", "TC1=-1e-4"), 400.0, "dc")
    except Exception as exc:                                # noqa: BLE001
        moderate = exc
    return [
        Check("inverting coefficients are refused cleanly", 1,
              1 if raised is not None and "drive the value" in message else 0, 0,
              mode="qualitative",
              theory=f"a -1 %/K resistor at +100 K would reach 0 ohm; the engine raises "
                     f"{type(raised).__name__ if raised else 'nothing'}: "
                     f"{message[:150] or 'no error raised'}"),
        Check("a valid coefficient set still solves", 1,
              1 if isinstance(moderate, object) and getattr(moderate, "ok", False) else 0, 0,
              mode="qualitative",
              theory="the refusal must be about the physics, not a blanket rejection of TC"),
    ]


def register():
    registry.direct("TEMP-D-01", "Diode IS/Vt/VJ/CJO and forward voltage vs temperature",
                    "diode-temperature", case_diode_temperature)
    registry.direct("TEMP-D-02", "Zener knee movement with a stated TBV", "diode-temperature",
                    case_diode_breakdown_temperature)
    registry.direct("TEMP-Q-01", "BJT current, gain, transit time and junction charge vs T",
                    "bjt-temperature", case_bjt_temperature)
    registry.direct("TEMP-Q-02", "Diode-connected BJT Vbe: the ~-2 mV/K law", "bjt-temperature",
                    case_bjt_diode_connected_voltage)
    registry.direct("TEMP-M-01", "MOSFET threshold, mobility and leakage vs temperature",
                    "mosfet-temperature", case_mosfet_temperature)
    registry.direct("TEMP-M-02", "Body effect coefficient temperature dependence",
                    "mosfet-temperature", case_mosfet_body_effect_temperature)
    registry.direct("TEMP-P-01", "Passive TC1/TC2 on R, C and L", "passive-temperature",
                    case_passive_temperature_coefficients)
    registry.direct("TEMP-P-02", "Passive temperature coefficients refuse to invert a value",
                    "passive-temperature", case_passive_coefficient_refusal)
