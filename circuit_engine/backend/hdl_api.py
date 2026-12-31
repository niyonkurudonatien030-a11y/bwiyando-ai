"""Kubara HDL API (v0.11): parse, simulate, waveform, examples, mixed-signal.

Thin validating wrappers over :mod:`kubara.hdl` -- the same code path the CLI and the
tests call, so what the HDL editor shows is exactly what the kernel produced.  Sources
come from the request body: no file access, no directives that read the machine
(`` `include`` is refused by the parser itself, and length is capped here).
"""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from kubara.core.errors import KubaraError
from kubara.hdl import (EXAMPLE_TITLES, HDLError, examples, read_example, run_example,
                        simulate as hdl_simulate, top_module_of)
from kubara.hdl.parser import parse as hdl_parse
from kubara.hdl.elab import Design, elaborate

router = APIRouter(prefix="/api/hdl", tags=["hdl"])


class HdlRequest(BaseModel):
    source: str = Field(min_length=8, max_length=400_000)
    top: str = Field(default="", max_length=64)
    until: int = Field(default=100_000, ge=10, le=50_000_000)


class ExampleRequest(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    until: int = Field(default=4_000_000, ge=10, le=50_000_000)


class MixedRequest(BaseModel):
    hdl: str = Field(min_length=8, max_length=400_000)
    spice: str = Field(min_length=8, max_length=400_000)
    top: str = Field(default="", max_length=64)
    digital_out: dict[str, str] = Field(default_factory=dict, max_length=16)
    analog_in: dict[str, str] = Field(default_factory=dict, max_length=16)
    vdd: float = Field(default=3.3, gt=0.01, le=100.0)
    vth: float | None = Field(default=None, gt=0.01, le=100.0)
    tstop: float = Field(default=1e-3, gt=0, le=10.0)
    tstep: float = Field(default=1e-6, gt=0, le=1.0)
    rounds: int = Field(default=3, ge=1, le=6)
    jitter_tolerance: float = Field(default=1e-9, gt=0, le=1e-3)
    probes_extra: list[str] = Field(default_factory=list, max_length=16)


def _guard(action):
    try:
        return action()
    except (KubaraError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/health")
def health() -> dict:
    return {"ok": True, "capability": "hdl",
            "engines": ["verilog-subset", "event-driven-4state", "vcd", "svg-waves",
                        "mixed-signal-cosim"],
            "examples": sorted(examples()),
            "refused": ["generate", "specify", "`include", "`ifdef", "signed", "real",
                        "fork/join", "class", "DPI", "variable part-select x[i+:3]"]}


@router.post("/parse")
def route_parse(request: HdlRequest) -> dict:
    """Parse + elaboration diagnostics without running the kernel."""
    def action():
        program = hdl_parse(request.source)
        design = Design(program)                       # module table only
        top = request.top or top_module_of(program)    # elaborate to surface hierarchy/width
        inst = elaborate(design, top, until_ticks=request.until)   # errors honestly
        counts: dict[str, int] = {}

        def walk(node, depth):
            counts.setdefault(str(depth), 0)
            counts[str(depth)] += 1
            for child in node.children.values():
                walk(child, depth + 1)

        walk(inst, 0)
        return {"ok": True, "top": top,
                "modules": [m[1] for m in program[2]],
                "timescale": design.timescale[0] if design.timescale else None,
                "instances": sum(counts.values()), "per_depth": counts,
                "signals": _count_signals(inst), "warnings": collect_warnings(inst)}

    return _guard(action)


def collect_warnings(inst):
    out = list(inst.warnings)
    for child in inst.children.values():
        out.extend(collect_warnings(child))
    return out


def _count_signals(inst):
    return len(inst.signals) + sum(_count_signals(c) for c in inst.children.values())


@router.post("/sim")
def route_sim(request: HdlRequest) -> dict:
    """Full run: log, assertions, timing, VCD and SVG from the same kernel state."""
    def action():
        result = hdl_simulate(request.source, request.top or None, until=request.until)
        payload = result.to_json()
        payload["vcd"] = result.vcd
        payload["waveform_svg"] = result.svg
        return payload

    return _guard(action)


@router.get("/examples")
def route_examples() -> dict:
    return {"count": len(examples()),
            "examples": [{"name": name, "title": EXAMPLE_TITLES.get(name, name)}
                         for name in sorted(examples())]}


@router.get("/examples/{name}")
def route_example_source(name: str) -> dict:
    safe = "".join(ch for ch in name if ch.isalnum() or ch in "-_")
    if safe not in examples():
        raise HTTPException(404, f"no HDL example '{safe}'")
    from kubara.hdl import EXAMPLE_DIR
    import os
    extra_cir = os.path.join(EXAMPLE_DIR, safe + ".cir")
    return {"name": safe, "source": read_example(safe),
            "companion_cir": open(extra_cir, encoding="utf-8").read()
            if os.path.isfile(extra_cir) else None,
            "title": EXAMPLE_TITLES.get(safe, safe)}


@router.post("/example")
def route_example_run(request: ExampleRequest) -> dict:
    """Run a shipped self-checking example by name -- the acceptance route the UI uses."""
    def action():
        result = run_example(request.name, until=request.until)
        payload = result.to_json()
        payload["name"] = request.name
        payload["vcd"] = result.vcd[:400_000]
        payload["waveform_svg"] = result.svg
        return payload

    return _guard(action)


@router.post("/mixed")
def route_mixed(request: MixedRequest) -> dict:
    """Relaxation co-simulation; the full round history is returned, not just a verdict."""
    def action():
        from kubara.hdl.mixed import cosim
        if not request.digital_out and not request.analog_in:
            raise ValueError("co-simulation maps nothing in either direction: pass "
                             "digital_out={hdl_path: spice_node} and/or "
                             "analog_in={hdl_path: spice_node}")
        return cosim(request.hdl, request.spice, top=request.top or None,
                     digital_out=request.digital_out, analog_in=request.analog_in,
                     vdd=request.vdd, vth=request.vth, tstop=request.tstop,
                     tstep=request.tstep, rounds=request.rounds,
                     jitter_tolerance=request.jitter_tolerance,
                     probes_extra=request.probes_extra)

    return _guard(action)
