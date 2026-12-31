"""kubara.pcb.export — write fab files, then audit them by RE-PARSING (never trust)."""
from __future__ import annotations

import hashlib
import json
import os

from . import drill, gerber

LAYERS = {"cu-top.gtl": "copper-top", "cu-bot.gbl": "copper-bottom",
          "mask-top.gts": "mask-top", "mask-bot.gbs": "mask-bottom",
          "silk-top.gto": "silk-top", "silk-bot.gbo": "silk-bottom",
          "outline.gmk": "outline"}


def export(board, directory: str, *, drill_name: str = "drill.drl") -> dict:
    os.makedirs(directory, exist_ok=True)
    files = {}
    for fname, purpose in LAYERS.items():
        text = gerber.render_layer(board, purpose)
        _write(directory, fname, text)
        files[fname] = text
    dtext = drill.render(board)
    _write(directory, drill_name, dtext)
    files[drill_name] = dtext
    manifest = {"board_mil": [board.width, board.height],
                "files": {name: {"bytes": len(text),
                                 "sha256": hashlib.sha256(text.encode()).hexdigest()}
                          for name, text in sorted(files.items())}}
    _write(directory, "manifest.json", json.dumps(manifest, indent=2))
    audit = audit_directory(board, directory, drill_name=drill_name)
    _write(directory, "audit.json", json.dumps(audit, indent=2))
    return {"written": sorted(files) + ["manifest.json", "audit.json"], "audit": audit}


def _write(directory, name, text):
    with open(os.path.join(directory, name), "w", encoding="utf-8") as handle:
        handle.write(text)


def audit_directory(board, directory: str, *, drill_name="drill.drl") -> dict:
    """Every artefact is read back; mismatches FAIL the audit loudly."""
    problems = []
    info = {}
    expected_pads = {(ref, i, "top" if not board.parts[ref].bottom else "bottom")
                     for (ref, i) in _pad_ids(board)}
    cu_expect = sum(1 for (_r, _i, side) in expected_pads)
    for fname, purpose in LAYERS.items():
        path = os.path.join(directory, fname)
        if not os.path.isfile(path):
            problems.append(f"missing {fname}")
            continue
        parsed = gerber.parse(open(path).read())
        info[fname] = parsed
        if parsed["bbox_mil"] is None and not purpose == "outline":
            continue
        if parsed["bbox_mil"] and purpose.startswith(("copper", "mask", "silk")):
            x0, y0, x1, y1 = parsed["bbox_mil"]
            if x0 < 0 or y0 < 0 or x1 > board.width or y1 > board.height:
                problems.append(f"{fname}: geometry {parsed['bbox_mil']} outside board "
                                f"{[board.width, board.height]}")
        if purpose == "copper-top":
            got = parsed["flash"]
            want_top = sum(1 for (_r, _i, side) in expected_pads if side == "top")
            if got != want_top:
                problems.append(f"cu-top flashes {got} != top pads {want_top}")
        if purpose == "copper-bottom":
            want_bot = sum(1 for (_r, _i, side) in expected_pads if side == "bottom")
            if parsed["flash"] != want_bot:
                problems.append(f"cu-bot flashes {parsed['flash']} != bottom pads "
                                f"{want_bot}")
    dpath = os.path.join(directory, drill_name)
    if not os.path.isfile(dpath):
        problems.append("missing drill file")
    else:
        d = drill.parse(open(dpath).read())
        info[drill_name] = d
        drilled = sum(1 for part in board.parts.values()
                      for (_x, _y, pad, _i) in part.pads() if pad.drill)
        if d["holes"] != drilled:
            problems.append(f"drill holes {d['holes']} != drilled pads {drilled}")
    return {"ok": not problems, "problems": problems, "artefacts": info}


def _pad_ids(board):
    for ref, part in board.parts.items():
        for (_x, _y, pad, i) in part.pads():
            yield (ref, i)
