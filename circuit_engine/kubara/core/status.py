"""kubara.core.status -- the verification ladder required by the project charter.

Rule 11 of PROJECT GENESIS says every feature carries a status and that a
rendered waveform is not proof of a correct simulation.  That rule is only worth
anything if the *software* enforces it, so status is data, not prose:

    DESIGNED            an architectural decision exists, no code yet
    IMPLEMENTED         code runs, but nothing independently checks its numbers
    UNIT_TESTED         deterministic tests exercise the code paths
    INTEGRATION_TESTED  the module works through the real engine API
    NUMERICALLY_VALIDATED  results match hand-derived theory within a stated
                           tolerance, error measured (not eyeballed)
    HARDWARE_VALIDATED  compared with a physical measurement
    NOT_IMPLEMENTED     explicit; absence is recorded rather than hidden

``support_status()`` is what the API and the UI must query before advertising a
capability.  A feature cannot be presented as usable to an engineer unless it is
at least ``UNIT_TESTED``, and anything used for design decisions should be
``NUMERICALLY_VALIDATED``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum

__all__ = ["Level", "FeatureRecord", "StatusRegistry", "REGISTRY", "MINIMUM_ADVERTISED"]


class Level(IntEnum):
    """Ordered so that ``record.level >= Level.UNIT_TESTED`` is a real test."""

    NOT_IMPLEMENTED = 0
    DESIGNED = 1
    IMPLEMENTED = 2
    UNIT_TESTED = 3
    INTEGRATION_TESTED = 4
    NUMERICALLY_VALIDATED = 5
    HARDWARE_VALIDATED = 6

    def label(self) -> str:
        return self.name.replace("_", " ").title()


#: below this a feature must not be offered in the UI as if it worked
MINIMUM_ADVERTISED = Level.UNIT_TESTED


@dataclass
class FeatureRecord:
    feature: str
    level: Level
    evidence: str = ""                 # which test / reference proves it
    tolerance: str = ""                # e.g. "1e-9 relative on node voltages"
    caveats: list[str] = field(default_factory=list)
    owner_module: str = ""

    def advertisable(self) -> bool:
        return self.level >= MINIMUM_ADVERTISED


class StatusRegistry:
    """Feature -> verification record.  Populated across the code base and read
    by ``scripts/verification_report.py`` and ``GET /api/status``."""

    def __init__(self) -> None:
        self._records: dict[str, FeatureRecord] = {}

    def declare(self, feature: str, level: Level, *, evidence: str = "",
                tolerance: str = "", caveats: list[str] | None = None,
                owner_module: str = "") -> FeatureRecord:
        record = FeatureRecord(feature, level, evidence, tolerance, caveats or [], owner_module)
        self._records[feature] = record
        return record

    def raise_to(self, feature: str, level: Level, *, evidence: str = "") -> FeatureRecord:
        """Verification only moves forward; a report cannot silently downgrade."""
        record = self._records.get(feature)
        if record is None:
            return self.declare(feature, level, evidence=evidence)
        if level >= record.level:
            record.level = level
            if evidence:
                record.evidence = evidence
        return record

    def get(self, feature: str) -> FeatureRecord | None:
        return self._records.get(feature)

    def require(self, feature: str, minimum: Level) -> None:
        from .errors import VerificationError
        record = self._records.get(feature)
        if record is None or record.level < minimum:
            have = record.level.label() if record else "unrecorded"
            raise VerificationError(
                f"'{feature}' is {have}, but this operation requires {minimum.label()}"
            )

    def table(self) -> list[dict]:
        return [
            {
                "feature": name,
                "status": rec.level.name.lower(),
                "evidence": rec.evidence,
                "tolerance": rec.tolerance,
                "caveats": rec.caveats,
                "module": rec.owner_module,
            }
            for name, rec in sorted(self._records.items())
        ]


#: single shared instance for the process
REGISTRY = StatusRegistry()
