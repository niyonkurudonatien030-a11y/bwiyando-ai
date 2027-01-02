"""kubara.core.symbols -- Kubara's own symbol library with real pin semantics.

Why this file exists
--------------------
In v0.5 every schematic part had two implicit terminals, ``id:0`` and ``id:1``.
That is fine for a resistor and wrong for everything else: a BJT has three
terminals whose *order* decides whether the netlist shortens collector to emitter,
and a MOSFET has four.  The previous netlist generator papered over it by writing
``Q<id> a b b <model>`` -- collector, base, emitter = base -- which silently
produced a diode-connected transistor for every "working" simulation.

This module gives each symbol a named, numbered, role-tagged pin set on a 100 mil
grid.  Positions are only for drawing and for coincident-pin connection; the
electrical meaning is ``name``/``number``/``role``.  Symbol artwork is
Kubara's own and is MIT licensed; nothing was traced from a vendor library.

Stage 3 of the v0.15 redesign made the pin claims *real*, with the numbers taken
from manufacturer pin tables (documented per symbol below):

* 74HC00  -- TI SN74HC00 / NXP 74HC00, 14-pin DIP: 1=1A 2=1B 3=1Y 4=2A 5=2B 6=2Y
  7=GND 8=3Y 9=3A 10=3B 11=4Y 12=4A 13=4B 14=VCC.  (The old table reused
  coordinates -- B1 on A2, Y1 on Y2, VSS on Y3 -- which shorted pins *inside one
  part* through the coincident-pin rule; no two pins of one symbol share a point
  any more, and ``build_connectivity`` additionally refuses to merge pins of the
  same part, so a bad table can never again join two nets silently.)
* LM741   -- TI LM741 (SNOSC25), 8-pin DIP: 1=OFFSET_N1 2=IN- 3=IN+ 4=V-
  5=OFFSET_N2 6=OUT 7=V+ 8=NC.  Offset-null and NC are shown, never hidden.
* NE555   -- TI NE555 (SLFS022), 8-pin DIP: 1=GND 2=TRIG 3=OUT 4=RESET 5=CTRL
  6=THRES 7=DISCH 8=VCC.
* 2N2222A -- TO-92 (viewed from the flat face) 1=E 2=B 3=C per the onsemi/Fairchild
  PN2222A drawing.  Declared disagreement, kept honest: the onsemi P2N2222A page
  and BC547-family parts are C-B-E; check the body marking before trusting one
  number set.  Base is the middle pin in both.
* 2N7000  -- TO-92, onsemi 2N7000 Style 22: 1=S 2=G 3=D.  (Philips/Nexperia SOT54
  is D-G-S; the fourth BODY terminal exists only on 4-terminal die packages, so
  its "pin number" is the letter ``B`` and it binds to no THT pad.)

ICs without a simulation model (74HC00, LM741, NE555, gates, motor...) are listed
in ``SYMBOL_TO_ELEMENT`` as nothing at all: the compiler reports them as *visual
only* and refuses to simulate rather than pretending (v0.15 stage 3 rule).
"""
from __future__ import annotations

from .project import Pin, Symbol

#: symbol id -> the package name a THT-first board wants (stage 3).  Names here are keys of
#: ``kubara.pcb.footprints.LIBRARY``; ``tests/test_v15_stage3.py`` asserts every name exists,
#: because a symbol pointing at a missing footprint is the same silent-failure class this
#: whole stage set out to kill.  Non-datasheet terminals (an nfet BODY on a 3-lead TO-92)
#: simply have no pad to bind to, and the bridge reports it.
SYMBOL_DEFAULT_FOOTPRINT = {
    "resistor": "THT-300", "capacitor": "THT-300", "inductor": "THT-300",
    "potentiometer": "TO92", "network_r4": "SIP4",
    "voltage_source": "HDR2", "current_source": "HDR2", "battery": "HDR2",
    "diode": "THT-300", "led": "THT-300", "zener": "THT-300",
    "npn": "TO92", "pnp": "TO92", "nfet": "TO92", "pfet": "TO92",
    "opamp_5": "DIP08", "opamp_3": "DIP08", "comparator": "DIP08",
    "lm741": "DIP08", "ne555": "DIP08", "nand2_74": "DIP14",
    "switch_spst": "THT-300", "motor": "THT-300", "generic2": "THT-100",
}

__all__ = ["default_registry", "SymbolRegistry", "LEGACY_TWO_PIN", "SYMBOL_TO_ELEMENT",
           "LEGACY_PIN_NAMES", "LEGACY_TERMINAL_MEANING", "VISUAL_ONLY_SYMBOLS",
           "ELEMENT_PIN_ARITY", "SYMBOL_DEFAULT_FOOTPRINT"]


class SymbolRegistry:
    def __init__(self) -> None:
        self.symbols: dict[str, Symbol] = {}

    def add(self, symbol: Symbol) -> Symbol:
        self.symbols[symbol.id] = symbol
        return symbol

    def get(self, symbol_id: str) -> Symbol | None:
        return self.symbols.get(symbol_id)


#: v0.5 part ``type`` -> v3 symbol id, so old documents keep their appearance and
#: gain correct pin names on load.
LEGACY_TWO_PIN = {
    "R": "resistor",
    "X": "potentiometer",
    "C": "capacitor",
    "L": "inductor",
    "V": "voltage_source",
    "I": "current_source",
    "BAT": "battery",
    "D": "diode",
    "LED": "led",
    "Q": "npn",
    "M": "nfet",
    "OP": "opamp_5",
    "U": "nand2_74",
    "GATE": "nand2",
    "SW": "switch_spst",
    "MOTOR": "motor",
    "GND": "ground",
    "PROBE": "probe",
    "JUNC": "probe",
}

#: Old two-number pin references (``part:0`` / ``part:1``) from v0.4-era documents
#: resolve positionally against the FIRST declaration order these symbols had, so this
#: records which *named* pins the old terminals meant per family.  The Studio's own
#: v2 files go through ``engine.js`` with the same table (one rule in two languages).
LEGACY_TERMINAL_MEANING = {
    "resistor": ["A", "B"], "capacitor": ["A", "B"], "inductor": ["A", "B"],
    "potentiometer": ["A", "W"],                  # the old right terminal was the wiper
    "voltage_source": ["PLUS", "MINUS"], "current_source": ["PLUS", "MINUS"],
    "battery": ["PLUS", "MINUS"],
    "diode": ["ANODE", "CATHODE"], "led": ["ANODE", "CATHODE"], "zener": ["ANODE", "CATHODE"],
    "npn": ["COLLECTOR", "BASE"], "pnp": ["COLLECTOR", "BASE"],   # netlist-node order, not drawing order
    "nfet": ["DRAIN", "GATE"], "pfet": ["DRAIN", "GATE"],
    "opamp_5": ["NON_INVERTING", "OUTPUT"],       # a two-terminal op-amp drawing meant in->out
    "lm741": ["IN+", "OUT"], "ne555": None,       # named part of the old OP chip, and the new timer
    "switch_spst": ["A", "B"], "motor": ["A", "B"],
    "generic2": ["A", "B"],
    # The old 74HC00 box showed one pair of leads.  They sat at the position of package pins
    # 1 and 2 -- so the mapping is positional (1A, 1B), and the migration note that MUST
    # accompany it tells the designer the chip now displays all fourteen pins: wires to any
    # other pin that the old canvas made unaddressable stay absent, visibly, on purpose.
    "nand2_74": ["1A", "1B"],
    "nand2": ["A", "Y"], "buf": ["A", "Y"],
    "ground": ["REF"], "probe": ["MEAS"],
}

#: symbol id -> {old pin name or old pin number -> new pin name}, applied by
#: :func:`kubara.core.project.migrate` when a pre-v5 document leans on the shared registry
#: instead of embedding its own symbol table.  The physical PIN NUMBER is the identity:
#: where the old table had the wrong datasheet name on a number (74HC00 pins 8-13 were
#: labelled gate-4 first), the number keeps the old wire attached to the same physical pin.
LEGACY_PIN_NAMES = {
    "nand2_74": {"A1": "1A", "B1": "1B", "Y1": "1Y", "A2": "2A", "B2": "2B", "Y2": "2Y",
                 "VSS": "GND", "Y4": "3Y", "B4": "3A", "A4": "3B",
                 "Y3": "4Y", "B3": "4A", "A3": "4B", "VCC": "VCC"},
    "npn": {"1": "BASE", "2": "EMITTER", "3": "COLLECTOR"},      # old numbers were C=3 B=1 E=2
    "pnp": {"1": "BASE", "2": "EMITTER", "3": "COLLECTOR"},
    "nfet": {"1": "GATE", "2": "SOURCE", "3": "BODY", "4": "DRAIN"},
    "pfet": {"1": "GATE", "2": "SOURCE", "3": "BODY", "4": "DRAIN"},
    "opamp_5": {"INVERTING": "INVERTING"},                        # names unchanged; geometry only
}

#: symbol id -> the element family the simulator instantiates for it.  A symbol that is
#: absent here is *visual only*: the compiler reports it in ``violations`` (blocking the
#: simulation with a clear message) and lists it in ``unmapped``, because inventing a line
#: for a device no model describes is precisely the silent failure this project is built
#: on refusing.  v0.15 stage 3 retired the old silent behaviours -- ``opamp_5`` used to
#: emit a comment (so an op-amp "simulated" as nothing) and ``ccvs``/``cccs`` a ``*`` line.
#: ``potentiometer`` ("X") and ``switch_spst`` ("SW") stay mapped but are refused inside
#: :func:`kubara.project.schematic.cell_element_lines` until a real construct exists.
SYMBOL_TO_ELEMENT = {
    "resistor": "R",
    "potentiometer": "X",
    "capacitor": "C",
    "inductor": "L",
    "voltage_source": "V",
    "battery": "V",
    "current_source": "I",
    "diode": "D",
    "led": "D",
    "zener": "D",
    "npn": "Q",
    "pnp": "Q",
    "nfet": "M",
    "pfet": "M",
    "switch_spst": "SW",
    "vcvs": "E",
    "vccs": "G",
    "probe": "PROBE",
    "ground": "GND",
}

#: element kind -> the pin count(s) ``kubara.project.compiler._line`` can actually express.
#: Anything else is refused with the pin list named, never trimmed onto a 2-node line.
ELEMENT_PIN_ARITY = {
    "R": (2,), "C": (2,), "L": (2,), "V": (2,), "I": (2,), "D": (2,),
    "E": (4,), "G": (4,), "M": (4,), "SW": (4,), "Q": (3, 4),
}

#: symbols the library SHIPS but no model can simulate (v0.15 stage 3 rule: visual only --
#: the compiler says so and simulation is blocked, never silently replaced).  These draw,
#: net, check and place-to-PCB honestly; the netlist simply refuses the design until a real
#: model lands, naming every offending part.
VISUAL_ONLY_SYMBOLS = frozenset({
    "opamp_5", "opamp_3", "comparator", "lm741", "ne555",
    "nand2", "buf", "nand2_74", "motor", "network_r4", "generic2",
})


def _sym(symbol_id: str, graphic: str, pins: list[tuple[str, str, str, int, int]],
         bbox=(0, -20, 40, 20)) -> Symbol:
    return Symbol(
        id=symbol_id,
        graphic=graphic,
        bbox=bbox,
        pins=[Pin(number=num, name=name, role=role, x=x, y=y) for name, num, role, x, y in pins],
    )


def default_registry() -> SymbolRegistry:
    reg = SymbolRegistry()
    add = reg.add

    # ---------------------------------------------------------------- passives
    add(_sym("resistor", "resistor", [("A", "1", "passive", 0, 0), ("B", "2", "passive", 40, 0)]))
    add(_sym("capacitor", "capacitor", [("A", "1", "passive", 0, 0), ("B", "2", "passive", 40, 0)]))
    add(_sym("inductor", "inductor", [("A", "1", "passive", 0, 0), ("B", "2", "passive", 40, 0)]))
    add(_sym("potentiometer", "potentiometer", [
        ("A", "1", "passive", 0, 0), ("W", "2", "passive", 20, -20), ("B", "3", "passive", 40, 0)]))
    add(_sym("network_r4", "dip", [
        ("IN", "1", "passive", 0, 0), ("GND", "2", "ground", 40, -20),
        ("OUT", "3", "passive", 40, 20), ("VREF", "4", "passive", 0, -20)]))

    # ----------------------------------------------------------------- sources
    add(_sym("voltage_source", "source_v", [("PLUS", "1", "power", 0, 0), ("MINUS", "2", "ground", 40, 0)]))
    add(_sym("current_source", "source_i", [("PLUS", "1", "power", 0, 0), ("MINUS", "2", "ground", 40, 0)]))
    add(_sym("battery", "source_v", [("PLUS", "1", "power", 0, 0), ("MINUS", "2", "ground", 40, 0)]))

    # ---------------------------------------------------------- semiconductors
    add(_sym("diode", "diode", [("ANODE", "1", "passive", 0, 0), ("CATHODE", "2", "passive", 40, 0)]))
    add(_sym("led", "diode", [("ANODE", "1", "passive", 0, 0), ("CATHODE", "2", "passive", 40, 0)]))
    add(_sym("zener", "diode", [("ANODE", "1", "passive", 0, 0), ("CATHODE", "2", "passive", 40, 0)]))
    # Declaration ORDER is the netlist node order (SPICE ``Q c b e``, ``M d g s b``);
    # the *numbers* are the package pins and may run in any order.  2N2222A TO-92 flat
    # face: 1=E 2=B 3=C (onsemi PN2222T drawing; the P2N2222A page and BC547 swap
    # C/E -- documented disagreement, base is the middle pin in both).  All coordinates
    # sit on the 10-unit capture grid so placing one never invents a DRC-04.
    add(_sym("npn", "bjt_npn", [
        ("COLLECTOR", "3", "passive", 40, -20), ("BASE", "2", "input", 0, 0),
        ("EMITTER", "1", "passive", 40, 20)]))
    add(_sym("pnp", "bjt_pnp", [
        ("COLLECTOR", "3", "passive", 40, 20), ("BASE", "2", "input", 0, 0),
        ("EMITTER", "1", "passive", 40, -20)]))
    # 2N7000 TO-92 (onsemi Style 22): 1=S 2=G 3=D; BODY only exists on 4-terminal die
    # packages, so it carries the letter "B" and binds to no THT pad.
    add(_sym("nfet", "nfet", [
        ("DRAIN", "3", "passive", 40, -20), ("GATE", "2", "input", 0, 0),
        ("SOURCE", "1", "passive", 40, 20), ("BODY", "B", "passive", 20, 40)],
        bbox=(0, -20, 40, 40)))
    add(_sym("pfet", "pfet", [
        ("DRAIN", "3", "passive", 40, 20), ("GATE", "2", "input", 0, 0),
        ("SOURCE", "1", "passive", 40, -20), ("BODY", "B", "passive", 20, 40)],
        bbox=(0, -20, 40, 40)))

    # ----------------------------------------------------------------- analog
    # Generic five-pin op-amp (two inputs, one output, two supplies).  It is *visual
    # only* -- Kubara has no op-amp macromodel -- but it stays on the capture grid and
    # keeps the datasheet numbers of the part an engineer means (LM741/UA741 family:
    # 2=IN-, 3=IN+, 4=V-, 6=OUT, 7=V+).
    add(_sym("opamp_5", "opamp", [
        ("NON_INVERTING", "3", "input", 0, -20), ("INVERTING", "2", "input", 0, 20),
        ("VPOS", "7", "power", 20, -40), ("VNEG", "4", "power", 20, 40),
        ("OUTPUT", "6", "output", 60, 0)], bbox=(0, -40, 60, 40)))
    add(_sym("opamp_3", "opamp", [
        ("NON_INVERTING", "3", "input", 0, -20), ("INVERTING", "2", "input", 0, 20),
        ("OUTPUT", "6", "output", 60, 0)], bbox=(0, -20, 60, 20)))
    add(_sym("comparator", "opamp", [
        ("IN+", "3", "input", 0, -20), ("IN-", "2", "input", 0, 20),
        ("OUT", "6", "output", 60, 0)], bbox=(0, -20, 60, 20)))
    # LM741, TI SNOSC25 8-pin DIP, every pin shown including offset-null and NC.
    # Left column top->bottom = 1..4, right column bottom->top = 5..8 (CCW from the
    # pin-1 dot, the physical package view; the drawing marks pin 1 with a dot).
    add(_sym("lm741", "dip8", [
        ("OFFSET_N1", "1", "passive", 0, -30), ("IN-", "2", "input", 0, -10),
        ("IN+", "3", "input", 0, 10), ("V-", "4", "power", 0, 30),
        ("OFFSET_N2", "5", "passive", 40, 30), ("OUT", "6", "output", 40, 10),
        ("V+", "7", "power", 40, -10), ("NC", "8", "passive", 40, -30)],
        bbox=(-10, -40, 50, 40)))
    # NE555, TI SLFS022 8-pin DIP: 1=GND 2=TRIG 3=OUT 4=RESET 5=CTRL 6=THRES 7=DISCH 8=VCC.
    # Same physical numbering as above: left top->bottom 1..4, right bottom->top 5..8.
    add(_sym("ne555", "dip8", [
        ("GND", "1", "ground", 0, -30), ("TRIG", "2", "input", 0, -10),
        ("OUT", "3", "output", 0, 10), ("RESET", "4", "input", 0, 30),
        ("CTRL", "5", "passive", 40, 30), ("THRES", "6", "input", 40, 10),
        ("DISCH", "7", "output", 40, -10), ("VCC", "8", "power", 40, -30)],
        bbox=(-10, -40, 50, 40)))
    add(_sym("vcvs", "diamond", [("OUT+", "1", "output", 0, 0), ("OUT-", "2", "ground", 40, 0),
                                 ("IN+", "3", "input", 40, 20), ("IN-", "4", "input", 0, 20)]))
    add(_sym("vccs", "diamond", [("OUT+", "1", "output", 0, 0), ("OUT-", "2", "ground", 40, 0),
                                 ("IN+", "3", "input", 40, 20), ("IN-", "4", "input", 0, 20)]))
    add(_sym("ccvs", "diamond", [("OUT+", "1", "output", 0, 0), ("OUT-", "2", "ground", 40, 0),
                                 ("IN+", "3", "input", 40, 20), ("IN-", "4", "input", 0, 20)]))
    add(_sym("cccs", "diamond", [("OUT+", "1", "output", 0, 0), ("OUT-", "2", "ground", 40, 0),
                                 ("IN+", "3", "input", 40, 20), ("IN-", "4", "input", 0, 20)]))

    # ----------------------------------------------------------------- digital
    add(_sym("nand2", "gate_and", [("A", "1", "input", 0, -10), ("B", "2", "input", 0, 10),
                                   ("Y", "3", "output", 40, 0)]))
    add(_sym("buf", "gate_buf", [("A", "1", "input", 0, 0), ("Y", "2", "output", 40, 0)]))
    # 74HC00 quad 2-input NAND, TI SN74HC00 / NXP 74HC00 14-pin DIP, every pin shown by its
    # datasheet name -- including both supplies.  Physical numbering order: left top->bottom
    # 1..7, right bottom->top 8..14.  The pre-stage-3 table used invented names (gate 4 on
    # pins 8-10) and reused coordinates three times over; those pins were silently merged
    # *within one part* through the coincident-pin rule.  No two pins of one symbol share a
    # point now, and build_connectivity refuses to union pins of the same part regardless.
    add(_sym("nand2_74", "dip14", [
        ("1A", "1", "input", 0, -60), ("1B", "2", "input", 0, -40),
        ("1Y", "3", "output", 0, -20), ("2A", "4", "input", 0, 0),
        ("2B", "5", "input", 0, 20), ("2Y", "6", "output", 0, 40),
        ("GND", "7", "ground", 0, 60), ("3Y", "8", "output", 40, 60),
        ("3A", "9", "input", 40, 40), ("3B", "10", "input", 40, 20),
        ("4Y", "11", "output", 40, 0), ("4A", "12", "input", 40, -20),
        ("4B", "13", "input", 40, -40), ("VCC", "14", "power", 40, -60)],
        bbox=(-10, -70, 50, 70)))

    # ------------------------------------------------------------ misc / power
    add(_sym("switch_spst", "switch", [("A", "1", "passive", 0, 0), ("B", "2", "passive", 40, 0)]))
    add(_sym("motor", "motor", [("A", "1", "passive", 0, 0), ("B", "2", "passive", 40, 0)]))
    add(_sym("ground", "ground", [("REF", "1", "ground", 0, 0)]))
    add(_sym("probe", "probe", [("MEAS", "1", "test", 0, 0)]))
    add(_sym("generic2", "box", [("A", "1", "passive", 0, 0), ("B", "2", "passive", 40, 0)]))
    # v0.9 structural parts: a coupling annotation has no terminals at all (it names two inductors
    # that are already drawn), and a block is the symbol of a subcell -- its pins are generated
    # from that cell's ports by kubara.project.schematic.materialise_block_symbols.
    add(_sym("coupler", "note", [], bbox=(0, -10, 30, 10)))
    add(_sym("block", "block", [], bbox=(0, -20, 60, 20)))
    return reg
