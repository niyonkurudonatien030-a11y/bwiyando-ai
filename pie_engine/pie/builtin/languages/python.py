"""Python adapter."""
from pie.builtin import analyze
from pie.builtin.languages.base import LanguageAdapter


class PythonAdapter(LanguageAdapter):
    name, key, extension, runner = "Python", "python", ".py", "python"
    topics = ("variables", "conditions", "loops", "functions", "collections", "classes", "exceptions", "files", "regex", "algorithms", "database", "testing")

    def analyse(self, code):
        return analyze.python_findings(code)

    def tests(self, code):
        import ast
        try:
            names = [n for n in ast.parse(code).body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")]
        except (SyntaxError, ValueError, RecursionError):
            return {"kind": "none", "cases": ["Fix the syntax first."]}
        lines = ["import pytest", "from main import " + ", ".join(n.name for n in names), ""] if names else []
        for n in names:
            args = ", ".join("..." for _ in n.args.args)
            lines += [f"def test_{n.name}():", f"    pytest.skip(\"fill in real inputs and the expected result\")",
                      f"    assert {n.name}({args}) == ...", ""]
        return {"kind": "pytest skeleton (not run)", "code": "\n".join(lines)} if names else super().tests(code)
