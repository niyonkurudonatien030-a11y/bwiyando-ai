"""Framework-neutral request validation helper for an API route."""
from .models import ExecutionRequest, ExecutionLimits

def request_from_payload(payload: dict) -> ExecutionRequest:
    if not isinstance(payload, dict):
        raise ValueError("Request body must be an object")
    allowed = {"language", "source_code", "filename", "stdin", "limits"}
    unknown = set(payload) - allowed
    if unknown:
        raise ValueError(f"Unknown request fields: {sorted(unknown)}")
    raw_limits = payload.get("limits") or {}
    if not isinstance(raw_limits, dict):
        raise ValueError("limits must be an object")
    limit_keys = {"timeout_seconds", "memory_mb", "cpu_count", "process_limit", "output_limit_bytes"}
    if set(raw_limits) - limit_keys:
        raise ValueError("Unknown execution limit")
    limits = ExecutionLimits(**raw_limits)
    return ExecutionRequest(
        language=payload.get("language", ""),
        source_code=payload.get("source_code", ""),
        filename=payload.get("filename", "main"),
        stdin=payload.get("stdin", ""),
        limits=limits,
    )
