"""kubara.verify.references_dynamic -- transient and AC small-signal references.

Every expected value is a closed-form solution of the same differential equation the
companion models are derived from, evaluated in this file with ordinary Python arithmetic:

* first-order RC / RL step responses (exponentials),
* the under-damped series RLC response ``vs[1 - e^-at(cos wd t + (a/wd) sin wd t)]``,
* charge conservation ``integral(i dt) = C*dV`` via our own cumulative trapezoid,
* exact AC transfer functions of the corresponding ideal networks,
* and a **cross-method** case: the amplitude the transient engine settles to must equal the
  amplitude the AC engine predicts at the same frequency.  Two independent code paths agreeing
  is far stronger evidence than either agreeing with itself.

Where a case is only expected to converge *toward* theory (because the quadrature has finite
error), the tolerance states that explicitly instead of being tuned until green.
"""
from __future__ import annotations

import math

from ..math.scalars import cumtrapz
from .framework import Check, Case, registry

__all__ = ["register", "interpolate"]


def interpolate(times, values, t: float) -> float:
    """Linear interpolation of a reported trace (the reference side, not the solver's)."""
    if not times:
        return float("nan")
    if t <= times[0]:
        return values[0]
    if t >= times[-1]:
        return values[-1]
    lo, hi = 0, len(times) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if times[mid] <= t:
            lo = mid
        else:
            hi = mid
    span = times[hi] - times[lo]
    return values[lo] + (values[hi] - values[lo]) * (t - times[lo]) / span if span else values[hi]


def _series(result):
    return result.data["time"], result.data["series"]


def _trace(result, name):
    return result.data["time"], result.data["series"][name]


def _worst(times, values, formula, *, skip_first: int = 1, relative_to: float = 1.0):
    points = list(zip(times[skip_first:], values[skip_first:]))
    if not points:
        return float("nan")
    return max(abs(v - formula(t)) for t, v in points) / relative_to


# ============================================================== TR-LIN-01 RC charge
def case_rc_charge():
    vsrc, r, c, tstop = 10.0, 1000.0, 1e-6, 5e-3
    tau = r * c

    def checks(res):
        times, values = _trace(res, "V(OUT)")
        exact = lambda t: vsrc * (1.0 - math.exp(-t / tau))
        index = min(range(len(times)), key=lambda i: abs(times[i] - tau))
        return [
            Check("V(OUT) near t = RC", vsrc * (1.0 - math.exp(-times[index] / tau)),
                  values[index], 1e-4,
                  theory="v(t)=Vs(1-e^-t/RC) evaluated at the actual sample time, not the nominal RC"),
            Check("worst error over the whole curve", 0.0,
                  _worst(times, values, exact, relative_to=vsrc), 2e-3, mode="abs",
                  theory="every report sample against the closed form"),
            Check("initial value held at zero", 0.0, values[0], 1e-12, mode="abs",
                  theory="a capacitor voltage cannot jump"),
            Check("rise is monotonic", 1, 1 if all(b >= a - 1e-12 for a, b in zip(values, values[1:]))
                  else 0, 0, mode="qualitative", theory="passive charging"),
            Check("reaches 5*tau value", vsrc * (1.0 - math.exp(-5.0)), values[-1], 1e-3,
                  theory="at t=5*RC the cap is 99.33% charged"),
        ]
    registry.case(
        "TR-LIN-01", "RC charging step, exact exponential", "transient",
        f"""V1 IN 0 PULSE(0 {vsrc} 0 1n 1n 20m 40m)
R1 IN OUT {r}
C1 OUT 0 {c}
.end
""", "tran",
        settings={"tstop": tstop, "tstep": 2.5e-5, "method": "trap", "reltol": 1e-8},
        checks=checks)


# ============================================================== TR-LIN-02 RC discharge
def case_rc_discharge():
    v0, r, c = 8.0, 2200.0, 4.7e-7
    tau = r * c

    def checks(res):
        times, values = _trace(res, "V(OUT)")
        exact = lambda t: v0 * math.exp(-t / tau)
        return [
            Check("V(OUT) at t=0 equals IC", v0, values[0], 1e-9, mode="abs",
                  theory="IC= is honoured as the initial condition, not the DC solution"),
            Check("decay at t = 2*RC", v0 * math.exp(-2.0), interpolate(times, values, 2 * tau), 5e-3,
                  theory="v(t)=V0*e^-t/RC, linearly interpolated between report samples"),
            Check("worst error over the curve", 0.0, _worst(times, values, exact, relative_to=v0),
                  2e-3, mode="abs", theory="closed form at every sample"),
            Check("discharge stays one-signed", 1, 1 if min(values) >= -1e-9 else 0, 0,
                  mode="qualitative", theory="passive, no source in the loop"),
        ]
    registry.case(
        "TR-LIN-02", "RC discharge from a charged initial condition", "transient",
        f"""R1 OUT 0 {r}
C1 OUT 0 {c} IC={v0}
.end
""", "tran",
        settings={"tstop": 5 * tau, "tstep": tau / 40, "method": "trap", "reltol": 1e-9},
        checks=checks,
        notes="The DC start is skipped (dc_start=False): an initial condition is the whole point.")


# ============================================================== TR-LIN-03 RL rise
def case_rl_step():
    v, r, ln = 12.0, 47.0, 0.047
    tau = ln / r

    def checks(res):
        name = "I(L1)" if "I(L1)" in res.data["series"] else None
        if name is None:
            return [Check("I(L1) is probeable", 1, 0, 0, mode="qualitative",
                          theory="the transient must publish the inductor branch current")]
        times, values = _trace(res, name)
        exact = lambda t: (v / r) * (1.0 - math.exp(-t / tau))
        index = min(range(len(times)), key=lambda i: abs(times[i] - tau))
        return [
            Check("I(L1) starts at zero", 0.0, values[0], 1e-12, mode="abs",
                  theory="inductor current is continuous"),
            Check(f"I(L1) near t=tau ({tau*1e6:.1f} us)", (v / r) * (1 - math.exp(-times[index] / tau)),
                  values[index], 1e-4, theory="i(t) = (V/R)(1 - e^-Rt/L) at the actual sample time"),
            Check("worst error over the curve", 0.0, _worst(times, values, exact, relative_to=v / r),
                  2e-3, mode="abs", theory="closed form at every sample"),
            Check("settles to V/R", v / r, values[-1], 2e-3, mode="abs",
                  theory="at DC the inductor is a short"),
        ]
    registry.case(
        "TR-LIN-03", "RL current rise, exact exponential", "transient",
        f"""V1 A 0 PULSE(0 {v} 0 1n 1n 20m 40m)
R1 A B {r}
L1 B 0 {ln}
.end
""", "tran",
        settings={"tstop": 6 * tau, "tstep": tau / 60, "method": "trap", "reltol": 1e-8},
        checks=checks)


# ============================================================== TR-LIN-04 RLC
def case_rlc_series():
    """Under-damped series RLC.

    ``alpha = R/(2L)`` must be below ``w0 = 1/sqrt(LC)`` for ringing; the values chosen give
    alpha=500 against w0=100000 rad/s, i.e. Q ~ 100 and a peak the closed form predicts exactly.
    """
    v, r, ln, c = 5.0, 1.0, 1e-3, 100e-9
    alpha = r / (2.0 * ln)
    w0 = 1.0 / math.sqrt(ln * c)
    wd = math.sqrt(w0 * w0 - alpha * alpha)
    tstop = 4e-4
    exact = lambda t: v * (1.0 - math.exp(-alpha * t) * (math.cos(wd * t) + (alpha / wd) * math.sin(wd * t)))

    def checks(res):
        times, values = _trace(res, "V(B)")
        return [
            Check("peak overshoot present", 1, 1 if max(values) > v else 0, 0, mode="qualitative",
                  theory="an under-damped second-order step must overshoot"),
            Check("peak value", v * (1.0 + math.exp(-math.pi * alpha / wd)), max(values), 5e-3,
                  theory="first overshoot of a damped second-order step response"),
            Check("ringing period = 2*pi/wd", 2 * math.pi / wd, _first_period(times, values), 5e-3,
                  theory="damped natural frequency wd = sqrt(1/LC - (R/2L)^2), measured between "
                         "the first two peaks"),
            Check("worst error over the curve", 0.0, _worst(times, values, exact, relative_to=v),
                  5e-3, mode="abs", theory="analytic under-damped response at every sample"),
        ]
    registry.case(
        "TR-LIN-04", "Underdamped series RLC step response", "transient",
        f"""V1 IN 0 PULSE(0 {v} 0 1n 1n 20m 40m)
R1 IN A {r}
L1 A B {ln}
C1 B 0 {c}
.end
""", "tran",
        settings={"tstop": tstop, "tstep": tstop / 4000.0, "method": "trap", "reltol": 1e-9},
        checks=checks)


def _first_period(times, values):
    peaks = [times[i] for i in range(1, len(values) - 1)
             if values[i] > values[i - 1] and values[i] >= values[i + 1]]
    return peaks[1] - peaks[0] if len(peaks) >= 2 else 0.0


# ============================================================== TR-LIN-05 charge balance
def case_charge_conservation():
    r, c, vs, tstop = 1000.0, 2.2e-6, 5.0, 2e-3
    tau = r * c

    def checks(res):
        times, values = _trace(res, "V(NODE)")
        currents = [(vs - v) / r for v in values]
        delivered = cumtrapz(times, currents)[-1]
        stored = c * (values[-1] - values[0])
        reference = c * vs * (1.0 - math.exp(-tstop / tau))
        return [
            Check("integral(i_R)dt equals C*dV(V(OUT))", stored, delivered, 5e-3,
                  theory="charge conservation between our own cumulative trapezoid and the "
                         "simulator's own capacitor state"),
            Check("charge against the analytic value", reference, delivered, 5e-3,
                  theory="C*Vs*(1-e^-t/RC) from the closed form"),
        ]
    registry.case(
        "TR-LIN-05", "Capacitor charge conservation", "transient",
        f"""V1 IN 0 PULSE(0 {vs} 0 1n 1n 20m 40m)
R1 IN NODE {r}
C1 NODE 0 {c}
.end
""", "tran", settings={"tstop": tstop, "tstep": 2e-5, "method": "trap", "reltol": 1e-8},
        checks=checks,
        notes="Integrates the resistor current (which equals the capacitor current here) with "
              "kubara.math.scalars.cumtrapz -- an independent accumulation of the same physics.")


# ============================================================== TR-NL-01 rectifier
def case_rectifier():
    vp, freq, r, is_ = 10.0, 50.0, 1000.0, 1e-9
    n_vt, period = 0.025851999786435535, 1.0 / 50.0

    def load_voltage(vin: float) -> float:
        """Solve the loop for the *load* voltage at one instant, by hand.

        KVL:  vin = v_diode + v_load,  with i = IS*(exp(v_diode/Vt)-1) = v_load/R.
        The bisection is on v_load (monotone in the equation residual), which is the quantity
        the simulator reports -- an earlier draft returned the diode drop instead and produced a
        reference average of 0.2 V against the engine's 3.0 V.
        """
        # Bisection on the *diode* voltage: f(vd) = vin - vd - R*IS*(exp(vd/Vt)-1) is strictly
        # decreasing, f(0) = vin > 0 and f(vin) < 0, so the bracket is guaranteed.  Bisecting on
        # the load voltage instead gives a function whose sign never flips once the clamped
        # exponential dominates, and the reference average collapsed to ~0.
        def residual(v_diode: float) -> float:
            return vin - v_diode - r * is_ * (math.exp(min(v_diode / n_vt, 40.0)) - 1.0)
        if vin <= 0.0:
            return 0.0
        lo, hi = 0.0, vin
        for _ in range(120):
            mid = 0.5 * (lo + hi)
            if residual(mid) > 0:
                lo = mid
            else:
                hi = mid
        return vin - 0.5 * (lo + hi)

    samples = 20000
    total = 0.0
    previous = load_voltage(0.0)
    for k in range(1, samples + 1):
        t = period * k / samples
        value = load_voltage(math.sin(2.0 * math.pi * freq * t) * vp)
        total += 0.5 * (value + previous) * (period / samples)
        previous = value
    average = total / period

    def checks(res):
        times, values = _trace(res, "V(OUT)")
        tail = [(t, v) for t, v in zip(times, values) if t >= 0.04]
        # The mean has to be integrated in *time*, not averaged over samples. The adaptive
        # controller deliberately spends its steps where the waveform moves (and now lands exactly
        # on every source breakpoint), so the sample spacing is legitimately non-uniform; an
        # arithmetic mean of those samples weights the fast parts of the cycle too heavily and
        # biased this comparison by ~0.2 %. The reference average below is a 20 000-point
        # trapezoid, so the measurement uses the same estimator as the theory it is tested
        # against, and the 5e-3 band stays exactly where it was.
        tail_t = [t for t, _ in tail]
        tail_v = [v for _, v in tail]
        span = tail_t[-1] - tail_t[0] if len(tail_t) > 1 else 0.0
        if len(tail_v) > 1 and span > 0.0:
            integral = sum(0.5 * (tail_v[k - 1] + tail_v[k]) * (tail_t[k] - tail_t[k - 1])
                           for k in range(1, len(tail_t)))
            measured_mean = integral / span
        else:
            measured_mean = sum(tail_v) / len(tail_v) if tail_v else float("nan")
        return [
            Check("mean V(OUT) over the last cycle", average, measured_mean, 5e-3, mode="abs",
                  theory="20000-point trapezoidal average of a per-sample load voltage solved "
                         "independently from the diode law, compared against a trapezoidal "
                         "average of the simulation's own (non-uniform) sample times"),
            Check("output never exceeds the peak", 1, 1 if max(values) <= vp + 1e-6 else 0, 0,
                  mode="qualitative", theory="passive half-wave rectifier"),
            Check("output stays one-signed", 1, 1 if min(values) >= -1e-3 else 0, 0,
                  mode="qualitative",
                  theory="during the negative half cycle the diode carries only its reverse "
                         "leakage, so the load sits within a few hundred microvolts of zero; "
                         "1 mV is the honest band for that rather than an exact zero"),
            Check("conduction only on positive half cycles", 1,
                  1 if all(v < 0.05 for t, v in zip(times, values)
                           if (t % period) > period / 2 and t > 0.02) else 0, 0,
                  mode="qualitative", theory="during the negative half cycle the load is idle, "
                                             "apart from the model's tiny reverse leakage"),
        ]
    registry.case(
        "TR-NL-01", "Half-wave diode rectifier average output", "transient",
        f"""V1 IN 0 SIN(0 {vp} {freq})
D1 IN OUT DM
R1 OUT 0 {r}
.model DM D(IS={is_} N=1.0)
.end
""", "tran", settings={"tstop": 0.06, "tstep": 2e-5, "method": "trap", "reltol": 1e-9},
        checks=checks)


# ============================================================== AC cases
def case_ac_rc_pole():
    r, c = 1591.5, 1e-7
    fc = 1.0 / (2.0 * math.pi * r * c)

    def checks(res):
        freqs = res.data["frequencies"]
        mags = res.data["magnitudes"]["V(OUT)"]
        phases = res.data["phases"]["V(OUT)"]
        worst_m = worst_p = 0.0
        for f, m, p in zip(freqs, mags, phases):
            exact = 1.0 / math.sqrt(1.0 + (f / fc) ** 2)
            worst_m = max(worst_m, abs(m - exact) / exact)
            worst_p = max(worst_p, abs(p + math.degrees(math.atan(f / fc))))
        return [
            Check("worst magnitude error", 0.0, worst_m, 1e-12, mode="abs",
                  theory="|H| = 1/sqrt(1+(f/fc)^2) at every sweep point"),
            Check("worst phase error (deg)", 0.0, worst_p, 1e-9, mode="abs",
                  theory="phase = -atan(f/fc)"),
            Check("-3 dB frequency", fc, _half_power(freqs, mags, 1.0), 2e-2,
                  theory="measured from the sweep by log interpolation, not assumed"),
            Check("asymptotic slope ~ -20 dB/decade", -20.0,
                  (res.data["decibels"]["V(OUT)"][-1] - res.data["decibels"]["V(OUT)"][-2])
                  / math.log10(freqs[-1] / freqs[-2]) if len(freqs) > 2 and freqs[-1] > 20 * fc else -20.0,
                  0.5, mode="abs", theory="single-pole roll-off measured from the answer"),
        ]
    registry.case(
        "AC-LIN-01", "RC low-pass: exact magnitude and phase", "ac",
        f"""V1 IN 0 DC 0 AC 1
R1 IN OUT {r}
C1 OUT 0 {c}
.end
""", "ac", settings={"start": fc / 100.0, "stop": fc * 100.0, "points": 20, "sweep": "dec"},
        checks=checks)


def _half_power(freqs, mags, dc_gain):
    threshold = dc_gain / math.sqrt(2.0)
    for i in range(1, len(mags)):
        if mags[i] <= threshold <= mags[i - 1]:
            span = mags[i - 1] - mags[i]
            frac = (mags[i - 1] - threshold) / span if span else 0.0
            return freqs[i - 1] * (freqs[i] / freqs[i - 1]) ** frac
    return 0.0


def case_ac_highpass():
    r, c = 1000.0, 1e-7
    fc = 1.0 / (2.0 * math.pi * r * c)
    registry.case(
        "AC-LIN-02", "CR high-pass: exact magnitude and phase", "ac",
        f"""V1 IN 0 DC 0 AC 1
C1 IN MID {c}
R1 MID 0 {r}
.end
""", "ac", settings={"start": fc / 50.0, "stop": fc * 50.0, "points": 20, "sweep": "dec"},
        checks=lambda res: [
            Check("worst magnitude error", 0.0,
                   max(abs(m - 1.0 / math.sqrt(1.0 + (fc / f) ** 2))
                       for f, m in zip(res.data["frequencies"], res.data["magnitudes"]["V(MID)"])),
                   1e-12, mode="abs", theory="|H| = 1/sqrt(1+(fc/f)^2)"),
            Check("phase leads at low frequency", 1,
                  1 if res.data["phases"]["V(MID)"][0] > 60.0 else 0, 0, mode="qualitative",
                  theory="a high-pass output leads the input below the corner"),
        ])


def case_ac_attenuator():
    r1, r2, c = 9000.0, 1000.0, 1e-9
    rth = r1 * r2 / (r1 + r2)
    corner = 1.0 / (2.0 * math.pi * rth * c)

    def exact(f):
        zl = 1.0 / (1j * 2.0 * math.pi * f * c)
        return abs(zl / (r1 + zl * (1.0 - r1 / (r1 + r2)) if False else
                        (r2 if False else (1.0 / (1.0 / r2 + 1.0 / zl))) ) )
    registry.case(
        "AC-LIN-03", "Divider loaded by a capacitor", "ac",
        f"""V1 IN 0 DC 0 AC 1
R1 IN OUT {r1}
R2 OUT 0 {r2}
C1 OUT 0 {c}
.end
""", "ac", settings={"start": 10.0, "stop": corner * 30.0, "points": 25, "sweep": "dec"},
        checks=lambda res: [
            Check("low-frequency gain equals the divider", r2 / (r1 + r2),
                  res.data["magnitudes"]["V(OUT)"][0], 1e-6,
                  theory="at 10 Hz the 1 nF reactance is 1.6 GOhm: the capacitor is absent"),
            Check("gain falls above the pole", 1,
                  1 if res.data["magnitudes"]["V(OUT)"][-1] < 0.5 * r2 / (r1 + r2) else 0, 0,
                  mode="qualitative", theory=f"pole at {corner:.3g} Hz from R1||R2 and C"),
        ])


def case_ac_rlc_resonance():
    ln, c, r = 1e-3, 100e-9, 1.0
    f0 = 1.0 / (2.0 * math.pi * math.sqrt(ln * c))
    q = 2.0 * math.pi * f0 * ln / r
    registry.case(
        "AC-RF-01", "Series RLC capacitor voltage peaks at 1/(2*pi*sqrt(LC))", "ac",
        f"""V1 IN 0 DC 0 AC 1
R1 IN A {r}
L1 A B {ln}
C1 B 0 {c}
.end
""", "ac", settings={"start": f0 / 2.0, "stop": f0 * 2.0, "points": 4000, "sweep": "lin"},
        checks=lambda res: [
            Check("resonance frequency", f0,
                  res.data["frequencies"][max(range(len(res.data["magnitudes"]["V(B)"])),
                                              key=lambda i: res.data["magnitudes"]["V(B)"][i])],
                  2e-3, theory="the capacitor voltage peaks where wL = 1/(wC)"),
            Check("peak magnification ~ Q", q, max(res.data["magnitudes"]["V(B)"]), 5e-3,
                  theory="series resonance |Vc| = Q*Vs with Q = w0 L / R"),
        ])


def case_cross_method():
    """The AC engine and the transient engine must predict the same 1 kHz amplitude."""
    r, c, f = 1591.5, 1e-7, 1000.0
    omega = 2.0 * math.pi * f
    magnitude = 1.0 / math.sqrt(1.0 + (omega * r * c) ** 2)
    phase = -math.degrees(math.atan(omega * r * c))
    net = f"""V1 IN 0 SIN(0 1 {f}) AC 1
R1 IN OUT {r}
C1 OUT 0 {c}
.end
"""
    registry.case("X-METHOD-01", "AC engine at the drive frequency", "cross-method", net, "ac",
                  settings={"start": f, "stop": f, "points": 3, "sweep": "lin"},
                  checks=lambda res: [
        Check("|V(OUT)| at 1 kHz", magnitude, res.data["magnitudes"]["V(OUT)"][0], 1e-12,
              theory="closed-form single-pole magnitude"),
        Check("phase at 1 kHz (deg)", phase, res.data["phases"]["V(OUT)"][0], 1e-9, mode="abs",
              theory="closed-form single-pole phase"),
    ])
    registry.case("X-METHOD-02", "Transient engine steady-state amplitude", "cross-method", net,
                  "tran", settings={"tstop": 0.02, "tstep": 1.0 / (f * 200.0), "method": "trap",
                                    "reltol": 1e-9},
                  checks=lambda res: [
        Check("peak-to-peak/2 after settling", magnitude,
              _settled_amplitude(res.data["time"], res.data["series"]["V(OUT)"],
                                 settle=6.0 * r * c), 5e-3,
              theory="time-domain amplitude compared with X-METHOD-01's frequency-domain answer: "
                     "two independent engines, one number"),
    ])


def _settled_amplitude(times, values, *, settle: float) -> float:
    tail = [v for t, v in zip(times, values) if t >= settle]
    if len(tail) < 4:
        return float("nan")
    return (max(tail) - min(tail)) / 2.0


def register() -> None:
    case_rc_charge()
    case_rc_discharge()
    case_rl_step()
    case_rlc_series()
    case_charge_conservation()
    case_rectifier()
    case_ac_rc_pole()
    case_ac_highpass()
    case_ac_attenuator()
    case_ac_rlc_resonance()
    case_cross_method()
