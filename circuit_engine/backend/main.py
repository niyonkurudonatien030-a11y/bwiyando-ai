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

import logging
import math
import re
import os
import sys
import shutil
import subprocess
import tempfile
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor, TimeoutError as FutureTimeout
from pathlib import Path, PurePosixPath
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)) if str(ROOT) not in sys.path else None
from kubara.core.errors import KubaraError                        # noqa: E402
from kubara.core.version import version as _component_version     # noqa: E402
from kubara.core.units import parse_value                         # noqa: E402
from backend.automation_api import router as automation_router    # noqa: E402
from backend.project_api import router as project_router          # noqa: E402
from backend.hdl_api import router as hdl_router                  # noqa: E402
from backend.pcb_api import router as pcb_router                  # noqa: E402
from backend.physics_api import router as physics_router          # noqa: E402
from backend.em_api import router as em_router                    # noqa: E402

app = FastAPI(title="Kubara Circuits API", version=_component_version())


# ---------------------------------------------------------------------------
# v0.16: the published file surface, compression and caching
#
# v0.15 and earlier mounted the *repository* at "/", so a GET could read every `.py` file,
# `tests/`, `docs/`, `benchmarks/`, `verification/`, the `.git` directory (`/.git/config` answered
# 200) and 12 MB of evidence PNGs.  Everything below is a deny-by-default replacement: the
# browser gets the pages, the assets those pages name, and the two data folders the UI links to.
# ---------------------------------------------------------------------------

#: Files a browser legitimately asks for, at the repository root only.
PAGE_SUFFIXES = {".html"}
ASSET_SUFFIXES = {".css", ".js", ".mjs", ".json", ".lib", ".svg", ".png", ".jpg", ".jpeg",
                  ".webp", ".ico", ".webmanifest"}
#: Root folders whose *data* the UI links to for download (``models/*.lib``, catalogue JSON).
PUBLISHED_DIRS: dict[str, set[str]] = {
    "models": ASSET_SUFFIXES | {".csv", ".txt"},
    "examples": ASSET_SUFFIXES | {".cir", ".v", ".verilog", ".kubproj", ".kubara", ".csv"},
}

#: How long each class of published file may be held.  Assets are un-versioned, and the site is
#: redeployed by pushing files, so the front-end budgets are deliberately short; pages are never
#: served stale (``no-cache`` still allows the ``ETag``/``If-None-Match`` 304 round that
#: ``StaticFiles`` answers, which the browser needs on every navigation).
CACHE_HTML = "no-cache, must-revalidate"
CACHE_ASSET = "public, max-age=120, must-revalidate"
CACHE_IMAGE = "public, max-age=600, must-revalidate"
CACHE_DATA = "public, max-age=3600, must-revalidate"
CACHE_API = "no-store"
IMAGE_SUFFIXES = {".svg", ".png", ".jpg", ".jpeg", ".webp", ".ico"}


def cache_class(relative: str) -> str | None:
    """The cache policy for a servable path, or ``None`` when the path must not be served.

    ``relative`` is the path *inside* the repository, already stripped of ``.``/``..`` by
    :meth:`StaticFiles.get_path`; it is re-checked here because that stripping is not a policy.
    """
    parts = [part for part in relative.split("/") if part not in ("", ".")]
    if not parts or any(part.startswith(".") or part == ".." for part in parts):
        return None                                            # dot-files, dot-dirs, traversal
    name = parts[-1]
    suffix = Path(name).suffix.lower()
    if len(parts) == 1:
        if suffix in PAGE_SUFFIXES:
            return CACHE_HTML
        if suffix in IMAGE_SUFFIXES:
            return CACHE_IMAGE
        if suffix in ASSET_SUFFIXES:
            return CACHE_ASSET
        return None
    if len(parts) >= 2 and parts[0] in PUBLISHED_DIRS:
        return CACHE_DATA if suffix in PUBLISHED_DIRS[parts[0]] else None
    return None


def is_publishable(relative: str) -> bool:
    """Whether a repository-relative path belongs to the published front-end surface."""
    return cache_class(relative) is not None


class PublishedFiles(StaticFiles):
    """``StaticFiles`` restricted to the published surface, with cache policy attached.

    Overriding :meth:`get_response` (rather than listing routes) keeps every behaviour the
    ``StaticFiles`` mount already provides for the allowed files: ``HEAD``, byte ranges, the
    ``ETag``/``Last-Modified`` pair and the 304 answers browsers depend on to revalidate pages.
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        relative = str(PurePosixPath(path.replace(os.sep, "/").lstrip("/"))) or "."
        policy = cache_class(relative)
        if policy is None:
            # Same shape as any other FastAPI refusal; no hint about what the path is.
            raise HTTPException(status_code=404, detail="Not found")
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = policy
        # ``Vary: Accept-Encoding`` is deliberately not set here: GZipMiddleware adds it on the
        # way out whenever it actually compresses, and adding it too duplicates the value.
        return response


class _BodyTooLarge(Exception):
    """Internal signal: the streamed body passed :attr:`TransportGuard.max_body_bytes`."""


class TransportGuard:
    """Pure-ASGI guard for the API: a streamed body ceiling and ``Cache-Control: no-store``.

    Not ``BaseHTTPMiddleware``: analyses stream, and buffering a multi-megabyte waveform just to
    add one header is the wrong trade on a 0.1 CPU / 512 MB instance (and breaks nothing here --
    this class only ever touches ``http.response.start`` headers).

    The body ceiling counts *received bytes*, not the advertised ``Content-Length``, because a
    chunked request has no ``Content-Length`` to trust and 512 MB is the limit that actually kills
    a free instance.
    """

    def __init__(self, app: ASGIApp, max_body_bytes: int = 8_000_000) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not str(scope.get("path", "")).startswith("/api/"):
            await self.app(scope, receive, send)
            return

        reason = self._declared_too_large(scope)
        if reason:
            await self._refuse(scope, receive, send, reason)
            return

        seen = 0
        responded = {"start": False}

        async def counting_receive() -> Message:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > self.max_body_bytes:
                    raise _BodyTooLarge
            return message

        async def send_policy(message: Message) -> None:
            if message["type"] == "http.response.start":
                responded["start"] = True
                headers = MutableHeaders(raw=list(message.get("headers") or []))
                headers.setdefault("Cache-Control", CACHE_API)
                headers.setdefault("X-Content-Type-Options", "nosniff")
                message = {**message, "headers": headers.raw}
            await send(message)

        try:
            await self.app(scope, counting_receive, send_policy)
        except _BodyTooLarge:
            if responded["start"]:
                raise                      # a response is already on the wire; do not write a second
            await self._refuse(scope, receive, send, f"the request body passed the "
                                                     f"{self.max_body_bytes // 1000} kB limit")

    def _declared_too_large(self, scope: Scope) -> str:
        declared = Headers(scope=scope).get("content-length")
        if declared and declared.strip().isdigit() and int(declared) > self.max_body_bytes:
            return f"Content-Length {declared} exceeds the {self.max_body_bytes // 1000} kB limit"
        return ""

    async def _refuse(self, scope: Scope, receive: Receive, send: Send, reason: str) -> None:
        from fastapi.responses import JSONResponse
        response = JSONResponse(
            {"detail": f"Request refused: {reason}. A netlist may be up to 400 kB and a project "
                       "document up to the same; split the work or raise KUBARA_MAX_BODY_BYTES "
                       "together with the instance plan."},
            status_code=413, headers={"Cache-Control": CACHE_API})
        await response(scope, receive, send)


app.add_middleware(TransportGuard,
                   max_body_bytes=int(os.environ.get("KUBARA_MAX_BODY_BYTES", "8000000")))
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=6)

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


# ---------------------------------------------------------------------------
# v0.16: free-tier execution envelope
#
# Measured on this build machine (2 cores, unthrottled) with ``kubara.engine.run``:
#
#   10 V / 1k / 1k divider, dc            0.23 ms   (1000 runs in 233 ms)
#   examples/native/05-rlc-ringing, tran,
#       tstop=10m tstep=1u   10 006 pts     5.78 s   -> ~1.7k reported points/s
#   the same tran at tstep=25u  3 673 pts   2.90 s   (the cost is dominated by device evaluations,
#                                                     not by the number of rows reported)
#   dc-sweep, 4 000 points                 0.86 s
#   dc-sweep, 200 000 points              23.1 s
#
# A Render *free* instance is 0.1 CPU, so read every one of those as "x ~10 and no better".  Render
# itself is not the timeout: its router allows an HTTP response up to ~100 minutes, and the
# familiar 30-second cut is Gunicorn's worker timeout, which this service does not use (uvicorn
# imposes no per-request deadline).  The budget here is therefore a *decency* budget -- a person is
# waiting on a phone -- and a fairness one, because the analysis holds the only CPU slot.
#
# The envelope bounds the *work a request may ask for* before it starts.  It never clamps a
# setting: a clamped ``max_steps`` would silently return a truncated waveform as though it were the
# run that was asked for, which is the exact failure mode the engine refuses elsewhere (see the
# ``truncated_before_stop`` record).  Over-budget requests get 413 naming the ceiling.
# ---------------------------------------------------------------------------

#: internal accepted-steps budget for one analysis (``max_steps`` is the engine's own ceiling)
ANALYSIS_MAX_STEPS = int(os.environ.get("KUBARA_MAX_STEPS", "200000"))
#: reported samples a transient may return (``tstop`` / ``tstep``)
ANALYSIS_MAX_REPORT_POINTS = int(os.environ.get("KUBARA_MAX_REPORT_POINTS", "100000"))
#: sweep points a single analysis may return
ANALYSIS_MAX_SWEEP_POINTS = int(os.environ.get("KUBARA_MAX_SWEEP_POINTS", "50000"))
#: wall-clock budget for one analysis; the client is answered with 504 instead of hanging
ANALYSIS_TIMEOUT_S = float(os.environ.get("KUBARA_ANALYSIS_TIMEOUT_S", "90"))
#: how many analyses may run at once.  Locally a machine has several cores, so two; a Render free
#: instance sets this to 1 in render.yaml, because 0.1 CPU is already shared by one.
ANALYSIS_SLOTS = max(1, int(os.environ.get("KUBARA_ANALYSIS_SLOTS", "2")))
#: how long a request may wait for a slot before it is told to retry
ANALYSIS_QUEUE_WAIT_S = float(os.environ.get("KUBARA_ANALYSIS_QUEUE_WAIT_S", "10"))

log = logging.getLogger("kubara.deploy")
_ENGINE_SLOTS = threading.Semaphore(ANALYSIS_SLOTS)
_ENGINE_POOL = ThreadPoolExecutor(max_workers=ANALYSIS_SLOTS, thread_name_prefix="kubara-run")

#: the numbers a 0.1 CPU instance completes inside its own budget (docs/GETTING_STARTED.md)
FREE_TIER_RECOMMENDED = ("free-tier budget: keep tstop/tstep <= "
                         f"{ANALYSIS_MAX_REPORT_POINTS} report points, sweep points <= "
                         f"{ANALYSIS_MAX_SWEEP_POINTS}, max_steps <= {ANALYSIS_MAX_STEPS}, "
                         f"and raise the ceiling in render.yaml only together with the instance plan")


def setting_number(value, fallback: float = 0.0) -> float:
    """Read a validated setting as a float (the validator already coerced it, this is defensive)."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def analysis_cost(analysis: str, settings: dict) -> tuple[int, str]:
    """The work a request is asking for, as ``(units, what_those_units_are)``.

    Deliberately a bound on the engine's own loop counters (accepted steps, sweep points), not a
    predicted duration: the predictor would be a guess about the caller's hardware.
    """
    if analysis == "tran":
        tstop = setting_number(settings.get("tstop"), 1.0)
        tstart = setting_number(settings.get("tstart"))
        tstep = setting_number(settings.get("tstep"))
        span = max(tstop - tstart, 0.0)
        grid = tstep if tstep > 0 else span / 400.0            # the engine's own default grid
        reports = int(span / grid) + 2 if grid > 0 else 1
        # Coupling is charged at 1x, because that is what was measured: on
        # examples/m2/06-selfheating-zener.cir a 1 001-point transient took 0.92 s at
        # thermal_passes=1, 8, 40 and 200 alike -- the electrothermal fixed point converges in one
        # pass when the bias point is stable, so `thermal_passes` is an upper bound on effort, not a
        # cost.  When it does iterate, KUBARA_ANALYSIS_TIMEOUT_S is the guard, not this estimate.
        return max(reports, 1), "tran steps"
    if analysis in ("ac", "dc-sweep", "param-sweep", "temp-sweep"):
        points = int(setting_number(settings.get("points")) or len(settings.get("values") or [])
                     or len(settings.get("temperatures") or [])
                     or len(settings.get("frequencies") or []))
        return max(points, 1), f"{analysis} points"
    return 1, f"{analysis} solve"


def enforce_analysis_budget(analysis: str, settings: dict) -> None:
    """Refuse an analysis whose own settings exceed the deployment's envelope, before solving."""
    units, label = analysis_cost(analysis, settings)
    if analysis == "tran" and int(setting_number(settings.get("max_steps"), ANALYSIS_MAX_STEPS)) \
            > ANALYSIS_MAX_STEPS:
        raise HTTPException(413, f"'max_steps' is above this deployment's limit of "
                                 f"{ANALYSIS_MAX_STEPS:,} internal steps. {FREE_TIER_RECOMMENDED}.")
    ceiling = (ANALYSIS_MAX_REPORT_POINTS if analysis == "tran"
               else ANALYSIS_MAX_SWEEP_POINTS if "sweep" in analysis or analysis == "ac"
               else ANALYSIS_MAX_STEPS)
    if units > ceiling:
        raise HTTPException(413, f"this analysis asks for {units:,} {label}, above this "
                                 f"deployment's limit of {ceiling:,}. {FREE_TIER_RECOMMENDED}.")


def run_engine(analysis: str, netlist: str, settings: dict, *, slot_label: str) -> tuple[object, float]:
    """Run one native analysis inside the execution envelope; returns ``(result, wall_milliseconds)``.

    The analysis is submitted to a pool of ``KUBARA_ANALYSIS_SLOTS`` workers (1 on a free instance):
    on 0.1 CPU a second concurrent transient does not double throughput, it halves both, and two big
    waveforms in memory at once is how 512 MB gets eaten.  A request that finds every slot taken
    waits ``KUBARA_ANALYSIS_QUEUE_WAIT_S`` and is then refused with 503 + ``Retry-After``, because a
    queue that never empties is how one big analysis turns into ten silent failures.  A run that
    outlives ``KUBARA_ANALYSIS_TIMEOUT_S`` answers 504 with the setting to lower -- pure Python
    cannot be preempted, so the abandoned run finishes inside its own worker and the slot is freed by
    its completion callback, which is also why a late answer cannot release the slot twice.

    Nothing on this path modifies the request: an admitted analysis is handed to the engine exactly
    as submitted, which ``tests/test_v16_deploy.py`` checks against ``kubara.engine.run`` directly.
    """
    enforce_analysis_budget(analysis, settings)
    if not _ENGINE_SLOTS.acquire(timeout=ANALYSIS_QUEUE_WAIT_S):
        raise HTTPException(503, f"{slot_label}: {ANALYSIS_SLOTS} analysis slot(s) are busy on this "
                                 "instance. Retry shortly, or raise KUBARA_ANALYSIS_SLOTS together "
                                 "with the instance plan.",
                            headers={"Retry-After": "5"})
    released = threading.Event()

    def release(_future: Future) -> None:
        if not released.is_set():
            released.set()
            _ENGINE_SLOTS.release()

    from kubara.engine import run as native_run           # lazy: keeps the import path honest
    started = time.perf_counter()
    try:
        future = _ENGINE_POOL.submit(native_run, netlist, analysis, **(settings or {}))
    except BaseException:
        _ENGINE_SLOTS.release()
        raise
    future.add_done_callback(release)
    try:
        result = future.result(timeout=ANALYSIS_TIMEOUT_S)
    except (FutureTimeout, TimeoutError) as exc:
        future.cancel()
        raise HTTPException(504, f"analysis exceeded this deployment's "
                                 f"{ANALYSIS_TIMEOUT_S:g}-second budget and was abandoned; the "
                                 "engine cannot be preempted, so the run finishes in the "
                                 f"background and the slot frees when it does. {FREE_TIER_RECOMMENDED}."
        ) from exc
    except MemoryError as exc:                        # 512 MB box: say so, do not die
        raise HTTPException(507, "the analysis needed more memory than this instance has. "
                                 f"Reduce it: {FREE_TIER_RECOMMENDED}.") from exc
    elapsed = (time.perf_counter() - started) * 1000.0
    if elapsed > ANALYSIS_TIMEOUT_S * 500.0:               # more than half the budget consumed
        log.warning("%s used %.0f ms of the %.0f s analysis budget (%s); raise "
                    "KUBARA_ANALYSIS_TIMEOUT_S with the instance plan, or shorten the analysis",
                    slot_label, elapsed, ANALYSIS_TIMEOUT_S, analysis)
    return result, elapsed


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
                except KubaraError as exc:
                    # The engine's own words, converted into a validation error.  Re-raising the
                    # KubaraError raw (as 0.15 did) escaped the validator, so `tstop: "banana"`
                    # answered a bare 500 with no reason in it -- measured before this line changed.
                    raise ValueError(str(exc)) from exc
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

    v0.16: the run happens inside :func:`run_engine`, which bounds the work a request may ask for
    *before* solving and answers 413 / 503 / 504 with a reason instead of letting one over-sized
    analysis hold the only CPU slot of a free instance while a person watches a spinner (Render's own
    response limit is far above any reasonable analysis -- the guard is for the user and the box, not
    for the router).  An admitted analysis is passed to the engine unmodified: nothing here clamps a
    setting, because a clamped ``tstop`` would silently return a different waveform than the one that
    was asked for.
    """
    try:
        result, _elapsed = run_engine(req.analysis, req.netlist, req.settings,
                                      slot_label="/api/engine/analyze")
    except HTTPException:
        raise
    except KubaraError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:                             # noqa: BLE001 - never leak a traceback
        raise HTTPException(500, f"{type(exc).__name__}: {exc}") from exc
    payload = result.to_json()
    payload["native"] = True
    return payload


class ToleranceRequest(BaseModel):
    netlist: str = Field(min_length=5, max_length=20_000)
    parameters: list[dict] = Field(min_length=1, max_length=32)
    probe: str = Field(min_length=1, max_length=64)
    samples: int = Field(default=200, ge=8, le=500)
    seed: int = Field(default=20261230, ge=0, le=2**31 - 1)
    distribution: Literal["uniform", "gaussian"] = "uniform"
    spec: list[float] | None = Field(default=None, min_length=2, max_length=2)

    @field_validator("netlist")
    @classmethod
    def validate_netlist(cls, value: str) -> str:
        return EngineRequest.validate_netlist(value)


@app.post("/api/studies/monte-carlo")
def studies_monte_carlo(req: ToleranceRequest):
    """DC Monte Carlo over part tolerances, inside the same execution envelope as one analysis."""
    from kubara.automation import Parameter, monte_carlo
    if not _ENGINE_SLOTS.acquire(timeout=ANALYSIS_QUEUE_WAIT_S):
        raise HTTPException(503, "the analysis slot is busy; retry shortly", headers={"Retry-After": "5"})

    def work():
        parameters = [Parameter(str(p["ref"]), parse_value(str(p["nominal"])),
                                min(100.0, max(0.0, float(p.get("tolerance_pct", 5.0)))))
                      for p in req.parameters]
        spec = {req.probe: (req.spec[0], req.spec[1])} if req.spec else None
        return monte_carlo(req.netlist, parameters, [req.probe], samples=req.samples,
                           seed=req.seed, distribution=req.distribution, spec=spec)

    try:
        future = _ENGINE_POOL.submit(work)
    except BaseException:
        _ENGINE_SLOTS.release()
        raise
    future.add_done_callback(lambda _f: _ENGINE_SLOTS.release())
    try:
        out = future.result(timeout=ANALYSIS_TIMEOUT_S)
    except (FutureTimeout, TimeoutError) as exc:
        raise HTTPException(504, "the study exceeded this deployment's time budget; use fewer "
                                 "samples or a smaller circuit") from exc
    except (KubaraError, KeyError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"statistics": out["statistics"][req.probe], "yield": out["yield"].get(req.probe),
            "values": [d["values"][req.probe] for d in out["draws"]],
            "samples": out["samples"], "seed": out["seed"], "distribution": out["distribution"]}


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
        result, _elapsed = run_engine(req.analysis, netlist, settings,
                                      slot_label="/api/engine/thermal")
    except HTTPException:
        raise
    except KubaraError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:                             # noqa: BLE001
        raise HTTPException(500, f"{type(exc).__name__}: {exc}") from exc
    payload = result.to_json()
    payload["thermal_mode"] = "coupled"
    return payload


@app.post("/api/engine/temperature-sweep")
def engine_temperature_sweep(req: TemperatureSweepRequest):
    """Sweep temperature as an input (mode ``sweep``) -- distinct from self-heating.

    Every point is a whole inner analysis, so the budget is charged ``points x inner steps``:
    a 200-point sweep of a 10 000-point transient is two million steps, whatever each point costs
    individually.
    """
    settings = dict(req.settings)
    if req.temperatures:
        settings["temperatures"] = req.temperatures
        count = len(req.temperatures)
    else:
        settings.update({"start": req.start, "stop": req.stop, "points": req.points})
        count = req.points
    if req.tstop:
        settings["tstop"] = req.tstop
    if req.tstep:
        settings["tstep"] = req.tstep
    if req.probes:
        settings["probes"] = req.probes
    settings["inner_analysis"] = req.analysis
    inner, label = analysis_cost(req.analysis, settings)
    total = inner * count
    try:
        if total > ANALYSIS_MAX_STEPS:
            raise HTTPException(413, f"this temp-sweep is {count} temperature points x {inner} "
                                     f"{label} = {total:,} units of work, above this deployment's "
                                     f"budget of {ANALYSIS_MAX_STEPS:,}. {FREE_TIER_RECOMMENDED}.")
        result, _elapsed = run_engine("temp-sweep", req.netlist, settings,
                                      slot_label="/api/engine/temperature-sweep")
    except HTTPException:
        raise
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

    if re.search(r"(?im)^\s*\.model\s+\S+\s+(OPAMP|TIMER555|LOGIC|MOTOR)\b", req.netlist):
        raise HTTPException(400, "This circuit uses Kubara-native models (op-amp, 555, logic or "
                                 "motor) that ngspice cannot read. Choose the Kubara engine.")
    stop = safe_value(req.stop)
    step = safe_value(req.step)
    nodes = extract_nodes(req.netlist)
    if req.analysis == "tran":
        control = f"tran {step} {stop}"
        vectors = " ".join(f"v({node})" for node in nodes)
        output_path = "tran-data.txt"
        # wr_singlescale already writes the scale first; naming it again shifts every column by one
        write_command = f"wrdata {output_path} {vectors}" if vectors else ""
    elif req.analysis == "ac":
        # For AC: step is the start frequency and stop is the end frequency.
        control = f"ac dec 40 {step} {stop}"
        output_path = "ac-data.txt"
        # AC vectors are complex; ngspice writes real/imaginary columns.
        vectors = " ".join(f"v({node})" for node in nodes)
        write_command = f"wrdata {output_path} {vectors}" if vectors else ""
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
        if req.analysis == "op":           # the printed table is the only op result
            commands.append("print all")
        commands.extend([".endc", ".end"])
        cir.write_text("* Kubara run\n" + base + "\n" + "\n".join(commands) + "\n", encoding="utf-8")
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


#: The published surface, built once and used by both the ``/`` route and the mount below, so the
#: studio page and its ``.html`` twin answer with the same ETag, the same 304 behaviour and the
#: same cache policy.  Mounted last: every ``/api/...`` route above keeps its exact path, shape and
#: precedence, and ``html=True`` is what turns ``If-None-Match`` into a 304 instead of a re-download.
PUBLISHED = PublishedFiles(directory=ROOT, html=True)


@app.get("/")
async def home(request: Request):
    """The schematic studio. Served through the surface so revalidation works on ``/`` too."""
    return await PUBLISHED.get_response("index.html", request.scope)


app.mount("/", PUBLISHED, name="static")
