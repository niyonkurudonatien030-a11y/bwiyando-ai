"""The intermediate representation (IR): the bridge between a sentence and a program.

Nothing in APEC writes code straight from the user's words. Every request first becomes a
TaskIR: what goes in, what must happen, what must come out, what was assumed, and what is
still unknown. Code, tests and the final answer are all produced from this one object, so
they can never disagree about what was asked.
"""
import hashlib
import json
import re

FAMILIES = (
    "marks_analysis",     # average + pass/fail over students
    "average",            # average only
    "statistics",         # sum, min, max, mean, count
    "factorial",
    "fibonacci",
    "primes",
    "number_checks",      # odd/even, palindrome, perfect, prime test
    "search_sort",        # linear/binary search, bubble/sort
    "string_tools",       # count words, reverse, upper
    "matrix",
    "number_base",        # decimal <-> binary/hex
    "file_records",       # save and read records from a file
    "oop_class",          # class, methods, objects
    "database_crud",      # SQL create/insert/select/join
    "calculator",
    "unit_converter",
    "web_page",           # landing / form / portfolio
    "general",            # not covered by a recipe; planner still runs
)

# A language that APEC may emit code for. Kept in step with pie.builtin.natural.LANGUAGES.
LANGUAGES = ("python", "c", "cpp", "javascript", "sql", "html", "css")

FEATURES = ("function", "loop", "class", "file_output", "menu", "error_handling", "tests",
            "recursion", "user_input", "join", "aggregate", "gui", "review")


def slug(text, limit=48):
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:limit] or "task"


class TaskIR:
    """One request, fully written down. Frozen in spirit: change it by making a new one."""

    __slots__ = ("key", "family", "title", "language", "locale", "inputs", "operations",
                 "constraints", "outputs", "assumptions", "unknowns", "features", "goal", "raw")

    def __init__(self, family="general", language="python", title="", goal="", inputs=None,
                 operations=None, constraints=None, outputs=None, assumptions=None,
                 unknowns=None, features=None, locale="en", key=None, raw=""):
        self.family = family if family in FAMILIES else "general"
        self.language = language if language in LANGUAGES else "python"
        self.title = title or self.family.replace("_", " ")
        self.goal = goal or self.title
        self.inputs = dict(inputs or {})
        self.operations = list(operations or [])
        self.constraints = dict(constraints or {})
        self.outputs = list(outputs or [])
        self.assumptions = [dict(a) for a in (assumptions or [])]
        self.unknowns = [dict(u) for u in (unknowns or [])]
        self.features = list(dict.fromkeys(f for f in (features or []) if f in FEATURES))
        self.locale = locale
        self.raw = raw or ""
        self.key = key or slug(self.family + " " + self.title)

    # -- lookup helpers -------------------------------------------------------
    def assumption(self, field):
        for a in self.assumptions:
            if a.get("field") == field:
                return a.get("value")
        return None

    def value(self, field, default=None):
        """A constraint or input value, and None when it was never given."""
        for source in (self.constraints, self.inputs):
            if field in source:
                return source[field]
        return self.assumption(field) if self.assumption(field) is not None else default

    def blocking(self):
        """Unknowns that must be asked before code is honest."""
        return [u for u in self.unknowns if u.get("blocking")]

    def questions(self):
        return [u["question"] for u in self.blocking() if u.get("question")]

    def signature(self):
        """Same task, same signature: used to reuse a previously verified program."""
        shape = {"family": self.family, "language": self.language, "inputs": self.inputs,
                 "operations": self.operations, "constraints": self.constraints,
                 "outputs": self.outputs, "features": sorted(self.features)}
        return hashlib.sha256(json.dumps(shape, sort_keys=True).encode()).hexdigest()[:16]

    # -- (de)serialisation ----------------------------------------------------
    def to_dict(self):
        return {k: getattr(self, k) for k in self.__slots__}

    def to_json(self, indent=2):
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False, default=list)

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("an IR must be an object")
        known = {k: data[k] for k in cls.__slots__ if k in data}
        return cls(**known)

    def __repr__(self):
        return f"<IR {self.family}/{self.language} ops={len(self.operations)} unknowns={len(self.unknowns)}>"
