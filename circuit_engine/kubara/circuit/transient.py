"""kubara.circuit.transient -- time-domain integration with error control.

From circuit equations to a difference equation
----------------------------------------------
After MNA assembly a circuit is a differential-algebraic system.  Each dynamic element
is replaced by its **companion model** for the chosen quadrature, so a time step is
just another nonlinear algebraic problem -- solved by the same Newton loop used for DC.
That reuse is deliberate: one solver path, one place to prove correctness.

Integration methods
-------------------
``trap`` (default) -- trapezoidal / Crank-Nicolson, 2nd order, A-stable, no numerical
    damping.  ``C`` becomes ``G = 2C/h`` in parallel with a history source
    ``-(2C/h)*v_prev - i_prev``; ``L`` becomes ``R = 2L/h`` in series with
    ``e = -(2L/h)*i_prev - v_prev``.  A resonant network stays resonant, which is the
    physically correct behaviour and the reason it is the default.
``euler`` -- backward Euler, 1st order, L-stable.  It deliberately damps fast
    transients; useful when a stiff switching edge makes trapezoidal ring, at the price
    of order.

Local truncation error and step control
---------------------------------------
Trapezoidal's LTE is ``h^3/12 * x'''(t)``.  Rather than approximate ``x'''`` on a DAE,
the engine measures it the robust way: **one full step versus two half steps over the
same interval**.  Getting that comparison right requires committing device history
between the two half steps and then restoring it -- if the history is not committed, the
"two half steps" are really two full steps from the same point, the comparison is
meaningless, and the controller rejects steps forever.  (That was a real bug in an
earlier draft of this file and it is why the mechanism is written explicitly here.)

Rejected steps do not advance the state.  A Newton failure also cuts the step.  The
internal step is capped at the report grid so that waveform resolution is the user's
choice and accuracy is the controller's choice -- conflating the two is how simulators
produce smooth-looking curves integrated 100x coarser than the plot.

Error weighting
---------------
Only *state* unknowns are error-controlled: node voltages (which include every capacitor
terminal voltage) and inductor currents.  The remaining MNA unknowns are algebraic
branch currents of ideal sources; their step-to-step variation near a source discontinuity
is legitimately large and has nothing to do with integration accuracy, so including them
would force the step down without improving the answer.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..core.errors import ConvergenceError, KubaraError
from .devices import Inductor
from .sim import PreparedCircuit, dissipation_map, residual_profile

__all__ = ["TransientResult", "transient"]

SAFETY = 0.85
MIN_FACTOR = 0.2
MAX_FACTOR = 5.0


@dataclass
class TransientResult:
    time: list[float]
    series: dict[str, list[float]]
    elements: list[dict] = field(default_factory=list)
    accepted_steps: int = 0
    rejected_steps: int = 0
    newton_iterations: int = 0
    method: str = "trap"
    min_step: float = 0.0
    max_step: float = 0.0
    steps: list[dict] = field(default_factory=list)
    final: list[float] = field(default_factory=list)
    diagnostics: dict = field(default_factory=dict)

    def trace(self, name: str) -> list[float]:
        return self.series[name]

    def at(self, name: str, t: float) -> float:
        """Interpolate one trace at ``t`` for a hand comparison."""
        times, values = self.time, self.series[name]
        if not times:
            raise KeyError(name)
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

    def to_json(self) -> dict:
        return {"time": self.time, "series": self.series, "method": self.method,
                "samples": len(self.time), "accepted_steps": self.accepted_steps,
                "rejected_steps": self.rejected_steps,
                "newton_iterations": self.newton_iterations,
                "min_step": self.min_step, "max_step": self.max_step,
                "steps": self.steps[-40:], "diagnostics": self.diagnostics}


# Tolerances follow the SPICE convention, and the reason matters. `abstol_voltage` is an *absolute*
# floor on the per-unknown error estimate: an integrator can always make the *relative* term small by
# shrinking the step, so a floor that is too tight (1e-6 V here) drives h toward the minimum step near
# a fast edge, the capacitive companion conductance 2C/h grows without bound, Newton stops converging,
# and the simulation never reaches tstop -- which is exactly what a 1 uV floor did to the MOSFET
# switching example. The standard values are reltol = 1e-3 (dimensionless) and vgtol = 1e-4 V; with
# them the same run completes the full requested interval.

def transient(prepared: PreparedCircuit, *, tstop: float, tstep: float | None = None,
              tstart: float = 0.0, method: str = "trap", max_newton: int = 25,
              reltol: float = 1e-3, abstol_voltage: float = 1e-4,
              abstol_current: float = 1e-12, hmax: float | None = None,
              hmin: float | None = None, reports: list[dict] | None = None,
              initial: list[float] | None = None, dc_start: bool = True,
              max_steps: int = 200_000) -> TransientResult:
    """Integrate from ``tstart`` to ``tstop``.

    ``reltol``/``abstol_*`` define the test ``|err| <= abstol + reltol*max(|x_prev|,
    |x_new|)``: 1 uV on a 1 V swing and 1 pA on a 1 mA current are both "good", which a
    single global tolerance cannot express.
    """
    if method not in ("trap", "euler"):
        raise ValueError(f"unsupported integration method '{method}' (use trap or euler)")
    if tstop <= tstart:
        raise ValueError("tstop must be greater than tstart")
    grid = tstep if (tstep and tstep > 0) else (tstop - tstart) / 400.0
    order = 2.0 if method == "trap" else 1.0
    node_count = prepared.system.node_count
    floor = hmin if hmin else max(abs(tstop - tstart) * 1e-12, 1e-18)

    # -- initial condition ----------------------------------------------------
    if initial is not None:
        x = list(initial)
        _set_time(prepared, tstart)
    else:
        from .dc import DCSolver
        _set_time(prepared, tstart)
        # The starting point gets the DC solver's own full budget (60 iterations plus Gmin
        # stepping and source ramping).  Re-using the per-step budget was wrong: a time step needs
        # a handful of iterations, the operating point of a latched or strongly non-linear network
        # needs the whole escalation ladder.
        solver = DCSolver(prepared)
        x = solver.solve().x if dc_start else solver._supply_guess(tstart)
    x = prepared.apply_initial_conditions(x)
    prepared.begin_transient(x)
    t = tstart
    x_prev = list(x)
    # v0.13 NOTE (measured, then reverted): a linear-extrapolation predictor from accepted
    # history was tried here; A/B on three transient benchmarks showed ZERO reduction in
    # Newton count or step count, so the knob was removed instead of shipped dead.  Detail
    # in CHANGELOG 0.12.x/v0.13 research log. The stiff-edge truncation limitation stays
    # pinned and honest.

    names = _probe_names(prepared, reports)
    times: list[float] = []
    outputs: dict[str, list[float]] = {name: [] for name in names}
    _emit(prepared, x, tstart, names, times, outputs)

    # Discontinuity schedule of every shaped source, merged and deduplicated: the integrator
    # lands exactly on these times instead of straddling them.
    events: list[float] = []
    for element in prepared.circuit.elements:
        waveform = getattr(element, "waveform", None)
        if waveform is not None and getattr(waveform, "kind", "dc") != "dc":
            events.extend(waveform.breakpoints(tstart, tstop))
    events = sorted(set(events))
    event_index = 0
    h = min(grid, hmax or grid)
    accepted = rejected = newton_total = 0
    truncated_before_stop = None
    step_min = math.inf
    step_max = 0.0
    steps: list[dict] = []

    while t < tstop - 1e-12 * max(1.0, abs(tstop)):
        # `ulp` is the only tolerance here, and it is deliberately *relative*. A breakpoint that
        # the clock has effectively reached (within a few floating-point ulps) must be *snapped
        # onto*, never skipped-with-a-large-tolerance: an earlier release used 1e-9 max(...,1.0),
        # which consumed the corner at 2.000000e-06 while t was still 1.999999999999999e-06. Every
        # subsequent step then started just below the corner and contained the slope discontinuity
        # in its interior. That makes the local error independent of h -- measured directly as a
        # flat 166 x tolerance from h = 1e-6 s down to 1e-9 s -- so the controller shrank forever,
        # hit the minimum step and truncated the run at 3% of tstop while printing a plausible
        # waveform. Snapping fixes the cause instead of hiding the symptom.
        ulp = 8.0 * 2.220446049250313e-16 * max(abs(t), abs(tstart), abs(tstop), 1.0)
        while event_index < len(events) and events[event_index] <= t + ulp:
            if events[event_index] > t:
                t = events[event_index]          # land exactly on the breakpoint
                _set_time(prepared, t)
                _emit(prepared, x, t, names, times, outputs)
            event_index += 1
        h_try = min(h, tstop - t, grid)
        if event_index < len(events):
            gap = events[event_index] - t
            if gap > ulp:
                h_try = min(h_try, gap)
        if h_try <= floor:
            # The adaptive controller cannot find a step at or above the minimum size. Stopping is
            # the right numerical answer (forcing femtosecond steps makes the capacitive companion
            # conductance 2C/h astronomically large and the Newton solve worse, not better), but
            # stopping must never be silent: an earlier release returned the partial waveform as if
            # it had reached tstop. `truncated_before_stop` records what was asked for, what was
            # reached and why, and the engine turns it into a warning on the result.
            truncated_before_stop = {
                "requested_tstop_s": tstop, "reached_t_s": t, "minimum_step_s": floor,
                "grid_s": grid, "accepted_steps": accepted, "rejected_steps": rejected,
                "requested_hmin_s": hmin,
                "reason": ("the adaptive controller could not exceed the minimum step"
                           + (f": the requested hmin={hmin:.3e} s is larger than the step the local "
                              "error estimate accepts, so no step can be taken at all"
                              if hmin else
                              "; the circuit has a discontinuity or stiffness that the requested "
                              "tstep/reltol cannot resolve"))
                           + " -- give the source a finite rise time, ask for a finer tstep, relax "
                             "reltol/abstol, remove hmin, or add the resistance the real board has",
            }
            break
        snapshot = prepared.snapshot_history()
        # ---- one full step
        x_full, iterations, ok = _step(prepared, x, t, h_try, method, max_newton)
        newton_total += iterations
        # The full step just latched the electrothermal candidate state.  The half-step pair below
        # reuses and then rolls back device history for the error estimate, so the accepted
        # temperatures must be captured here and reinstated before the commit -- otherwise the
        # accepted step would publish the *pre-step* junction temperature (which is exactly what
        # an earlier draft did: the thermal trace then looked converged but never heated).
        accepted_pending = dict(getattr(prepared, "thermal_pending", {}) or {})
        if not ok:
            rejected += 1
            prepared.restore_history(snapshot)
            h = max(floor, h_try * MIN_FACTOR)
            if rejected > 400:
                raise ConvergenceError(
                    f"transient Newton iteration failed at t={t + h_try:.6e} s "
                    f"(step {h_try:.3e} s). Try a smaller maximum step, or check for an "
                    "unreferenced node or an ideal source loop.",
                    iterations=newton_total, time=t + h_try)
            continue
        # ---- two half steps as the error reference, with history committed between them
        # (constant-predicted: the error estimate must not inherit extrapolation from the
        # step it is judging -- independence over speed here, stated)
        prepared.restore_history(snapshot)
        x_a, it_a, ok_a = _step(prepared, x, t, h_try / 2.0, method, max_newton)
        newton_total += it_a
        if ok_a:
            prepared.commit_history(x_a, h_try / 2.0, method)
            x_b, it_b, ok_b = _step(prepared, x_a, t + h_try / 2.0, h_try / 2.0, method, max_newton)
            newton_total += it_b
        else:
            ok_b, x_b = False, x_a
        error, worst = (math.inf, "half-step failed") if not ok_b else _error_estimate(
            prepared, x_full, x_b, x, node_count, abstol_voltage, abstol_current, reltol)
        prepared.restore_history(snapshot)

        if error > 1.0:
            rejected += 1
            factor = max(MIN_FACTOR, SAFETY * (1.0 / max(error, 1e-30)) ** (1.0 / (order + 1.0)))
            h = max(floor, h_try * factor)
            steps.append({"t": t + h_try, "h": h_try, "error": error, "accepted": False})
            if rejected > 4000 or h <= floor:
                raise ConvergenceError(
                    f"transient local error stayed above tolerance at t={t + h_try:.6e} s: "
                    f"worst unknown {worst}, error {error:.3g} x tolerance",
                    iterations=newton_total, time=t + h_try, device=worst)
            continue

        # ---- accept: advance real time and device history by the full step
        t += h_try
        x_prev, x = x, x_full
        if prepared.thermal_paths:
            prepared.thermal_pending = accepted_pending
            prepared.apply_temperatures(accepted_pending)
        prepared.commit_history(x, h_try, method)
        accepted += 1
        step_min = min(step_min, h_try)
        step_max = max(step_max, h_try)
        steps.append({"t": t, "h": h_try, "error": error, "accepted": True})
        factor = SAFETY * (1.0 / max(error, 1e-12)) ** (1.0 / (order + 1.0))
        h = min(h_try * max(min(factor, MAX_FACTOR), 0.2), grid, hmax or math.inf)
        _set_time(prepared, t)
        _emit(prepared, x, t, names, times, outputs)
        if accepted >= max_steps:
            break

    return TransientResult(
        time=times, series=outputs,
        elements=[el.terminal_report(x) for el in prepared.circuit.elements],
        accepted_steps=accepted, rejected_steps=rejected, newton_iterations=newton_total,
        method=method, min_step=(0.0 if step_min == math.inf else step_min), max_step=step_max,
        steps=steps, final=list(x),
        diagnostics={"size": prepared.size, "assemblies": prepared.assemblies,
                     "factorisations": prepared.factorizations, "final_time": t,
                     "grid": grid, "error_per_step_max": max((s["error"] for s in steps),
                                                             default=0.0),
                     "thermal": thermal_summary(prepared, x),
                     "truncated_before_stop": truncated_before_stop,
                     "reached_tstop": truncated_before_stop is None,
                     "requested_tstop_s": tstop},
    )


# --------------------------------------------------------------------------
# internals
# --------------------------------------------------------------------------
def thermal_summary(prepared: PreparedCircuit, x: list) -> dict:
    """Junction-temperature trace, final values and coupling effort, or empty when not coupled."""
    paths = prepared.thermal_paths
    if not paths:
        return {"mode": "fixed"}
    power = dissipation_map(prepared, x)
    return {"mode": "coupled", "passes": getattr(prepared, "thermal_passes", 0),
            "max_loop_gain": getattr(prepared, "thermal_max_gain", 0.0),
            "temperature_trace": getattr(prepared, "thermal_trace", []),
            "power_trace": getattr(prepared, "power_trace", []),
            "devices": {name: {"temperature_k": path.temperature_k,
                               "temperature_c": path.temperature_k - 273.15,
                               "rise_k": path.temperature_k - path.ambient_k,
                               "ambient_k": path.ambient_k,
                               "dissipated_w": power.get(name, 0.0),
                               "time_constant_s": path.time_constant_s}
                        for name, path in paths.items()}}


def _set_time(prepared: PreparedCircuit, t: float) -> None:
    prepared.clock = t
    for element in prepared.circuit.elements:
        if hasattr(element, "set_time"):
            element.set_time(t)


def _step(prepared: PreparedCircuit, x_guess: list, t: float, h: float, method: str,
          max_newton: int) -> tuple[list, int, bool]:
    """Advance one step of size ``h``; ``device history`` is whatever is currently latched.

    Delegated to :class:`kubara.circuit.dc.DCSolver` with ``transient=(h, method)``, so a time
    step is solved by literally the same damped Newton iteration that solves the operating point.
    A separate hand-written loop here previously omitted the nonlinear device stamps and the
    junction step limiter, which is how a resistive+BJT circuit "converged" to a state carrying
    3.6 kA through a transistor.
    """
    _set_time(prepared, t + h)
    if h <= 0.0:
        return list(x_guess), 0, True
    from .dc import DCSolver

    iterations = 0

    def solve_once(guess):
        """One electrical solve of this step; the same Newton loop DC uses, no second copy."""
        nonlocal iterations
        solver = DCSolver(prepared, relative_tolerance=1e-9, max_newton=max_newton,
                          transient=(h, method))
        result = solver.solve(list(guess))
        iterations += result.iterations
        return result

    try:
        if prepared.thermal_paths:
            # M2 coupled electrothermal: power -> junction temperature -> device parameters,
            # iterated to a fixed point *inside* the step.  Non-convergence is returned as a
            # failed step, which is the right signal: the controller shrinks h, and a smaller
            # step genuinely does make the thermal coupling converge better.
            x, ok, delta = prepared.coupled_step(list(x_guess), solve_once, h)
            return x, iterations, ok
        result = solve_once(x_guess)
    except ConvergenceError:
        x = list(x_guess)
        prepared.assemble_transient(x, h, method)
        return x, iterations or max_newton, False
    return result.x, iterations, result.converged


def _state_indexes(prepared: PreparedCircuit) -> set[int]:
    """Unknown indices that represent stored energy: node voltages, inductor currents."""
    keep = set(range(0, prepared.system.node_count))
    for element in prepared.circuit.elements:
        if isinstance(element, Inductor):
            keep.add(element.row - 1)
    return keep


def _error_estimate(prepared: PreparedCircuit, x_full: list, x_half: list, x_prev: list,
                    node_count: int, abstol_v: float, abstol_i: float, reltol: float
                    ) -> tuple[float, str]:
    """Max normalised full-vs-half difference over the *state* unknowns only."""
    state = _state_indexes(prepared)
    names = prepared.circuit.node_names
    extras = [name for name, _ in prepared.system.extra_rows]
    worst, label = 0.0, ""
    for index in state:
        delta = abs(x_full[index] - x_half[index]) / 3.0      # Richardson gain for order 2
        if index < node_count:
            abstol, kind = abstol_v, f"V({names[index]})"
        else:
            abstol, kind = abstol_i, f"branch {extras[index - node_count]}"
        scale = abstol + reltol * max(abs(x_full[index]), abs(x_half[index]), abs(x_prev[index]))
        value = delta / scale if scale > 0 else 0.0
        if value > worst:
            worst, label = value, kind
    return worst, label


def _probe_names(prepared: PreparedCircuit, reports: list[dict] | None) -> list[str]:
    """Node voltages plus every current the engine can state exactly.

    Inductor and independent-source branch currents are real MNA unknowns, so they are
    published automatically: an RL or RLC reference case is meaningless without I(L1), and an
    energy balance needs the source currents.
    """
    names = [f"V({name})" for name in prepared.circuit.node_names]
    for element in prepared.circuit.elements:
        if element.kind in ("L", "V", "I", "E", "H") and f"I({element.name})" not in names:
            names.append(f"I({element.name})")
    for item in reports or []:
        target = item.get("probe") or item.get("name")
        if target and target not in names:
            names.append(target)
    return [name for name in names if name != "V(0)"]


def _emit(prepared: PreparedCircuit, x: list, t: float, names: list[str],
          times: list[float], outputs: dict[str, list[float]]) -> None:
    if times and times[-1] == t:
        # One instant, one sample. A step that lands exactly on a breakpoint and the breakpoint snap
        # that follows it describe the same moment; appending twice created two samples with dt = 0,
        # which turned every finite-difference slope a caller took (dV/dt, V/I on an inductor) into
        # NaN. Overwriting keeps the newest state and leaves the time axis strictly increasing.
        for name in names:
            value = prepared.probe(x, name)
            outputs[name][-1] = float(value.real if isinstance(value, complex) else value)
        return
    times.append(t)
    for name in names:
        value = prepared.probe(x, name)
        outputs[name].append(float(value.real if isinstance(value, complex) else value))
