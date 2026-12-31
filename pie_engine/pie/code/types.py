from dataclasses import dataclass, field
from typing import Any

@dataclass(frozen=True)
class CodeRequest:
    task: str
    language: str | None = None
    code: str | None = None
    prompt: str = ""
    context: str | None = None
    constraints: tuple[str, ...] = ()

@dataclass(frozen=True)
class CodeArtifact:
    language: str
    code: str
    task: str
    status: str = "generated"
    warnings: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class Diagnostic:
    code: str
    severity: str
    message: str
    line: int | None = None
    suggestion: str | None = None

@dataclass(frozen=True)
class AnalysisReport:
    language: str
    syntax_status: str
    diagnostics: tuple[Diagnostic, ...]
    summary: str
