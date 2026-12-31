"""kubara.hdl -- Verilog-subset front end: parse, elaborate, simulate, dump.

Public entry points (all pure standard library, all exercised by tests/test_v11.py):

``parse(text)``                    -> program AST + module table (diagnostics, not guesses)
``simulate(text, top=, until=)``   -> SimResult (log, assertions, timing, VCD, SVG)
``run_example(name)``              -> SimResult for a shipped self-checking example
``examples()``                     -> names + titles of the shipped set

The subset boundary and every known deviation from IEEE 1364 are stated in docs/HDL.md;
BUILD_STATE.md lists what this engine does not do (no SDF, no signed, no generate).
"""
from __future__ import annotations

import os

from .lexer import HDLError, tokenize                     # noqa: F401  (re-exported)
from .parser import parse                                  # noqa: F401
from .elab import Design, elaborate                        # noqa: F401
from .sim import Sim, SimResult                            # noqa: F401

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXAMPLE_DIR = os.path.join(ROOT, "examples", "hdl")

EXAMPLE_TITLES = {
    "gates": "Combinational basics: assign, gates, hierarchy, x/z behaviour",
    "counter": "Ripple + synchronous counters with hand-computed counts and timing",
    "pwm": "Parameterised PWM: duty from a comparator, high-time counted by the TB",
    "ram": "16x8 memory write/read with self-checking readback",
    "uart": "UART TX -> RX loopback at 9600-baud-style bit cells, parity function",
    "spi": "SPI master + slave full-duplex byte exchange, mode 0",
    "i2c": "Two-wire master/slave write transaction with ACK decode",
    "cpu": "8-bit stored-program processor running an add/store routine",
    "mixed-pwm-rc": "Mixed-signal: HDL PWM through an RC to a DC level (cosim demo)",
}


def top_module_of(program) -> str:
    """The module no other module instantiates -- the TB rule, not a guess."""
    defs = {m[1]: m for m in program[2]}
    instantiated = set()
    for m in program[2]:
        for item in m[4]:
            if isinstance(item, tuple) and item[0] == "inst":
                instantiated.add(item[1])
    roots = [name for name in defs if name not in instantiated]
    if not roots:
        raise HDLError("no top module: every module is instantiated (a cycle?)")
    return roots[-1]         # source-convention: the testbench is defined last


def simulate(text: str, top: str | None = None, *, until: int = 100_000) -> SimResult:
    program = parse(text)
    design = Design(program)
    sim = Sim(design, top or top_module_of(program), until=until)
    result = sim.run()
    from .vcd import to_vcd                # late imports keep 'parse only' cheap
    from .wave import waveform_svg
    result.vcd = to_vcd(sim)
    result.svg = waveform_svg(sim)
    result.sim = sim
    return result


def read_example(name: str) -> str:
    safe = "".join(ch for ch in name if ch.isalnum() or ch in "-_")
    path = os.path.join(EXAMPLE_DIR, safe + ".v")
    if not os.path.isfile(path):
        raise HDLError(f"no example '{safe}'; available: " + ", ".join(sorted(examples())))
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def examples() -> dict:
    if not os.path.isdir(EXAMPLE_DIR):
        return {}
    out = {}
    for fn in sorted(os.listdir(EXAMPLE_DIR)):
        if fn.endswith(".v"):
            name = fn[:-2]
            out[name] = EXAMPLE_TITLES.get(name, name)
    return out


def run_example(name: str, *, until: int = 4_000_000) -> SimResult:
    return simulate(read_example(name), until=until)
