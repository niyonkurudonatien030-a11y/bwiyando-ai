"""kubara.pcb.route — 2-layer Manhattan A* with via cost and clearance-dilated obstacles.

Routing rules mirror how a board house reads copper:
* every pad cell blocks a net EXCEPT the pads of that same net (own copper connects);
* obstacles are dilated by ceil((trace_width/2 + clearance)/grid) cells, so produced
  segments honour spacing BY CONSTRUCTION — DRC still re-measures independently;
* collinear steps merge into one trace; a net that cannot be routed is listed in
  `failed`, never silently dropped; no module globals — the grid is passed explicitly.
"""
from __future__ import annotations

import heapq

from .drc import _rect, pad_layers


def route_all(board, *, power_nets=()):
    rules = board.rules
    grid = rules.grid
    cols, rows = board.width // grid, board.height // grid
    board.traces, board.vias = [], []

    all_pad_cells = _pad_cells(board, grid)
    net_of_pad: dict[str, set] = {}
    for name, net in board.nets.items():
        cells: set = set()
        for (ref, idx) in net.pins:
            cells |= _part_pad_cells(board, grid, ref, idx)
        net_of_pad[name] = cells

    route_blocked: set = set()          # (cx,cy,layer) copper owned by routed nets
    failures, routed_ok = [], 0
    order = sorted(board.nets, key=lambda n: (0 if n in ("GND", "PWR") else 1, n))
    for name in order:
        pins = [_snap(_pad_xy(board, ref, idx), grid) for ref, idx in board.nets[name].pins]
        if len(pins) < 2:
            continue
        own = net_of_pad.get(name, set())
        own3 = {(cx, cy, lay) for (cx, cy) in own for lay in (0, 1)}
        foreign = {(cx, cy, lay) for (cx, cy) in (all_pad_cells - own) for lay in (0, 1)}
        blockers = foreign | route_blocked | _trace_cells_others(board, grid, name)
        # centre-to-centre separation = own half + clearance + foreign half:
        # dilating foreign copper by (trace_width + clearance) yields exactly that.
        obstacles = _dilate(blockers, cols, rows,
                            (rules.trace_width + rules.clearance), grid)
        for (x, y) in pins:
            _carve(obstacles, x // grid, y // grid, cols, rows)
        tree, ok = [pins[0]], True
        mark_traces, mark_vias = len(board.traces), len(board.vias)
        layers = {}                     # snapped pin -> copper layers its pad exists on
        for point, (ref, idx) in zip(pins, board.nets[name].pins):
            part = board.parts[ref]
            pad = part.pads()[idx][2]
            layers[point] = tuple(0 if lay == "top" else 1 for lay in pad_layers(part, pad))
        for target in pins[1:]:
            path = _astar(tree, target, obstacles, cols, rows, grid, layers)
            if path is None:
                failures.append(name)
                ok = False
                board.traces = board.traces[:mark_traces]      # never leave partial copper
                board.vias = board.vias[:mark_vias]
                break
            _emit(board, name, path)
            tree.append(target)
        if ok:
            routed_ok += 1
            for (_n, layer, x0, y0, x1, y1) in board.traces[mark_traces:]:
                lay = 0 if layer == "top" else 1
                if x0 == x1:
                    for cy in range(min(y0, y1) // grid, max(y0, y1) // grid + 1):
                        route_blocked.add((x0 // grid, cy, lay))
                else:
                    for cx in range(min(x0, x1) // grid, max(x0, x1) // grid + 1):
                        route_blocked.add((cx, y0 // grid, lay))
            reach = (rules.via_copper - rules.trace_width) // 2 // grid
            for (_n, x, y) in board.vias[mark_vias:]:
                route_blocked |= {(x // grid + dx, y // grid + dy, lay)
                                  for dx in range(-reach, reach + 1)
                                  for dy in range(-reach, reach + 1) for lay in (0, 1)}
    board.routed = not failures and bool(board.traces)
    return {"routed": routed_ok, "failed": sorted(set(failures)),
            "traces": len(board.traces), "vias": len(board.vias), "grid": grid}


# ---------------------------------------------------------------- helpers --
def _pad_xy(board, ref, index):
    for x, y, _pad, i in board.parts[ref].pads():
        if i == index:
            return x, y
    raise KeyError(f"{ref}[{index}]")


def _snap(xy, grid):
    from .geometry import snap_to
    return snap_to(xy[0], grid), snap_to(xy[1], grid)


def _part_pad_cells(board, grid, ref, only=None):
    cells = set()
    part = board.parts[ref]
    for x, y, pad, i in part.pads():
        if only is not None and i != only:
            continue
        x0, y0, x1, y1 = _rect(x, y, pad, part.rot)
        for cx in range(x0 // grid, x1 // grid + 1):
            for cy in range(y0 // grid, y1 // grid + 1):
                cells.add((cx, cy))
    return cells


def _pad_cells(board, grid):
    out = set()
    for ref in board.parts:
        out |= _part_pad_cells(board, grid, ref)
    return out


def _trace_cells_others(board, grid, skip):
    """(cell, layer) triples: copper blocks only its own layer."""
    out = set()
    for (net, layer, x0, y0, x1, y1) in board.traces:
        if net == skip:
            continue
        lay = 0 if layer == "top" else 1
        if x0 == x1:
            for cy in range(min(y0, y1) // grid, max(y0, y1) // grid + 1):
                out.add((x0 // grid, cy, lay))
        else:
            for cx in range(min(x0, x1) // grid, max(x0, x1) // grid + 1):
                out.add((cx, y0 // grid, lay))
    return out


def _dilate(cells3d, cols, rows, radius_mils, grid):
    """Expand (cell, layer) obstacles within their own layer."""
    steps = max(1, -(-radius_mils // grid))
    grown = set()
    for (cx, cy, layer) in cells3d:
        for dx in range(-steps, steps + 1):
            for dy in range(-steps, steps + 1):
                gx, gy = cx + dx, cy + dy
                if 0 <= gx <= cols and 0 <= gy <= rows:
                    grown.add((gx, gy, layer))
    return grown


def _carve(obstacles, cx, cy, cols, rows):
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            gx, gy = cx + dx, cy + dy
            if 0 <= gx <= cols and 0 <= gy <= rows:
                obstacles.discard((gx, gy, 0))
                obstacles.discard((gx, gy, 1))


def _astar(starts, target, obstacles, cols, rows, grid, layers=None):
    gx, gy = target[0] // grid, target[1] // grid
    via_cost = 4
    heap, counter = [], 0
    layers = layers or {}
    allowed = layers.get(target, (0, 1))
    # a via is wider than a track: it needs this many extra cells of free space around it
    r = 4 * 2 // grid or 1
    ring = [(r, 0), (-r, 0), (0, r), (0, -r), (r, r), (r, -r), (-r, r), (-r, -r)]
    for (sx, sy), start in {(x // grid, y // grid): (x, y) for x, y in starts}.items():
        for layer in layers.get(start, (0, 1)):
            heapq.heappush(heap, (abs(sx - gx) + abs(sy - gy), counter, sx, sy, layer, None))
            counter += 1
    seen, came = set(), {}
    while heap:
        _f, _c, x, y, layer, prev = heapq.heappop(heap)
        if (x, y, layer) in seen:
            continue
        seen.add((x, y, layer))
        came[(x, y, layer)] = prev
        if (x, y) == (gx, gy) and layer in allowed:
            node, pts = (x, y, layer), []
            while node is not None:
                pts.append(node)
                node = came[node]
            pts.reverse()
            return [(a * grid, b * grid, c) for (a, b, c) in pts]
        for (nx, ny) in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx <= cols and 0 <= ny <= rows and (nx, ny, layer) not in obstacles \
                    and (nx, ny, layer) not in seen:
                heapq.heappush(heap, (abs(nx - gx) + abs(ny - gy), counter, nx, ny, layer,
                                      (x, y, layer)))
                counter += 1
        other = 1 - layer
        if (x, y, other) not in obstacles and (x, y, other) not in seen \
                and not any((x + dx, y + dy, lay) in obstacles
                            for dx, dy in ring for lay in (0, 1)):
            heapq.heappush(heap, (abs(x - gx) + abs(y - gy) + via_cost, counter, x, y, other,
                                  (x, y, layer)))
            counter += 1
    return None


def _emit(board, name, path):
    i, n = 0, len(path)
    while i < n - 1:
        x0, y0, l0 = path[i]
        x1, y1, l1 = path[i + 1]
        if l0 != l1:
            board.vias.append((name, x0, y0))
            i += 1
            continue
        bx, by = x1, y1
        j = i + 2
        while j < n and path[j][2] == l0 and (path[j][0] == x0 or path[j][1] == y0):
            bx, by = path[j][0], path[j][1]
            j += 1
        board.traces.append((name, "top" if l0 == 0 else "bottom", x0, y0, bx, by))
        i = max(j - 1, i + 1)
