"""Normalised diagnostic classification."""
import re
from pie.code.types import Diagnostic

RULES = [
    ("name-error", r"NameError|undefined variable|not defined", "Check spelling, scope and declaration order."),
    ("type-error", r"TypeError|type mismatch|incompatible type", "Check operand types and conversions."),
    ("syntax-error", r"SyntaxError|syntax error|expected.*;", "Inspect punctuation, delimiters and language grammar."),
    ("index-error", r"IndexError|out of range|index.*bounds", "Check valid index range and collection length."),
    ("memory-error", r"MemoryError|out of memory|segmentation fault", "Inspect allocation, lifetime, bounds and memory ownership."),
    ("import-error", r"ImportError|ModuleNotFoundError|cannot find module", "Check dependency installation and import path."),
    ("permission-error", r"PermissionError|permission denied|access denied", "Check file permissions and least-privilege access."),
    ("timeout", r"Timeout|timed out|time limit", "Inspect blocking operations and algorithmic complexity."),
]

def classify_error(message: str) -> Diagnostic:
    for code, pattern, suggestion in RULES:
        if re.search(pattern, message, re.I):
            return Diagnostic(code, "error", message[:2000], suggestion=suggestion)
    return Diagnostic("unknown-error", "warning", message[:2000],
                      suggestion="Collect the complete traceback, environment and minimal reproduction.")
