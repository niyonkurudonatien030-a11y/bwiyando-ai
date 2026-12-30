"""kubara.verify.references_nonlinear -- semiconductor DC references.

The pattern for every nonlinear case: write the circuit equation *by hand* in this file,
solve it with an independent one-dimensional root finder (bisection -- simple, robust,
and impossible to get subtly wrong in the way a shared solver could), and compare that
answer with the engine's.  If the engine's device stamp or Jacobian were wrong, the two
answers would differ.
"""
from __future__ import annotations

import math

from .framework import Check, registry

from ..core.units import K_BOLTZMANN, Q_ELECTRON, T_NOMINAL_K

# kT/q at the SPICE default temperature, from the CODATA-defined constants -- computed, never
# transcribed.  (An earlier revision of this file carried a hand-typed value whose 10th digit was
# wrong, which showed up as a 2e-9 "engine error".  Deriving the constant removes that class of
# mistake from the reference suite entirely.)
N = 1.0                       # emission coefficient of the reference diode/BJT cards
VT = N * K_BOLTZMANN * T_NOMINAL_K / Q_ELECTRON


def bisect(f, lo: float, hi: float, *, tol: float = 1e-15, iterations: int = 400) -> float:
    """Plain bisection.  Deliberately dumb: it is the independent reference."""
    flo, fhi = f(lo), f(hi)
    if flo * fhi > 0:
        raise ValueError("reference bisection: interval does not bracket")
    for _ in range(iterations):
        mid = 0.5 * (lo + hi)
        fm = f(mid)
        if fm == 0 or (hi - lo) < tol * max(1.0, abs(mid)):
            return mid
        if flo * fm < 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    return 0.5 * (lo + hi)


def _node(result, name: str) -> float:
    return result.data["node_voltages"][name]


def _element(result, name: str) -> dict:
    for report in result.data["elements"]:
        if report["name"] == name:
            return report
    raise KeyError(name)


# ------------------------------------------------------------------ 1. series diode
def case_diode_series():
    """10 V -> 1 k -> diode -> ground.

    KVL:  ``10 = 1000*i + N*Vt*ln(1 + i/IS)``.  Solved for ``i`` by bisection here; the
    engine solves the whole node system with Newton.  Same root, different machinery.
    """
    vs, r, is_, n = 10.0, 1000.0, 1e-15, 1.0
    # Root-find on the junction voltage rather than the current: v sits at ~0.77 V, so
    # bisection reaches ~1e-15 absolute there, and the current then follows exactly from
    # Ohm's law.  Root-finding on i (range 0..10 mA) makes the reference itself the less
    # accurate half of the comparison, which is not a fair test of the engine.
    f = lambda v: is_ * (math.exp(min(v / (n * VT), 40.0)) - 1.0) - (vs - v) / r
    v_ref = bisect(f, 0.0, vs)
    i_ref = (vs - v_ref) / r
    registry.case(
        "DC-NL-01", "Forward-biased diode with series resistance", "nonlinear-dc",
        """V1 A 0 DC 10
R1 A K 1k
D1 K 0 DM
.model DM D(IS=1e-15 N=1.0)
.end
""", "dc",
        checks=lambda r: [
            Check("I(D1)", i_ref, _element(r, "D1")["i"], 1e-9,
                  theory="bisection of KVL: 10 = 1000i + Vt*ln(1+i/IS)"),
            Check("V(K)", v_ref, _node(r, "K"), 1e-9, theory="the junction voltage at that current"),
            Check("V(A)", 10.0, _node(r, "A"), 1e-12, theory="ideal source"),
        ],
        notes="Textbook single-loop nonlinear circuit; the reference has no matrix at all.",
    )


# ------------------------------------------------------------------ 2. reverse leakage
def case_diode_reverse():
    is_ = 1e-15
    i_ref = -is_ * (1.0 - math.exp(-5.0 / VT))     # = -IS to machine precision
    registry.case(
        "DC-NL-02", "Reverse-biased diode carries only IS", "nonlinear-dc",
        """V1 A 0 DC -5
R1 A K 1Meg
D1 K 0 DM
.model DM D(IS=1e-15 N=1.0)
.end
""", "dc",
        checks=lambda r: [
            Check("I(D1)", i_ref, _element(r, "D1")["i"], 1e-6,
                  theory="Shockley saturation limit: I -> -IS as Vd -> -inf"),
            Check("V(K) is essentially the rail", -5.0, _node(r, "K"), 1e-9,
                  theory="no current in 1 Meg means no drop across it"),
        ],
    )


# ------------------------------------------------------------------ 3. zener / breakdown
def case_zener_clamp():
    """Reverse breakdown: a Zener from the -12 V rail, with a KVL reference.

    The branch law implemented is ``I = -IBV*(exp((-Vd-BV)/(N*Vt)) - 1)`` beyond ``-BV``, so the
    loop equation  ``-12 = -470*I + Vd``  is solved here by bisection on ``Vd`` -- independently
    of the matrix Newton machinery the engine uses.
    """
    bv, ibv, r, vs, n_vt = 5.6, 1e-3, 470.0, -12.0, VT

    def diode_current(vd: float) -> float:
        forward = 1e-15 * (math.exp(min(vd / n_vt, 40.0)) - 1.0)
        if vd < -bv:
            forward -= ibv * (math.exp(min((-vd - bv) / n_vt, 40.0)) - 1.0)
        return forward

    # KCL at the pad: current in from the rail through R equals current into the diode anode
    f = lambda vd: (vs - vd) / r - diode_current(vd)
    vd = bisect(f, -8.0, 0.9)
    i_ref = diode_current(vd)
    registry.case(
        "DC-NL-03", "Reverse breakdown clamps the node", "nonlinear-dc",
        """V1 A 0 DC -12
R1 A K 470
D1 K 0 DZ
.model DZ D(IS=1e-15 N=1.0 BV=5.6 IBV=1m)
.end
""", "dc",
        checks=lambda r: [
            Check("V(K) clamped near -BV", vd, _node(r, "K"), 1e-9,
                  theory="bisection of (Vs-Vd)/R = I_diode(Vd) with the same branch law"),
            Check("breakdown current", i_ref, _element(r, "D1")["i"], 1e-9,
                  theory="the branch current at that node voltage (negative: cathode to anode)"),
            Check("clamp is below the knee", 1, 1 if _node(r, "K") < -bv else 0, 0,
                  mode="qualitative", theory="conducting in breakdown means Vd is past -BV"),
        ],
        notes="Checks both the magnitude and the *sign* of the breakdown current: a sign slip "
              "still satisfies KCL but clamps the wrong rail.")


def case_clamp_pair():
    registry.case(
        "DC-NL-04", "Two-diode positive limiter", "nonlinear-dc",
        """V1 IN 0 DC 8
R1 IN OUT 1k
D1 OUT CLAMP DPOS
V2 CLAMP 0 DC 4
RLOAD OUT 0 10k
.model DPOS D(IS=1e-15 N=1.0)
.end
""", "dc",
        checks=lambda r: [
            Check("upper clamp present", 1, 1 if _node(r, "OUT") > 4.4 else 0, 0, mode="qualitative",
                  theory="D1 conducts when OUT exceeds A + Vbe, holding it near 4.7 V"),
            Check("V(OUT) below the raw input", _node(r, "OUT"), 8.0, 1.0, mode="abs",
                  theory="if limiting happened, |V(OUT)-8| is large; asserted as an inequality below"),
        ],
    )
    registry.cases[-1].checks = lambda r: [
        Check("limiter is clamping (V(OUT) < 5)", 1, 1 if _node(r, "OUT") < 5.0 else 0, 0,
              mode="qualitative", theory="the conducting path to the 4 V rail holds OUT near 4.7 V"),
        Check("clamp voltage within a diode drop of the rail", 4.7, _node(r, "OUT"), 0.25,
              mode="abs", theory="Vrail + Vd(1 mA)"),
        Check("KVL: D1 anode-cathode equals node difference",
              _node(r, "OUT") - _node(r, "CLAMP"), _node(r, "OUT") - 4.0, 1e-12, mode="abs",
              theory="V2 fixes the CLAMP node at exactly 4 V by definition"),
    ]


# ------------------------------------------------------------------ 5. BJT active bias
def case_bjt_fixed_bias():
    """Base resistor from the supply, emitter to ground, collector through RC.

    Hand reference: iterate ``Vbe = Vt*ln(1 + BF*Ib/IS)`` with
    ``Ib = (Vcc - Vbe)/Rb`` (converges monotonically for these values), then
    ``Ic = BF*Ib``.  ``IC/IB`` must read back as BF.
    """
    """Reference: the same transport model, solved as a scalar loop.

    The engine solves the whole node system with Newton; here the base loop is written as
    one equation in Vbe, using the *transport* relation the model implements
    (IC = alphaF*IF, IB = (1-alphaF)*IF with alphaF = BF/(BF+1)), and the base current is
    then IF/(BF+1).  Both paths must land on the same Vbe; matching them tests the stamping
    and the linear algebra, which is the point of a reference circuit.
    """
    vcc, rb, rc, bf, is_ = 10.0, 470e3, 1e3, 200.0, 1e-16
    alpha_f = bf / (bf + 1.0)
    # f(vbe) = base current from the transport model - base current from the base loop
    def f(vbe: float) -> float:
        forward = is_ * (math.exp(min(vbe / VT, 40.0)) - 1.0)
        return (1.0 - alpha_f) * forward - (vcc - vbe) / rb
    vbe = bisect(f, 0.0, 1.2)
    forward = is_ * (math.exp(min(vbe / VT, 40.0)) - 1.0)
    ib = (1.0 - alpha_f) * forward
    ic = alpha_f * forward
    vcollector = vcc - ic * rc
    registry.case(
        "DC-NL-05", "BJT fixed-bias stage in the forward-active region", "nonlinear-dc",
        f"""VCC VCC 0 DC {vcc}
RB VCC B {rb}
RC VCC C {rc}
Q1 C B 0 QM
.model QM NPN(IS={is_} BF={bf})
.end
""", "dc",
        checks=lambda r: [
            Check("V(B)", vbe, _node(r, "B"), 1e-6, theory="log-law inversion of IC=IS*exp(Vbe/Vt)"),
            Check("I(Q1.ic)", ic, _element(r, "Q1")["ic"], 1e-7,
                  theory="IC = alphaF*IF from the same base current"),
            Check("V(C)", vcollector, _node(r, "C"), 1e-7, theory="KVL: VCC - IC*RC"),
            Check("beta read back", bf, _element(r, "Q1")["beta"], 1e-6,
                  theory="IC/IB must equal BF when IKF is unset (alpha cancels)"),
            Check("region", 1, 1 if _element(r, "Q1")["region"] == "forward-active" else 0, 0,
                  mode="qualitative", theory="Vbc reverse-biased => forward active"),
        ],
    )


# ------------------------------------------------------------------ 6. BJT mirror
def case_current_mirror():
    registry.case(
        "DC-NL-06", "Two-transistor current mirror copies the reference", "nonlinear-dc",
        """* Q1 is diode-connected (collector tied to base) and sets Vbe; Q2 copies it.
VCC VCC 0 DC 5
RREF VCC NREF 4.3k
Q1 NREF NREF 0 QM
Q2 OUT NREF 0 QM
RL VCC OUT 1k
.model QM NPN(IS=1e-16 BF=200)
.end
""", "dc",
        checks=lambda r: [
            Check("mirror ratio ~ 1", 1.0,
                   _element(r, "Q2")["ic"] / _element(r, "Q1")["ic"], 0.02,
                   theory="identical models at identical Vbe force identical IC; the load must keep "
                         "the output transistor out of saturation (0.95 mA into 1k => Vc ~ 4 V)"),
            Check("diode-connected Vbe is a plausible junction drop", 1,
                  1 if 0.55 < _node(r, "NREF") < 0.95 else 0, 0, mode="qualitative",
                  theory="a diode-connected BJT at ~1 mA sits near 0.7-0.8 V"),
        ],
    )


# ------------------------------------------------------------------ 7. MOSFET DC load line
def case_mosfet_enhancement_load():
    """Enhancement load line: the exact solution of two equations, one of them quadratic.

    KVL: ``VDD = Id*RL + Vds``;  device (saturation): ``Id = 0.5*KP*(W/L)*(Vgs-VTO)^2``
    with ``Vgs = Vds`` for a diode-connected device.  Bisection on a scalar.
    """
    vdd, rl, kp, vto = 5.0, 1000.0, 2e-4, 2.0          # W/L = 200/100 = 2 in the netlist
    ratio = 200.0 / 100.0

    def residual(vds):
        id_ = 0.5 * kp * ratio * max(vds - vto, 0.0) ** 2
        return vdd - id_ * rl - vds
    vds = bisect(residual, vto, vdd) if residual(vto) * residual(vdd) < 0 else None
    id_ref = (vdd - vds) / rl if vds is not None else 0.0
    registry.case(
        "DC-NL-07", "Diode-connected enhancement MOSFET load point", "nonlinear-dc",
        """VDD D 0 DC 5
RL D OUT 1k
M1 OUT OUT 0 0 NM
.model NM NMOS(LEVEL=1 VTO=2.0 KP=2e-4 L=100u W=200u)
.end
""", "dc",
        checks=lambda r: [
            Check("V(OUT)", vds, _node(r, "OUT"), 1e-7,
                  theory="bisection of VDD = Id*RL + Vds with Id = 0.5*KP*(W/L)*(Vgs-VTO)^2"),
            Check("I(M1)", id_ref, _element(r, "M1")["id"], 1e-7, theory="same root, Ohm on the load"),
        ],
        notes=("Only valid if the device really is in saturation at that point; since it is "
               "diode-connected, Vds = Vgs > Vgs-Vt always, so saturation is guaranteed."),
    )


def case_mosfet_triode():
    kp, ratio, vgs, vds, vto = 2e-4, 2.0, 5.0, 0.2, 2.0
    id_ref = kp * ratio * ((vgs - vto) - 0.5 * vds) * vds
    registry.case(
        "DC-NL-08", "MOSFET deep in the triode region (closed form)", "nonlinear-dc",
        """VDD D 0 DC 0.2
VGS G 0 DC 5
M1 D G 0 0 NM
.model NM NMOS(LEVEL=1 VTO=2.0 KP=2e-4 L=100u W=200u)
.end
""", "dc",
        checks=lambda r: [
            Check("I(M1)", id_ref, _element(r, "M1")["id"], 1e-9,
                  theory="exact level-1 triode formula: Id = KP*(W/L)*((Vgs-Vt-Vds/2)*Vds)"),
            Check("region", 1, 1 if _element(r, "M1")["region"] == "triode" else 0, 0,
                  mode="qualitative", theory="Vds (0.2 V) < Vgs-Vt (3 V)"),
        ],
        notes="Triode has no smoothing ambiguity because the operating point is far from the boundary.",
    )


def case_mosfet_saturation_exact():
    kp, ratio, vgs, vto = 2e-4, 10.0, 3.0, 1.0
    id_ref = 0.5 * kp * ratio * (vgs - vto) ** 2
    registry.case(
        "DC-NL-09", "MOSFET saturation current, exact level-1 value", "nonlinear-dc",
        """VD D 0 DC 3.5
VG G 0 DC 3
M1 D G 0 0 NM
.model NM NMOS(LEVEL=1 VTO=1.0 KP=2e-4 L=100u W=1000u)
.end
""", "dc",
        checks=lambda r: [
            Check("I(M1)", id_ref, _element(r, "M1")["id"], 1e-10,
                  theory="Id = 0.5*KP*(W/L)*(Vgs-Vt)^2 with LAMBDA=0: a closed form, no iteration"),
        ],
        notes=("The smoothed region blend is ~1e-6 V wide, so a point well inside saturation "
               "reproduces the textbook value to solver tolerance.  That is the point of the "
               "test: the smoothing must not change the physics."),
    )


def case_body_effect():
    """Same device, bulk tied to source vs tied to -2.5 V: Id must fall."""
    phi, gamma, vto = 0.6, 0.5, 1.0
    vt0 = vto
    vt_bs = vto + gamma * (math.sqrt(2 * phi + 2.5) - math.sqrt(2 * phi))
    registry.case(
        "DC-NL-10", "Body effect raises the threshold as designed", "nonlinear-dc",
        """VD D 0 DC 3.5
VG G 0 DC 3
VB B 0 DC -2.5
M1 D G 0 B NM
.model NM NMOS(LEVEL=1 VTO=1.0 KP=2e-4 L=100u W=1000u PHI=0.6 GAMMA=0.5)
.end
""", "dc",
        checks=lambda r: [
            Check("threshold shifted", vt_bs, _element(r, "M1")["vt"], 1e-9,
                  theory="Vt = VTO + GAMMA*(sqrt(2*PHI - Vbs) - sqrt(2*PHI)) with Vbs = +2.5 V "
                         "in device convention"),
            Check("current dropped below the zero-bias value", 1,
                  1 if _element(r, "M1")["id"] < 0.5 * 2e-4 * 10 * (3.0 - vt0) ** 2 else 0, 0,
                  mode="qualitative", theory="higher threshold, same gate drive => less current"),
        ],
    )


def register() -> None:
    case_diode_series()
    case_diode_reverse()
    case_zener_clamp()
    case_clamp_pair()
    case_bjt_fixed_bias()
    case_current_mirror()
    case_mosfet_enhancement_load()
    case_mosfet_triode()
    case_mosfet_saturation_exact()
    case_body_effect()
