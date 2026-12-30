"""kubara.digital.signal -- four-state logic and timing primitives.

Why four states and not two
---------------------------
``0``/``1`` cannot describe what a real gate network does before the first clock edge:
an uninitialised node, a wire driven from both ends, or a high-impedance bus holder.  A
simulator that calls those ``0`` will happily simulate a bus contention that burns a
chip.  Kubara uses the standard four values:

``0`` driven low, ``1`` driven high, ``Z`` undriven (high impedance), ``X`` conflicting
or unknown.  Resolving ``Z``/``X`` through gates follows the published 74-series truth
tables: an OR gate with a ``1`` input outputs ``1`` regardless of the other input,
because that is what the transistor network does.

Delay model
-----------
Every gate carries rise/fall/turn-off delays in seconds.  ``rise`` applies on a
``0 -> 1`` transition, ``fall`` on ``1 -> 0``, and ``disable`` when an output goes to
``Z`` (three-state enable removal).  Zero delay is legal -- it makes the delta-cycle
path the same one used by the unit tests for combinational logic.
"""
from __future__ import annotations

from enum import IntEnum

__all__ = ["Logic", "Delay", "resolve_wire", "STRENGTHS"]


class Logic(IntEnum):
    """Four-state logic value.  Ordering is arbitrary; do not compare with ``<``."""

    ZERO = 0
    ONE = 1
    Z = 2
    X = 3

    @staticmethod
    def parse(text: str) -> "Logic":
        return {"0": Logic.ZERO, "1": Logic.ONE, "z": Logic.Z, "Z": Logic.Z,
                "x": Logic.X, "X": Logic.X, "?": Logic.X}[text]

    def __str__(self) -> str:  # pragma: no cover - display helper
        return "01ZX"[int(self)]


class Delay:
    """Rise / fall / turn-off propagation delays in seconds."""

    __slots__ = ("rise", "fall", "disable")

    def __init__(self, rise: float = 0.0, fall: float = 0.0, disable: float = 0.0):
        self.rise = max(0.0, rise)
        self.fall = max(0.0, fall)
        self.disable = max(0.0, disable)

    def for_transition(self, before: Logic, after: Logic) -> float:
        if after is Logic.ONE and before is not Logic.ONE:
            return self.rise
        if after is Logic.ZERO and before is not Logic.ZERO:
            return self.fall
        if after is Logic.Z:
            return self.disable
        return max(self.rise, self.fall)

    def scaled(self, factor: float) -> "Delay":
        return Delay(self.rise * factor, self.fall * factor, self.disable * factor)

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"Delay(rise={self.rise}, fall={self.fall}, disable={self.disable})"


#: drive strength ordering used when several drivers share a wire
STRENGTHS = ("highz", "weak", "drive", "strong")


def resolve_wire(values) -> Logic:
    """Combine every driver connected to a node.

    Rules: two or more *conflicting* strong drivers make ``X`` (contention, exactly the
    condition a designer needs to see); a single non-Z driver wins; all-Z is floating.
    """
    driven = [v for v in values if v is not Logic.Z]
    if not driven:
        return Logic.Z
    distinct = set(driven)
    if len(distinct) == 1:
        return next(iter(distinct))
    if Logic.X in distinct:
        return Logic.X
    return Logic.X
