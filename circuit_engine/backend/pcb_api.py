"""Kubara PCB API (v0.12): board build/layout checks + audited fab exports."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from kubara.core.errors import KubaraError
from kubara.pcb.stackup import PRESETS, target_width

router = APIRouter(prefix="/api/pcb", tags=["pcb"])


class BoardRequest(BaseModel):
    netlist: str = Field(min_length=8, max_length=400_000)
    width_mil: int = Field(default=2000, ge=200, le=20000)
    height_mil: int = Field(default=1400, ge=200, le=20000)
    footprints: dict[str, str] = Field(default_factory=dict, max_length=64)


class HandRoutedRequest(BoardRequest):
    """A board whose copper the user drew.  Omit both lists to use the auto-router."""
    traces: list[tuple[str, str, int, int, int, int]] | None = Field(default=None, max_length=2000)
    vias: list[tuple[str, int, int]] | None = Field(default=None, max_length=500)


def _board(request: "HandRoutedRequest") -> dict:
    """Place deterministically, then take the caller's copper (or auto-route) and check it."""
    from kubara.pcb import build_and_layout, board_from_netlist, drc
    from kubara.pcb.place import PlacementError, place
    size = {"width": request.width_mil, "height": request.height_mil,
            "footprints": request.footprints or None}
    try:
        if request.traces is None and request.vias is None:
            return build_and_layout(request.netlist, **size)
        board = board_from_netlist(request.netlist, **size)
        placement = place(board)
    except PlacementError as exc:
        raise ValueError(str(exc)) from exc
    for net, layer, x0, y0, x1, y1 in request.traces or []:
        if net not in board.nets or layer not in ("top", "bottom"):
            raise ValueError(f"track on unknown net '{net}' or layer '{layer}'")
        if not (0 <= x0 <= board.width and 0 <= x1 <= board.width
                and 0 <= y0 <= board.height and 0 <= y1 <= board.height):
            raise ValueError(f"track on net '{net}' leaves the board")
        board.traces.append((net, layer, x0, y0, x1, y1))
    for net, x, y in request.vias or []:
        if net not in board.nets or not (0 <= x <= board.width and 0 <= y <= board.height):
            raise ValueError(f"via on unknown net '{net}' or off the board")
        board.vias.append((net, x, y))
    return {"board": board, "placement": placement, "drc": drc.run(board),
            "routing": {"manual": True, "traces": len(board.traces), "vias": len(board.vias)}}


def _geometry(board) -> dict:
    """The board as data, so the browser can draw it and let the user route on it."""
    from kubara.pcb.drc import _rect, open_nets, pad_layers
    net_of = {(ref, i): name for name, net in board.nets.items() for ref, i in net.pins}
    pads = []
    for ref, part in board.parts.items():
        for x, y, pad, i in part.pads():
            x0, y0, x1, y1 = _rect(x, y, pad, part.rot)
            pads.append({"ref": ref, "pin": i + 1, "x": x, "y": y, "w": x1 - x0, "h": y1 - y0,
                         "round": pad.shape == "round", "drill": pad.drill,
                         "layers": list(pad_layers(part, pad)), "net": net_of.get((ref, i))})
    return {"width": board.width, "height": board.height, "pads": pads,
            "traces": board.traces, "vias": board.vias,
            "nets": [n for n, net in board.nets.items() if len(net.pins) > 1],
            "open_nets": open_nets(board),
            "trace_width": board.rules.trace_width, "via_copper": board.rules.via_copper}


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
            "not_yet": ["copper zones/pour",
                        "Gerber panelisation", "differential pairs", "testpoints"]}


@router.post("/layout")
def route_layout(request: HandRoutedRequest) -> dict:
    def action():
        from kubara.pcb.view import render_svg
        out = _board(request)
        board = out["board"]
        payload = {"placement": out["placement"], "routing": out["routing"],
                   "drc": out["drc"], "svg": render_svg(board, out["drc"]),
                   "clean": out["drc"]["clear"] and not _geometry(board)["open_nets"],
                   "board": _geometry(board),
                   "unverified_pinout": getattr(board, "audit_unverified_pinout", [])}
        return payload
    return _guard(action)


@router.post("/fabfiles")
def route_fabfiles(request: HandRoutedRequest) -> dict:
    """Run the same audited export into memory and return EVERY file plus the audit —
    the audit re-parses these very strings, so what the browser downloads is verified."""
    def action():
        from kubara.pcb import drill, gerber
        from kubara.pcb.export import LAYERS, audit_directory
        import hashlib, json, os, shutil, tempfile
        out = _board(request)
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
                "audit": audit, "drc_errors": out["drc"]["errors"],
                "open_nets": _geometry(board)["open_nets"]}
    return _guard(action)


@router.post("/impedance")
def route_impedance(request: ZRequest) -> dict:
    if request.preset not in PRESETS:
        raise HTTPException(400, f"unknown preset; have {sorted(PRESETS)}")
    return _guard(lambda: target_width(request.ohm, request.preset, request.kind))
