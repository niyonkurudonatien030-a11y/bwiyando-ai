"""Domain routing rules with safe fallback."""
from dataclasses import dataclass
from pie.intelligence.types import IntentResult
from pie.knowledge.taxonomy import DEPARTMENTS


@dataclass(frozen=True)
class Route:
    department_code: str
    department_name: str
    topic_hints: tuple[str, ...]
    confidence: float


class DomainRouter:
    def route(self, intent: IntentResult) -> Route:
        code = intent.department_code
        if code not in DEPARTMENTS:
            code = "software_engineering"
        return Route(code, DEPARTMENTS[code]["name"], intent.topic_hints, intent.confidence)
