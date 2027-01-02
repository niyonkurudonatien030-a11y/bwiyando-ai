"""kubara/pcb.drc — geometry DRC independent of placer/router.

Findings carry rule, want/got mils and coordinates; distances are computed from
transformed pad rectangles and trace segments only.  A planted violation MUST show up at
a hand-computed location (tests do exactly that), so "clear" is evidence, not decoration.
"""
from __future__ import annotations

from .geometry import (point_segment_distance, rect_center_distance_to_segment,
                       segment_distance)


def _pads(board):
    for part in board.parts.values():
        for (px, py, pad, index) in part.pads():
            yield part.ref, index, px, py, pad


def _rect(px, py, pad, rot=0):
    w, h = pad.w, pad.h or pad.w
    if pad.shape == "round":
        h = w
    if rot % 2:
        w, h = h, w
    return (px - w // 2, py - h // 2, px + w // 2, py + h // 2)


def pad_layers(part, pad) -> tuple:
    """A drilled pad is plated through; a surface-mount pad exists on its own side only."""
    if pad.drill:
        return ("top", "bottom")
    return ("bottom",) if part.bottom else ("top",)


def _edge_gap(a, b):
    dx = max(a[0] - b[2], b[0] - a[2], 0)
    dy = max(a[1] - b[3], b[1] - a[3], 0)
    return (dx * dx + dy * dy) ** 0.5


def run(board) -> dict:
    rules = board.rules
    findings = []
    pads = list(_pads(board))

    def add(rule, want, got, where, message, severity="error"):
        findings.append({"rule": rule, "want_mil": want, "got_mil": round(float(got), 2),
                         "where": [int(w) for w in where], "message": message,
                         "severity": severity})

    # 1. copper-to-copper (pad rects; same-part neighbours included, as fabs do)
    for i in range(len(pads)):
        for j in range(i + 1, len(pads)):
            r1 = _rect(pads[i][2], pads[i][3], pads[i][4], board.parts[pads[i][0]].rot)
            r2 = _rect(pads[j][2], pads[j][3], pads[j][4], board.parts[pads[j][0]].rot)
            gap = _edge_gap(r1, r2)
            if gap < rules.pad_to_pad:
                add("pad-to-pad-clearance", rules.pad_to_pad, gap,
                    [pads[i][2], pads[i][3]],
                    f"{pads[i][0]} pin{pads[i][1]} / {pads[j][0]} pin{pads[j][1]} copper "
                    f"{gap:.1f} mil < {rules.pad_to_pad}")
    # 2. hole-to-hole and hole-to-edge
    holes = [(ref, x, y, pad.drill) for (ref, _i, x, y, pad) in pads if pad.drill]
    for i in range(len(holes)):
        for j in range(i + 1, len(holes)):
            r1, x1, y1, d1 = holes[i]
            r2, x2, y2, d2 = holes[j]
            edge = ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5 - (d1 + d2) / 2
            if edge < rules.drill_to_drill:
                add("drill-to-drill", rules.drill_to_drill, edge, [x1, y1],
                    f"holes {r1}/{r2} edges {edge:.1f} mil < {rules.drill_to_drill}")
    for ref, x, y, d in holes:
        edge = min(x, y, board.width - x, board.height - y) - d / 2
        if edge < rules.edge_clearance:
            add("drill-to-edge", rules.edge_clearance, edge, [x, y],
                f"hole in {ref} {edge:.1f} mil from board edge")
    # 3. annular ring
    for ref, _i, x, y, pad in pads:
        if pad.drill:
            ring = min(pad.w if pad.shape == "round" else min(pad.w, pad.h),
                       pad.w, pad.h if pad.h else pad.w) - pad.drill
            ring = (ring if pad.shape == "round" else min(pad.w, pad.h) - pad.drill) / 2
            if ring < 4:
                add("annular-ring", 4, ring, [x, y],
                    f"{ref} ring {ring:.1f} mil (drill {pad.drill})")
    # 4. routed copper: clearance against FOREIGN copper only (same net may touch)
    half = rules.trace_width / 2
    via_r = rules.via_copper / 2
    net_of = {(ref, index): name for name, net in board.nets.items() for ref, index in net.pins}
    copper = [(ref, index, net_of.get((ref, index)), _rect(x, y, pad, board.parts[ref].rot),
               pad_layers(board.parts[ref], pad), x, y) for ref, index, x, y, pad in pads]
    traces, vias = list(board.traces), list(board.vias)

    def close(rule, want, gap, where, what):
        if gap < want:
            kind = "SHORT" if gap <= 0 else f"{gap:.1f} mil apart"
            add(rule, want, gap, where, f"{what}: {kind}")

    for i, (net, layer, x0, y0, x1, y1) in enumerate(traces):
        for ref, index, other, rect, layers, px, py in copper:
            if other != net and layer in layers:
                gap = rect_center_distance_to_segment(*rect, x0, y0, x1, y1) - half
                close("trace-to-pad", rules.pad_clearance, gap, [px, py],
                      f"net {net} track vs {ref} pin {index + 1}")
        for nb, lb, bx0, by0, bx1, by1 in traces[i + 1:]:
            if lb == layer and nb != net:
                gap = segment_distance(x0, y0, x1, y1, bx0, by0, bx1, by1) - rules.trace_width
                close("trace-to-trace", rules.clearance, gap, [x0, y0], f"nets {net}/{nb}")
        edge = min(x0, x1, board.width - x0, board.width - x1,
                   y0, y1, board.height - y0, board.height - y1) - half
        close("copper-to-edge", rules.edge_clearance, edge, [x0, y0], f"net {net} track vs edge")
    for i, (net, x, y) in enumerate(vias):
        for ref, index, other, rect, _layers, px, py in copper:
            if other != net:
                gap = rect_center_distance_to_segment(*rect, x, y, x, y) - via_r
                close("via-to-pad", rules.clearance, gap, [x, y],
                      f"net {net} via vs {ref} pin {index + 1}")
        for nb, _layer, bx0, by0, bx1, by1 in traces:
            if nb != net:
                gap = point_segment_distance(x, y, bx0, by0, bx1, by1) - via_r - half
                close("via-to-trace", rules.clearance, gap, [x, y], f"nets {net}/{nb}")
        for nb, bx, by in vias[i + 1:]:
            if nb != net:
                gap = ((x - bx) ** 2 + (y - by) ** 2) ** 0.5 - rules.via_copper
                close("via-to-via", rules.clearance, gap, [x, y], f"nets {net}/{nb}")
        edge = min(x, y, board.width - x, board.height - y) - via_r
        close("copper-to-edge", rules.edge_clearance, edge, [x, y], f"net {net} via vs edge")
    # 5. connectivity from the copper itself (router success is not trusted)
    if traces:
        for name in open_nets(board):
            add("connectivity", 1, 0, [0, 0], f"net {name} is not fully connected")
    errors = [f for f in findings if f["severity"] == "error"]
    return {"pad_count": len(pads), "findings": findings,
            "errors": len(errors), "clear": not errors,
            "rules": {"pad_to_pad": rules.pad_to_pad, "clearance": rules.clearance,
                      "pad_clearance": rules.pad_clearance,
                      "drill_to_drill": rules.drill_to_drill,
                      "edge_clearance": rules.edge_clearance}}


def open_nets(board) -> list:
    """Nets whose pins are not all joined by copper.  Layers meet only at a via or a drilled
    pad, so a track that changes side without one is (correctly) reported as open."""
    rules = board.rules
    result = []
    for name, net in board.nets.items():
        if len(net.pins) < 2:
            continue
        segs = [(layer, x0, y0, x1, y1) for n, layer, x0, y0, x1, y1 in board.traces if n == name]
        vias = [(x, y) for n, x, y in board.vias if n == name]
        pins = []
        for ref, index in net.pins:
            part = board.parts[ref]
            x, y, pad = board.pad_at(ref, index)
            pins.append((_rect(x, y, pad, part.rot), pad_layers(part, pad)))
        parent = list(range(len(segs) + len(vias) + len(pins)))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            parent[find(a)] = find(b)

        for i, (la, *a) in enumerate(segs):
            for j in range(i + 1, len(segs)):
                lb, *b = segs[j]
                if la == lb and segment_distance(*a, *b) < rules.trace_width:
                    union(i, j)
        for v, (x, y) in enumerate(vias):
            node = len(segs) + v
            for i, (_layer, *a) in enumerate(segs):
                if point_segment_distance(x, y, *a) < (rules.via_copper + rules.trace_width) / 2:
                    union(node, i)
            for p, (rect, _layers) in enumerate(pins):
                if rect_center_distance_to_segment(*rect, x, y, x, y) < rules.via_copper / 2:
                    union(node, len(segs) + len(vias) + p)
        for p, (rect, layers) in enumerate(pins):
            node = len(segs) + len(vias) + p
            for i, (layer, *a) in enumerate(segs):
                if layer in layers and \
                        rect_center_distance_to_segment(*rect, *a) < rules.trace_width / 2:
                    union(node, i)
        if len({find(len(segs) + len(vias) + p) for p in range(len(pins))}) > 1:
            result.append(name)
    return result
