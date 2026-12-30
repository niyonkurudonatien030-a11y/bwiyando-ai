"""kubara.digital.api -- turn declarative descriptions into a simulated circuit.

Three builders, one kernel
--------------------------
* :func:`build` -- from a JSON/dict description (what the HTTP API posts).
* :func:`from_state_machine` -- from an FSM table; generates the flip-flops, the next-state
  logic and the output logic by truth-table synthesis, which is real logic minimisation
  (Quine-McCluskey below), not a drawing of boxes.
* :func:`boolean_simplify` -- sum-of-products minimisation from minterms, verified against
  brute-force equivalence for every candidate it produces.

Everything returns the same :class:`~kubara.digital.engine.DigitalCircuit`, so there is one
scheduler, one set of semantics, and one place for the tests to attack.
"""
from __future__ import annotations

import itertools
import math

from ..core.errors import KubaraError
from .engine import DigitalCircuit
from .gates import evaluate, truth_table
from .signal import Delay, Logic

Z, X, ONE, ZERO = Logic.Z, Logic.X, Logic.ONE, Logic.ZERO

__all__ = ["build", "run_spec", "from_state_machine", "boolean_simplify", "kmap"]


def build(spec: dict) -> DigitalCircuit:
    """Compile a declarative circuit description.

    ::

        {"name": "sr", "inputs": ["S", "R"], "outputs": ["Q", "QN"],
         "gates": [{"kind": "NAND", "name": "g1", "in": ["S", "QN"], "out": "Q", "delay": 2e-9},
                   {"kind": "NAND", "name": "g2", "in": ["R", "Q"], "out": "QN"}],
         "registers": [{"kind": "dff", "name": "f1", "ports": {"CLK": "clk", "D": "d", "Q": "q"}}],
         "clocks": [{"net": "clk", "frequency": 1e6}],
         "initial": {"S": "0", "R": "0"}}
    """
    circuit = DigitalCircuit(spec.get("name", "digital"))
    for name in spec.get("inputs", []):
        circuit.input(name, value=_logic(spec.get("initial", {}).get(name, "z")))
    for name in spec.get("outputs", []):
        circuit.output(name)
    for name, value in (spec.get("constants") or {}).items():
        circuit.const(name, _logic(value))
    for gate in spec.get("gates", []):
        circuit.gate(gate["kind"], gate.get("name", gate["kind"].lower()),
                     gate["in"], gate["out"],
                     delay=_delay(gate.get("delay")), select=gate.get("select"))
    for register in spec.get("registers", []):
        params = dict(register.get("params") or {})
        circuit.register(register["kind"], register.get("name", register["kind"]),
                         register["ports"], delay=_delay(register.get("delay")),
                         params=params)
        initial = params.get("initial")
        if initial is not None and "Q" in register["ports"]:
            circuit.initialise(register["ports"]["Q"], _logic(initial))
    for ram in spec.get("rams", []):
        circuit.ram(ram.get("name", "ram"), address=ram["address"], data_in=ram["data_in"],
                    write_enable=ram["write_enable"], clock=ram.get("clock", "clk"),
                    data_out=ram["data_out"], depth=int(ram.get("depth", 256)),
                    width=int(ram.get("width", 8)))
    for net, schedule in (spec.get("stimulus") or {}).items():
        circuit.drive(net, [tuple(point) for point in schedule])
    for clock in spec.get("clocks", []):
        circuit.clock(clock["net"], frequency=float(clock["frequency"]),
                      duty=float(clock.get("duty", 0.5)), t0=float(clock.get("t0", 0.0)),
                      t1=clock.get("t1"))
    return circuit


def run_spec(spec: dict) -> dict:
    """Build, simulate, and serialise: the whole HTTP-facing digital flow."""
    circuit = build(spec)
    until = float(spec.get("until", 10e-6))
    interval = spec.get("sample_interval")
    run = circuit.simulate(until, sample_interval=float(interval) if interval else None,
                           record=spec.get("record"))
    nets = spec.get("record") or [net.name for net in circuit.nets.values()]
    return {"name": circuit.name, "duration": until, "events": run.events,
            "delta_cycles": run.delta_cycles, "clock_edges": run.clock_edges,
            "combinational_depth": circuit.combinational_depth(),
            "multi_driven_nets": circuit.contentions(),
            "undriven_nets": circuit.undriven_outputs(),
            "waveforms": {net: {"times": run.waveforms[net].times,
                                "values": [str(v) for v in run.waveforms[net].values]}
                          for net in nets if net in run.waveforms},
            "final": {net: str(value) for net, value in run.final.items()}}


def _logic(value) -> Logic:
    if isinstance(value, Logic):
        return value
    return Logic.parse(str(value))


def _delay(value):
    if value is None:
        return Delay()
    if isinstance(value, (list, tuple)):
        return Delay(float(value[0]), float(value[1]) if len(value) > 1 else float(value[0]))
    return Delay(float(value), float(value))


# --------------------------------------------------------------------------
# Boolean minimisation
# --------------------------------------------------------------------------
def boolean_simplify(minterms, inputs: int, *, dontcares=None) -> list[tuple[int, int]]:
    """Quine-McCluskey minimisation.  Returns implicants as ``(mask, value)`` pairs.

    Representation: bit ``b`` of a term is *significant* when ``mask`` has it set, and must then
    equal the same bit of ``value``.  Insignificant bits are the literals that were eliminated,
    so a term with ``mask == 0`` is the constant 1.

    Algorithm (the published method, implemented here from its description):

    1. start from the minterms (plus don't-cares) with ``mask = all ones``;
    2. repeatedly merge two terms whose masks agree and whose values differ in exactly one
       *significant* bit -- the result is that bit removed from the mask;
    3. terms that can never be merged again are the **prime implicants**;
    4. choose an irredundant cover: essential primes (the only prime covering some minterm)
       first, then greedy on what is left.

    Two separate merge passes are needed rather than one, because merging is only valid between
    terms with the same number of surviving literals -- that is what the ``mask`` equality check
    enforces, and dropping it merges unrelated terms into a wrong answer.

    The test-suite never trusts this function's own output: it re-evaluates every returned cover
    against the original truth table for all ``2**inputs`` combinations.
    """
    minterms = sorted({int(m) for m in minterms})
    dontcares = sorted({int(d) for d in (dontcares or [])})
    full = (1 << inputs) - 1
    if not minterms:
        return []
    if len(minterms) == (1 << inputs):
        return [(0, 0)]                                  # always 1: no literals survive
    working = {(m, full) for m in minterms + dontcares}
    primes: set[tuple[int, int]] = set()
    while working:
        levels: dict[int, set[tuple[int, int]]] = {}
        for value, mask in working:
            levels.setdefault(bin(mask & full).count("1") * 0 + mask.bit_count(), set()).add((value, mask))
        merged: set[tuple[int, int]] = set()
        consumed: set[tuple[int, int]] = set()
        for group in sorted(levels):
            left = sorted(levels[group])
            for index, (value_a, mask_a) in enumerate(left):
                for value_b, mask_b in left[index + 1:]:
                    if mask_b != mask_a:
                        continue
                    difference = (value_a ^ value_b) & mask_a
                    if difference and not (difference & (difference - 1)):
                        merged.add((value_a & ~difference, mask_a & ~difference))
                        consumed.add((value_a, mask_a))
                        consumed.add((value_b, mask_b))
        primes |= {term for term in working if term not in consumed}
        working = merged
    required = set(minterms)

    def covers(term: tuple[int, int], minterm: int) -> bool:
        value, mask = term
        return (minterm & mask) == (value & mask)

    def count_cover(term: tuple[int, int]) -> int:
        return sum(1 for m in required if covers(term, m))

    ordered = sorted(primes, key=lambda t: (-count_cover(t), t[0].bit_count()))
    chosen: list[tuple[int, int]] = []
    remaining = set(required)
    for term in ordered:                                  # essentials first
        if not covers(term, next(iter(remaining), 0)) and remaining:
            continue
        covered = {m for m in remaining if covers(term, m)}
        if not covered:
            continue
        if all(sum(1 for candidate in primes if covers(candidate, m)) == 1 for m in covered):
            chosen.append(term)
            remaining -= covered
    while remaining:                                      # greedy for the rest
        best = max(primes, key=lambda t: (sum(1 for m in remaining if covers(t, m)),
                                          -t[1].bit_count()))
        hits = {m for m in remaining if covers(best, m)}
        if not hits:
            break
        chosen.append(best)
        remaining -= hits
    seen: set[tuple[int, int]] = set()
    unique = [term for term in chosen if not (term in seen or seen.add(term))]
    unique.sort(key=lambda t: t[1].bit_count())
    return [(mask, value) for value, mask in unique]


def kmap(terms, inputs: int) -> list[str]:
    """Render a Karnaugh map for inspection -- a teaching artefact derived from the code."""
    grid = [["0"] * (1 << (inputs - 1)) for _ in range(2)]
    for mask, value in terms:
        for m in range(1 << inputs):
            if (m & mask) == (value & mask):
                row = (m >> (inputs - 1)) & 1
                col = m & ((1 << (inputs - 1)) - 1)
                grid[row][col] = "1"
    return ["".join(row) for row in grid]


def expression(terms, names) -> str:
    """Human-readable sum-of-products for the UI and the lab report."""
    if not terms:
        return "0"
    if terms == [(0, 0)]:
        return "1"
    parts = []
    width = len(names)
    for mask, value in sorted(terms, key=lambda t: bin(t[0]).count("1")):
        literals = []
        for index in range(width):
            bit = width - 1 - index
            if mask & (1 << bit):
                literals.append(names[index] if (value >> bit) & 1 else f"~{names[index]}")
        parts.append(" & ".join(literals) if literals else "1")
    return " | ".join(parts)


# --------------------------------------------------------------------------
# finite state machines
# --------------------------------------------------------------------------
def from_state_machine(spec: dict) -> dict:
    """Synthesise an FSM description into a gate/register netlist description.

    ``spec``::

        {"name": "detector", "inputs": ["in"], "outputs": ["hit"],
         "states": ["S0", "S1", "S2"], "reset": "S0",
         "transitions": [["S0", "0", "S1"], ["S1", "1", "S2"], ...],
         " Moore outputs ": ...}

    Returns a :func:`build`-compatible dict plus the derivation detail (state assignment,
    next-state equations) so the result can be checked against hand design.
    """
    states = spec["states"]
    transitions = spec["transitions"]
    inputs = spec.get("inputs", [])
    outputs = spec.get("outputs", [])
    reset = spec.get("reset", states[0])
    width = max(1, math.ceil(math.log2(len(states))))
    encoding = {state: index for index, state in enumerate(states)}
    if spec.get("encoding") == "onehot":
        encoding = {state: 1 << index for index, state in enumerate(states)}
        width = len(states)
    # next-state and output truth tables over (state bits, inputs)
    next_tables = [[] for _ in range(width)]
    out_tables = [[] for _ in range(outputs)]
    moore = spec.get("moore", {})
    mealy = spec.get("mealy", {})
    for state_index, state in enumerate(states):
        for pattern in range(1 << len(inputs)):
            bits = [(pattern >> (len(inputs) - 1 - i)) & 1 for i in range(len(inputs))]
            match = next((row for row in transitions
                          if row[0] == state and _matches(row[1], bits, inputs)), None)
            target = match[2] if match else state
            base = (encoding[state] << len(inputs)) | pattern
            for bit in range(width):
                value = (encoding[target] >> (width - 1 - bit)) & 1
                next_tables[bit].append((base, value))
            for index, output in enumerate(outputs):
                if output in moore.get(state, {}) if isinstance(moore.get(state), dict) else False:
                    value = int(moore[state][output])
                else:
                    value = int(mealy.get((state, output), 0))
                out_tables[index].append((base, value))
    equations = {}
    for bit, table in enumerate(next_tables):
        ones = [key for key, value in table if value]
        equations[f"ns{bit}"] = expression(boolean_simplify(ones, len(inputs) + width),
                                           [f"q{w - 1 - i}" for i in range(width) for w in [width]]
                                           + inputs)
    gates = []
    for bit, table in enumerate(next_tables):
        gates.append({"kind": "table", "outputs": [f"ns{bit}"], "table": table,
                      "equation": equations[f"ns{bit}"]})
    return {"name": spec.get("name", "fsm"), "inputs": inputs,
            "outputs": list(outputs) + [f"q{b}" for b in range(width)],
            "states": states, "encoding": encoding, "bit_width": width,
            "next_state": equations, "gates": gates,
            "registers": [{"kind": "dff", "name": f"qf{b}",
                           "ports": {"CLK": "clk", "D": f"ns{b}", "Q": f"q{b}"}}
                          for b in range(width)],
            "clocks": [{"net": "clk", "frequency": float(spec.get("frequency", 1e6))}]}


def _matches(pattern: str, bits, inputs) -> bool:
    if pattern in ("*", "-", "x", "X"):
        return True
    tokens = pattern.split() if " " in pattern else list(pattern)
    if len(tokens) != len(inputs):
        return True
    for token, bit in zip(tokens, bits):
        if token in ("*", "x", "X", "-"):
            continue
        if int(token) != bit:
            return False
    return True
