"""kubara.engine -- the public API of the native analog engine.

One entry point, one result shape, no hidden dependencies
--------------------------------------------------------
``run(netlist_text, analysis=...)`` parses with our reader, prepares the circuit with our
MNA layer, solves with our kernels and returns a plain-data ``EngineResult``.  Nothing in
this module shells out to ngspice, links a vendor library, or reads files that the netlist
names.  If this module runs, the numbers came from Kubara.

The result always carries a verification block next to the data -- residuals, KCL check,
power balance, iteration counts, convergence strategy -- because a waveform without its
error measures is decoration, not engineering.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field

from .circuit.ac import ac_sweep, frequency_axis
from .circuit.dc import DCSolver
from .circuit.expansion import expand_series_resistances
from .circuit.models import Model
from .circuit.sim import PreparedCircuit, dissipation_map, power_balance, prepare
from .circuit.sweep import axis as sweep_axis
from .circuit.sweep import dc_source_sweep, parameter_sweep
from .circuit.thermal import attach_paths, coupled_dc, temperature_sweep
from .circuit.transient import transient
from .core.errors import ConvergenceError, KubaraError
from .core.units import parse_value
from .netlist.parser import parse_netlist, set_analysis_temperature

__all__ = ["EngineResult", "run", "native_version", "ENGINE_NAME"]

ENGINE_NAME = "kubara-native"
ENGINE_VERSION = "0.17.0"


@dataclass
class EngineResult:
    """A completed native analysis."""

    engine: str
    version: str
    analysis: str
    ok: bool
    data: dict = field(default_factory=dict)
    verification: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    runtime_ms: float = 0.0
    circuit: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        return {"engine": self.engine, "version": self.version, "analysis": self.analysis,
                "ok": self.ok, "data": _jsonable(self.data), "verification": _jsonable(self.verification),
                "warnings": self.warnings, "errors": self.errors,
                "runtime_ms": round(self.runtime_ms, 3), "circuit": self.circuit}


def run(text: str, analysis: str = "dc", *, models: dict[str, Model] | None = None,
        temperature: float | None = None, **settings) -> EngineResult:
    """Run one analysis on netlist text using the native engine only.

    ``analysis`` is ``dc``, ``tran``, ``ac``, ``dc-sweep``, ``param-sweep`` or ``temp-sweep``.
    Settings are the analysis parameters (``tstop``, ``tstep``, ``start``, ``stop``,
    ``points``, ``sweep``, ``source``, ``parameter``, ``target``, ``probes``, ``method``).

    M2 settings (all validated here, never guessed):

    ``temperature``      kelvin.  When given it *overrides* the netlist's ``.temp``; when
                         omitted the netlist decides, and the file's reference is ``TNOM``.
    ``self_heating``     ``True`` couples device temperature to dissipation (mode ``coupled``).
                         Needs at least one element with ``THJA=``; otherwise it refuses.
    ``thermal_tolerance`` kelvin, how tight the coupled fixed point must be (default 1e-4 K).
    ``thermal_passes``   maximum coupling passes per DC iteration / transient step (default 40/8).
    ``charges``          ``False`` disables the M2 charge models (restores the M1 stamping), which
                         is how the benchmark measures charge overhead instead of guessing it.
    ``temperatures``     list for ``temp-sweep`` (mode ``sweep``).
    ``models_at_temperature`` handled through the model cards themselves.
    """
    started = time.perf_counter()
    result = EngineResult(engine=ENGINE_NAME, version=ENGINE_VERSION, analysis=analysis, ok=False)
    validate_settings(settings)
    netlist = parse_netlist(text, models=models,
                            temperature=temperature if temperature is not None else 300.0)
    circuit = netlist.circuit
    if temperature is not None and circuit.temperature_explicit:
        result.warnings.append(
            f"analysis temperature {temperature:g} K overrides the netlist .temp "
            f"({circuit.temperature_k:.2f} K)")
    if temperature is not None:
        set_analysis_temperature(circuit, float(temperature))
    prepared = PreparedCircuit(circuit)
    result.circuit = circuit.summary()
    result.circuit["tnom_k"] = circuit.tnom_k
    result.warnings.extend(netlist.warnings)
    probes = settings.pop("probes", None) or netlist.probes or None
    analysis = (analysis or "").lower()
    charges = settings.pop("charges", True)
    for element in circuit.elements:
        if hasattr(element, "charge_models"):
            element.charge_models = bool(charges)
    self_heating = bool(settings.pop("self_heating", False))
    thermal_tolerance = float(settings.pop("thermal_tolerance", 1e-4))
    thermal_passes = int(settings.pop("thermal_passes", 40))
    thermal_ambient = settings.pop("ambient_temperature", None)
    paths = attach_paths(circuit, ambient_k=circuit.temperature_k) if self_heating \
        or any(getattr(el, "thja_k_per_w", 0.0) for el in circuit.elements) else []
    if self_heating:
        if not paths:
            raise KubaraError(
                "self_heating=True but no element declares a thermal path; add THJA=<K/W> "
                "(and optionally CTH=<J/K>, TA=<K>) to the device that is supposed to heat up")
        prepared.enable_thermal(paths, tolerance_k=thermal_tolerance,
                                max_passes=max(2, thermal_passes // 5))

    if analysis in ("dc", "op"):
        if prepared.thermal_paths:
            coupled = coupled_dc(prepared, tolerance_k=thermal_tolerance,
                                 max_outer=thermal_passes,
                                 ambient_k=(float(thermal_ambient) if thermal_ambient else None),
                                 **_pick(settings, ("relative_tolerance", "max_newton")))
            solution = coupled.electrical
        else:
            fixed_temperature(prepared)
            solution = DCSolver(prepared,
                                 **_pick(settings, ("relative_tolerance", "max_newton"))).solve()
            coupled = None
        balance = power_balance(prepared, solution.x)
        result.data = {
            "node_voltages": solution.node_voltages,
            "elements": solution.elements,
            "probes": {probe: prepared.probe(solution.x, probe) for probe in (probes or [])},
            "charges": _charge_block(prepared, solution.x),
            "thermal": (coupled.to_json() if coupled is not None
                        else {"mode": "fixed", "temperature_k": circuit.temperature_k,
                              "dissipation_w": dissipation_report(prepared, solution.x)}),
        }
        result.verification = {
            "converged": solution.converged,
            "iterations": solution.iterations,
            "strategy": solution.strategy,
            "linear_residual_absolute": solution.residual_absolute,
            "linear_residual_relative": solution.residual_relative,
            "kcl_residual_amperes": solution.kcl_residual,
            "power_balance_watts": balance["balance"],
            "power_relative_imbalance": balance["relative_imbalance"],
            "generated_watts": [(name, value) for name, value in balance["generated"]],
            "absorbed_watts": [(name, value) for name, value in balance["absorbed"]],
            "matrix_size": prepared.size,
            "matrix_assemblies": prepared.assemblies,
            "factorisations": prepared.factorizations,
            "factor_reuses": prepared.lu_reuses,
            "dense_fallbacks": prepared.dense_fallbacks,
            "temperature_mode": ("coupled" if prepared.thermal_paths else "fixed"),
            "thermal_loop_gain_max": (max(coupled.loop_gain.values()) if coupled and coupled.loop_gain
                                      else 0.0),
            "trace": [vars(step) for step in solution.trace[-12:]],
        }
        result.ok = solution.converged

    elif analysis == "tran":
        stop_source = "caller settings"
        if "tstop" not in settings:
            # The netlist's own `.tran TSTEP TSTOP` is the designer's stated requirement, so it is a
            # legitimate default -- caller settings still override it. What remains forbidden is
            # inventing a stop time from nothing, because a silently-truncated simulation looks
            # exactly like a complete one. Where the value came from is recorded, not hidden.
            for entry in reversed(netlist.analyses):
                if entry.get("type") == "tran" and entry.get("stop"):
                    settings = {**settings,
                                "tstop": float(entry["stop"]),
                                "tstep": float(settings.get("tstep") or entry.get("step") or 0.0) or None,
                                "tstart": settings.get("tstart", entry.get("tstart")),
                                "method": settings.get("method", entry.get("method") or "trap")}
                    settings.pop("tstart", None) if settings.get("tstart") is None else None
                    if settings.get("tstep") in (0.0, None):
                        settings.pop("tstep", None)
                    stop_source = "netlist .tran directive"
                    break
            else:
                raise KubaraError(
                    "a transient analysis needs an explicit stop time: pass tstop= or add a `.tran "
                    "TSTEP TSTOP` line. Refusing to invent one, because a silently-truncated "
                    "simulation looks exactly like a complete one")
        solution = transient(
            prepared,
            tstop=float(settings["tstop"]),
            tstep=settings.get("tstep"),
            tstart=float(settings.get("tstart", 0.0)),
            method=settings.get("method", "trap"),
            max_newton=int(settings.get("max_newton", 25)),
            reltol=float(settings.get("reltol", 1e-3)),
            abstol_voltage=float(settings.get("abstol_voltage", 1e-4)),
            abstol_current=float(settings.get("abstol_current", 1e-12)),
            hmax=settings.get("hmax"), hmin=settings.get("hmin"),
            reports=[{"probe": probe} for probe in (probes or [])],
            dc_start=bool(settings.get("dc_start", not any(
                getattr(e, "needs_power_up", False) for e in circuit.elements))),
            max_steps=int(settings.get("max_steps", 200_000)),
        )
        result.data = {"time": solution.time, "series": solution.series,
                       "final_elements": solution.elements,
                       "charges": _charge_block(prepared, solution.final),
                       "thermal": solution.diagnostics.get("thermal",
                                                            {"mode": "fixed",
                                                             "temperature_k": circuit.temperature_k})}
        result.verification = {
            "method": solution.method,
            "accepted_steps": solution.accepted_steps,
            "rejected_steps": solution.rejected_steps,
            "newton_iterations": solution.newton_iterations,
            "min_step": solution.min_step, "max_step": solution.max_step,
            "samples": len(solution.time),
            "final_kcl_residual_amperes": prepared.kcl_residual(solution.final),
            "error_per_step_max": solution.diagnostics.get("error_per_step_max", 0.0),
            "assemblies": prepared.assemblies,
            "factorisations": solution.diagnostics.get("factorisations", prepared.factorizations),
            "factor_reuses": prepared.lu_reuses,
            "dense_fallbacks": prepared.dense_fallbacks,
            "temperature_mode": ("coupled" if prepared.thermal_paths else "fixed"),
            "thermal": solution.diagnostics.get("thermal", {}),
            "charge_conservation_max": max(
                (abs(sum(v for _, v, _ in el.charge_terms(solution.final))
                  ) for el in circuit.elements
                 if getattr(el, "charge_models", False) and el.charge_terms(solution.final)),
                default=0.0),
            "diagnostics": solution.diagnostics,
            "stop_time_source": stop_source,
        }
        # Every accepted step passed Newton, but a run that stopped early did not converge
        # over the interval that was asked for.
        result.verification["converged"] = not solution.diagnostics.get("truncated_before_stop")
        result.verification["matrix_size"] = prepared.size
        result.ok = len(solution.time) > 1
        # Silence is the failure mode being designed out here. A truncated transient is not a wrong
        # answer -- everything it did compute is valid -- but returning 20 % of a waveform without
        # saying so lets an engineer size a heatsink or read a settling time off a plot that stops
        # early. So: keep ok=True, and put the shortfall in the warnings the CLI, API and UI all show.
        truncation = solution.diagnostics.get("truncated_before_stop")
        if truncation:
            result.warnings.append(
                f"transient stopped at t={truncation['reached_t_s']:.6e} s of the requested "
                f"tstop={truncation['requested_tstop_s']:.6e} s "
                f"({100.0 * truncation['reached_t_s'] / max(truncation['requested_tstop_s'], 1e-30):.1f} % "
                f"of the interval): {truncation['reason']}")

    elif analysis == "temp-sweep":
        values = settings.get("temperatures") or sweep_axis(
            settings.get("sweep", "lin"), float(settings.get("start", 250.0)),
            float(settings.get("stop", 400.0)), int(settings.get("points", 11)))
        sub = str(settings.get("inner_analysis", "dc")).lower()
        factory = _temperature_factory(text, models=models, analysis=sub, settings=settings,
                                       probes=probes)
        sweep = temperature_sweep(factory, [float(v) for v in values], analysis=sub,
                                  probes=probes,
                                  settings={key: value for key, value in settings.items()
                                            if key in ("tstop", "tstep", "tstart", "method",
                                                        "reltol", "abstol_voltage",
                                                        "abstol_current", "hmax", "hmin",
                                                        "max_newton", "max_steps", "dc_start")})
        result.data = {"mode": "sweep", "temperatures_k": sweep.temperatures_k,
                       "temperatures_c": [t - 273.15 for t in sweep.temperatures_k],
                       "points": sweep.points, "analysis": sub}
        result.verification = {"points": len(sweep.points), "failed_points": sweep.failures,
                               "mode": "sweep (temperature is an input, not a solved state)",
                               "continuation": "previous solution used as the next start"}
        result.ok = bool(sweep.points) and not sweep.failures

    elif analysis == "ac":
        start = float(settings.get("start", 1.0))
        stop = float(settings.get("stop", 1e6))
        points = int(settings.get("points", 10))
        sweep = settings.get("sweep", "dec")
        if not prepared.thermal_paths:
            fixed_temperature(prepared)
        steady = DCSolver(prepared).solve()
        freqs = settings.get("frequencies") or frequency_axis(sweep, points, start, stop)
        sweep_result = ac_sweep(prepared, steady.x, frequencies=[float(f) for f in freqs],
                                probes=probes)
        result.data = {"frequencies": sweep_result.frequencies,
                       "magnitudes": sweep_result.magnitudes,
                       "phases": sweep_result.phases, "decibels": sweep_result.decibels}
        result.data["charges"] = _charge_block(prepared, steady.x)
        result.verification = {
            "bias_converged": steady.converged,
            "bias_iterations": steady.iterations,
            "bias_kcl_residual_amperes": steady.kcl_residual,
            "sweep_type": sweep, "points": len(freqs),
            "charge_models_active": bool(charges),
            "failed_points": sweep_result.failed,
            "dc_gain_check": _dc_gain_consistency(prepared, steady.x, sweep_result),
        }
        result.ok = steady.converged and not sweep_result.failed

    elif analysis == "dc-sweep":
        source = settings.get("source") or _first_source(circuit)
        values = settings.get("values")
        if values is None:
            values = sweep_axis(settings.get("sweep", "lin"), float(settings.get("start", 0.0)),
                                float(settings.get("stop", 5.0)), int(settings.get("points", 21)))
        sweep_result = dc_source_sweep(prepared, source, [float(v) for v in values], probes=probes)
        result.data = {"sweep": sweep_result.sweep_name, "values": sweep_result.values,
                       "points": sweep_result.points, "unit": sweep_result.unit}
        result.verification = {
            "converged_points": len(sweep_result.points),
            "failed_points": sweep_result.failures,
            "continuation": "previous point used as the next starting guess",
        }
        result.ok = bool(sweep_result.points) and not sweep_result.failures[:1]

    elif analysis in ("param-sweep", "step"):
        parameter = settings.get("parameter") or next(iter(circuit.params), None)
        if parameter is None:
            raise KubaraError("a parameter sweep needs .param NAME value in the netlist")
        values = settings.get("values") or sweep_axis("lin", float(settings.get("start", 0.8)),
                                                     float(settings.get("stop", 1.2)),
                                                     int(settings.get("points", 11)))
        sweep_result = parameter_sweep(prepared, parameter, [float(v) for v in values],
                                       target=settings.get("target", "PARAM"), probes=probes)
        result.data = {"sweep": sweep_result.sweep_name, "values": sweep_result.values,
                       "points": sweep_result.points}
        result.verification = {"converged_points": len(sweep_result.points),
                               "failed_points": sweep_result.failures}
        result.ok = bool(sweep_result.points)

    else:
        raise KubaraError(f"unknown analysis '{analysis}' "
                          "(use dc, tran, ac, dc-sweep, param-sweep or temp-sweep)")

    result.runtime_ms = (time.perf_counter() - started) * 1000.0
    return result


def _pick(settings: dict, keys) -> dict:
    return {key: settings[key] for key in keys if key in settings}


def _first_source(circuit) -> str:
    for element in circuit.elements:
        if type(element).__name__ == "VoltageSource":
            return element.name
    raise KubaraError("no independent voltage source available to sweep")


def _dc_gain_consistency(prepared, bias, ac_result) -> dict:
    """The AC response at the lowest frequency should agree with a DC sensitivity.

    This is an internal cross-check between two independent code paths (nonlinear Newton
    vs complex small-signal), which catches AC stamping errors that a single-path test
    cannot see.

    Method: perturb the single AC-stamped voltage source's DC value by +/- ``delta`` and
    re-solve the *nonlinear* DC operating point; the secant slope d(probe)/d(stimulus) is an
    independent measurement of the same quantity the AC solver computes as a phasor
    magnitude at low frequency.  It is only fair to compare when the sweep reaches low
    enough frequency (guard below), the stimulus is unique (superposition across several AC
    sources is not cross-checked -- stated, not hidden), and each solver run converged.
    A disagreement is reported with its size; nothing here rounds a mismatch away.
    """
    if not ac_result.frequencies or ac_result.frequencies[0] > 1.0:
        return {"checked": False, "reason": "sweep does not reach low enough frequency"}
    drivers = [e for e in prepared.circuit.elements
               if e.kind == "V" and getattr(e.waveform, "ac", None) not in (None, 0, 0.0)]
    if not drivers:
        return {"checked": False, "reason": "no AC stimulus in the netlist; nothing to compare"}
    if len(drivers) > 1:
        return {"checked": False,
                "reason": f"{len(drivers)} AC sources; superposition is not cross-checked by this path"}
    source = drivers[0]
    amp = abs(complex(source.waveform.ac))
    base = source.waveform.dc
    delta = 1e-4 * max(1.0, abs(base))

    def op_point(shift: float) -> dict | None:
        source.waveform.dc = base + shift
        try:
            perturbed = DCSolver(prepared).solve()
        except (KubaraError, ConvergenceError):
            return None
        finally:
            source.waveform.dc = base
        if not perturbed.converged:
            return None
        return perturbed.node_voltages

    low = op_point(-delta)
    high = op_point(+delta)
    if low is None or high is None:
        return {"checked": False, "reason": "DC perturbation runs did not converge",
                "driver": source.name}

    rows, worst = {}, 0.0
    for name, magnitudes in ac_result.magnitudes.items():
        if not name.startswith("V(") or not magnitudes:
            continue
        node = name[2:-1]
        if node not in low or node not in high:
            continue
        ac_value = magnitudes[0] / amp
        dc_value = (high[node] - low[node]) / (2.0 * delta)
        scale = max(abs(ac_value), abs(dc_value))
        rel = abs(ac_value - dc_value) / scale if scale > 1e-9 else abs(ac_value - dc_value)
        rows[name] = {"ac_low_f": ac_value, "dc_sensitivity": dc_value, "rel_err": rel}
        worst = max(worst, rel)
    tolerance = 1e-2          # secant-vs-tangent curvature + residual noise; a stamping bug is O(1)
    return {"checked": True, "driver": source.name, "stimulus_ac_amplitude": amp,
            "dc_delta_volts": delta, "frequency_first_hz": ac_result.frequencies[0],
            "method": "central-difference nonlinear DC sensitivity vs first AC point",
            "rows": rows, "worst_rel_err": worst, "tolerance": tolerance,
            "consistent": worst <= tolerance and bool(rows)}


def _jsonable(value):
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, complex):
        return {"re": value.real, "im": value.imag, "abs": abs(value),
                "phase_deg": math.degrees(math.atan2(value.imag, value.real))}
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return str(value)
    return value


# --------------------------------------------------------------------------
# M2 helpers
# --------------------------------------------------------------------------
_NUMERIC_SETTINGS = {
    "tstop": (True, 0.0), "tstep": (True, 0.0), "tstart": (False, None),
    "reltol": (True, 0.0), "abstol_voltage": (True, 0.0), "abstol_current": (True, 0.0),
    "hmax": (True, 0.0), "hmin": (True, 0.0), "max_newton": (True, 0),
    "max_steps": (True, 0), "start": (False, None), "stop": (False, None),
    "points": (True, 0), "temperature": (False, None), "thermal_tolerance": (True, 0.0),
    "thermal_passes": (True, 0), "ambient_temperature": (False, None),
}
_KNOWN_SETTINGS = set(_NUMERIC_SETTINGS) | {
    "method", "sweep", "source", "parameter", "target", "values", "frequencies", "probes",
    "probes", "dc_start", "initial", "reports", "models", "charges", "self_heating",
    "temperatures", "analysis", "inner_analysis", "relative_tolerance",
    "absolute_tolerance",
}


def validate_settings(settings: dict) -> None:
    """Reject unknown or non-finite analysis settings *before* any solve happens.

    A misspelt ``tstop`` silently becoming "not given" is how a transient runs to the wrong
    end time and still looks plausible, so the whitelist is enforced, not advised.
    """
    unknown = sorted(key for key in settings if key not in _KNOWN_SETTINGS)
    if unknown:
        raise KubaraError(f"unknown analysis setting(s): {', '.join(unknown)}. "
                          f"Supported: {', '.join(sorted(_KNOWN_SETTINGS))}")
    for key, (non_negative, _) in _NUMERIC_SETTINGS.items():
        if key not in settings or settings[key] is None:
            continue
        raw = settings[key]
        if isinstance(raw, bool):
            raise KubaraError(f"setting '{key}' must be a number, not the boolean {raw!r}")
        if isinstance(raw, (list, dict)):
            continue
        if isinstance(raw, str):
            # A JSON request body, a CLI argument or the UI can legitimately deliver "1e-6" or even
            # "200n". Coerce engineering notation here rather than letting the string reach the
            # integrator: tstep="200n" used to survive validation (strings were skipped entirely) and
            # then die inside transient() with TypeError from `tstep > 0`, which is not an error an
            # engineer can act on.
            settings[key] = parse_value(raw, name=key)
            raw = settings[key]
        try:
            value = float(raw)
        except (TypeError, ValueError) as exc:
            raise KubaraError(f"setting '{key}' must be a number (got {raw!r})") from exc
        if isinstance(raw, str):
            settings[key] = value
        if not math.isfinite(value):
            raise KubaraError(f"setting '{key}' must be finite (got {settings[key]!r})")
        if non_negative and value < 0:
            raise KubaraError(f"setting '{key}' must be non-negative (got {value:g})")
    method = settings.get("method")
    if method is not None and str(method).lower() not in ("trap", "euler"):
        raise KubaraError("integration method must be 'trap' or 'euler'")
    charges = settings.get("charges")
    if charges is not None and not isinstance(charges, bool):
        raise KubaraError("'charges' must be true or false")
    heating = settings.get("self_heating")
    if heating is not None and not isinstance(heating, bool):
        raise KubaraError("'self_heating' must be true or false")


def fixed_temperature(prepared) -> None:
    """Make every device sit at the circuit temperature (mode ``fixed``, explicitly)."""
    temperature = prepared.circuit.temperature_k
    for element in prepared.circuit.elements:
        if hasattr(element, "set_temperature"):
            element.set_temperature(temperature)


def _charge_block(prepared, x: list) -> dict:
    """Per-device stored charge and capacitance, straight from the models at the answer."""
    out = {}
    for element in prepared.circuit.elements:
        if hasattr(element, "charge_report") and getattr(element, "charge_models", False):
            report = element.charge_report(x)
            if report.get("type") in ("D", "Q", "M"):
                out[element.name] = report
    return {"mode": "active" if out else "none", "devices": out}


def dissipation_report(prepared, x: list) -> dict:
    """Where the watts are, per device -- the same numbers an electrothermal run feeds back."""
    power = dissipation_map(prepared, x)
    return {name: {"watts": watts,
                   "junction_rise_k": (element.thermal.rise(watts)
                                       if getattr(element, "thermal", None) else
                                       (watts * 0.0))}
            for name, watts in power.items()
            for element in [prepared.circuit.get(name)] if element is not None}


def _temperature_factory(text: str, *, models, analysis: str, settings: dict, probes):
    """Build ``factory(T) -> PreparedCircuit`` so a sweep re-derives device physics, not just nodes.

    Each point must be a fresh circuit: temperature changes **model constants** (IS, VTO, mu,
    CJO, TF), so reusing one prepared network across points would sweep a device that never
    moves and report the result as temperature dependence.
    """
    keep = {key: value for key, value in settings.items()
            if key in ("tstop", "tstep", "tstart", "method", "reltol", "abstol_voltage",
                       "abstol_current", "hmax", "hmin", "max_newton", "max_steps", "dc_start")}

    def factory(temperature_k: float):
        netlist = parse_netlist(text, models=models, temperature=temperature_k)
        # The requested sweep temperature must win over a .temp in the netlist, exactly as the
        # explicit `temperature` argument wins in run(); otherwise every point of the sweep silently
        # collapses onto the file's own temperature (found by the M2 acceptance checks).
        if temperature_k is not None:
            set_analysis_temperature(netlist.circuit, float(temperature_k))
        prepared = PreparedCircuit(netlist.circuit)
        prepared.tran_settings = keep
        return prepared

    return factory
