"""Safe, non-executing Python AST checks and lightweight cross-language heuristics."""
import ast
from pie.code.types import AnalysisReport, Diagnostic

def analyse_python(source: str) -> AnalysisReport:
    diagnostics = []
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        diagnostics.append(Diagnostic("python-syntax", "error", exc.msg, exc.lineno,
                                      "Correct the reported syntax location and parse again."))
        return AnalysisReport("python", "failed", tuple(diagnostics), "Python syntax is invalid.")
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "eval":
                diagnostics.append(Diagnostic("dynamic-eval", "warning",
                    "eval() executes dynamically supplied expressions.", getattr(node, "lineno", None),
                    "Prefer explicit parsing or a constrained expression evaluator."))
            elif node.func.id == "exec":
                diagnostics.append(Diagnostic("dynamic-exec", "warning",
                    "exec() dynamically executes source code.", getattr(node, "lineno", None),
                    "Avoid executing untrusted strings; use a proper isolated sandbox if required."))
            elif node.func.id == "input":
                diagnostics.append(Diagnostic("interactive-input", "info",
                    "Program waits for interactive input.", getattr(node, "lineno", None)))
    return AnalysisReport("python", "passed", tuple(diagnostics),
                          "Python source parsed successfully; this is not proof of correctness or security.")

def analyse_source(source: str, language: str) -> AnalysisReport:
    if language == "python":
        return analyse_python(source)
    if not source.strip():
        raise ValueError("source must not be empty")
    diagnostics = []
    if language in {"javascript", "typescript"} and "eval(" in source:
        diagnostics.append(Diagnostic("dynamic-eval", "warning",
            "Dynamic eval() can execute attacker-controlled code.", suggestion="Avoid eval; use explicit parsing."))
    return AnalysisReport(language, "not_checked", tuple(diagnostics),
                          "No language parser configured; only limited heuristic checks were performed.")
