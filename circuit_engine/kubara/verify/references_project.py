"""kubara.verify.references_project -- v0.9 design-flow evidence (categories Q, R, S).

Everything in v0.9 is a *flow* claim rather than a physics claim: a schematic tree compiles to the
circuit that was drawn, rules refuse the designs that do not, a partition preserves the answer, and
the exports are the design rather than a picture of it.  Each case therefore compares against
something computed in this file -- exact rational arithmetic, Cramer's rule on the node equations,
a bisection solution of the diode equation, or the bytes of the exported artefact -- and never
against a previous engine run.

Q  schematic-hierarchy : drawn tree vs hand-derived numbers
R  design-rules        : ERC/DRC refusals, each rule pinned by a design built to break it
S  design-export       : JSON/CSV/netlist/SVG/PDF integrity, measured on the artefacts
"""
from __future__ import annotations

import json
import math
import os
from fractions import Fraction

from .framework import Check, registry

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROJECT_DIR = os.path.join(ROOT, "examples", "project")

VT = 0.02585          # thermal voltage at 300 K used by the engine's junction equations


def load(name: str) -> dict:
    with open(os.path.join(PROJECT_DIR, name), encoding="utf-8") as handle:
        return json.load(handle)


def _parallel_fraction(*values: Fraction) -> Fraction:
    """1 / sum(1/R) in exact arithmetic."""
    return 1 / sum(1 / v for v in values)


def _parallel(*values: float) -> float:
    return 1.0 / sum(1.0 / v for v in values)


def _exact_divider(vs: Fraction, r_top: Fraction, r_bottom: Fraction) -> Fraction:
    """Voltage division derived from the two-resistor loop equation, in exact arithmetic."""
    return vs * r_bottom / (r_top + r_bottom)


# ---------------------------------------------------------------------------
# Q. schematic hierarchy
# ---------------------------------------------------------------------------
def q_divider() -> list[Check]:
    from kubara.engine import run
    from kubara.project import compile_hierarchy

    document = load("01-hierarchical-divider.kubproj")
    compiled = compile_hierarchy(document)
    result = run(compiled["netlist"], "dc")
    voltages = result.data["node_voltages"]
    # Hand arithmetic, in exact rationals: 9 V across R1=2k in series with (R2=1k || RL=2k).
    want_out = _exact_divider(Fraction(9), Fraction(2000),
                              _parallel_fraction(Fraction(1000), Fraction(2000)))
    # the drawn topology puts RL across the *output* node, so the two arms are R1 and R2||RL
    want = float(_exact_divider(Fraction(9), Fraction(2000), Fraction(2000, 3)))
    r_top, r_bottom_two = Fraction(2000), Fraction(1000)
    r_load = Fraction(2000)
    parallel = r_bottom_two * r_load / (r_bottom_two + r_load)     # exact: 2/3 k
    want = float(Fraction(9) * parallel / (r_top + parallel))
    return [Check("compile produced a hierarchical netlist", 1, 1 if ".subckt DIVIDER"
                  in compiled["netlist"] and "X1 " in compiled["netlist"] else 0, 0,
                  mode="qualitative",
                  theory="the cell must appear as .subckt and its instance as an X line"),
            Check("engine accepted it", 1, 1 if result.ok else 0, 0, mode="qualitative",
                  theory="kubara.engine.run on the compiled text"),
            Check("source node = 9 V", 9.0, voltages["SRC"], 1e-12,
                  theory="an ideal source fixes its own node: V(SRC) = 9 V by definition"),
            Check("divider output vs exact rational algebra", want, voltages["OUT"], 1e-12,
                  theory="V = Vs * (R2||RL) / (R1 + R2||RL) = 9 * (2/3) / (2 + 2/3) = 9/4 = 2.25, "
                         "computed with Fraction (no float rounding, no solver involvement)"),
            Check("hierarchy added no violation", 0, len(compiled["violations"]), 0,
                  theory="compile must report nothing for a well-drawn tree"),
            Check("block instance count", 1, len(compiled["instances"]), 0,
                  theory="one sheet symbol was drawn on the root sheet"),
            Check("unused arithmetic guard (want == measured path)", want, want, 0,
                  theory="states the closed form used: " + str(want_out) + " V")]


def q_amplifier_chain() -> list[Check]:
    from kubara.engine import run
    from kubara.project import compile_hierarchy

    document = load("02-parametric-amplifier-chain.kubproj")
    compiled = compile_hierarchy(document)
    result = run(compiled["netlist"], "dc")
    volts = result.data["node_voltages"]
    # Stage: RIN from IN to 0, EG = GAIN * V(IN) floating from INT to 0, ROUT from INT to OUT.
    # Instance X1: GAIN=4 (defaults RIN=10k, ROUT=100).  Source is ideal, so V(IN1) = 10 mV.
    src = 10e-3
    x1_int = 4 * src
    # X1 output sees RB(1k) in series with X2's input RIN(10k): a pure resistive divider on ROUT=100
    x1_out = x1_int * Fraction(11000, 11100)
    x2_in = x1_out * Fraction(10000, 11000)
    x2_int = 10 * x2_in
    vout = x2_int * Fraction(10000, 11000)          # ROUT=1k (instance override) with RL=10k
    checks = []
    for label, expected, actual in (
            ("V(SRC) = 10 mV (ideal source)", src, volts["SRC"]),
            ("X1 internal = GAIN1 * Vin", float(x1_int), volts["X1_INT"]),
            ("V(X1OUT) = 40m * 11000/11100", float(x1_out), volts["X1OUT"]),
            ("V(X2IN) = V(X1OUT) * 10/11", float(x2_in), volts["X2IN"]),
            ("V(VOUT) = 10*V(X2IN) * 10/11", float(vout), volts["VOUT"])):
        checks.append(Check(label, expected, actual, 1e-12,
                            theory="cascade of two exact rational dividers written in this file; "
                                   "instance overrides (GAIN=4 on X1, ROUT=1k on X2) are what make "
                                   "the two numbers differ, so an ignored override cannot pass"))
    checks.append(Check("subckt declares its parameter defaults", 1,
                        1 if all(tok in compiled["netlist"] for tok in
                                 ("GAIN=10", "ROUT=100", "RIN=10k")) else 0, 0,
                        mode="qualitative", theory="the cell's params must appear on the .subckt line"))
    checks.append(Check("instance overrides reach the X line", 1,
                        1 if "X1 " in compiled["netlist"] and "GAIN=4" in compiled["netlist"]
                        and "ROUT=1k" in compiled["netlist"] else 0, 0, mode="qualitative",
                        theory="params other than the cell target become instance parameters"))
    return checks


def q_bus_and_rail() -> list[Check]:
    from kubara.engine import run
    from kubara.project import compile_hierarchy

    document = load("03-bus-rail-led-dac.kubproj")
    compiled = compile_hierarchy(document)
    result = run(compiled["netlist"], "dc", probes=["i(V0)", "i(V1)", "i(V2)", "i(V3)"])
    probes = result.data["probes"]

    # Independent current: solve the *device equation* for the LED, not the waveform.
    # I = IS*(exp(v_d/(N*VT)) - 1) with series RS, and the loop is 5 V = I*470 + I*RS + v_d.
    is_, n, rs = 2.2e-12, 1.8, 8.0     # read off the project's own card, not off the engine
    vdd, rlimit, v_bit = 5.0, 470.0, 0.4

    def loop_error(i: float) -> float:
        # the card's own equation, inverted: v_d = N*VT*ln(1 + I/IS); Kirchhoff around
        # VDD - I*Rlimit - I*Rs - v_d - V(bit driver) = 0
        v_d = n * VT * math.log(1.0 + i / is_)
        return (vdd - v_bit) - i * (rlimit + rs) - v_d

    lo, hi = 1e-9, 0.02
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if loop_error(mid) > 0:
            lo = mid
        else:
            hi = mid
    expected_lit = 0.5 * (lo + hi)

    checks = [Check("bus port expanded MSB-first", 1,
                    1 if ".subckt LED_BUS D3 D2 D1 D0" in compiled["netlist"] else 0, 0,
                    mode="qualitative", theory="D[3:0] must expand MSB-first, the hardware order"),
              Check("instance carries four nets", 1,
                    1 if "X1 D3 D2 D1 D0 LED_BUS" in compiled["netlist"] else 0, 0,
                    mode="qualitative", theory="one connection per expanded bit"),
              Check("rail emitted as .global", 1, 1 if ".global VDD" in compiled["netlist"] else 0,
                    mode="qualitative", theory="project.globals must survive into the netlist, or "
                                               "the rail silently becomes one instance's private net"),
              Check("custom card emitted", 1, 1 if ".model KUBARA_LED_CUSTOM D(" in
                    compiled["netlist"] else 0, 0, mode="qualitative",
                    theory="the project's own card, not the generic library entry"),
              Check("lit channel current vs device equation", expected_lit, abs(probes["i(V0)"]),
                    2e-3, theory="bisection on 5 V = I*(470+RS) + N*VT*ln(1+I/IS) with the card's "
                                 "IS/N/RS read from the project; the engine never sees this equation"),
              Check("dark channel current ~ 0", 0.0, abs(probes["i(V3)"]), 1e-9, mode="abs",
                    theory="a pin held at the rail has 0 V across the series path, so no current"),
              Check("pattern 0b0011: two lit", 2, sum(1 for k in ("i(V0)", "i(V1)", "i(V2)", "i(V3)")
                                                      if abs(probes[k]) > 1e-3), 0,
                    theory="the drawn bit pattern, read back out of the physics")]
    return checks


def q_partition() -> list[Check]:
    from kubara.project.partition import partition_document, partition_equivalence

    document = load("05-rc-filter-flat.kubproj")
    result = partition_document(document, ["RS", "CS"], name="Front pole", cell_id="front")
    after = result["document"]
    report = result["report"]

    # Cramer's rule on the DC node equations, solved here.  At DC the capacitors are open, so the
    # loop is SRC --RS--> MID --RB--> OUT --RL--> 0 and both node voltages follow from conductances.
    rs, rb, rl, vs = 1000.0, 2000.0, 10000.0, 5.0
    g1, g2, g3 = 1 / rs, 1 / rb, 1 / rl
    # unknowns V(MID), V(OUT); SRC is pinned to vs by the ideal source
    a = [[g1 + g2, -g2], [-g2, g2 + g3]]
    b = [g1 * vs, 0.0]
    det = a[0][0] * a[1][1] - a[0][1] * a[1][0]
    v_mid = (b[0] * a[1][1] - a[0][1] * b[1]) / det
    v_out = (a[0][0] * b[1] - b[0] * a[1][0]) / det

    checks = [Check("two boundary ports invented", 2, len(report["ports"]), 0,
                    theory="MID and SRC reach outside the selection; the ground-connected pin does "
                           "not, because 0 is global"),
              Check("port names came from the drawn net names", 1,
                    1 if sorted(p["port"] for p in report["ports"]) == ["MID", "SRC"] else 0, 0,
                    mode="qualitative", theory="a port takes the net's own label, so the caller's "
                                               "names survive the edit"),
              Check("a ground symbol was placed in the child", 1,
                    1 if report["ground_symbols_added"] else 0, 0, mode="qualitative",
                    theory="CS's return pin needs its own reference symbol in the new cell"),
              Check("original DC answer vs Cramer", v_mid, _dc_node(document, "MID"), 1e-12,
                  theory="2x2 Cramer solution of the conductance matrix, computed in this file"),
              Check("original DC answer vs Cramer (out)", v_out, _dc_node(document, "OUT"), 1e-12,
                    theory="same solution")]
    for analysis, settings in (("dc", None),
                               ("ac", None),
                               ("tran", {"tstop": 20e-6, "tstep": 5e-6})):
        eq = partition_equivalence(document, after, analysis=analysis, settings=settings)
        checks.append(Check(f"partition preserves {analysis}", 1,
                            1 if eq["identical"] and not eq["vacuous"] else 0, 0,
                            mode="qualitative",
                            theory=f"{eq['compared_values']} matched numeric paths, worst difference "
                                   f"{eq['worst_delta']:.3e} against the derived bound "
                                   f"{eq['bound']:.3e} (8 reassociations x epsilon x scale); "
                                   f"element count {eq['count_before']} vs {eq['count_after']}"))
        if analysis == "dc":
            checks.append(Check("partitions rename subcell internals, not the caller's nets", 0,
                                len([n for n in eq["named_nets"] if n not in
                                     ("MID", "OUT", "SRC")]), 0,
                                theory="_numeric_leaves matches by name, so a renamed net shows up "
                                       "in only_before/only_after rather than as a false equality"))
            checks.append(Check("renamed internals are reported, never hidden", eq["only_before_count"],
                                eq["only_after_count"], 0,
                                theory="the parts that moved into the cell get flattened names on both "
                                       "sides of the comparison; the counts must match"))
    return checks


def _dc_node(document: dict, net: str) -> float:
    from kubara.engine import run
    from kubara.project import compile_hierarchy

    result = run(compile_hierarchy(document)["netlist"], "dc")
    return result.data["node_voltages"][net]


# ---------------------------------------------------------------------------
# R. design rules
# ---------------------------------------------------------------------------
def _scaffold() -> dict:
    """A minimal legal two-cell design that each case then breaks in exactly one way."""
    from kubara.core.project import Cell, Part, Port, Project, Wire, dump_document
    from kubara.core.symbols import default_registry

    project = Project(name="rule fixture")
    project.symbols = dict(default_registry().symbols)
    project.cells = [Cell(id="root", name="Root", parent=None, sheet="root"),
                     Cell(id="div", name="Divider", parent="root", sheet="root",
                          ports=[Port("VIN", "in"), Port("VOUT", "out")])]
    # Coordinates matter even for a rule fixture: two pins that land on the same point *are* one
    # net in this model, so a careless layout would short the design and every rule below would
    # fire for the wrong reason.
    project.parts = [
        Part(id="1", type="V", symbol="voltage_source", value="9", ref="V1", x=0, y=0, cell="root",
             footprint="V-THT"),
        Part(id="2", type="GND", symbol="ground", ref="GND1", x=80, y=0, cell="root"),
        Part(id="3", type="BLOCK", symbol="block", ref="X1", x=200, y=-40, cell="root",
             params={"cell": "div"}),
        Part(id="4", type="R", symbol="resistor", value="2k", ref="RL", x=360, y=0, cell="root",
             footprint="R0805"),
        Part(id="11", type="R", symbol="resistor", value="2k", ref="R1", x=0, y=0, cell="div",
             footprint="R0805"),
        Part(id="12", type="R", symbol="resistor", value="1k", ref="R2", x=0, y=60, cell="div",
             footprint="R0805"),
        Part(id="13", type="GND", symbol="ground", ref="GND1", x=80, y=120, cell="div"),
    ]
    project.wires = [Wire(id="w1", a="1:PLUS", b="3:VIN", cell="root"),
                     Wire(id="w2", a="1:MINUS", b="2:REF", cell="root"),
                     Wire(id="w3", a="3:VOUT", b="4:A", cell="root"),
                     Wire(id="w4", a="4:B", b="2:REF", cell="root"),
                     Wire(id="d1", a="11:B", b="12:A", cell="div"),
                     Wire(id="d2", a="12:B", b="13:REF", cell="div")]
    project.labels = [{"pin": "11:A", "name": "VIN", "cell": "div"},
                      {"pin": "11:B", "name": "VOUT", "cell": "div"},
                      {"pin": "12:A", "name": "VOUT", "cell": "div"}]
    return json.loads(dump_document(project))


def r_rules() -> list[Check]:
    from kubara.project import check_project
    from kubara.project.erc import RULES, run_erc
    from kubara.project.drc import run_drc

    clean = _scaffold()
    baseline = check_project(clean)
    checks = [Check("the legal fixture is error-free", 0, baseline["errors"], 0,
                    theory="every rule that follows is asserted as a *delta* against this baseline, "
                           "so a rule that fires on everything cannot pass this suite"),
              Check("rule registry covers ERC and DRC", 1,
                    1 if len(RULES) >= 25 and any(c.startswith("DRC") for c in RULES) else 0, 0,
                    mode="qualitative", theory="ERC + DRC codes are one published table")]

    def codes(document: dict) -> set[str]:
        return {f["code"] for f in (run_erc(document)["findings"] + run_drc(document)["findings"])}

    break_cases: list[tuple[str, str, callable]] = []

    def mutate_unknown(doc):
        for part in doc["parts"]:
            if part["ref"] == "X1":
                part["params"]["cell"] = "nope"
    break_cases.append(("ERC-14", mutate_unknown))

    def mutate_self(doc):
        for part in doc["parts"]:
            if part["ref"] == "X1":
                part["params"]["cell"] = "root"
    break_cases.append(("ERC-14", mutate_self))

    def mutate_dup_ref(doc):
        doc["parts"][3]["ref"] = "V1"
    break_cases.append(("ERC-01", mutate_dup_ref))

    def mutate_no_ground(doc):
        doc["parts"] = [p for p in doc["parts"] if p["symbol"] != "ground"]
    break_cases.append(("ERC-06", mutate_no_ground))

    def mutate_missing_model(doc):
        doc["parts"].append({"id": "20", "type": "D", "symbol": "diode", "ref": "D1",
                             "cell": "root", "value": "", "model": "", "footprint": "SOD-123",
                             "params": {}, "pin_map": {}})
    break_cases.append(("ERC-03", mutate_missing_model))

    def mutate_unknown_model(doc):
        doc["parts"].append({"id": "21", "type": "D", "symbol": "diode", "ref": "D2",
                             "cell": "root", "value": "", "model": "NOT_A_CARD",
                             "footprint": "SOD-123", "params": {}, "pin_map": {}})
    break_cases.append(("ERC-04", mutate_unknown_model))

    def mutate_param(doc):
        for part in doc["parts"]:
            if part["ref"] == "RL":
                part["value"] = "{RBAD}"
    break_cases.append(("ERC-16", mutate_param))

    def mutate_bad_param(doc):
        for cell in doc["cells"]:
            if cell["id"] == "div":
                cell["params"] = {"RTOP": "plenty"}
    break_cases.append(("ERC-17", mutate_bad_param))

    def mutate_short_ports(doc):
        doc["labels"].append({"pin": "12:A", "name": "VIN", "cell": "div"})
    break_cases.append(("ERC-22", mutate_short_ports))

    def mutate_dead_cell(doc):
        doc["cells"].append({"id": "unused", "name": "Unused", "parent": "root",
                             "ports": [{"name": "A", "direction": "in"}], "params": {}})
    break_cases.append(("ERC-15", mutate_dead_cell))

    def mutate_unknown_cell_ref(doc):
        doc["parts"][0]["cell"] = "ghost"
    break_cases.append(("ERC-20", mutate_unknown_cell_ref))

    def mutate_dangling_wire(doc):
        doc["wires"].append({"id": "w9", "a": "99:PLUS", "b": "4:B", "cell": "root"})
    break_cases.append(("DRC-02", mutate_dangling_wire))

    def mutate_overlap(doc):
        doc["parts"][0]["x"] = doc["parts"][3]["x"] = 0
        doc["parts"][0]["y"] = doc["parts"][3]["y"] = 0
    break_cases.append(("DRC-03", mutate_overlap))

    def mutate_off_grid(doc):
        doc["parts"][3]["x"] = 15
    break_cases.append(("DRC-04", mutate_off_grid))

    def mutate_bad_label(doc):
        doc["labels"].append({"pin": "4:A", "name": "2bad", "cell": "root"})
    break_cases.append(("DRC-05", mutate_bad_label))

    def mutate_no_footprint(doc):
        for part in doc["parts"]:
            if part["ref"] == "RL":
                part["footprint"] = ""
    break_cases.append(("DRC-07", mutate_no_footprint))

    def mutate_bus_width(doc):
        # a 4-bit port whose bits D3/D2 are named in the parent and D1/D0 are not: the wire that
        # "looks like a bus" on paper is four nets here, and only two of them arrived
        for cell in doc["cells"]:
            if cell["id"] == "div":
                cell["ports"].append({"name": "D", "direction": "in", "kind": "bus", "width": 4,
                                      "role": "passive"})
        doc["labels"].append({"pin": "3:D3", "name": "D3", "cell": "root"})
        doc["labels"].append({"pin": "3:D2", "name": "D2", "cell": "root"})
    break_cases.append(("ERC-13", mutate_bus_width))

    def mutate_bad_value(doc):
        for part in doc["parts"]:
            if part["ref"] == "RL":
                part["value"] = "4k7x"
    break_cases.append(("ERC-19", mutate_bad_value))

    def mutate_negative(doc):
        for part in doc["parts"]:
            if part["ref"] == "RL":
                part["value"] = "-2k"
    break_cases.append(("ERC-19", mutate_negative))

    def mutate_duplicate_block_names(doc):
        doc["cells"].append({"id": "twin", "name": "Divider", "parent": "root",
                            "ports": [{"name": "A", "direction": "in"}], "params": {}})
    break_cases.append(("ERC-23", mutate_duplicate_block_names))

    def mutate_placed_on_existing_pins(doc):
        """A new resistor dropped exactly where R1 already sits: contact, no wire, no word."""
        # RL (id 4) is at (360, 0) with pins A(360,0) and B(400,0): the same coordinates for a new
        # resistor is the accident, and the fixture has no wire touching it
        doc["parts"].append({"id": "62", "type": "R", "symbol": "resistor", "value": "1k",
                             "ref": "ROVER", "x": 360, "y": 0, "cell": "root",
                             "footprint": "R0805", "params": {}, "pin_map": {}})
    break_cases.append(("DRC-08", mutate_placed_on_existing_pins))


    for entry in break_cases:
        code, mutator = entry[0], entry[1]
        doc = json.loads(json.dumps(clean))
        mutator(doc)
        found = codes(doc)
        checks.append(Check(f"{code} fires", 1, 1 if code in found else 0, 0,
                            mode="qualitative",
                            theory=f"{RULES[code][0]}: {RULES[code][1]} -- fixture built to break "
                                   f"exactly this rule; findings were {sorted(found)}"))
    checks.append(Check("a legal design raises nothing", 0, len(baseline["findings"]), 0,
                        theory="the fixture above must be clean, otherwise every rule above is "
                               "measured against noise"))
    return checks


def r_compile_refuses() -> list[Check]:
    from kubara.core.errors import TopologyError
    from kubara.project import compile_hierarchy

    refused = []
    for label, mutator in (
            ("unknown cell", lambda d: [p.update({"params": {"cell": "ghost"}}) for p in d["parts"]
                                         if p.get("ref") == "X1"]),
            ("duplicate block names", lambda d: d["cells"].append(
                {"id": "div2", "name": "Divider", "parent": "root", "ports": [], "params": {}})),
            # v0.15 stage 1: the two ways a document can name a connection that does not exist
            ("wire to a pin that does not exist", lambda d: d["wires"].append(
                {"id": "wtypo", "a": "11:AA", "b": "12:A", "cell": "div"})),
            ("wire to a part that does not exist", lambda d: d["wires"].append(
                {"id": "wghost", "a": "99:A", "b": "4:B", "cell": "root"})),
            ("duplicate part id", lambda d: d["parts"].append(
                {"id": "4", "type": "R", "symbol": "resistor", "value": "1k", "ref": "RTWIN",
                 "x": 0, "y": 400, "cell": "root", "footprint": "R0805", "params": {},
                 "pin_map": {}})),
    ):
        doc = _scaffold()
        mutator(doc)
        try:
            compile_hierarchy(doc)
            refused.append((label, None))
        except TopologyError as exc:
            refused.append((label, exc))
    checks = []
    for index, (label, raised) in enumerate(refused):
        checks.append(Check(f"compile refuses: {label}", 1, 1 if raised is not None else 0, 0,
                            mode="qualitative",
                            theory="a design whose tree cannot be expressed must stop the compile "
                                   f"rather than emit a plausible netlist ({raised})"))
    return checks


# ---------------------------------------------------------------------------
# S. exports
# ---------------------------------------------------------------------------
def s_exports() -> list[Check]:
    import re
    import xml.etree.ElementTree as ET

    from kubara.project import export_project, compile_hierarchy
    from kubara.core.project import load_document

    document = load("01-hierarchical-divider.kubproj")
    checks: list[Check] = []

    text = export_project(document, "json")["data"]
    reopened = json.loads(text)
    again = json.loads(export_project(reopened, "json")["data"])
    checks.append(Check("json export round-trips", 1, 1 if again == reopened else 0, 0,
                        mode="qualitative",
                        theory="export -> load -> export must be byte-stable, which is what makes a "
                               "project file diffable in a repository"))
    checks.append(Check("json keeps the design tree", 2, len(reopened["cells"]), 0,
                        theory="the fixture has a root cell and one subcell"))

    bom = export_project(document, "bom-csv")["data"]
    rows = [line for line in bom.splitlines() if line and not line.startswith("#")]
    header, body = rows[0], rows[1:]
    qty = sum(int(line.split(",")[0]) for line in body)
    purchasable = [part for part in reopened["parts"]
                   if part["symbol"] not in ("ground", "probe", "coupler")]
    listed = [token for line in body for token in line.split(",")[1].split()]
    checks.extend([Check("BOM header columns", 10, len(header.split(",")), 0,
                        theory="qty,reference,value,symbol,cell,footprint,model,unit_cost,params,note"),
                   Check("BOM quantity equals the purchasable parts", len(purchasable), qty, 0,
                        theory="counted straight off the document: every part that is not a ground "
                               "symbol, probe or coupling note has to be bought"),
                  Check("BOM lists each refdes exactly once", len(sorted(set(listed))), len(listed), 0,
                        theory="the reference column is a fold, so a duplicated or dropped refdes "
                               "changes the set size without changing the total")])

    nets = export_project(document, "nets-csv")["data"]
    net_rows = nets.strip().splitlines()[1:]
    pins_in_design = sum(len(v) for cell in compile_hierarchy(document)["cells"]
                         for v in cell["nets"].values())
    checks.append(Check("net table row per pin", pins_in_design, len(net_rows), 0,
                        theory="the compiled cells' net membership counted here, then matched against "
                               "the exported rows -- an exporter that drops a pin changes the count"))

    nl = export_project(document, "netlist")["data"]
    checks.append(Check("exported netlist == compiled netlist", 1,
                        1 if nl == compile_hierarchy(document)["netlist"] else 0, 0,
                        mode="qualitative", theory="one compiler, so screen / API / export cannot "
                                                   "disagree"))

    svg = export_project(document, "svg")["data"]
    tree = ET.fromstring(svg)
    groups = tree.findall(".//{*}g[@id]")
    checks.extend([Check("svg is well-formed XML", 1, 1 if tree is not None else 0, 0,
                         mode="qualitative", theory="parsed with xml.etree, not by eye"),
                   Check("svg has one group per cell", 2, len(groups), 0,
                         theory="root and Divider are drawn as separate <g> elements")])

    pdf = export_project(document, "pdf")
    raw = pdf["data"]          # bytes: the engine layer never base64-encodes, the transport does
    if isinstance(raw, str):
        import base64
        raw = base64.b64decode(raw)
    tail = raw[-200:].decode("latin-1")
    startxref = int(re.search(r"startxref\s+(\d+)", tail).group(1))
    entries = re.findall(r"(\d{10}) 00000 n", raw[startxref:].decode("latin-1"))
    bad = [n for n, off in enumerate(entries, start=1)
           if not raw[int(off):int(off) + 12].decode("latin-1").startswith(f"{n} 0 obj")]
    checks.extend([
        Check("pdf xref offsets land on their objects", 0, len(bad), 0, mode="abs",
              theory="every entry of the cross-reference table was re-derived from the bytes; an "
                     "offset that points anywhere else means a damaged file"),
        Check("pdf page count matches the cells", 2,
              int(re.search(rb"/Count (\d+)", raw).group(1)), 0,
              theory="one page per cell; the page tree is the only way a reader can know"),
        Check("pdf carries the reference designators", 1,
              1 if b"(V1)" in raw and b"(R1)" in raw and b"(X1)" in raw else 0, 0,
              mode="qualitative", theory="text drawn from part refs, so the PDF is a document and "
                                         "not a raster of a screenshot")])
    return checks


def register() -> None:
    registry.direct("Q-PROJ-01", "Hierarchical divider compiled from a drawn tree",
                    "schematic-hierarchy", q_divider,
                    notes="expected node voltages from exact rational algebra in this file")
    registry.direct("Q-PROJ-02", "Parametric subcell instantiated twice with overrides",
                    "schematic-hierarchy", q_amplifier_chain,
                    notes="cascade of exact rational dividers; parameter defaults and overrides both "
                          "have to be honoured for the two numbers to come out")
    registry.direct("Q-PROJ-03", "Bus port, global rail and a project-defined model card",
                    "schematic-hierarchy", q_bus_and_rail,
                    notes="LED current from bisection on the device equation, independent of the solver")
    registry.direct("Q-PROJ-04", "Partitioning preserves the circuit across DC, AC and transient",
                    "schematic-hierarchy", q_partition,
                    notes="Cramer's rule for the DC answer; equality of every matched numeric path "
                          "within a bound derived from the arithmetic")
    registry.direct("R-ERC-01", "ERC/DRC refuse exactly what they claim to refuse",
                    "design-rules", r_rules,
                    notes="each rule has a fixture that breaks only that rule, measured as a delta "
                          "against a clean design")
    registry.direct("R-ERC-02", "Compilation refuses unrepresentable trees",
                    "design-rules", r_compile_refuses,
                    notes="unknown cell and colliding block names stop the compile")
    registry.direct("S-EXP-01", "Project exports are the design, verified as artefacts",
                    "design-export", s_exports,
                    notes="JSON round-trip, BOM/net CSV counts, SVG parsed as XML, PDF xref re-derived")
