"""Debugging and static analysis. Four kinds of finding: error, suspected, style, security."""
import ast
import builtins
import re
import symtable

from pie.builtin.checks import finding
from pie.code.errors import classify_error

KNOWN_MODULES = ("math", "random", "os", "sys", "json", "re", "time", "datetime", "csv", "sqlite3", "statistics")


def python_findings(code):
    try:
        tree = ast.parse(code)
        table = symtable.symtable(code, "main.py", "exec")
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return []
    out = []
    module_names = {s.get_name() for s in table.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
    star = any(isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names) for n in ast.walk(tree))
    globals_set = {name for n in ast.walk(tree) if isinstance(n, ast.Global) for name in n.names}
    unknown, stack = {}, [table]
    while stack:
        t = stack.pop()
        stack += t.get_children()
        for s in t.get_symbols():
            name = s.get_name()
            top = t.get_type() == "module"
            unresolved = (top and s.is_referenced() and not (s.is_assigned() or s.is_imported() or s.is_namespace())) or \
                         (not top and s.is_global() and s.is_referenced())
            if unresolved and name not in module_names and name not in globals_set and not hasattr(builtins, name) \
                    and name not in ("__file__", "__name__", ".0", "__class__"):
                unknown[name] = None
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and n.id in unknown and unknown[n.id] is None:
            unknown[n.id] = n.lineno
    for name, line in unknown.items():
        if star:
            break
        if name in KNOWN_MODULES:
            out.append(finding("error", f"'{name}' is used but never imported.", line, f"Add: import {name}"))
        else:
            out.append(finding("error", f"'{name}' is not defined anywhere.", line, "Check the spelling, or give it a value first."))
    for n in ast.walk(tree):
        line = getattr(n, "lineno", None)
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Div, ast.Mod, ast.FloorDiv)):
            if isinstance(n.right, ast.Constant) and n.right.value == 0:
                out.append(finding("error", "Division by zero.", line))
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
            kinds = {type(x.value) for x in (n.left, n.right) if isinstance(x, ast.Constant)}
            if str in kinds and kinds & {int, float}:
                out.append(finding("error", "Text and a number cannot be added.", line, "Use str(number) or an f-string."))
        if isinstance(n, ast.ExceptHandler) and n.type is None:
            out.append(finding("style", "A bare except hides every error.", line, "Name the exception you expect."))
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if any(isinstance(d, (ast.List, ast.Dict, ast.Set)) for d in n.args.defaults):
                out.append(finding("suspected", f"'{n.name}' uses a list or dict as a default; it is shared between calls.", line,
                                   "Use None and create it inside."))
            branches = 1 + sum(isinstance(x, (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.BoolOp)) for x in ast.walk(n))
            if branches > 10:
                out.append(finding("style", f"'{n.name}' is complex (about {branches} paths).", line, "Split it into smaller functions."))
        if isinstance(n, ast.Compare) and any(isinstance(o, (ast.Is, ast.IsNot)) for o in n.ops) \
                and any(isinstance(c, ast.Constant) and isinstance(c.value, (int, str)) and not isinstance(c.value, bool) for c in n.comparators):
            out.append(finding("suspected", "'is' compares identity, not value.", line, "Use == or !=."))
        if isinstance(n, ast.Call):
            f = ast.unparse(n.func)
            if f in ("eval", "exec"):
                out.append(finding("security", f"{f}() runs text as code.", line, "Do not use it on anything a user typed."))
            if f == "os.system" or any(k.arg == "shell" and getattr(k.value, "value", False) is True for k in n.keywords):
                out.append(finding("security", "A shell command is built in code.", line, "Pass a list of arguments, without a shell."))
            if f.endswith(".execute") and n.args and isinstance(n.args[0], (ast.JoinedStr, ast.BinOp)):
                out.append(finding("security", "SQL is built by joining text (SQL injection).", line, "Use ? or %s parameters."))
    return out


def _blank(code):
    """Comments and the inside of strings removed, line numbers kept."""
    def repl(m):
        s = m.group()
        return ("\n" * s.count("\n")) if s.startswith("/") else s[0] + s[0]
    return re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', repl, code, flags=re.S)


RULES = {
    "c": (("security", r"\bgets\s*\(", "gets() overflows its buffer.", "Use fgets(buffer, sizeof buffer, stdin)."),
          ("security", r'\bscanf\s*\(\s*""\s*,', None, None),
          ("security", r"\b(strcpy|strcat|sprintf)\s*\(", "This does not check the destination size.", "Use snprintf."),
          ("suspected", r"\b(if|while)\s*\([^()=!<>]*[^=!<>]=[^=][^()]*\)", "'=' inside a condition assigns a value.", "Did you mean '=='?"),
          ("suspected", r"\bfor\s*\([^;]*;[^;]*;[^)]*\)\s*;", "A ';' right after for(...) makes the loop empty.", "Remove the ';'."),
          ("suspected", r"\bif\s*\([^)]*\)\s*;", "A ';' right after if(...) makes the condition do nothing.", "Remove the ';'.")),
    "javascript": (("security", r"\beval\s*\(", "eval() runs text as code.", "Use JSON.parse for data."),
                   ("security", r"\.innerHTML\s*\+?=", "innerHTML can run injected markup.", "Use textContent for text."),
                   ("style", r"\bvar\s+\w", "var has function scope.", "Use const or let."),
                   ("suspected", r"[^=!<>]==[^=]", "== converts types before comparing.", "Use ===.")),
}
RULES["cpp"] = RULES["c"]


def pattern_findings(code, language):
    out = []
    if language in ("c", "cpp", "javascript"):
        text = _blank(code)
        for level, pattern, message, hint in RULES[language]:
            if message is None:
                if re.search(r'\bscanf\s*\(\s*"[^"\n]*%s', code):
                    out.append(finding("security", 'scanf("%s") has no length limit.', None, 'Give a width, e.g. "%31s".'))
                continue
            for m in re.finditer(pattern, text):
                out.append(finding(level, message, text.count("\n", 0, m.start()) + 1, hint))
        if language in ("c", "cpp"):
            for m in re.finditer(r"\b(?:int|float|double|char|long)\s+(\w+)\s*\[\s*(\d+)\s*\]", text):
                name, size = m.group(1), int(m.group(2))
                for use in re.finditer(rf"\b{name}\s*\[\s*(\d+)\s*\]", text[m.end():]):
                    if int(use.group(1)) >= size:
                        line = text.count("\n", 0, m.end() + use.start()) + 1
                        out.append(finding("error", f"{name}[{use.group(1)}] is outside the array (last index is {size - 1}).", line))
                for loop in re.finditer(rf"(\w+)\s*<=\s*{size}\b", text):
                    if re.search(rf"\b{name}\s*\[\s*{loop.group(1)}\s*\]", text):
                        out.append(finding("suspected", f"'<= {size}' goes one past the end of {name}.",
                                           text.count("\n", 0, loop.start()) + 1, f"Use < {size}."))
            if re.search(r"\b(malloc|calloc|realloc)\s*\(", text) and not re.search(r"\bfree\s*\(", text):
                out.append(finding("suspected", "Memory is allocated but never freed.", None, "Call free()."))
    elif language == "sql":
        for m in re.finditer(r"\b(delete\s+from|update)\b[^;]*", code, re.I):
            if not re.search(r"\bwhere\b", m.group(), re.I):
                out.append(finding("suspected", "No WHERE: every row will be changed.", code.count("\n", 0, m.start()) + 1))
        if re.search(r"select\s+\*", code, re.I):
            out.append(finding("style", "SELECT * returns every column.", None, "Name the columns you need."))
    return out


def error_message_help(message):
    d = classify_error(message)
    return {"category": d.code, "suggestion": d.suggestion}
