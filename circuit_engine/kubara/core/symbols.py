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
electrical meaning is ``name``/``number``/``role``.  Symbol artwork here is
Kubara's own and is MIT licensed; nothing was traced from a vendor library.
"""
from __future__ import annotations

from .project import Pin, Symbol

__all__ = ["default_registry", "SymbolRegistry", "LEGACY_TWO_PIN", "SYMBOL_TO_ELEMENT"]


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

#: v3 symbol id -> the element family the simulator instantiates for it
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
    "opamp_5": "OPAMP",
    "switch_spst": "SW",
    "vcvs": "E",
    "ccvs": "H",
    "vccs": "G",
    "cccs": "F",
    "probe": "PROBE",
    "ground": "GND",
}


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
    add(_sym("npn", "bjt_npn", [
        ("COLLECTOR", "3", "passive", 40, -25), ("BASE", "1", "input", 0, 0),
        ("EMITTER", "2", "passive", 40, 25)]))
    add(_sym("pnp", "bjt_pnp", [
        ("COLLECTOR", "3", "passive", 40, 25), ("BASE", "1", "input", 0, 0),
        ("EMITTER", "2", "passive", 40, -25)]))
    add(_sym("nfet", "nfet", [
        ("DRAIN", "4", "passive", 40, -25), ("GATE", "1", "input", 0, 0),
        ("SOURCE", "2", "passive", 40, 25), ("BODY", "3", "passive", 40, 0)]))
    add(_sym("pfet", "pfet", [
        ("DRAIN", "4", "passive", 40, 25), ("GATE", "1", "input", 0, 0),
        ("SOURCE", "2", "passive", 40, -25), ("BODY", "3", "passive", 40, 0)]))

    # ----------------------------------------------------------------- analog
    add(_sym("opamp_5", "opamp", [
        ("NON_INVERTING", "3", "input", 0, -15), ("INVERTING", "2", "input", 0, 15),
        ("VPOS", "7", "power", 20, -35), ("VNEG", "4", "power", 20, 35),
        ("OUTPUT", "6", "output", 55, 0)]))
    add(_sym("opamp_3", "opamp", [
        ("NON_INVERTING", "3", "input", 0, -15), ("INVERTING", "2", "input", 0, 15),
        ("OUTPUT", "6", "output", 55, 0)]))
    add(_sym("comparator", "opamp", [
        ("IN+", "3", "input", 0, -15), ("IN-", "2", "input", 0, 15), ("OUT", "6", "output", 55, 0)]))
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
    add(_sym("nand2_74", "dip14", [
        ("A1", "1", "input", 0, 30), ("B1", "2", "input", 0, 10), ("Y1", "3", "output", 40, 30),
        ("A2", "4", "input", 0, 10), ("B2", "5", "input", 40, 10), ("Y2", "6", "output", 40, 30),
        ("VSS", "7", "ground", 40, 60), ("Y4", "8", "output", 0, 60), ("B4", "9", "input", 40, 70),
        ("A4", "10", "input", 0, 70), ("Y3", "11", "output", 40, 60), ("B3", "12", "input", 0, 80),
        ("A3", "13", "input", 40, 80), ("VCC", "14", "power", 20, -20)]))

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
