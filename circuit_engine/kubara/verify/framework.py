"""kubara.verify.framework -- the machinery behind "no pretending" (charter rule 11).

Every case in :mod:`kubara.verify.cases` produces :class:`Check` objects that compare

* an **expected** value derived from circuit theory *inside the case file*, by a path
  that does not call the solver (closed form, Cramer's rule, bisection, or an
  independent numerical integration), against
* an **actual** value produced by the Kubara engine.

A check records its tolerance, the measured error, and the theory statement it was
judged by, so the report is auditable rather than a green tick.

Failure cases are checks too
----------------------------
``expect="raise"`` asserts that the engine *refuses* to produce an answer for an
ungrounded, floating or singular circuit.  That is as important as numerical accuracy:
a simulator that returns numbers for a meaningless netlist is worse than one that stops.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

__all__ = ["Check", "Case", "CaseResult", "Registry", "registry", "fmt"]


@dataclass
class Check:
    """One measured quantity against one independently derived expectation."""

    label: str
    expected: float
    actual: float
    tolerance: float = 1e-9
    mode: str = "rel"                      # "rel" | "abs" | "raise" | "qualitative"
    theory: str = ""                       # where the expected value came from
    raised: type[BaseException] | None = None

    @property
    def error(self) -> float:
        if self.mode == "raise":
            return 0.0 if self.raised else float("inf")
        if self.mode == "qualitative":
            # a qualitative check is a boolean claim; there is no magnitude to report, and
            # inventing one (or crashing the report) would be worse than stating "not applicable"
            return 0.0 if self.actual else 1.0
        if not isinstance(self.expected, (int, float)) or not isinstance(self.actual, (int, float)):
            return 0.0 if self.actual == self.expected else 1.0
        if self.mode == "abs":
            return abs(self.actual - self.expected)
        if self.expected == 0:
            return abs(self.actual - self.expected)
        return abs(self.actual - self.expected) / abs(self.expected)

    @property
    def passed(self) -> bool:
        if self.mode == "raise":
            return self.raised is not None
        if self.mode == "qualitative":
            return bool(self.actual)
        if not math.isfinite(self.actual):
            return False
        return self.error <= self.tolerance

    @property
    def status(self) -> str:
        return "PASS" if self.passed else "FAIL"

    def to_json(self) -> dict:
        return {"label": self.label, "expected": self.expected, "actual": self.actual,
                "tolerance": self.tolerance, "mode": self.mode, "error": self.error,
                "status": self.status, "theory": self.theory,
                "raised": type(self.raised).__name__ if self.raised else None}


@dataclass
class Case:
    """A reference circuit, the analysis to run, and the checks to apply."""

    id: str
    title: str
    category: str
    netlist: str
    analysis: str
    settings: dict = field(default_factory=dict)
    checks: Callable | None = None          # (EngineResult) -> list[Check]
    notes: str = ""
    #: M2 reference families that compute their own evidence (multi-run sweeps, module-level
    #: identities) supply a callable here instead of a netlist; the harness runs it with no
    #: argument and records every Check it returns.
    engine_checks: Callable | None = None


@dataclass
class CaseResult:
    case: Case
    checks: list[Check]
    engine_ok: bool
    runtime_ms: float
    verification: dict = field(default_factory=dict)
    error: str = ""

    @property
    def passed(self) -> bool:
        return self.engine_ok and bool(self.checks) and all(c.passed for c in self.checks)

    @property
    def worst(self) -> float:
        values = [c.error for c in self.checks if math.isfinite(c.error)]
        return max(values, default=0.0)

    def to_json(self) -> dict:
        return {"id": self.case.id, "title": self.case.title, "category": self.case.category,
                "passed": self.passed, "engine_ok": self.engine_ok, "checks": [c.to_json() for c in self.checks],
                "worst_error": self.worst, "runtime_ms": self.runtime_ms,
                "verification": self.verification, "error": self.error}


class Registry:
    def __init__(self) -> None:
        self.cases: list[Case] = []

    def reset(self) -> None:
        """Clear registrations so repeated report runs do not duplicate cases."""
        self.cases.clear()

    def add(self, case: Case) -> Case:
        self.cases.append(case)
        return case

    def case(self, cid: str, title: str, category: str, netlist: str, analysis: str,
             *, settings: dict | None = None, checks: Callable | None = None,
             notes: str = "", engine_checks: Callable | None = None) -> Case:
        return self.add(Case(cid, title, category, netlist, analysis, settings or {}, checks,
                             notes, engine_checks))

    def direct(self, cid: str, title: str, category: str, engine_checks: Callable,
               *, notes: str = "") -> Case:
        """Register an engine-free reference family (charge identities, thermal maths, kernels)."""
        return self.add(Case(cid, title, category, "", "n/a", {}, None, notes, engine_checks))

    def grouped(self) -> dict[str, list[Case]]:
        out: dict[str, list[Case]] = {}
        for case in self.cases:
            out.setdefault(case.category, []).append(case)
        return out


registry = Registry()


def fmt(value: float) -> str:
    """Human-readable engineering notation for the report."""
    if value is None:
        return "-"
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return str(value)
    if value == 0:
        return "0"
    magnitude = abs(value)
    for cutoff, suffix in ((1e9, "G"), (1e6, "M"), (1e3, "k"), (1.0, ""), (1e-3, "m"),
                           (1e-6, "u"), (1e-9, "n"), (1e-12, "p"), (1e-15, "f")):
        if magnitude >= cutoff:
            return f"{value / cutoff:.6g}{suffix}"
    return f"{value:.3g}"
