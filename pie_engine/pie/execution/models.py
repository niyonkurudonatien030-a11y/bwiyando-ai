from dataclasses import dataclass, field
from typing import Optional

@dataclass(frozen=True)
class ExecutionLimits:
    timeout_seconds: int = 5
    memory_mb: int = 128
    cpu_count: float = 0.5
    process_limit: int = 32
    output_limit_bytes: int = 16_384

    def __post_init__(self):
        if not 1 <= self.timeout_seconds <= 60:
            raise ValueError("timeout_seconds must be between 1 and 60")
        if not 32 <= self.memory_mb <= 2048:
            raise ValueError("memory_mb must be between 32 and 2048")
        if not 0.1 <= self.cpu_count <= 4:
            raise ValueError("cpu_count must be between 0.1 and 4")
        if not 1 <= self.process_limit <= 256:
            raise ValueError("process_limit must be between 1 and 256")
        if not 256 <= self.output_limit_bytes <= 1_000_000:
            raise ValueError("output_limit_bytes must be between 256 and 1000000")

@dataclass(frozen=True)
class ExecutionRequest:
    language: str
    source_code: str
    filename: str = "main"
    stdin: str = ""
    limits: ExecutionLimits = field(default_factory=ExecutionLimits)

    def __post_init__(self):
        if not self.language or len(self.language) > 32:
            raise ValueError("A supported language is required")
        if not isinstance(self.source_code, str) or not self.source_code.strip():
            raise ValueError("source_code must be a non-empty string")
        if len(self.source_code.encode("utf-8")) > 256_000:
            raise ValueError("Source code exceeds 256 KB")
        if len(self.stdin.encode("utf-8")) > 16_384:
            raise ValueError("stdin exceeds 16 KB")
        if "/" in self.filename or "\\" in self.filename or ".." in self.filename:
            raise ValueError("filename must be a simple file name")

@dataclass(frozen=True)
class ExecutionResult:
    status: str
    stdout: str = ""
    stderr: str = ""
    exit_code: Optional[int] = None
    duration_ms: int = 0
    timed_out: bool = False
    output_truncated: bool = False
    error: Optional[str] = None
    metadata: dict = field(default_factory=dict)
