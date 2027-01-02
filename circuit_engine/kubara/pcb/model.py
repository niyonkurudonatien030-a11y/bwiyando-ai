"""kubara.pcb.model — board model built from a real netlist (the same parsed circuit the
analog engine solves).  Coordinates are integer mils; parts carry transformed pads.

Every part's pads, nets and drill come from the parsed netlist + footprint library only:
no connectivity is invented.  Nodes named 0/ground become net "GND".
"""
from __future__ import annotations

import re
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


def _has_footprint_for(ref: str, leads: int) -> bool:
    """Would the default selection actually serve ``leads`` pads?  Checked before trimming, so a
    part that genuinely has four leads is never silently reduced to three."""
    from .footprints import LIBRARY
    name = default_for(ref, leads)
    return name in LIBRARY and len(LIBRARY[name].pads) == leads


#: netlist node order of a behavioural element -> DIP pin numbers (TI LM741, NE555 datasheets)
_LM741_PINS = (3, 2, 6, 7, 4)                    # in+ in- out v+ v-
#: SN74HC00 quad NAND: (A, B, Y) of gates 1..4; 7 = GND, 14 = VCC
_HC00_GATES = {1: (1, 2, 3), 2: (4, 5, 6), 3: (9, 10, 8), 4: (12, 13, 11)}


#: TO-92 pin numbers in netlist order (Q: C B E, M: D G S), by part number.  Sources: onsemi
#: 2N3904/2N3906/PN2222A (1=E 2=B 3=C), onsemi 2N7000 style 22 (1=S 2=G 3=D), onsemi BS170
#: style 30 (1=D 2=G 3=S), Diodes BS250P (S G D seen from the flat face; pins not numbered there).
TO92_PINS = {"2N3904": (3, 2, 1), "2N3906": (3, 2, 1), "2N2222": (3, 2, 1),
             "2N7000": (3, 2, 1), "BS170": (1, 2, 3), "BS250": (3, 2, 1)}


def _part_number(element) -> str:
    name = str(getattr(getattr(element, "model", None), "name", "")).upper()
    return name[len("KUBARA_"):] if name.startswith("KUBARA_") else name


def _package_pins(kind: str, ref: str, nodes: list):
    """(board ref, footprint, {pin: node}) for a part whose netlist line is not its package."""
    if kind == "O":
        return ref, "DIP08", dict(zip(_LM741_PINS, nodes))
    if kind == "Y":
        return ref, "DIP08", {i + 1: node for i, node in enumerate(nodes)}
    if kind == "U" and len(nodes) == 5:          # a b y vcc gnd: one gate of a 74HC00
        match = re.match(r"^(.*)_([1-4])$", ref)
        chip, gate = (match.group(1), int(match.group(2))) if match else (ref, 1)
        a, b, y, vcc, gnd = nodes
        pins = dict(zip(_HC00_GATES[gate], (a, b, y)))
        pins.update({14: vcc, 7: gnd})
        return chip, "DIP14", pins
    return None


def board_from_netlist(text: str, *, width: int = 2000, height: int = 1600,
                       footprints: dict | None = None, rules: Rules = DEFAULT_RULES,
                       bottom: set | None = None) -> Board:
    """Parse a Kubara-flavoured netlist into a board.  Part nodes become nets."""
    from kubara.netlist.parser import parse_netlist

    parsed = parse_netlist(text)
    board = Board(width=width, height=height, rules=rules)
    board.audit_implicit_substrate = []
    board.audit_not_on_board = []
    board.audit_unverified_pinout = []
    def net_label(node):
        named = getattr(parsed.circuit, "node_name", None)
        label = node if isinstance(node, str) else (
            str(named(node)) if (isinstance(node, int) and callable(named)) else str(node))
        return "GND" if label in ("0", "0.0", "GND", "gnd") else label

    chips: dict[str, tuple[str, dict]] = {}      # ref -> (footprint, {package pin: node})
    for element in parsed.circuit.elements:
        ref = element.name
        nodes = list(getattr(element, "nodes", []) or [])
        packaged = _package_pins(getattr(element, "kind", ""), ref, nodes)
        if packaged:
            chip, fname, pins = packaged
            chips.setdefault(chip, (fname, {}))[1].update(pins)
            continue
        if not nodes:
            board.unpinned.append(ref)
            continue
        # The resistances and capacitances a device model expands into (Q1.RB, D1.RS) live inside
        # the package, on the die: no footprint has a pad for them, so they are excluded from the
        # board and reported.  Sources and probes DO stay parts -- this tool puts a bench supply on
        # a header pin, and the drill file is expected to carry those holes.
        kind = getattr(element, "kind", "")
        if "." in str(ref):
            board.audit_not_on_board.append(ref)
            continue
        # A three-terminal SPICE line (`Q1 C B E`, `M1 D G S`) is stored as a four-entry device
        # tuple because the substrate is a real pin of the MODEL; its implicit value is the
        # reference node, and a TO-92 / SOT-23 has three LEADS.  Drop only the implicit one: a
        # fourth lead wired to a real net stays a lead and needs a 4-pad footprint.
        tied = kind in ("Q", "M") and len(nodes) == 4 and nodes[3] == nodes[2]   # body on E / S
        if (nodes[-1] in (0, "0", None) or tied) and kind in ("Q", "M", "D", "C", "L"):
            trimmed = nodes[:-1]
            if len(trimmed) >= 2 and _has_footprint_for(ref, len(trimmed)):
                nodes = trimmed
                board.audit_implicit_substrate.append(ref)
        fname = (footprints or {}).get(ref) or default_for(ref, len(nodes))
        fp = resolve(fname)                               # refuses unknown footprints loudly
        if len(fp.pads) != len(nodes):
            raise KeyError(f"part {ref}: footprint {fname} has {len(fp.pads)} pads but the netlist "
                           f"gives {len(nodes)} leads"
                           + (" — a 4th lead tied to a net other than the reference node needs a "
                              "4-pad footprint (TO-220 / DPAK class), which this library does not "
                              "default to" if kind in ("Q", "M") else ""))
        part = Part(ref=ref, footprint=fname, bottom=bool(bottom and ref in bottom))
        board.parts[ref] = part
        order = None
        if kind in ("Q", "M") and fname == "TO92" and len(nodes) == 3:
            order = TO92_PINS.get(_part_number(element))
            if order is None:
                board.audit_unverified_pinout.append(ref)
        node_named = getattr(parsed.circuit, "node_name", None)
        for index, node in enumerate(nodes):
            label = node if isinstance(node, str) else (
                str(node_named(node)) if (isinstance(node, int) and callable(node_named))
                else str(node))
            net_name = "GND" if label in ("0", "0.0", "GND", "gnd") else label
            net = board.nets.setdefault(net_name, Net(net_name))
            net.pins.append((ref, order[index] - 1 if order else index))
    for ref, (fname, pins) in chips.items():
        fname = (footprints or {}).get(ref) or fname
        fp = resolve(fname)
        if len(fp.pads) < max(pins):
            raise KeyError(f"part {ref}: footprint {fname} has {len(fp.pads)} pads, "
                           f"package pin {max(pins)} is needed")
        board.parts[ref] = Part(ref=ref, footprint=fname, bottom=bool(bottom and ref in bottom))
        for number, node in sorted(pins.items()):
            name = net_label(node)
            board.nets.setdefault(name, Net(name)).pins.append((ref, number - 1))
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
