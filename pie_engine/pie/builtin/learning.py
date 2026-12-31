"""Courses for the seven languages, exercises graded by running them, and saved progress."""
import hashlib
import json
import os
import sqlite3

from pie.academy.models import Course, Lesson
from pie.academy.pathways import course_completion, recommend_next
from pie.academy.progress import ProgressStore, LearnerProgress, record_exercise_attempt, record_lesson_completion
from pie.builtin import library
from pie.builtin.natural import NAMES
from pie.builtin.validate import sql_output, validate

START = Lesson(
    id="start-0", title="Before your first program", order=0,
    summary="For someone who has never programmed.",
    content="A program is a list of instructions that a computer follows exactly, one after another. You write it as plain text. "
            "Another program (an interpreter or a compiler) reads your text and does what it says. If you misspell something it stops "
            "and tells you the line: that message is help, not failure. Start by changing the words inside a working example and "
            "see what happens.")


def courses():
    out = {}
    order = {"beginner": 0, "intermediate": 1, "advanced": 2}
    for key, name in NAMES.items():
        examples = sorted((e for e in library.examples() if e["language"] == key), key=lambda e: order.get(e["difficulty"], 3))
        lessons = [Lesson(id=f"{key}-start", title=START.title, summary=START.summary, content=START.content, order=0)]
        lessons += [Lesson(id=e["id"], title=e["title"], summary=e["description"], content=e["code"], order=i,
                           exercise_ids=tuple(x["id"] for x in EXERCISES if x["lesson"] == e["id"])) for i, e in enumerate(examples, 1)]
        out[f"{key}-foundations"] = Course(id=f"{key}-foundations", title=f"{name} from zero", description=f"{name}, step by step.",
                                           language=key, level="beginner", lessons=tuple(lessons))
    return out


def _ex(i, lang, lesson, title, prompt, starter, cases=(), must=()):
    return dict(id=i, language=lang, lesson=lesson, title=title, prompt=prompt, starter_code=starter, cases=list(cases), must=list(must))


EXERCISES = [
    _ex("py-double", "python", "python-functions", "Double a number", "Read a whole number and print twice its value.",
        "n = int(input())\n", [("4\n", "8"), ("-3\n", "-6"), ("0\n", "0")]),
    _ex("c-sum", "c", "c-variables", "Add two numbers", "Read two whole numbers and print their sum.",
        "#include <stdio.h>\n\nint main(void) {\n    return 0;\n}\n", [("2 3\n", "5"), ("-4 4\n", "0")]),
    _ex("cpp-max", "cpp", "cpp-stl", "Largest of three", "Read three whole numbers and print the largest.",
        "#include <iostream>\n\nint main() {\n}\n", [("1 9 3\n", "9"), ("-5 -2 -8\n", "-2")]),
    _ex("js-even", "javascript", "javascript-arrays_objects", "Even or odd", "Read one number and print even or odd.",
        "const n = Number(require('fs').readFileSync(0, 'utf8'));\n", [("4\n", "even"), ("7\n", "odd")]),
    _ex("sql-adults", "sql", "sql-schema", "Select rows",
        "Create a table people(name, age), insert Aline 20 and Sam 15, then select the names aged 18 or more.",
        "CREATE TABLE people (name TEXT, age INTEGER);\n", [("", "name\nAline")]),
    _ex("html-list", "html", "html-structure", "A list", "Make a page with a heading and a list of two items.",
        "<!doctype html>\n", must=["<h1", "<ul", "<li"]),
    _ex("css-card", "css", "css-box_model", "A card", "Style .card with padding and a border.", ".card {\n}\n",
        must=[".card", "padding", "border"]),
]


def grade(exercise, code, engine):
    """Programs are graded only by running them. Without a sandbox the answer is 'not graded'."""
    lang = exercise["language"]
    checked = validate(code, lang)
    if checked["status"] == "failed":
        return {"graded": True, "score": 0, "passed": False, "feedback": [f["message"] for f in checked["findings"]][:5]}
    if lang in ("html", "css"):
        missing = [m for m in exercise["must"] if m not in code.lower()]
        return {"graded": True, "score": round(100 * (1 - len(missing) / len(exercise["must"]))), "passed": not missing,
                "feedback": ["Structure check only; open it in a browser to judge the look."] + [f"Missing: {m}" for m in missing]}
    results = []
    for stdin, expected in exercise["cases"]:
        if lang == "sql":
            results.append(sql_output(code)[1].strip() == expected)
            continue
        report = engine.check(code, lang, stdin, expected, run=True)
        if report["status"]["executed"] is None:
            return {"graded": False, "score": None, "passed": None,
                    "feedback": ["The syntax is accepted, but this server cannot run code, so it is not graded."]}
        results.append(bool(report["status"]["tests_passed"]))
    score = round(100 * sum(results) / len(results))
    return {"graded": True, "score": score, "passed": score == 100, "feedback": [f"{sum(results)} of {len(results)} test cases passed."]}


class SqlProgressStore(ProgressStore):
    """SQLite locally; PostgreSQL when the address starts with postgres. Never deletes rows."""
    def __init__(self, url):
        self.postgres = url.startswith(("postgres://", "postgresql://"))
        self.url = url.replace("postgresql+psycopg://", "postgresql://") if self.postgres else url.replace("sqlite:///", "")
        self._memory = sqlite3.connect(":memory:", check_same_thread=False) if self.url == ":memory:" else None
        self._run("CREATE TABLE IF NOT EXISTS pie_progress (learner TEXT PRIMARY KEY, data TEXT NOT NULL)")

    def _run(self, sql, args=()):
        if self.postgres:
            import psycopg
            with psycopg.connect(self.url) as db:
                cur = db.execute(sql.replace("?", "%s"), args)
                return cur.fetchall() if cur.description else []
        db = self._memory or sqlite3.connect(self.url, timeout=10)
        try:
            with db:
                return db.execute(sql, args).fetchall()
        finally:
            if db is not self._memory:
                db.close()

    @staticmethod
    def _key(learner_id):
        return hashlib.sha256(learner_id.encode()).hexdigest()

    def get(self, learner_id):
        rows = self._run("SELECT data FROM pie_progress WHERE learner = ?", (self._key(learner_id),))
        if not rows:
            return LearnerProgress(learner_id=learner_id)
        d = json.loads(rows[0][0])
        return LearnerProgress(learner_id=learner_id, completed_lessons=set(d["lessons"]), exercise_scores=d["scores"],
                               attempts=d["attempts"], updated_at=d["at"])

    def save(self, p):
        from datetime import datetime, timezone
        p.updated_at = datetime.now(timezone.utc).isoformat()
        data = json.dumps({"lessons": sorted(p.completed_lessons), "scores": p.exercise_scores, "attempts": p.attempts, "at": p.updated_at})
        self._run("INSERT INTO pie_progress (learner, data) VALUES (?, ?) ON CONFLICT (learner) DO UPDATE SET data = excluded.data",
                  (self._key(p.learner_id), data))


def summary(store, learner_id):
    p = store.get(learner_id)
    all_courses = courses()
    done = {cid: course_completion(c, p) for cid, c in all_courses.items()}
    started = [cid for cid, v in done.items() if v["completed"]] or ["python-foundations"]
    nxt = []
    for cid in started:
        lesson = recommend_next(all_courses[cid], p)
        if lesson:
            nxt.append({"course": cid, "lesson": lesson.id, "title": lesson.title})
    return {"completed_lessons": sorted(p.completed_lessons), "exercise_scores": p.exercise_scores, "attempts": p.attempts,
            "courses": done, "recommended": nxt, "updated_at": p.updated_at}
