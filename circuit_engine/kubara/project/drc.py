"""kubara.project.drc -- design-rule checks on the *drawing*, not the electricity.

ERC answers "is this circuit meaningful?".  DRC answers "is this document well drawn, and can it
become something manufacturable?".  They are separate because a design can pass one and fail the
other: two symbols stacked on one another may be perfectly connected netlist-wise (v0.9 does connect
coincident pins, deliberately) while being unreadable on paper and wrong on a board.

Every rule here needs geometry, so these checks are the reason the document keeps part coordinates,
rotations, mirror flags and symbol bounding boxes at all -- they are not cosmetic state kept for the
editor's undo stack.
"""
from __future__ import annotations

import re

from ..core.errors import TopologyError
from ..core.project import (_pin_coordinates, connectivity_defects, load_document,
                            materialise_block_symbols, overlap_warnings)
from ..core.symbols import SYMBOL_TO_ELEMENT
from .erc import Finding, RULES, _add

__all__ = ["run_drc", "cell_extents"]

_LABEL_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_DOTTED_CELL = re.compile(r"^[A-Za-z0-9_]+(/|\.)")
#: parts that are drawing annotations or connectivity markers, and therefore need no footprint
STRUCTURAL = ("coupler", "block", "ground", "probe", "port_in", "port_out")


def cell_extents(project, cell_id: str) -> tuple[int, int, int, int]:
    """Bounding box of everything drawn in a cell -- the sheet size the SVG/PDF export uses."""
    xs: list[int] = []
    ys: list[int] = []
    for part in project.cell_parts(cell_id):
        xs.append(part.x)
        ys.append(part.y)
        try:
            x0, y0, x1, y1 = project.symbol_of(part).bbox
        except TopologyError:
            continue
        xs.extend((part.x + x0, part.x + x1))
        ys.extend((part.y + y0, part.y + y1))
        for (px, py) in _pin_coordinates(part, project).values():
            xs.append(px)
            ys.append(py)
    for wire in project.wires:
        if wire.cell != cell_id:
            continue
        for ref in (wire.a, wire.b):
            pid = ref.split(":", 1)[0]
            try:
                part = project.part(pid)
            except TopologyError:
                continue
            xs.append(part.x)
            ys.append(part.y)
    if not xs:
        return (0, 0, 400, 200)
    return (min(xs) - 30, min(ys) - 30, max(xs) + 30, max(ys) + 30)


def run_drc(document: dict, *, grid: int = 10) -> dict:
    """Drawing-rule pass: geometry, identifiers and manufacturability of the captured schematic."""
    project = load_document(document)
    materialise_block_symbols(project)
    find: list[Finding] = []
    seen: set[str] = set()

    ids: dict[str, int] = {}
    for part in project.parts:
        ids[part.id] = ids.get(part.id, 0) + 1
    for pid, count in sorted(ids.items()):
        if count > 1:
            _add(find, seen, Finding("DRC-01", f"part id '{pid}' appears {count} times",
                                     where=project.name,
                                     fix="part ids are the document's primary key and must be unique"))

    # One implementation of "does every name resolve?" -- the kernel gate that refuses the compile
    # and this report cannot drift apart, because they read the same list.
    kind_to_rule = {"duplicate-part-id": "DRC-01", "unknown-wire-endpoint": "DRC-02",
                    "unknown-label-pin": "DRC-05"}
    for defect in connectivity_defects(project):
        where = defect["where"]
        if _DOTTED_CELL.search(where):
            where = project.name
        _add(find, seen, Finding(kind_to_rule[defect["kind"]], defect["message"],
                                 where=where, fix=defect["fix"]))

    for wire in project.wires:
        if not project.has_cell(wire.cell):
            _add(find, seen, Finding("DRC-02", f"wire {wire.id} is in unknown cell '{wire.cell}'",
                                     where=wire.cell, fix="move the wire into an existing cell"))

    for label in project.labels:
        name = str(label.get("name", ""))
        if name and not _LABEL_NAME.match(name):
            _add(find, seen, Finding("DRC-05", f"net label '{name}' is not a legal identifier",
                                     where=project.path_of(str(label.get("cell", "root"))),
                                     fix="use letters, digits and underscore, starting with a letter"
                                         "; bus labels like D[3:0] belong on a bus port, not a net"))

    for cell in project.cells:
        _check_geometry(project, cell, find, seen, grid)
        _check_label_collisions(project, cell, find, seen)
        _check_footprints(project, cell, find, seen)
        for warn in overlap_warnings(project, cell.id):
            _add(find, seen, Finding("DRC-08", warn["message"],
                                     where=project.path_of(cell.id), ref=warn["ref"],
                                     fix=warn["fix"]))

    errors = sum(1 for f in find if f["severity"] == "error")
    warnings = sum(1 for f in find if f["severity"] == "warning")
    return {"findings": [dict(f) for f in sorted(find, key=lambda f: (f["code"], f["where"]))],
            "errors": errors, "warnings": warnings, "ok": errors == 0,
            "grid": grid, "checks": len([c for c in RULES if c.startswith("DRC")])}


def _box_overlap(a, b) -> bool:
    (ax0, ay0, ax1, ay1), (bx0, by0, bx1, by1) = a, b
    return ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1


def rotated_box(part, symbol) -> tuple[int, int, int, int]:
    """The symbol's bbox as *drawn* -- rotated by the part's quarter turns, then mirrored.

    Before stage 3, DRC-03 and the SVG export compared unrotated boxes against rotated pins:
    a part turned 90 degrees announced an overlap with whatever stood by its old body, and
    stayed quiet about the one its new extent actually caused.  One function now answers the
    geometry question for both.
    """
    x0, y0, x1, y1 = symbol.bbox
    x0, x1 = min(x0, 0), max(x1, 0)
    y0, y1 = min(y0, 0), max(y1, 0)
    corners = [(x0, y0), (x1, y0), (x0, y1), (x1, y1)]
    for _ in range((int(part.rotation) // 90) % 4):
        corners = [(-cy, cx) for cx, cy in corners]
    if part.mirror:
        corners = [(-cx, cy) for cx, cy in corners]
    xs = [cx for cx, _ in corners]
    ys = [cy for _, cy in corners]
    return (part.x + min(xs), part.y + min(ys), part.x + max(xs), part.y + max(ys))


def _check_geometry(project, cell, find, seen, grid: int) -> None:
    boxes = []
    for part in project.cell_parts(cell.id):
        if part.symbol in STRUCTURAL:
            continue
        try:
            symbol = project.symbol_of(part)
        except TopologyError:
            continue
        boxes.append((part, rotated_box(part, symbol)))
    for i, (pa, ba) in enumerate(boxes):
        for pb, bb in boxes[i + 1:]:
            if _box_overlap(ba, bb):
                _add(find, seen, Finding("DRC-03", f"{pa.ref or pa.id} and {pb.ref or pb.id} overlap "
                                         "on the drawing", where=project.path_of(cell.id),
                                         fix="separate the symbols; a readable sheet also prevents "
                                             "accidental coincident-pin connections"))
    for part in project.cell_parts(cell.id):
        for pin, (px, py) in sorted(_pin_coordinates(part, project).items()):
            if px % grid or py % grid:
                _add(find, seen, Finding("DRC-04", f"{part.ref or part.id}:{pin} sits at "
                                         f"({px}, {py}), off the {grid}-unit grid",
                                         where=project.path_of(cell.id),
                                         fix="snap to grid -- off-grid pins still connect here, but "
                                             "they will not survive a footprint or netlist export"))


def _check_label_collisions(project, cell, find, seen) -> None:
    """Two pins that touch but carry different names is a short the drawing hides."""
    from ..core.project import build_connectivity

    names: dict[str, set[str]] = {}
    for label in project.labels:
        if str(label.get("cell", "root")) != cell.id or not label.get("pin") or not label.get("name"):
            continue
        names.setdefault(str(label["pin"]), set()).add(str(label["name"]))
    if not names:
        return
    dsu, net_names = build_connectivity(project, cell.id)
    for pin, labels in sorted(names.items()):
        if len(labels) < 2:
            continue
        _add(find, seen, Finding("DRC-06", f"pin {pin} carries {sorted(labels)} at once",
                                 where=project.path_of(cell.id),
                                 fix="one name per net: two labels on one pin merge those nets"))
    by_root: dict[str, set[str]] = {}
    for pin, labels in names.items():
        if pin in dsu.parent:
            by_root.setdefault(dsu.find(pin), set()).update(labels)
    for root, label_set in by_root.items():
        if len(label_set) > 1:
            _add(find, seen, Finding("DRC-06", f"the net at {net_names.get(root, '?')} joins pins "
                                     f"labelled {sorted(label_set)}", where=project.path_of(cell.id),
                                     fix="those names are now one net -- keep one label, or add the "
                                         "component you meant to put between them"))


def _check_footprints(project, cell, find, seen) -> None:
    for part in project.cell_parts(cell.id):
        if part.symbol in STRUCTURAL or part.is_block:
            continue                      # a cell is not a purchasable object; neither is a note
        kind = SYMBOL_TO_ELEMENT.get(part.symbol)
        if kind in ("E", "G", "F", "H"):
            continue       # behavioural elements have no body to place on a board
        # stage 3: a *visual-only* part (op-amp, quad NAND, 555...) is the most physical
        # thing on the sheet -- it used to be skipped here because it has no element kind.
        # Its pin numbers bind to real pads (DIP08/DIP14) the moment the schematic is drawn.
        if not part.footprint:
            hint = ""
            try:
                from ..core.symbols import SYMBOL_DEFAULT_FOOTPRINT
                fp = SYMBOL_DEFAULT_FOOTPRINT.get(part.symbol)
                if fp:
                    hint = f" (this package binds to {fp}: pads follow the datasheet pin numbers)"
            except (ImportError, KeyError):
                pass
            _add(find, seen, Finding("DRC-07", f"{part.ref or part.id} has no footprint",
                                     where=project.path_of(cell.id),
                                     fix=f"assign a footprint now; a missing one turns the PCB "
                                         f"stage into a redesign{hint}"))
