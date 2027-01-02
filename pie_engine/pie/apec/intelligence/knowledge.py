"""Engine 7 (part 2): remembering what was proved. Solutions that passed the gate are kept with
their evidence; a stored program is replayed through the gate before it is trusted again, so a
cached answer can never outrank a correct one. Failures are kept as lessons."""
import hashlib
import json
import os
import sqlite3
import time

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS apec_solutions (
        hash TEXT PRIMARY KEY, signature TEXT NOT NULL, family TEXT NOT NULL, language TEXT NOT NULL,
        goal TEXT, code TEXT NOT NULL, ir_json TEXT, plan_json TEXT, evidence_json TEXT,
        score REAL, attempts INTEGER, uses INTEGER DEFAULT 0, created_at REAL, verified_at REAL)""",
    "CREATE INDEX IF NOT EXISTS apec_sig ON apec_solutions (signature, language)",
    "CREATE INDEX IF NOT EXISTS apec_fam ON apec_solutions (family, language, score)",
    """CREATE TABLE IF NOT EXISTS apec_lessons (
        id INTEGER PRIMARY KEY, signature TEXT, family TEXT NOT NULL, language TEXT NOT NULL,
        rule TEXT NOT NULL, detail TEXT, created_at REAL)""",
)


def digest(code):
    return hashlib.sha256((code or "").encode("utf-8")).hexdigest()[:32]


class Knowledge:
    def __init__(self, path=None):
        """path=None keeps it in memory, which is what the tests use."""
        self.path = path or ":memory:"
        if self.path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        for statement in SCHEMA:
            self.db.execute(statement)
        self.db.commit()

    def close(self):
        self.db.close()

    # -- verified programs ----------------------------------------------------
    def remember(self, ir, plan, code, report, attempts=1):
        row = {"hash": digest(code), "signature": ir.signature(), "family": ir.family, "language": ir.language,
               "goal": ir.goal[:400], "code": code, "ir_json": json.dumps(ir.to_dict()),
               "plan_json": json.dumps(plan), "evidence_json": json.dumps(report.get("levels", {})),
               "score": report.get("score", 0.0), "attempts": attempts, "verified_at": time.time()}
        self.db.execute(
            """INSERT INTO apec_solutions (hash, signature, family, language, goal, code, ir_json, plan_json,
                   evidence_json, score, attempts, created_at, verified_at)
               VALUES (:hash, :signature, :family, :language, :goal, :code, :ir_json, :plan_json, :evidence_json,
                   :score, :attempts, :created_at, :verified_at)
               ON CONFLICT(hash) DO UPDATE SET uses = uses + 1, verified_at = excluded.verified_at,
                   score = MAX(score, excluded.score)""",
            dict(row, created_at=time.time()))
        self.db.commit()
        return row["hash"]

    def by_signature(self, signature, language):
        got = self.db.execute("SELECT * FROM apec_solutions WHERE signature = ? AND language = ? LIMIT 1",
                              (signature, language)).fetchone()
        return self._row(got)

    def similar(self, family, language, limit=3):
        got = self.db.execute("SELECT * FROM apec_solutions WHERE family = ? AND language = ? "
                              "ORDER BY score DESC, uses DESC, verified_at DESC LIMIT ?", (family, language, limit)).fetchall()
        return [self._row(r) for r in got]

    def _row(self, got):
        if not got:
            return None
        row = dict(got)
        if digest(row["code"]) != row["hash"]:
            return None                 # the stored text is not what was tested: refuse to use it
        return row

    # -- lessons from failures ------------------------------------------------
    def lesson(self, ir, rule, detail):
        self.db.execute("INSERT INTO apec_lessons (signature, family, language, rule, detail, created_at) "
                        "VALUES (?,?,?,?,?,?)",
                        (ir.signature(), ir.family, ir.language, rule, (detail or "")[:600], time.time()))
        self.db.commit()

    def lessons_for(self, family, language=None, limit=5):
        sql = "SELECT rule, detail, COUNT(*) AS times FROM apec_lessons WHERE family = ?"
        args = [family]
        if language:
            sql += " AND language = ?"
            args.append(language)
        sql += " GROUP BY rule, detail ORDER BY times DESC LIMIT ?"
        args.append(limit)
        return [dict(r) for r in self.db.execute(sql, args)]

    def stats(self):
        out = {"solutions": self.db.execute("SELECT COUNT(*) c FROM apec_solutions").fetchone()["c"],
               "lessons": self.db.execute("SELECT COUNT(*) c FROM apec_lessons").fetchone()["c"]}
        rows = self.db.execute("SELECT language, COUNT(*) c, ROUND(AVG(score), 3) s FROM apec_solutions "
                               "GROUP BY language ORDER BY c DESC").fetchall()
        out["by_language"] = {r["language"]: {"solutions": r["c"], "average_score": r["s"]} for r in rows}
        return out
