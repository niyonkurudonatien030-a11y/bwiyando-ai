"""kubara.project.partition -- cut a drawn group of parts into a reusable subcell, unchanged.

Partitioning is the test of whether a hierarchy feature is real.  Moving parts into a cell must
relabel *nothing electrically*: the same circuit, same node voltages, same currents, and a report
that says so with measured numbers.  If hierarchy were bolted on, this operation would silently
break a net -- usually by naming a port after a net that another part also uses.

Algorithm (all of it derived from connectivity, none of it guessed):

1. Resolve the requested refdes/ids to parts; they must already live in one cell.
2. Compute that cell's nets.  A net is **internal** if every pin sits on a moved part, and
   **boundary** otherwise.  ``0`` is never a boundary: the reference node is global by definition.
3. For each boundary net, create a cell port.  Its direction comes from where the *drivers* are:
   driving only inside means an output, driving only outside means an input, driving on both sides
   is a conflict the caller must resolve (ERC-07 will keep reporting it inside the new cell too).
4. Move parts, wires and labels, then name every surviving member of a boundary net with the port
   name on both sides of the boundary.  Naming is not cosmetic: the parent's block pin and the
   child's internal pin join the same net group only because the label ties them.
5. Emit the block instance where the parts used to be.

Nothing here simulates.  :func:`partition_equivalence` is the separate step that runs the engine on
the design before and after and reports the largest difference it actually measured.
"""
from __future__ import annotations

import json
import re

from ..core.errors import TopologyError
from ..core.project import (Cell, Part, Port, build_connectivity, dump_document, load_document,
                           materialise_block_symbols)
from ..core.symbols import SYMBOL_TO_ELEMENT

__all__ = ["partition_document", "partition_equivalence", "next_ref"]

_MOVEABLE = ("coupler",)          # annotations travel with the parts they describe


def next_ref(project, prefix: str, cell_id: str) -> str:
    """First unused reference of this kind in this cell (``X`` for blocks, ``R`` for resistors...)."""
    taken = {(p.ref or "").upper() for p in project.cell_parts(cell_id)}
    index = 1
    while f"{prefix}{index}".upper() in taken:
        index += 1
    return f"{prefix}{index}"


def _is_driver(project, part, pin) -> bool:
    kind = SYMBOL_TO_ELEMENT.get(part.symbol)
    return pin.role == "output" or (pin.role == "power" and kind in ("V", "I"))


def partition_document(document: dict, refs, *, cell: str | None = None, name: str = "",
                       cell_id: str = "") -> dict:
    """Extract ``refs`` into a new subcell.  Returns ``{document, report}``."""
    wanted = [str(r) for r in (refs if isinstance(refs, (list, tuple, set)) else [refs]) if str(r)]
    if not wanted:
        raise TopologyError("partition needs at least one component to move into the new cell")
    project = load_document(document)
    materialise_block_symbols(project)

    chosen: list = []
    for token in wanted:
        match = next((p for p in project.parts if p.id == token
                      or (p.ref or "").upper() == token.upper()), None)
        if match is None:
            raise TopologyError(f"partition: no component '{token}' in this design "
                                f"(known refdes: "
                                f"{sorted(p.ref or p.id for p in project.parts)[:12]} ...)")
        chosen.append(match)
    home = cell or chosen[0].cell
    if any(p.cell != home for p in chosen):
        spread = sorted({p.cell for p in chosen} | {home})
        raise TopologyError("partition: the selected parts live in different cells "
                            f"({', '.join(spread)}); select a group drawn on one sheet")
    if any(p.is_block for p in chosen):
        raise TopologyError("partition: a block instance cannot be moved into another cell -- that "
                            "would nest an existing tree inside a new one; move its contents instead")

    from ..core.project import _pin_coordinates

    dsu, names = build_connectivity(project, home)
    groups = dsu.groups()
    #: which union-find roots *are* the reference node.  This comes from the ground symbols, exactly
    #: as the compiler decides it -- not from a net called "0", because connectivity has no such name
    #: until a ground symbol makes it so.
    ground_roots: set[str] = set()
    for gpart in project.cell_parts(home):
        if SYMBOL_TO_ELEMENT.get(gpart.symbol) == "GND":
            for pin in project.symbol_of(gpart).pins:
                ref = f"{gpart.id}:{pin.name}"
                if ref in dsu.parent:
                    ground_roots.add(dsu.find(ref))
    moved_ids = {p.id for p in chosen}

    def net_members(net_root: str) -> list[str]:
        return [m for m in groups.get(net_root, []) if ":" in m and not m.startswith(("label:", "port:", "rail:"))]

    inside: set[str] = set()
    outside: set[str] = set()
    for part in project.cell_parts(home):
        for pin in project.symbol_of(part).pins:
            member = f"{part.id}:{pin.name}"
            if member not in dsu.parent:
                continue
            root = dsu.find(member)
            (inside if part.id in moved_ids else outside).add(root)

    boundary = sorted((r for r in (inside & outside) if r not in ground_roots),
                      key=lambda r: names.get(r, ""))

    child_id = cell_id or re.sub(r"[^A-Za-z0-9_]", "_", (name or "block")).lower() or "block_1"
    if project.has_cell(child_id):
        raise TopologyError(f"partition: cell '{child_id}' already exists; choose another name")
    moving_ground_only = [p for p in chosen if SYMBOL_TO_ELEMENT.get(p.symbol) == "GND"]

    ports: list[Port] = []
    port_report: list[dict] = []
    other_names = {nm.lower() for nm in names.values() if nm}
    for index, root in enumerate(boundary, start=1):
        base = names.get(root, f"N{index:02d}")
        # The port takes the net's own name -- that is what keeps the parent's labels and the
        # child's labels identical, which is the only reason the partitioned netlist still means
        # the drawn circuit.  It collides with a *different* net's name only if that other net is
        # also inside the child, and then a suffix is mandatory rather than a silent merge.
        rivals = {nm.lower() for rt, nm in names.items() if rt != root and nm}
        port_name = base if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", base or "") else f"B{index}"
        while port_name.lower() in rivals or any(p.name == port_name for p in ports):
            port_name = f"{base}_{index}"
            rivals.discard(port_name.lower())
        used_names = {p.name.lower() for p in ports}
        members_in = [m for m in net_members(root) if m.split(":")[0] in moved_ids]
        members_out = [m for m in net_members(root) if m.split(":")[0] not in moved_ids]
        drives_in = _drivers_on(project, home, members_in)
        drives_out = _drivers_on(project, home, members_out)
        if drives_in and drives_out:
            direction = "inout"
        elif drives_in:
            direction = "out"
        elif drives_out:
            direction = "in"
        else:
            direction = "inout"
        ports.append(Port(name=port_name, direction=direction))
        other_names.add(port_name.lower())
        port_report.append({"port": port_name, "direction": direction, "net": base,
                            "inside": members_in, "outside": members_out,
                            "drivers_inside": drives_in, "drivers_outside": drives_out})
        used_names.add(port_name.lower())

    child = Cell(id=child_id, name=name or child_id.replace("_", " ").title(), parent=home,
                 ports=ports, params={}, sheet=project.cell(home).sheet)
    project.cells.append(child)

    for part in chosen:
        part.cell = child_id
        part.sheet = child.sheet or part.sheet
    for wire in project.wires:
        if wire.a.split(":")[0] in moved_ids and wire.b.split(":")[0] in moved_ids:
            wire.cell = child_id
            wire.sheet = child.sheet or wire.sheet

    # Every moved pin that sat on the reference node needs its own ground symbol in the child:
    # "0" is global in the netlist, but the *drawing* must say where the return path is, and a
    # compiler that invented the connection behind the user's back is the thing to refuse.
    ground_symbols: list[str] = []
    if ground_roots:
        next_id = max((int(p.id) for p in project.parts if p.id.isdigit()), default=0)
        moved_member_nets = [(part, pin) for part in chosen
                             for pin in project.symbol_of(part).pins
                             if f"{part.id}:{pin.name}" in dsu.parent
                             and dsu.find(f"{part.id}:{pin.name}") in ground_roots]
        for part, pin in moved_member_nets:
            coordinates = _pin_coordinates(part, project)
            px, py = coordinates.get(f"{part.id}:{pin.name}", (part.x, part.y))
            next_id += 1
            ref = next_ref(project, "GND", child_id)
            project.parts.append(Part(id=str(next_id), type="GND", symbol="ground",
                                      ref=ref, x=px, y=py, cell=child_id, sheet=child.sheet or "root"))
            ground_symbols.append(f"{ref}@{part.ref or part.id}:{pin.name}")

    block_ref = next_ref(project, "X", home)
    block_id = str(max([int(p.id) if p.id.isdigit() else 0 for p in project.parts] or [0]) + 1)
    block = Part(id=block_id, type="BLOCK", symbol=f"block:{child_id}", ref=block_ref,
                 x=min(p.x for p in chosen), y=min(p.y for p in chosen), cell=home,
                 sheet=project.cell(home).sheet or "root",
                 params={"cell": child_id})
    project.parts.append(block)
    materialise_block_symbols(project)

    relabelled = 0
    for label in project.labels:
        pin = str(label.get("pin", ""))
        if pin.split(":")[0] in moved_ids and str(label.get("cell", home)) == home:
            label["cell"] = child_id
            relabelled += 1
    # name every survivor and the block pin, so the parent keeps one net across the boundary
    for entry in port_report:
        for member in entry["inside"]:
            project.labels.append({"pin": member, "name": entry["port"], "cell": child_id})
        for member in entry["outside"]:
            project.labels.append({"pin": member, "name": entry["port"], "cell": home})
        project.labels.append({"pin": f"{block.id}:{entry['port']}", "name": entry["port"],
                               "cell": home})

    project.meta.setdefault("partitions", []).append(
        {"cell": child_id, "parent": home, "parts": sorted(p.ref or p.id for p in chosen),
         "ports": [p.name for p in ports]})
    report = {"cell": child_id, "parent": home, "block": block_ref,
              "moved": sorted(p.ref or p.id for p in chosen),
              "moved_ground_symbols": [g.ref or g.id for g in moving_ground_only],
              "ports": port_report, "labels_reparented": relabelled,
              "ground_symbols_added": ground_symbols,
              "boundary_nets": len(boundary),
              "note": ("a ground symbol moved with the parts; net 0 is global, so the child still "
                       "references the same node" if moving_ground_only else
                       "no ground symbol moved: the cell references 0 through its parent")}
    return {"document": json.loads(dump_document(project)), "report": report}


def _drivers_on(project, cell_id: str, members: list[str]) -> list[str]:
    out: list[str] = []
    for member in members:
        pid, _, pin = member.partition(":")
        try:
            part = project.part(pid)
            symbol_pin = project.symbol_of(part).pin(pin)
        except TopologyError:
            continue
        if _is_driver(project, part, symbol_pin):
            out.append(part.ref or part.id)
    return out


def _comparable_view(data: dict) -> dict:
    """A name-addressed view of a result payload, so element *order* cannot fake a difference.

    ``elements`` and ``final_elements`` come back as lists in insertion order, and partitioning
    changes insertion order by design.  Comparing them index-by-index would report a difference
    where there is none -- and, far worse, would report *no* difference if two arrays happened to
    stay aligned.  Re-keying by element name fixes both directions; names that only exist on one
    side (a part that moved into a cell takes a flattened name such as ``RFRONT_1``) are counted
    separately instead of being ignored.
    """
    view: dict = {}
    for key, value in (data or {}).items():
        if isinstance(value, dict):
            view[key] = value
        elif isinstance(value, list) and key in ("time", "frequencies"):
            view[key] = value
        elif isinstance(value, list) and key in ("elements", "final_elements"):
            view[key] = {str(entry.get("name") or entry.get("ref") or ""): entry
                         for entry in value if isinstance(entry, dict)}
    return view


def _numeric_leaves(obj, prefix: str = ""):
    """Every number in a result payload, addressed by its path.

    DC answers live in ``node_voltages``, transient in ``series``, AC in ``magnitudes``/``phases``.
    Matching by path instead of by key name means one comparison covers all three analyses and
    cannot silently compare an empty set -- :func:`partition_equivalence` refuses a vacuous claim
    by reporting ``compared_values`` alongside the verdict.
    """
    if isinstance(obj, dict):
        for key, value in obj.items():
            yield from _numeric_leaves(value, f"{prefix}/{key}")
    elif isinstance(obj, (list, tuple)):
        for index, value in enumerate(obj):
            yield from _numeric_leaves(value, f"{prefix}[{index}]")
    elif isinstance(obj, bool):
        return
    elif isinstance(obj, (int, float)):
        try:
            import math
            if math.isfinite(float(obj)):
                yield prefix, float(obj)
        except (TypeError, ValueError):
            return


def partition_equivalence(before: dict, after: dict, *, analysis: str = "dc",
                          settings: dict | None = None, temperature: float = 300.0,
                          probes: list[str] | None = None) -> dict:
    """Measure what partitioning changed electrically: for a valid partition, nothing.

    The bound is derived rather than tuned.  Both netlists describe the same graph, so the only
    degrees of freedom left are (a) the order elements enter the matrix and (b) the names of
    nets inside the new cell.  Order changes floating-point association only, so comparing matched
    paths at ``8 * epsilon * scale`` is the arithmetic statement, not a fitted constant: eight
    double-precision reassociation steps per value at machine epsilon.
    """
    from ..engine import run
    from .schematic import compile_hierarchy

    compiled_before = compile_hierarchy(before, analysis=analysis, settings=settings)
    compiled_after = compile_hierarchy(after, analysis=analysis, settings=settings)
    options = dict(settings or {})
    if probes:
        options["probes"] = list(probes)
    from ..engine import validate_settings
    validate_settings(options)          # an unknown switch must fail here, not silently
    result_before = run(compiled_before["netlist"], analysis, temperature=temperature, **options)
    result_after = run(compiled_after["netlist"], analysis, temperature=temperature, **options)
    if not result_before.ok or not result_after.ok:
        raise TopologyError("partition equivalence needs both runs to succeed: "
                            + "; ".join(result_before.errors + result_after.errors))

    left = dict(_numeric_leaves(_comparable_view(result_before.data)))
    right = dict(_numeric_leaves(_comparable_view(result_after.data)))
    common = sorted(set(left) & set(right))
    worst = 0.0
    worst_path = ""
    for path in common:
        delta = abs(left[path] - right[path])
        if delta > worst:
            worst, worst_path = delta, path
    scale = max((max(abs(v) for v in right.values()), max(abs(v) for v in left.values())),
                default=1.0) or 1.0
    bound = 8.0 * 2.220446049250313e-16 * scale
    voltages_before = result_before.data.get("node_voltages", {}) or {}
    voltages_after = result_after.data.get("node_voltages", {}) or {}
    named = sorted(set(voltages_before) & set(voltages_after))
    return {
        "analysis": analysis,
        "compared_values": len(common),
        "only_before": sorted(set(left) - set(right))[:12],
        "only_after": sorted(set(right) - set(left))[:12],
        "only_before_count": len(set(left) - set(right)),
        "only_after_count": len(set(right) - set(left)),
        "worst_delta": worst,
        "worst_path": worst_path,
        "bound": bound,
        "identical": bool(common) and worst <= bound,
        "exactly_bitwise": worst == 0.0,
        "named_nets": named,
        "net_deltas": {name: abs(voltages_before[name] - voltages_after[name]) for name in named},
        "same_element_count": compiled_before["stats"]["mapped"] == compiled_after["stats"]["mapped"],
        "count_before": compiled_before["stats"]["mapped"],
        "count_after": compiled_after["stats"]["mapped"],
        "vacuous": len(common) == 0,
    }
