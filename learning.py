"""Learning from teaching, ratings and drafts. Standard library only.

Nothing a visitor writes is kept here unless they press a rating button, and nothing of theirs is used
in an answer until the owner approves it. Used at once after approval: no restart, no retraining.
"""
import hashlib
import json
import math
import os
import re
from collections import Counter
from datetime import datetime, timedelta, timezone

from flask import Blueprint, Response, jsonify, request

import db
import llm

bp = Blueprint("learning", __name__)
G = {}      # Problem, body, me, owner: given by app.py
CAT = timezone(timedelta(hours=2))
PRIVATE = re.compile(r"[\w.+-]+@[\w-]+\.\w+|\d[\d \-]{7,}\d|(?i:password|passcode|ijambo ry'ibanga|\bpin\b)")
DANGER = re.compile(r"(?i)suicid|kill(ing)? myself|want to die|self[- ]?harm|kwiyahura|niyahur|gupfa")
STOP = set("a an the is are was were of to in on at and or for with me my i you your it this that please can could do does did "
           "tell about ni na mu ku".split())
TASKS = {
    "day": [("ask", "Ask 5 questions the way a friend would"), ("record", "Write down wrong or weak answers"), ("fix", "Fix up to 3"),
            ("retest", "Ask again in different words"), ("terms", "Decide on 5 dictionary terms")],
    "week": [("tests", "Turn failed questions into tests and run them"), ("backup", "Download a backup"),
             ("push", "Commit, check, push and merge"), ("area", "Choose one weak area for next week")],
    "month": [("speaker", "Ask a fluent speaker to check Kinyarwanda and Kirundi"), ("restore", "Restore a backup on a test copy"),
              ("score", "Record your model's evaluation score (when you have one)")],
}


def words(text):
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[\w']+", str(text).lower()) if w not in STOP]


def _close(a, b):
    """One letter changed, added, dropped or swapped."""
    if a == b or abs(len(a) - len(b)) > 1:
        return a == b
    i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    if len(a) == len(b):
        return a[i + 1:] == b[i + 1:] or (a[i:i + 2] == b[i:i + 2][::-1] and a[i + 2:] == b[i + 2:])
    long, short = (a, b) if len(a) > len(b) else (b, a)
    return long[i + 1:] == short[i:]


def similarity(question, example, weight):
    """Weighted overlap, 0 to 1. A long word may be misspelt by one letter."""
    q, e = set(words(question)), set(words(example))
    if not q or not e:
        return 0.0
    left, shared, used = set(e), set(), set()
    for w in q:
        hit = w if w in left else next((x for x in left if len(w) > 4 and not w.isdigit() and _close(w, x)), None)
        if hit:
            shared.add(hit)
            used.add(w)
            left.discard(hit)
    size = lambda s: sum(weight(w) ** 2 for w in s)
    return size(shared) / math.sqrt(size(shared | (q - used)) * size(e)) if shared else 0.0


def seed():
    """Starter answers that come with the app. One that you have changed or rejected is left as it is."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "knowledge", "seed_examples.json")
    with open(path, encoding="utf-8") as f:
        pairs = json.load(f)
    for question, text in pairs:
        rid = "seed-" + hashlib.sha256(question.encode()).hexdigest()[:24]
        if not db.one("SELECT id FROM examples WHERE id=?", rid):
            db.run("INSERT INTO examples (id, question, answer, bad, origin, status, up, down, source, created) VALUES (?,?,?,?,?,?,?,?,?,?)",
                   rid, question, text, "", "assistant", "approved", 0, 0, "", 0)


def _approved():
    return db.rows("SELECT * FROM examples WHERE status='approved' ORDER BY created DESC LIMIT 5000")


def trusted(row):
    """Reinforcement: an answer that people keep rating badly is no longer used."""
    up, down = row["up"], row["down"]
    return not (up + down >= 3 and (up + 1) / (up + down + 2) < .4)


def ranked(question, rows=None):
    rows = _approved() if rows is None else rows
    seen = Counter(w for r in rows for w in set(words(r["question"])))
    weight = lambda w: math.log(2 + len(rows) / (1 + seen[w]))
    scored = [(similarity(question, r["question"], weight), r) for r in rows if trusted(r)]
    return sorted((x for x in scored if x[0] > 0), key=lambda x: (-x[0], -(x[1]["up"] - x[1]["down"])))


def answer(question):
    """(id, answer) learned for this question, or None. Strict, so that a different question is not answered."""
    got = ranked(question)
    if not got or got[0][0] < .82:
        return None
    r = got[0][1]
    # numbers must agree: "5 km" is not "7 km"
    if re.findall(r"\d+", question) != re.findall(r"\d+", r["question"]):
        return None
    return r["id"], r["answer"]


def few_shot(question):
    """Approved examples for the language model to follow."""
    got = [r for s, r in ranked(question) if s >= .35][:3]
    if not got:
        return ""
    return "\n\nSaved answers to similar questions. Follow their facts and style when they fit:\n" + \
        "\n".join(f"Q: {r['question']}\nA: {r['answer'][:1200]}" for r in got)


def add(question, answer_, origin="owner", status="approved", bad="", source=""):
    question, answer_ = str(question).strip()[:600], str(answer_).strip()[:8000]
    if not question or (status == "approved" and not answer_):
        raise ValueError("Write both the question and the answer.")
    rid = db.new_id()
    db.run("INSERT INTO examples (id, question, answer, bad, origin, status, up, down, source, created) VALUES (?,?,?,?,?,?,?,?,?,?)",
           rid, question, answer_, bad[:2000], origin, status, 0, 0, source, db.now())
    return rid


def rate(question, answer_, good, message_id, learned=""):
    """A visitor's rating. Returns what was done."""
    if db.one("SELECT id FROM examples WHERE source=?", message_id):
        return "already"
    if PRIVATE.search(question) or PRIVATE.search(answer_) or DANGER.search(question):
        return "private"
    if learned:
        col = "up" if good else "down"
        db.run(f"UPDATE examples SET {col}={col}+1 WHERE id=?", learned)
    if db.one("SELECT COUNT(*) AS n FROM examples WHERE status='pending'")["n"] >= 2000:
        return "full"
    add(question, answer_ if good else "", "user", "pending", "" if good else answer_, message_id)
    return "sent"


def waiting():
    """Unsupervised and active learning: group alike questions, the most asked group first."""
    groups = []
    for r in db.rows("SELECT * FROM examples WHERE status='pending' ORDER BY created DESC LIMIT 300"):
        bag = set(words(r["question"]))
        for g in groups:
            if bag and len(bag & g["bag"]) / len(bag | g["bag"]) >= .5:
                g["items"].append(r)
                break
        else:
            groups.append({"bag": bag, "items": [r]})
    approved, out = _approved(), []
    for g in sorted(groups, key=lambda g: -len(g["items"])):
        for r in g["items"]:
            near = ranked(r["question"], approved)      # semi-supervised: suggest from what is already approved
            if not r["answer"] and near and near[0][0] >= .45:
                r["suggestion"] = near[0][1]["answer"]
            r["alike"] = len(g["items"])
            out.append(r)
    return out


# ---------- the owner's page ----------

def _period(kind):
    now = datetime.now(CAT)
    return {"day": f"{now:%Y-%m-%d}", "week": "{0}-W{1:02d}".format(*now.isocalendar()[:2]), "month": f"{now:%Y-%m}"}[kind]


def plan():
    done = {r["k"] for r in db.rows("SELECT k FROM plan_done")}
    return {kind: [{"id": i, "text": t, "done": f"{_period(kind)}:{i}" in done} for i, t in tasks] for kind, tasks in TASKS.items()}


def _row(rid):
    r = db.one("SELECT * FROM examples WHERE id=?", str(rid))
    if not r:
        raise G["Problem"]("This item no longer exists.", 404)
    return r


@bp.get("/api/learn")
def state():
    G["owner"]()
    n = lambda where: db.one(f"SELECT COUNT(*) AS n FROM examples WHERE {where}")["n"]
    return jsonify(waiting=waiting(), approved=db.rows("SELECT * FROM examples WHERE status='approved' ORDER BY created DESC LIMIT 200"),
                   counts={"waiting": n("status='pending'"), "approved": n("status='approved'"), "by_you": n("status='approved' AND origin='owner'")},
                   plan=plan(), model=llm.ready())


@bp.post("/api/learn/teach")
def teach():
    G["owner"]()
    j = G["body"]()
    pairs = [(j.get("question", ""), j.get("answer", ""))]
    if j.get("many"):
        pairs = [tuple(line.split("=", 1)) for line in str(j["many"]).splitlines() if "=" in line][:500]
    good = [(q, a) for q, a in pairs if str(q).strip() and str(a).strip()]
    if not good:
        raise G["Problem"]("Write both the question and the answer.")
    for q, a in good:
        add(q, a)
    return jsonify(added=len(good))


@bp.post("/api/learn/<rid>")
def decide(rid):
    G["owner"]()
    r, j = _row(rid), G["body"]()
    if j.get("action") == "approve":
        q, a = str(j.get("question") or r["question"]).strip(), str(j.get("answer") or "").strip()
        if not a:
            raise G["Problem"]("Write the answer first.")
        # an answer the owner rewrote is the owner's; one taken as drafted keeps its origin
        origin = r["origin"] if a == (r["answer"] or "").strip() else "owner"
        db.run("UPDATE examples SET question=?, answer=?, status='approved', origin=? WHERE id=?", q[:600], a[:8000], origin, rid)
    elif j.get("action") == "reject":
        db.run("UPDATE examples SET status='rejected' WHERE id=?", rid)
    else:
        raise G["Problem"]("The request was not understood.")
    return jsonify(ok=True)


@bp.post("/api/learn/<rid>/draft")
def draft(rid):
    """Gemini (or the connected model) proposes an answer. It waits for the owner like any other."""
    G["owner"]()
    r = _row(rid)
    if not llm.ready():
        raise G["Problem"]("Add LLM_API_KEY on the server to get drafts.")
    msgs = [{"role": "system", "content": "Answer briefly and accurately. Say when you are not sure. Never invent facts."},
            {"role": "user", "content": r["question"]}]
    try:
        text = "".join(p for p in llm.stream(msgs, None) if isinstance(p, str)).strip()
    except llm.LLMError as e:
        raise G["Problem"](str(e), 502)
    if not text:
        raise G["Problem"]("The model gave no answer. Try again.", 502)
    db.run("UPDATE examples SET answer=?, origin='model' WHERE id=?", text[:8000], rid)
    return jsonify(answer=text)


@bp.post("/api/learn/plan")
def tick():
    G["owner"]()
    j = G["body"]()
    kind, task = str(j.get("kind")), str(j.get("task"))
    if task not in [i for i, _ in TASKS.get(kind, [])]:
        raise G["Problem"]("The request was not understood.")
    k = f"{_period(kind)}:{task}"
    db.run("DELETE FROM plan_done WHERE k=?", k)
    if j.get("done"):
        db.run("INSERT INTO plan_done (k) VALUES (?)", k)
    return jsonify(ok=True)


@bp.post("/api/learn/rate")
def feedback():
    uid, j = G["me"](), G["body"]()
    m = db.one("SELECT m.id, m.chat_id, m.content, m.meta, m.created FROM messages m JOIN chats c ON c.id=m.chat_id "
               "WHERE m.id=? AND c.owner=? AND m.role='assistant'", str(j.get("message")), uid)
    q = m and db.one("SELECT content FROM messages WHERE chat_id=? AND role='user' AND created<=? ORDER BY created DESC LIMIT 1",
                     m["chat_id"], m["created"])
    if not q or not q["content"].strip():
        raise G["Problem"]("This answer can no longer be rated.", 404)
    learned = json.loads(m["meta"] or "{}").get("learned", "")
    return jsonify(done=rate(q["content"], m["content"], bool(j.get("good")), m["id"], learned))


@bp.get("/api/learn/export")
def export_owner():
    """Training data for a model of your own: only answers that you wrote, and no other model's words."""
    G["owner"]()
    lines = [json.dumps({"messages": [{"role": "user", "content": r["question"]}, {"role": "assistant", "content": r["answer"]}]}, ensure_ascii=False)
             for r in _approved() if r["origin"] == "owner"]
    return Response("\n".join(lines), mimetype="application/x-ndjson", headers={"Content-Disposition": "attachment; filename=my-examples.jsonl"})


@bp.get("/api/learn/reminders.ics")
def calendar():
    """A calendar file: the phone then reminds even when the app is closed."""
    G["owner"]()
    at = request.args.get("at", "19:00")
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", at):
        raise G["Problem"]("Write the time like 19:00.")
    now = datetime.now(CAT)
    start = now.replace(hour=int(at[:2]), minute=int(at[3:]), second=0, microsecond=0).astimezone(timezone.utc)
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Bwiyando AI//Learning//EN"]
    for uid, rule, title, mins, shift in (("day", "FREQ=DAILY", "Grow Bwiyando AI: 20 minutes", 20, 0),
                                          ("week", "FREQ=WEEKLY", "Bwiyando AI: weekly tests and backup", 30, 30),
                                          ("month", "FREQ=MONTHLY", "Bwiyando AI: monthly checks", 60, 60)):
        s = start + timedelta(minutes=shift)
        out += ["BEGIN:VEVENT", f"UID:{uid}@bwiyando-ai", f"DTSTAMP:{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}",
                f"DTSTART:{s:%Y%m%dT%H%M%SZ}", f"DURATION:PT{mins}M", f"RRULE:{rule}", f"SUMMARY:{title}",
                "BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{title}", "TRIGGER:PT0M", "END:VALARM", "END:VEVENT"]
    return Response("\r\n".join(out + ["END:VCALENDAR", ""]), mimetype="text/calendar",
                    headers={"Content-Disposition": "attachment; filename=bwiyando-reminders.ics"})


def backup():
    return {"examples": db.rows("SELECT * FROM examples"), "plan_done": [r["k"] for r in db.rows("SELECT k FROM plan_done")]}


def restore(data):
    """Adds what is missing. Never overwrites."""
    added = 0
    for r in (data or {}).get("examples", []):
        if not db.one("SELECT id FROM examples WHERE id=?", r["id"]):
            db.run("INSERT INTO examples (id, question, answer, bad, origin, status, up, down, source, created) VALUES (?,?,?,?,?,?,?,?,?,?)",
                   *[r[k] for k in ("id", "question", "answer", "bad", "origin", "status", "up", "down", "source", "created")])
            added += 1
    for k in (data or {}).get("plan_done", []):
        if not db.one("SELECT k FROM plan_done WHERE k=?", k):
            db.run("INSERT INTO plan_done (k) VALUES (?)", k)
    return added
