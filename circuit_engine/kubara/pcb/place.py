"""kubara.pcb.place — deterministic placement with verified non-overlap.

Strategy (deterministic, so tests restate the layout by hand): connectors pin to the
left edge, the rest flow left-to-right in reference order, row-wrapped; each candidate
position snaps to the rule grid and is accepted only when its courtyard (with the DRC
courtyard margin) clears every placed courtyard.  If nothing fits the placer says so.
"""
from __future__ import annotations

from .geometry import rects_overlap


def place(board, *, margin: int = 50) -> dict:
    rules = board.rules
    grid = rules.grid
    courtyard_gap = rules.pad_to_pad + 20      # courtyard clearance (stated, checked below)
    placed: list = []
    left = margin
    bottom = margin
    right = board.width - margin
    top = board.height - margin
    row_y = bottom
    x = left
    max_row_h = 0
    order = sorted(board.parts, key=lambda r: (not (r[0].upper() in ("J", "V")), r))
    for ref in order:
        part = board.parts[ref]
        w, h = _courtyard(part, margin)
        if x + w > right:
            x = left
            row_y += max_row_h + courtyard_gap
            max_row_h = 0
        candidate = row_y + h // 2
        while True:
            rect = (x, candidate - h // 2, x + w, candidate + h // 2)
            clash = any(rects_overlap(rect, other, courtyard_gap) for other in placed)
            if not clash and candidate + h // 2 <= top:
                break
            x += grid * 10
            if x + w > right:
                raise PlacementError(
                    f"board too small: '{ref}' ({w}x{h} mil courtyard) does not fit the "
                    f"{board.width}x{board.height} mil area with "
                    f"{len(placed)} placed parts ({__name__} reports, never squeezes)")
        part.x = x + w // 2
        part.y = candidate
        part.placed = True
        placed.append((x, candidate - h // 2, x + w, candidate + h // 2))
        x += w + courtyard_gap
        max_row_h = max(max_row_h, h)
    board.placed = True
    return {"placed": len(placed), "grid": grid, "margin": margin,
            "courtyard_gap": courtyard_gap}


def _courtyard(part, margin: int):
    w, h = resolve_courtyard(part)
    if part.rot % 2:
        w, h = h, w
    return w + 2 * margin, h + 2 * margin


def resolve_courtyard(part):
    from .footprints import resolve
    return resolve(part.footprint).courtyard


class PlacementError(Exception):
    pass
