"""Kubara PCB API (v0.12): board build/layout checks + audited fab exports."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from kubara.core.errors import KubaraError
from kubara.pcb import run_pipeline
from kubara.pcb.stackup import PRESETS, target_width

router = APIRouter(prefix="/api/pcb", tags=["pcb"])


class BoardRequest(BaseModel):
    netlist: str = Field(min_length=8, max_length=400_000)
    width_mil: int = Field(default=2000, ge=200, le=20000)
    height_mil: int = Field(default=1400, ge=200, le=20000)
    footprints: dict[str, str] = Field(default_factory=dict, max_length=64)


class ZRequest(BaseModel):
    ohm: float = Field(gt=5, lt=200)
    preset: str = "2L-FR4"
    kind: str = Field(default="microstrip", pattern="^(microstrip|stripline)$")


def _guard(action):
    try:
        return action()
    except (KubaraError, ValueError, KeyError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/health")
def health() -> dict:
    return {"ok": True, "capability": "pcb",
            "stage": "v0.12 core: model+place+2L-route+DRC+Gerber/Excellon with "
                     "re-parse audit+impedance formulas",
            "not_yet": ["interactive canvas editing", "copper zones/pour",
                        "Gerber panelisation", "differential pairs", "testpoints"]}


@router.post("/layout")
def route_layout(request: BoardRequest) -> dict:
    def action():
        out = run_pipeline(request.netlist, width=request.width_mil,
                           height=request.height_mil,
                           footprints=request.footprints or None)
        payload = {"placement": out["placement"], "routing": out["routing"],
                   "drc": out["drc"], "svg": out["svg"], "clean": out["clean"]}
        return payload
    return _guard(action)


@router.post("/fabfiles")
def route_fabfiles(request: BoardRequest) -> dict:
    """Run the same audited export into memory and return EVERY file plus the audit —
    the audit re-parses these very strings, so what the browser downloads is verified."""
    def action():
        from kubara.pcb import build_and_layout
        from kubara.pcb import drill, gerber
        from kubara.pcb.export import LAYERS, audit_directory
        import hashlib, json, os, shutil, tempfile
        out = build_and_layout(request.netlist, width=request.width_mil,
                               height=request.height_mil,
                               footprints=request.footprints or None)
        board = out["board"]
        files = {name: gerber.render_layer(board, purpose)
                 for name, purpose in LAYERS.items()}
        files["drill.drl"] = drill.render(board)
        tmp = tempfile.mkdtemp(prefix="kubara-pcb-")
        try:
            for name, text in files.items():
                with open(os.path.join(tmp, name), "w", encoding="utf-8") as handle:
                    handle.write(text)
            audit = audit_directory(board, tmp, drill_name="drill.drl")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return {"files": {name: {"text": text,
                                 "sha256": hashlib.sha256(text.encode()).hexdigest()}
                          for name, text in files.items()},
                "audit": audit, "drc_errors": out["drc"]["errors"]}
    return _guard(action)


@router.post("/impedance")
def route_impedance(request: ZRequest) -> dict:
    if request.preset not in PRESETS:
        raise HTTPException(400, f"unknown preset; have {sorted(PRESETS)}")
    return _guard(lambda: target_width(request.ohm, request.preset, request.kind))
