"""The books in knowledge/books/, searchable without a model key. Add a .md file there and it is found."""
import math
import os
import re
from functools import lru_cache

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "knowledge", "books")
STOP = set("a an the is are was of to in on at and or for with what which how why when who does do explain define describe tell me about "
           "please can you i my it this that between difference give example".split())
ASKS = re.compile(r"(?i)^\s*(what\b|how\b|why\b|explain\b|define\b|describe\b|tell me about\b|difference between\b)")


def _words(text):
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[a-z0-9+#]{2,}", text.lower()) if w not in STOP]


@lru_cache(maxsize=1)
def _sections():
    out = []
    for f in sorted(os.listdir(FOLDER)) if os.path.isdir(FOLDER) else []:
        if f.endswith(".md"):
            with open(os.path.join(FOLDER, f), encoding="utf-8") as h:
                text = h.read()
            book = text.split("\n", 1)[0].lstrip("# ") if text.startswith("# ") else ""
            for part in re.split(r"(?m)^(?=## )", text):
                part = part.strip()
                if part.startswith("## ") and not re.search(r"(?i): (contents|about this book)", part.split("\n", 1)[0]):
                    title = part.split("\n", 1)[0][3:]
                    out.append((book or title.split(", page")[0].split(":")[0], title, part, _words(part), set(_words(title))))
    return tuple(out)


def search(query, limit=3):
    """[(score, share of the question's words found, book, title, text)] best first."""
    want, all_ = set(_words(query)), _sections()
    if not want or not all_:
        return []
    rare = {w: math.log(1 + len(all_) / (1 + sum(w in s[3] for s in all_))) for w in want}
    scored = []
    for book, title, text, bag, head in all_:
        hit = {w for w in want if w in bag}
        if hit:
            score = sum(rare[w] * (min(bag.count(w), 3) + 4 * (w in head)) for w in hit) / math.sqrt(60 + len(bag))
            scored.append((score, len(hit) / len(want), book, title, text))
    return sorted(scored, key=lambda s: (-s[1], -s[0]))[:limit]


def study(query, limit=3):
    return "\n\n".join(f"[{book}]\n{text[:3000]}" for _, _, book, _, text in search(query, limit))


def offline(query):
    """An answer from the books to a plain question, or None."""
    if not ASKS.search(query or "") or len(query) > 300 or len(set(_words(query))) < 2:
        return None
    hits = search(query, 1)
    if not hits or hits[0][1] < 1:       # every meaningful word of the question must be there
        return None
    _, _, book, _, text = hits[0]
    return f"{text[:2500]}\n\n*From: {book}*"
