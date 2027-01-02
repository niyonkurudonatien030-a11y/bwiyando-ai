"""kubara.pcb.drill — Excellon-2 writer + companion parser for the audit.

One plated tool per distinct drill diameter, holes at pad centres in INCH format
(METRIC omitted for determinism).  parse() re-reads the file so export can assert the
hole count equals the drilled-pad count — an unverifiable drill file is a scrap board.
"""
from __future__ import annotations

import re


def render(board) -> str:
    tools: dict[int, str] = {}
    holes = []
    for part in board.parts.values():
        for (x, y, pad, _i) in part.pads():
            if not pad.drill:
                continue
            if pad.drill not in tools:
                tools[pad.drill] = f"T{len(tools) + 1:02d}"
            holes.append((pad.drill, x, y))
    for _net, x, y in board.vias:
        if board.rules.via_drill not in tools:
            tools[board.rules.via_drill] = f"T{len(tools) + 1:02d}"
        holes.append((board.rules.via_drill, x, y))
    lines = ["M48", "INCH,TZ", "; plated through holes — Kubara v0.12"]
    for dia, name in sorted(tools.items(), key=lambda kv: int(kv[1][1:])):
        lines.append(f"{name}C{dia / 1000.0:.4f}")
    lines.append("M71")
    lines.append("%")
    current = None
    for dia, x, y in holes:
        tool = tools[dia]
        if tool != current:
            lines.append(tool)
            current = tool
        lines.append(f"X{int(round(x))}Y{int(round(y))}")   # mils in INCH,TZ = thousandths
    lines.append("M30")
    return "\n".join(lines) + "\n"


def parse(text: str) -> dict:
    tools = {}
    holes = []
    current = None
    in_table = False
    for raw in text.splitlines():
        line = raw.strip()
        if line == "M48":
            in_table = True
            continue
        if line == "%":
            in_table = False
            continue
        if line == "M30":
            break
        m = re.match(r"T(\d{2})C([\d.]+)", line)
        if m and in_table:
            tools["T" + m.group(1)] = float(m.group(2)) * 1000
            continue
        m = re.match(r"T(\d{2})$", line)
        if m:
            current = "T" + m.group(1)
            continue
        m = re.match(r"X(-?\d+)Y(-?\d+)$", line)
        if m:
            holes.append((current, int(m.group(1)), int(m.group(2))))
    return {"tools": len(tools), "holes": len(holes),
            "tool_sizes_mil": sorted(tools.values()),
            "plated_only_assumed": True}
