"""kubara.circuit.thermal -- electrothermal coupling: power heats the device, heat moves the model.

Three distinct analyses, deliberately not conflated
---------------------------------------------------
``FIXED``      Each device uses one temperature (from the netlist's ``.temp`` or the API's
               ``temperature`` setting).  Dissipation is *measured and reported*, including the
               steady-state junction temperature it would produce, but it never feeds back.
               This is the M1-compatible mode, and the only mode M1 had, and it is still the
               default so that an unchanged netlist gives an unchanged answer.

``SWEEP``      Temperature is an input swept over a range: one independent fixed-temperature
               analysis per point, with the previous solution carried forward as the starting
               guess.  Gives Ic/Vbe vs T curves, drift, thermal-runaway *margins* read off a
               graph -- but the device is not self-heating.

``COUPLED``    Temperature is a state variable.  The lumped path attached to a device
               (:class:`kubara.physics.thermal.ThermalPath`) is integrated together with the
               electrical network, so this is genuine electrothermal simulation: the solve is
               the fixed point of ``T = Tamb + Rth*P(T)`` for DC, and of the coupled
               electrical/trap-thermal system for transient.

Coupling scheme, and why it is not a monolithic Jacobian
--------------------------------------------------------
The thermal equation is linear in the node it owns, so it *could* be stamped as an extra MNA
unknown and put into the same Newton system.  It is not, for two reasons that are engineering,
not convenience:

1. the electrical solver's Jacobian would then carry ``dP/dV`` for every device, mixing a
   1e-15 W-resolution quantity with 1e-3 V-resolution ones in the same row scaling -- which is
   how a solver loses digits;
2. the coupling is a *slow* one (millisecond time constants against nanosecond electrical ones).
   A block-Gauss-Seidel iteration converges in a handful of passes, tells you the loop gain
   (which is the physically meaningful stability number), and leaves the electrical Newton
   solver -- and its tests -- untouched.

Stability is therefore *measured*, not assumed: the iteration records successive temperature
corrections and raises :class:`~kubara.core.errors.ConvergenceError` naming
**thermal runaway** when the corrections stop shrinking, instead of publishing a temperature
that never settles.  ``|Rth * dP/dT| >= 1`` is the same condition stated analytically, and the
report gives both.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..core.errors import ConvergenceError
from ..physics.temperature import MODEL_TEMP_RANGE_K, in_model_range
from ..physics.thermal import ThermalMode, ThermalPath, runaway_gain
from .dc import DCSolver
from .sim import dissipation_map

__all__ = ["ElectrothermalResult", "TemperatureSweepResult", "coupled_dc", "attach_paths",
           "dissipation_map", "temperature_sweep", "mode_label"]


def mode_label(thermal: dict | None) -> str:
    """Which of the three analyses produced these numbers -- a claim the report must make."""
    if not thermal:
        return ThermalMode.FIXED
    if thermal.get("coupled"):
        return ThermalMode.COUPLED
    if thermal.get("sweep"):
        return ThermalMode.SWEEP
    return ThermalMode.FIXED


def attach_paths(circuit, rth_default: float = 0.0, cth_default: float = 0.0,
                 ambient_k: float | None = None) -> list[ThermalPath]:
    """Create/select the thermal paths the netlist asked for and bind them to their devices.

    Elements carry ``thja``/``cth``/``ta`` from their attribute list (see the parser); this
    turns them into live state.  A device with no thermal attributes gets no path and stays in
    fixed-temperature mode, so an M1 netlist costs nothing.
    """
    paths: list[ThermalPath] = []
    for element in circuit.elements:
        rth = getattr(element, "thja_k_per_w", 0.0) or 0.0
        cth = getattr(element, "cth_j_per_k", 0.0) or 0.0
        if not rth and not cth:
            continue
        ambient = getattr(element, "ta_k", None) or ambient_k or circuit.temperature_k
        start = getattr(element, "temperature_k", None) or circuit.temperature_k
        path = ThermalPath(element.name, rth, cth, ambient,
                           temperature_k=start if rth else ambient)
        element.thermal = path
        paths.append(path)
    return paths


@dataclass
class ElectrothermalResult:
    """A converged (or explicitly refused) coupled operating point."""

    converged: bool
    mode: str
    iterations: int
    power_w: dict[str, float]
    temperature_k: dict[str, float]
    rise_k: dict[str, float]
    loop_gain: dict[str, float]
    electrical: object = None
    detail: dict = field(default_factory=dict)
    trace: list[dict] = field(default_factory=list)

    def to_json(self) -> dict:
        return {"converged": self.converged, "mode": self.mode, "iterations": self.iterations,
                "power_w": self.power_w, "temperature_k": self.temperature_k,
                "temperature_c": {k: v - 273.15 for k, v in self.temperature_k.items()},
                "rise_k": self.rise_k, "loop_gain": self.loop_gain,
                "detail": self.detail, "trace": self.trace}


def coupled_dc(prepared, *, ambient_k: float | None = None, tolerance_k: float = 1e-4,
               max_outer: int = 40, damping: float = 1.0, **dc_settings) -> ElectrothermalResult:
    """Solve ``T = Tamb + Rth * P(T)`` together with the circuit's operating point.

    The iteration is damped by ``damping`` (default 1.0 = plain fixed point) and measured:
    the ratio of successive temperature corrections *is* the loop gain of the electrothermal
    feedback, so a converging run reports how far from runaway the bias point sits and a
    diverging one names the device that is thermally unstable rather than returning a number.
    """
    paths = [element.thermal for element in prepared.circuit.elements
             if getattr(element, "thermal", None) is not None]
    if not paths:
        raise ConvergenceError(
            "a coupled (self-heating) analysis needs at least one device with a thermal path "
            "(THJA=/CTH= on the element, or an explicit thermal card); refusing to run a "
            "'self-heating' analysis that cannot heat anything")
    for path in paths:
        if ambient_k:
            path.ambient_k = ambient_k
    x = None
    clipped: dict[str, bool] = {}
    last_errors: dict[str, float] = {}
    power: dict[str, float] = {}
    solution = None
    trace: list[dict] = []
    for outer in range(max_outer):
        # Push the *current* guess of every junction temperature into the device models before
        # solving.  Skipping this ordering (as an earlier draft did, by applying temperatures
        # only after convergence) makes the electrical network solve at the previous pass's
        # temperature -- the coupled loop then appears to converge to a delta of zero while the
        # published operating point never felt the heat it was supposed to.
        prepared.apply_temperatures()
        if x is None:
            solution = DCSolver(prepared, **dc_settings).solve()
        else:
            solution = DCSolver(prepared, **dc_settings).solve(list(x))
        x = solution.x
        power = dissipation_map(prepared, x)
        deltas: dict[str, float] = {}
        for element in prepared.circuit.elements:
            path = getattr(element, "thermal", None)
            if path is None:
                continue
            target = path.steady_state(power.get(element.name, 0.0))
            delta = target - path.temperature_k
            # Trust region, not a physical clip: a Newton-style cap on how far one pass may move
            # the temperature.  Unbounded, a bias point with no solution races to 1e22 K and the
            # device model then refuses it; bounded, the same point fails honestly by reporting
            # the loop gain.  It cannot change a converging answer, because a converged pass has
            # delta below the tolerance and therefore inside the box.
            limit = max(25.0, 0.25 * abs(path.temperature_k))
            if abs(delta) > limit:
                delta = limit if delta > 0 else -limit
                clipped[path.owner] = True
            low, high = MODEL_TEMP_RANGE_K
            trial = path.temperature_k + damping * delta
            if not (low <= trial <= high):
                raise ConvergenceError(
                    f"electrothermal iteration for '{path.owner}' needs {trial:.4g} K, outside the "
                    f"device-physics window {low:g}-{high:g} K. There is no self-consistent "
                    f"operating point at this bias: dissipation raises the temperature faster than "
                    "THJA can remove it (thermal runaway). Lower the drive, reduce the ambient, "
                    "or lower the thermal resistance.",
                    iterations=len(trace) + 1, residual=abs(delta), device=path.owner)
            deltas[path.owner] = delta
            path.temperature_k = path.temperature_k + damping * delta
            path.dissipated_w = power.get(element.name, 0.0)
            path.time_k = 0.0
        worst = max((abs(v) for v in deltas.values()), default=0.0)
        trace.append({"outer": outer + 1, "max_delta_k": worst,
                      "trust_region_active": sorted(name for name, hit in clipped.items() if hit),
                      "delta_k": {k: v for k, v in deltas.items()}})
        growth = {name: (abs(delta) / last_errors[name] if last_errors.get(name) else 0.0)
                  for name, delta in deltas.items()}
        last_errors = {k: abs(v) for k, v in deltas.items()}
        if worst <= tolerance_k:
            prepared.apply_temperatures()
            solution = DCSolver(prepared, **dc_settings).solve(list(x))
            x = solution.x
            power = dissipation_map(prepared, x)
            gain = {path.owner: runaway_gain(path.rth_k_per_w, _dp_dt(prepared, path, power))
                    for path in paths}
            return ElectrothermalResult(
                converged=True, mode=ThermalMode.COUPLED, iterations=outer + 1,
                power_w=power,
                temperature_k={path.owner: path.temperature_k for path in paths},
                rise_k={path.owner: path.temperature_k - path.ambient_k for path in paths},
                loop_gain=gain, electrical=solution, trace=trace,
                detail={"tolerance_k": tolerance_k, "ambient_k": {p.owner: p.ambient_k
                                                                  for p in paths},
                        "steady_state_gain_limit": 1.0,
                        "time_constant_s": {p.owner: p.time_constant_s for p in paths}})
        if outer > 2 and all(growth.get(path.owner, 0.0) >= 1.0 for path in paths) and worst > tolerance_k:
            raise ConvergenceError(
                f"electrothermal iteration diverged: temperature corrections grow "
                f"(largest {worst:.3g} K after {outer + 1} passes). This is thermal runaway: "
                f"dissipation increases faster than the path can remove it, so no steady "
                f"junction temperature exists for this bias. Reduce the drive, lower the "
                f"ambient, or fit a heatsink (raise THJA's ability, i.e. lower K/W).",
                iterations=outer + 1, residual=worst,
                device=", ".join(f"{name} gain {v:.2f}" for name, v in sorted(growth.items())[:3]))
    raise ConvergenceError(
        f"electrothermal coupling did not reach {tolerance_k:g} K within {max_outer} passes "
        f"(last temperature correction {max(last_errors.values(), default=0.0):.3g} K): the "
        "operating point is metastable or the tolerance is tighter than the electrical one",
        iterations=max_outer, residual=max(last_errors.values(), default=0.0))


def _dp_dt(prepared, path: ThermalPath, power: dict[str, float], step_k: float = 0.5) -> float:
    """Measured ``dP/dT`` for one device: (+step, -step) at fixed node-independent parameters.

    Evaluated from the device model rather than from the solved network, so it is the *local*
    slope that the fixed-point iteration sees.  The step is half a kelvin, far above the 1e-9 K
    resolution of the model arithmetic, which keeps the ratio honest; ``THER-K-04`` cross-checks
    it against the finite-difference of the *simulated* power.
    """
    element = next((el for el in prepared.circuit.elements if el.name == path.owner), None)
    if element is None or not hasattr(element, "dissipation"):
        return 0.0
    base = path.temperature_k
    probe: list[float] = []
    for sign in (+1.0, -1.0):
        element.set_temperature(base + sign * step_k)
        solution = DCSolver(prepared).solve()
        probe.append(abs(element.dissipation(solution.x)))
    element.set_temperature(base)
    return (probe[0] - probe[1]) / (2.0 * step_k)


@dataclass
class TemperatureSweepResult:
    """Temperature as an *input* (mode SWEEP): one independent fixed-temperature solve per point."""

    temperatures_k: list[float]
    points: list[dict] = field(default_factory=list)
    failures: list[dict] = field(default_factory=list)
    analysis: str = "dc"

    def column(self, key: str) -> list:
        return [point.get(key, float("nan")) for point in self.points]

    def to_json(self) -> dict:
        return {"mode": ThermalMode.SWEEP, "analysis": self.analysis,
                "temperatures_k": self.temperatures_k,
                "temperatures_c": [t - 273.15 for t in self.temperatures_k],
                "points": self.points, "failures": self.failures}


def temperature_sweep(circuit_factory, temperatures_k: list[float], *, analysis: str = "dc",
                      probes: list[str] | None = None, settings: dict | None = None
                      ) -> TemperatureSweepResult:
    """Run ``analysis`` once per temperature, carrying each solution into the next point.

    ``circuit_factory(temperature_k)`` builds a fresh prepared circuit at that temperature:
    sweeping must not reuse a solved network, because device parameters (not just node values)
    change with temperature.  Continuation is still applied to the *starting guess*, which is
    what lets a sweep walk through a latch or a sharp turn-on without losing the branch.
    """
    result = TemperatureSweepResult(temperatures_k=list(temperatures_k), analysis=analysis)
    guess: list[float] | None = None
    for temperature in temperatures_k:
        prepared = circuit_factory(temperature)
        try:
            if analysis == "dc":
                from .sim import power_balance
                if guess is not None:
                    solution = DCSolver(prepared).solve(list(guess))
                else:
                    solution = DCSolver(prepared).solve()
                guess = solution.x
                point = {"temperature_k": temperature,
                         "temperature_c": temperature - 273.15,
                         "node_voltages": solution.node_voltages,
                         "elements": solution.elements,
                         "iterations": solution.iterations,
                         "kcl_residual_amperes": solution.kcl_residual,
                         "power": power_balance(prepared, solution.x)["absorbed_watts"],
                         "dissipation": dissipation_map(prepared, solution.x)}
            elif analysis == "tran":
                from .transient import transient
                run = transient(prepared, **{**_tran_settings(settings), "initial": guess,
                                             "dc_start": guess is None})
                guess = run.final
                point = {"temperature_k": temperature, "time": run.time,
                         "series": run.series, "accepted_steps": run.accepted_steps,
                         "rejected_steps": run.rejected_steps,
                         "final_elements": run.elements}
            else:
                raise ValueError(f"unsupported temperature-sweep analysis '{analysis}'")
            for probe in probes or []:
                try:
                    point[f"probe[{probe}]"] = prepared.probe(
                        guess if guess is not None else [0.0], probe)
                except Exception:                                   # probe naming is the user's
                    point[f"probe[{probe}]"] = None
            result.points.append(point)
        except ConvergenceError as exc:
            # An un-converged sweep point is data, not something to interpolate over.
            result.failures.append({"temperature_k": temperature, "error": str(exc)})
            guess = None
    return result


def _tran_settings(settings: dict | None) -> dict:
    from ..core.errors import KubaraError
    settings = dict(settings or {})
    if "tstop" not in settings:
        raise KubaraError("a transient temperature sweep needs an explicit tstop")
    return settings
