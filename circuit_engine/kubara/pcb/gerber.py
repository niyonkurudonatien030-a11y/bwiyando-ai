"""kubara.pcb.gerber — RS-274X writer AND companion parser.

Writer format: inches, %FSLAX36Y36*% (coordinates = mils x 1000), LPD, no macros beyond
circle/rectangle apertures.  Every generated layer can be parsed back by parse() so the
export step re-audits its own output (counts + bbox) instead of trusting it.
"""
from __future__ import annotations

import re


class _Apertures:
    def __init__(self):
        self.order: list = []
        self.names: dict = {}

    def get(self, shape: str, a: int, b: int | None = None) -> str:
        key = (shape, a, b)
        if key not in self.names:
            name = f"D{10 + len(self.order)}"
            self.names[key] = name
            self.order.append((name, key))
        return self.names[key]

    def render(self):
        lines = []
        for name, (shape, a, b) in self.order:
            if shape == "C":
                lines.append(f"%ADD{name}C,{a / 1000.0:.6f}*%")
            else:
                lines.append(f"%ADD{name}R,{a / 1000.0:.6f}X{b / 1000.0:.6f}*%")
        return lines


def _xy(x: int, y: int) -> str:
    return f"X{x * 1000}Y{y * 1000}"


def render_layer(board, purpose: str) -> str:
    """purpose: 'copper-top','copper-bottom','mask-top','mask-bottom',
    'silk-top','silk-bottom','outline'."""
    ap = _Apertures()
    events: list[tuple] = []           # ("flash",name,x,y) | ("move",x,y) | ("draw",name,x,y)
    side = "top" if purpose.endswith("top") else "bottom"

    for part in board.parts.values():
        pside = "bottom" if part.bottom else "top"
        for (x, y, pad, _i) in part.pads():
            if purpose.startswith(("copper", "mask", "silk")) and pside != side \
                    and not (pad.drill and purpose.startswith(("copper", "mask"))):
                continue                     # plated holes have rings on both sides
            if purpose.startswith("copper"):
                name = ap.get("C", pad.w) if pad.shape == "round" \
                    else ap.get("R", pad.w, pad.h)
                events.append(("flash", name, x, y))
            elif purpose.startswith("mask"):
                grow = 8
                name = ap.get("C", pad.w + grow) if pad.shape == "round" \
                    else ap.get("R", pad.w + grow, pad.h + grow)
                events.append(("flash", name, x, y))
            elif purpose.startswith("silk") and pad.drill:
                name = ap.get("C", 6)                    # drill-centre dot silks
                events.append(("flash", name, x, y))
        if purpose.startswith("silk") and pside == side and part.ref.upper().startswith("D"):
            pads = part.pads()
            if len(pads) == 2:                           # cathode bar beside pad 2
                (ax, _ay, _p, _j), (kx, ky, kpad, _k) = pads
                bar = int(kx + (kpad.w // 2 + 10) * (1 if kx >= ax else -1))
                events.append(("move", bar, ky - 30))
                events.append(("draw", ap.get("C", 8), bar, ky + 30))
        if purpose.startswith("silk") and pside == side:  # outline-ish body marks
            name = ap.get("C", 6)
            for (x, y, _pad, _i) in part.pads():
                events.append(("flash", name, x, y))

    if purpose.startswith("copper") and board.vias:
        name = ap.get("C", board.rules.via_copper)
        events += [("flash", name, x, y) for (_net, x, y) in board.vias]
    if purpose.startswith("copper"):
        name = ap.get("C", board.rules.trace_width)
        for (_net, layer, x0, y0, x1, y1) in board.traces:
            if layer != side:
                continue
            events.append(("move", x0, y0))
            events.append(("draw", name, x1, y1))
    if purpose == "outline":
        name = ap.get("C", 10)
        corners = [(0, 0), (board.width, 0), (board.width, board.height),
                   (0, board.height), (0, 0)]
        events.append(("move", *corners[0]))
        events += [("draw", name, x, y) for (x, y) in corners[1:]]

    lines = [f"G04 Kubara v0.12 layer {purpose} *", "%FSLAX36Y36*%", "%MOIN*%", "%LPD*%",
             "G01*"]
    lines += ap.render()
    state = None
    for ev in events:
        if ev[0] == "move":
            lines.append(f"{_xy(ev[1], ev[2])}D02*")
            state = None
            continue
        _kind, name, x, y = ev
        if state != name:
            lines.append(f"{name}*")
            state = name
        lines.append(f"{_xy(x, y)}{'D01*' if ev[0] == 'draw' else 'D03*'}")
    lines.append("M02*")
    return "\n".join(lines) + "\n"


def parse(text: str) -> dict:
    """Re-read our RS-274X: aperture count, D01/D02/D03 counts, bbox in mils."""
    apertures = 0
    counts = {"flash": 0, "draw": 0, "move": 0}
    xs, ys = [], []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("%ADD"):
            apertures += 1
            continue
        m = re.match(r"X(-?\d+)Y(-?\d+)D(0[123])\*$", line)
        if m:
            xs.append(int(m.group(1)) // 1000)
            ys.append(int(m.group(2)) // 1000)
            counts[{"01": "draw", "02": "move", "03": "flash"}[m.group(3)]] += 1
    bbox = (min(xs), min(ys), max(xs), max(ys)) if xs else None
    return {"apertures": apertures, **counts, "bbox_mil": bbox}
