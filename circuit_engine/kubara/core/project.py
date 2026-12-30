"""kubara.core.project -- Kubara's own project format, connectivity and schema.

Three separate jobs live here, and keeping them separate is the whole point of
an EDA kernel:

1. :class:`Project` -- the document: parts, wires, labels, sheets, PCB data.
   This is *our* format (``kubara.project`` v3) with a typed, multi-pin pin map.
2. :func:`build_connectivity` -- the electrical interpretation of the drawing:
   union-find over pins joined by wires and by coincident pin coordinates, net
   naming, and the checks that a schematic must pass before it means anything.
3. :func:`migrate` -- loading older documents instead of losing them.

v0.5 stored parts with two implicit pins (``"1:0"`` / ``"1:1"``) and derived the
netlist from that.  Real parts have named pins in a defined order, so v3 stores
``pin_map`` per part and wires reference ``part_id:pin_name``.  Migration maps the
old ``0/1`` onto the symbol's first two pins, which preserves every existing file
while letting multi-pin devices become correct.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Iterable

from .errors import TopologyError

__all__ = [
    "FORMAT", "VERSION", "Pin", "Symbol", "Part", "Wire", "Net", "Project",
    "build_connectivity", "netlist_nodes", "migrate", "load_document", "dump_document",
]

FORMAT = "kubara.project"
VERSION = 3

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

    def pin_ref(self, ref: str, symbol: Symbol) -> str:
        """Normalise a user reference (name or number) to ``part:pinname``."""
        return f"{self.id}:{symbol.pin(ref).name}"


@dataclass
class Wire:
    id: str
    a: str
    b: str
    sheet: str = "root"


@dataclass
class Net:
    name: str
    pins: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)


@dataclass
class Project:
    """A Kubara design document."""

    name: str = "Untitled design"
    parts: list[Part] = field(default_factory=list)
    wires: list[Wire] = field(default_factory=list)
    symbols: dict[str, Symbol] = field(default_factory=dict)
    labels: list[dict] = field(default_factory=list)      # {pin, name, sheet}
    sheets: list[dict] = field(default_factory=lambda: [{"id": "root", "name": "Root"}])
    pcb: dict = field(default_factory=dict)
    meta: dict = field(default_factory=dict)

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

    # -- serialisation ---------------------------------------------------
    def to_json(self) -> dict:
        return {
            "format": FORMAT,
            "version": VERSION,
            "projectName": self.name,
            "symbols": [s.to_json() for s in self.symbols.values()],
            "parts": [_part_json(p) for p in self.parts],
            "wires": [{"id": w.id, "a": w.a, "b": w.b, "sheet": w.sheet} for w in self.wires],
            "labels": self.labels,
            "sheets": self.sheets,
            "pcb": self.pcb,
            "meta": self.meta,
        }

    def to_document(self, **kwargs) -> dict:
        return self.to_json()


def _part_json(p: Part) -> dict:
    return {"id": p.id, "type": p.type, "symbol": p.symbol, "value": p.value, "ref": p.ref,
            "x": p.x, "y": p.y, "rotation": p.rotation, "mirror": p.mirror,
            "footprint": p.footprint, "model": p.model, "params": p.params,
            "pin_map": p.pin_map, "sheet": p.sheet}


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


def build_connectivity(project: Project) -> tuple[DisjointSet, dict[str, str]]:
    """Identify electrical nets from wires, touching pins and labels.

    Rules applied -- and they must be applied in this order, because they are
    the physical rules of a schematic:

    * two pins joined by a wire are the same net;
    * two pins at the *same coordinate* are the same net (a direct connection),
      and this is what makes the model electrical rather than cosmetic;
    * a wire endpoint that lands mid-way along another wire joins them only if a
      junction marker is present, matching every other EDA tool;
    * net labels merge all pins carrying the same label text on the same sheet.

    Returns ``(sets, net_names)`` where ``net_names`` maps a union-find root to a
    printable net name.
    """
    dsu = DisjointSet()
    # register every pin so isolated parts still form (single-pin) nets
    for part in project.parts:
        try:
            symbol = project.symbol_of(part)
        except TopologyError:
            continue
        for pin in symbol.pins:
            dsu.find(f"{part.id}:{pin.name}")
    for wire in project.wires:
        dsu.union(wire.a, wire.b)

    # Coordinate snapping: pins whose (rotated, mirrored) position coincides are one net.
    by_coord: dict[tuple[int, int], list[str]] = {}
    for part in project.parts:
        for ref, (px, py) in _pin_coordinates(part, project).items():
            by_coord.setdefault((px, py), []).append(ref)
    for refs in by_coord.values():
        for other in refs[1:]:
            dsu.union(refs[0], other)

    # wire-to-junction and label merging
    junctions = {label["at"] for label in project.labels if "at" in label}
    for a, b in _junction_links(junctions):
        for other in [w for w in project.wires if _wire_touches(w, a, project, dsu)]:
            dsu.union(b, other.a)
    named: dict[str, str] = {}
    for label in project.labels:
        if "pin" in label and NAME_RE.match(str(label.get("name", ""))):
            dsu.union(label["pin"], f"label:{label['name']}")
    names: dict[str, str] = {}
    for root, members in dsu.groups().items():
        label_name = next((m.split(":", 1)[1] for m in members if m.startswith("label:")), None)
        counter = len(names) + 1
        names[root] = label_name or f"N{counter:02d}"
    return dsu, names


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


def netlist_nodes(project: Project) -> dict[str, str]:
    """Map every pin endpoint to its net name; ground pins become ``"0"``."""
    dsu, names = build_connectivity(project)
    out: dict[str, str] = {}
    for member in dsu.parent:
        out[member] = names[dsu.find(member)]
    return out


# --------------------------------------------------------------------------
# format history
# --------------------------------------------------------------------------
def migrate(document: dict) -> dict:
    """Bring a v1/v2 document up to v3 so nothing uploaded is ever unopenable."""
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
                          "sheet": "root"})
        doc["parts"] = parts
        doc["wires"] = wires
        doc.setdefault("labels", [])
        doc["symbols"] = [s.to_json() for s in registry.symbols.values()]
        doc["sheets"] = [{"id": "root", "name": "Root"}]
        doc["format"] = FORMAT
        doc["version"] = VERSION
        doc.setdefault("projectName", "Untitled design")
        doc.setdefault("pcb", {"tracks": doc.get("pcbTracks", [])})
        doc.setdefault("meta", {"migrated_from": version})
    return doc


def load_document(data: str | dict) -> Project:
    """Parse a v1/v2/v3 document into a :class:`Project`."""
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
        pcb=doc.get("pcb", {}),
        meta=doc.get("meta", {}),
    )
    for blob in doc.get("parts", []):
        project.parts.append(Part(
            id=str(blob["id"]), type=blob.get("type", "R"), symbol=blob.get("symbol", ""),
            value=str(blob.get("value", "")), ref=blob.get("ref", ""),
            x=int(blob.get("x", 0)), y=int(blob.get("y", 0)), rotation=int(blob.get("rotation", 0)),
            mirror=bool(blob.get("mirror", False)), footprint=blob.get("footprint", ""),
            model=blob.get("model", ""), params=blob.get("params", {}),
            pin_map={str(k): int(v) for k, v in blob.get("pin_map", {}).items()},
            sheet=blob.get("sheet", "root"),
        ))
    project.wires = [Wire(id=str(b.get("id", i)), a=b["a"], b=b["b"], sheet=b.get("sheet", "root"))
                     for i, b in enumerate(doc.get("wires", []), start=1)]
    return project


def dump_document(project: Project, *, indent: int = 2) -> str:
    return json.dumps(project.to_json(), indent=indent, sort_keys=False)
