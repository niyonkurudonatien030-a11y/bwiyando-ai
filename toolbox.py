"""What Bwiyando AI knows about itself: manuals, theory, its own source code and the problems it met.

Manuals and theory are read from knowledge/ and the code from the files as deployed, each time they are
asked for, so a new tool or a new .md file is known without changing this module. Source code and the
problem list are for the owner only."""
import math
import os
import re

import db
import hub

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = (".py", ".js", ".html", ".css", ".md", ".yaml", ".yml", ".json", ".txt")
SKIP = {"__pycache__", "node_modules", "instance", "data", "ingoma_data", "training", "fonts", ".git", "vendor", "verification"}
SECRET = re.compile(r"(?i)^(\.env|.*\.(keystore|pem|key|db|sqlite3?)|.*(secret|password|signing|credential).*)$")
TOKEN = re.compile(r"(AIza[0-9A-Za-z_\-]{20,}|sk-[0-9A-Za-z_\-]{20,}|gh[pousr]_[0-9A-Za-z]{20,}|tvly-[0-9A-Za-z_\-]{16,}|postgres(?:ql)?://[^\s\"']+:[^\s\"']+@[^\s\"']+)")


def source_files():
    out = []
    for folder, dirs, files in os.walk(HERE):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith("."))
        for f in sorted(files):
            path = os.path.join(folder, f)
            if f.endswith(CODE) and not SECRET.match(f) and not os.path.islink(path) and os.path.getsize(path) < 600_000:
                out.append(os.path.relpath(path, HERE).replace(os.sep, "/"))
    return out


def _sections():
    for folder in ("knowledge/manuals", "knowledge/theory"):
        root = os.path.join(HERE, folder)
        for f in sorted(os.listdir(root)) if os.path.isdir(root) else []:
            if f.endswith(".md") and f != "README.md":
                with open(os.path.join(root, f), encoding="utf-8") as h:
                    for part in re.split(r"(?m)^(?=#{1,2} )", h.read()):
                        if part.strip():
                            yield f[:-3], part.strip()


def _words(text):
    return re.findall(r"[a-z0-9]{2,}", text.lower())


def study(query, limit=4):
    """The manual and theory sections that best fit the question."""
    want, pages = set(_words(query)), list(_sections())
    if not want or not pages:
        return ""
    bags = [_words(name + " " + text) for name, text in pages]
    rare = {w: math.log(1 + len(pages) / (1 + sum(w in b for b in bags))) for w in want}
    scored = sorted(((sum(rare[w] * min(b.count(w), 3) for w in want) / math.sqrt(30 + len(b)), i) for i, b in enumerate(bags)), reverse=True)
    return "\n\n".join(f"[{pages[i][0]}]\n{pages[i][1]}" for s, i in scored[:limit] if s > 0)[:9000]


def manual(tool):
    tool = re.sub(r"[^a-z0-9]", "", str(tool).lower())
    entry = next((c for c in hub.CATALOG if c["id"] == tool), None)
    if not entry:
        return "The tools are: " + "; ".join(f"{c['id']} = {c['name']}" for c in hub.CATALOG)
    text = f"{entry['name']}: {entry['about']}"
    path = os.path.join(HERE, "knowledge", "manuals", tool + ".md")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            text += "\n\n" + f.read()
    seen = problems(tool)
    if seen:
        text += "\n\nRecent failures of this tool:\n" + "\n".join(f"- {p}" for p in seen)
    return text[:10000]


def read_code(path="", search="", offset=0):
    files = source_files()
    if search:
        hits, needle = [], str(search).lower()
        for name in files:
            with open(os.path.join(HERE, name), encoding="utf-8", errors="replace") as f:
                for i, line in enumerate(f, 1):
                    if needle in line.lower():
                        hits.append(f"{name}:{i}: {line.strip()[:160]}")
                        if len(hits) >= 60:
                            return TOKEN.sub("[hidden]", "\n".join(hits))
        return TOKEN.sub("[hidden]", "\n".join(hits)) or "Not found."
    if not path:
        return "Files:\n" + "\n".join(files)[:14000]
    if path not in files:
        raise ValueError("No such source file. Search for a word instead.")
    with open(os.path.join(HERE, path), encoding="utf-8", errors="replace") as f:
        text = TOKEN.sub("[hidden]", f.read())
    k = max(0, int(offset or 0))
    return text[k:k + 14000] + (f"\n[More follows. Continue with offset {k + 14000}.]" if k + 14000 < len(text) else "")


def note_problem(tool, message):
    """Keep the last failures, so the owner can ask what went wrong."""
    try:
        message = TOKEN.sub("[hidden]", " ".join(str(message).split()))[:300]
        db.run("INSERT INTO problems (id, tool, message, created) VALUES (?,?,?,?)", db.new_id(), str(tool)[:40], message, db.now())
        db.run("DELETE FROM problems WHERE created < ?", db.now() - 30 * 86400)
    except Exception:
        pass


def problems(tool=""):
    # Messages can repeat what a person typed, so only the owner is shown them.
    from flask import has_request_context, session
    if not (has_request_context() and session.get("admin")):
        return []
    rows = db.rows("SELECT tool, message FROM problems ORDER BY created DESC")
    return [f"{r['tool']}: {r['message']}" for r in rows if not tool or tool in r["tool"]][:15]
