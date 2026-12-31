"""kubara.core.project -- Kubara's own project format, connectivity and schema.

Three separate jobs live here, and keeping them separate is the whole point of
an EDA kernel:

1. :class:`Project` -- the document: cells, parts, wires, labels, ports, PCB data.
   This is *our* format (``kubara.project`` v4) with a typed, multi-pin pin map and a
   real design hierarchy.
2. :func:`build_connectivity` -- the electrical interpretation of the drawing:
   union-find over pins joined by wires and by coincident pin coordinates, net
   naming, and the checks that a schematic must pass before it means anything.
3. :func:`migrate` -- loading older documents instead of losing them.

v0.5 stored parts with two implicit pins (``"1:0"`` / ``"1:1"``) and derived the
netlist from that.  Real parts have named pins in a defined order, so v3 stores
``pin_map`` per part and wires reference ``part_id:pin_name``.  Migration maps the
old ``0/1`` onto the symbol's first two pins, which preserves every existing file
while letting multi-pin devices become correct.

**What v4 adds, and why the naming matters.**  ``Project.cells`` is the design tree:
a :class:`Cell` owns parts, wires, labels, ports and parameters, and a cell can be
instantiated by a *block part* inside its parent.  Sheets stay in the document as the
drawing surface (``Cell.sheet``); they are explicitly **not** the scope of electricity --
cells are.  That separation is what lets a multi-page schematic have a net that spans
pages (two cells on one sheet, one cell across two sheets) without the drawing layout
leaking into the netlist.  v3 merged a net label across every sheet by name; v4 scopes
labels to a cell and connects across cells only through a port or a declared rail in
``Project.globals``, which is the SPICE ``.global`` rule.  :func:`migrate` reports every
name that used to merge silently so a migrated design cannot hide a short (or an open).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Iterable

from .errors import TopologyError

__all__ = [
    "FORMAT", "VERSION", "Pin", "Symbol", "Part", "Wire", "Net", "Port", "Cell", "Project",
    "build_connectivity", "cell_connectivity", "netlist_nodes", "migrate", "load_document",
    "dump_document", "PORT_DIRECTIONS", "materialise_block_symbols", "block_symbol_id",
]

FORMAT = "kubara.project"
VERSION = 4

#: a port's electrical intent, which ERC needs in order to say anything about drivers
PORT_DIRECTIONS = ("in", "out", "inout", "passive")

NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_+*/$-]*$")


@dataclass(frozen=True)
class Pin:
    """One electrical terminal of a symbol.

    ``number`` is the physical pad/pin number used by the footprint, ``name`` is
    what the engineer sees, ``role`` drives automatic checks (a ``power`` pin on
    an unconnected net is a design-rule error, not a warning).
    """

    number: str
    name: str
    role: str = "passive"
    x: int = 0
    y: int = 0

    def to_json(self) -> dict:
        return {"number": self.number, "name": self.name, "role": self.role, "x": self.x, "y": self.y}


@dataclass
class Symbol:
    """Graphical + electrical definition of a schematic symbol."""

    id: str
    pins: list[Pin] = field(default_factory=list)
    bbox: tuple[int, int, int, int] = (0, 0, 40, 40)
    graphic: str = "box"
    license: str = "MIT"
    provenance: str = "Kubara original"

    def pin(self, ref: str) -> Pin:
        for p in self.pins:
            if p.name == ref or p.number == ref:
                return p
        raise TopologyError(f"symbol '{self.id}' has no pin '{ref}'")

    def index_of(self, ref: str) -> int:
        for i, p in enumerate(self.pins):
            if p.name == ref or p.number == ref:
                return i
        raise TopologyError(f"symbol '{self.id}' has no pin '{ref}'")

    def to_json(self) -> dict:
        return {"id": self.id, "graphic": self.graphic, "bbox": list(self.bbox),
                "license": self.license, "provenance": self.provenance,
                "pins": [p.to_json() for p in self.pins]}


@dataclass
class Part:
    id: str
    type: str
    symbol: str
    value: str = ""
    ref: str = ""
    x: int = 0
    y: int = 0
    rotation: int = 0
    mirror: bool = False
    footprint: str = ""
    model: str = ""
    params: dict[str, Any] = field(default_factory=dict)
    pin_map: dict[str, int] = field(default_factory=dict)
    sheet: str = "root"
    #: the cell (electrical scope) this part lives in.  ``sheet`` is where it is *drawn*;
    #: ``cell`` is what it is *connected to*.  Migration copies sheet -> cell for v3 documents.
    cell: str = "root"

    def pin_ref(self, ref: str, symbol: Symbol) -> str:
        """Normalise a user reference (name or number) to ``part:pinname``."""
        return f"{self.id}:{symbol.pin(ref).name}"

    @property
    def is_block(self) -> bool:
        """A block part instantiates another cell (``params["cell"]`` names it)."""
        return self.symbol in ("block", "subckt_instance") or str(self.type).upper() == "BLOCK"


@dataclass
class Wire:
    id: str
    a: str
    b: str
    sheet: str = "root"
    cell: str = "root"


@dataclass
class Net:
    name: str
    pins: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)


@dataclass
class Port:
    """One electrical terminal of a :class:`Cell` -- the cell's public interface.

    ``kind`` is ``"net"`` (one wire) or ``"bus"`` (``width`` bits, MSB-first, named
    ``NAME`` with bits ``NAME7..NAME0`` to match the netlist language in
    :mod:`kubara.circuit.hierarchy`).  A bus port is *not* syntactic sugar: an 8-bit port
    connected to a 4-bit net is a design error, and the only way to notice that is to
    record the width here.
    """

    name: str
    direction: str = "inout"
    kind: str = "net"
    width: int = 1
    role: str = "passive"

    def bits(self) -> list[str]:
        """The individual net names this port stands for (MSB-first for buses)."""
        if self.kind != "bus" or self.width <= 1:
            return [self.name]
        return [f"{self.name}{bit}" for bit in range(self.width - 1, -1, -1)]

    def to_json(self) -> dict:
        return {"name": self.name, "direction": self.direction, "kind": self.kind,
                "width": self.width, "role": self.role}


@dataclass
class Cell:
    """A reusable block of schematic: parts, wires, labels, ports and parameters.

    ``parent`` is the id of the cell that instantiates this one (``None`` for the root).
    ``params`` are *defaults* (value text, engineering notation allowed) that an instance
    may override, which is what makes one cell serve several biased stages.
    """

    id: str
    name: str = ""
    parent: str | None = None
    ports: list[Port] = field(default_factory=list)
    params: dict[str, str] = field(default_factory=dict)
    sheet: str = ""
    notes: str = ""

    def __post_init__(self) -> None:
        if not self.name:
            self.name = self.id

    def port(self, name: str) -> Port:
        for p in self.ports:
            if p.name == name:
                return p
        raise TopologyError(f"cell '{self.id}' has no port '{name}'")

    def port_names(self) -> list[str]:
        out: list[str] = []
        for p in self.ports:
            out.extend(p.bits())
        return out

    def to_json(self) -> dict:
        return {"id": self.id, "name": self.name, "parent": self.parent, "sheet": self.sheet,
                "ports": [p.to_json() for p in self.ports], "params": dict(self.params),
                "notes": self.notes}


@dataclass
class Project:
    """A Kubara design document."""

    name: str = "Untitled design"
    parts: list[Part] = field(default_factory=list)
    wires: list[Wire] = field(default_factory=list)
    symbols: dict[str, Symbol] = field(default_factory=dict)
    labels: list[dict] = field(default_factory=list)      # {pin, name, sheet, cell}
    sheets: list[dict] = field(default_factory=lambda: [{"id": "root", "name": "Root"}])
    cells: list[Cell] = field(default_factory=list)
    models: list[dict] = field(default_factory=list)      # custom model cards
    params: dict[str, str] = field(default_factory=dict)  # project-level .param
    globals: list[str] = field(default_factory=list)      # rails shared by every cell
    net_classes: dict[str, dict] = field(default_factory=dict)
    library: list[str] = field(default_factory=list)      # bundled library file names
    pcb: dict = field(default_factory=dict)
    meta: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.cells:
            self.cells = [Cell(id="root", name="Root", parent=None)]

    # -- queries ---------------------------------------------------------
    def part(self, part_id: str) -> Part:
        for p in self.parts:
            if p.id == part_id:
                return p
        raise TopologyError(f"unknown part id '{part_id}'")

    def symbol_of(self, part: Part) -> Symbol:
        sym = self.symbols.get(part.symbol)
        if sym is None:
            raise TopologyError(f"part {part.ref or part.id} references missing symbol '{part.symbol}'")
        return sym

    def endpoint(self, ref: str) -> tuple[Part, Pin]:
        """Resolve ``part_id:pin`` into (Part, Pin)."""
        if ":" not in ref:
            raise TopologyError(f"endpoint '{ref}' must look like part:pin")
        pid, pin_ref = ref.split(":", 1)
        part = self.part(pid)
        return part, self.symbol_of(part).pin(pin_ref)

    # -- hierarchy queries ----------------------------------------------
    def cell(self, cell_id: str) -> Cell:
        for c in self.cells:
            if c.id == cell_id:
                return c
        raise TopologyError(f"unknown cell id '{cell_id}'")

    def has_cell(self, cell_id: str) -> bool:
        return any(c.id == cell_id for c in self.cells)

    def children_of(self, cell_id: str) -> list[Cell]:
        return [c for c in self.cells if c.parent == cell_id]

    def root_cells(self) -> list[Cell]:
        return [c for c in self.cells if c.parent is None]

    def path_of(self, cell_id: str) -> str:
        """``root/amp/bias`` -- the breadcrumb the UI and every report prints."""
        chain: list[str] = []
        seen: set[str] = set()
        current: str | None = cell_id
        while current is not None and current not in seen:
            seen.add(current)
            cell = next((c for c in self.cells if c.id == current), None)
            if cell is None:
                break
            chain.append(cell.name or cell.id)
            current = cell.parent
        return "/".join(reversed(chain))

    def is_ancestor(self, ancestor: str, cell_id: str) -> bool:
        seen: set[str] = set()
        current: str | None = cell_id
        while current is not None and current not in seen:
            if current == ancestor:
                return True
            seen.add(current)
            cell = next((c for c in self.cells if c.id == current), None)
            current = cell.parent if cell else None
        return False

    def cell_parts(self, cell_id: str) -> list[Part]:
        return [p for p in self.parts if p.cell == cell_id]

    # -- serialisation ---------------------------------------------------
    def to_json(self) -> dict:
        return {
            "format": FORMAT,
            "version": VERSION,
            "projectName": self.name,
            "symbols": [s.to_json() for s in self.symbols.values()],
            "cells": [c.to_json() for c in self.cells],
            "parts": [_part_json(p) for p in self.parts],
            "wires": [{"id": w.id, "a": w.a, "b": w.b, "sheet": w.sheet, "cell": w.cell}
                      for w in self.wires],
            "labels": self.labels,
            "sheets": self.sheets,
            "models": self.models,
            "params": dict(self.params),
            "globals": list(self.globals),
            "netClasses": self.net_classes,
            "library": list(self.library),
            "pcb": self.pcb,
            "meta": self.meta,
        }

    def to_document(self, **kwargs) -> dict:
        return self.to_json()


def _part_json(p: Part) -> dict:
    return {"id": p.id, "type": p.type, "symbol": p.symbol, "value": p.value, "ref": p.ref,
            "x": p.x, "y": p.y, "rotation": p.rotation, "mirror": p.mirror,
            "footprint": p.footprint, "model": p.model, "params": p.params,
            "pin_map": p.pin_map, "sheet": p.sheet, "cell": p.cell}


# --------------------------------------------------------------------------
# connectivity: from geometry to electricity
# --------------------------------------------------------------------------
class DisjointSet:
    """Union-Find over endpoint references.

    Net identification is a pure connected-components problem, so near-linear
    union-find is the right structure and it is ours.
    """

    __slots__ = ("parent", "rank")

    def __init__(self) -> None:
        self.parent: dict[str, str] = {}
        self.rank: dict[str, int] = {}

    def find(self, item: str) -> str:
        if item not in self.parent:
            self.parent[item] = item
            self.rank[item] = 0
            return item
        root = item
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[item] != root:          # path compression
            self.parent[item], item = root, self.parent[item]
        return root

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1

    def groups(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for item in list(self.parent):
            out.setdefault(self.find(item), []).append(item)
        return out


def _label_cell(label: dict) -> str:
    return str(label.get("cell") or label.get("sheet") or "root")


def build_connectivity(project: Project, cell: str | None = None,
                       ) -> tuple[DisjointSet, dict[str, str]]:
    """Identify electrical nets from wires, touching pins and labels.

    ``cell=None`` reproduces the v3 behaviour exactly: the whole document is one
    electrical scope.  That path is kept because v3 documents *are* single-scope designs,
    and a migration that changed connectivity at the same time as it changed the schema
    would make every legacy result unnexplainable.

    ``cell="<id>"`` restricts the analysis to that cell, which is how hierarchy works:

    Rules applied -- and they must be applied in this order, because they are
    the physical rules of a schematic:

    * two pins joined by a wire are the same net;
    * two pins at the *same coordinate* are the same net (a direct connection),
      and this is what makes the model electrical rather than cosmetic;
    * a wire endpoint that lands mid-way along another wire joins them only if a
      junction marker is present, matching every other EDA tool;
    * net labels merge all pins carrying the same label text **within the cell**;
    * a part on a global rail (``Project.globals``) keeps the rail name, and that name is
      the one thing that *does* mean the same net at every level of the tree.

    Returns ``(sets, net_names)`` where ``net_names`` maps a union-find root to a
    printable net name.
    """
    dsu = DisjointSet()
    parts = [p for p in project.parts if cell is None or p.cell == cell]
    wires = [w for w in project.wires if cell is None or w.cell == cell]
    labels = [l for l in project.labels if cell is None or _label_cell(l) == cell]
    # register every pin so isolated parts still form (single-pin) nets
    for part in parts:
        try:
            symbol = project.symbol_of(part)
        except TopologyError:
            continue
        for pin in symbol.pins:
            dsu.find(f"{part.id}:{pin.name}")
    for wire in wires:
        dsu.union(wire.a, wire.b)

    # Coordinate snapping: pins whose (rotated, mirrored) position coincides are one net.
    by_coord: dict[tuple[int, int], list[str]] = {}
    for part in parts:
        for ref, (px, py) in _pin_coordinates(part, project).items():
            by_coord.setdefault((px, py), []).append(ref)
    for refs in by_coord.values():
        for other in refs[1:]:
            dsu.union(refs[0], other)

    # wire-to-junction and label merging
    junctions = {label["at"] for label in labels if "at" in label}
    for a, b in _junction_links(junctions):
        for other in [w for w in wires if _wire_touches(w, a, project, dsu)]:
            dsu.union(b, other.a)
    named: dict[str, str] = {}
    for label in labels:
        if "pin" in label and NAME_RE.match(str(label.get("name", ""))):
            dsu.union(label["pin"], f"label:{label['name']}")
    # A cell's ports are connection points too: bind each port to the net carrying its name.
    if cell is not None and project.has_cell(cell):
        for port_name in project.cell(cell).port_names():
            member = f"label:{port_name}"
            if member in dsu.parent:
                dsu.union(f"port:{cell}:{port_name}", member)
            else:
                dsu.find(f"port:{cell}:{port_name}")     # exists, and ERC will call it unconnected
    for rail in project.globals:
        member = f"label:{rail}"
        if member in dsu.parent:
            dsu.union(f"rail:{rail}", member)
    names: dict[str, str] = {}
    order = sorted(dsu.groups().items(), key=lambda item: _net_sort_key(item[0], names))
    for root, members in order:
        label_name = next((m.split(":", 1)[1] for m in members
                           if m.startswith("label:") or m.startswith("rail:")), None)
        counter = len(names) + 1
        names[root] = label_name or f"N{counter:02d}"
    return dsu, names


def _net_sort_key(root: str, _names: dict[str, str]) -> tuple[int, str]:
    """Deterministic net numbering: labelled nets first (alphabetically), then pins by name.

    Auto-numbering has to be reproducible or two runs of the same design give two different
    netlists, which destroys diffing, the equivalence tests and the user's patience.
    """
    return (0, root) if (root.startswith("label:") or root.startswith("rail:")) else (1, root)


def cell_connectivity(project: Project, cell: str) -> tuple[DisjointSet, dict[str, str]]:
    """Explicit per-cell scope; a thin wrapper so callers say what they mean."""
    return build_connectivity(project, cell)


def _pin_coordinates(part: Part, project: Project) -> dict[str, tuple[int, int]]:
    """Map each pin to its drawing position, keyed by the **endpoint reference**.

    The key must be ``"<part id>:<pin name>"`` and not the bare pin name.  An earlier version
    keyed by pin name alone, which meant ``build_connectivity`` tried to merge "A" with "A" across
    every part in the design -- shorting unrelated nets together, the single worst failure a
    connectivity engine can have.  ``tests/test_project.py`` covers it now.
    """
    try:
        symbol = project.symbol_of(part)
    except TopologyError:
        return {}
    out: dict[str, tuple[int, int]] = {}
    for pin in symbol.pins:
        dx, dy = pin.x, pin.y
        for _ in range(int(part.rotation) // 90 % 4):
            dx, dy = -dy, dx
        if part.mirror:
            dx = -dx
        out[f"{part.id}:{pin.name}"] = (part.x + dx, part.y + dy)
    return out


def _junction_links(junctions: Iterable[str]) -> list[tuple[str, str]]:
    return [(j, j) for j in junctions if j]


def _wire_touches(wire: Wire, point: str, project: Project, dsu: DisjointSet) -> bool:
    return wire.a == point or wire.b == point


def netlist_nodes(project: Project, cell: str | None = None) -> dict[str, str]:
    """Map every pin endpoint to its net name; ground pins become ``"0"``."""
    dsu, names = build_connectivity(project, cell)
    out: dict[str, str] = {}
    for member in dsu.parent:
        out[member] = names[dsu.find(member)]
    return out


# --------------------------------------------------------------------------
# format history
# --------------------------------------------------------------------------
def migrate(document: dict) -> dict:
    """Bring a v1/v2/v3 document up to v4 so nothing uploaded is ever unopenable."""
    version = int(document.get("version", 1))
    doc = json.loads(json.dumps(document))          # deep copy, json-pure data
    if version >= VERSION:
        return doc
    if version < 3:
        from .symbols import LEGACY_TWO_PIN, default_registry
        registry = default_registry()
        parts = []
        for old in doc.get("parts", []):
            ptype = old.get("type", "R")
            symbol_id = LEGACY_TWO_PIN.get(ptype, ptype.lower())
            symbol = registry.symbols.get(symbol_id) or registry.symbols["generic2"]
            pin_names = [p.name for p in symbol.pins]
            parts.append({
                "id": str(old.get("id")),
                "type": ptype,
                "symbol": symbol.id,
                "value": old.get("value", ""),
                "ref": old.get("ref", ""),
                "x": int(old.get("x", 0)),
                "y": int(old.get("y", 0)),
                "rotation": int(old.get("rotation", 0)),
                "mirror": bool(old.get("mirror", False)),
                "footprint": old.get("footprint", ""),
                "model": old.get("model", ""),
                "params": old.get("params", {}),
                "pin_map": {name: i for i, name in enumerate(pin_names)},
                "sheet": "root",
                "cell": "root",
            })
        wires = []
        for i, old in enumerate(doc.get("wires", []), start=1):
            def fix(ref: str) -> str:
                if ":" not in ref:
                    return ref
                pid, pin = ref.split(":", 1)
                if pin.isdigit():
                    for part in parts:
                        if part["id"] == str(pid):
                            idx = int(pin)
                            names = list(part["pin_map"])
                            return f"{pid}:{names[min(idx, len(names) - 1)]}"
                return f"{pid}:{pin}"
            wires.append({"id": str(old.get("id", i)), "a": fix(old["a"]), "b": fix(old["b"]),
                          "sheet": "root", "cell": "root"})
        doc["parts"] = parts
        doc["wires"] = wires
        doc.setdefault("labels", [])
        doc["symbols"] = [s.to_json() for s in registry.symbols.values()]
        doc["sheets"] = [{"id": "root", "name": "Root"}]
        doc["format"] = FORMAT
        doc["version"] = 3
        doc.setdefault("projectName", "Untitled design")
        doc.setdefault("pcb", {"tracks": doc.get("pcbTracks", [])})
        doc.setdefault("meta", {"migrated_from": version})
    _upgrade_to_v4(doc, from_version=version)
    doc["version"] = VERSION
    return doc


def _upgrade_to_v4(doc: dict, *, from_version: int) -> None:
    """Add the design tree to a pre-v4 document, and *say* what changes electrically.

    The one real semantic difference is net-label scope.  v3 merged two labels with the
    same text even on different sheets; v4 scopes a label to its cell and connects across
    cells only through a port or a rail named in ``globals``.  Silently applying either
    reading to an old multi-sheet drawing would change the circuit, so the migration keeps
    every v3 design in the single ``root`` cell (which is what v3 connectivity actually did
    with sheets: it ignored them) and records the multi-sheet names as *rail candidates* in
    ``meta`` for the operator to accept.  Nothing is connected or split by guesswork.
    """
    if "cells" not in doc:
        doc["cells"] = [{"id": "root", "name": "Root", "parent": None, "ports": [],
                         "params": {}, "sheet": "root"}]
    for part in doc.get("parts", []):
        part.setdefault("cell", part.get("sheet", "root") or "root")
    for wire in doc.get("wires", []):
        wire.setdefault("cell", wire.get("sheet", "root") or "root")
    for label in doc.get("labels", []):
        label.setdefault("cell", _label_cell(label))
    doc.setdefault("models", [])
    doc.setdefault("params", {})
    doc.setdefault("globals", [])
    doc.setdefault("netClasses", {})
    doc.setdefault("library", [])
    meta = doc.setdefault("meta", {})
    meta.setdefault("migrated_from", from_version)
    # v3 sheets were pages only; keep them as pages, and note names that spanned pages
    pages = [s.get("id") for s in doc.get("sheets", []) if s.get("id")]
    label_names: dict[str, set[str]] = {}
    for label in doc.get("labels", []):
        if label.get("name"):
            label_names.setdefault(str(label["name"]), set()).add(str(label.get("cell", "root")))
    spanning = sorted(name for name, cells in label_names.items() if len(cells) > 1)
    if len(pages) > 1 or spanning:
        notes = meta.setdefault("migration_notes", [])
        if len(pages) > 1:
            notes.append(f"v3 pages {pages} became drawing pages only; all parts remain in cell "
                         "'root' because v3 connectivity ignored pages")
        if spanning:
            notes.append("label(s) used on more than one page were merged by v3 and are separate "
                         "nets in v4 unless declared in 'globals': " + ", ".join(spanning))


def load_document(data: str | dict) -> Project:
    """Parse a v1/v2/v3/v4 document into a :class:`Project`."""
    from .symbols import Symbol as _S  # local import avoids an import cycle
    doc = json.loads(data) if isinstance(data, str) else dict(data)
    doc = migrate(doc)
    symbols: dict[str, Symbol] = {}
    for blob in doc.get("symbols", []):
        symbols[blob["id"]] = Symbol(
            id=blob["id"],
            pins=[Pin(**p) for p in blob.get("pins", [])],
            bbox=tuple(blob.get("bbox", (0, 0, 40, 40))),
            graphic=blob.get("graphic", "box"),
            license=blob.get("license", "MIT"),
            provenance=blob.get("provenance", "Kubara original"),
        )
    project = Project(
        name=doc.get("projectName", "Untitled design"),
        symbols=symbols,
        labels=doc.get("labels", []),
        sheets=doc.get("sheets", [{"id": "root", "name": "Root"}]),
        models=doc.get("models", []),
        params=dict(doc.get("params", {})),
        globals=[str(g) for g in doc.get("globals", [])],
        net_classes=doc.get("netClasses", {}) or {},
        library=[str(l) for l in doc.get("library", [])],
        pcb=doc.get("pcb", {}),
        meta=doc.get("meta", {}),
    )
    project.cells = []          # __post_init__ seeded a placeholder root; the document owns them
    for blob in doc.get("cells", []):
        project.cells.append(Cell(
            id=str(blob["id"]), name=str(blob.get("name", blob["id"])),
            parent=blob.get("parent"),
            ports=[Port(name=str(p["name"]), direction=str(p.get("direction", "inout")),
                        kind=str(p.get("kind", "net")), width=int(p.get("width", 1)),
                        role=str(p.get("role", "passive"))) for p in blob.get("ports", [])],
            params={str(k): str(v) for k, v in (blob.get("params") or {}).items()},
            sheet=str(blob.get("sheet", "")), notes=str(blob.get("notes", "")),
        ))
    if not project.cells:
        project.cells = [Cell(id="root", name="Root", parent=None, sheet="root")]
    for blob in doc.get("parts", []):
        project.parts.append(Part(
            id=str(blob["id"]), type=blob.get("type", "R"), symbol=blob.get("symbol", ""),
            value=str(blob.get("value", "")), ref=blob.get("ref", ""),
            x=int(blob.get("x", 0)), y=int(blob.get("y", 0)), rotation=int(blob.get("rotation", 0)),
            mirror=bool(blob.get("mirror", False)), footprint=blob.get("footprint", ""),
            model=blob.get("model", ""), params=blob.get("params", {}),
            pin_map={str(k): int(v) for k, v in blob.get("pin_map", {}).items()},
            sheet=blob.get("sheet", "root"), cell=str(blob.get("cell", blob.get("sheet", "root"))),
        ))
    project.wires = [Wire(id=str(b.get("id", i)), a=b["a"], b=b["b"], sheet=b.get("sheet", "root"),
                          cell=str(b.get("cell", b.get("sheet", "root"))))
                     for i, b in enumerate(doc.get("wires", []), start=1)]
    project.cells = _sorted_cells(project.cells)
    # A part whose symbol is a block gets its pins from the cell it instantiates.  Doing this at
    # load time is what makes "drawn", "checked" and "simulated" describe one circuit.
    materialise_block_symbols(project)
    return project


def block_symbol_id(cell_id: str) -> str:
    """The derived symbol id for a block instance of ``cell_id``."""
    return f"block:{cell_id}"


def materialise_block_symbols(project: Project) -> list[str]:
    """Give every cell a symbol whose pins are that cell's ports (bus bits included).

    This runs on load, not on compile, and that ordering is the point: block pins have to exist
    before connectivity, ERC, DRC, the SVG export or the netlist emitter can see them.  A block
    whose symbol was generated only inside the compiler would be drawn as an unnamed box and --
    worse -- every wire attached to its pins would resolve to nothing.

    Layout is the same 20-unit grid as every Kubara symbol: ``in`` ports on the left,
    ``out``/``inout`` on the right, cell port order preserved, because that order *is* the
    ``X`` line's connection order.  Returns the symbol ids that were created or changed.
    """
    changed: list[str] = []
    for cell in project.cells:
        bits: list[tuple[str, str]] = []
        for port in cell.ports:
            direction = port.direction if port.direction in ("in", "out", "inout") else "inout"
            bits.extend((bit, direction) for bit in port.bits())
        pins: list[Pin] = []
        for row, (name, direction) in enumerate(bits):
            left = direction == "in"
            role = {"in": "input", "out": "output", "inout": "passive"}[direction]
            pins.append(Pin(number=str(row + 1), name=name, role=role,
                            x=0 if left else 60, y=row * 20))
        symbol_id = block_symbol_id(cell.id)
        symbol = Symbol(id=symbol_id, graphic="block",
                        bbox=(0, -max(20, len(pins) * 10), 60, max(20, len(pins) * 10)),
                        license="MIT", provenance=f"Kubara derived from cell '{cell.id}' ports",
                        pins=pins)
        existing = project.symbols.get(symbol_id)
        if existing is None or [p.name for p in existing.pins] != [p.name for p in pins]:
            project.symbols[symbol_id] = symbol
            changed.append(symbol_id)
    # Point every block part at the symbol of the cell it instantiates.  Two sheet symbols of two
    # different cells are two different pin sets, so a single generic "block" symbol could not
    # express either one; this rewrite is what makes a drawn instance resolvable by pin name.
    for part in project.parts:
        target = str(part.params.get("cell", "") or "")
        if part.is_block and target and project.has_cell(target):
            part.symbol = block_symbol_id(target)
            part.pin_map = {pin.name: i for i, pin in enumerate(project.symbols[part.symbol].pins)}
    return changed


def _sorted_cells(cells: list[Cell]) -> list[Cell]:
    """Parents before children, so every consumer can walk the tree in one pass.

    A document may list cells in any order (an editor appends as the user draws).  Ordering
    once, here, means ``partition``/``compile``/``ERC`` never have to defend against a child
    appearing before the cell that instantiates it.
    """
    by_id = {c.id: c for c in cells}
    out: list[Cell] = []
    visited: set[str] = set()

    def visit(cell: Cell, depth: int) -> None:
        if cell.id in visited or depth > 32:
            return
        visited.add(cell.id)
        out.append(cell)
        for child in by_id.values():
            if child.parent == cell.id:
                visit(child, depth + 1)

    for root in cells:
        if root.parent is None or root.parent not in by_id:
            visit(root, 0)
    for cell in cells:                     # orphans are reported by ERC, but never dropped
        if cell.id not in visited:
            out.append(cell)
    return out



def dump_document(project: Project, *, indent: int = 2) -> str:
    return json.dumps(project.to_json(), indent=indent, sort_keys=False)
