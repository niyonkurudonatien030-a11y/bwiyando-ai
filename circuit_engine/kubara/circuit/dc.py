"""kubara.circuit.dc -- Newton-Raphson DC operating point (our own engine).

The problem
-----------
With nonlinear devices, Kirchhoff's equations are nonlinear:

    F(x) = 0        x = [node voltages, source/inductor currents]

No closed form exists for a diode bias network, let alone a transformer, so the
engine iterates.

Newton-Raphson
--------------
At iterate ``x_k`` every device is replaced by its tangent (its Newton companion).  The
assembled matrix at ``x_k`` *is* the Jacobian ``J(x_k)``, and the linear solve

    J(x_k) x_{k+1} = rhs(x_k)

is one Newton step.  Because the companion reproduces the device equation exactly at
``x_k``, the linear system's residual equals the device equations' residual -- so
convergence is judged on the physics rather than on a step size.

With an exact Jacobian the error obeys ``|e_{k+1}| <= C|e_k|^2``, so a clean problem
converges in three to six iterations.  **The iteration count is itself a diagnostic**:
needing twenty usually means a missing stamp term, a badly scaled device, or a circuit
that is genuinely near a singular point.

Escalating convergence aids
---------------------------
1. **Damping** (step halving) when the residual grows -- keeps a runaway exponential
   inside its basin of attraction.
2. **Gmin stepping** -- a shrinking conductance from every node to ground, making the
   Jacobian comfortably non-singular early.  It ends at ``1e-12 S`` leakage, which is
   physically negligible but keeps a node from being mathematically undefined.
3. **Source ramping** -- solve with independent sources scaled up in stages.  At 1 % of
   the supply most circuits are nearly linear, and that solution is an excellent start
   for 10 %, then 30 %, then full.  This is what rescues regulators and latches.
4. **Failure forensics** -- a non-converged run reports the iteration trace, worst
   device, worst row and the residual, so the engineer fixes the circuit instead of
   guessing at the solver.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..core.errors import ConvergenceError
from ..core.units import thermal_voltage
from .sim import PreparedCircuit, residual_profile


@dataclass
class IterationRecord:
    """One Newton step, kept because the *sequence* is the diagnosis."""

    index: int
    max_step: float
    residual_absolute: float
    residual_relative: float
    worst_row: int
    strategy: str
    damped: bool = False


@dataclass
class DCResult:
    """The operating point plus the evidence that produced it."""

    x: list
    iterations: int
    converged: bool
    residual_absolute: float
    residual_relative: float
    kcl_residual: float
    strategy: str
    trace: list[IterationRecord] = field(default_factory=list)
    node_voltages: dict[str, float] = field(default_factory=dict)
    elements: list[dict] = field(default_factory=list)
    diagnostics: dict = field(default_factory=dict)

    def voltage(self, net: str) -> float:
        return self.node_voltages[net]

    def element(self, name: str) -> dict:
        for report in self.elements:
            if report["name"] == name:
                return report
        raise KeyError(name)

    def current(self, name: str) -> float:
        return self.element(name).get("i", 0.0)

    def to_json(self) -> dict:
        return {"converged": self.converged, "iterations": self.iterations,
                "strategy": self.strategy, "residual_absolute": self.residual_absolute,
                "residual_relative": self.residual_relative, "kcl_residual": self.kcl_residual,
                "node_voltages": self.node_voltages, "elements": self.elements,
                "diagnostics": self.diagnostics,
                "trace": [vars(t) for t in self.trace]}


class DCSolver:
    """Newton-Raphson with damping, Gmin stepping and source ramping."""

    def __init__(self, prepared: PreparedCircuit, *, relative_tolerance: float = 1e-11,
                 absolute_tolerance: float = 1e-12, max_newton: int = 60,
                 max_outer: int = 40, transient: tuple | None = None):
        self.prepared = prepared
        # When set, every assembly inside this solver is a transient companion assembly for the
        # given (h, method).  Reusing the DC Newton loop for time-domain steps is deliberate:
        # damping, the junction step limiter, Gmin stepping and the residual definition are then
        # identical in DC and transient results, instead of being re-derived (and re-broken) in a
        # second loop.
        self.transient_step = transient
        self.rt = relative_tolerance
        self.at = absolute_tolerance
        self.max_newton = max_newton
        self.max_outer = max_outer

    def _assemble(self, x: list, gmin: float = 0.0):
        if self.transient_step is not None:
            return self.prepared.assemble_transient(x, *self.transient_step)
        return self.prepared.assemble_dc(x=x, gmin=gmin)

    # ------------------------------------------------------------------
    def solve(self, x0: list | None = None) -> DCResult:
        """Find the operating point, escalating the aids only as needed.

        Every aid stage (Gmin, source ramping) solves a *different* circuit, so each one must be
        followed by a plain Newton pass on the real circuit before the answer is allowed out.
        Skipping that step used to hand back a gmin-assisted point whose residual on the actual
        network was ~1, reported as converged -- the sort of failure a verification case exists
        to catch.
        """
        prepared = self.prepared
        x = list(x0) if x0 is not None else self._supply_guess()
        trace: list[IterationRecord] = []

        found = self._newton(x, trace=trace, strategy="newton")
        if found is not None:
            return self._finish(found[0], trace, "newton", found[1])

        # Neither Gmin nor source ramping changes a transient companion system, so with a
        # switching device (latch, gate) fail at once and let the integrator shorten the step.
        stages = self.max_gmin()
        if self.transient_step is not None and self._behavioural():
            raise ConvergenceError("transient step did not converge", iterations=len(trace),
                                   residual=trace[-1].residual_relative if trace else None)

        for stage in range(stages):
            gmin = 10.0 ** (-2 - stage)
            found = self._newton(x if stage == 0 else [0.0] * len(x), trace=trace,
                                 strategy=f"newton+gmin={gmin:.0e}", gmin=gmin)
            if found is None:
                continue
            x = found[0]
            settled = self._newton(found[0], trace=trace, strategy="newton(after gmin)")
            if settled is not None:
                return self._finish(settled[0], trace, "gmin-stepping", settled[1])

        ramped = self._ramp(x, trace)
        if ramped is not None:
            settled = self._newton(ramped[0], trace=trace, strategy="newton(after ramp)")
            if settled is not None:
                return self._finish(settled[0], trace, "source-ramping", settled[1])

        raise ConvergenceError(
            "DC operating point did not converge with Newton, Gmin stepping or source ramping",
            iterations=len(trace), residual=trace[-1].residual_relative if trace else None,
            device=self._worst_device(x),
            trace="\n".join(f"{t.index:4d} {t.max_step:11.3e} {t.residual_relative:12.3e} "
                            f"row {t.worst_row:4d}  {t.strategy}" for t in trace[-15:]))

    # ------------------------------------------------------------------
    def _newton(self, x: list, *, trace: list, strategy: str,
                gmin: float = 0.0) -> tuple[list, dict] | None:
        """Newton iterations with a backtracking line search.

        Convergence is judged on the residual of the **device equations** at the returned
        iterate, and the iterate returned is the iterate that was measured -- certifying one
        point while handing back its predecessor is how a wrong operating point gets published
        with a clean report.
        """
        prepared = self.prepared
        scale = _scales(prepared, x)
        trial = list(x)
        test = {"relative": math.inf, "absolute": math.inf, "worst_row": -1}
        for _step in range(self.max_newton):
            matrix, rhs = self._assemble(x, gmin)
            here = residual_profile(matrix, rhs, x)
            solution, info = prepared.solve(matrix, rhs)
            if not all(math.isfinite(abs(value)) for value in solution):
                return None
            # Junction voltage limiter: cap the per-iteration change on nodes that touch an
            # exponential device.  The limit (about 15 thermal volts) is generous enough that a
            # well-scaled problem never notices it, and tight enough that a bad starting point
            # converges monotonically instead of bouncing into the clamped exponential.
            # The limiter is expressed in *thermal volts at the analysis temperature*, not a
            # constant: a fixed 300 K value would give a 12.9 V cap at 150 K (useless) and only
            # 9.7 V at 400 K, quietly changing convergence behaviour with temperature.  M1 had
            # the literal here, which is exactly the kind of baked-in number this project bans.
            cap = 15.0 * thermal_voltage(prepared.circuit.temperature_k)
            for node in prepared.exponential_nodes:
                index = node - 1
                delta = solution[index] - x[index]
                if abs(delta) > cap:
                    solution[index] = x[index] + (cap if delta > 0 else -cap)
            # Junction step limiter on nodes that touch an exponential device.
            limit = prepared.junction_step_limit
            for node in prepared.exponential_nodes:
                index = node - 1
                delta = solution[index] - x[index]
                if abs(delta) > limit:
                    solution[index] = x[index] + (limit if delta > 0 else -limit)
            step_norm = max(abs(solution[i] - x[i]) / scale[i] for i in range(prepared.size))
            # full Newton step first; halve only when it makes the residual worse
            trial, damping = solution, 1.0
            for _attempt in range(6):
                trial_matrix, trial_rhs = self._assemble(trial, gmin)
                test = residual_profile(trial_matrix, trial_rhs, trial)
                # Accept progress on *either* measure.  Relative-only acceptance stalls on an
                # exponential branch driven by an ideal current source: there the row terms scale
                # with the device current, so walking down the exponential (which is exactly what
                # Newton must do, in steps of about one thermal volt) momentarily *raises* the
                # relative residual, and a strictly-monotone-relative rule rejects every step and
                # then crawls.  Absolute residual is the physical current mismatch, so accepting on
                # it cannot admit a wrong answer -- the convergence test below is unchanged.
                # M1 rejected here and reported non-convergence for such circuits (verified: the
                # v0.6 engine fails "1 pA into a bare diode"); M2 fixes it without relaxing any
                # acceptance threshold.
                if (test["relative"] < here["relative"] or test["absolute"] < here["absolute"]
                        or _attempt == 5):
                    break
                damping *= 0.5
                trial = [x[i] + damping * (solution[i] - x[i]) for i in range(prepared.size)]
            trace.append(IterationRecord(len(trace) + 1, step_norm, test["absolute"],
                                        test["relative"], test["worst_row"], strategy,
                                        damping < 1.0))
            x = trial
            scale = _scales(prepared, x)
            if test["relative"] < self.rt:
                return x, {"assemblies": prepared.assemblies, "gmin": gmin, "residual": test,
                           "linear_info": info}
        return None

    def _ramp(self, x: list, trace: list) -> tuple[list, dict] | None:
        """Scale independent sources up in steps, then finish at full strength."""
        prepared = self.prepared
        sources = [el for el in prepared.circuit.elements
                   if type(el).__name__ in ("VoltageSource", "CurrentSource")]
        if not sources:
            return None
        original = [el.waveform.dc for el in sources]
        try:
            for fraction_index in range(1, 11):
                fraction = fraction_index / 10.0
                for element, value in zip(sources, original):
                    element.waveform.dc = value * fraction
                result = self._newton(list(x), trace=trace, strategy=f"ramp={fraction:.1f}")
                if result is None:
                    return None
                x = result[0]
            for element, value in zip(sources, original):
                element.waveform.dc = value
            return self._newton(list(x), trace=trace, strategy="ramp-complete")
        finally:
            for element, value in zip(sources, original):
                element.waveform.dc = value

    def max_gmin(self) -> int:
        return 8

    # ------------------------------------------------------------------
    def _behavioural(self) -> bool:
        return any(type(el).__module__.endswith(".behaviour") for el in self.prepared.circuit.elements)

    def _supply_guess(self, t: float | None = None) -> list:
        """Zeros, except that behavioural devices start with their supplies already up.

        An op-amp or logic gate linearised with 0 V on its rails has no gain and no swing, which
        gives Newton nothing to follow.  Circuits without such devices start from zero as before.
        """
        x = [0.0] * self.prepared.size
        elements = self.prepared.circuit.elements
        if self._behavioural():
            for el in elements:
                if type(el).__name__ == "VoltageSource" and el.nodes[1] == 0 and el.nodes[0]:
                    x[el.nodes[0] - 1] = el.waveform.dc if t is None else el.waveform.value(t)
        return x

    def _initial_guess(self) -> list:
        """All zeros, which is what SPICE starts from, and the reason is stability not laziness.

        Seeding node voltages from nearby sources looks clever and breaks the limiter: an
        exponential device driven at, say, 5 V reports a tangent-continued current of thousands
        of amperes, the linear solve then throws the estimate to the other extreme, and the
        iteration ping-pongs.  Starting below every junction's turn-on voltage keeps the first
        steps inside the region where ``dI/dV`` is meaningful, and the junction voltage limiter
        climbs to the solution monotonically from there.
        """
        return [0.0] * self.prepared.size

    def _worst_device(self, x: list) -> str:
        best, value = "", 0.0
        for element in self.prepared.circuit.elements:
            if not getattr(element, "nonlinear", False):
                continue
            for node, current in element.kcl_terms(x):
                if abs(current) > value:
                    value = abs(current)
                    best = f"{element.name} at node index {node} carries {current:.6e} A"
        return best

    def _finish(self, x: list, trace: list, strategy: str, diagnostics: dict) -> DCResult:
        """Re-verify on the unmodified circuit, then build the result.

        An unconverged point is never published as a result: the caller gets
        ``ConvergenceError`` with the trace instead of a plausible-looking operating point.
        """
        prepared = self.prepared
        if self.transient_step is None:
            # Latch device history only for a genuine operating-point solve.  During a transient
            # step the solver is asked repeatedly for trial solutions, and committing history here
            # would advance capacitors/inductors to a point that has not been accepted yet -- the
            # integrator would then be integrating from its own guess.
            for element in prepared.circuit.elements:
                element.save_state(x)
        matrix, rhs = self._assemble(x)
        profile = residual_profile(matrix, rhs, x)
        kcl = prepared.kcl_residual(x)
        if profile["relative"] > max(self.rt * 1e3, 1e-8):
            raise ConvergenceError(
                f"operating point failed final verification: row residual "
                f"{profile['relative']:.3e} (worst row {profile['worst_row']}), KCL "
                f"{kcl:.3e} A", iterations=len(trace), residual=profile["relative"])
        return DCResult(
            x=list(x), iterations=len(trace), converged=True,
            residual_absolute=profile["absolute"], residual_relative=profile["relative"],
            kcl_residual=kcl, strategy=strategy, trace=trace,
            node_voltages=prepared.node_voltages(x),
            elements=[el.terminal_report(x) for el in prepared.circuit.elements],
            diagnostics={**diagnostics, "size": prepared.size,
                         "factorisations": prepared.factorizations,
                         "dense_fallbacks": prepared.dense_fallbacks,
                         "residual_profile": profile},
        )


def _scales(prepared: PreparedCircuit, x: list) -> list[float]:
    """Per-unknown convergence scale: volts for nodes, amps for branch currents."""
    node_count = prepared.system.node_count
    return [(max(1.0, abs(value)) if index < node_count else max(1e-9, abs(value)))
            for index, value in enumerate(x)]
