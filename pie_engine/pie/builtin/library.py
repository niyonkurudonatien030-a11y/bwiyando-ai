"""The verified example library and its search (keywords plus BM25 ranking)."""
import json
import os
import re
from functools import lru_cache

from pie.intelligence.bm25 import BM25Index

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "library")
STOP = {"a", "an", "the", "in", "to", "of", "and", "or", "me", "my", "for", "with", "that", "how", "write", "create", "build", "make",
        "program", "programme", "code", "simple", "please", "show", "give", "example", "using", "explain", "c", "c++", "cpp",
        "python", "javascript", "js", "html", "css", "sql", "is", "it", "do", "can", "you", "what", "i", "want", "need", "some"}


def _words(text):
    return [w.rstrip(".") for w in re.findall(r"[a-z0-9+#.]+", text.lower()) if w.rstrip(".") not in STOP]


@lru_cache(maxsize=1)
def examples():
    """Every record, with its code. Extra catalogues (*.json) in the same folder are picked up too."""
    records, seen = [], set()
    for name in sorted(n for n in os.listdir(FOLDER) if n.endswith(".json")):
        with open(os.path.join(FOLDER, name), encoding="utf-8") as f:
            for r in json.load(f):
                path = os.path.realpath(os.path.join(FOLDER, r["file"]))
                if not path.startswith(os.path.realpath(FOLDER) + os.sep):
                    raise ValueError("example file outside the library: " + r["file"])
                with open(path, encoding="utf-8") as g:
                    code = g.read()
                if r["id"] in seen or (r["language"], code) in seen:       # duplicates are skipped
                    continue
                seen |= {r["id"], (r["language"], code)}
                records.append(dict(r, code=code))
    return tuple(records)


def get(example_id):
    return next((e for e in examples() if e["id"] == example_id), None)


@lru_cache(maxsize=1)
def _index():
    return BM25Index({e["id"]: " ".join(_words(" ".join([e["title"], e["topic"], " ".join(e["keywords"] * 3), e["description"]])))
                      for e in examples()})


def search(query, language=None, topic=None, difficulty=None, limit=5):
    """[(score, record)] best first. Only records sharing a meaningful word are returned."""
    words = _words(query)
    def fits(e):
        return (not language or e["language"] == language) and (not topic or e["topic"] == topic) \
            and (not difficulty or e["difficulty"] == difficulty)
    if not words:
        return [(0.0, e) for e in examples() if fits(e)][:limit] if (topic or difficulty or not query.strip()) else []
    hits = [(h.score, get(h.key)) for h in _index().search(" ".join(words), limit=100)]
    return [(round(s, 3), e) for s, e in hits if fits(e)][:limit]
