"""Language identification and capability registry."""
import re
from dataclasses import dataclass

@dataclass(frozen=True)
class LanguageProfile:
    name: str
    extensions: tuple[str, ...]
    syntax_check: str
    capabilities: tuple[str, ...]

PROFILES = {
    "python": LanguageProfile("python", (".py",), "ast", ("syntax", "static-analysis", "tests")),
    "javascript": LanguageProfile("javascript", (".js", ".mjs", ".cjs"), "node", ("syntax-if-node-installed",)),
    "typescript": LanguageProfile("typescript", (".ts", ".tsx"), "tsc", ("syntax-if-typescript-installed",)),
    "c": LanguageProfile("c", (".c", ".h"), "gcc", ("syntax-if-compiler-installed",)),
    "cpp": LanguageProfile("cpp", (".cc", ".cpp", ".cxx", ".hpp"), "g++", ("syntax-if-compiler-installed",)),
    "java": LanguageProfile("java", (".java",), "javac", ("syntax-if-jdk-installed",)),
    "sql": LanguageProfile("sql", (".sql",), "not-configured", ("heuristic-review",)),
    "html": LanguageProfile("html", (".html", ".htm"), "not-configured", ("heuristic-review",)),
    "css": LanguageProfile("css", (".css",), "not-configured", ("heuristic-review",)),
    "bash": LanguageProfile("bash", (".sh",), "bash-n", ("syntax-if-bash-installed",)),
    "rust": LanguageProfile("rust", (".rs",), "rustc", ("syntax-if-rust-installed",)),
    "go": LanguageProfile("go", (".go",), "gofmt", ("syntax-if-go-installed",)),
}

def detect_language(code: str, filename: str | None = None) -> str:
    if filename:
        lower = filename.lower()
        for name, profile in PROFILES.items():
            if any(lower.endswith(ext) for ext in profile.extensions):
                return name
    stripped = code.lstrip()
    if stripped.startswith("<?php"): return "php"
    if re.search(r"^\s*#include\s*[<\"]", code, re.M): return "cpp" if "std::" in code or "cout" in code else "c"
    if re.search(r"^\s*import\s+.*;\s*$", code, re.M) and "public class" in code: return "java"
    if "def " in code and ("print(" in code or "import " in code or ":" in code): return "python"
    if "function " in code or "console.log" in code or "const " in code: return "javascript"
    if "<html" in code.lower() or "<!doctype html" in code.lower(): return "html"
    if re.search(r"\bSELECT\b.+\bFROM\b", code, re.I | re.S): return "sql"
    if "fn main()" in code: return "rust"
    if "package main" in code: return "go"
    return "unknown"
