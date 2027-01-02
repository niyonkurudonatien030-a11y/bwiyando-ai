"""Bwiyando PIE inside Bwiyando AI: programming help that needs no model key (engine in pie_engine/).
Programs are never run on this server; the assistant's own Python runs in the visitor's browser."""
import hashlib
import json
import os
import re
import sys
import threading

from flask import Blueprint, Response, request

import db

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "pie_engine"))
from pie.builtin import learning, natural  # noqa: E402
from pie.service import Service  # noqa: E402

bp = Blueprint("pie", __name__)
G = {}
API = "/apps/pie/api/v1/"
_lock = threading.Lock()
_service = None


class Progress(learning.SqlProgressStore):
    """Academy progress in the same database as everything else (SQLite or PostgreSQL)."""
    def __init__(self):
        self._run("CREATE TABLE IF NOT EXISTS pie_progress (learner TEXT PRIMARY KEY, data TEXT NOT NULL)")

    def _run(self, sql, args=()):
        if sql.startswith("SELECT"):
            return [(r["data"],) for r in db.rows(sql, *args)]
        db.run(sql, *args)
        return []


def service():
    global _service
    with _lock:
        if _service is None:
            _service = Service(sandbox=None, store=Progress())
        return _service


@bp.route(API + "<path:path>", methods=["GET", "POST"])
def api(path):
    # progress belongs to the signed-in person, never to an id sent by the page
    learner = hashlib.sha256(("pie:" + str(G["me"]())).encode()).hexdigest()[:40]
    query, body = dict(request.args), None
    if request.method == "POST":
        if (request.content_length or 0) > 300_000:
            return {"error": "Request is too large"}, 413
        body = G["body"]()
        body = {k: v for k, v in body.items() if k not in ("run", "use_ai")}
        if body.get("learner") or path == "progress/lesson":
            body["learner"] = learner
    else:
        query["learner"] = learner
    status, ctype, data = service().handle(request.method, "/api/v1/" + path, query, body)
    return Response(data, status, content_type=ctype)


# ---------- the assistant ----------
ASKS = re.compile(r"\b(write|create|build|make|generate|explain|show|example|debug|fix|error|convert)\b")


def offline(text):
    """Markdown answer to a clearly programming request, or None to let the rest of the app answer."""
    if not text or len(text) > 20_000:
        return None
    english = natural.to_english(text, natural.locale_of(text))
    fenced = "```" in text
    if not fenced and not (ASKS.search(english) and (natural.language_of(text) or natural.language_of(english))):
        return None
    if not fenced:
        written = apec(english)
        if written:
            return written
    a = service().engine.chat(text)
    if not a["solved"]:
        return None
    fence = lambda code, lang="": f"```{lang}\n{code.rstrip()}\n```"
    out = [a["reply"]]
    if a.get("code"):
        out.append(fence(a["code"], a["language"]))
    for name, content in (a.get("files") or {}).items():
        if name.endswith((".html", ".css", ".js")):
            out.append(f"**{name}**\n\n{fence(content, name.rsplit('.', 1)[1])}")
    out += [f"- {f['level']}{', line %s' % f['line'] if f['line'] else ''}: {f['message']}" for f in a["findings"][:8]]
    if a["intent"] == "explain":
        out += [f"- Line {x['line']}: {x['meaning']}" for x in a.get("explanation", [])[:40]]
    checked = a["status"]["syntax_validated"]
    out.append("_Built-in answer, without an AI model. " +
               ("The code passed a syntax check but was not run._" if checked else "The code was not run._"))
    return "\n\n".join(out)


def apec(text):
    """A program written to the request's own numbers by APEC. Never run here. None for anything it has no recipe for."""
    from pie.apec import api
    try:
        a = api.solve({"message": text, "run": False})
    except Exception:                       # the older engine still answers
        return None
    if a.get("status") != "syntax-ok" or not a.get("code") or (a.get("ir") or {}).get("family") in (None, "general", "web_page"):
        return None
    out = [f"```{a['language']}\n{a['code'].rstrip()}\n```"]
    if a.get("assumptions"):
        out.append("I assumed: " + ", ".join(f"{x['field'].replace('_', ' ')} = {x['value']}" for x in a["assumptions"]) + ". Tell me if that is wrong.")
    out.append("_Written by APEC, without an AI model. It passed a syntax check but was not run._")
    return "\n\n".join(out)


TOOL = {"type": "function", "function": {"name": "check_code", "description":
        "Check C, C++, Python, JavaScript, HTML, CSS or SQL code with compilers, parsers and rules WITHOUT running it "
        "(SQL runs in an empty throw-away database). Use it before giving code to the person.",
        "parameters": {"type": "object", "properties": {"code": {"type": "string"},
                       "language": {"type": "string", "enum": list(natural.LANGUAGES)}}, "required": ["code", "language"]}}}


def tool(args):
    a = service().engine.debug(str(args.get("code", ""))[:100_000], str(args.get("language", "")))
    return json.dumps({"summary": a["reply"], "status": a["status"], "findings": a["findings"][:30]})[:8000]
