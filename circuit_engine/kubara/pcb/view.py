"""kubara.pcb.view — SVG board rendering straight from the model (no charting library).

Bottom copper is drawn under top copper with transparency; DRC findings are drawn as
red rings at their coordinates, because a checker whose output you cannot see will be
ignored by Friday.
"""
from __future__ import annotations


def render_svg(board, drc=None, width_px: int = 760) -> str:
    scale = width_px / board.width
    vh = board.height * scale
    p = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{int(width_px)}" '
         f'height="{int(vh)}" viewBox="0 0 {board.width} {board.height}" '
         f'font-family="monospace">']
    p.append(f'<rect x="0" y="0" width="{board.width}" height="{board.height}" '
             'fill="#124d3b" stroke="#a4cbb9" stroke-width="6"/>')

    def segs(layer):
        for (net, lay, x0, y0, x1, y1) in board.traces:
            if lay != layer:
                continue
            col = "#4dd08a" if layer == "top" else "#4d9dd0"
            p.append(f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y1}" stroke="{col}" '
                     f'stroke-width="{board.rules.trace_width}" stroke-linecap="round" '
                     f'opacity="{0.85 if layer == "top" else 0.7}"/>')
    segs("bottom")
    segs("top")
    for (_n, x, y) in board.vias:
        p.append(f'<circle cx="{x}" cy="{y}" r="{board.rules.via_copper / 2}" '
                 'fill="#0d1520" stroke="#f0b429" stroke-width="3"/>')
    for part in board.parts.values():
        pads = part.pads()
        for (x, y, pad, _i) in pads:
            if pad.shape == "round":
                p.append(f'<circle cx="{x}" cy="{y}" r="{pad.w / 2}" fill="#d8c48a"/>')
                p.append(f'<circle cx="{x}" cy="{y}" r="{pad.drill / 2}" fill="#0d1520"/>')
            else:
                p.append(f'<rect x="{x - pad.w / 2}" y="{y - pad.h / 2}" width="{pad.w}" '
                         f'height="{pad.h}" rx="4" fill="#d8c48a"/>')
        if part.ref.upper().startswith("D") and len(pads) == 2:
            (ax, ay, _p, _j), (kx, ky, kpad, _k) = pads
            bar = kx + (kpad.w / 2 + 10) * (1 if kx >= ax else -1)
            p.append(f'<line x1="{bar}" y1="{ky - 30}" x2="{bar}" y2="{ky + 30}" '
                     'stroke="#e7eff8" stroke-width="8"/>')
        xs = [q[0] for q in pads]
        ys = [q[1] for q in pads]
        p.append(f'<text x="{sum(xs) / len(xs)}" y="{min(ys) - 18}" fill="#e7eff8" '
                 f'font-size="42" text-anchor="middle">{part.ref}</text>')
    if drc:
        for f in drc.get("findings", []):
            x, y = (f["where"] + [0, 0])[:2]
            p.append(f'<circle cx="{x}" cy="{y}" r="26" fill="none" stroke="#ef6b6b" '
                     'stroke-width="6"/>')
    p.append("</svg>")
    return "".join(p)
