"""Kubara automation API (v0.10): studies, optimisation, faults, product models.

Thin validating wrappers over :mod:`kubara.automation` and :mod:`kubara.product` -- the same modules
the CLI and the tests call, so a study shown in the browser is the study the engine produced.
"""
from __future__ import annotations

import re
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from kubara.core.errors import KubaraError
from kubara.core.units import parse_value
from kubara.automation import (Parameter, calculator, compare_designs, fault_scan, optimise,
                               plot_svg, reliability_estimate, select_pair, select_value,
                               sensitivity, stress_report, study, worst_case)

router = APIRouter(prefix="/api/automation", tags=["automation"])


class StudyRequest(BaseModel):
    netlist: str = Field(min_length=5, max_length=200_000)
    parameters: list[dict[str, Any]] = Field(min_length=1, max_length=64)
    probes: list[str] = Field(min_length=1, max_length=32)
    analysis: Literal["dc", "ac", "tran"] = "dc"
    settings: dict[str, Any] = Field(default_factory=dict)
    spec: dict[str, list[float]] = Field(default_factory=dict)
    samples: int = Field(default=200, ge=8, le=2000)
    seed: int = Field(default=20261230, ge=0, le=2**31 - 1)
    fault_refs: list[str] = Field(default_factory=list)

    @field_validator("netlist")
    @classmethod
    def _no_file_reads(cls, value: str) -> str:
        lowered = value.lower()
        if any(re.search(rf"(?im)^\s*{d}\b", lowered) for d in
               (".include", ".inc", ".lib", ".shell", ".exec", ".control")):
            raise ValueError("file-access and control directives are not accepted in a study")
        return value

    @field_validator("parameters")
    @classmethod
    def _parameters_are_usable(cls, value: list[dict]) -> list[dict]:
        out = []
        for entry in value:
            if "ref" not in entry or "nominal" not in entry:
                raise ValueError("each parameter needs {ref, nominal, tolerance_pct}")
            try:
                nominal = parse_value(entry["nominal"])
                tolerance = float(entry.get("tolerance_pct", 10.0))
            except (TypeError, ValueError, KubaraError) as exc:
                raise ValueError(f"parameter '{entry['ref']}' is not numeric: {exc}") from exc
            if nominal == 0:
                raise ValueError(f"parameter '{entry['ref']}' has a zero nominal value; a normalised "
                                 "sensitivity about zero is undefined, not infinite")
            if not 0 <= tolerance <= 100:
                raise ValueError(f"parameter '{entry['ref']}' tolerance_pct must be within 0..100")
            out.append({"ref": str(entry["ref"]), "nominal": nominal, "tolerance_pct": tolerance})
        return out

    def build(self) -> tuple[list, list]:
        params = [Parameter(entry["ref"], entry["nominal"], entry["tolerance_pct"])
                  for entry in self.parameters]
        return params, list(self.probes)


def _guard(action):
    try:
        return action()
    except (KubaraError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/health")
def health() -> dict:
    from kubara import automation, product
    return {"ok": True, "capability": "automation",
            "calculators": ["divider", "rc_cutoff", "lc_resonant", "inductor_ripple",
                            "capacitor_charge", "junction_drop", "thermal_rise", "line_impedance",
                            "skin_depth"],
            "series": sorted(automation.SERIES), "packages": sorted(automation.PACKAGES),
            "product_models": sorted(product.MODELS)}


@router.post("/sensitivity")
def route_sensitivity(request: StudyRequest) -> dict:
    params, probes = request.build()
    return _guard(lambda: sensitivity(request.netlist, params, probes,
                                      analysis=request.analysis, settings=request.settings))


@router.post("/worst-case")
def route_worst_case(request: StudyRequest) -> dict:
    params, probes = request.build()
    spec = {k: (v[0], v[1]) for k, v in request.spec.items() if len(v) == 2}
    return _guard(lambda: worst_case(request.netlist, params, probes, analysis=request.analysis,
                                     settings=request.settings, spec=spec))


@router.post("/study")
def route_study(request: StudyRequest) -> dict:
    params, probes = request.build()
    spec = {k: (v[0], v[1]) for k, v in request.spec.items() if len(v) == 2}
    payload = _guard(lambda: study(request.netlist, params, probes, analysis=request.analysis,
                                   settings=request.settings, spec=spec, samples=request.samples,
                                   seed=request.seed, fault_refs=request.fault_refs or None))
    payload["plots"] = {name: plot_svg(plot) for name, plot in payload.pop("plots", {}).items()}
    return payload


@router.get("/models")
def route_models() -> dict:
    from kubara import product

    return {"count": len(product.MODELS),
            "models": [{"id": m["id"], "name": m["name"], "subsystem": m["subsystem"],
                        "kind": m["kind"], "status": m["status"], "abstraction": m["abstraction"],
                        "approximations": m["approximations"], "equations": m["equations"],
                        "has_netlist": bool(m["netlist"].strip())}
                       for m in sorted(product.MODELS.values(), key=lambda x: x["id"])],
            "report": product.model_report()}


@router.post("/models/{model_id}")
def route_model(model_id: str, inputs: dict[str, Any] = {}) -> dict:
    from kubara import product

    safe = re.sub(r"[^A-Za-z0-9_]", "", model_id)
    if safe not in product.MODELS:
        raise HTTPException(404, f"no product model '{safe}'; available: "
                                 + ", ".join(sorted(product.MODELS)))
    clean = {k: v for k, v in (inputs or {}).items() if k in (product.MODELS[safe]["inputs"] or {})}
    return _guard(lambda: product.model(safe, **clean))


class OptimiseRequest(StudyRequest):
    targets: dict[str, float] = Field(min_length=1, max_length=32)


@router.post("/optimise")
def route_optimise(request: OptimiseRequest) -> dict:
    if request.analysis != "dc":
        raise HTTPException(422, "optimise supports dc analysis only")
    params, _ = request.build()

    def objective(result, _text):
        voltages = result.data.get("node_voltages", {})
        total = 0.0
        for probe, wanted in request.targets.items():
            node = probe[2:-1] if probe.lower().startswith("v(") else probe
            if node not in voltages:
                raise HTTPException(400, f"no node voltage named '{node}'")
            total += (float(voltages[node]) - wanted) ** 2
        return total

    return _guard(lambda: optimise(request.netlist, params, objective))


@router.post("/faults")
def route_faults(request: StudyRequest) -> dict:
    params, probes = request.build()
    refs = request.fault_refs or [entry["ref"] for entry in request.parameters]
    return _guard(lambda: fault_scan(request.netlist, refs, probes, analysis=request.analysis,
                                     settings=request.settings))


# ---------------------------------------------------------------------------
# v0.11 carried repair: the studies that existed only behind the CLI get routes.
# Each wrapper calls the same kubara.automation function the CLI and tests call;
# nothing here recomputes a number the engine already produced.
# ---------------------------------------------------------------------------
class StressRequest(BaseModel):
    netlist: str = Field(min_length=5, max_length=200_000)
    refs: list[str] = Field(default_factory=list, max_length=64)
    analysis: Literal["dc", "ac", "tran"] = "dc"
    settings: dict[str, Any] = Field(default_factory=dict)
    packages: dict[str, list[float]] = Field(default_factory=dict)

    @field_validator("packages")
    @classmethod
    def _package_shape(cls, value: dict[str, list[float]]) -> dict:
        clean = {}
        for name, pair in value.items():
            if len(pair) != 2 or pair[0] <= 0 or not 0 < pair[1] <= 1:
                raise ValueError(f"package '{name}' must be [rating_w, derating 0..1]")
            clean[str(name)] = (float(pair[0]), float(pair[1]))
        return clean


class ReliabilityRequest(StressRequest):
    environment: Literal["CLC", "GB", "INS", "AR", "MF", "VC"] = "GB"
    quality: Literal["commercial", "industrial", "military", "aerospace"] = "commercial"
    years: float = Field(default=10.0, gt=0, le=100)


class CompareRequest(BaseModel):
    designs: dict[str, str] = Field(min_length=2, max_length=8)
    probes: list[str] = Field(min_length=1, max_length=32)
    analysis: Literal["dc", "ac", "tran"] = "dc"
    settings: dict[str, Any] = Field(default_factory=dict)
    reference: str = ""


class SelectRequest(BaseModel):
    mode: Literal["value", "pair"] = "value"
    target: str | float | None = None
    ratio: str | float | None = None
    series: str = "E24"
    count: int = Field(default=3, ge=1, le=10)
    limit: str | float = "1"


class CalculatorRequest(BaseModel):
    kind: str = Field(min_length=1, max_length=32)
    inputs: dict[str, str | float] = Field(min_length=1, max_length=16)


@router.post("/stress")
def route_stress(request: StressRequest) -> dict:
    return _guard(lambda: stress_report(request.netlist, request.refs or None,
                                        analysis=request.analysis, settings=request.settings,
                                        packages=request.packages or None))


@router.post("/reliability")
def route_reliability(request: ReliabilityRequest) -> dict:
    def action():
        stress = stress_report(request.netlist, request.refs or None, analysis=request.analysis,
                               settings=request.settings, packages=request.packages or None)
        estimate = reliability_estimate(stress["rows"], environment=request.environment,
                                        years=request.years, quality=request.quality)
        return {"stress": {"over_count": stress["over_count"],
                           "unknown_count": stress["unknown_count"], "rows": stress["rows"]},
                "reliability": estimate}

    return _guard(action)


@router.post("/compare")
def route_compare(request: CompareRequest) -> dict:
    if request.reference and request.reference not in request.designs:
        raise HTTPException(400, f"reference design '{request.reference}' is not one of the designs")
    return _guard(lambda: compare_designs(request.designs, request.probes,
                                          analysis=request.analysis, settings=request.settings,
                                          reference=request.reference))


def _si(value: str | float) -> float:
    """Accept `4.7k` as well as 4700 -- the same suffix grammar the netlist parser uses."""
    if isinstance(value, str):
        return parse_value(value)
    return float(value)


@router.post("/select")
def route_select(request: SelectRequest) -> dict:
    def action():
        if request.mode == "value":
            if request.target is None:
                raise ValueError("select value needs a target (e.g. \"4.7k\")")
            return select_value(_si(request.target), series=request.series, count=request.count)
        if request.ratio is None:
            raise ValueError("select pair needs a ratio")
        return select_pair(_si(request.ratio), series=request.series, limit=_si(request.limit))

    return _guard(action)


@router.post("/calculator")
def route_calculator(request: CalculatorRequest) -> dict:
    def action():
        clean = {}
        for key, value in request.inputs.items():
            try:
                clean[str(key).lower()] = _si(value)
            except (TypeError, ValueError, KubaraError) as exc:
                raise ValueError(f"calculator input '{key}' is not numeric: {exc}") from exc
        return calculator(request.kind, **clean)

    return _guard(action)
