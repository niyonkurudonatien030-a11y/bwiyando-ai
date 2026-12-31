"""Small, dependency-free BM25 implementation (Okapi BM25)."""
import math
import re
from collections import Counter
from dataclasses import dataclass

TOKEN_RE = re.compile(r"[a-zA-Z0-9_+#.-]+")


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


@dataclass(frozen=True)
class RankedDocument:
    key: str
    score: float


class BM25Index:
    def __init__(self, documents: dict[str, str], *, k1: float = 1.5, b: float = 0.75):
        if k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("BM25 requires k1 > 0 and 0 <= b <= 1")
        self.k1, self.b = k1, b
        self.keys = list(documents)
        self.tokens = [tokenize(documents[key]) for key in self.keys]
        self.term_counts = [Counter(tokens) for tokens in self.tokens]
        self.doc_lengths = [len(tokens) for tokens in self.tokens]
        self.avgdl = sum(self.doc_lengths) / len(self.doc_lengths) if self.doc_lengths else 0
        self.df = Counter()
        for counts in self.term_counts:
            self.df.update(counts.keys())
        self.n = len(self.keys)

    def search(self, query: str, *, limit: int = 10) -> list[RankedDocument]:
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        terms = tokenize(query)
        if not terms or not self.n:
            return []
        scores = []
        for key, counts, dl in zip(self.keys, self.term_counts, self.doc_lengths):
            score = 0.0
            for term in terms:
                tf = counts.get(term, 0)
                if not tf:
                    continue
                df = self.df.get(term, 0)
                idf = math.log(1 + (self.n - df + 0.5) / (df + 0.5))
                denom = tf + self.k1 * (1 - self.b + self.b * (dl / (self.avgdl or 1)))
                score += idf * ((tf * (self.k1 + 1)) / denom)
            if score > 0:
                scores.append(RankedDocument(key, score))
        return sorted(scores, key=lambda item: (-item.score, item.key))[:limit]
