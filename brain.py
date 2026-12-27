"""What the owner has taught Bwiyando AI: lessons, documents and web pages.

Text is cut into passages and ranked with BM25, so training is instant, runs on
a small server and needs no paid embedding service.
"""
import json
import math
import re
import threading
from array import array
from collections import Counter

import db

WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)?")
STOP = set("""a an and are as at be but by can do does for from had has have how i if in into is it its me my of on or
our so that the their them then there these they this to was we were what when where which who why will with you your
ni mu ku na no cyangwa kandi iyi uyu ibi icyo iki""".split())
_lock = threading.Lock()
_index = None


def tokens(text):
    out = []
    for w in WORD.findall(text.lower()):
        if w in STOP or (len(w) < 2 and not w.isdigit()):
            continue
        # Light English plural folding: "diodes" and "diode" should meet.
        if len(w) > 4 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
            w = w[:-1]
        out.append(w)
    return out


def split(text, size=1100, overlap=150):
    """Cut text into passages of about `size` characters at natural breaks."""
    text = re.sub(r"[ \t]+", " ", text.replace("\r", "")).strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    out, i = [], 0
    while i < len(text):
        end = min(i + size, len(text))
        if end < len(text):
            window = text[i:end]
            for sep in ("\n\n", "\n", ". ", " "):
                cut = window.rfind(sep)
                if cut > size * 0.5:
                    end = i + cut + len(sep)
                    break
        piece = text[i:end].strip()
        if piece:
            out.append(piece)
        if end >= len(text):
            break
        i = max(end - overlap, i + 1)
    return out


def dirty():
    global _index
    with _lock:
        _index = None


def _build():
    ids, lens, post = [], array("I"), {}
    last = ""
    while True:
        batch = db.rows("SELECT id, title, body FROM chunks WHERE id > ? ORDER BY id LIMIT 500", last)
        if not batch:
            break
        last = batch[-1]["id"]
        for r in batch:
            n = len(ids)
            ids.append(r["id"])
            # The title counts twice: a question or a document name is a strong hint.
            tf = Counter(tokens(r["body"]) + tokens(r["title"] or "") * 2)
            lens.append(sum(tf.values()) or 1)
            for t, c in tf.items():
                p = post.get(t)
                if p is None:
                    p = post[t] = (array("I"), array("H"))
                p[0].append(n)
                p[1].append(min(c, 65535))
    return ids, lens, post, (sum(lens) / len(lens) if lens else 1)


def search(query, k=6):
    """Best passages for a query: [{source_id, title, body, score}]"""
    global _index
    with _lock:
        if _index is None:
            _index = _build()
        ids, lens, post, avg = _index
    if not ids:
        return []
    N, scores, hits = len(ids), {}, Counter()
    terms = set(tokens(query))
    for t in terms:
        p = post.get(t)
        if not p:
            continue
        idf = math.log(1 + (N - len(p[0]) + 0.5) / (len(p[0]) + 0.5))
        for d, c in zip(*p):
            scores[d] = scores.get(d, 0) + idf * c * 2.2 / (c + 1.2 * (0.25 + 0.75 * lens[d] / avg))
            hits[d] += 1
    # A long question that shares only one word with a passage is a weak match.
    need = 1 if len(terms) <= 3 else 2
    best = sorted((d for d in scores if hits[d] >= need), key=lambda d: -scores[d])[:k]
    out = []
    for d in best:
        r = db.one("SELECT source_id, title, body FROM chunks WHERE id=?", ids[d])
        if r:
            r["score"] = round(scores[d], 2)
            out.append(r)
    return out


def _store(source_id, items):
    db.many("INSERT INTO chunks (id, source_id, pos, title, body) VALUES (?,?,?,?,?)",
            [(db.new_id(), source_id, i, t[:300].replace("\x00", ""), b.replace("\x00", "")) for i, (t, b) in enumerate(items)])
    dirty()


def add_source(kind, title, items, status="ready", detail=""):
    sid = db.new_id()
    db.run("INSERT INTO sources (id, kind, title, status, detail, n, created) VALUES (?,?,?,?,?,?,?)",
           sid, kind, title[:300], status, detail, len(items), db.now())
    if items:
        _store(sid, items)
    return sid


def add_lesson(question, answer):
    return add_source("lesson", question, [(question, answer)])


def parse_pairs(text):
    """'word = meaning' lines, or CSV/TSV rows whose first cell is the word."""
    pairs = []
    for line in text.splitlines():
        line = line.strip().lstrip("-•* ").strip()
        m = re.match(r"(.+?)\s*(?:=|\t|:\s|;)\s*(.+)$", line) or re.match(r"([^,]+),(.+)$", line)
        if m and m.group(1).strip() and m.group(2).strip():
            pairs.append((m.group(1).strip(), m.group(2).strip()))
    return pairs


def add_glossary(title, text):
    pairs = parse_pairs(text)
    if pairs:
        add_source("glossary", title or "Word list", [(a, f"{a} = {b}") for a, b in pairs])
    return len(pairs)


def read_in_background(kind, title, load):
    """Create the source now; run load() -> text in a thread (large PDFs take minutes)."""
    sid = add_source(kind, title, [], "reading")

    def work():
        try:
            name, text = load()
            parts = split(text)
            if not parts:
                raise ValueError("No readable text found. A scanned PDF needs OCR first.")
            _store(sid, [(name, p) for p in parts])
            done = db.run("UPDATE sources SET status='ready', title=?, n=? WHERE id=?", name[:300], len(parts), sid)
            if not done:  # deleted while it was being read
                db.run("DELETE FROM chunks WHERE source_id=?", sid)
                dirty()
        except Exception as e:
            db.run("UPDATE sources SET status='failed', detail=? WHERE id=?", str(e)[:300], sid)
        finally:
            db.close()

    threading.Thread(target=work, daemon=True).start()
    return sid


def delete(sid):
    db.run("DELETE FROM chunks WHERE source_id=?", sid)
    db.run("DELETE FROM sources WHERE id=?", sid)
    dirty()


def export():
    out = []
    for s in db.rows("SELECT * FROM sources WHERE status='ready' ORDER BY created"):
        ch = db.rows("SELECT title, body FROM chunks WHERE source_id=? ORDER BY pos", s["id"])
        out.append({"kind": s["kind"], "title": s["title"], "items": [[c["title"], c["body"]] for c in ch]})
    return {"app": "bwiyando-ai", "version": 1, "instructions": db.get("instructions"), "sources": out}


def restore(data):
    if not isinstance(data, dict) or data.get("app") != "bwiyando-ai":
        raise ValueError("This is not a Bwiyando AI backup file.")
    have = {(r["kind"], r["title"]) for r in db.rows("SELECT kind, title FROM sources")}
    added = 0
    for s in data.get("sources", []):
        if (s["kind"], s["title"]) in have:
            continue
        add_source(s["kind"], s["title"], [(str(a), str(b)) for a, b in s["items"]])
        added += 1
    if data.get("instructions"):
        db.put("instructions", data["instructions"])
    return added


def training_jsonl(system):
    """Lessons and word lists as chat examples for fine-tuning a real model."""
    lines = []
    for r in db.rows("SELECT c.title, c.body, s.kind FROM chunks c JOIN sources s ON s.id=c.source_id "
                     "WHERE s.kind IN ('lesson','glossary') ORDER BY s.created, c.pos"):
        lines.append(json.dumps({"messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": r["title"]},
            {"role": "assistant", "content": r["body"]}]}, ensure_ascii=False))
    return "\n".join(lines) + ("\n" if lines else "")
