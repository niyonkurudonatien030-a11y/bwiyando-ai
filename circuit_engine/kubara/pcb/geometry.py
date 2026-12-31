"""kubara.pcb.geometry — integer-mil geometry, so every distance is exactly testable.

All coordinates are ints in mils; distances are returned in mils (ints where a grid
distance, float only for true Euclidean hypots).  Tests restate each result by hand.
"""
from __future__ import annotations

import math


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def hypot(dx: int, dy: int) -> float:
    return math.hypot(dx, dy)


def point_segment_distance(px: int, py: int, ax: int, ay: int, bx: int, by: int) -> float:
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = clamp(t, 0.0, 1.0)
    return hypot(px - (ax + t * dx), py - (ay + t * dy))


def segment_distance(ax: int, ay: int, bx: int, by: int,
                     cx: int, cy: int, dx: int, dy: int) -> float:
    """Shortest distance between two segments; 0 when they cross (checked by orientation)."""
    def orient(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)
    o1 = orient(ax, ay, bx, by, cx, cy)
    o2 = orient(ax, ay, bx, by, dx, dy)
    o3 = orient(cx, cy, dx, dy, ax, ay)
    o4 = orient(cx, cy, dx, dy, bx, by)
    if ((o1 > 0) != (o2 > 0)) and ((o3 > 0) != (o4 > 0)):
        return 0.0
    return min(point_segment_distance(cx, cy, ax, ay, bx, by),
               point_segment_distance(dx, dy, ax, ay, bx, by),
               point_segment_distance(ax, ay, cx, cy, dx, dy),
               point_segment_distance(bx, by, cx, cy, dx, dy))


def rect_center_distance_to_segment(x0, y0, x1, y1, ax, ay, bx, by) -> float:
    """Distance from an axis-aligned rectangle to a segment (0 if they intersect)."""
    if point_in_rect((ax, ay), (x0, y0, x1, y1)) or point_in_rect((bx, by), (x0, y0, x1, y1)):
        return 0.0
    corners = ((x0, y0), (x1, y0), (x1, y1), (x0, y1))
    sides = [(corners[i], corners[(i + 1) % 4]) for i in range(4)]
    best = math.inf
    for (sx, sy), (ex, ey) in sides:
        best = min(best, segment_distance(sx, sy, ex, ey, ax, ay, bx, by))
        if best == 0.0:
            return 0.0
    return best


def point_in_rect(point, rect) -> bool:
    x, y = point
    x0, y0, x1, y1 = rect
    return x0 <= x <= x1 and y0 <= y <= y1


def rects_overlap(a, b, gap: int = 0) -> bool:
    """True when rectangles a and b are closer than `gap` (edge distance < gap)."""
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    dx = max(ax0 - bx1, bx0 - ax1, 0)
    dy = max(ay0 - by1, by0 - ay1, 0)
    if dx == 0 and dy == 0:
        return True                      # overlapping
    return hypot(dx, dy) < gap


def rect_union(rects):
    if not rects:
        return None
    x0 = min(r[0] for r in rects)
    y0 = min(r[1] for r in rects)
    x1 = max(r[2] for r in rects)
    y1 = max(r[3] for r in rects)
    return (x0, y0, x1, y1)


def rotate_offset(dx: int, dy: int, quarter_turns: int, mirror: bool) -> tuple[int, int]:
    """Pad offset under rotation (90-degree steps) and optional bottom-side mirror."""
    if mirror:
        dx = -dx
    turn = quarter_turns % 4
    for _ in range(turn):
        dx, dy = -dy, dx
    return dx, dy


def snap_to(value: int, grid: int) -> int:
    """Snap to the grid rounding HALF UP (toward +infinity at exact .5 ties;
    e.g. 857/2 -> 858, -3/2 -> -2).  THE one implementation every stage (router,
    DRC, export) must use — banker's rounding here vs half-up there keyed a pad at
    856 in one stage and 858 in another and the connectivity check invented a
    phantom island (real v0.12 bug, pinned by tests)."""
    return ((value * 2 + grid) // (2 * grid)) * grid
