"""Sign-in for users, and what Bwiyando AI remembers about each of them.

Passwords are stored only as salted hashes. A person sees and deletes their own memory; nobody else can."""
import re

from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

import db

bp = Blueprint("accounts", __name__)
G = {}                                   # filled by app.py: Problem, body, by_address, today, try_again
NAME = re.compile(r"[\w][\w .-]{2,29}")
KINDS = ("fact", "skill")
MOST, LONG = 100, 600
MOVED = ("chats", "files", "shares", "memory")


def current():
    """The signed-in account, or None. A changed or deleted account signs other devices out."""
    if not session.get("user"):
        return None
    a = db.one("SELECT id, name, pw FROM accounts WHERE id=?", session.get("uid"))
    if a and a["pw"][-16:] == session.get("v"):
        return a
    session.pop("user", None)
    session.pop("v", None)
    session["uid"] = session.pop("guest", None) or db.new_id()
    return None


def _enter(a):
    if not session.get("user"):
        session["guest"] = session.get("uid")
    session.update(uid=a["id"], user=a["name"], v=a["pw"][-16:])
    session.permanent = True


def _given():
    j = G["body"]()
    return str(j.get("name", "")).strip(), str(j.get("password", ""))


def _strong(password):
    if len(password) < 8 or len(password) > 200:
        raise G["Problem"]("Choose a password of at least 8 characters.")


@bp.post("/api/account/register")
def register():
    name, password = _given()
    if not NAME.fullmatch(name):
        raise G["Problem"]("A name has 3 to 30 letters or numbers.")
    _strong(password)
    if session.get("user"):
        raise G["Problem"]("Sign out first.")
    if db.one("SELECT id FROM accounts WHERE low=?", name.lower()):
        raise G["Problem"]("This name is taken. Choose another.", 409)
    if db.count_use(G["today"](), "reg:" + G["by_address"]()) > 10:
        raise G["Problem"]("Too many new accounts from your connection today. Try tomorrow.", 429)
    a = {"id": db.new_id(), "name": name, "pw": generate_password_hash(password)}
    try:
        db.run("INSERT INTO accounts (id, name, low, pw, created) VALUES (?,?,?,?,?)", a["id"], name, name.lower(), a["pw"], db.now())
    except Exception:
        raise G["Problem"]("This name is taken. Choose another.", 409)
    # What this visitor did before making the account comes with them.
    guest = session.get("uid")
    if guest and not db.one("SELECT id FROM accounts WHERE id=?", guest):
        db.together([(f"UPDATE {t} SET owner=? WHERE owner=?", (a["id"], guest)) for t in MOVED])
    _enter(a)
    return jsonify(user=name)


@bp.post("/api/account/login")
def sign_in():
    name, password = _given()
    G["try_again"]()
    a = db.one("SELECT id, name, pw FROM accounts WHERE low=?", name.lower())
    if not a or not check_password_hash(a["pw"], password):
        raise G["Problem"]("That name or password is not right.", 403)
    G["tries_ok"]()
    _enter(a)
    return jsonify(user=a["name"])


def _leave():
    session.pop("user", None)
    session.pop("v", None)
    session["uid"] = session.pop("guest", None) or db.new_id()


@bp.post("/api/account/logout")
def sign_out():
    if session.get("user"):
        _leave()
    return jsonify(ok=True)


def _mine():
    a = current()
    if not a:
        raise G["Problem"]("Sign in first.", 401)
    return a


def _check(a, password):
    G["try_again"]()
    if not check_password_hash(a["pw"], password):
        raise G["Problem"]("That is not your password.", 403)
    G["tries_ok"]()


@bp.post("/api/account/password")
def change():
    a, j = _mine(), G["body"]()
    _check(a, str(j.get("old", "")))
    new = str(j.get("new", ""))
    _strong(new)
    a["pw"] = generate_password_hash(new)
    db.run("UPDATE accounts SET pw=? WHERE id=?", a["pw"], a["id"])
    _enter(a)
    return jsonify(ok=True)


@bp.post("/api/account/delete")
def delete():
    a = _mine()
    _check(a, str(G["body"]().get("password", "")))
    mine = "(SELECT id FROM chats WHERE owner=?)"
    db.together([(f"DELETE FROM messages WHERE chat_id IN {mine}", (a["id"],))]
                + [(f"DELETE FROM {t} WHERE owner=?", (a["id"],)) for t in MOVED]
                + [("DELETE FROM accounts WHERE id=?", (a["id"],))])
    _leave()
    return jsonify(ok=True)


# ---------- personal memory ----------

def remember(owner, text, kind="fact"):
    text = " ".join(str(text).split()) if kind == "fact" else str(text).strip()
    text = text.replace("\x00", "")[:LONG if kind == "fact" else 4000]
    if not text:
        return False
    if db.one("SELECT id FROM memory WHERE owner=? AND text=?", owner, text):
        return True
    if db.one("SELECT COUNT(*) AS n FROM memory WHERE owner=?", owner)["n"] >= MOST:
        return False
    db.run("INSERT INTO memory (id, owner, kind, text, created) VALUES (?,?,?,?,?)",
           db.new_id(), owner, kind if kind in KINDS else "fact", text, db.now())
    return True


def for_prompt(owner):
    out, room = [], 6000
    for m in db.rows("SELECT kind, text FROM memory WHERE owner=? ORDER BY created DESC", owner):
        t = f"- ({m['kind']}) {m['text']}"
        if len(t) > room:
            continue
        room -= len(t)
        out.append(t)
    return "\n".join(out)


@bp.get("/api/memory")
def memory_list():
    a = _mine()
    return jsonify(db.rows("SELECT id, kind, text, created FROM memory WHERE owner=? ORDER BY created DESC", a["id"]))


@bp.post("/api/memory")
def memory_add():
    a = _mine()
    if not remember(a["id"], G["body"]().get("text", "")):
        raise G["Problem"]("Write something short. Memory holds 100 items.")
    return jsonify(ok=True)


@bp.put("/api/memory/<mid>")
def memory_edit(mid):
    a = _mine()
    text = str(G["body"]().get("text", "")).strip().replace("\x00", "")
    old = db.one("SELECT kind FROM memory WHERE id=? AND owner=?", mid, a["id"])
    if not old or not text:
        raise G["Problem"]("Write something short.")
    db.run("UPDATE memory SET text=? WHERE id=? AND owner=?", text[:4000 if old["kind"] == "skill" else LONG], mid, a["id"])
    return jsonify(ok=True)


@bp.delete("/api/memory/<mid>")
def memory_delete(mid):
    db.run("DELETE FROM memory WHERE id=? AND owner=?", mid, _mine()["id"])
    return jsonify(ok=True)
