"""What the request did NOT say. APEC never invents a requirement quietly: each gap becomes an
'unknown' with a question, and (when allowed) a stated assumption with a reason."""
import re

# field -> (default, question, reason for the default, is this gap able to change the answer)
GAPS = {
    "pass_mark": (50, "What is the pass mark?", "50 is the usual pass mark for a mark out of 100.", True),
    "max_value": (100, "What is the highest mark that is possible?", "Marks are normally 0 to 100.", False),
    "count": (5, "How many values should the program read?", "Five is what your example suggested.", False),
    "precision": (2, "How many decimal places do you want?", "Two places is the normal report style.", False),
    "input_source": ("stdin", "Where do the values come from: keyboard or a file?",
                     "Reading from the keyboard is what a school exercise usually means.", False),
    "table_name": ("students", "What should the table be called?", "A neutral name you can rename later.", False),
    "file_name": ("data.txt", "What is the file called?", "A simple name you can change in one line.", True),
    "language": ("python", "Which language do you want?", "Python is the default when none is named.", True),
    "formula": (None, "What exactly should the program calculate?", "The rule was not stated.", True),
}

# Which gaps matter for which family. Others are left alone.
NEEDED = {
    "marks_analysis": ("count", "pass_mark", "max_value", "precision", "input_source"),
    "average": ("count", "precision", "input_source"),
    "statistics": ("count", "precision", "input_source"),
    "factorial": ("count", "input_source"),
    "fibonacci": ("count",),
    "primes": ("count",),
    "number_checks": ("count", "formula"),
    "search_sort": ("count", "input_source"),
    "string_tools": ("formula",),
    "matrix": ("count",),
    "number_base": ("formula",),
    "file_records": ("file_name", "count"),
    "oop_class": ("formula",),
    "database_crud": ("table_name",),
    "calculator": ("input_source",),
    "unit_converter": ("formula",),
    "web_page": ("language",),
    "general": ("formula",),
}


def detect(ir):
    """Fill ir.unknowns and (in assume mode) ir.assumptions. Returns the IR for chaining."""
    asked = (ir.raw or "").lower()
    for field in NEEDED.get(ir.family, ()):
        default, question, reason, critical = GAPS[field]
        if ir.value(field) is not None:
            continue
        if field == "language" and ir.language:
            continue
        if any(u.get("field") == field for u in ir.unknowns):
            continue
        ir.unknowns.append({"field": field, "question": question, "default": default, "critical": critical,
                            "blocking": critical, "why": "The request did not say."})
    # A request that names no rule at all is the one thing code cannot be written safely around.
    if not reviewing(ir) and ir.family in ("general", "number_checks", "string_tools", "unit_converter",
                                           "oop_class", "number_base") and not ir.operations:
        ir.unknowns.append({"field": "operations", "question": "What should the program do, step by step?",
                            "default": None, "critical": True, "blocking": True, "why": "No operations were found."})
    if reviewing(ir):
        ir.unknowns = [u for u in ir.unknowns if u["field"] not in ("formula", "operations", "count")]
    if ir.language == "python" and not re.search(r"\bpython\b", asked):
        ir.assumptions.append({"field": "language", "value": "python", "reason": "You did not name a language.",
                               "source": "default"})
    return ir


def resolve(ir, mode="assume"):
    """assume: turn gaps with a safe default into stated assumptions. ask: leave them as questions."""
    kept = []
    for u in ir.unknowns:
        if u["field"] in ("operations", "formula") and mode == "assume" and not ir.operations:
            kept.append(u)
            continue
        if u.get("blocking") and mode == "assume" and u.get("default") is not None:
            ir.assumptions.append({"field": u["field"], "value": u["default"], "reason": u["why"] + " " + GAPS[u["field"]][2],
                                   "source": "default"})
            ir.constraints.setdefault(u["field"], u["default"])
            continue
        kept.append(u)
    ir.unknowns = kept
    return ir


def open_questions(ir):
    """What APEC has to ask before writing code. Plain sentences, ready to show."""
    return [u["question"] for u in ir.unknowns if u.get("blocking") and u.get("question")]


def reviewing(ir):
    """A person handed their own program. Then missing requirements are not questions, they are context."""
    return "review" in ir.features
