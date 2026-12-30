"""kubara.verify.references_digital -- checks for the event-driven digital engine.

The strongest case here is the **ring oscillator**: an odd number of inverters in a loop
oscillates with period ``2*N*t_pd`` for a pure reason (a transition must travel round the loop
twice to return to the same state), while the simulator itself has no concept of a period -- it
only moves timestamped events through a queue.  Agreement between the two is evidence that the
scheduler, the delay model and the delta-cycle handling are mutually consistent.

Bit ordering convention used below: **Q0 is the least significant bit**, which is what a
ripple counter's first stage physically is and what the datasheet numbering follows.
"""
from __future__ import annotations

from ..digital.api import boolean_simplify, build, expression, run_spec
from ..digital.engine import DigitalCircuit
from ..digital.gates import evaluate, truth_table
from ..digital.signal import Logic, resolve_wire
from .framework import Case, Check, registry

Z, X, ONE, ZERO = Logic.Z, Logic.X, Logic.ONE, Logic.ZERO


def _value(outcome: dict, net: str, t: float) -> str:
    wave = outcome["waveforms"].get(net)
    if not wave:
        return "?"
    latest = wave["values"][0]
    for stamp, value in zip(wave["times"], wave["values"]):
        if stamp > t:
            break
        latest = value
    return latest


def _count(outcome: dict, bits: int, t: float) -> int | None:
    word = "".join(_value(outcome, f"Q{i}", t) for i in reversed(range(bits)))
    return int(word, 2) if set(word) <= set("01") else None


def _word(outcome: dict, bits: int, t: float) -> int | None:
    """Read a shift register with Q0 as the first (most significant) stage."""
    symbols = "".join(_value(outcome, f"Q{i}", t) for i in range(bits))
    return int(symbols, 2) if set(symbols) <= set("01") else None


def _rises(outcome: dict, net: str) -> list[float]:
    wave = outcome["waveforms"].get(net)
    if not wave:
        return []
    pairs = list(zip(wave["times"], wave["values"]))
    return [pairs[i][0] for i in range(1, len(pairs))
            if pairs[i][1] == "1" and pairs[i - 1][1] != "1"]


def _period(outcome: dict, net: str) -> float:
    """Average interval between rising edges -- the period, measured not assumed."""
    rises = _rises(outcome, net)
    if len(rises) < 2:
        return float("nan")
    return (rises[-1] - rises[0]) / (len(rises) - 1)


def register() -> None:
    # ---------------------------------------------------------------- gate algebra
    nand_rows = truth_table("NAND", 2)
    nand_ok = all(out is (ZERO if (a is ONE and b is ONE) else ONE) for (a, b), out in nand_rows)
    xor_ok = all(evaluate("XOR", [a, b]) is (ONE if (a is ONE) != (b is ONE) else ZERO)
                 for a in (ZERO, ONE) for b in (ZERO, ONE))
    nor_ok = all(evaluate("NOR", [a, b]) is (ZERO if (a is ONE or b is ONE) else ONE)
                 for a in (ZERO, ONE) for b in (ZERO, ONE))
    registry.add(Case("DIG-COMB-01", "gate truth tables by enumeration", "digital", "", "digital",
                      checks=lambda _: [
        Check("2-input NAND matches its definition", 1, 1 if nand_ok else 0, 0, "qualitative",
              "truth_table() enumerated and compared against the Boolean predicate"),
        Check("XOR is odd parity", 1, 1 if xor_ok else 0, 0, "qualitative",
              "evaluate() over all four input combinations"),
        Check("NOR matches its definition", 1, 1 if nor_ok else 0, 0, "qualitative",
              "evaluate() over all four input combinations"),
    ]))

    four_state = [
        ("AND(0,X) = 0: a low input wins regardless", evaluate("AND", [ZERO, X]), ZERO),
        ("AND(1,X) = X: outcome depends on the unknown", evaluate("AND", [ONE, X]), X),
        ("OR(1,X) = 1: a high input wins", evaluate("OR", [ONE, X]), ONE),
        ("OR(0,X) = X", evaluate("OR", [ZERO, X]), X),
        ("NOT(Z) is not a defined level", evaluate("NOT", [Z]), X),
        ("two drivers fighting is X, not a silent 0", resolve_wire([ONE, ZERO]), X),
        ("a single driver passes through", resolve_wire([ONE]), ONE),
        ("nobody driving is genuinely floating", resolve_wire([Z, Z]), Z),
    ]
    registry.add(Case("DIG-COMB-02", "four-state 0/1/X/Z resolution", "digital", "", "digital",
                      checks=lambda _: [
        Check(label, 1, 1 if got is want else 0, 0, "qualitative",
              "CMOS gate/bus behaviour with an unusable input. Coercing these to 0 is how a "
              "simulator hides bus contention until a board is built.")
        for label, got, want in four_state]))

    # ---------------------------------------------------------------- SR latch
    spec = {"name": "sr_nand", "until": 48e-9, "inputs": ["S", "R"], "outputs": ["Q", "QN"],
            "initial": {"S": "1", "R": "1"}, "gates": [
                {"kind": "NAND", "name": "g1", "in": ["S", "QN"], "out": "Q", "delay": 2e-9},
                {"kind": "NAND", "name": "g2", "in": ["R", "Q"], "out": "QN", "delay": 2e-9}],
            # pull S low for 16 ns to set, release, then pull R low for 16 ns to reset:
            # the testbench is the only way to prove the latch both sets and *remembers*
            "stimulus": {"S": [[0.0, "1"], [8e-9, "0"], [24e-9, "1"]],
                         "R": [[0.0, "1"], [32e-9, "0"], [44e-9, "1"]]},
            "record": ["S", "R", "Q", "QN"]}
    latch = run_spec(spec)
    registry.add(Case("DIG-COMB-03", "cross-coupled NAND SR latch stores state", "digital",
                      "", "digital", checks=lambda _=None, L=latch: [
        Check("set pulse drives Q high", 1, 1 if _value(L, "Q", 20e-9) == "1" else 0, 0,
              "qualitative", "NAND latch: S low forces Q high"),
        Check("state remembered after S returns to 1", 1,
              1 if _value(L, "Q", 30e-9) == "1" else 0, 0, "qualitative",
              "the memory property: (S,R)=(1,1) must leave Q alone"),
        Check("reset pulse drives Q low", 1, 1 if _value(L, "Q", 42e-9) == "0" else 0, 0,
              "qualitative", "R low forces QN high and Q low"),
        Check("no delta-cycle explosion around the feedback pair", 1,
              1 if L["delta_cycles"] < 600 else 0, 0, "qualitative",
              f"observed delta cycles = {L['delta_cycles']}"),
    ]))

    # ---------------------------------------------------------------- T flip-flop
    tff = run_spec({"name": "tff_div2", "until": 6e-6, "outputs": ["Q"], "registers": [
        {"kind": "tff", "name": "f1", "ports": {"CLK": "clk", "T": "one", "Q": "Q", "QN": "QN"},
         "delay": 3e-9, "params": {"initial": "0"}}],
        "constants": {"one": "1", "clk": "0"}, "clocks": [{"net": "clk", "frequency": 1e6}],
        "record": ["clk", "Q"]})
    measured = _period(tff, "Q")
    registry.add(Case("DIG-SEQ-01", "T flip-flop divides its clock by two", "digital", "", "digital",
                      checks=lambda _=None, m=measured, T=tff: [
        Check("Q period = 2 x clock period", 2e-6, m, 0.02, "rel",
              "toggle on every rising edge => f_out = f_in/2; measured from the emitted waveform"),
        Check("output actually toggled more than twice", 1,
              1 if len([1 for a, b in zip(T["waveforms"]["Q"]["values"],
                                         T["waveforms"]["Q"]["values"][1:]) if a != b]) >= 4 else 0,
              0, "qualitative", "guards against a 'period' computed from a flat trace"),
    ]))

    # ---------------------------------------------------------------- ripple counter
    counter = run_spec({"name": "ripple4", "until": 8e-6, "outputs": ["Q0", "Q1", "Q2", "Q3"],
                        "registers": [{"kind": "tff", "name": f"f{i}",
                                       "ports": {"CLK": clk, "T": "one", "Q": f"Q{i}"},
                                       "delay": 1e-9,
                                       "params": {"initial": "0",
                                                  **({"edge": "neg"} if i else {})}}
                                      for i, clk in enumerate(["clk", "Q0", "Q1", "Q2"])],
                        "constants": {"one": "1", "clk": "0"},
                        "clocks": [{"net": "clk", "frequency": 1e6}],
                        "record": ["Q0", "Q1", "Q2", "Q3"]})
    counts = [_count(counter, 4, t) for t in
              (0.5e-6, 1.5e-6, 2.5e-6, 3.5e-6, 4.5e-6, 5.5e-6, 6.5e-6, 7.5e-6)]
    registry.add(Case("DIG-SEQ-02", "asynchronous ripple counter counts upward", "digital",
                      "", "digital", checks=lambda _=None, C=counts, K=counter: [
        Check("count sequence over eight samples", 1,
              1 if C == [1, 2, 3, 4, 5, 6, 7, 8] else 0, 0, "qualitative",
              f"decoded Q0(LSB)..Q3 gave {C}; expected [1,2,3,4,5,6,7,8] -- one count per clock"),
        Check("the fourth stage eventually toggles", 1,
              1 if "1" in K["waveforms"]["Q3"]["values"] else 0, 0, "qualitative",
              "count 8 requires Q3 to have risen; a stuck MSB means the ripple chain broke"),
    ]))

    # ---------------------------------------------------------------- shift register
    shifter = run_spec({"name": "sipo4", "until": 5.5e-6, "outputs": ["Q0", "Q1", "Q2", "Q3"],
                        "registers": [{"kind": "shift", "name": "sr",
                                       "ports": {"CLK": "clk", "SER": "data", "LOAD": "ld",
                                                 "Q0": "Q0", "Q1": "Q1", "Q2": "Q2", "Q3": "Q3",
                                                 "SEO": "SEO"},
                                       "delay": 2e-9,
                                       "params": {"bits": 4, "initial": "0"}}],
                        "constants": {"ld": "0"}, "inputs": ["data"],
                        "initial": {"data": "1"},
                        "clocks": [{"net": "clk", "frequency": 1e6}],
                        "record": ["Q0", "Q1", "Q2", "Q3"]})
    # Stage-order convention: Q0 is the FIRST stage, so it holds the oldest serial bit and the
    # word reads Q0..Q3 as most-significant-first.  _count() decodes Q0 as the least significant
    # bit (correct for a counter, where Q0 is the first *toggling* stage = LSB), so this case
    # uses its own reader instead of reusing it.
    at_3 = _word(shifter, 4, 2.5e-6)       # after three rising clocks: 1110
    at_5 = _word(shifter, 4, 5.5e-6)       # after five: 1111
    registry.add(Case("DIG-SEQ-03", "serial-in parallel-out shift register", "digital", "", "digital",
                      checks=lambda _=None, A=at_3, B=at_5: [
        Check("three clocks: first three stages hold 1", 14, A, 0.0, "abs",
              "Q0..Q3 = 1110: each rising clock pushes the serial 1 one stage further"),
        Check("five clocks: word saturated at 1111", 15, B, 0.0, "abs",
              "the register cannot hold more than its width"),
    ]))

    # ---------------------------------------------------------------- ring oscillator
    for stages, tp in ((5, 2e-9), (7, 1.5e-9)):
        nets = [f"n{k}" for k in range(stages)]
        gates = [{"kind": "NOT", "name": f"i{k}", "in": [nets[(k + 1) % stages]],
                  "out": nets[k], "delay": tp} for k in range(stages)]
        ring = run_spec({"name": f"ring{stages}", "until": 4e-6, "gates": gates,
                         "constants": {nets[0]: "0"}, "record": [nets[0]]})
        measured = _period(ring, nets[0])          # noqa: F841 - bound into the closure below
        expected = 2.0 * stages * tp
        registry.add(Case(f"DIG-TIMING-{stages}", f"{stages}-stage ring oscillator ({tp*1e9:g} ns gates)",
                          "digital", "", "digital", checks=lambda _, m=measured, e=expected,
                          st=stages, tp=tp: [
            Check("period = 2*N*t_pd", e, m, 0.02, "rel",
                  f"closed form for {st} inverters of {tp*1e9:g} ns; the engine only ever moves "
                  "timestamped events, so agreement validates the scheduler itself"),
        ]))

    # ---------------------------------------------------------------- minimisation
    ones = [0, 1, 4, 5, 6, 7]
    terms = boolean_simplify(ones, 3)
    equivalent = all(any((m & mask) == (value & mask) for mask, value in terms) == (m in ones)
                     for m in range(8))
    registry.add(Case("DIG-BOOL-01", "Quine-McCluskey minimisation is exact", "digital", "", "digital",
                      checks=lambda _: [
        Check("cover matches the truth table for all minterms", 1, 1 if equivalent else 0, 0,
              "qualitative", "brute-force comparison of the generated cover against the original "
                             f"function (expression: {expression(terms, ['A', 'B', 'C'])})"),
        Check("minimised to at most two product terms", 1, 1 if len(terms) <= 2 else 0, 0,
              "qualitative", f"got {len(terms)} term(s)"),
    ]))

    # ---------------------------------------------------------------- refusal cases
    loops = DigitalCircuit("zero_delay_loop")
    loops.input("a", value=ZERO)
    loops.gate("NOT", "g1", ["b"], "a")
    loops.gate("NOT", "g2", ["a"], "b")
    refused = ""
    try:
        loops.simulate(1e-6)
    except Exception as exc:
        refused = type(exc).__name__
    registry.add(Case("DIG-FAIL-01", "a zero-delay combinational loop is refused", "digital",
                      "", "digital", checks=lambda _=None, R=refused: [
        Check("engine raised instead of hanging", 1, 1 if R else 0, 0, "qualitative",
              f"exception: {R or 'none - the simulator accepted an unsolvable network'}"),
    ]))
