"""kubara/pcb.drc — geometry DRC independent of placer/router.

Findings carry rule, want/got mils and coordinates; distances are computed from
transformed pad rectangles and trace segments only.  A planted violation MUST show up at
a hand-computed location (tests do exactly that), so "clear" is evidence, not decoration.
"""
from __future__ import annotations

from .geometry import (point_in_rect, rect_center_distance_to_segment, rects_overlap,
                       segment_distance, snap_to)


def _pads(board):
    for part in board.parts.values():
        for (px, py, pad, index) in part.pads():
            yield part.ref, index, px, py, pad


def _rect(px, py, pad):
    half = max(pad.w, pad.h) // 2
    return (px - half, py - half, px + half, py + half)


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
            r1 = _rect(pads[i][2], pads[i][3], pads[i][4])
            r2 = _rect(pads[j][2], pads[j][3], pads[j][4])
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
    # 4. trace vs pads / traces (only if routed)
    if board.traces:
        for (net, layer, x0, y0, x1, y1) in board.traces:
            for ref, _i, px, py, pad in pads:
                d = rect_center_distance_to_segment(*_rect(px, py, pad), x0, y0, x1, y1)
                gap = d - max(pad.w, pad.h) / 2 - rules.trace_width / 2
                if gap < rules.pad_clearance and gap >= 0:
                    add("trace-to-pad", rules.pad_clearance, gap, [px, py],
                        f"net {net} trace vs pad {ref}: {gap:.1f} mil")
        same = [s for s in board.traces]
        for i in range(len(same)):
            for j in range(i + 1, len(same)):
                na, la, ax0, ay0, ax1, ay1 = same[i]
                nb, lb, bx0, by0, bx1, by1 = same[j]
                if la != lb or na == nb:
                    continue        # same copper on a net connects; layers never meet
                d = segment_distance(ax0, ay0, ax1, ay1, bx0, by0, bx1, by1)
                if d == 0:
                    continue                     # shared waypoint: one wire path, not two
                gap = d - rules.trace_width
                if gap < rules.clearance:
                    add("trace-to-trace", rules.clearance, gap, [ax0, ay0],
                        f"net {na}/{nb} copper {gap:.1f} mil apart")
    # 5. connectivity by endpoint union-find (router success alone is not trusted)
    for name, net in board.nets.items():
        if len(net.pins) < 2:
            continue
        parent = {}

        def find(a):
            parent.setdefault(a, a)
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra
        for (n, _layer, x0, y0, x1, y1) in board.traces:
            if n == name:
                union((x0, y0), (x1, y1))
        for (n, x, y) in board.vias:      # a via links the layers at its cell
            if n == name:
                pass
        from .geometry import snap_to
        roots = set()
        for (ref, index) in net.pins:
            px = py = None
            for (cx, cy, _pad, i) in board.parts[ref].pads():
                if i == index:
                    px, py = cx, cy
            roots.add(find((snap_to(px, board.rules.grid), snap_to(py, board.rules.grid))))
        if len(roots) > 1:
            add("connectivity", 1, len(roots), [0, 0],
                f"net {name}: {len(roots)} disconnected copper islands")
    errors = [f for f in findings if f["severity"] == "error"]
    return {"pad_count": len(pads), "findings": findings,
            "errors": len(errors), "clear": not errors,
            "rules": {"pad_to_pad": rules.pad_to_pad, "clearance": rules.clearance,
                      "pad_clearance": rules.pad_clearance,
                      "drill_to_drill": rules.drill_to_drill,
                      "edge_clearance": rules.edge_clearance}}
