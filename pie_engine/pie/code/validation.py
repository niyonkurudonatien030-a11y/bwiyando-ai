"""Explicit syntax-check adapters. No source is run as a program."""
import ast
import shutil
import subprocess
import tempfile
from pathlib import Path

COMMANDS = {
    "c": ("gcc", ["-fsyntax-only"]),
    "cpp": ("g++", ["-fsyntax-only"]),
    "javascript": ("node", ["--check"]),
    "bash": ("bash", ["-n"]),
}

def syntax_check(source: str, language: str, *, timeout_seconds: int = 5) -> dict:
    if not source.strip():
        raise ValueError("source must not be empty")
    if not 1 <= timeout_seconds <= 15:
        raise ValueError("timeout_seconds must be between 1 and 15")
    if language == "python":
        try:
            ast.parse(source)
            return {"status": "passed", "method": "python-ast", "message": "Syntax parsed; not executed."}
        except SyntaxError as exc:
            return {"status": "failed", "method": "python-ast",
                    "message": f"{exc.msg} (line {exc.lineno})"}
    if language not in COMMANDS:
        return {"status": "unsupported", "method": None, "message": "No syntax checker configured."}
    executable, flags = COMMANDS[language]
    binary = shutil.which(executable)
    if not binary:
        return {"status": "unavailable", "method": executable, "message": f"{executable} is not installed."}
    suffix = {"c": ".c", "cpp": ".cpp", "javascript": ".js", "bash": ".sh"}[language]
    with tempfile.TemporaryDirectory(prefix="pie-check-") as tmp:
        path = Path(tmp) / ("source" + suffix)
        path.write_text(source, encoding="utf-8")
        try:
            proc = subprocess.run([binary, *flags, str(path)], capture_output=True, text=True,
                                  timeout=timeout_seconds, check=False, cwd=tmp,
                                  env={"PATH": str(Path(binary).parent), "LANG": "C"})
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "method": executable, "message": "Syntax checker timed out."}
        output = (proc.stdout + "\n" + proc.stderr).strip()[:8000]
        return {"status": "passed" if proc.returncode == 0 else "failed",
                "method": executable, "message": output or "No diagnostics."}
