"""What Bwiyando AI knows of Ikiyando: the dictionary, the grammar rules, the sentences and the text checker.

Everything comes from the database of Kiyando Teacher (apps/kiyando), so the teacher and the chat never disagree.
"""
import json
import os
import re
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.join(HERE, "apps", "kiyando")
DB = os.environ["KIYANDO_DB"] = os.environ.get("KIYANDO_DB") or os.path.join(HOME, "instance", "kiyando.db")
if HOME not in sys.path:
    sys.path.append(HOME)
_lock = threading.Lock()

POLICY = ("Ikiyando is Kinyarwanda and Kirundi with the scientific words coined by Niyonkuru Donatien. APPROVED words are final: use them exactly. "
          "PROPOSED words (A = ka/ha, I = n/ki/ri, U = ru/mu/bu/ku) are not decided: show them and let the author choose, never choose or invent one yourself. "
          "Keep noun-class agreement and the sound rules. Check your Ikiyando with ikiyando_check before you show it.")
ABOUT = re.compile(r"kiyando|kinyarwanda|kirundi|ikirundi|translat|hindura|sobanura|ijambo|amagambo|ururimi|umugani|imigani|noun class|dictionary|inkoranya", re.I)


def ready():
    """Build the database the first time (about four seconds)."""
    with _lock:
        if not os.path.exists(DB):
            import seed
            from kiyando.db import connect
            tmp = DB + ".new"
            for end in ("", "-wal", "-shm", "-journal"):
                if os.path.exists(tmp + end):
                    os.remove(tmp + end)
            con = connect(tmp)
            seed.build_content(con)
            seed.build_users(con)
            con.close()
            os.replace(tmp, DB)


def connect():
    ready()
    from kiyando.db import connect as c
    return c(DB)


def _entry(con, e):
    out = [f"{e['en']} ({e['field']})"]
    if e["approved"]:
        extra = [f"plural {e['plural'] or e['ap_plural']}" if e["plural"] or e["ap_plural"] else "", f"noun class {e['cls']}" if e["cls"] else ""]
        out.append(f"  APPROVED Ikiyando: {e['approved']}" + (f" ({', '.join(x for x in extra if x)})" if any(extra) else ""))
    for t, n in (("rw_words", "everyday Kinyarwanda"), ("rn_words", "Kirundi")):
        w = [r["word"] for r in con.execute(f"SELECT word FROM {t} WHERE entry_id=? LIMIT 6", (e["id"],))]
        if w:
            out.append(f"  {n}: {', '.join(w)}")
    if not e["approved"]:
        a = con.execute("SELECT alt, word, plural, def, root FROM alts WHERE entry_id=? ORDER BY field, alt LIMIT 6", (e["id"],)).fetchall()
        if a:
            out.append("  PROPOSED, the author has not chosen: " + "; ".join(
                f"{x['alt']}: {x['word']}" + (f" [plural {x['plural']}]" if x["plural"] else "") + (f" = {x['def']}" if x["def"] else "") for x in a))
    return "\n".join(out)


def lookup(words):
    """Dictionary entries for English, Kinyarwanda, Kirundi or Ikiyando words."""
    con, out = connect(), []
    try:
        for w in [x.strip() for x in words if str(x).strip()][:25]:
            low = w.lower().replace("’", "'")
            rows = con.execute("SELECT * FROM entries WHERE en_lc=? ORDER BY status='approved' DESC LIMIT 5", (low,)).fetchall()
            if not rows and low.endswith("s"):
                rows = con.execute("SELECT * FROM entries WHERE en_lc=? LIMIT 5", (low[:-1],)).fetchall()
            back = con.execute("SELECT DISTINCT e.* FROM word_index i JOIN entries e ON e.id=i.entry_id WHERE i.word=? AND i.kind<>'english' "
                               "ORDER BY i.kind LIKE 'approved%' DESC LIMIT 6", (low,)).fetchall()
            rows = list(rows) + [r for r in back if r["id"] not in {x["id"] for x in rows}]
            near = []
            if not rows:
                like = low.replace("!", "!!").replace("%", "!%").replace("_", "!_")
                near = con.execute("SELECT * FROM entries WHERE en_lc LIKE ? ESCAPE '!' OR en_lc LIKE ? ESCAPE '!' "
                                   "ORDER BY status='approved' DESC, length(en) LIMIT 5", (like + "%", "% " + like + "%")).fetchall()
            old = con.execute("SELECT * FROM superseded WHERE word=?", (low,)).fetchone()
            head = f"== {w} ==" + (f"\nThis word was replaced ({old['concept']}): now {old['now'] or 'no new word chosen yet'}" if old else "")
            body = "\n".join(_entry(con, e) for e in rows) if rows else (
                "Not in the dictionary. Nearest entries:\n" + "\n".join(_entry(con, e) for e in near) if near else
                "Not in the dictionary. Say so; do not invent a word.")
            out.append(head + "\n" + body)
    finally:
        con.close()
    return "\n\n".join(out) or "Give at least one word."


def check(text):
    """Problems in an Ikiyando, Kinyarwanda or Kirundi text."""
    from kiyando.checker import Checker
    con = connect()
    try:
        r = Checker(con, "en").check(str(text)[:5000])
    finally:
        con.close()
    marks = [m for m in r["marks"] if m["status"] == "approved"]
    out = [f"{r['words']} words. " + (", ".join(f"{n} {k}{'s' if n > 1 else ''}" for k, n in r["counts"].items()) or "No problems found.")]
    out += [f"- {i['severity']}: “{i['word']}”: {i['message']} (rule {i['rule_ref']})" for i in r["issues"][:40]]
    if marks:
        out.append("Approved words used: " + ", ".join(sorted({f"{text[m['start']:m['end']]} = {m['concept']}" for m in marks})[:25]))
    out.append("The checker knows words and agreement, not meaning. A word it does not know can still be good Kinyarwanda.")
    return "\n".join(out)


def _rule(r):
    cols, rows, notes = (json.loads(r[k] or "[]") for k in ("cols", "rows", "notes"))
    out = [f"## {r['code']}. {r['title']}", r["statement"]] + ([r["statement_rw"]] if r["statement_rw"] else [])
    if rows:
        out += [" | ".join(map(str, cols))] + [" | ".join(map(str, x)) for x in rows[:24]]
    return "\n".join(out + [f"Note: {n}" for n in notes])


def guide(topic, offset=0):
    """Grammar and naming rules, sentences with translations, proverbs, or the author's translation method."""
    topic = str(topic or "").strip()
    if re.search(r"translation (method|prompt)|coining (prompt|method)|v7", topic, re.I):
        t = open(os.path.join(HERE, "knowledge", "translation_prompt_v7_3.txt"), encoding="utf-8").read()
        a = max(0, int(offset or 0))
        return t[a:a + 14000] + (f"\n[More follows. Continue with offset {a + 14000}.]" if a + 14000 < len(t) else "")
    con = connect()
    try:
        rules = con.execute("SELECT * FROM rules ORDER BY ord").fetchall()
        exact = [r for r in rules if r["code"].lower() == topic.lower()]
        words = [w for w in re.findall(r"\w{3,}", topic.lower()) if w not in ("the", "and", "rule", "rules", "kinyarwanda", "ikiyando", "kiyando")]
        score = lambda *t: sum((3 if w in t[0].lower() else 0) + any(w in x.lower() for x in t[1:]) for w in words)
        best = exact or [r for s, r in sorted(((score(r["title"], r["statement"], r["rows"]), r) for r in rules), key=lambda x: -x[0]) if s][:3]
        out = [_rule(r) for r in best]
        if not exact:
            like = [f"%{w}%" for w in words[:4]]
            if like:
                q = " OR ".join(["en LIKE ? OR ky LIKE ? OR rw LIKE ?"] * len(like))
                s = con.execute(f"SELECT en, ky, rn FROM sentences WHERE {q} ORDER BY source LIMIT 12", [x for l in like for x in (l, l, l)]).fetchall()
                if s:
                    out.append("Sentences (English | Ikiyando | Kirundi draft):\n" + "\n".join(f"{x['en']} | {x['ky']} | {x['rn']}" for x in s))
            pr = con.execute("SELECT * FROM proverbs").fetchall()
            if re.search(r"proverb|umugani|imigani|migani", topic, re.I):
                hit = [p for p in pr if p["kind"] == "umugani mugufi"]
            else:
                hit = [p for p in pr if words and any(w in f"{p['rw']} {p['en']}".lower() for w in words)][:5]
            if hit:
                out.append("Proverbs:\n" + "\n".join(f"{p['rw']} = {p['en'] or p['rw_meaning']}" for p in hit[:22]))
        if not out:
            out = ["Rules you can ask for by code:\n" + "\n".join(f"{r['code']}: {r['title']}" for r in rules)]
        return "\n\n".join(out)[:16000]
    finally:
        con.close()


def context(text):
    """Approved words for a message about language, placed before the model so it does not have to guess."""
    if not ABOUT.search(text or ""):
        return ""
    w = re.findall(r"[a-z][a-z'-]*", text.lower())[:400]
    grams = list({" ".join(w[i:i + n]) for n in (1, 2, 3) for i in range(len(w) - n + 1)} - {"a", "is", "the", "of", "in", "to", "and"})
    grams += [g[:-1] for g in grams if g.endswith("s") and len(g) > 3]
    con, rows = connect(), []
    try:
        for i in range(0, len(grams), 500):
            part = grams[i:i + 500]
            rows += con.execute(f"SELECT en, approved, plural, cls FROM entries WHERE status='approved' AND en_lc IN ({','.join('?' * len(part))})", part).fetchall()
    finally:
        con.close()
    lines = [f"{r['en']} = {r['approved']}" + (f" (plural {r['plural']})" if r["plural"] else "") for r in rows[:40]]
    return POLICY + ("\nApproved words for this message:\n" + "\n".join(lines) if lines else "")


# ---------- the reference dictionary (apps/inkoranya) and answers without a language model ----------

def _words(con, table, entry, n=12):
    """The words of an entry, without the numbering that some source books left in them. A word that both languages have comes first."""
    other = {r["word"] for r in con.execute(f"SELECT word FROM {'rn_words' if table == 'rw_words' else 'rw_words'} WHERE entry_id=?", (entry,))}
    out = []
    for r in con.execute(f"SELECT word FROM {table} WHERE entry_id=? LIMIT 40", (entry,)):
        w = re.sub(r"^\s*\d+[.)]\s*|\s+\d+[.)].*$", "", r["word"]).strip(" .;,")
        if w and w not in out:
            out.append(w)
    return sorted(out, key=lambda w: w not in other)[:n]


def _short(con, e):
    return {"id": e["id"], "en": e["en"], "field": e["field"], "ky": e["approved"] or "", "rw": _words(con, "rw_words", e["id"], 4), "rn": _words(con, "rn_words", e["id"], 3)}


def _back(con, word, n=30):
    """Entries that hold this Kinyarwanda, Kirundi or Ikiyando word. An entry found in more books, with fewer other words, comes first."""
    return con.execute(
        "SELECT e.*, SUM(CASE WHEN i.kind LIKE 'approved%' THEN 9 WHEN i.kind='proposed' THEN 0 ELSE 1 END) AS hits, "
        "(SELECT COUNT(*) FROM rw_words j WHERE j.entry_id=e.id) + (SELECT COUNT(*) FROM rn_words j WHERE j.entry_id=e.id) AS others "
        "FROM word_index i JOIN entries e ON e.id=i.entry_id WHERE i.word=? AND i.kind<>'english' GROUP BY e.id ORDER BY hits DESC, others, length(e.en) LIMIT ?", (word, n)).fetchall()


def search(q="", field="", only=False, start=0, letter="", size=40):
    """One page of the dictionary: exact words first, then words that begin with it, then words that contain it."""
    con, low = connect(), " ".join(q.lower().replace("’", "'").split())
    where, args = [], []
    if field:
        where.append("field=?")
        args.append(field)
    if only:
        where.append("status='approved'")
    fits = lambda e: (not field or e["field"] == field) and (not only or e["status"] == "approved")
    try:
        if low:
            like = low.replace("!", "!!").replace("%", "!%").replace("_", "!_")
            first = con.execute("SELECT * FROM entries WHERE en_lc=? ORDER BY status='approved' DESC LIMIT 20", (low,)).fetchall()
            first = list(first) + list(_back(con, low))
            seen, top = set(), []
            for e in first:
                if e["id"] not in seen and fits(e):
                    seen.add(e["id"])
                    top.append(e)
            more = " AND ".join(["(en_lc LIKE ? ESCAPE '!' OR lower(approved) LIKE ? ESCAPE '!')"] + where)
            rest = con.execute(f"SELECT * FROM entries WHERE {more} ORDER BY en_lc NOT LIKE ? ESCAPE '!', status='approved' DESC, length(en_lc), en_lc LIMIT 400",
                               ["%" + like + "%", like + "%"] + args + [like + "%"]).fetchall()
            rows = top + [e for e in rest if e["id"] not in seen]
            total, rows = len(rows), rows[start:start + size]
        else:
            if letter:
                where.append("en_lc LIKE ?")
                args.append(letter.lower().replace("%", "") + "%")
            w = " WHERE " + " AND ".join(where) if where else ""
            total = con.execute("SELECT COUNT(*) FROM entries" + w, args).fetchone()[0]
            rows = con.execute(f"SELECT * FROM entries{w} ORDER BY en_lc, id LIMIT ? OFFSET ?", args + [size, start]).fetchall()
        return {"total": total, "rows": [_short(con, e) for e in rows]}
    finally:
        con.close()


def word(entry):
    """Everything about one entry."""
    con = connect()
    try:
        e = con.execute("SELECT * FROM entries WHERE id=?", (entry,)).fetchone()
        if not e:
            return {"error": "no such word"}
        out = {**_short(con, e), "rw": _words(con, "rw_words", entry), "rn": _words(con, "rn_words", entry), "plural": e["plural"] or e["ap_plural"] or "", "cls": e["cls"] or ""}
        out["proposed"] = [] if e["approved"] else [dict(x) for x in con.execute(
            "SELECT alt, word, plural, def FROM alts WHERE entry_id=? ORDER BY field, alt LIMIT 9", (entry,))]
        c = con.execute("SELECT * FROM noun_classes WHERE cls=?", (e["cls"],)).fetchone() if e["cls"] else None
        out["class"] = f"{', '.join(x + '-' for x in json.loads(c['prefixes']))} ({c['example']})" if c else ""
        out["sentences"] = [dict(x) for x in con.execute("SELECT en, ky, rn FROM sentences WHERE entry_id=? LIMIT 5", (entry,))]
        return out
    finally:
        con.close()


def about():
    con = connect()
    try:
        return {"total": con.execute("SELECT COUNT(*) FROM entries").fetchone()[0],
                "approved": con.execute("SELECT COUNT(*) FROM entries WHERE status='approved'").fetchone()[0],
                "fields": [[r[0], r[1]] for r in con.execute("SELECT field, COUNT(*) FROM entries GROUP BY field ORDER BY 2 DESC")]}
    finally:
        con.close()


def book(part, q=""):
    """The other parts of the reference book: grammar rules, noun classes, sentences and proverbs."""
    con, low = connect(), q.lower()
    has = lambda *t: not low or any(low in str(x or "").lower() for x in t)
    try:
        if part == "rules":
            return [{"code": r["code"], "part": r["part_name"], "title": r["title"], "en": r["statement"], "rw": r["statement_rw"] or "", "notes": json.loads(r["notes"] or "[]"),
                     "cols": json.loads(r["cols"] or "[]"), "rows": json.loads(r["rows"] or "[]")}
                    for r in con.execute("SELECT * FROM rules ORDER BY ord") if has(r["title"], r["statement"], r["statement_rw"], r["rows"])]
        if part == "proverbs":
            return [{"rw": p["rw"], "en": p["en"] or "", "meaning": p["rw_meaning"] or ""} for p in con.execute("SELECT * FROM proverbs") if has(p["rw"], p["en"], p["rw_meaning"])]
        if part == "sentences":
            like = f"%{q}%"
            return [dict(r) for r in con.execute("SELECT en, ky, rn FROM sentences WHERE en LIKE ? OR ky LIKE ? OR rn LIKE ? LIMIT 80", (like, like, like))]
        return []
    finally:
        con.close()


def numbers():
    con = connect()
    try:
        return {r["key"]: r["value"] for r in con.execute("SELECT key, value FROM meta")}
    finally:
        con.close()


if __name__ == "__main__":
    ready()
    print("Ikiyando is ready:", DB)
