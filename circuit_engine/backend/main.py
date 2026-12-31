"""Kubara Circuits API.

Two simulation paths live here deliberately:

* ``/api/engine/*``  -- **Kubara's own engine** (``kubara/``): our MNA assembly, our sparse LU,
  our Newton iteration, our device equations.  This is the capability the project owns.
* ``/api/simulate``  -- the inherited ngspice bridge, kept as an *independent reference* for
  cross-checking, exactly as the charter allows ("we may use ngspice as an independent reference,
  but our simulator must have its own execution path").  Nothing in the verification suite calls
  it, so a deployment without ngspice still analyses circuits.
"""
from __future__ import annotations

import math
import re
import sys
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)) if str(ROOT) not in sys.path else None
from kubara.core.version import version as _component_version
from kubara.core.units import parse_value
from backend.automation_api import router as automation_router
from backend.project_api import router as project_router
from backend.hdl_api import router as hdl_router
from backend.pcb_api import router as pcb_router
from backend.physics_api import router as physics_router
from backend.em_api import router as em_router

app = FastAPI(title="Kubara Circuits API", version=_component_version())

# v0.9: the design-document flow (project model, ERC/DRC, partitioning, exports).  Kept in its own
# module so the simulation routes below stay readable; both share one engine, not two.
app.include_router(project_router)
app.include_router(automation_router)
app.include_router(hdl_router)
app.include_router(pcb_router)
app.include_router(physics_router)
app.include_router(em_router)

VALUE_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?(?:Meg|[pnumkMG])?$")
FORBIDDEN_DIRECTIVES = (".control", ".endc", ".include", ".inc", ".lib", ".shell", ".exec", ".source")


class SimulationRequest(BaseModel):
    netlist: str = Field(min_length=5, max_length=200_000)
    stop: str = Field(default="10m", max_length=32)
    step: str = Field(default="10u", max_length=32)
    analysis: Literal["tran", "op", "ac", "dc"] = "tran"
    sweep_source: str = Field(default="V1", max_length=32)
    sweep_start: str = Field(default="0", max_length=32)
    sweep_stop: str = Field(default="5", max_length=32)
    sweep_step: str = Field(default="0.1", max_length=32)

    @field_validator("netlist")
    @classmethod
    def validate_netlist(cls, value: str) -> str:
        lowered = value.lower()
        if any(re.search(rf"(?im)^\s*{re.escape(directive)}\b", lowered) for directive in FORBIDDEN_DIRECTIVES):
            raise ValueError("Control, include, shell and external-source directives are not accepted.")
        if "\x00" in value:
            raise ValueError("Null bytes are not allowed in netlists.")
        return value


def safe_value(value: str) -> str:
    value = value.strip()
    if not VALUE_RE.fullmatch(value):
        raise HTTPException(400, "Invalid engineering value. Use a number with an optional SPICE suffix (p, n, u, m, k, M, G).")
    return value


def extract_nodes(netlist: str) -> list[str]:
    # Kubara-generated nodes are N0, N1, ...; node 0 is ground.
    found = set(re.findall(r"\bN(\d+)\b", netlist, flags=re.IGNORECASE))
    return [f"N{n}" for n in sorted(found, key=int)]


@app.get("/api/health")
def health():
    executable = shutil.which("ngspice")
    version = None
    if executable:
        try:
            proc = subprocess.run([executable, "--version"], capture_output=True, text=True, timeout=3)
            version = (proc.stdout or proc.stderr).strip().splitlines()[-1:]
            version = version[0] if version else None
        except (subprocess.SubprocessError, OSError):
            version = "installed; version unavailable"
    return {"ok": True, "version": app.version, "ngspice": bool(executable), "ngspice_version": version,
            "engine": "ngspice" if executable else "none",
            "native_engine": "kubara", "native_available": True,
            "note": "ngspice is a reference only; /api/engine/* runs entirely on Kubara's own code"}


@app.get("/api/components")
def components():
    """Return the detailed component/model catalogue with explicit support status."""
    catalogue_path = ROOT / "models" / "component-catalog.json"
    if not catalogue_path.exists():
        raise HTTPException(500, "Component catalogue is missing.")
    import json
    return json.loads(catalogue_path.read_text(encoding="utf-8"))


@app.get("/api/models/library")
def model_library():
    """Return the bundled educational SPICE model-card text."""
    library_path = ROOT / "models" / "kubara-discrete-models.lib"
    if not library_path.exists():
        raise HTTPException(404, "Model library is unavailable.")
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse(library_path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Kubara native engine
# ---------------------------------------------------------------------------
ANALYSES = {"dc", "tran", "ac", "dc-sweep", "param-sweep", "temp-sweep"}

#: every analysis setting the native engine accepts, with (kind, minimum, maximum, unit)
ENGINE_SETTINGS: dict[str, tuple[str, float | None, float | None, str]] = {
    "tstop": ("number", 1e-15, 1e6, "s"),
    "tstep": ("number", 0.0, 1e3, "s (report grid)"),
    "tstart": ("number", None, None, "s"),
    "method": ("choice", None, None, "trap | euler"),
    "reltol": ("number", 1e-15, 1e-1, "relative"),
    "abstol_voltage": ("number", 1e-15, 1.0, "V"),
    "abstol_current": ("number", 1e-18, 1.0, "A"),
    "hmax": ("number", 0.0, None, "s"),
    "hmin": ("number", 0.0, None, "s"),
    "max_newton": ("int", 1, 500, "iterations"),
    "max_steps": ("int", 1, 5_000_000, "steps"),
    "start": ("number", None, None, "analysis-dependent"),
    "stop": ("number", None, None, "analysis-dependent"),
    "points": ("int", 2, 200000, "points"),
    "sweep": ("choice", None, None, "lin | dec | oct | list"),
    "source": ("string", None, None, "element name"),
    "parameter": ("string", None, None, ".param name"),
    "target": ("string", None, None, "element name"),
    "values": ("list", None, None, "numbers"),
    "temperatures": ("list", None, None, "kelvin"),
    "temperature": ("number", 1, 1500, "K"),
    "probes": ("list", None, None, "V()/I() specs"),
    "frequencies": ("list", None, None, "Hz"),
    "charges": ("bool", None, None, "M2 charge models on/off"),
    "self_heating": ("bool", None, None, "coupled electrothermal"),
    "thermal_tolerance": ("number", 1e-9, 10.0, "K"),
    "thermal_passes": ("int", 1, 500, "coupling iterations"),
    "ambient_temperature": ("number", 1, 1500, "K"),
    "dc_start": ("bool", None, None, "solve t=0 as an operating point"),
    "inner_analysis": ("choice", None, None, "analysis run at each temperature-sweep point"),
    "relative_tolerance": ("number", 1e-15, 1e-1, "relative"),
}


class EngineRequest(BaseModel):
    netlist: str = Field(min_length=5, max_length=400_000)
    analysis: Literal["dc", "tran", "ac", "dc-sweep", "param-sweep"] = "dc"
    settings: dict = Field(default_factory=dict)

    @field_validator("netlist")
    @classmethod
    def validate_netlist(cls, value: str) -> str:
        lowered = value.lower()
        for directive in FORBIDDEN_DIRECTIVES + (".lib", ".control"):
            if re.search(rf"(?im)^\s*{re.escape(directive)}\b", lowered):
                raise ValueError(
                    f"'{directive}' is not accepted: a submitted netlist cannot read files, "
                    "load libraries or change solver behaviour")
        if "\x00" in value:
            raise ValueError("Null bytes are not allowed in netlists.")
        return value

    @field_validator("settings")
    @classmethod
    def validate_settings(cls, value: dict) -> dict:
        """Validate M1 *and* M2 settings structurally, with the reason in the message.

        Anything outside the table below is rejected rather than passed through: an unknown key
        that the engine silently ignores is indistinguishable, from the user's side, from a
        setting that was applied.
        """
        unknown = sorted(set(value) - set(ENGINE_SETTINGS))
        if unknown:
            raise ValueError(
                f"unsupported analysis setting(s): {', '.join(unknown)}. "
                f"Supported: {', '.join(sorted(ENGINE_SETTINGS))}")
        for key, spec in ENGINE_SETTINGS.items():
            if key not in value:
                continue
            kind, low, high, unit = spec
            raw = value[key]
            if kind in ("number", "int"):
                if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
                    raise ValueError(f"setting '{key}' must be a number")
                try:
                    # The same grammar the netlist uses, so "2u" in a JSON body and "2u" after an
                    # L line mean the same thing. float() alone rejected every engineering prefix,
                    # which pushed clients into writing out 0.000002 by hand.
                    number = float(raw) if isinstance(raw, (int, float)) else float(
                        parse_value(str(raw), name=key))
                except KubaraError:
                    raise
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"setting '{key}' is not a number: {raw!r}") from exc
                if not math.isfinite(number):
                    raise ValueError(f"setting '{key}' must be finite")
                if low is not None and number < low:
                    raise ValueError(f"setting '{key}' must be >= {low:g} ({unit})")
                if high is not None and number > high:
                    raise ValueError(f"setting '{key}' must be <= {high:g} ({unit})")
                if kind == "int" and float(number).is_integer() is False:
                    raise ValueError(f"setting '{key}' must be a whole number")
                value[key] = int(number) if kind == "int" else number
            elif kind == "bool":
                if not isinstance(raw, bool):
                    raise ValueError(f"setting '{key}' must be true or false")
            elif kind == "choice":
                allowed_choices = {"trap", "euler", "lin", "dec", "oct", "list", "dc", "tran",
                                   "ac", "dc-sweep", "param-sweep", "temp-sweep"}
                if str(raw).lower() not in allowed_choices:
                    raise ValueError(f"setting '{key}' must be one of "
                                     f"{', '.join(sorted(allowed_choices))}")
                value[key] = str(raw).lower()
            elif kind == "string":
                if not isinstance(raw, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", raw):
                    raise ValueError(f"setting '{key}' must be a plain identifier")
            elif kind == "list":
                if not isinstance(raw, (list, tuple)) or not raw:
                    raise ValueError(f"setting '{key}' must be a non-empty list")
                if key in ("temperatures", "values", "frequencies"):
                    numbers = []
                    for item in raw:
                        try:
                            numbers.append(float(item))
                        except (TypeError, ValueError) as exc:
                            raise ValueError(f"setting '{key}' needs numbers, got {item!r}") from exc
                        if not math.isfinite(numbers[-1]):
                            raise ValueError(f"setting '{key}' must be finite")
                    if key == "temperatures" and any(t <= 0 for t in numbers):
                        raise ValueError("temperatures must be positive kelvin")
                    value[key] = numbers
        if "temperature" in value and not 1.0 <= float(value["temperature"]) <= 1500.0:
            raise ValueError("temperature must be within 1..1500 K (the engine's documented range)")
        return value


@app.get("/api/engine/health")
def engine_health():
    """Reports the native engine, independently of whether ngspice exists."""
    from kubara.engine import ENGINE_NAME, ENGINE_VERSION
    from kubara.core.status import REGISTRY
    from kubara.verify import declarations
    from kubara.physics.temperature import MODEL_TEMP_RANGE_K
    declarations.register_status(REGISTRY)
    return {"ok": True, "engine": ENGINE_NAME, "version": ENGINE_VERSION,
            "external_dependency": False,
            "analyses": sorted(ANALYSES),
            "milestone": "M2",
            "release": _component_version(),
            "model_temperature_range_k": list(MODEL_TEMP_RANGE_K),
            "capabilities": {
                "netlist_language": ["subcircuits (.subckt/X) with nesting and parameter overrides",
                                     "buses (D[3:0], MSB-first), .global rails",
                                     "coupled inductors / transformers (K1 L1 L2 k), also inside blocks",
                                     "refusals: undefined cell, port mismatch, unclosed block, recursion"],
                "transient_reporting": ["exact breakpoint landing", "reached_tstop flag",
                                        "truncated_before_stop record surfaced as a warning"],
                "charge_storage": ["diode (CJO/TT/FC)", "bjt (CJE/CJC/TF/TR/GP base charge)",
                                  "mosfet (quasi-Fermi QG/QD/QS/QB, overlap, bulk junctions)"],
                "temperature": ["diode IS/Vt/VJ/CJO/BV", "bjt IS/BF/BR/CJE/CJC/TF/TR",
                                "mosfet VTO/KP/PHI/GAMMA/CGO/CBD/leakage",
                                "passive TC1/TC2 on R, C and L"],
                "thermal_modes": ["fixed", "sweep", "coupled (self-heating, runaway detection)"],
                "analyses": sorted(ANALYSES),
            },
            "settings": {key: {"kind": spec[0], "unit": spec[3], "minimum": spec[1],
                               "maximum": spec[2]}
                         for key, spec in sorted(ENGINE_SETTINGS.items())},
            "statuses": REGISTRY.table()}


@app.post("/api/engine/analyze")
def engine_analyze(req: EngineRequest):
    """Run one analysis entirely inside Kubara's own engine.

    The response always carries a ``verification`` block (residuals, KCL check, power balance,
    Newton iteration trace): the numbers are shipped with their own error evidence.
    """
    from kubara.core.errors import KubaraError
    from kubara.engine import run
    try:
        result = run(req.netlist, req.analysis, **req.settings)
    except KubaraError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:                             # noqa: BLE001 - never leak a traceback
        raise HTTPException(500, f"{type(exc).__name__}: {exc}") from exc
    payload = result.to_json()
    payload["native"] = True
    return payload


@app.get("/api/engine/examples")
def engine_examples():
    """Reference circuits shipped with the verification suite, for the UI."""
    path = ROOT / "examples" / "native"
    if not path.exists():
        raise HTTPException(404, "example folder is missing")
    out = []
    for file in sorted(path.glob("*.cir")):
        out.append({"name": file.stem, "netlist": file.read_text(encoding="utf-8")})
    return {"examples": out}


@app.post("/api/engine/netlist")
def engine_netlist(payload: dict):
    """Turn a Kubara project document (v1/v2/v3) into a netlist using our connectivity engine."""
    from kubara.project.compiler import compile_project
    try:
        return compile_project(payload)
    except KubaraError as exc:
        raise HTTPException(422, str(exc)) from exc


class ThermalRequest(BaseModel):
    """Coupled (self-heating) analysis request: the electrical netlist plus its thermal path."""

    netlist: str = Field(min_length=5, max_length=400_000)
    analysis: Literal["dc", "tran"] = "dc"
    settings: dict = Field(default_factory=dict)
    ambient_temperature: float = Field(default=300.0, gt=1.0, lt=1500.0)
    thermal_tolerance: float = Field(default=1e-4, gt=1e-9, lt=10.0)
    thermal_passes: int = Field(default=40, ge=1, le=500)
    rth_k_per_w: float | None = Field(default=None, ge=0.0, le=1e7)
    cth_j_per_k: float | None = Field(default=None, ge=0.0, le=1e6)
    device: str | None = Field(default=None, max_length=32)

    @field_validator("netlist")
    @classmethod
    def validate_netlist(cls, value: str) -> str:
        return EngineRequest.validate_netlist(value)


class TemperatureSweepRequest(BaseModel):
    """Temperature as an *input*: one independent fixed-temperature analysis per point."""

    netlist: str = Field(min_length=5, max_length=400_000)
    analysis: Literal["dc", "tran"] = "dc"
    temperatures: list[float] | None = None
    start: float = Field(default=250.0, gt=1.0, lt=1500.0)
    stop: float = Field(default=400.0, gt=1.0, lt=1500.0)
    points: int = Field(default=11, ge=2, le=2000)
    tstop: float | None = Field(default=None, gt=0.0)
    tstep: float | None = Field(default=None, gt=0.0)
    probes: list[str] | None = None
    settings: dict = Field(default_factory=dict)

    @field_validator("netlist")
    @classmethod
    def validate_netlist(cls, value: str) -> str:
        return EngineRequest.validate_netlist(value)

    @field_validator("temperatures", mode="before")
    @classmethod
    def validate_temperatures(cls, value):
        if value is None:
            return None
        if not isinstance(value, (list, tuple)) or not value:
            raise ValueError("temperatures must be a non-empty list of kelvin values")
        numbers = [float(item) for item in value]
        for number in numbers:
            if not math.isfinite(number) or not 1.0 <= number <= 1500.0:
                raise ValueError(f"temperature {number:g} K is outside the accepted 1..1500 K")
        return numbers


@app.get("/api/engine/model-specs")
def engine_model_specs():
    """The parameter tables the engine actually implements, with units, defaults and ranges.

    This is the machine-readable twin of docs/M2_PHYSICS.md: if a parameter is not listed here it
    is not implemented, whatever a datasheet or another simulator says about it.
    """
    from kubara.circuit.models import EQUATIONS, MODEL_SPECS
    return {"kinds": {kind: {"parameters": [
        {"name": spec.name, "default": spec.default, "unit": spec.unit,
         "minimum": spec.minimum, "maximum": spec.maximum, "positive": spec.positive,
         "note": spec.note} for spec in table.values()],
        "equations": EQUATIONS.get(kind, "not documented")}
        for kind, table in MODEL_SPECS.items()}}


@app.post("/api/engine/thermal")
def engine_thermal(req: ThermalRequest):
    """Coupled electrothermal analysis: device temperature is a solved state, not a label.

    The response separates the three things a reader must not confuse -- the electrical operating
    point, the power that produced it, and the thermal result -- and says which **mode** ran
    (``coupled`` here).  A divergent thermal solution is returned as a refusal with the measured
    loop gain, never as a number.
    """
    from kubara.core.errors import KubaraError
    from kubara.engine import run
    settings = dict(req.settings)
    settings.update({"self_heating": True,
                     "ambient_temperature": req.ambient_temperature,
                     "thermal_tolerance": req.thermal_tolerance,
                     "thermal_passes": req.thermal_passes})
    netlist = req.netlist
    if req.rth_k_per_w is not None or req.cth_j_per_k is not None:
        netlist = _inject_thermal_attributes(netlist, req.device, req.rth_k_per_w,
                                             req.cth_j_per_k, req.ambient_temperature)
    try:
        result = run(netlist, req.analysis, **settings)
    except KubaraError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:                             # noqa: BLE001
        raise HTTPException(500, f"{type(exc).__name__}: {exc}") from exc
    payload = result.to_json()
    payload["thermal_mode"] = "coupled"
    return payload


@app.post("/api/engine/temperature-sweep")
def engine_temperature_sweep(req: TemperatureSweepRequest):
    """Sweep temperature as an input (mode ``sweep``) -- distinct from self-heating."""
    from kubara.core.errors import KubaraError
    from kubara.engine import run
    settings = dict(req.settings)
    if req.temperatures:
        settings["temperatures"] = req.temperatures
    else:
        settings.update({"start": req.start, "stop": req.stop, "points": req.points})
    if req.tstop:
        settings["tstop"] = req.tstop
    if req.tstep:
        settings["tstep"] = req.tstep
    if req.probes:
        settings["probes"] = req.probes
    settings["inner_analysis"] = req.analysis
    try:
        result = run(req.netlist, "temp-sweep", **settings)
    except KubaraError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:                             # noqa: BLE001
        raise HTTPException(500, f"{type(exc).__name__}: {exc}") from exc
    payload = result.to_json()
    payload["thermal_mode"] = "sweep"
    return payload


@app.get("/api/engine/verification")
def engine_verification(limit: int = 250):
    """The shipped verification report, so the UI can show real evidence rather than a badge.

    Reads ``verification/report.json`` produced by ``scripts/verification_report.py``; the file is
    part of the release, so the numbers on screen are the numbers in the artefact.
    """
    path = ROOT / "verification" / "report.json"
    if not path.exists():
        raise HTTPException(404, "verification/report.json is missing; run "
                                 "python3 scripts/verification_report.py")
    import json
    report = json.loads(path.read_text(encoding="utf-8"))
    results = report.get("results", [])
    return {"summary": report.get("summary"), "engine": report.get("engine"),
            "generated_utc": report.get("generated_utc"),
            "categories": _count_categories(results),
            "cases": results[:max(1, min(limit, len(results)))],
            "truncated": len(results) > limit}


def _count_categories(results: list[dict]) -> dict:
    counts: dict[str, list[int]] = {}
    for record in results:
        bucket = counts.setdefault(record.get("category", "other"), [0, 0])
        bucket[0] += 1
        bucket[1] += 1 if record.get("passed") else 0
    return {key: {"cases": value[0], "passed": value[1]} for key, value in counts.items()}


def _inject_thermal_attributes(netlist: str, device: str | None, rth: float | None,
                              cth: float | None, ambient: float) -> str:
    """Append ``THJA=``/``CTH=``/``TA=`` to a device line, so the API can drive a thermal path.

    Rewritten through the parser's own token rules rather than string surgery on the netlist: the
    result is a netlist the engine can read back, and it is echoed in the response so the run is
    reproducible.
    """
    from kubara.core.lex import split_tokens
    target = (device or "").upper()
    lines = netlist.splitlines()
    out: list[str] = []
    touched = False
    for line in lines:
        tokens = split_tokens(line)
        if target and tokens and tokens[0].upper() == target and len(tokens) > 1:
            additions = []
            if rth:
                additions.append(f"THJA={rth:g}")
            if cth:
                additions.append(f"CTH={cth:g}")
            additions.append(f"TA={ambient:g}")
            line = line.rstrip() + " " + " ".join(additions)
            touched = True
        out.append(line)
    if target and not touched:
        raise HTTPException(422, f"device '{device}' was not found in the netlist, so no thermal "
                                 "path could be attached to it")
    if not touched:                       # no device named: heat everything semiconductors-side
        for index, line in enumerate(out):
            tokens = split_tokens(line)
            if tokens and tokens[0].upper().startswith(("D", "Q", "M")) and len(tokens) > 2:
                if rth:
                    out[index] = line.rstrip() + f" THJA={rth:g}" + (f" CTH={cth:g}" if cth else "")
    return "\n".join(out) + "\n"


@app.post("/api/simulate")
def simulate(req: SimulationRequest):
    exe = shutil.which("ngspice")
    if not exe:
        raise HTTPException(503, "ngspice is not installed. Deploy with the included Dockerfile to enable server simulation.")

    stop = safe_value(req.stop)
    step = safe_value(req.step)
    nodes = extract_nodes(req.netlist)
    if req.analysis == "tran":
        control = f"tran {step} {stop}"
        vectors = " ".join(f"v({node})" for node in nodes)
        output_path = "tran-data.txt"
        write_command = f"wrdata {output_path} time {vectors}" if vectors else ""
    elif req.analysis == "ac":
        # For AC: step is the start frequency and stop is the end frequency.
        control = f"ac dec 40 {step} {stop}"
        output_path = "ac-data.txt"
        # AC vectors are complex; ngspice writes real/imaginary columns.
        vectors = " ".join(f"v({node})" for node in nodes)
        write_command = f"wrdata {output_path} frequency {vectors}" if vectors else ""
    elif req.analysis == "dc":
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", req.sweep_source):
            raise HTTPException(400, "Invalid DC sweep source name.")
        source_pattern = rf"(?im)^\s*{re.escape(req.sweep_source)}\s+"
        if not re.search(source_pattern, req.netlist):
            raise HTTPException(400, f"DC sweep source {req.sweep_source} was not found in the netlist.")
        sweep_start = safe_value(req.sweep_start)
        sweep_stop = safe_value(req.sweep_stop)
        sweep_step = safe_value(req.sweep_step)
        control = f"dc {req.sweep_source} {sweep_start} {sweep_stop} {sweep_step}"
        output_path = "dc-data.txt"
        vectors = " ".join(f"v({node})" for node in nodes)
        write_command = f"wrdata {output_path} {vectors}" if vectors else ""
    else:
        control = "op"
        output_path = "op-data.txt"
        write_command = ""

    with tempfile.TemporaryDirectory(prefix="kubara-") as temp_dir:
        work = Path(temp_dir)
        cir = work / "circuit.cir"
        data_file = work / output_path
        base = re.sub(r"(?im)^\s*\.end\s*$", "", req.netlist).strip()
        commands = [".control", "set noaskquit", "set wr_singlescale", control]
        if write_command:
            commands.append(write_command)
        commands.extend(["print all", ".endc", ".end"])
        cir.write_text(base + "\n" + "\n".join(commands) + "\n", encoding="utf-8")
        try:
            proc = subprocess.run([exe, "-b", str(cir)], capture_output=True, text=True,
                                  timeout=30, cwd=work, check=False)
        except subprocess.TimeoutExpired:
            raise HTTPException(408, "Simulation exceeded the 30-second execution limit.")
        except OSError as exc:
            raise HTTPException(500, f"Could not start ngspice: {exc}")

        log = (proc.stdout + "\n" + proc.stderr)[-16_000:]
        if proc.returncode not in (0, None) or re.search(r"(?im)^\s*(fatal )?error", log):
            raise HTTPException(422, "ngspice could not solve this circuit: " + log[-3_000:])

        x_values: list[float] = []
        series: list[dict] = []
        if data_file.exists() and req.analysis == "tran":
            columns = [[] for _ in nodes]
            for line in data_file.read_text(errors="ignore").splitlines():
                try:
                    values = [float(item) for item in line.split()]
                except ValueError:
                    continue
                if len(values) >= len(nodes) + 1 and all(math.isfinite(v) for v in values[:len(nodes) + 1]):
                    x_values.append(values[0])
                    for index in range(len(nodes)):
                        columns[index].append(values[index + 1])
            series = [{"name": f"V({node})", "values": values} for node, values in zip(nodes, columns) if values]
        elif data_file.exists() and req.analysis == "ac":
            columns = [[] for _ in nodes]
            for line in data_file.read_text(errors="ignore").splitlines():
                try:
                    values = [float(item) for item in line.split()]
                except ValueError:
                    continue
                if not values or not all(math.isfinite(v) for v in values):
                    continue
                x_values.append(values[0])
                if len(values) >= 1 + 2 * len(nodes):
                    for index in range(len(nodes)):
                        real, imag = values[1 + 2 * index:3 + 2 * index]
                        columns[index].append(math.hypot(real, imag))
                elif len(values) >= 1 + len(nodes):
                    for index in range(len(nodes)):
                        columns[index].append(abs(values[index + 1]))
            series = [{"name": f"|V({node})|", "values": values} for node, values in zip(nodes, columns) if values]
            # A second pass preserves phase as a separate, directly plottable trace.
            phase_columns = [[] for _ in nodes]
            for line in data_file.read_text(errors="ignore").splitlines():
                try: values = [float(item) for item in line.split()]
                except ValueError: continue
                if len(values) >= 1 + 2 * len(nodes):
                    for index in range(len(nodes)):
                        real, imag = values[1 + 2 * index:3 + 2 * index]
                        phase_columns[index].append(math.degrees(math.atan2(imag, real)))
            series.extend({"name": f"∠V({node}) (deg)", "values": values} for node, values in zip(nodes, phase_columns) if values)
        elif data_file.exists() and req.analysis == "dc":
            columns = [[] for _ in nodes]
            for line in data_file.read_text(errors="ignore").splitlines():
                try: values = [float(item) for item in line.split()]
                except ValueError: continue
                if not values or not all(math.isfinite(v) for v in values): continue
                x_values.append(values[0])
                payload = values[1:] if len(values) > len(nodes) else values
                for index in range(min(len(nodes), len(payload))): columns[index].append(payload[index])
            series = [{"name": f"V({node})", "values": values} for node, values in zip(nodes, columns) if values]

        return {"ok": True, "engine": "ngspice", "analysis": req.analysis, "samples": len(x_values),
                "time": x_values, "series": series, "log": log, "raw_available": data_file.exists()}


@app.get("/")
def home():
    return FileResponse(ROOT / "index.html")


app.mount("/", StaticFiles(directory=ROOT, html=True), name="static")
