"""kubara.project.erc -- electrical rule checks (ERC) and drawing rule checks (DRC).

Charter rule 2 says an invalid circuit must refuse, and the reason this file is separate from the
compiler is that a compiler *produces* a netlist while a checker *explains a design*.  Every rule
here reports the object, the cell path, and the edit that resolves it, and every rule has a test
that is deliberately a want-to-fail case.

Severity is not decoration:

``error``    -- the netlist would be wrong, unsafe or unanalyzable.  The compile path refuses to
                simulate a design carrying an unhandled error unless the caller asks explicitly.
``warning``  -- the netlist is legal but probably not what was meant (an undriven input, a rail
                that connects only one cell, a floating single-pin net left on purpose for probing).

Two rules deserve a word before the code:

* **Driver conflict (ERC-07).**  Two outputs on one net is not "the solver will sort it out": in a
  four-state sense it is contention, in an analog sense it is a zero-impedance loop.  Both give a
  number and both numbers are wrong, so it is an error.
* **Cross-cell labels (ERC-18).**  v3 merged a label across pages; v4 does not.  A name that appears
  in only one cell while being declared a rail, or a name that appears in several cells while
  *not* being declared, is exactly the ambiguity that produces a design that simulates and is not
  the circuit drawn -- so both directions are reported.
"""
from __future__ import annotations

import re

from ..core.errors import TopologyError
from ..core.project import load_document
from ..core.symbols import SYMBOL_TO_ELEMENT
from ..core.project import materialise_block_symbols
from .compiler import MODEL_LIBRARY
from .schematic import param_names

__all__ = ["Finding", "run_erc", "run_drc", "RULES", "report"]

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
GRID = 10

#: ``code -> (severity, title)`` -- the registry the docs and the UI table are generated from
RULES: dict[str, tuple[str, str]] = {
    "ERC-01": ("error", "Duplicate reference designator in one cell"),
    "ERC-02": ("error", "Part references a symbol that is not in the design"),
    "ERC-03": ("error", "Semiconductor without a model card"),
    "ERC-04": ("error", "Model card referenced but never defined"),
    "ERC-05": ("warning", "Net with a single pin carries no current"),
    "ERC-06": ("error", "No reference node (ground) in the design"),
    "ERC-07": ("error", "Two drivers on one net (contention)"),
    "ERC-08": ("warning", "Input pin is not driven"),
    "ERC-09": ("error", "Power pin is unconnected or not on a rail"),
    "ERC-10": ("error", "Cell port has nothing connected to it"),
    "ERC-11": ("error", "Block instance pins do not match the cell's ports"),
    "ERC-12": ("warning", "Instance port left open in the parent"),
    "ERC-13": ("error", "Bus width mismatch between a bus port and its connections"),
    "ERC-14": ("error", "Unknown or self-instantiating cell on a block part"),
    "ERC-15": ("warning", "Cell is defined but never instantiated"),
    "ERC-16": ("error", "Parameter referenced with no definition in any scope"),
    "ERC-17": ("error", "Parameter value is not a number in engineering notation"),
    "ERC-18": ("warning", "Rail name declared global appears in only one cell (or a shared name "
                           "is not declared global)"),
    "ERC-19": ("error", "Part value cannot be parsed as an engineering number"),
    "ERC-20": ("error", "Part or wire belongs to a cell that does not exist"),
    "ERC-22": ("error", "Two ports of one cell are shorted together"),
    "ERC-23": ("error", "Two cells collapse onto the same block name"),
    "ERC-24": ("warning", "Instance passes a parameter the cell does not declare"),
    "DRC-01": ("error", "Duplicate part id"),
    "DRC-02": ("error", "Wire endpoint does not resolve to a pin"),
    "DRC-03": ("error", "Two symbols overlap on the drawing"),
    "DRC-04": ("warning", "Pin is off the 10-unit capture grid"),
    "DRC-05": ("error", "Net label is invalid or attached to a pin that does not exist"),
    "DRC-06": ("error", "Coincident pins carry different labels"),
    "DRC-07": ("warning", "Part has no footprint (cannot be manufactured as drawn)"),
    "DRC-08": ("warning", "Part is connected only by landing on top of existing pins"),
}


class Finding(dict):
    """One rule violation.  A dict so the JSON API, the CSV export and the UI need no adapter."""

    def __init__(self, code: str, message: str, *, where: str = "", fix: str = "",
                 cell: str = "", ref: str = ""):
        severity, title = RULES.get(code, ("warning", " unspecified rule"))
        super().__init__(code=code, severity=severity, title=title, message=message,
                         where=where or cell or "design", fix=fix, cell=cell, ref=ref)

    @property
    def key(self) -> str:
        return f"{self['code']}@{self['where']}"


def _add(out: list[Finding], seen: set[str], finding: Finding) -> None:
    if finding.key not in seen:
        seen.add(finding.key)
        out.append(finding)


# ---------------------------------------------------------------------------
# ERC
# ---------------------------------------------------------------------------
def run_erc(document: dict, compiled: dict | None = None, *,
            treat_warnings_as_errors: bool = False) -> dict:
    """Electrical rule check over the design tree; returns findings plus an ``ok`` verdict."""
    project = load_document(document)
    materialise_block_symbols(project)
    find: list[Finding] = []
    seen: set[str] = set()
    ctx = compiled if compiled is not None and "cells" in compiled else None
    if ctx is None:
        from .schematic import compile_hierarchy
        try:
            ctx = compile_hierarchy(document)
        except TopologyError as exc:
            _add(find, seen, Finding("ERC-14", str(exc), where="compile",
                                     fix="resolve the structural error, then re-run ERC"))
            ctx = None
    if ctx is not None:
        cells = ctx["cells"]
    else:
        # The compiler refused the document, which is exactly when a checker earns its keep: ERC must
        # still read the nets of the drawing and name the offending objects instead of going quiet.
        from .schematic import cell_scope
        cells = [{"id": c.id, "path": project.path_of(c.id), "ports": c.port_names(),
                  **{key: cell_scope(project, c.id)[key] for key in ("nets", "port_nets")},
                  "parts": [p.id for p in project.cell_parts(c.id)]} for c in project.cells]

    _check_references(project, find, seen)
    _check_block_names(project, find, seen)
    _check_values(project, find, seen)
    _check_cells_and_blocks(project, cells, find, seen)
    _check_models(project, find, seen)
    _check_nets(project, cells, find, seen)
    _check_params(project, find, seen)
    _check_rails(project, find, seen)

    errors = sum(1 for f in find if f["severity"] == "error")
    warnings = sum(1 for f in find if f["severity"] == "warning")
    ok = errors == 0 and (warnings == 0 if treat_warnings_as_errors else True)
    return {"findings": [dict(f) for f in sorted(find, key=lambda f: (f["code"], f["where"]))],
            "errors": errors, "warnings": warnings, "ok": ok,
            "cells": len(project.cells), "checked": len(RULES)}


def _check_references(project, find, seen) -> None:
    per_cell: dict[str, dict[str, str]] = {}
    ids: dict[str, int] = {}
    for part in project.parts:
        ids[part.id] = ids.get(part.id, 0) + 1
        if not project.has_cell(part.cell):
            _add(find, seen, Finding("ERC-20", f"part '{part.ref or part.id}' is in cell "
                                     f"'{part.cell}', which does not exist",
                                     where=part.cell, ref=part.ref or part.id,
                                     fix="move the part into an existing cell or create that cell"))
            continue
        if not (part.is_block or part.symbol in ("coupler",)):
            try:
                project.symbol_of(part)
            except TopologyError as exc:
                _add(find, seen, Finding("ERC-02", str(exc), where=project.path_of(part.cell),
                                         ref=part.ref or part.id,
                                         fix="add the symbol to the library or re-point the part"))
                continue
        ref = (part.ref or "").strip()
        if not ref:
            continue
        slot = per_cell.setdefault(part.cell, {})
        if ref in slot and slot[ref] != part.id:
            _add(find, seen, Finding("ERC-01", f"reference '{ref}' is used by parts {slot[ref]} and "
                                     f"{part.id} in one cell", where=project.path_of(part.cell),
                                     ref=ref,
                                     fix="reference designators must be unique within a cell"))
        slot[ref] = part.id


def _check_cells_and_blocks(project, cells, find, seen) -> None:
    instantiated: set[str] = set()
    for cell in project.cells:
        for part in project.cell_parts(cell.id):
            if not part.is_block:
                continue
            target = str(part.params.get("cell", "") or "")
            where = f"{project.path_of(cell.id)}/{part.ref or part.id}"
            if not target:
                _add(find, seen, Finding("ERC-14", f"block '{part.ref or part.id}' does not name a "
                                         "cell", where=where,
                                         fix="set params.cell to the cell this block instantiates"))
                continue
            if not project.has_cell(target):
                _add(find, seen, Finding("ERC-14", f"block '{part.ref or part.id}' instantiates "
                                         f"unknown cell '{target}'", where=where,
                                         fix="create the subcell or correct the reference"))
                continue
            if target == cell.id:
                _add(find, seen, Finding("ERC-14", f"cell '{cell.id}' instantiates itself",
                                         where=where, fix="a block cannot contain itself"))
                continue
            instantiated.add(target)
            child = project.cell(target)
            bits = child.port_names()
            try:
                symbol = project.symbol_of(part)
                pins = [p.name for p in symbol.pins]
            except TopologyError:
                pins = []
            if pins and pins != bits:
                _add(find, seen, Finding("ERC-11", f"block '{part.ref or part.id}' has pins "
                                         f"{pins} but cell '{target}' declares ports {bits}",
                                         where=where,
                                         fix="regenerate the block symbol from the cell's ports"))
            for bit in bits:
                _net, connected = connection_state(cells, cell.id, part.id, bit)
                if not connected:
                    _add(find, seen, Finding("ERC-12", f"port '{bit}' of instance "
                                             f"'{part.ref or part.id}' reaches nothing on this sheet "
                                             f"(its net '{_net or 'none'}' carries no other pin)",
                                             where=where,
                                             fix="wire the pin, label its net after the port, or "
                                                 "remove the port from the cell"))
            buses = [p for p in child.ports if p.kind == "bus" and p.width > 1]
            for port in buses:
                present = [b for b in port.bits()
                           if connection_state(cells, cell.id, part.id, b)[1]]
                if 0 < len(present) < len(port.bits()):
                    _add(find, seen, Finding("ERC-13", f"bus port '{port.name}' (width "
                                             f"{port.width}) of instance '{part.ref or part.id}' "
                                             f"is only partly connected: {present}", where=where,
                                             fix="connect every bit, or declare a narrower port"))


    _check_unused_cells(project, instantiated, find, seen)


def _check_block_names(project, find, seen) -> None:
    """Two cells whose names collapse onto one ``.subckt`` word is a compile-time ambiguity."""
    from .schematic import cell_names

    try:
        cell_names(project)
    except TopologyError as exc:
        _add(find, seen, Finding("ERC-23", str(exc), where=project.name,
                                 fix="rename one cell so each block gets its own netlist name"))


def _check_values(project, find, seen) -> None:
    """A passive or source value that no parser can read must stop the design, not the solver."""
    from ..core.units import parse_value

    for part in project.parts:
        kind = SYMBOL_TO_ELEMENT.get(part.symbol)
        if kind not in ("R", "C", "L", "V", "I", "E", "G", "F", "H", "SW"):
            continue
        text = str(part.value or "").strip()
        if not text or "{" in text:
            continue                      # parameter expressions are ERC-16's business
        if re.match(r"^(PULSE|SIN|EXP|PWL|DC\b|AC\b)", text, re.IGNORECASE):
            continue                      # waveform/analysis clauses belong to the source parser
        try:
            value = parse_value(text)
        except Exception as exc:                              # noqa: BLE001
            _add(find, seen, Finding("ERC-19", f"{part.ref or part.id}: value '{text}' is not an "
                                     f"engineering number ({exc})", where=project.path_of(part.cell),
                                     ref=part.ref or part.id,
                                     fix="write it like 4k7, 2u2, 1e-9, or reference {PARAM}"))
            continue
        if kind in ("R", "L", "C") and value < 0:
            _add(find, seen, Finding("ERC-19", f"{part.ref or part.id}: {kind} value {text} is "
                                     "negative, which no passive component is",
                                     where=project.path_of(part.cell), ref=part.ref or part.id,
                                     fix="a negative R/L/C means a sign slip in the drawing"))


def _endpoints(project, cell_id: str) -> set[str]:
    out: set[str] = set()
    for part in project.cell_parts(cell_id):
        try:
            pins = [p.name for p in project.symbol_of(part).pins]
        except TopologyError:
            pins = list(part.pin_map)
        out.update(f"{part.id}:{pin}" for pin in pins)
    return out


def net_of_member(cells, cell_id: str, part_id: str, bit: str) -> str:
    """The net name a block pin landed on, or ``""`` when the pin is unconnected."""
    return connection_state(cells, cell_id, part_id, bit)[0]


def connection_state(cells, cell_id: str, part_id: str, bit: str) -> tuple[str, bool]:
    """``(net name, really connected?)`` for one pin of an instance.

    Every pin of every part sits on *some* net the moment connectivity runs -- an isolated pin
    simply gets an auto name like ``N04``.  So "this bit of the bus arrived" cannot mean "the pin
    has a net", which would be true of an unconnected pin too.  It means the net carries something
    else as well, or the designer named the net after the bit (a label), which is the second legal
    way to declare an interface connection.
    """
    member = f"{part_id}:{bit}"
    for entry in cells:
        if entry["id"] != cell_id:
            continue
        for net, members in (entry.get("nets") or {}).items():
            if member not in members:
                continue
            others = [m for m in members if m != member and not m.startswith("port:")]
            return net, bool(others) or net == bit
    return "", False


def _driverendpoints(project, cell_id: str) -> dict[str, list[str]]:
    """Endpoints that *impose* a voltage or current, by pin role and by element family."""
    out: dict[str, list[str]] = {}
    for part in project.cell_parts(cell_id):
        kind = SYMBOL_TO_ELEMENT.get(part.symbol)
        try:
            pins = project.symbol_of(part).pins
        except TopologyError:
            continue
        for pin in pins:
            drives = pin.role == "output" or (pin.role == "power" and kind in ("V", "I"))
            if drives:
                out.setdefault(f"{part.id}:{pin.name}", []).append(part.ref or part.id)
    return out


def _check_unused_cells(project, instantiated: set[str], find, seen) -> None:
    for cell in project.cells:
        if cell.parent is None or cell.id in instantiated:
            continue
        _add(find, seen, Finding("ERC-15", f"cell '{cell.id}' ({cell.name}) is defined but no block "
                                 "instantiates it, so none of its parts are in the circuit",
                                 where=project.path_of(cell.id),
                                 fix="place a sheet symbol for it, or delete the cell"))


def _check_models(project, find, seen) -> None:
    defined = {card.split()[1].upper() for card in MODEL_LIBRARY.values()}
    for card in project.models:
        name = str(card.get("name", "")).upper()
        if name:
            if name in defined and not _same_card(project, name, card):
                pass
            defined.add(name)
    try:
        from .library import bundled_card_names
        defined |= bundled_card_names()
    except Exception:                                            # pragma: no cover - defensive
        pass
    for part in project.parts:
        kind = SYMBOL_TO_ELEMENT.get(part.symbol)
        if kind not in ("D", "Q", "M", "SW"):
            continue
        name = (part.model or "").strip().upper()
        where = project.path_of(part.cell)
        if not name:
            _add(find, seen, Finding("ERC-03", f"{part.ref or part.id}: a {kind} needs a model card",
                                     where=where, ref=part.ref or part.id,
                                     fix="select a model, or add a .model card to the project"))
        elif name not in defined:
            _add(find, seen, Finding("ERC-04", f"{part.ref or part.id}: model '{name}' is not "
                                     "defined by the project, the bundled libraries or the generic "
                                     "set", where=where, ref=part.ref or part.id,
                                     fix="add the card to project.models, or list a bundled "
                                         "library file in project.library"))


def _same_card(project, name, card) -> bool:
    return True


def _check_nets(project, cells, find, seen) -> None:
    ground_symbols = sum(1 for part in project.parts
                         if SYMBOL_TO_ELEMENT.get(part.symbol) == "GND" or part.symbol == "ground")
    for entry in cells:
        cid, path = entry["id"], entry["path"]
        nets = entry.get("nets") or {}
        drivers = _driverendpoints(project, cid)
        port_net_names = {n for n in (entry.get("port_nets") or {}).values() if n}
        rail_names = set(project.globals)
        # Nets a cell only *sees* through its interface have no driver inside the cell by design:
        # the driver lives in the caller.  Calling those floating or undriven would make every
        # hierarchical design look broken, so they are exempt from the three advisories below.
        interface = port_net_names | rail_names
        for net, members in nets.items():
            endpoints = [m for m in members if not m.startswith("port:")]
            where = path
            if net != "0" and len(endpoints) == 1 and net not in interface:
                _add(find, seen, Finding("ERC-05", f"net '{net}' in this cell has one pin "
                                         f"({endpoints[0]}) -- nothing can source or sink current "
                                         "into it", where=where,
                                         fix="connect the pin, label it to another net, or delete it"))
            driver_refs = {r for member in endpoints for r in drivers.get(member, [])}
            if len(driver_refs) > 1:
                _add(find, seen, Finding("ERC-07", f"net '{net}' is driven by {sorted(driver_refs)}",
                                         where=where,
                                         fix="separate the nets, or add the impedance that real "
                                             "outputs have"))
            inputs = [m for m in endpoints if _is_input(project, cid, m)]
            passives = [m for m in endpoints if _is_passive(project, cid, m)]
            if inputs and not driver_refs and net != "0" and net not in interface \
                    and not passives:
                _add(find, seen, Finding("ERC-08", f"net '{net}' feeds {inputs} but no driver "
                                         "connects to it", where=where,
                                         fix="drive the input, or tie it to a level"))
            for member in endpoints:
                if _role_of(project, cid, member) == "power" and len(endpoints) < 2 \
                        and net not in interface:
                    _add(find, seen, Finding("ERC-09", f"power pin {member} is alone on net "
                                             f"'{net}'", where=where,
                                             fix="connect the supply pin to its rail"))
        for bit, net in (entry.get("port_nets") or {}).items():
            if net == "":
                _add(find, seen, Finding("ERC-10", f"port '{bit}' of cell '{cid}' has nothing "
                                         "connected inside the cell", where=path,
                                         fix="wire the port or remove it from the cell"))
        port_groups: dict[str, list[str]] = {}
        # Grouped by union-find root, not by printed name: renaming a net after its port can make
        # two shorted ports *look* differently named, and a short is a short whatever the label says.
        for bit, root in (entry.get("port_roots") or {}).items():
            if (entry.get("port_nets") or {}).get(bit):
                port_groups.setdefault(root, []).append(bit)
        for net, bits in port_groups.items():
            if len(bits) > 1:
                _add(find, seen, Finding("ERC-22", f"ports {bits} of cell '{cid}' are the same net "
                                         f"'{net}'", where=path,
                                         fix="shorted ports make the cell's interface ambiguous -- "
                                             "separate them"))
    if not ground_symbols:
        _add(find, seen, Finding("ERC-06", "no ground symbol anywhere in the design, so node "
                                 "voltages have no reference", where=project.name,
                                 fix="place a ground symbol in the root cell"))


def _is_input(project, cell_id: str, member: str) -> bool:
    return _role_of(project, cell_id, member) == "input"


def _is_passive(project, cell_id: str, member: str) -> bool:
    """R / C / L on the net: a signal can arrive through one without a driver living on the net.

    A capacitor-coupled or resistively-coupled analog input is normal design, not an error.  The
    rule that *is* useful -- and the one this implements -- is "an input pin whose net contains a
    driver or a passive path is fine; an input pin alone on a net is not".
    """
    pid = member.split(":", 1)[0]
    try:
        return SYMBOL_TO_ELEMENT.get(project.part(pid).symbol) in ("R", "C", "L")
    except TopologyError:
        return False


def _role_of(project, cell_id: str, member: str) -> str:
    if ":" not in member:
        return "passive"
    pid, pin = member.split(":", 1)
    try:
        part = project.part(pid)
        return project.symbol_of(part).pin(pin).role
    except TopologyError:
        return "passive"


def _check_params(project, find, seen) -> None:
    from ..core.units import parse_value

    def numeric(text: str) -> bool:
        try:
            parse_value(str(text))
            return True
        except Exception:                                        # noqa: BLE001
            return False

    project_params = {k.upper() for k in project.params}
    for key, raw in project.params.items():
        if not numeric(raw):
            _add(find, seen, Finding("ERC-17", f"project parameter '{key}' = '{raw}' is not a "
                                     "number in engineering notation", where=project.name,
                                     fix="use a value like 4k7, 2u2, 1e-9, or {EXPR} later"))
    for cell in project.cells:
        available = {k.upper() for k in cell.params} | project_params
        for key, raw in cell.params.items():
            refs = param_names(str(raw))
            if refs:
                _add(find, seen, Finding("ERC-17", f"cell '{cell.id}' parameter '{key}' = '{raw}' "
                                         "references another parameter; subckt defaults must be "
                                         "numbers", where=project.path_of(cell.id),
                                         fix="give the default as a plain value"))
                continue
            if not numeric(raw):
                _add(find, seen, Finding("ERC-17", f"cell '{cell.id}' parameter '{key}' = '{raw}' "
                                         "is not a number in engineering notation",
                                         where=project.path_of(cell.id),
                                         fix="use e.g. 2k, 4u7, 1e-9"))
        for part in project.cell_parts(cell.id):
            texts = [part.value, *map(str, part.params.values())]
            for text in texts:
                for name in param_names(text):
                    if name.upper() not in available:
                        _add(find, seen, Finding("ERC-16", f"{part.ref or part.id} uses {{{name}}} "
                                                 f"but no cell parameter or project parameter "
                                                 f"defines it", where=project.path_of(cell.id),
                                                 ref=part.ref or part.id,
                                                 fix=f"add {name}=<value> to the cell parameters "
                                                     f"or to the instance"))
    for cell in project.cells:
        for part in project.cell_parts(cell.id):
            if not part.is_block:
                continue
            target = str(part.params.get("cell", "") or "")
            if not project.has_cell(target):
                continue
            declared = {k.upper() for k in project.cell(target).params}
            for key in part.params:
                if str(key).lower() in ("cell", "name", "symbol", "description", "reference"):
                    continue
                if str(key).upper() not in declared:
                    _add(find, seen, Finding("ERC-24", f"instance '{part.ref or part.id}' passes "
                                             f"'{key}=' but cell '{target}' declares no such "
                                             "parameter", where=project.path_of(cell.id),
                                             fix=f"declare {key} as a parameter of cell "
                                                 f"'{target}', or drop it from the instance"))


def _check_rails(project, find, seen) -> None:
    users: dict[str, set[str]] = {}
    for label in project.labels:
        name = str(label.get("name", ""))
        if name:
            users.setdefault(name, set()).add(str(label.get("cell", "root")))
    declared_ports: set[str] = set()
    for cell in project.cells:
        for port in cell.ports:
            declared_ports.add(port.name)
            users.setdefault(port.name, set()).add(cell.id)
        for bit in cell.port_names():
            declared_ports.add(bit)
    declared = {str(r) for r in project.globals}
    for rail in sorted(declared):
        if len(users.get(rail, ())) < 2:
            _add(find, seen, Finding("ERC-18", f"rail '{rail}' is declared global but names a net "
                                     f"in only {len(users.get(rail, ()))} cell(s)",
                                     where=project.name,
                                     fix="use the rail on the sheets it should reach, or stop "
                                         "declaring it global"))
    for name, cell_ids in sorted(users.items()):
        if len(cell_ids) > 1 and name not in declared and name not in declared_ports:
            _add(find, seen, Finding("ERC-18", f"'{name}' labels nets in {sorted(cell_ids)}; in v4 "
                                     "those are separate nets unless the name is declared in "
                                     "globals", where=project.name,
                                     fix=f"add '{name}' to project.globals to make it one rail, or "
                                         f"give the cells distinct names"))


def report(*documents: dict, document: dict | None = None, title: str = "Rules report",
           include_ok: bool = False) -> str:
    """Markdown table of every finding for one or more documents, for CLI / docs / the UI panel."""
    docs = [d for d in documents] + ([document] if document is not None else [])
    from .drc import run_drc                        # local import: drc imports this module

    rows = [f"## {title}", "",
            "| Rule | Severity | Where | Message |", "|---|---|---|---|"]
    counts = {"error": 0, "warning": 0}
    for doc in docs:
        for result in (run_erc(doc), run_drc(doc)):
            for finding in result["findings"]:
                if finding["severity"] == "ok" and not include_ok:
                    continue
                counts[finding["severity"]] = counts.get(finding["severity"], 0) + 1
                rows.append(f"| {finding['code']} | {finding['severity']} | {finding['where']} | "
                            f"{finding['title']} -- {finding['message']} |")
    if len(rows) == 5:
        rows.insert(3, "| -- | -- | -- | no findings: every rule passed |")
    rows.append("")
    rows.append(f"Rules checked: {len(RULES)} (ERC + DRC). Errors: {counts['error']}, "
                f"warnings: {counts['warning']}.")
    return "\n".join(rows)
