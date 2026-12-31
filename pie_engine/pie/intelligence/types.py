"""Shared immutable types for the intelligence pipeline."""
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class IntentResult:
    task: str
    department_code: str
    topic_hints: tuple[str, ...]
    difficulty: str
    language: str
    confidence: float
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class RetrievedItem:
    document_id: str
    chunk_id: str
    title: str
    text: str
    language: str
    score: float
    content_hash: str
    verification_status: str = "unreviewed"
    source_title: str | None = None
    source_url: str | None = None
    licence: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ContextSource:
    document_id: str
    chunk_id: str
    title: str
    content_hash: str
    verification_status: str
    source_title: str | None
    source_url: str | None
    licence: str | None


@dataclass(frozen=True)
class BuiltContext:
    text: str
    sources: tuple[ContextSource, ...]
    approximate_tokens: int
    truncated: bool
