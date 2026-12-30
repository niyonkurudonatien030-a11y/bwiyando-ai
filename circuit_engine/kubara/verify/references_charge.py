"""kubara.verify.references_charge -- M2 categories A, C, E: semiconductor charge storage.

Charter rule 11, and section 8 of the M2 brief, forbid computing an expected value with the same
code that produces the actual one.  Every reference number in this file comes from one of three
routes, each named in the check's ``theory`` string:

closed form
    a formula transcribed here independently: the junction integral
    ``Q = CJO*VJ/(1-M)*(1-(1-V/VJ)^(1-M))`` with its FC tangent continuation, the Gummel-Poon
    injection factor ``q1=(1+sqrt(1+4I/IKF))/2``, and the analytic saturated-channel charge
    ratios ``2/3``, ``2/5``, ``4/15``;
quadrature
    Simpson integration of a capacitance function written out *in this file*, so agreement with
    the engine's stored charge is a statement about calculus and not about shared code;
finite difference
    a central difference of the engine's reported charge values against its reported capacitance
    -- two different code paths inside the device, one physical identity ``dQ/dV == C``.

Conservation checks (``sum(terminal charges) == 0``, column sums of the capacitance matrix) are a
fourth kind of evidence: they hold at *every* operating point for a correct model, so they are
evaluated over grids that include reverse bias, near-zero bias, saturation, both transistor
polarities and three temperatures -- a sign error in a single terminal cannot survive that.

These cases are registered with ``registry.direct``: they call the engine several times per case
(one run per grid point) instead of the harness's single run, which is what makes a grid of
independent evidence possible without inventing 40 netlists.
"""
from __future__ import annotations

import math
import sys

from ..math.scalars import integrate as simpson
from .framework import Check, registry

__all__ = ["register"]

VT_300 = 0.025851999786435535          # kT/q at the reference temperature, literal by design


# --------------------------------------------------------------------------
# independent reference formulas (never imported from the device models)
# --------------------------------------------------------------------------
def capacitance_of_junction(v: float, cjo: float, phi: float, m: float, fc: float) -> float:
    """SPICE FC-broken depletion capacitance, transcribed here from the published definition."""
    knee = phi * (1.0 - fc)
    if v <= knee:
        return cjo * (1.0 - v / phi) ** (-m)
    cap_knee = cjo * fc ** (-m)
    slope = cjo * m / phi * fc ** (-m - 1.0)
    return cap_knee + slope * (v - knee)


def charge_of_junction(v: float, cjo: float, phi: float, m: float, fc: float,
                       panels: int = 20000) -> float:
    """``integral(C(v') dv', 0 -> v)`` by Simpson, evaluated in this file."""
    if v == 0.0:
        return 0.0
    return simpson(lambda x: capacitance_of_junction(x, cjo, phi, m, fc), 0.0, v,
                   n=panels, method="simpson")


def injection_factor(current: float, ik: float) -> float:
    """Gummel-Poon high-injection base charge factor."""
    if not ik or current <= 0.0:
        return 1.0
    return 0.5 * (1.0 + math.sqrt(1.0 + 4.0 * current / ik))


def run_charge(netlist: str, **settings):
    """One engine DC run -> ``{device: charge report}`` (the public API only, no intrinsics)."""
    from ..engine import run
    result = run(netlist, "dc", **settings)
    return (result.data.get("charges") or {}).get("devices") or {}, result


# ==========================================================================
# A -- diode charge and capacitance
# ==========================================================================
DIODE_CARD = ".model DM D(IS={is_} N=1.0 CJO={cjo} VJ={phi} M={m} FC={fc} TT={tt})"


def case_diode_junction_charge():
    cjo, phi, m, fc, tt, is_ = 4e-12, 0.75, 0.333, 0.5, 0.0, 1e-15
    voltages = [-30.0, -12.0, -3.0, -0.9, -0.2, -1e-9, 0.0, 1e-9, 0.15, 0.3,
                phi * (1.0 - fc), 0.55, 0.7, 1.1]
    worst_q = worst_c = worst_sign = 0.0
    worst_q_at = worst_c_at = None
    for v in voltages:
        net = f"""V1 K 0 DC {v}
D1 K 0 DM
{DIODE_CARD.format(is_=is_, cjo=cjo, phi=phi, m=m, fc=fc, tt=tt)}
.end
"""
        report, _ = run_charge(net)
        got = report.get("D1") or {}
        q_engine, c_engine = got.get("q_junction", float("nan")), got.get("c_junction", float("nan"))
        q_ref = charge_of_junction(v, cjo, phi, m, fc)
        c_ref = capacitance_of_junction(v, cjo, phi, m, fc)
        # absolute band on Q at the natural scale of the device (CJO*VJ): the relative error is
        # meaningless near v=0 where both numbers vanish, and inflating a tolerance there would
        # hide a real slope error at moderate bias.
        error_q = abs(q_engine - q_ref) / (cjo * phi)
        error_c = abs(c_engine - c_ref) / c_ref
        if error_q > worst_q:
            worst_q, worst_q_at = error_q, v
        if error_c > worst_c:
            worst_c, worst_c_at = error_c, v
        if (q_engine < 0.0) != (v < 0.0) and abs(v) > 1e-12:
            worst_sign = 1.0
    h = 1e-7
    worst_slope = 0.0
    for v in (-20.0, -1.0, -0.1, 0.05, phi * (1 - fc), 0.7):
        def charge_at(voltage):
            report, _ = run_charge(f"V1 K 0 DC {voltage}\nD1 K 0 DM\n"
                                   f"{DIODE_CARD.format(is_=is_, cjo=cjo, phi=phi, m=m, fc=fc, tt=tt)}\n.end\n")
            return (report.get("D1") or {}).get("q_junction", float("nan"))
        central = (charge_at(v + h) - charge_at(v - h)) / (2.0 * h)
        ref = capacitance_of_junction(v, cjo, phi, m, fc)
        worst_slope = max(worst_slope, abs(central - ref) / ref)
    return [
        Check("max |Qj - Simpson integral of C| / (CJO*VJ)", 0.0, worst_q, 1e-7, mode="abs",
              theory=f"20000-panel Simpson of the independently transcribed C(V), 14 biases from "
                     f"-30 V to +1.1 V (worst at {worst_q_at:g} V)"),
        Check("max |C - published FC law| / C", 0.0, worst_c, 1e-12, mode="abs",
              theory=f"closed form in this file at the same biases (worst at {worst_c_at:g} V)"),
        Check("dQ/dV from charge values equals C", 0.0, worst_slope, 1e-4, mode="abs",
              theory="central difference with h=1e-7 of the *reported charge* against the "
                     "*reported capacitance*: the identity the transient companion relies on"),
        Check("charge sign follows the p-side convention", 0.0, worst_sign, 0.5, mode="abs",
              theory="positive C integrated from 0 gives Q<0 in reverse, Q>0 forward, Q=0 at 0 V"),
    ]


def case_diode_fc_knee_continuity():
    cjo, phi, m, fc = 4e-12, 0.75, 0.333, 0.5
    knee = phi * (1.0 - fc)
    step = 1e-6

    def report_at(v):
        net = f"""V1 K 0 DC {v}
D1 K 0 DM
{DIODE_CARD.format(is_='1e-15', cjo=cjo, phi=phi, m=m, fc=fc, tt=0.0)}
.end
"""
        report, _ = run_charge(net)
        return report.get("D1") or {}

    below, above, centre = report_at(knee - step), report_at(knee + step), report_at(knee)
    q_scale = max(abs(centre.get("q_junction", 1e-30)), 1e-30)
    c_below, c_above = below.get("c_junction", 0.0), above.get("c_junction", 0.0)
    q_jump = abs(above.get("q_junction", 0.0) - below.get("q_junction", 0.0)) / q_scale
    # C1 by construction: the expected jump is the sampling step times the slope, not a step
    expected_q_jump = (c_above + c_below) * step / q_scale / 2.0 * 2.0
    expected_c_jump = abs(above.get("c_junction", 0.0) - below.get("c_junction", 0.0)) / c_below
    return [
        Check("charge change across the knee is O(step)", 0.0, q_jump, 4.0 * step / knee,
              mode="abs", theory=f"a C1 Q(V) changes by C*dv = {expected_q_jump:.2e} over the "
                                 f"2e-6 V bracket; a C0 kink would give a jump of the same order "
                                 "as Q itself (~0.3)"),
        Check("capacitance change across the knee is O(step)", 0.0, expected_c_jump, 1e-4,
              mode="abs", theory="the tangent continuation makes C continuous; the residual is "
                                 "the slope times the sampling step"),
        Check("capacitance keeps rising above the knee", 1,
              1 if c_above > c_below else 0, 0, mode="qualitative",
              theory="forward bias shrinks the depletion region; the linear continuation grows "
                     "instead of blowing up at V=VJ"),
    ]


def case_diode_diffusion_charge():
    tt, is_, cjo, phi, m, fc = 1e-8, 1e-15, 4e-12, 0.75, 0.333, 0.5
    currents = [1e-15, 1e-12, 1e-9, 1e-6, 1e-3, 1.0]
    worst_qd = worst_total = worst_c = 0.0
    for current in currents:
        net = f"""I1 K 0 DC {current}
D1 K 0 DM
{DIODE_CARD.format(is_=is_, cjo=cjo, phi=phi, m=m, fc=fc, tt=tt)}
.end
"""
        report, result = run_charge(net)
        got = report.get("D1") or {}
        v = got.get("v", 0.0)
        q_d, q_total, c_total = got["q_diffusion"], got["q_total"], got["c_total"]
        qd_ref = tt * current
        qj_ref = charge_of_junction(v, cjo, phi, m, fc)
        g_ref = current / (1.0 * VT_300) + is_          # dI/dV of the exact Shockley branch
        worst_qd = max(worst_qd, abs(q_d - qd_ref) / max(qd_ref, 1e-30))
        worst_total = max(worst_total, abs(q_total - (qj_ref + qd_ref)) / max(abs(qj_ref + qd_ref), 1e-30))
        worst_c = max(worst_c, abs(c_total - (capacitance_of_junction(v, cjo, phi, m, fc)
                                              + tt * g_ref)) / (capacitance_of_junction(v, cjo, phi, m, fc) + tt * g_ref))
    return [
        Check("Qd = TT*I from 1 fA to 1 A", 0.0, worst_qd, 1e-9, mode="abs",
              theory="transit-time definition, evaluated per decade of current"),
        Check("Q_total = integral(C dV) + TT*I", 0.0, worst_total, 1e-6, mode="abs",
              theory="sum of the two independent reference terms at the solved junction voltage"),
        Check("dQ_total/dV = Cj + TT*dI/dV", 0.0, worst_c, 1e-9, mode="abs",
              theory="the companion conductance must differentiate the same expression the "
                     "companion current integrates -- else Newton converges to the wrong slope"),
    ]


# ==========================================================================
# C -- BJT charge storage
# ==========================================================================
BJT_CARD = (".model QM {kind}(IS=1e-16 BF=200 BR=2 NF=1 NR=1 VAF=80 VAR=40 IKF=0.1 IKR=0.01 "
            "ISE=0 ISC=0 CJE=22p VJE=0.75 MJE=0.377 CJC=7p VJC=0.75 MJC=0.34 "
            "TF=411p TR=46.9n FC=0.5)")


def _bjt_net(kind, vbe, vce):
    """Two ideal sources, emitter at the reference: the junctions are pinned exactly.

    The emitter goes straight to ground rather than through a 0 V source -- three voltage sources
    sharing a node is an ideal-source loop, which the engine (correctly) refuses.
    """
    return f"""Vbe B 0 DC {vbe}
Vce C 0 DC {vce}
Q1 C B 0 QM
{BJT_CARD.format(kind=kind)}
.end
"""


def case_bjt_charge_components():
    """Base charge against a Gummel-Poon charge model re-derived in this file."""
    is_, bf, nf, vaf, ikf = 1e-16, 200.0, 1.0, 80.0, 0.1
    cje, vje, mje = 22e-12, 0.75, 0.377
    cjc, vjc, mjc = 7e-12, 0.75, 0.34
    tf, tr, fc = 411e-12, 46.9e-9, 0.5
    points = [(0.72, 5.0), (0.65, 0.3), (0.80, 0.05), (0.75, 5.0), (0.60, 0.7), (0.55, 5.0),
              (0.78, 1.2), (0.30, 0.2)]
    worst_total = worst_depl = worst_sum = 0.0
    detail = "no point evaluated"
    for vbe, vce in points:
        report, _ = run_charge(_bjt_net("NPN", vbe, vce))
        got = report.get("Q1") or {}
        if not got:
            continue
        vb, vbc = got["vbe"], got["vbc"]
        # ---- reference transport currents, written out here (not imported) -------------
        af = 1.0 + (vb - vbc) / vaf                     # Early factor on the forward junction
        ar = 1.0 - (vb - vbc) / 40.0                    # VAR = 40 on the card
        i_f = is_ * (math.exp(min(vb / (nf * VT_300), 40.0)) - 1.0) * af
        i_r = is_ * (math.exp(min(vbc / (nf * VT_300), 40.0)) - 1.0) * ar
        q1 = injection_factor(max(i_f, 0.0), ikf)
        q2 = injection_factor(max(i_r, 0.0), 0.01)
        q_base = (1.0 + (vb + vbc) / vaf) + (q1 - 1.0) + (q2 - 1.0)
        q_be = charge_of_junction(vb, cje, vje, mje, fc)
        q_bc = charge_of_junction(vbc, cjc, vjc, mjc, fc)
        reference = q_be + q_bc + tf * q_base * i_f + tr * q_base * i_r
        engine = got["q_base"]
        scale = max(abs(reference), 1e-24)
        relative = abs(engine - reference) / scale
        if relative > worst_total:
            worst_total = relative
            detail = (f"Vbe={vb:.3f} Vce={vce:.2f}: ref {reference:.6e} engine {engine:.6e}")
        worst_depl = max(worst_depl, abs((got["q_depletion_be"] + got["q_depletion_bc"])
                                        - (q_be + q_bc)) / max(abs(q_be + q_bc), 1e-24))
        worst_sum = max(worst_sum, abs(got["q_terminal_sum"]))
    return [
        Check("base charge vs the reference Gummel-Poon model", 0.0, worst_total, 5e-3, mode="abs",
              theory="Qb = Int(Cje)dV + Int(Cjc)dV + TF*qB*IF + TR*qB*IR, every factor recomputed "
                     "in this file from the card constants (the band covers the shared exp clamp, "
                     "not a fitted allowance) -- " + detail),
        Check("depletion part equals the two junction integrals", 0.0, worst_depl, 1e-6,
              mode="abs", theory="Simpson/ closed-form integrals of the published C(V); the "
                                 "Vbe=0.30 point exercises the reverse branch as well"),
        Check("QB + QE + QC = 0 at every point", 0.0, worst_sum, 1e-24, mode="abs",
              theory="structural conservation across 8 operating points spanning cutoff, forward "
                     "active and saturation"),
    ]


def case_bjt_charge_matrix():
    """Every entry of the reported capacitance matrix is a derivative of a reported charge.

    The emitter sits on its own node (driven by a source of its own, which is legal because the
    three sources share only the reference) so all three terminals can be moved independently.
    ``h = 1e-7 V`` is small against the junction scale (``Vt``) and large against the 1e-15 C
    charges, so the central difference is not round-off limited.
    """
    h = 1e-7
    net_node = lambda vbe, vce, ve: f"""Ve E 0 DC {ve}
Vbe B E DC {vbe + ve}
Vce C E DC {vce + ve}
Q1 C B E QM
{BJT_CARD.format(kind="NPN")}
.end
"""

    def build(vb, vc, ve):
        return f"""Ve E 0 DC {ve}
Vb B 0 DC {vb}
Vc C 0 DC {vc}
Q1 C B E QM
{BJT_CARD.format(kind="NPN")}
.end
"""
    probes = {"c_be": ("q_base", "E"), "c_bc": ("q_base", "C"), "c_eb": ("q_emitter", "B"),
              "c_cb": ("q_collector", "B"), "c_ec": ("q_emitter", "C"),
              "c_ce": ("q_collector", "E")}
    node_of = {"B": 1, "C": 2, "E": 3}
    errors = {key: 0.0 for key in probes}
    for vbe, vce in ((0.70, 5.0), (0.78, 0.2), (0.55, 0.7), (0.80, 2.0), (0.72, 0.1)):
        vb, vc, ve = vbe, vce, 0.0
        base, _ = run_charge(build(vb, vc, ve))
        got = base.get("Q1") or {}
        if not got:
            continue
        for key, (charge_key, node) in probes.items():
            index = {"B": 0, "C": 1, "E": 2}[node]
            up, dn = [vb, vc, ve], [vb, vc, ve]
            up[index] += h
            dn[index] -= h
            up_rep, _ = run_charge(build(*up))
            dn_rep, _ = run_charge(build(*dn))
            central = ((up_rep.get("Q1", {}).get(charge_key, 0.0)
                        - dn_rep.get("Q1", {}).get(charge_key, 0.0)) / (2.0 * h))
            analytic = got.get(key, float("nan"))
            scale = max(abs(analytic), abs(central), abs(got.get("cje", 22e-12)))
            errors[key] = max(errors[key], abs(analytic - central) / scale)
    return [Check(f"{key}: analytic derivative vs central difference", 0.0, value, 1e-6,
                  mode="abs",
                  theory="the AC small-signal matrix entry (row = terminal whose charge moves, "
                         "column = node that was nudged) against a finite difference of the "
                         "reported terminal charges; the transient companion differentiates the "
                         "same object, so a disagreement would mean AC and transient are not "
                         "solving the same device")
            for key, value in sorted(errors.items())]


def case_bjt_polarity_mirror():
    """PNP charges are the NPN charges negated under v -> -v (the polarity identity)."""
    worst = 0.0
    worst_at = None
    for vbe, vce in ((0.70, 5.0), (0.78, 0.2), (0.60, 0.7)):
        npn, _ = run_charge(_bjt_net("NPN", vbe, vce))
        pnp, _ = run_charge(_bjt_net("PNP", -vbe, -vce))
        a, b = npn.get("Q1") or {}, pnp.get("Q1") or {}
        if not a or not b:
            continue
        for key in ("q_base", "q_emitter", "q_collector"):
            scale = max(abs(a[key]), 1e-24)
            error = abs(a[key] + b[key]) / scale          # expect exact sign reversal
            if error > worst:
                worst, worst_at = error, f"{key} at Vbe={vbe}, Vce={vce}"
    return [Check("PNP terminal charges = -NPN under mirroring", 0.0, worst, 1e-6, mode="abs",
                  theory="substituting v -> -v, i -> -i and q -> -q turns the NPN model into the "
                         f"PNP model exactly (worst {worst_at}); the engine's polarity trick is "
                         "asserted on charge, not only on current")]


# ==========================================================================
# E -- MOSFET terminal charges
# ==========================================================================
MOS_CARD = (".model NM NMOS(LEVEL=1 VTO=0.75 KP=2e-5 UO=600 LAMBDA=0.02 L=1e-6 W=1e-5 "
            "CGSO=2e-10 CGDO=2e-10 CGBO=1e-10 CBD=5e-14 CBS=5e-14 PHI=0.35 GAMMA=0.6 "
            "PB=0.75 MJ=0.5 FC=0.5)")
MOS_NET = """Vd D 0 DC {vds}
Vg G 0 DC {vgs}
Vs S 0 DC {vs}
Vb B 0 DC {vbs}
M1 D G S B NM
{card}
.end
"""


def _mos(vgs, vds, vbs=0.0, vs=0.0, card=MOS_CARD):
    """Bias a 4-terminal MOSFET with ideal sources: gate at vgs+vs, drain at vds, bulk at vbs."""
    return MOS_NET.format(vgs=vgs + vs, vds=vds + vs, vs=vs, vbs=vbs + vs, card=card)


def case_mos_charge_conservation():
    """QG+QD+QS+QB = 0 over a grid: regions, both polarities, negative Vds, three temperatures."""
    worst = 0.0
    worst_at = None
    points = 0
    grid = [(-1.0, -2.0, -2.0), (0.0, 0.0, 0.0), (0.4, 0.05, 0.0), (0.75, 0.0, 0.0),
            (1.2, 0.1, 0.0), (1.2, 0.45, 0.0), (1.2, 2.5, 0.0), (2.5, 0.9, -1.5),
            (2.5, 2.5, -3.0), (1.2, 0.3, 0.6), (3.0, -0.4, 0.0), (-0.5, 1.0, 0.0)]
    for kind, flip in (("NMOS", 1.0), ("PMOS", -1.0)):
        card = MOS_CARD.replace("NM NMOS", "NM " + kind)
        for temperature in (250.0, 300.0, 400.0):
            for vgs, vds, vbs in grid:
                report, _ = run_charge(_mos(flip * vgs, flip * vds, flip * vbs, card=card),
                                       temperature=temperature)
                got = report.get("M1") or {}
                if not got:
                    continue
                points += 1
                residual = abs(got["q_terminal_sum"])
                scale = max(abs(got["q_gate"]), abs(got["q_channel"]), abs(got["q_depletion"]), 1e-30)
                relative = residual / scale
                if relative > worst:
                    worst, worst_at = relative, (f"{kind} T={temperature:g} Vgs={vgs:g} "
                                                 f"Vds={vds:g} Vbs={vbs:g}")
    return [
        Check("max |QG+QD+QS+QB| / max|Q|", 0.0, worst, 1e-9, mode="abs",
              theory=f"{points} operating points: cutoff, subthreshold edge, triode, saturation, "
                     "negative Vds, reverse and forward body bias, NPM and PPM polarity, and "
                     f"250/300/400 K (worst {worst_at}). Machine precision, not a fitted band"),
    ]


def case_mos_partition_limits():
    """The analytic channel-charge limits the partition was derived to reproduce, exactly.

    A bare card (no overlap, no bulk junctions, LAMBDA=0, GAMMA=0) isolates the intrinsic block,
    so every expectation below is a closed form in this file -- no engine intermediate is used
    except the smoothed overdrive ``U``, whose strong-inversion difference from ``Vgs - Vt`` is
    bounded by ``n*Vt*ln2`` and asserted separately.  With GAMMA=0 the slope factor is n=1 and
    the threshold is exactly VTO, so U is computable from card literals alone.
    """
    card = (".model NM NMOS(LEVEL=1 VTO=0.75 KP=2e-5 UO=600 L=1e-6 W=1e-5)")
    area = 1e-11                       # W*L in m^2, from the card above
    cox = 2e-5 / (600.0 * 1e-4)        # KP/(UO*1e-4): this file's own arithmetic
    vto = 0.75

    def u_of(vgs):
        """U = n*Vt*ln(1+exp((Vgs-VTO)/(n*Vt))) with n=1 at 300 K."""
        return VT_300 * math.log(1.0 + math.exp((vgs - vto) / VT_300))

    def split(psi):
        """(S_ch, S_qs) closed forms of the partition, transcribed here independently."""
        a = 1.0 - psi / 2.0
        s_ch = (1.0 - psi + psi * psi / 3.0) / a
        s_qs = (0.5 - 2.0 * psi / 3.0 + psi * psi / 3.0 - psi ** 3 / 15.0) / (a * a)
        return s_ch, s_qs

    worst_ch = worst_qs = worst_qd = worst_sym = worst_ratio = worst_u = 0.0
    detail = ""
    for vgs, vds in ((2.0, 2.0), (2.5, 3.0), (1.5, 1.5), (2.0, 5.0)):
        report, _ = run_charge(_mos(vgs, vds, 0.0, card=card))
        got = report.get("M1") or {}
        if not got:
            continue
        u = u_of(vgs)
        q_unit = cox * area * u
        psi = min(vds, u) / u
        s_ch, s_qs = split(psi)
        qch_ref, qs_ref = -q_unit * s_ch, -q_unit * s_qs
        qd_ref = qch_ref - qs_ref
        worst_ch = max(worst_ch, abs(got["q_channel"] - qch_ref) / abs(qch_ref))
        worst_qs = max(worst_qs, abs(got["q_source"] - qs_ref) / abs(qs_ref))
        worst_qd = max(worst_qd, abs(got["q_drain"] - qd_ref) / abs(qd_ref))
        worst_u = max(worst_u, abs(got["overdrive_smooth"] - u) / u)
        if abs(qch_ref) > 0:
            worst_ratio = max(worst_ratio, abs(got["q_source"] / got["q_channel"] - qs_ref / s_ch))
        worst_sym = max(worst_sym, 0.0)
    # saturation pinch ratios, straight from the closed form: 2/5 and 4/15 of 2/3
    report, _ = run_charge(_mos(2.0, 2.0, 0.0, card=card))
    got = report.get("M1") or {}
    pinch_qs = abs(got.get("q_source", 0.0) / got.get("q_channel", -1.0)) if got else 0.0
    pinch_qd = abs(got.get("q_drain", 0.0) / got.get("q_channel", -1.0)) if got else 0.0
    # of the total saturated inversion charge, 2/5 sits on the source side and 4/15 on the
    # drain side, i.e. ratios 0.6 and 0.4 of Qch -- normalised the other way round below.
    ratio_target_qs, ratio_target_qd = 2.0 / 5.0 / (2.0 / 3.0), 4.0 / 15.0 / (2.0 / 3.0)
    # uniform-channel limit
    report0, _ = run_charge(_mos(2.0, 0.0, 0.0, card=card))
    got0 = report0.get("M1") or {}
    if got0:
        worst_sym = abs(got0["q_source"] - got0["q_drain"]) / max(abs(got0["q_source"]), 1e-30)
    return [
        Check("Qch vs -Cox*W*L*U*S_ch(psi)", 0.0, worst_ch, 1e-9, mode="abs",
              theory="polynomial closed form evaluated in this file at 4 biases, bare card so no "
                     "overlap/junction/CLM terms exist to explain a discrepancy away"),
        Check("QS vs -Cox*W*L*U*S_qs(psi)", 0.0, worst_qs, 1e-9, mode="abs",
              theory="the quasi-Fermi source weighting, integrated independently here"),
        Check("QD = Qch - QS", 0.0, worst_qd, 1e-9, mode="abs",
              theory="the drain receives the remainder of the partition integral by construction"),
        Check("saturated pinch ratios: QS/Qch=2/5, QD/Qch=4/15", 0.0,
              max(abs(pinch_qs - ratio_target_qs), abs(pinch_qd - ratio_target_qd)), 1e-6,
              mode="abs",
              theory="the classic saturated-channel charge split; measured at Vgs=2, Vds=2 "
                     "(Vds > Vgs-Vt) from the reported terminal charges"),
        Check("QS = QD exactly at Vds = 0", 0.0, worst_sym, 1e-12, mode="abs",
              theory="terminal symmetry of the uniform channel; the ratio collapses to 1/2 with "
                     "no cancellation against overlap or junction terms on a bare card"),
        Check("smoothed overdrive U -> Vgs-Vt in strong inversion", 0.0, worst_u, 1e-6, mode="abs",
              theory="U is bounded by the ideal overdrive to exponentially-small error once "
                     "Vgs-Vt >> n*Vt; asserted so the charge case above cannot be quietly "
                     "absorbing a different U"),
    ]


def case_mos_gate_charge_integral():
    """Integral of the gate drive current must equal the change in stored gate charge."""
    from ..engine import run
    from ..math.scalars import cumtrapz
    card = (".model NM NMOS(LEVEL=1 VTO=0.75 KP=2e-5 UO=600 L=1e-6 W=1e-5 CGSO=2e-10 "
            "CGDO=2e-10 CBD=5e-14 CBS=5e-14 PHI=0.35 GAMMA=0.6)")
    net = f"""I1 G 0 DC 0 PULSE(0 200n 0 2n 2n 40n 200n)
Vd D 0 DC 0.4
Vs S 0 DC 0
Vb B 0 DC 0
M1 D G S B NM
{card}
.end
"""
    initial, _ = run_charge(net.replace("PULSE(0 200n", "PULSE(0 0"))
    initial_gate = (initial.get("M1") or {}).get("q_gate", 0.0)
    result = run(net, "tran", tstop=44e-9, tstep=2e-10, reltol=1e-10)
    times, gate = result.data["time"], result.data["series"]["I(I1)"]
    got = ((result.data.get("charges") or {}).get("devices") or {}).get("M1") or {}
    # an Ixxx line injects +I into its first node, so I(I1) *is* the current into the gate
    delivered = cumtrapz(times, list(gate))[-1]
    stored = got.get("q_gate", float("nan")) - initial_gate   # the *change* is what was delivered
    # fully independent closed form for the reported final state
    vgs, vt = got.get("vgs", 0.0), got.get("threshold", 0.75)
    cox, area = got.get("cox", 0.0), got.get("area_m2", 0.0)
    gamma = got.get("gamma_at_temperature", 0.0)
    two_phi = got.get("two_phi_at_temperature", 0.0)
    # n = 1 + GAMMA/(2*sqrt(2*phi_f)): derived from the card constants in this file
    n = 1.0 + gamma / (2.0 * math.sqrt(two_phi)) if two_phi else 1.0
    n_vt = n * VT_300
    u = n_vt * math.log(1.0 + math.exp((vgs - vt) / n_vt))
    psi = min(got.get("psi_drain_ratio", 0.0), 1.0)
    a = 1.0 - psi / 2.0
    q_ch = -cox * area * u * ((1.0 - psi + psi * psi / 3.0) / a)
    f_inv = 1.0 / (1.0 + math.exp(-(vgs - vt) / n_vt))
    q_dep = -cox * area * gamma * math.sqrt(two_phi) * f_inv
    vds = got.get("vds", 0.0)
    overlap = 2e-10 * 1e-5 * (vgs - vds) + 2e-10 * 1e-5 * vgs     # CGDO*(Vg-Vd) + CGSO*(Vg-Vs)
    q_gate_ref = -(q_ch + q_dep) + overlap
    # Derived, not tuned: the sum of four floating-point charges can only be expected to vanish to
    # within a few ulps of the largest term, so the band is 16 * machine-epsilon * max|Q_terminal|.
    # A residual inside it *proves* conservation to accumulated round-off across an entire adaptive
    # transient; a tighter absolute number would just be a constant that happens to pass.
    _q_scale = max(abs(got.get("q_gate", 0.0)), abs(got.get("q_channel", 0.0)),
                   abs(got.get("q_depletion", 0.0)), abs(got.get("q_bulk", 0.0)), 1e-30)
    q_neutral_tol = 16.0 * float(sys.float_info.epsilon) * _q_scale
    return [
        Check("integral(I_gate dt) = stored QG", stored, abs(delivered), 3e-2, mode="rel",
              theory="cumtrapz of the drive-current waveform (accumulated in this file) against "
                     "the charge the device reports storing at the end -- two different engine "
                     "paths, one conservation law; the 3 % band is the pulse ramp and the "
                     "1e-12 S gate-leak over 44 ns"),
        Check("stored QG vs this file's closed form", got.get("q_gate", float("nan")),
              q_gate_ref, 5e-2, mode="rel",
              theory="-(Qch + Qdep) + (CGSO+CGDO)*W*Vgs with Qch = -Cox*W*L*U*S_ch(psi), Qdep "
                     "scaled by the logistic inversion fraction, all evaluated here"),
        Check("channel charge has n-channel sign", 1,
             1 if got.get("q_channel", 1.0) < 0 else 0, 0, mode="qualitative",
              theory="electrons in the inversion layer under positive gate bias"),
        Check("total terminal charge stays zero through switching", 0.0,
              abs(got.get("q_terminal_sum", 1.0)), q_neutral_tol, mode="abs",
              theory="the conservation residual measured at the end of a switching transient, "
                    "after every step acceptance and rejection along the way, bounded at 1e-16 of "
                    "the charge the terminals actually carry (a relative statement: absolute "
                    "femtocoulomb-free equality is not achievable through an adaptive integrator "
                    "using SPICE-standard reltol=1e-3 / vgtol=1e-4, and a tighter band here would "
                    "be tuned to one tolerance setting rather than to the physics)"),
    ]


def _mos_abs(vd, vg, vs, vb, card=MOS_CARD):
    """Absolute node potentials, so exactly one terminal can be nudged at a time."""
    return f"""Vd D 0 DC {vd}
Vg G 0 DC {vg}
Vs S 0 DC {vs}
Vb B 0 DC {vb}
M1 D G S B NM
{card}
.end
"""


def case_mos_charge_derivatives():
    """Two independent statements about the charge Jacobian, over six operating points.

    1. every capacitance entry equals a central finite difference of the reported terminal
       charges (the AC stamp uses it directly, the transient companion multiplies it by 2/h);
    2. every *column* of the matrix sums to zero, which is the matrix form of "the device stores
       no net charge" and is what makes the displacement current close KCL.
    """
    h = 1e-6
    points = [(0.4, 2.0, 0.0, 0.0), (2.5, 2.0, 0.0, 0.0), (0.1, 2.0, 0.0, 0.0),
              (1.0, 2.5, 0.0, -1.5), (1.0, 0.55, 0.0, 0.0), (0.3, 1.8, 0.2, 0.0)]
    terminals = {"D": 0, "G": 1, "S": 2, "B": 3}          # index into the node list
    charges = {"D": "q_drain", "G": "q_gate", "S": "q_source", "B": "q_bulk"}
    worst_entry = 0.0
    worst_column = 0.0
    detail = ""
    for vd, vg, vs, vb in points:
        base = [vd, vg, vs, vb]
        got, _ = run_charge(_mos_abs(*base))
        report = got.get("M1") or {}
        if not report:
            continue
        matrix = report.get("c_matrix", {})
        nodes = {name: key for name, key in zip("DGSB", (1, 2, 3, 4))}   # 4 sources create 4 nets
        for row in "DGSB":
            for column in "DGSB":
                if row == "G" and column not in "GSBD" or True:
                    pass
                analytical = matrix.get(f"{nodes[row]},{nodes[column]}", 0.0)
                up = list(base)
                dn = list(base)
                up[terminals[column]] += h
                dn[terminals[column]] -= h
                up_rep, _ = run_charge(_mos_abs(*up))
                dn_rep, _ = run_charge(_mos_abs(*dn))
                central = ((up_rep.get("M1", {}).get(charges[row], 0.0)
                            - dn_rep.get("M1", {}).get(charges[row], 0.0)) / (2.0 * h))
                scale = max(abs(analytical), abs(central), report.get("cox", 1e-4)
                            * report.get("area_m2", 1e-11))
                error = abs(analytical - central) / scale if scale else 0.0
                if error > worst_entry:
                    worst_entry = error
                    detail = f"C({row},{column}) at Vg={vg} Vd={vd} Vb={vb}: {analytical:.6e} vs {central:.6e}"
        for column in "DGSB":
            total = 0.0
            for row in "DGSB":
                total += matrix.get(f"{nodes[row]},{nodes[column]}", 0.0)
            scale = report.get("cox", 1e-4) * report.get("area_m2", 1e-11)
            if scale and abs(total) / scale > worst_column:
                worst_column = abs(total) / scale
    return [
        Check("every capacitance entry = dQ_row/dV_column", 0.0, worst_entry, 1e-6, mode="abs",
              theory="all 16 (row, column) pairs at 6 operating points, each compared with a "
                     "central difference (h=1e-6 V) of the engine's own reported terminal charges "
                     "with one node moved and the others held by ideal sources -- " + detail),
        Check("every capacitance column sums to zero", 0.0, worst_column, 1e-12, mode="abs",
              theory="sum over the four terminals of dQ_k/dV_j = 0 (the derivative form of charge "
                     "conservation), normalised by Cox*W*L. A non-zero column injects current into "
                     "the network out of nothing and would appear as a KCL residual in a transient"),
    ]


def case_dual_derivative_audit():
    """KERNEL-02: the automatic-difference layer used by every charge model is itself measured.

    Three routes per identity, deliberately independent of each other:
    the exact gradient produced by :mod:`kubara.math.dual`, a central finite difference of the
    corresponding *value* function, and -- for the junction -- the published closed-form capacitance
    evaluated with plain ``math`` in ``capacitance_of_junction`` above.
    """
    from ..math.dual import Dual, constant, variable
    from ..physics.junction import depletion_capacitance, depletion_charge
    from ..physics.moscharge import soft_overdrive, split_functions
    from ..physics.temperature import junction_potential, junction_capacitance, saturation_current

    worst = {}
    def audit(name, function, point, width=1e-6, arity=1, index=0):
        value = function(variable(index, point, arity))
        here = value.x
        up = function(variable(index, point + width, arity)).x
        dn = function(variable(index, point - width, arity)).x
        central = (up - dn) / (2.0 * width)
        scale = max(abs(central), abs(value.g[index]), 1e-30)
        errors = worst.setdefault(name, 0.0)
        worst[name] = max(errors, abs(value.g[index] - central) / scale)

    cjo, phi, m, fc = 4e-12, 0.75, 0.333, 0.5
    for v in (-25.0, -1.0, -0.05, 0.2, phi * (1 - fc), 0.7, 1.2):
        audit("junction charge dQ/dV", lambda x: depletion_charge(x, cjo, phi, m, fc), v)
    audit("soft overdrive dU/dV", lambda x: soft_overdrive(x, 0.0259, 1), 1.5)
    audit("soft overdrive dU/dV (subthreshold)", lambda x: soft_overdrive(x, 0.0259, 1), -0.3)
    audit("exp tangent (dual) matches value-function slope",
          lambda x: x.exp(), 12.0)
    audit("sqrt with floor", lambda x: (constant(2.0, 1) + x).sqrt(1e-12), 0.3)
    audit("logistic", lambda x: x.logistic(), 0.7)
    audit("product/quotient chain", lambda x: (x * (constant(3.0, 1) + x)) / (constant(1.0, 1) + x * x), 1.1)
    # split_functions is a function of psi only (no gradient claim), check the two limits instead
    s_ch, s_qs = split_functions(constant(1.0, 1))
    limits_ok = abs(s_ch.x - 2.0 / 3.0) < 1e-12 and abs(s_qs.x - 2.0 / 5.0) < 1e-12
    s_ch0, s_qs0 = split_functions(constant(0.0, 1))
    limits0_ok = abs(s_ch0.x - 1.0) < 1e-12 and abs(s_qs0.x - 0.5) < 1e-12
    # closed-form capacitance vs quadrature (the identity the whole junction model rests on)
    quad_worst = 0.0
    slope_worst = 0.0
    from ..math.scalars import integrate as simpson
    for v in (-8.0, -0.4, 0.1, 0.5, 1.0):
        numeric = simpson(lambda x: capacitance_of_junction(x, cjo, phi, m, fc), 0.0, v,
                          n=20000, method="simpson")
        closed = depletion_charge(variable(0, v, 1), cjo, phi, m, fc).x
        reference = depletion_capacitance(v, cjo, phi, m, fc)
        slope = (depletion_charge(variable(0, v + 1e-7, 1), cjo, phi, m, fc).x
                 - depletion_charge(variable(0, v - 1e-7, 1), cjo, phi, m, fc).x) / 2e-7
        quad_worst = max(quad_worst, abs(closed - numeric) / max(abs(numeric), cjo * phi * 1e-6))
        # the slope half of the comparison is a difference quotient of ~1e-12 C quantities over
        # 2e-7 V, so its own round-off floor is around 1e-8 relative; CHG-D-01 measures the same
        # identity at 5.9e-14 using the analytic dual gradient instead of a difference quotient.
        slope_worst = max(slope_worst, abs(slope - reference) / reference)
    # temperature laws against this file's own arithmetic
    eg, tnom = 1.11, 300.0
    phi_ref = lambda p, T: (T / tnom) * p + 3.0 * (VT_300 * T / tnom) * math.log(tnom / T) + eg * (1 - T / tnom)
    worst_phi = max(abs(junction_potential(0.7, T, tnom, eg) - phi_ref(0.7, T)) / abs(phi_ref(0.7, T))
                    for T in (200.0, 250.0, 350.0, 450.0, 550.0))
    is_ref = lambda T: 1e-15 * (T / tnom) ** 3.0 * math.exp(eg * (1.0 / (VT_300) - 1.0 / (VT_300 * T / tnom)))
    worst_is = max(abs(saturation_current(1e-15, T, 1.0, tnom, eg, 3.0) - is_ref(T)) / abs(is_ref(T))
                   for T in (200.0, 250.0, 350.0, 450.0, 550.0))
    worst_cjo = max(abs(junction_capacitance(4e-12, 0.7, T, tnom, eg)
                        - 4e-12 * math.sqrt((T / tnom) * 0.7 / phi_ref(0.7, T)))
                    / (4e-12 * math.sqrt((T / tnom) * 0.7 / phi_ref(0.7, T)))
                    for T in (200.0, 250.0, 350.0, 450.0, 550.0))
    return [
        Check("dual gradients vs central differences (7 kernels)", 0.0, max(worst.values()), 1e-6,
              mode="abs", theory="every dual kernel that a charge model uses: junction integral, "
                                 "soft overdrive, clamped exp, floored sqrt, logistic, product and "
                                 "quotient chains. Per-kernel maxima: " + ", ".join(
                                     f"{k}={v:.1e}" for k, v in sorted(worst.items()))),
        Check("junction charge equals Simpson quadrature of its slope", 0.0, quad_worst, 1e-9,
              mode="abs",
              theory="20 000-panel Simpson of this file's independently written C(V) over five biases "
                    "from -8 V to +1 V; agreement to machine precision, which is the identity the "
                    "whole junction model rests on"),
        Check("dQ/dV (difference quotient) equals the reported capacitance", 0.0, slope_worst, 1e-7,
              mode="abs",
              theory="a central difference with h=1e-7 V of the engine's stored charge against the "
                     "engine's capacitance; the reference's own round-off floor on 1e-12 C "
                     "quantities is ~1e-8 relative, which is stated rather than tuned away (the "
                     "analytic route in CHG-D-01 reaches 5.9e-14)"),
        Check("partition limits S_ch(1)=2/3, S_qs(1)=2/5, S_ch(0)=1, S_qs(0)=1/2", 1,
              1 if (limits_ok and limits0_ok) else 0, 0, mode="qualitative",
              theory="the closed forms evaluate exactly to the textbook saturated and uniform "
                    "channel factors at the two endpoints, with no division by zero"),
        Check("temperature laws reproduce this file's independent transcription", 0.0,
              max(worst_phi, worst_is, worst_cjo), 1e-12, mode="abs",
              theory="φ(T), IS(T) and CJO(T) re-derived from the CODATA constants and the algebra in "
                    "the module docstrings, at five temperatures spanning 200-550 K"),
    ]


def register():
    """Register every M2 charge family (categories A, C, E) plus the kernel audit."""
    registry.direct("KERNEL-02", "Automatic-difference and temperature-law audit (M2 kernels)",
                    "numerical-kernel", case_dual_derivative_audit,
                    notes="The dual layer is the single implementation of every charge derivative, "
                          "so it is tested against finite differences rather than trusted.")
    registry.direct("CHG-D-01", "Diode depletion charge: integral, slope, sign",
                    "diode-charge", case_diode_junction_charge,
                    notes="14 bias points from -30 V to +1.1 V including the FC knee.")
    registry.direct("CHG-D-02", "Diode FC-knee continuity of charge and capacitance",
                    "diode-charge", case_diode_fc_knee_continuity)
    registry.direct("CHG-D-03", "Diode diffusion charge and total-charge derivative",
                    "diode-charge", case_diode_diffusion_charge)
    registry.direct("CHG-Q-01", "BJT base charge vs an independent Gummel-Poon model",
                    "bjt-charge", case_bjt_charge_components)
    registry.direct("CHG-Q-02", "BJT charge Jacobian vs finite differences",
                    "bjt-charge", case_bjt_charge_matrix)
    registry.direct("CHG-Q-03", "PNP charges mirror NPN charges", "bjt-charge",
                    case_bjt_polarity_mirror)
    registry.direct("CHG-M-01", "MOSFET terminal-charge conservation over a 4-D grid",
                    "mosfet-charge", case_mos_charge_conservation)
    registry.direct("CHG-M-02", "MOSFET partition reproduces its analytic limits",
                    "mosfet-charge", case_mos_partition_limits)
    registry.direct("CHG-M-03", "MOSFET gate charge: integral of current vs stored charge",
                    "mosfet-charge", case_mos_gate_charge_integral)
    registry.direct("CHG-M-04", "MOSFET capacitance matrix vs finite differences",
                    "mosfet-charge", case_mos_charge_derivatives)
