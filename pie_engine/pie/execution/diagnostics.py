"""Small, deterministic developer-tool helpers; these do not execute source code."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Diagnostic:
    severity: str
    code: str
    message: str
    line: int | None = None
    column: int | None = None

def normalize_process_result(result) -> dict:
    return {
        "status": result.status,
        "exit_code": result.exit_code,
        "duration_ms": result.duration_ms,
        "timed_out": result.timed_out,
        "output_truncated": result.output_truncated,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "error": result.error,
    }
