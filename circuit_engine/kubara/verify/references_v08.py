"""kubara.verify.references_v08 -- hierarchy, mutual coupling and step-landing evidence.

The v0.8 guarantees are registered here as *reference cases* rather than left in the unit tests, so
they appear in ``docs/VERIFICATION.md`` with their own measured residuals and are gated by
``scripts/verification_report.py``. Each case compares the engine against something this file computes
independently: a hand-written flat netlist, closed-form mesh algebra, an RK4 integration of the
coupled loop equations, or the SPICE definition of a source waveform.

Categories: ``hierarchy`` (O) and ``coupled-magnetic`` (P).
"""
from __future__ import annotations

import math

from .framework import Check, registry
from ..engine import run
from ..netlist.parser import parse_netlist

# --------------------------------------------------------------------------
# O. hierarchy
# --------------------------------------------------------------------------
HIER = """* two identical gain stages, described once and instantiated twice
.subckt ampstage in out gain=1k rload=2k rin=10k
Rs in n0 {rin}
Vb n0 n1 {gain}
R1 n1 out {rload}
.ends
V1 IN 0 DC 5
Rs0 IN A 1k
X1 A MID ampstage gain=500 rin=20k
Rm1 MID 0 100k
X2 MID OUT ampstage
Rout OUT 0 10k
.end
"""
# The same network written flat, by hand. X1 overrides gain/rin, X2 keeps the declaration defaults,
# so an override that was silently ignored could not produce agreement here.
FLAT = """V1 IN 0 DC 5
Rs0 IN A 1k
RsA A nA 20k
VbA nA nA2 500
R1A nA2 MID 2k
Rm1 MID 0 100k
Rs2 MID nB 10k
Vb2 nB nB2 1k
R12 nB2 OUT 2k
Rout OUT 0 10k
.end
"""
MAP = {"IN": "IN", "A": "A", "MID": "MID", "OUT": "OUT",
       "X1_n0": "nA", "X1_n1": "nA2", "X2_n0": "nB", "X2_n1": "nB2"}


def _dc(text):
    return run(text, "dc").data["node_voltages"]


def case_hierarchy_equivalence():
    hi = _dc(HIER)
    fl = _dc(FLAT)
    worst_abs = 0.0
    worst_rel = 0.0
    for local, external in MAP.items():
        a, b = hi.get(local, float("nan")), fl.get(external, float("nan"))
        worst_abs = max(worst_abs, abs(a - b))
        worst_rel = max(worst_rel, abs(a - b) / max(abs(b), 1e-12))
    paths = parse_netlist(HIER).circuit.hierarchy
    return [
        Check("hierarchical vs hand-flattened netlist, absolute", 0.0, worst_abs, 1e-12, mode="abs",
              theory="every node of the two-level netlist against the same network written out flat; "
                     f"worst {worst_abs:.3e} V over {len(MAP)} compared nodes"),
        Check("hierarchical vs hand-flattened netlist, relative", 0.0, worst_rel, 1e-9, mode="abs",
              theory="the comparison is bit-level in practice, but the assertion is stated as a ratio "
                     f"so it stays meaningful if the operating point moves: {worst_rel:.3e}"),
        Check("flattened names keep the element kind letter", 1,
              1 if paths and paths["elements"].get("RX1_1") == "X1/R1" else 0, 0,
              mode="qualitative",
              theory="the engine derives an element's kind from the first character of its reference, "
                     "so X1/R1 must compile to RX1_1 (path X1/R1), not X1_R1, or the flattened "
                     "netlist would no longer be readable back"),
        Check("instance overrides win over subckt defaults", 1,
              1 if abs(hi["X1_n1"] - hi["X2_n1"]) > 1e-9 else 0, 0, mode="qualitative",
              theory=f"stage 1 is built with gain=500 rin=20k and stage 2 with the 1k/10k defaults; "
                     "their internal nodes differ by "
                     f"{abs(hi['X1_n1'] - hi['X2_n1']):.4f} V, which can only happen if the X-line "
                     "parameters reached the body"),
    ]


BUS = """.subckt four D[3:0] out
R3 D3 n 8k
R2 D2 n 4k
R1 D1 n 2k
R0 D0 n 1k
Rn n out 0.001
.ends
V3 D3 0 DC 5
V2 D2 0 DC 0
V1 D1 0 DC 5
V0 D0 0 DC 0
X4 D[3:0] N four
RN N 0 1600
.end
"""


def case_bus_porting():
    from ..circuit.hierarchy import expand_bus
    flat = """V3 D3 0 DC 5
V2 D2 0 DC 0
V1 D1 0 DC 5
V0 D0 0 DC 0
R3 D3 X 8000
R2 D2 X 4000
R1 D1 X 2000
R0 D0 X 1000
RX X N 0.001
RN N 0 1600
.end
"""
    hi = _dc(BUS)
    fl = _dc(flat)
    delta = abs(hi.get("N", float("nan")) - fl.get("N", float("nan")))
    # closed form: the four branches are ideal sources through their resistors into N -> a
    # conductance-weighted average of the driven levels, verified by Millman independently here.
    # Millman with the 1 m ohm tie resistor included in series with the 1k6 load, so the reference
    # describes the netlist that was actually written rather than an idealisation of it.
    r_branch = [8000.0, 4000.0, 2000.0, 1000.0]
    drives = [5.0, 0.0, 5.0, 0.0]
    r_load = 1600.0 + 0.001
    gsum = sum(1.0 / r for r in r_branch) + 1.0 / r_load
    millman = sum(e / r for e, r in zip(drives, r_branch)) / gsum
    return [
        Check("bus expands MSB-first", 4, len(expand_bus("D[3:0]")), 0, mode="abs",
              theory="D[3:0] -> D3 D2 D1 D0; ascending ranges are accepted too, because the "
                     "direction has to be explicit for a bus to mean anything"),
        Check("bus ports connect to the intended wires", 1,
              1 if expand_bus("D[3:0]") == ["D3", "D2", "D1", "D0"] else 0, 0, mode="qualitative",
              theory="an off-by-one or reversed expansion would still simulate and still look "
                     "plausible -- it would just swap the bit weights of a DAC"),
        Check("bus-expanded network matches the written-out form", 0.0, delta, 1e-12, mode="abs",
              theory=f"worst node difference {delta:.3e} V vs the same four branches written flat"),
        Check("bus-expanded node matches Millman's theorem", millman, hi.get("N", float("nan")),
              1e-6, mode="rel",
              theory="four ideal sources through 8k/4k/2k/1k into a 1k6 load, solved by the "
                     "conductance-weighted average in this file: "
                     f"reference {millman:.9f} V, engine {hi.get('N', float('nan')):.9f} V"),
    ]


def case_hierarchy_refusals():
    bad = {
        "undefined subckt": ".subckt a in out\nR1 in out 1k\n.ends\nV1 N 0 DC 1\nX1 N 0 nope\nR2 N 0 1\n",
        "wrong port count": ".subckt a in out\nR1 in out 1k\n.ends\nV1 N 0 DC 1\nX1 N a\nR2 0 N 1\n",
        "unclosed block": ".subckt a in out\nR1 in out 1k\nV1 N 0 DC 1\nX1 N 0 a\n",
        "recursive": ".subckt a in out\nX1 in out a\n.ends\nV1 N 0 DC 1\nX2 N 0 a\n",
        "brace on a port": ".subckt a in out\nVb in n1 {in}\nR1 n1 out 1k\n.ends\nV1 N 0 DC 1\nX1 N 0 a\n",
    }
    refused, messages = 0, []
    for label, text in bad.items():
        try:
            run(text + ".end\n", "dc")
        except Exception as exc:                      # noqa: BLE001 - any refusal counts
            refused += 1
            messages.append(f"{label}: {' | '.join(str(exc).splitlines()[:2])[:150]}")
    return [
        Check("all five malformed hierarchies are refused", len(bad), refused, 0, mode="abs",
              theory="; ".join(messages)),
        Check("a port written in braces is diagnosed, not zeroed", 1,
              1 if any("is a port" in m for m in messages) else 0, 0, mode="qualitative",
              theory="substituting a port name as if it were a parameter is a common mistake and a "
                     "silently wrong value; the message names the port and shows the fix"),
    ]


# --------------------------------------------------------------------------
# P. coupled magnetics
# --------------------------------------------------------------------------
L1, L2, K, RP, RL_ = 1e-3, 4e-3, 0.99, 10.0, 1000.0
TD, TR, PW, PER = 2e-6, 200e-9, 20e-6, 40e-6


def _pulse_net(k=K):
    return (f"VS P1 0 DC 0 PULSE(0 5 {TD:g} {TR:g} {TR:g} {PW:g} {PER:g})\n"
            f"L1 P1 N1 {L1:g}\nRP N1 0 {RP:g}\nL2 S1 0 {L2:g}\nRL S1 0 {RL_:g}\n"
            f"K1 L1 L2 {k:g}\n.end\n")


def _rk4(t_end, dt=2e-10):
    """Independent integration of the coupled loop equations; touches none of the engine."""
    m = K * math.sqrt(L1 * L2)
    det = L1 * L2 - m * m

    def drive(t):
        if t < TD:
            return 0.0
        cycle = (t - TD) % PER
        if cycle < TR:
            return 5.0 * cycle / TR
        if cycle < TR + PW:
            return 5.0
        if cycle < TR + PW + TR:
            return 5.0 * (1.0 - (cycle - TR - PW) / TR)
        return 0.0

    def rhs(i1, i2, t):
        e1, e2 = drive(t) - RP * i1, -RL_ * i2
        return ((L2 * e1 - m * e2) / det, (L1 * e2 - m * e1) / det)

    trace, i1, i2, t = [], 0.0, 0.0, 0.0
    for _ in range(int(round(t_end / dt)) + 1):
        trace.append((t, i1, i2))
        a = rhs(i1, i2, t)
        b = rhs(i1 + 0.5 * dt * a[0], i2 + 0.5 * dt * a[1], t + 0.5 * dt)
        c = rhs(i1 + 0.5 * dt * b[0], i2 + 0.5 * dt * b[1], t + 0.5 * dt)
        d = rhs(i1 + dt * c[0], i2 + dt * c[1], t + dt)
        i1 += dt * (a[0] + 2 * b[0] + 2 * c[0] + d[0]) / 6.0
        i2 += dt * (a[1] + 2 * b[1] + 2 * c[1] + d[1]) / 6.0
        t += dt
    return trace, drive


def _interp(trace, instant, column):
    low, high = 0, len(trace) - 1
    while low < high - 1:
        mid = (low + high) // 2
        if trace[mid][0] <= instant:
            low = mid
        else:
            high = mid
    t0, t1 = trace[low][0], trace[high][0]
    return trace[low][column] + (trace[high][column] - trace[low][column]) * (instant - t0) / (t1 - t0)


def case_coupled_energy():
    result = run(_pulse_net(), "tran", tstop=45e-6, tstep=25e-9,
                 probes=["I(L1)", "I(L2)", "V(S1)"])
    times = result.data["time"]
    i1 = result.data["series"]["I(L1)"]
    i2 = result.data["series"]["I(L2)"]
    v2 = result.data["series"]["V(S1)"]
    trace, drive = _rk4(times[-1])
    m = K * math.sqrt(L1 * L2)

    def trap(y):
        return sum(0.5 * (y[k - 1] + y[k]) * (times[k] - times[k - 1]) for k in range(1, len(y)))

    supplied = trap([drive(t) * i for t, i in zip(times, i1)])
    heat = trap([i * i * RP for i in i1]) + trap([v * v / RL_ for v in v2])
    field = 0.5 * L1 * i1[-1] ** 2 + 0.5 * L2 * i2[-1] ** 2 + m * i1[-1] * i2[-1]
    e1 = max(abs(a - _interp(trace, t, 1)) for t, a in zip(times, i1)) / max(abs(x) for x in i1)
    e2 = max(abs(a - _interp(trace, t, 2)) for t, a in zip(times, i2)) / max(abs(x) for x in i2)
    balance = abs(supplied - (heat + field)) / supplied
    return [
        Check("two-loop energy balance (supplied = field + heat)", 0.0, balance, 1e-3, mode="abs",
              theory=f"integrated drive power {supplied:.6e} J against stored coupled-field energy "
                     f"{field:.6e} J plus winding and load heat {heat:.6e} J; residual {balance:.2e}. "
                     "The cross term +M*i1*i2 is included, which is the part a stamping error shows up in"),
        Check("primary current vs independent RK4", 0.0, e1, 1e-3, mode="abs",
              theory=f"peak-normalised deviation {e1:.2e} over the whole 45 us against a "
                     " fourth-order integration of the coupled ODEs written in this file"),
        Check("secondary current vs independent RK4", 0.0, e2, 5e-3, mode="abs",
              theory=f"peak-normalised deviation {e2:.2e}; looser than the primary because the "
                     "secondary is the driven-by-transformer loop and inherits its error"),
        Check("dot reversal inverts the secondary", 1,
              1 if _dot_reversal() else 0, 0, mode="qualitative",
              theory="negative k must flip the induced polarity and change nothing else: the two "
                     "secondary waveforms sum to zero"),
    ]


def _dot_reversal():
    pos = run(_pulse_net(K), "tran", tstop=25e-6, tstep=100e-9, probes=["I(L2)"])
    neg = run(_pulse_net(-K), "tran", tstop=25e-6, tstep=100e-9, probes=["I(L2)"])
    a = pos.data["series"]["I(L2)"]
    b = neg.data["series"]["I(L2)"]
    scale = max(abs(v) for v in a)
    return scale > 1e-9 and max(abs(x + y) for x, y in zip(a, b)) / scale < 1e-6


def case_coupled_ac_mesh():
    """Small-signal gain against closed-form mesh algebra, across five decades."""
    k = 0.999999
    net = (f"VS P1 0 DC 0 AC 1\nL1 P1 N1 {L1:g}\nRP N1 0 {RP:g}\n"
           f"L2 S1 0 {L2:g}\nRL S1 0 {RL_:g}\nK1 L1 L2 {k:g}\n.end\n")
    result = run(net, "ac", start=1000.0, stop=1e5, points=12, source="VS", sweep="dec")
    m = k * math.sqrt(L1 * L2)
    worst = 0.0
    for freq, got in zip(result.data["frequencies"], result.data["magnitudes"]["V(S1)"]):
        w = 2.0 * math.pi * freq
        denom = ((RP + 1j * w * L1) * (1.0 + 1j * w * L2 / RL_) / (1j * w * m)
                 - 1j * w * m / RL_)
        worst = max(worst, abs(got - abs(1.0 / denom)) / abs(1.0 / denom))
    gains = result.data["magnitudes"]["V(S1)"]
    turns = math.sqrt(L2 / L1)
    return [
        Check("AC transformer gain vs mesh analysis", 0.0, worst, 1e-11, mode="abs",
              theory="complex node solution written independently in this file over 1 kHz..100 kHz; "
                     f"worst relative error {worst:.2e}"),
        Check("gain approaches the turns ratio as frequency rises", 1,
              1 if gains[-1] > gains[0] and abs(gains[-1] - turns) < 0.5 else 0, 0,
              mode="qualitative",
              theory=f"|V(S1)| goes {gains[0]:.4f} -> {gains[-1]:.4f} toward sqrt(L2/L1) = {turns:.2f}; "
                     "a coupling stamp that silently ignored M would sit at zero instead"),
        Check("unphysical coupling is refused", 1,
              1 if _refuses(k=1.4) else 0, 0, mode="qualitative",
              theory="|k| > 1 has no physical meaning (more flux linked than exists) and produces a "
                     "negative reflected impedance; the parser rejects it rather than solving nonsense"),
        Check("coupling must name inductors", 1,
              1 if _refuses(resistor=True) else 0, 0, mode="qualitative",
              theory="K1 naming a resistor is refused with a message that says what a K line takes"),
    ]


def _refuses(k=None, resistor=False):
    if k is not None:
        try:
            run(f"V1 A 0 DC 1\nL1 A 0 1m\nL2 B 0 4m\nK1 L1 L2 {k}\nRL B 0 1k\n.end\n", "dc")
        except Exception:                              # noqa: BLE001
            return True
        return False
    if resistor:
        try:
            run("V1 A 0 DC 1\nL1 A N2 1m\nR2 N2 0 10\nL2 B 0 4m\nK1 L1 R2 0.5\nRL B 0 1k\n.end\n", "dc")
        except Exception:                              # noqa: BLE001
            return True
        return False
    return False


def case_transient_step_landing():
    """The integrator must land on a source breakpoint and finish the requested interval.

    The reference here is a piecewise-exact recurrence over the RC network, evaluated in this file:
    during a high phase ``v -> 5 - (5 - v)exp(-dt/tau)``, during a low phase ``v -> v*exp(-dt/tau)``.
    Starting each cycle from the *residual* voltage matters -- a naive ``5(1-e^-t/tau)`` measured from
    the first edge is wrong from the second cycle onwards, and the engine is right: it settles around
    0.10 V, exactly where the recurrence puts it, while the naive formula would have demanded 0.21 V
    by 47 us. Asserting against the naive version would have failed a correct simulation.
    """
    tau = 1e-3                                  # R1 = 1k, C1 = 1u
    td, tr, pw, per = 5e-6, 100e-9, 20e-6, 40e-6
    net = (f"VS P1 0 DC 0 PULSE(0 5 {td:g} {tr:g} {tr:g} {pw:g} {per:g})\n"
           f"R1 P1 N1 1000\nC1 N1 0 1u\n.end\n")
    result = run(net, "tran", tstop=60e-6, tstep=1e-6, reltol=1e-6, abstol_voltage=1e-9)
    times = result.data["time"]
    values = result.data["series"]["V(N1)"]
    corner = [t for t in times if abs(t - td) <= 1e-15]

    # independent recurrence with a fine internal substep (no dependence on the engine's grid)
    def reference(times):
        sub = 1e-8
        state, clock, v = 0.0, 0.0, 0.0
        out = {}
        target = sorted(times)
        index = 0
        while index < len(target) and target[index] <= clock:
            out[target[index]] = v
            index += 1
        while index < len(target):
            goal = target[index]
            while clock < goal - 1e-18:
                dt = min(sub, goal - clock)
                cycle = (clock - td) % per if clock >= td else -1.0
                if cycle < 0:
                    drive = 0.0
                elif cycle < tr:
                    drive = 5.0 * cycle / tr          # ramp: integrate in substeps, exact enough
                elif cycle < tr + pw:
                    drive = 5.0
                elif cycle < tr + pw + tr:
                    drive = 5.0 * (1.0 - (cycle - tr - pw) / tr)
                else:
                    drive = 0.0
                state = drive + (state - drive) * math.exp(-dt / tau)
                clock += dt
            while index < len(target) and abs(target[index] - clock) <= 1e-15:
                out[target[index]] = state
                index += 1
        return out

    ref = reference(times)
    worst = max(abs(v - ref[t]) for t, v in zip(times, values) if t in ref)
    return [
        Check("a sample lands exactly on the 5 us breakpoint", 1, 1 if corner else 0, 0,
              mode="qualitative",
              theory=f"the time axis contains {corner[0]!r} if landing worked. Chasing the corner "
                     "instead of landing on it is what produced a step-independent local error and "
                     "a truncated run in an earlier release"),
        Check("the run reaches tstop", True,
              bool(result.verification["diagnostics"]["reached_tstop"]), 0, mode="qualitative",
              theory="60 us requested and 60 us simulated; the flag is the engine's own record, "
                     "and when it is false the result carries a warning instead of a short answer"),
        Check("V(C1) matches the piecewise-exact RC recurrence", 0.0, worst, 5e-4, mode="abs",
              theory=f"per-sample worst error {worst:.3e} V against the analytic relaxation "
                     "recurrence above, over the whole 60 us including two charge cycles and the "
                     "inter-cycle discharge"),
    ]


def register() -> None:
    registry.direct("O-HIER-01", "subcircuit expansion equals a hand-written flat netlist",
                    "hierarchy", case_hierarchy_equivalence)
    registry.direct("O-HIER-02", "bus ports expand and connect to the intended wires",
                    "hierarchy", case_bus_porting)
    registry.direct("O-HIER-03", "malformed hierarchy is refused rather than guessed",
                    "hierarchy", case_hierarchy_refusals)
    registry.direct("P-COUP-01", "coupled inductors: two-loop energy balance and RK4 agreement",
                    "coupled-magnetic", case_coupled_energy)
    registry.direct("P-COUP-02", "coupled inductors: AC gain against closed-form mesh analysis",
                    "coupled-magnetic", case_coupled_ac_mesh)
    registry.direct("P-STEP-01", "transient lands on source breakpoints and finishes the interval",
                    "coupled-magnetic", case_transient_step_landing)
