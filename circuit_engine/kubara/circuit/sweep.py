"""kubara.circuit.sweep -- DC source sweep and parameter sweep.

A sweep is not a convenience feature; it is how an engineer reads a circuit's
behaviour: transfer characteristics, load lines, output drivers into different loads,
bias networks across a component tolerance range.

Two kinds are implemented, both by **re-using the solved operating point as the next
starting guess** (continuation).  Continuation is what makes a sweep of a bistable or
regenerative circuit work at all: from a cold start Newton often jumps to the wrong
branch, whereas stepping a little at a time from the previous solution follows the true
curve -- including around folds that a naive sweep would silently skip.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..core.errors import TopologyError
from .dc import DCSolver
from .sim import PreparedCircuit

__all__ = ["SweepResult", "dc_source_sweep", "parameter_sweep", "axis"]


@dataclass
class SweepResult:
    """Sweep axis plus the collected response of every probe."""

    sweep_name: str
    values: list[float]
    points: list[dict] = field(default_factory=list)
    failures: list[dict] = field(default_factory=list)
    unit: str = ""

    def column(self, key: str) -> list[float]:
        return [point.get(key, float("nan")) for point in self.points]

    def to_json(self) -> dict:
        return {"sweep": self.sweep_name, "unit": self.unit, "values": self.values,
                "points": self.points, "failures": self.failures,
                "converged": len(self.points), "failed": len(self.failures)}


def axis(kind: str, start: float, stop: float, points: int) -> list[float]:
    """Linear / logarithmic / list axis for any sweep."""
    kind = kind.lower()
    if kind in ("lin", "linear"):
        if points < 2:
            return [start, stop] if stop != start else [start]
        return [start + (stop - start) * i / (points - 1) for i in range(points)]
    if kind in ("dec", "log"):
        if start <= 0 or stop <= 0:
            raise TopologyError("a logarithmic sweep axis cannot include zero")
        if points < 2:
            raise TopologyError("a logarithmic sweep needs at least 2 points")
        span = math.log10(stop / start)
        return [start * 10.0 ** (span * i / (points - 1)) for i in range(points)]
    if kind == "list":
        return [float(start)]
    raise TopologyError(f"unknown sweep axis type '{kind}'")


def dc_source_sweep(prepared: PreparedCircuit, source_name: str, values: list[float],
                    *, probes: list[str] | None = None, tolerance: float = 1e-9) -> SweepResult:
    """Sweep an independent source and record node voltages / branch currents.

    The DC transfer curve of a converter or amplifier comes from here, and the point
    list is what shows a solver *jumping branches* -- recorded as a failure entry with
    the sweep value, never dropped.
    """
    element = prepared.circuit.get(source_name)
    if element is None or not hasattr(element, "waveform"):
        raise TopologyError(f"'{source_name}' is not an independent source")
    original = element.waveform.dc
    targets = probes or _default_probes(prepared)
    result = SweepResult(sweep_name=source_name, values=list(values), unit="V"
                         if type(element).__name__ == "VoltageSource" else "A")
    previous: list | None = None
    for value in values:
        element.waveform.dc = value
        solver = DCSolver(prepared, relative_tolerance=tolerance)
        try:
            solution = solver.solve(previous)
        except Exception as exc:
            result.failures.append({"at": value, "error": str(exc)})
            previous = None
            continue
        previous = solution.x
        point = {"source": value}
        for probe in targets:
            try:
                point[probe] = prepared.probe(solution.x, probe)
            except TopologyError as exc:
                point[probe] = float("nan")
                result.failures.append({"at": value, "error": str(exc)})
        for report in solution.elements:
            point[f"i({report['name']})"] = report.get("i", 0.0)
        result.points.append(point)
    element.waveform.dc = original
    return result


def parameter_sweep(prepared: PreparedCircuit, parameter: str, values: list[float],
                    *, target: str, probes: list[str] | None = None) -> SweepResult:
    """Sweep a `.param` (or an element value) across a range.

    ``target`` is either ``"PARAM"`` (sweep a named parameter) or an element name whose
    value is overwritten -- that is tolerance analysis: how far can R1 move before the
    comparator trips at the wrong voltage.
    """
    targets = probes or _default_probes(prepared)
    result = SweepResult(sweep_name=f"{parameter}@{target}", values=list(values), unit="")
    element = prepared.circuit.get(target)
    previous: list | None = None
    for value in values:
        if target.upper() == "PARAM":
            if parameter not in prepared.circuit.params:
                raise TopologyError(f".param '{parameter}' is not defined in this circuit")
            prepared.circuit.params[parameter] = value
            prepared.rebuild_values()
        else:
            if element is None:
                raise TopologyError(f"parameter sweep target '{target}' is not an element")
            _assign(element, value)
        try:
            solution = DCSolver(prepared).solve(previous)
        except Exception as exc:
            result.failures.append({"at": value, "error": str(exc)})
            previous = None
            continue
        previous = solution.x
        point = {"parameter": value}
        for probe in targets:
            point[probe] = prepared.probe(solution.x, probe)
        result.points.append(point)
    return result


def _assign(element, value: float) -> None:
    name = type(element).__name__
    if name == "Resistor":
        element.resistance = value
    elif name == "Capacitor":
        element.capacitance = value
    elif name == "Inductor":
        element.inductance = value
    elif name in ("VoltageSource", "CurrentSource"):
        element.waveform.dc = value
    else:
        raise TopologyError(f"cannot sweep the value of a {name}")


def _default_probes(prepared: PreparedCircuit) -> list[str]:
    return [f"V({name})" for name in prepared.circuit.node_names]
