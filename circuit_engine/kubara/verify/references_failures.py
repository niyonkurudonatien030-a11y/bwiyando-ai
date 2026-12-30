"""kubara.verify.references_failures -- cases where refusing is the correct behaviour.

Rule 11 says a simulation must be *falsifiable*.  For a simulator, the things it must
refuse to do are as important as the numbers it produces: an ungrounded netlist, a
floating net, an ideal-source loop or a missing model card has no answer, and silently
returning one is worse than an error message.

Each case here asserts an exception type.  A case that "passes" because the engine
returned a plausible-looking number is a failing case.
"""
from __future__ import annotations

from ..core.errors import ConvergenceError, LinearAlgebraError, NetlistError, TopologyError
from .framework import Check, registry


def _raises(netlist: str, analysis: str, expected: type, settings: dict | None = None):
    def check(result):
        raised = result.errors[0] if result.errors else None
        return [Check(f"refused with {expected.__name__}", 1,
                      1 if (raised and expected.__name__ in raised) else 0, 0, mode="qualitative",
                      theory=f"{analysis} of an invalid circuit must raise {expected.__name__}, "
                             f"got: {raised or 'an answer (WRONG)'}")]
    return check


def register() -> None:
    """Each case must be *refused*: an exception, not a plausible number."""
    cases = [
        ("FAIL-01", "no ground connection at all",
         "V1 A B DC 5\nR1 B A 1k\n.end\n", TopologyError),
        ("FAIL-02", "net attached to a single component pin",
         "V1 A 0 DC 5\nR1 A OUT 1k\nR2 OUT 0 1k\nC1 SPARE 0 1u\n.end\n", TopologyError),
        ("FAIL-03", "two identical ideal voltage sources in parallel",
         "V1 A 0 DC 5\nV2 A 0 DC 5\nR1 A 0 1k\n.end\n", (TopologyError, LinearAlgebraError)),
        ("FAIL-04", "a loop of ideal voltage sources",
         "V1 A B DC 5\nV2 B A DC 5\n.end\n", (TopologyError, LinearAlgebraError)),
        ("FAIL-05", "unparsable component value",
         "V1 A 0 DC 5\nR1 A OUT banana\nR2 OUT 0 1k\n.end\n", NetlistError),
        ("FAIL-06", "model card never declared",
         "V1 A 0 DC 5\nR1 A K 1k\nD1 K 0 NEVER_DEFINED\n.end\n", (NetlistError, TopologyError)),
        ("FAIL-07", ".include is rejected outright",
         ".include /etc/passwd\nV1 A 0 DC 5\nR1 A 0 1k\n.end\n", NetlistError),
        ("FAIL-08", ".control shell directive is rejected",
         ".control\nglobal\n.endc\nV1 A 0 DC 5\nR1 A 0 1k\n.end\n", NetlistError),
        ("FAIL-09", "duplicate element name",
         "V1 A 0 DC 5\nR1 A OUT 1k\nR1 OUT 0 1k\n.end\n", NetlistError),
        ("FAIL-10", "subcircuit call is refused rather than guessed",
         "V1 A 0 DC 5\nX1 A 0 MYBLOCK\n.end\n", NetlistError),
        ("FAIL-11", "unknown analysis name is refused",
         "V1 A 0 DC 5\nR1 A 0 1k\n.end\n", Exception),
        ("FAIL-12", "missing transient stop time is refused",
         "V1 A 0 DC 5\nR1 A OUT 1k\nC1 OUT 0 1u\n.end\n", Exception),
    ]
    for cid, title, netlist, expected in cases:
        registry.case(cid, title, "failure-modes", netlist,
                      "noise" if cid == "FAIL-11" else ("dc" if cid != "FAIL-12" else "tran"),
                      checks=_raises(expected))


def _raises(expected: type | tuple):
    def check(result):
        text = "; ".join(str(item) for item in (result.errors or []))
        names = [t.__name__ for t in (expected if isinstance(expected, tuple) else (expected,))]
        matched = any(name in text for name in names)
        return [Check("refused with " + " | ".join(names), 1,
                      1 if (result.errors and matched) else 0,
                      0, mode="qualitative",
                      theory="an invalid netlist must not produce an answer; got: "
                             + (text[:150] or "a numeric result (WRONG)"))]
    return check

