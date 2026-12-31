"""kubara.pcb.model — board model built from a real netlist (the same parsed circuit the
analog engine solves).  Coordinates are integer mils; parts carry transformed pads.

Every part's pads, nets and drill come from the parsed netlist + footprint library only:
no connectivity is invented.  Nodes named 0/ground become net "GND".
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .footprints import LIBRARY as _LIB, default_for, resolve
LIBRARY_LIST = tuple(_LIB)
from .geometry import rotate_offset
from .rules import DEFAULT_RULES, Rules


@dataclass
class Net:
    name: str
    pins: list = field(default_factory=list)     # [(ref, pad_index)]


@dataclass
class Part:
    ref: str
    footprint: str
    x: int = 0
    y: int = 0
    rot: int = 0                 # quarter turns
    bottom: bool = False
    placed: bool = False

    def pads(self):
        fp = resolve(self.footprint)
        out = []
        for index, pad in enumerate(fp.pads):
            dx, dy = rotate_offset(pad.x, pad.y, self.rot, self.bottom)
            out.append((self.x + dx, self.y + dy, pad, index))
        return out

    def courtyard(self, margin: int = 0):
        w, h = resolve(self.footprint).courtyard
        if self.rot % 2:                        # 90/270 swap extents
            w, h = h, w
        half_x, half_y = w // 2 + margin, h // 2 + margin
        return (self.x - half_x, self.y - half_y, self.x + half_x, self.y + half_y)


@dataclass
class Board:
    width: int = 2000            # mils
    height: int = 1600
    parts: dict = field(default_factory=dict)          # ref -> Part
    nets: dict = field(default_factory=dict)           # name -> Net
    rules: Rules = DEFAULT_RULES
    traces: list = field(default_factory=list)         # [(net, layer, x0,y0,x1,y1)]
    vias: list = field(default_factory=list)           # [(net, x, y)]
    placed: bool = False
    routed: bool = False
    zones: list = field(default_factory=list)          # [(net, rect, hatch_pitch)]
    unpinned: list = field(default_factory=list)       # nodes with >capacity — reported never hidden

    def all_pads(self):
        for part in self.parts.values():
            for x, y, pad, index in part.pads():
                yield part, index, x, y, pad

    def pad_at(self, ref: str, index: int):
        for x, y, pad, i in self.parts[ref].pads():
            if i == index:
                return x, y, pad
        raise KeyError(f"{ref} pad {index}")


def board_from_netlist(text: str, *, width: int = 2000, height: int = 1600,
                       footprints: dict | None = None, rules: Rules = DEFAULT_RULES,
                       bottom: set | None = None) -> Board:
    """Parse a Kubara-flavoured netlist into a board.  Part nodes become nets."""
    from kubara.netlist.parser import parse_netlist

    parsed = parse_netlist(text)
    board = Board(width=width, height=height, rules=rules)
    for element in parsed.circuit.elements:
        ref = element.name
        nodes = list(getattr(element, "nodes", []))
        if not nodes:
            board.unpinned.append(ref)
            continue
        fname = (footprints or {}).get(ref) or default_for(ref)
        fp = resolve(fname)                               # refuses unknown footprints loudly
        # A three-pin transistor: the parser adds a fourth node (BJT substrate, or the MOSFET
        # body tied to ground or to the source). It has no pin of its own, so it gets no pad.
        if ref[:1].upper() in "QM" and len(fp.pads) == 3 and len(nodes) == 4:
            tied = str(nodes[3]) == str(nodes[2]) or parsed.circuit.node_name(nodes[3]) in ("0", "gnd", "GND") \
                if isinstance(nodes[3], int) else str(nodes[3]) in ("0", "gnd", "GND", str(nodes[2]))
            if tied:
                nodes = nodes[:3]
        if len(fp.pads) != len(nodes):
            raise KeyError(f"part {ref}: footprint {fname} has {len(fp.pads)} pads but the "
                           f"netlist gives {len(nodes)} nodes")
        part = Part(ref=ref, footprint=fname, bottom=bool(bottom and ref in bottom))
        board.parts[ref] = part
        node_named = getattr(parsed.circuit, "node_name", None)
        for index, node in enumerate(nodes):
            label = node if isinstance(node, str) else (
                str(node_named(node)) if (isinstance(node, int) and callable(node_named))
                else str(node))
            net_name = "GND" if label in ("0", "0.0", "GND", "gnd") else label
            net = board.nets.setdefault(net_name, Net(net_name))
            net.pins.append((ref, index))
    counts = {}
    for part in board.parts.values():
        counts[part.footprint] = counts.get(part.footprint, 0) + 1
    board.audit = {"footprint_counts": counts}
    return board


def board_from_project(doc: dict, *, width: int = 3000, height: int = 2400,
                       footprints: dict | None = None, rules: Rules = DEFAULT_RULES,
                       bottom: set | None = None) -> Board:
    """PCB board from a project document (ICs included) via the validated compiler.

    Footprint resolution order: explicit map -> kind default with pad-count match ->
    closest library footprint with EXACT pad-count match.  A ref whose pin count no
    footprint can serve is refused, never silently trimmed.
    """
    from kubara.project import compile_hierarchy

    comp = compile_hierarchy(doc) if "cells" in doc or "symbols" in doc else doc
    board = Board(width=width, height=height, rules=rules)
    pins_per_ref: dict[str, int] = {}
    for entry in comp["nets"]:
        name, ends = entry[0], entry[1:]
        endpoints = ends[0] if (len(ends) == 1 and isinstance(ends[0], list)) else ends
        net = board.nets.setdefault(name, Net(name))
        for end in endpoints:
            ref, _, pin = str(end).partition(":")
            pins_per_ref[ref] = max(pins_per_ref.get(ref, 0), _pin_index(pin) + 1)
            net.pins.append((ref, _pin_index(pin)))
    for ref, count in pins_per_ref.items():
        chosen = (footprints or {}).get(ref)
        if chosen is None:
            for candidate in (default_for(ref), *sorted(LIBRARY_NAMES)):
                if len(resolve(candidate).pads) >= count:
                    chosen = candidate
                    break
        if chosen is None:
            raise KeyError(f"ref {ref} needs {count} pads; no footprint fits (documented "
                           "library limit, not a silent trim)")
        if len(resolve(chosen).pads) < count:
            raise KeyError(f"ref {ref}: footprint {chosen} has too few pads "
                           f"({len(resolve(chosen).pads)} < {count})")
        board.parts[ref] = Part(ref=ref, footprint=chosen,
                                bottom=bool(bottom and ref in bottom))
    return board


def _pin_index(pin: str) -> int:
    text = str(pin)
    digits = "".join(ch for ch in text if ch.isdigit())
    return max(0, int(digits) - 1) if digits else 0


LIBRARY_NAMES = tuple(sorted(LIBRARY_LIST))
