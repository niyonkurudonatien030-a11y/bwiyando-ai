"""kubara.project.schematic -- hierarchical schematic capture compiled to a netlist.

v0.8 gave Kubara a hierarchical *netlist language* (``.subckt`` / ``X`` / buses / parameter
overrides) and left the schematic path single-sheet.  This module closes that gap, which is the
difference between a drawing tool with a text back end and a hierarchical EDA front end:

``cell -> .subckt``, ``block part -> X``, ``cell params -> subckt defaults``,
``part params -> instance overrides``, ``project globals -> .global rails``.

The design decisions that matter:

* **Electricity is scoped by cell, never by page.**  :func:`build_connectivity` is called once
  per cell, so a label called ``FB`` on two sheets is two nets -- which is what the engineer
  drew -- and the only ways to cross a cell boundary are a port or a declared rail.
* **A block's pins are its cell's ports.**  :func:`materialise_block_symbols` derives the symbol
  of every block part from the child cell (inputs left, outputs right, bus bits MSB-first), then
  records the derived pin set *in the document*.  Connectivity, the SVG export and the netlist all
  read that one record, so the picture and the netlist cannot disagree -- the failure mode that a
  "schematic to netlist" converter most often hides.
* **Nothing is guessed at compile time.**  Missing cell, port-count mismatch, unresolved
  ``{PARAM}``, ambiguous driver, bus width disagreement: each is a refusal with the cell path and
  the object named (see :mod:`kubara.project.erc`), never a silently defaulted value.
* **The netlist we emit is the same text a person could write by hand**, and the verification
  suite says so: the same design drawn and flattened agrees with the same design written flat,
  node by node, at 0.000e+00.
"""
from __future__ import annotations

import re

from ..core.errors import TopologyError
from ..core.project import (Port, Project, build_connectivity, connectivity_defects,
                            load_document, overlap_warnings)
from ..core.symbols import (ELEMENT_PIN_ARITY, SYMBOL_TO_ELEMENT, VISUAL_ONLY_SYMBOLS)
from .compiler import MODEL_LIBRARY, NETLIST_HEADER, _analysis_lines, _default_model, _line

__all__ = ["compile_hierarchy", "materialise_block_symbols", "block_symbol_id",
           "cell_element_lines", "param_names", "RESERVED_PART_PARAMS"]

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_PARAM_REF = re.compile(r"\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}")

#: keys in ``part.params`` that are compiler metadata, not SPICE instance parameters
RESERVED_PART_PARAMS = {"cell", "name", "symbol", "description", "reference"}


def block_symbol_id(cell_id: str) -> str:
    """The derived symbol id for a block instance of ``cell_id``."""
    return f"block:{cell_id}"


def _cell_name_for_netlist(project: Project, cell) -> str:
    """A legal, unique SPICE subckt name derived from the cell name."""
    base = re.sub(r"[^A-Za-z0-9_]", "_", cell.name or cell.id).upper() or f"CELL_{cell.id}"
    if base[0].isdigit():
        base = "C_" + base
    return base


def cell_names(project: Project) -> dict[str, str]:
    """``cell id -> subckt name``, refusing two cells that would collapse onto one name."""
    out: dict[str, str] = {}
    seen: dict[str, str] = {}
    for cell in project.cells:
        name = _cell_name_for_netlist(project, cell)
        if name in seen and seen[name] != cell.id:
            raise TopologyError(
                f"cells '{seen[name]}' and '{cell.id}' both map to netlist block name '{name}' -- "
                "rename one cell; the compiler will not merge two blocks by guessing")
        seen[name] = cell.id
        out[cell.id] = name
    return out


def materialise_block_symbols(project: Project) -> list[str]:
    """Re-export of :func:`kubara.core.project.materialise_block_symbols` (see that docstring)."""
    from ..core.project import materialise_block_symbols as _materialise
    return _materialise(project)


def param_names(text: str) -> list[str]:
    """The ``{PARAM}`` names referenced by one emitted line, in order of appearance."""
    return _PARAM_REF.findall(text or "")


# ---------------------------------------------------------------------------
# per-cell element lines
# ---------------------------------------------------------------------------
_ORDER = {"V": 0, "I": 0, "R": 1, "C": 1, "L": 1, "G": 2, "E": 2, "D": 3, "Q": 3, "M": 3, "SW": 4}


def cell_scope(project: Project, cell_id: str) -> dict:
    """The electrical scope of one cell: which pin is on which net, and what each port answers to.

    Split out of :func:`cell_element_lines` because a checker has to explain a design that the
    compiler refuses.  When an endpoint names no pin (or two parts share an id) the *netlist* is
    meaningless and :func:`compile_hierarchy` says so; the nets are still the best description of
    the drawing, and ERC/DRC exist to point at what is wrong with it.
    """
    cell = project.cell(cell_id)
    dsu, names = build_connectivity(project, cell_id)
    ground_roots: set[str] = set()
    for part in project.cell_parts(cell_id):
        if SYMBOL_TO_ELEMENT.get(part.symbol) == "GND":
            for pin in [p.name for p in project.symbol_of(part).pins]:
                ref = f"{part.id}:{pin}"
                if ref in dsu.parent:
                    ground_roots.add(dsu.find(ref))

    net_of: dict[str, str] = {}
    for member in dsu.parent:
        if member.startswith(("label:", "rail:", "port:")):
            continue
        root = dsu.find(member)
        net_of[member] = "0" if root in ground_roots else names.get(root, "N??")

    # A port is the cell's published name for a net, so the netlist must carry the port name even
    # when the designer connected the port by drawing rather than by labelling.
    groups = dsu.groups()
    port_nets: dict[str, str] = {}
    used = set(net_of.values())
    for bit in cell.port_names():
        root = dsu.find(f"port:{cell_id}:{bit}")
        members = groups.get(root, [f"port:{cell_id}:{bit}"])
        current = next((net_of[m] for m in members if m in net_of), "")
        if current == "0":
            port_nets[bit] = "0"
            continue
        if not current:
            port_nets[bit] = ""                      # nothing reaches this port: ERC reports it
            continue
        if _IDENT.match(bit) and bit not in used:
            for member_key in list(net_of):
                if net_of[member_key] == current:
                    net_of[member_key] = bit
            used.add(bit)
            port_nets[bit] = bit
        else:
            port_nets[bit] = current

    nets: dict[str, list[str]] = {}
    for net_name in sorted(set(net_of.values())):
        nets[net_name] = sorted(pin for pin, named in net_of.items() if named == net_name)
    for bit, net_name in port_nets.items():
        if net_name:
            nets.setdefault(net_name, [])
            nets[net_name].append(f"port:{cell_id}:{bit}")
    nets.setdefault("0", sorted(set(nets.get("0", []))))
    port_roots = {bit: dsu.find(f"port:{cell_id}:{bit}") for bit in cell.port_names()}
    return {"cell": cell_id, "net_of": net_of, "nets": nets, "port_nets": port_nets,
            "port_roots": port_roots, "has_ground": bool(ground_roots), "dsu": dsu, "names": names}


def cell_element_lines(project: Project, cell_id: str) -> dict:
    """Nets and element lines for one cell, in that cell's own naming scope.

    The returned ``net_of`` maps every endpoint reference (``part_id:PIN``) to the net name used
    in the emitted lines, which is what :mod:`kubara.project.erc` and the net-list CSV export
    consume.  Nothing here knows about SPICE syntax for hierarchy: block parts are reported in
    ``blocks`` so the caller can order definitions and instances correctly.
    """
    cell = project.cell(cell_id)
    scope = cell_scope(project, cell_id)
    net_of, port_nets = scope["net_of"], scope["port_nets"]

    lines: list[str] = []
    blocks: list[dict] = []
    couplings: list = []
    violations: list[str] = []
    unmapped: list[str] = []
    nets: dict[str, list[str]] = scope["nets"]

    prepared = []
    for part in project.cell_parts(cell_id):
        element_type = SYMBOL_TO_ELEMENT.get(part.symbol)
        if part.is_block:
            blocks.append(part)
            continue
        if _is_coupling(part):
            # A mutual-coupling statement is not a component: it has no terminals, it names two
            # inductors that are already on the cell.  Treating it as an element would have made the
            # compiler invent pins for it, which is how phantom nodes get into a netlist.
            couplings.append(part)
            continue
        if element_type is None:
            if part.symbol in VISUAL_ONLY_SYMBOLS:
                # v0.15 stage 3 rule: a shipped symbol with no model is *visual only*.
                # It draws with every datasheet pin and it nets normally, but it must not
                # "simulate" as an empty comment or an invented two-terminal stand-in --
                # the design is refused, by reference, until a real model lands.
                label = part.ref or part.id
                names = ""
                try:
                    names = ", ".join(p.name for p in project.symbol_of(part).pins)
                except TopologyError:
                    pass
                violations.append(
                    f"{label}: symbol '{part.symbol}' is visual only -- no simulation model "
                    f"exists for this part{', pins: ' + names if names else ''}; simulation is "
                    "blocked rather than approximated. Remove the part, or compile for layout "
                    "and netlists only (check/export still work)")
                unmapped.append(f"{part.ref or part.id}: symbol '{part.symbol}' is visual only "
                                "(no simulation model)")
                continue
            unmapped.append(f"{part.ref or part.id}: symbol '{part.symbol}' has no element mapping")
            continue
        try:
            symbol = project.symbol_of(part)
        except TopologyError as exc:
            violations.append(str(exc))
            continue
        pins = [p.name for p in symbol.pins]
        if element_type in ("PROBE", "GND"):
            continue
        # Never default a missing pin to the reference node.  An earlier version wrote
        # ``net_of.get(ref, "0")``, which turned any bookkeeping gap into a silent short to ground --
        # the worst kind of answer, because it is numerically plausible.  A pin with no net is an
        # error we report and skip; the component must not appear in the netlist at all.
        unnetted = [f"{part.id}:{pin}" for pin in pins if f"{part.id}:{pin}" not in net_of]
        if unnetted:
            violations.append(f"{part.ref or part.id}: pin(s) {', '.join(unnetted)} have no net on "
                              f"cell '{cell_id}' -- refusing to place them on the reference node")
            continue
        nodes = [net_of[f"{part.id}:{pin}"] for pin in pins]
        if len(pins) < 2:
            violations.append(f"{part.ref or part.id}: symbol has {len(pins)} pin(s); "
                              "a simulatable component needs at least two terminals")
            continue
        if element_type != "X":            # the potentiometer refusal is worded below, by name
            allowed = ELEMENT_PIN_ARITY.get(element_type)
            if allowed is None:
                violations.append(
                    f"{part.ref or part.id}: element '{element_type}' has no pin-count contract "
                    "in this compiler; the design is blocked, not guessed")
                continue
            if len(pins) not in allowed:
                violations.append(
                    f"{part.ref or part.id}: symbol '{part.symbol}' exposes {len(pins)} pin(s) "
                    f"({', '.join(pins)}) but a '{element_type}' netlist line takes "
                    f"{' or '.join(str(a) for a in allowed)} -- refusing to trim, reorder or "
                    "invent connections to make the count fit")
                continue
        prepared.append((_ORDER.get(element_type, 9), element_type, part, nodes, pins))
    prepared.sort(key=lambda item: item[1] + str(item[2].id))

    for _, element_type, part, nodes, pins in prepared:
        ref = part.ref or f"{element_type}{part.id}"
        model = part.model or _default_model(element_type, part)
        if element_type in ("D", "Q", "M", "SW") and not model:
            violations.append(f"{ref}: no model card selected for a semiconductor")
            continue
        if element_type == "X":
            # a potentiometer symbol is three resistive terminals, not a subckt instance
            violations.append(f"{ref}: potentiometer (taper) elements are not yet mapped to a "
                              "netlist construct -- wire it as two resistors or a coupling block")
            continue
        try:
            _check_param_refs(project, cell, part, ref)
            lines.append(_line(element_type, ref, nodes, part.value or "1", model))
        except TopologyError as exc:
            violations.append(str(exc))

    coil_refs = {p.ref or f"L{p.id}" for p in project.cell_parts(cell_id)
                 if SYMBOL_TO_ELEMENT.get(p.symbol) == "L"}
    for part in couplings:
        try:
            lines.append(_coupling_line(project, cell_id, part, coil_refs))
        except TopologyError as exc:
            violations.append(str(exc))

    return {"cell": cell_id, "lines": lines, "nets": nets, "net_of": net_of,
            "port_nets": port_nets, "port_roots": scope["port_roots"],
            "blocks": blocks, "violations": violations,
            "unmapped": unmapped, "has_ground": scope["has_ground"],
            "parts": [p.id for _, _, p, _, _ in prepared]}


def _is_coupling(part) -> bool:
    """True for a coupling annotation (a ``K`` statement drawn as a part, not wired as a device)."""
    return part.symbol == "coupler" or str(part.type).upper() in ("K", "COUPLE", "COUPLER")


def _coupling_line(project: Project, cell_id: str, part, coil_refs: set[str]) -> str:
    """``K1 LX_1 LY_2 0.98`` -- validated against the coils that actually exist on this cell.

    ``k`` carries the dot convention by its sign (v0.8), so the only things to check here are that
    the two named components exist, are inductors, are different coils, and that |k| <= 1.  A typo
    in a coil reference used to mean "the coupling line silently did nothing"; now it refuses.
    """
    ref = part.ref or f"K{part.id}"
    if not _IDENT.match(ref):
        raise TopologyError(f"coupling reference '{ref}' is not a valid name")
    pairs = re.split(r"[,\s]+", str(part.params.get("couple", "") or part.value or "").strip())
    if len(pairs) < 2:
        raise TopologyError(f"{ref}: a coupling statement names two inductors, e.g. params.couple="
                            "\"L1 L2\" (this one says '{' '.join(pairs)}')")
    coils = [c for c in pairs if not (_numberish(c) or _PARAM_REF.match(c))]
    k_text = next((c for c in pairs if _numberish(c) or _PARAM_REF.match(c)), "")
    if len(coils) != 2:
        raise TopologyError(f"{ref}: expected exactly two inductors, found {coils}")
    if not k_text:
        raise TopologyError(f"{ref}: no coupling coefficient given")
    for coil in coils:
        if coil not in coil_refs:
            raise TopologyError(f"{ref}: '{coil}' is not an inductor on cell '{cell_id}' "
                                f"(coils here: {sorted(coil_refs) or 'none'})")
    if coils[0] == coils[1]:
        raise TopologyError(f"{ref}: a coil cannot be coupled to itself")
    if _PARAM_REF.match(k_text):
        # the value arrives from the subckt scope, so the numeric checks below belong to the
        # parameter's own declaration (ERC-17 validates those) -- the coil checks above still apply
        return f"{ref} {coils[0]} {coils[1]} {k_text}"
    k = float(k_text)
    if abs(k) > 1:
        raise TopologyError(f"{ref}: |k| = {abs(k)} exceeds 1 -- that is more linked flux than exists")
    return f"{ref} {coils[0]} {coils[1]} {k_text}"


def _numberish(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def _check_param_refs(project: Project, cell, part, ref: str) -> None:
    """Refuse ``{NAME}`` that no scope can answer, before the parser has to guess."""
    text = (part.value or "") + " " + " ".join(str(v) for v in part.params.values())
    available = set(cell.params) | set(project.params)
    for name in param_names(text):
        if name.upper() not in {n.upper() for n in available}:
            raise TopologyError(
                f"{ref} in cell '{cell.id}': parameter '{name}' is referenced but not defined "
                f"(cell params: {sorted(cell.params) or 'none'}; project params: "
                f"{sorted(project.params) or 'none'})")


# ---------------------------------------------------------------------------
# whole-design compile
# ---------------------------------------------------------------------------
def _param_decls(project: Project, cell, name: str) -> list[str]:
    """.subckt parameter defaults, validated here so the parser never sees a typo as a number."""
    from ..core.units import parse_value

    out: list[str] = []
    for key, raw in sorted(cell.params.items(), key=lambda kv: str(kv[0]).upper()):
        if not _IDENT.match(str(key)):
            raise TopologyError(f"cell '{cell.id}': invalid parameter name '{key}'")
        text = str(raw)
        try:
            parse_value(text)
        except Exception as exc:                              # noqa: BLE001
            raise TopologyError(f"cell '{cell.id}': parameter '{key}' = '{text}' is not a number "
                                f"in engineering notation ({exc})") from exc
        out.append(f"{str(key).upper()}={text}")
    return out


def _instance_line(project: Project, parent: dict, names: dict[str, str], part) -> str:
    """One ``X`` line: reference, parent nets in child-port order, cell name, overrides.

    ``parent`` is the *containing* cell's compile data, because the nets substituted into an
    ``X`` line belong to the caller.  Reading them from the child instead would name a net that
    does not exist in the caller's scope -- the kind of bug that still simulates, and simulates a
    different circuit.
    """
    target = str(part.params.get("cell", "") or "")
    if not target:
        raise TopologyError(f"{part.ref or part.id}: a block instance needs params.cell (the cell "
                            "it instantiates)")
    if not project.has_cell(target):
        raise TopologyError(f"{part.ref or part.id}: block instantiates unknown cell '{target}'")
    child = project.cell(target)
    bits = child.port_names()
    ref = part.ref or f"X{part.id}"
    if not _IDENT.match(ref):
        raise TopologyError(f"block reference '{ref}' is not a valid instance name")
    net_of = parent["net_of"]
    connections: list[str] = []
    missing: list[str] = []
    for bit in bits:
        node = net_of.get(f"{part.id}:{bit}")
        if node is None:
            missing.append(bit)
            node = "0"
        connections.append(node)
    if missing:
        raise TopologyError(f"{ref}: block pins have no net in cell "
                            f"'{parent['cell']}': {', '.join(missing[:4])}"
                            + (" ..." if len(missing) > 4 else "")
                            + " -- connect each pin, or give the target cell fewer ports")
    if not bits:
        raise TopologyError(f"{part.ref or part.id}: cell '{target}' declares no ports, so an "
                            "instance of it can connect to nothing")
    overrides: list[str] = []
    for key, raw in sorted(part.params.items(), key=lambda kv: str(kv[0]).upper()):
        if str(key).lower() in RESERVED_PART_PARAMS:
            continue
        if not _IDENT.match(str(key)):
            raise TopologyError(f"{ref}: invalid instance parameter name '{key}'")
        overrides.append(f"{str(key).upper()}={raw}")
    return f"{ref} {' '.join(connections)} {names[target]}{' ' + ' '.join(overrides) if overrides else ''}"


def _cell_graph(project: Project, cell_data: dict) -> dict[str, list[tuple[str, str]]]:
    """``cell id -> [(instance ref, child cell id)]``, with recursion refused by instance path."""
    graph: dict[str, list[tuple[str, str]]] = {c.id: [] for c in project.cells}
    for cell in project.cells:
        for part in cell_data[cell.id]["blocks"]:
            target = str(part.params.get("cell", "") or "")
            if target == cell.id:
                raise TopologyError(f"{part.ref or part.id}: cell '{cell.id}' instantiates itself")
            graph[cell.id].append((part.ref or f"X{part.id}", target))
    return graph


def _reject_cycles(graph: dict[str, list[tuple[str, str]]]) -> None:
    def walk(node: str, trail: list[str]) -> None:
        for _ref, child in graph.get(node, []):
            if child in trail:
                raise TopologyError("hierarchy recursion: " + " -> ".join(trail + [child])
                                    + " -- a cell cannot contain itself")
            walk(child, trail + [child])

    for root in [n for n, edges in graph.items() if not any(n in [c for _, c in e] for e in graph.values())]:
        walk(root, [root])


def compile_hierarchy(document, *, analysis: str = "dc", settings: dict | None = None,
                      cell: str | None = None) -> dict:
    """Compile a v4 project document into a hierarchical netlist plus the evidence of how."""
    project = load_document(document)
    materialise_block_symbols(project)
    # Stage 1 gate.  A duplicate part id or an endpoint that names no pin makes the *identity* of a
    # net undefined: the union-find will happily build a net out of the typo, and the component pin
    # that was meant to be there quietly loses its connection (and, below, its net -- which used to
    # default to "0").  Compiling such a document produces a netlist that runs and is wrong, so we
    # refuse instead and name every offending reference.  Nothing is guessed, nothing defaults.
    defects = connectivity_defects(project)
    if defects:
        raise TopologyError(
            "the project cannot be compiled: " + "; ".join(d["message"] for d in defects))
    names = cell_names(project)

    roots = project.root_cells()
    if not roots:
        raise TopologyError("the project has no root cell (a cell with parent=null)")
    cell_data = {c.id: cell_element_lines(project, c.id) for c in project.cells}
    for cell in project.cells:
        for part in cell_data[cell.id]["blocks"]:
            target = str(part.params.get("cell", "") or "")
            if not project.has_cell(target):
                raise TopologyError(
                    f"{part.ref or part.id} in cell '{cell.id}': block instantiates unknown cell "
                    f"'{target or 'unset'}' -- create the subcell, or set params.cell to an existing "
                    f"cell (available: {', '.join(c.id for c in project.cells)})")
    graph = _cell_graph(project, cell_data)
    _reject_cycles(graph)

    violations: list[str] = []
    unmapped: list[str] = []
    instances: list[dict] = []
    cells_out: list[dict] = []
    for cid, data in cell_data.items():
        violations.extend(f"cell '{cid}': {v}" for v in data["violations"])
        unmapped.extend(f"cell '{cid}': {u}" for u in data["unmapped"])

    def emit_body(cid: str) -> list[str]:
        data = cell_data[cid]
        out = [f"* --- cell {project.path_of(cid)} ({len(data['parts'])} part(s), "
               f"{len(data['nets'])} net(s))"]
        out.extend(data["lines"])
        for part in data["blocks"]:
            try:
                out.append(_instance_line(project, data, names, part))
            except TopologyError as exc:
                violations.append(str(exc))
                continue
            child = project.cell(str(part.params.get("cell")))
            bits = child.port_names()
            instances.append({"ref": part.ref or f"X{part.id}", "cell": child.id,
                              "path": f"{project.path_of(cid)}/{part.ref or part.id}",
                              "connections": [{"port": b,
                                               "net": data["net_of"].get(f"{part.id}:{b}", "")}
                                              for b in bits]})
        return out

    def emit_definition(cid: str, seen: set[str]) -> list[str]:
        cell = project.cell(cid)
        port_names = [b for b in cell.port_names()]
        header = f".subckt {names[cid]} {' '.join(port_names)}"
        try:
            decls = _param_decls(project, cell, names[cid])
        except TopologyError as exc:
            violations.append(str(exc))
            decls = []
        if decls:
            header += " " + " ".join(decls)
        out = [header]
        for _ref, child in graph[cid]:
            if child in seen:
                continue
            out.extend(emit_definition(child, seen | {child}))
        out.extend(emit_body(cid))
        out.append(".ends")
        cells_out.append({"id": cid, "name": cell.name, "path": project.path_of(cid),
                          "block": names[cid], "ports": port_names,
                          "params": dict(cell.params), "parts": cell_data[cid]["parts"],
                          "nets": {k: v for k, v in cell_data[cid]["nets"].items()},
                          "port_nets": dict(cell_data[cid]["port_nets"]),
                          "port_roots": dict(cell_data[cid]["port_roots"]),
                          "depth": len(project.path_of(cid).split("/")) - 1,
                          "wrapped": True})
        return out

    lines: list[str] = [NETLIST_HEADER, f"* project: {project.name}",
                         f"* cells: {', '.join(project.path_of(c.id) for c in project.cells)}"]
    if project.params:
        for key, raw in sorted(project.params.items(), key=lambda kv: str(kv[0]).upper()):
            lines.append(f".param {str(key).upper()}={raw}")
    if project.globals:
        lines.append(".global " + " ".join(str(g) for g in project.globals))

    emitted: set[str] = set()
    for root in roots:
        lines.append(f"* root cell: {root.name} ({root.id})")
        for _ref, child in graph[root.id]:
            if child in emitted:
                continue
            emitted.add(child)
            lines.extend(emit_definition(child, {root.id, child}))
        lines.extend(emit_body(root.id))
        cells_out.append({"id": root.id, "name": root.name, "path": project.path_of(root.id),
                          "block": None, "ports": [p.name for p in root.ports],
                          "params": dict(root.params), "parts": cell_data[root.id]["parts"],
                          "nets": dict(cell_data[root.id]["nets"]),
                          "port_nets": dict(cell_data[root.id]["port_nets"]),
                          "depth": 0, "wrapped": False})
    for orphan in [c for c in project.cells
                   if c.id not in emitted and c.parent is not None]:
        violations.append(f"cell '{orphan.id}' is never instantiated -- its parts are not in the "
                          "circuit")

    model_block = _project_model_block(project)
    if model_block:
        lines.append(model_block)
    lines.extend(_analysis_lines(analysis, settings or {}))
    lines.append(".end")

    netlist = "\n".join(l for l in lines if l is not None) + "\n"
    root_id = roots[0].id
    # Coincident-pin contact is legal in this format, so it is reported and never refused -- but it
    # must be *said*, because "the part I just dropped happens to sit on the ground pin" is exactly
    # how the v0.14 smartphone project lost a connection without ever showing an error.
    overlaps = [w for c in project.cells for w in overlap_warnings(project, c.id)]
    warnings = [w["message"] for w in overlaps]
    return {
        "netlist": netlist,
        "nets": cell_data[root_id]["nets"],
        "violations": violations,
        "unmapped": unmapped,
        "warnings": warnings,
        "overlaps": overlaps,
        "cells": cells_out,
        "instances": instances,
        "globals": list(project.globals),
        "params": dict(project.params),
        "project": project,
        "symbols": project.symbols,
        "stats": {"parts": len(project.parts), "wires": len(project.wires),
                  "cells": len(project.cells), "instances": len(instances),
                  "nets": len(cell_data[root_id]["nets"]),
                  "mapped": sum(len(c["parts"]) for c in cells_out),
                  "depth": max((c["depth"] for c in cells_out), default=0)},
    }


def _project_model_block(project: Project) -> str:
    """Model cards: the generic bundled set plus the project's own custom cards.

    A custom card overrides a generic card of the same name; two cards with the same name and
    different definitions is a collision, not a preference, so it is refused (v0.8 documented the
    same rule for ``.model`` hoisting inside subcircuits).
    """
    needed: set[str] = set()
    for part in project.parts:
        kind = SYMBOL_TO_ELEMENT.get(part.symbol)
        if kind in MODEL_LIBRARY:
            needed.add((part.model or _default_model(kind, part)).upper())
    custom: dict[str, str] = {}
    for card in project.models:
        name = str(card.get("name", "")).upper()
        if not name or not _IDENT.match(name):
            raise TopologyError(f"custom model card has an invalid name '{card.get('name')}'")
        kind = str(card.get("kind", "")).upper()
        if kind not in ("D", "NPN", "PNP", "NMOS", "PMOS", "VSWITCH", "ISWITCH", "L", "C", "R"):
            raise TopologyError(f"model '{name}': unsupported model kind '{kind}' "
                                "(supported: D, NPN, PNP, NMOS, PMOS, VSWITCH, ISWITCH, R, L, C)")
        text = f".model {name} {kind}({str(card.get('params', '')).strip()})"
        if name in custom and custom[name] != text:
            raise TopologyError(f"model '{name}' is defined twice with different parameters")
        custom[name] = text
    lines: list[str] = []
    for card in sorted(needed):
        if card in custom:
            continue
        for kind, text in MODEL_LIBRARY.items():
            if text.split()[1].upper() == card:
                lines.append("* generic educational card -- not manufacturer-qualified")
                lines.append(text)
                break
    for name in sorted(custom):
        origin = next((c for c in project.models if str(c.get("name", "")).upper() == name), {})
        licence = origin.get("licence") or origin.get("license") or "declared in project"
        lines.append(f"* custom card '{name}' -- {licence}")
        for note in origin.get("notes", []) or []:
            lines.append(f"*   {note}")
        lines.append(custom[name])
    return "\n".join(lines)
