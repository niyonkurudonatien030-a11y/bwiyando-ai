"""Builds APEC's core training material out of PIE's verified example library.

  training/apec_data/apec_specs.jsonl.gz          SFT: request -> IR, code -> IR, IR -> plan, verdict sentence,
                                                  and "ask instead of guessing"
  training/apec_data/apec_family_labels.jsonl.gz  labelled requests for the family classifier, with the
                                                  engine's own prediction beside every label

Programs are only run when their record actually declares an expected output, and only up to a wall
budget. Every row says how its label was obtained: measured, ran-differently, code-derived or unverified.
Nobody later has to guess whether a row was proved or assumed.

Run:  python3 training/apec_gen.py [--no-run] [--budget 150]
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apec_common as C                                        # noqa: E402
from apec_family_prompts import REQUESTS, VAGUE                # noqa: E402

# The library's own words decide the label. Deliberately independent of APEC's parser, otherwise the
# accuracy number in family_labels.jsonl would mean nothing.
# The library's own words decide the label. Deliberately independent of APEC's parser, otherwise the
# accuracy number in apec_family_labels.jsonl would only measure the parser agreeing with itself.
LABEL_RULES = (
    ("factorial", ("factorial", "recursive")), ("fibonacci", ("fibonacci", "series")),
    ("primes", ("prime", "divisible")),
    ("number_base", ("binary", "hexadecimal", "octal", "base")),
    ("matrix", ("matrix", "matrices", "transpose", "determinant", "rows")),
    ("search_sort", ("sort", "sorting", "search", "binary search", "bubble")),
    ("database_crud", ("sql", "select", "insert", "join", "table", "query", "rows")),
    ("file_records", ("file", "read a file", "records", "csv", "fopen", "line by line", "write to a file")),
    ("oop_class", ("class", "object", "structure", "struct", "constructor", "method")),
    ("calculator", ("calculator", "operator", "arithmetic")),
    ("unit_converter", ("celsius", "fahrenheit", "kilometre", "kilometer", "mile", "pound")),
    ("string_tools", ("string", "vowel", "palindrome", "reverse", "words", "strlen", "characters")),
    ("number_checks", ("even", "odd", "perfect number", "armstrong", "divisible", "largest", "smallest", "positive", "negative")),
    ("marks_analysis", ("pass", "failed", "grade", "marks", "average")),
    ("statistics", ("sum", "minimum", "maximum", "mean", "average", "total", "count")),
    ("web_page", ("web page", "website", "form", "portfolio", "css", "html", "page")),
)

# A family a single word can prove, because no other school exercise uses that word loosely.
SOLE = {"factorial", "fibonacci", "matrix", "number_base", "unit_converter", "web_page"}


def label_of(example):
    """(family, basis). A label is claimed only when two different words of that family appear, or when
    one unambiguous word does, or when the language itself decides (SQL, HTML, CSS). A lone 'table' in
    'print six integers as a 3-by-2 table' is not a database, and labelling it as one would teach a
    model a mistake. Weak guesses are written as basis 'hint' and are excluded from the accuracy number."""
    title = (example["title"] + " " + " ".join(example["keywords"])).lower()
    body = (example["description"] or "").lower()
    if example["language"] in ("html", "css"):
        return "web_page", "language"
    if example["language"] == "sql":
        return "database_crud", "language"
    for family, needles in LABEL_RULES:
        hits = [n for n in needles if n in title]
        if len(hits) >= 2 or (hits and family in SOLE):
            if family in ("marks_analysis",) and not any(w in title + body for w in ("average", "mean", "mark")):
                continue
            return family, "title"
    for family, needles in LABEL_RULES:
        hits = [n for n in needles if n in body]
        if len(hits) >= 2 and family not in ("statistics",):
            return family, "description"
    hint = {"structures": "oop_class", "files": "file_records", "strings": "string_tools",
            "matrices": "matrix", "sorting": "search_sort", "databases": "database_crud",
            "web": "web_page"}.get((example.get("topic") or "").lower(), "general")
    return hint, "hint"


def request_text(example):
    """A natural way a person might ask for this very program."""
    title = example["title"].strip().rstrip(".!")
    start = title[0].lower() + title[1:] if title else "the program"
    lead = {"c": "Write a C program that ", "cpp": "Write a C++ program that ",
            "python": "Write a Python program that ", "javascript": "Write a JavaScript program that ",
            "sql": "Write SQL that ", "html": "Create a web page that ", "css": "Write CSS that "}[example["language"]]
    return (lead + start).capitalize() if not start.startswith("the") else lead + start


RUN_SECONDS = 0.0          # wall time spent compiling and running, bounded by --budget
BUDGET = 150.0


def behaviour(example, run):
    """What the program really prints. Only records that declare an expected output are run:
    that is the claim worth checking, and it keeps the build honest instead of slow."""
    global RUN_SECONDS
    if not run or not (example.get("expected_output") or "").strip():
        return None
    if RUN_SECONDS >= BUDGET:
        return None
    started = time.time()
    got = C.measure(RUNNER, example)
    RUN_SECONDS += time.time() - started
    if got and got["status"] in ("completed", "failed", "timeout"):
        got["agrees_with_record"] = C.agrees(got, example)
        return got
    return None


def ir_payload(ir, plan, measured):
    body = {"language": ir.language, "inputs": ir.inputs, "operations": ir.operations,
            "constraints": {k: v for k, v in ir.constraints.items() if k != "expected_output"},
            "outputs": ir.outputs, "features": ir.features}
    if measured:
        body["measured"] = {"status": measured["status"], "exit_code": measured["exit_code"],
                           "on_record_stdin": (measured["stdout"] or "")[:400]}
    return body


def plan_payload(ir, plan):
    return {"algorithm": plan["algorithm"], "data_structures": plan["data_structures"],
            "complexity": plan["complexity"],
            "invariant": plan["invariant"],
            "test_cases": [c["name"] for c in plan["edge_cases"]],
            "normal_stdin": (plan.get("normal") or {}).get("stdin", ""),
            "files": [f"main{EXT[ir.language]}"]}


EXT = {"c": ".c", "cpp": ".cpp", "python": ".py", "javascript": ".js", "sql": ".sql", "html": ".html", "css": ".css"}

RUNNER = None


def build_specs(examples, run):
    rows = []
    for e in examples:
        ir, plan = C.ir_of(e)
        measured = behaviour(e, run)
        verified = "measured" if measured and measured.get("agrees_with_record") else ("ran-differently" if measured else "unverified")
        request = request_text(e)

        rows.append(C.row("apec_request_to_ir", e["id"], ir.family, {
            "lang_pair": "en-en", "request": request, "language": ir.language, "ir": ir_payload(ir, plan, measured),
            "messages": C.messages(request + f"\n\nLanguage: {ir.language}.", json.dumps(ir_payload(ir, plan, measured)))}, verified))

        rows.append(C.row("apec_code_to_ir", e["id"], ir.family, {
            "lang_pair": "en-en", "code": C.code_of(e)[:6000], "language": e["language"],
            "ir": ir_payload(ir, plan, measured),
            "messages": C.messages(f"Write down the task this {e['language']} program performs, as PIE's task "
                                   f"representation.\n\n```{e['language']}\n{C.code_of(e)[:4000]}\n```",
                                   json.dumps(ir_payload(ir, plan, measured)))}, verified))

        rows.append(C.row("apec_ir_to_plan", e["id"], ir.family, {
            "lang_pair": "en-en", "ir": ir_payload(ir, plan, measured), "plan": plan_payload(ir, plan),
            "messages": C.messages("Plan this task representation: algorithm, data structures, complexity, "
                                   "files and the cases that must be tested.\n\n" + json.dumps(ir_payload(ir, plan, measured)),
                                   json.dumps(plan_payload(ir, plan)))}, verified))

        claim = ("This was compiled and run; the output is shown above." if verified == "measured" else
                 "This was checked by reading and parsing only; it was not run here." if not run else
                 "It ran, but the output did not match what its record claims.")
        rows.append(C.row("apec_verdict", e["id"], ir.family, {
            "lang_pair": "en-en", "code": C.code_of(e)[:3000], "language": e["language"],
            "verdict": "verified" if verified == "measured" else ("checked" if run else "syntax-ok"),
            "claim": claim,
            "messages": C.messages("Give the honest verdict sentence for this program, given the evidence.",
                                   claim)}, verified))
    return rows


def build_ask_rows(run):
    """Requests with a needed value removed. The right answer is a question, never an invented number."""
    rows = []
    for text, field in VAGUE:
        from pie.apec.understanding import ambiguity_detector
        ir = C.intent_parser.parse(text)
        ambiguity_detector.detect(ir)
        questions = ambiguity_detector.open_questions(ir) or [f"What should the program do, step by step?"]
        rows.append(C.row("apec_ask_or_assume", "vague", ir.family, {
            "lang_pair": "en-en", "request": text, "missing_field": field, "questions": questions,
            "messages": C.messages(text, "Before I write code: " + " ".join(questions) +
                                   " I can also state my assumption and continue if you prefer.")},
            "derived"))
    return rows


def build_labels(examples):
    rows, agree = [], 0
    for e in examples:
        gold, basis = label_of(e)
        request = request_text(e)
        got = C.intent_parser.parse(request, e["code"], e["language"])
        rows.append({"id": C.new_id("family", "library", e["id"]), "task": "apec_family", "split": "train",
                     "source": "library", "rule": e["topic"], "lang_pair": "en-en", "request": request,
                     "family": gold, "label_basis": basis, "language": e["language"], "predicted": got.family,
                     "predicted_language": got.language, "agree": got.family == gold, "verification": "derived"})
        agree += got.family == gold
    for family, entry in REQUESTS.items():
        for locale, lines in (("en", entry["en"]), ("rw", entry["rw"]), ("fr", entry["fr"])):
            for text in lines:
                got = C.intent_parser.parse(text)
                rows.append({"id": C.new_id("family", locale, text), "task": "apec_family", "split": "train",
                             "source": "authored", "rule": family, "lang_pair": f"{locale}-en",
                             "request": text, "family": family, "language": entry["language"],
                             "label_basis": "authored",
                             "predicted": got.family, "predicted_language": got.language,
                             "agree": got.family == family,
                             "lang_draft": locale != "en", "verification": "authored"})
    strong = [r for r in rows if r["source"] == "library" and r["label_basis"] in ("title", "language")]
    weak = [r for r in rows if r["source"] == "library" and r["label_basis"] == "description"]
    hints = [r for r in rows if r["source"] == "library" and r["label_basis"] == "hint"]
    print(f"  parser vs library labels — strong {sum(r['agree'] for r in strong)}/{len(strong)}, "
          f"description-only {sum(r['agree'] for r in weak)}/{len(weak)}, topic-hint {sum(r['agree'] for r in hints)}/{len(hints)}")
    C.dump("apec_label_disagreements",
           [{"id": r["id"], "task": "apec_label_review", "split": "test", "source": r["source"],
             "rule": r["rule"], "verification": "derived", "request": r["request"], "gold": r["family"],
             "basis": r["label_basis"], "predicted": r["predicted"], "language": r["language"]}
            for r in rows if not r.get("agree")], compress=False)
    return rows


if __name__ == "__main__":
    run = "--no-run" not in sys.argv and os.environ.get("APEC_LOCAL_EXEC", "1") == "1"
    if "--budget" in sys.argv:
        BUDGET = float(sys.argv[sys.argv.index("--budget") + 1])
    RUNNER = C.core()
    print(f"APEC data build — execution {'on (' + RUNNER.gate.backend.name + ')' if C.can_run(RUNNER) else 'off (rows are marked unverified)'}")
    examples = [e for e in C.library.examples() if e["language"] in ("c", "cpp", "python", "javascript", "sql", "html", "css")]
    print(f"  {len(examples)} library records; running the ones that declare an expected output "
          f"(budget {BUDGET:.0f}s)")
    if "--labels-only" not in sys.argv:
        specs = build_specs(examples, C.can_run(RUNNER)) + build_ask_rows(C.can_run(RUNNER))
        C.dump("apec_specs", C.split_rows(specs))
    C.dump("apec_family_labels", C.split_rows(build_labels(examples)))
    print("done")
