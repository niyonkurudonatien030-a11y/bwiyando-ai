"""Engine 6 (part 1): read the real error, not a guess about it. Every diagnostic keeps the tool's
own words and the line the tool named, so a repair can be tied to evidence."""
import re

RULES = (
    ("missing-semicolon", r"""expected '[;,]'|missing ';' before|SyntaxError: expected ';'""", 0.9),
    ("unbalanced-parens", r"""expected '\)'|missing \) after argument list|expected '\]'|\bunbalanced""", 0.85),
    ("missing-brace", r"expected declaration or statement at end of input|Unexpected end of input|missing '\}'|expected '\}'", 0.8),
    ("implicit-declaration", r"implicit declaration of function ['‘](\w+)['’]", 0.95),
    ("undeclared-identifier", r"(['‘])(?!\d)\w+\1 is undeclared|undeclared \(first use|\berror: .*not declared in this scope", 0.9),
    ("undefined-reference", r"undefined reference to ['‘](\w+)['’]", 0.85),
    ("no-header", r"No such file or directory.*(?:\.h|\.hpp)", 0.9),
    ("no-main", r"undefined reference to ['‘]main['’]|no main function", 0.95),
    ("type-mismatch", r"(?:invalid conversion|cannot convert|no matching function|incompatible type)", 0.7),
    ("assign-to-const", r"assignment of read-only|read-only object", 0.8),
    ("py-syntax", r"SyntaxError:|invalid syntax|unexpected indent|unindent does not match|^IndentationError", 0.9),
    ("py-indent", r"IndentationError: unexpected indent|unindent does not match any outer indentation", 0.85),
    ("py-tab", r"TabError|tabulate", 0.9),
    ("py-name", r"NameError: name ['‘](\w+)['’] is not defined", 0.95),
    ("py-import", r"ModuleNotFoundError: No module named ['‘]([\w.]+)['’]", 0.95),
    ("py-indent-expected", r"expected ':'", 0.9),
    ("js-syntax", r"SyntaxError: (?:Unexpected|missing|Invalid|Unexpected token)", 0.85),
    ("js-reference", r"ReferenceError: (\w+) is not defined", 0.9),
    ("js-type", r"TypeError: .*is not a function|is not iterable", 0.8),
    ("sql-error", r"(?:SQLITE_ERROR|near \"\w+\": syntax error|no such table|no such column)", 0.9),
    ("timeout", r"time limit|timed out", 0.95),
    ("memory", r"out of memory|MemoryError|AddressSanitizer", 0.9),
)

# Which header really declares the C and C++ symbols people forget.
HEADER_OF = {
    "printf": "stdio.h", "scanf": "stdio.h", "puts": "stdio.h", "getchar": "stdio.h", "fgets": "stdio.h",
    "fopen": "stdio.h", "fclose": "stdio.h", "sprintf": "stdio.h", "sscanf": "stdio.h", "perror": "stdio.h",
    "malloc": "stdlib.h", "calloc": "stdlib.h", "free": "stdlib.h", "exit": "stdlib.h", "atoi": "stdlib.h",
    "strlen": "string.h", "strcmp": "string.h", "strcpy": "string.h", "strncpy": "string.h", "memset": "string.h",
    "sqrt": "math.h", "pow": "math.h", "fabs": "math.h", "floor": "math.h", "ceil": "math.h",
    "time": "time.h", "qsort": "stdlib.h", "abs": "stdlib.h",
}
PYTHON_MODULES = {"math": "import math", "statistics": "import statistics", "json": "import json", "csv": "import csv",
                  "os": "import os", "sys": "import sys", "re": "import re", "random": "import random",
                  "sqlite3": "import sqlite3", "datetime": "import datetime"}


for _name, _pattern, _confidence in RULES:      # a broken pattern must fail at import, not at a user's error
    re.compile(_pattern)


def _line(text, pattern, offset=0):
    m = re.search(pattern, text)
    return int(m.group(1)) + offset if m else None


def tidy(text):
    """gcc prints curly quotes; patterns are written with straight ones."""
    return (text or "").replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')


def diagnose(language, compiler_output="", runtime_stderr="", findings=()):
    """Diagnose from real tool output. Diagnostics are ordered: the first one is what to fix first."""
    text = tidy("\n".join(x for x in (compiler_output, runtime_stderr) if x))
    out = []
    if language in ("c", "cpp"):
        for m in re.finditer(r"^main\.\w+:(\d+):(\d+):\s*(fatal error|error|warning):\s*(.*)$", text, re.M):
            line, kind = int(m.group(1)), m.group(3)
            message = m.group(4).strip()
            rule = next((name for name, pattern, _ in RULES if re.search(pattern, message)), "unexplained")
            out.append({"language": language, "line": line, "column": int(m.group(2)), "severity": kind,
                        "kind": rule, "message": message[:300], "quote": m.group(0)[:300],
                        "confidence": next((c for n, _, c in RULES if n == rule), 0.4)})
        for m in re.finditer(r"undefined reference to ['‘](\w+)['’]", text):
            out.append({"language": language, "line": None, "column": None, "severity": "error",
                        "kind": "undefined-reference", "message": m.group(0)[:300], "quote": m.group(0),
                        "confidence": 0.85})
    elif language == "python":
        tail = [l for l in text.splitlines() if l.strip() and not l.startswith("  ")]
        last = tail[-1] if tail else ""
        line = None
        block = re.search(r'File "main\.py", line (\d+)', text)
        if block:
            line = int(block.group(1))
        rule = next((name for name, pattern, _ in RULES if re.search(pattern, last, re.M)), "unexplained")
        if last:
            out.append({"language": "python", "line": line, "column": None,
                        "severity": "error" if "Error" in last or "Exception" in last else "warning",
                        "kind": rule, "message": last[:300], "quote": text[-1200:], "confidence":
                        next((c for name, _, c in RULES if name == rule), 0.4)})
    if not out and text.strip():
        # tool output without a file:line prefix (a linker message, a bare exception, an SQL error)
        line = _line(text, r"main\.\w+:(\d+)") or _line(text, r"at .*main\.\w+:(\d+):")
        rule = next((name for name, pattern, _ in RULES if re.search(pattern, text)), "unexplained")
        first = next((l for l in text.splitlines() if re.search(r"(?i)(error|exception):?", l)), text.splitlines()[0])
        if first.strip():
            out.append({"language": language, "line": line, "column": None, "severity": "error", "kind": rule,
                        "message": first.strip()[:300], "quote": text[:1200],
                        "confidence": next((c for name, _, c in RULES if name == rule), 0.4)})
    for f in findings or ():
        if f.get("level") == "error" and isinstance(f.get("message"), str) and tidy(f["message"]):
            f = dict(f, message=tidy(f["message"]))
        if f.get("level") == "error" and f.get("message"):
            out.append({"language": language, "line": f.get("line"), "column": None, "severity": "error",
                        "kind": next((name for name, pattern, _ in RULES if re.search(pattern, f["message"])), "checker-error"),
                        "message": str(f["message"])[:300], "quote": str(f.get("hint") or ""),
                        "confidence": 0.6, "stage": f.get("stage", "syntax")})
    seen, unique = set(), []
    for d in out:
        mark = (d["kind"], d["line"], d["message"][:60])
        if mark not in seen:
            seen.add(mark)
            unique.append(d)
    unique.sort(key=lambda d: -d["confidence"])
    return unique


def symbol_missing(diagnostic):
    """The identifier a missing header would have provided, if that is what this is."""
    message = (diagnostic or {}).get("message", "")
    for name, header in HEADER_OF.items():
        if re.search(rf"\b{re.escape(name)}\b", message):
            return name, header
    return None, None


def module_missing(diagnostic):
    for name, statement in PYTHON_MODULES.items():
        if re.search(rf"\b{re.escape(name)}\b", (diagnostic or {}).get("message", "")):
            return name, statement
    return None, None


def explain(diagnostics):
    """Plain words for the person, taken from what the tool actually said."""
    out = []
    for d in diagnostics[:4]:
        where = f" line {d['line']}" if d.get("line") else ""
        out.append(f"{d['language']} reported a {d['kind']} on{where}: {d['message']}")
    return out
