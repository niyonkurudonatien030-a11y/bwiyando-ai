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
    """PCB board from a project document -- pins bound by datasheet NUMBER (stage 3).

    v0.14 read ``compile_hierarchy``'s ``nets`` as if it were a list of rows when it is a
    dict (so a net name's *letters* became parts and every pin collapsed onto pad 0), and
    before that ``_pin_index`` guessed pad positions from digits inside pin names.  Both
    assumptions die here: every endpoint ``part:PIN`` resolves through the project's own
    symbol table to that pin's physical number, and the number picks the pad.  A pin whose
    number has no pad on the chosen footprint (an nfet BODY on a 3-lead TO-92) is *skipped
    and reported*, never renumbered -- the same honesty rule as the schematic compiler.

    Footprint resolution order: explicit map -> ``part.footprint`` (a symbol now sets one,
    including DIPS) -> ``KIND_DEFAULT`` by reference letter.  A ref whose required numbers
    no footprint can serve is refused, not trimmed.
    """
    from kubara.core.errors import TopologyError as _TopologyError
    from kubara.core.symbols import SYMBOL_DEFAULT_FOOTPRINT
    from kubara.project import compile_hierarchy

    comp = compile_hierarchy(doc) if "cells" in doc or "symbols" in doc else doc
    project = comp.get("project") if isinstance(comp, dict) else None
    if project is None:
        raise KeyError("board_from_project needs a compiled document (compile_hierarchy "
                       "output or a project doc); raw netlists go to board_from_netlist")
    board = Board(width=width, height=height, rules=rules)
    nets = comp["nets"] if isinstance(comp.get("nets"), dict) else {}
    required: dict[str, set[str]] = {}          # ref -> datasheet pad numbers needed
    chosen: dict[str, str] = {}                 # ref -> footprint name (explicit/part)
    skipped: list[str] = []
    pend: list[tuple[str, str, str]] = []       # (net, ref, pin number) in net order
    ref_of: dict[str, str] = {}                 # part id -> reference for the board
    for part in project.parts:
        ref = part.ref or part.id
        ref_of.setdefault(part.id, ref)
        fp = (footprints or {}).get(ref) or part.footprint \
            or SYMBOL_DEFAULT_FOOTPRINT.get(part.symbol)
        if fp and ref not in chosen:
            chosen[ref] = fp
    def footprint_for(ref: str) -> str:
        fname = chosen.get(ref)
        return fname if fname in _LIB else default_for(ref)

    for net_name, members in nets.items():
        net = board.nets.setdefault(net_name, Net(net_name))
        for end in members:
            if str(end).startswith("port:") or ":" not in str(end):
                continue                        # ports live in the child cell; pads do not
            pid, _, pin = str(end).partition(":")
            ref = ref_of.get(pid) or pid
            try:
                symbol = project.symbol_of(project.part(pid))
                physical = symbol.pin(pin).number
            except (_TopologyError, KeyError):
                skipped.append(f"{end} (no symbol or pin)")
                continue
            fname = footprint_for(ref)
            if resolve(fname).pad_index(physical) < 0:
                # A terminal the package does not bring out (the nfet BODY on a 3-lead
                # TO-92) has no pad to bind to.  It is *reported*, never force-fitted
                # onto a pad it is not -- and never silently renumbered either.  A pad
                # the USER explicitly asked for and the footprint lacks stays an error.
                if (footprints or {}).get(ref):
                    raise KeyError(f"ref {ref}: requested footprint {fname} has no pad for pin "
                                   f"number {physical}")
                skipped.append(f"{ref}:{pin} (terminal number {physical}) has no pad on {fname} "
                               "-- not a package lead: skipped, never force-fitted")
                continue
            required.setdefault(ref, set()).add(str(physical))
            pend.append((net_name, ref, str(physical)))
    for net_name, ref, number in pend:
        board.nets[net_name].pins.append((ref, resolve(footprint_for(ref)).pad_index(number)))
    for ref in sorted(required):
        fname = footprint_for(ref)
        fp = resolve(fname)                      # refuses unknown footprints loudly
        missing = [n for n in sorted(required[ref]) if fp.pad_index(n) < 0]
        if missing:                              # unreachable by construction; belt for braces
            raise KeyError(f"ref {ref}: footprint {fname} has no pad for pin number(s) "
                           f"{', '.join(missing)} (pads: "
                           f"{', '.join(p.number or str(i + 1) for i, p in enumerate(fp.pads))})")
        board.parts[ref] = Part(ref=ref, footprint=fname,
                                bottom=bool(bottom and ref in bottom))
    counts: dict[str, int] = {}
    for part in board.parts.values():
        counts[part.footprint] = counts.get(part.footprint, 0) + 1
    board.audit = {"footprint_counts": counts, "skipped_pins": skipped}
    return board


LIBRARY_NAMES = tuple(sorted(LIBRARY_LIST))
