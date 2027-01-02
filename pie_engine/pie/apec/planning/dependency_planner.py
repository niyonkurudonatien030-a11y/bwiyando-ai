"""Engine: dependencies. Which files the project holds, which headers or imports the code needs,
which tools the validator must find, and how the program is actually run."""
import shutil

TOOLS = {"c": ("gcc", "gcc -std=gnu11 -O0 main.c -o main -lm && ./main"),
         "cpp": ("g++", "g++ -std=gnu++20 -O0 main.cpp -o main && ./main"),
         "python": ("python3", "python3 main.py"),
         "javascript": ("node", "node main.js"),
         "sql": (None, "sqlite3 an empty database"),
         "html": (None, "open index.html in a browser"),
         "css": (None, "linked from index.html")}

EXTENSION = {"c": ".c", "cpp": ".cpp", "python": ".py", "javascript": ".js", "sql": ".sql",
             "html": ".html", "css": ".css"}

# an operation that appears in the plan makes these headers/imports necessary
NEEDS = {
    "c": {"printf": "stdio.h", "scanf": "stdio.h", "strlen": "string.h", "strcmp": "string.h", "strcpy": "string.h",
          "malloc": "stdlib.h", "free": "stdlib.h", "sqrt": "math.h", "pow": "math.h", "floor": "math.h",
          "atoi": "stdlib.h", "exit": "stdlib.h", "sprintf": "stdio.h", "fgets": "stdio.h", "fopen": "stdio.h"},
    "cpp": {"printf": "cstdio", "cout": "iostream", "cin": "iostream", "sqrt": "cmath", "pow": "cmath",
            "vector": "vector", "string": "string", "sort": "algorithm", "push_back": "vector"},
    "python": {"math": "import math", "statistics": "import statistics", "json": "import json", "csv": "import csv",
               "sqlite3": "import sqlite3", "os": "import os"},
    "javascript": {"readFileSync": 'const fs = require("fs");', "Math": ""},
}


def project_files(ir):
    """The files a solution really holds. Web pages are more than one file; the rest is one."""
    if ir.family == "web_page":
        return ["index.html", "style.css", "app.js"]
    if ir.family == "file_records":
        return ["main" + EXTENSION[ir.language], str(ir.value("file_name", "data.txt"))]
    return ["main" + EXTENSION.get(ir.language, ".txt")]


def imports_for(ir, source=""):
    """Headers/imports the written code actually uses, so they can be checked and added back."""
    wanted, table = [], NEEDS.get(ir.language, {})
    for symbol, header in table.items():
        if source and symbol in source and header and header not in source:
            wanted.append(header)
    if not source:
        for op in ir.operations:
            if op in ("collect_input", "report_results") and ir.language in ("c", "cpp"):
                wanted.append("stdio.h" if ir.language == "c" else "iostream")
            if op in ("sieve", "compute_matrix") and ir.language == "c":
                wanted.append("stdio.h")
    seen, out = set(), []
    for h in wanted:
        if h not in seen:
            seen.add(h)
            out.append(h)
    return out


def toolchain(ir):
    """What must be installed for the validator to really compile and run this."""
    binary, command = TOOLS.get(ir.language, (None, None))
    return {"binary": binary, "present": bool(binary) and bool(shutil.which(binary)),
            "command": command, "extension": EXTENSION.get(ir.language, ".txt"),
            "needs_math_lib": ir.language in ("c", "cpp") and any(o in ir.operations for o in ("sieve", "compute_matrix", "convert_base"))}


def dependencies(ir, source=""):
    return {"files": project_files(ir), "imports": imports_for(ir, source), "toolchain": toolchain(ir),
            "warnings": warnings(ir, source)}


def warnings(ir, source):
    out = []
    if ir.language in ("c", "cpp") and "math.h" in imports_for(ir, source):
        out.append("Compile C math code with -lm.")
    if ir.language == "c" and any(len(line) > 100 for line in (source or "").splitlines()):
        out.append("Some lines are longer than 100 characters.")
    if ir.family == "database_crud" and ir.language != "sql":
        out.append("SQL statements were written for SQLite; PostgreSQL can differ.")
    return out
