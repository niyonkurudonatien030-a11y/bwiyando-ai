"""Parsers and compilers used to check code. Nothing here runs the user's program."""
import ast
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
from html.parser import HTMLParser

MAX_SOURCE = 100_000
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
OPTIONAL_END = {"p", "li", "td", "th", "tr", "thead", "tbody", "tfoot", "option", "dt", "dd", "html", "head", "body", "colgroup"}


def finding(level, message, line=None, hint=None):
    """level is one of: error (confirmed), suspected, style, security."""
    return {"level": level, "message": message, "line": line, "hint": hint}


def result(status, method, findings=()):
    return {"status": status, "method": method, "findings": list(findings)}


def unsafe_include(source):
    """A compiler reads any file that is #included, and quotes it in its errors. Allow only <library> headers."""
    if "??" in source and re.search(r"\?\?[=/'()!<>-]", source):
        return "trigraphs are not accepted"
    text = re.sub(r"\\[ \t\r]*\n", "", source.replace("\r\n", "\n").replace("\r", "\n"))
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    for line in text.split("\n"):
        m = re.match(r"\s*(?:#|%:)\s*(include|include_next|import|embed|line)\b(.*)", line)
        if m and not (m.group(1) == "include" and re.fullmatch(r"\s*<(?!/)(?!.*\.\.)[A-Za-z0-9_+./-]+>\s*(//.*)?", m.group(2))):
            return "only standard headers such as #include <stdio.h> are accepted for checking"
    if re.search(r"__has_include|__has_embed|\.incbin", text):
        return "this compiler feature is not accepted"
    return None


def _compile(source, binary, suffix, flags, folder):
    exe = shutil.which(binary)
    if not exe:
        return result("unavailable", binary, [finding("style", f"{binary} is not installed here, so the code was not compiled.")])
    path = os.path.join(folder, "main" + suffix)
    with open(path, "w", encoding="utf-8") as f:
        f.write(source)
    try:
        p = subprocess.run([exe, *flags, "main" + suffix], cwd=folder, capture_output=True, text=True, errors="replace", timeout=15,
                           env={"PATH": os.environ.get("PATH", ""), "LANG": "C", "TMPDIR": folder})
    except subprocess.TimeoutExpired:
        return result("timeout", binary)
    found = []
    for line in (p.stdout + p.stderr).splitlines():
        m = re.match(r"main\.\w+:(\d+):(?:\d+:)?\s*(fatal error|error|warning):\s*(.*)", line)
        if m:
            found.append(finding("suspected" if m.group(2) == "warning" else "error", m.group(3)[:300], int(m.group(1))))
    if binary == "node" and p.returncode:
        m = re.search(r"main\.js:(\d+)", p.stderr)
        msg = next((l for l in p.stderr.splitlines() if "Error" in l), "Syntax error")
        found.append(finding("error", msg[:300], int(m.group(1)) if m else None))
    return result("passed" if p.returncode == 0 else "failed", binary, found[:30])


def check_python(source):
    try:
        ast.parse(source)
        compile(source, "main.py", "exec")
    except SyntaxError as e:
        return result("failed", "python-parser", [finding("error", f"SyntaxError: {e.msg}", e.lineno)])
    except (ValueError, RecursionError, MemoryError):
        return result("failed", "python-parser", [finding("error", "The code is too deeply nested to read.")])
    return result("passed", "python-parser")


class _HTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.found, self.ids, self.seen = [], [], set(), set()
        self.labels = set()
        self.fields = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        line = self.getpos()[0]
        self.seen.add(tag)
        if "id" in a:
            if a["id"] in self.ids:
                self.found.append(finding("error", f"The id '{a['id']}' is used twice.", line))
            self.ids.add(a["id"])
        if tag == "img" and "alt" not in a:
            self.found.append(finding("style", "Image without alt text.", line, 'Add alt="what it shows".'))
        if tag == "label" and a.get("for"):
            self.labels.add(a["for"])
        if tag in ("input", "select", "textarea") and a.get("type") not in ("submit", "button", "hidden") \
                and "aria-label" not in a and not any(t == "label" for t, _ in self.stack):
            self.fields.append((a.get("id"), line))
        if tag not in VOID:
            self.stack.append((tag, line))

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        names = [t for t, _ in self.stack]
        if tag not in names:
            self.found.append(finding("error", f"</{tag}> closes a tag that was never opened.", self.getpos()[0]))
            return
        while self.stack:
            top, line = self.stack.pop()
            if top == tag:
                return
            if top not in OPTIONAL_END:
                self.found.append(finding("error", f"<{top}> is not closed.", line))


def check_html(source):
    p = _HTML()
    p.feed(source)
    p.close()
    p.found += [finding("error", f"<{t}> is not closed.", n) for t, n in p.stack if t not in OPTIONAL_END]
    p.found += [finding("style", "Form field without a label.", n) for i, n in p.fields if i not in p.labels]
    if "html" in p.seen and "title" not in p.seen:
        p.found.append(finding("style", "The page has no <title>."))
    bad = any(f["level"] == "error" for f in p.found)
    return result("failed" if bad else "passed", "html-structure-parser", p.found[:30])


def check_css(source):
    found, depth, line, i, start = [], 0, 1, 0, 0
    n = len(source)
    chunk = []
    while i < n:
        c = source[i]
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            if end < 0:
                found.append(finding("error", "A comment is never closed.", line))
                break
            line += source.count("\n", i, end)
            i = end + 2
            continue
        if c in "\"'":
            j = i + 1
            while j < n and source[j] != c and source[j] != "\n":
                j += 2 if source[j] == "\\" else 1
            if j >= n or source[j] != c:
                found.append(finding("error", "A text value is never closed.", line))
            chunk.append("s")
            i = j + 1
            continue
        if c in "{};":
            text = "".join(chunk).strip()
            if depth and c != "{" and text and ":" not in text and not text.startswith("@"):
                found.append(finding("error", f"'{text[:40]}' is not a property: value declaration.", line))
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth < 0:
                    found.append(finding("error", "Extra '}'.", line))
                    depth = 0
            chunk = []
        else:
            chunk.append(c)
            if c == "\n":
                line += 1
        i += 1
    if depth > 0:
        found.append(finding("error", "A '{' is never closed.", line))
    return result("failed" if found else "passed", "css-structure-parser", found[:30])


def _statements(source):
    buf = ""
    for ch in source:
        buf += ch
        if ch == ";" and sqlite3.complete_statement(buf):
            yield buf.strip()
            buf = ""
    if re.sub(r"--[^\n]*|/\*.*?\*/", "", buf, flags=re.S).strip():
        yield buf.strip()


def run_sql(source, rows=200):
    """Run SQL in an empty throw-away SQLite database in memory. Returns (check, printed_output)."""
    db = sqlite3.connect(":memory:", isolation_level=None)
    denied = {sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH, sqlite3.SQLITE_PRAGMA}
    db.set_authorizer(lambda action, *a: sqlite3.SQLITE_DENY if action in denied else sqlite3.SQLITE_OK)
    steps = [0]

    def tick():
        steps[0] += 1
        return steps[0] > 2000

    db.set_progress_handler(tick, 1000)
    if hasattr(db, "setlimit"):
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
    out = []
    try:
        for sql in _statements(source):
            cur = db.execute(sql)
            if cur.description:
                if out:
                    out.append("--")
                out.append("|".join(d[0] for d in cur.description))
                out += ["|".join("NULL" if v is None else str(v) for v in r) for r in cur.fetchmany(rows)]
    except (sqlite3.Error, sqlite3.Warning, MemoryError) as e:
        return result("failed", "sqlite-in-memory", [finding("error", str(e)[:300], hint="Checked with SQLite. PostgreSQL syntax can differ.")]), "\n".join(out)
    finally:
        db.close()
    return result("passed", "sqlite-in-memory"), "\n".join(out) + ("\n" if out else "")


def check(source, language):
    """Syntax validation only (SQL statements are executed in an empty in-memory database)."""
    if len(source) > MAX_SOURCE:
        return result("rejected", None, [finding("error", "The code is too long to check here.")])
    if language == "python":
        return check_python(source)
    if language == "html":
        return check_html(source)
    if language == "css":
        return check_css(source)
    if language == "sql":
        return run_sql(source)[0]
    if language in ("c", "cpp"):
        why = unsafe_include(source)
        if why:
            return result("rejected", None, [finding("security", "Not compiled: " + why + ".")])
    spec = {"c": ("gcc", ".c", ["-std=gnu11", "-fsyntax-only", "-Wall", "-Wextra"]),
            "cpp": ("g++", ".cpp", ["-std=gnu++20", "-fsyntax-only", "-Wall", "-Wextra"]),
            "javascript": ("node", ".js", ["--check"])}.get(language)
    if not spec:
        return result("unsupported", None)
    with tempfile.TemporaryDirectory(prefix="pie-check-") as folder:
        return _compile(source, spec[0], spec[1], spec[2], folder)
