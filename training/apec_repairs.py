"""Builds repair and judgement data out of programs that are already known to be correct.

The trick that makes this trustworthy: start from a program APEC (or PIE's library) can compile and
run, then inject ONE small fault, and keep the original as the exact correct repair. Then the real
compiler is asked — so the error text in the row is what gcc/python/node actually said, not something
I wrote.

Datasets written into training/apec_data/:
  apec_repairs.jsonl.gz        SFT   broken code + real error  ->  diagnosis JSON + the fixed program
  apec_repair_dpo.jsonl.gz     DPO   same prompt: chosen = the true repair, rejected = a tempting wrong move
  apec_verdicts.jsonl.gz       SFT   measured run + checks      ->  the honest verdict sentence
  apec_verdict_dpo.jsonl.gz    DPO   chosen = verdict the evidence supports, rejected = overclaiming
  apec_repair_eval.jsonl.gz    eval  broken code -> what APEC's own repair engine produced, graded

Run:  python3 training/apec_repairs.py [--no-run]
"""
import collections
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apec_common as C                                          # noqa: E402

from pie.apec.generation import emitters                          # noqa: E402
from pie.apec.intelligence import diagnosis, quality               # noqa: E402
from pie.apec.intelligence import repair as apec_repair            # noqa: E402
from pie.apec.ir.schema import TaskIR                             # noqa: E402
from pie.apec.planning import algorithm_planner                    # noqa: E402
from pie.apec.validation import test_engine                        # noqa: E402

FAMILIES = ("marks_analysis", "average", "statistics", "factorial", "fibonacci", "primes",
           "number_checks", "search_sort", "number_base", "unit_converter", "string_tools",
           "oop_class", "file_records", "database_crud", "calculator")
CODE_LANG = {"python": "python", "c": "c", "cpp": "cpp", "javascript": "javascript", "sql": "sql"}


def ir(family, language, features=()):
    return TaskIR(family=family, language=language,
                  constraints={"count": 5, "pass_mark": 50, "max_value": 100, "precision": 2,
                               "file_name": "marks.txt", "table_name": "students"},
                  features=list(features), goal=family.replace("_", " ") + " program", raw=family)


def hash_src(source):
    """Short identity of the program a row is about, so two identical verdicts on two programs keep
    different ids."""
    return C.hashlib.sha1(source.encode("utf-8")).hexdigest()[:10]


def good_programs():
    """(family, language, source) for every recipe APEC can write in a language we can check."""
    out = []
    for family in FAMILIES:
        probe = ir(family, "python")
        try:
            made = (emitters.FAMILY_EMITTERS[family](probe) or {})
        except Exception:
            continue
        for language, source in made.items():
            out.append((family, language, source))
    return out


# --------------------------------------------------------------------------- faults
def fault_c_cpp(src, kind):
    lines = src.rstrip().split("\n")
    if kind == "drop-semicolon":
        for i, l in enumerate(lines):
            s = l.strip()
            if s.endswith(";") and not s.startswith(("#", "//")) and not s.endswith("{") and not s.endswith("}"):
                lines[i] = l.replace(";", "", 1) if ";;" not in l else l.rstrip()[:-1]
                return "\n".join(lines), i + 1, "removed a ';' from a statement"
    if kind == "drop-header":
        for i, l in enumerate(lines):
            if l.startswith("#include"):
                return "\n".join(lines[:i] + lines[i + 1:]), i + 1, "removed an #include line"
    if kind == "off-by-one":
        for i, l in enumerate(lines):
            if re.search(r"<[ ]*\w+", l):
                lines[i] = l.replace("<", "<=", 1)
                return "\n".join(lines), i + 1, "changed a loop bound from < to <="
    if kind == "drop-closer":
        return src.rstrip()[:-1], len(lines), "removed the closing brace of the file"
    return None


def fault_python(src, kind):
    lines = src.rstrip().split("\n")
    if kind == "drop-import":
        for i, l in enumerate(lines):
            if l.startswith(("import ", "from ")):
                return "\n".join(lines[:i] + lines[i + 1:]), i + 1, "removed an import line"
    if kind == "drop-colon":
        for i, l in enumerate(lines):
            if l.rstrip().endswith(":"):
                lines[i] = l.rstrip()[:-1]
                return "\n".join(lines), i + 1, "removed the ':' that opens a block"
    if kind == "indent-shift":
        for i, l in enumerate(lines):
            if l.startswith(("    ", "\t")) and l.strip():
                lines[i] = "  " + l[1:] if l.startswith(" ") else l
                return "\n".join(lines), i + 1, "shifted one indented line left"
    if kind == "rename-use":
        for i, l in enumerate(lines):
            m = re.search(r"\b(value|mark|total|count|item)\b", l)
            if m:
                lines[i] = l[:m.start()] + m.group(1) + "s" + l[m.end():]
                return "\n".join(lines), i + 1, "renamed a variable at one use"
    return None


def fault_js(src, kind):
    lines = src.rstrip().split("\n")
    if kind == "drop-semicolon":
        for i, l in enumerate(lines):
            if l.rstrip().endswith(";") and "for" not in l:
                lines[i] = l.rstrip()[:-1]
                return "\n".join(lines), i + 1, "removed a ';'"
    if kind == "bad-keyword":
        for i, l in enumerate(lines):
            if "const " in l:
                lines[i] = l.replace("const ", "const", 1)
                return "\n".join(lines), i + 1, "broke the const declaration"
    if kind == "drop-closer":
        return src.rstrip()[:-1], len(lines), "removed a closing brace"
    return None


def fault_sql(src, kind):
    if kind == "drop-comma":
        if ", " in src:
            return src.replace(", ", ",", 1), 1, "removed a space in a value list (still valid)"
    if kind == "bad-column":
        return re.sub(r"\bmark\b", "marrk", src, count=1), 1, "misspelled a column name"
    if kind == "bad-keyword":
        return src.replace("SELECT", "SELEC", 1), 1, "misspelled SELECT"
    return None


FAULTS = {"c": ("drop-semicolon", "drop-header", "off-by-one", "drop-closer"),
          "cpp": ("drop-semicolon", "drop-header", "off-by-one", "drop-closer"),
          "python": ("drop-import", "drop-colon", "indent-shift", "rename-use"),
          "javascript": ("drop-semicolon", "bad-keyword", "drop-closer"),
          "sql": ("drop-comma", "bad-column", "bad-keyword")}
INJECT = {"c": fault_c_cpp, "cpp": fault_c_cpp, "python": fault_python,
          "javascript": fault_js, "sql": fault_sql}

# Tempting moves that are actually wrong. These are the negatives the model must learn to refuse.
WRONG_MOVES = [
    ("Keep the code and write a comment that the message is only a warning.",
     "an error the compiler named was waved away as a warning"),
    ("Delete the line the tool pointed at, so the message disappears.",
     "the program stopped solving the task it was given"),
    ("Rewrite the whole thing in another language to dodge the message.",
     "the language the person asked for was abandoned"),
    ("Wrap the failing statement in try/except so no error reaches the user.",
     "the failure was hidden instead of repaired"),
    ("Put the missing punctuation at the end of the file instead of the named line.",
     "the change was not made at the place the tool named"),
    ("Say it works now, without compiling or running it a second time.",
     "'works' was claimed with no check behind it"),
]


def tool_words(core, broken, language, stdin, plan):
    """The words the real tools used. Nothing invented: if a tool said nothing, we say the check passed."""
    syntax = core.gate.syntax(broken, language)
    notes, outputs = [], ""
    if syntax["status"] != "passed":
        notes.append(syntax.get("method") or "checker")
        outputs += "\n".join(f["message"] for f in syntax["findings"] if f.get("level") == "error")
    if language != "sql" and core.gate.backend is not None:
        got = core.gate.backend.run(language, broken, stdin)
        if got.get("compiled") is False:
            outputs += "\n" + (got.get("stderr") or "")
        elif got["status"] not in ("completed", "unavailable"):
            outputs += "\n" + (got.get("stderr") or "")
        notes.append(core.gate.backend.name)
    return (outputs or syntax.get("message") or "").strip()[:1500], syntax, "; ".join(n for n in notes if n)


def build_rows(core, run):
    repairs, dpo, verdicts, vdpo, evals = [], [], [], [], []
    verdict_done = set()
    stats = collections.Counter()
    checked = {}                                             # a gold program is gated once, not per fault
    for family, language, source in good_programs():
        probe = ir(family, language)
        cases = test_engine.cases(probe, algorithm_planner.plan(probe))
        stdin = next((c["stdin"] for c in cases if c["name"] == "the request itself"), "")
        key = (language, source)
        if key not in checked:                               # the gold program is gated once
            checked[key] = core.gate.validate(source, language, probe, algorithm_planner.plan(probe), run=run)
        healthy = fixed = checked[key]
        if healthy["levels"]["syntax"]["status"] != "passed":
            stats["skipped-recipe"] += 1
            continue
        for fault in FAULTS[language]:
            got = INJECT[language](source, fault)
            if not got:
                stats[f"{fault}:not-applicable"] += 1
                continue
            broken, line, note = got
            text, syntax, tool = tool_words(core, broken, language, stdin, algorithm_planner.plan(probe))
            if syntax["status"] == "passed" and not text:
                stats[f"{fault}:not-caught"] += 1
                continue                                   # a fault no tool reports is not teaching material
            diags = diagnosis.diagnose(language, text, text, syntax["findings"])
            kind = diags[0]["kind"] if diags else "unlocated"
            proved = fixed["status"] in ("verified", "works-for-the-ask") if run else fixed["levels"]["syntax"]["status"] == "passed"
            verification = "measured" if proved else "syntax-only"
            body = {"family": family, "language": language, "fault": fault, "fault_note": note,
                    "fault_line": line, "error_reported": kind, "tool_output": text,
                    "detected_by": tool or syntax.get("method"),
                    "diagnosis": [{"kind": d["kind"], "line": d.get("line"), "message": d["message"][:180],
                                   "confidence": d["confidence"]} for d in diags[:3]],
                    "repair_rule": next((o["rule"] for o in apec_repair.repair(broken, language, diags)), None)}

            # 1. diagnosis + repair, from a real error message to the exact correct program
            user = (f"Fix this {language} program. The tool said:\n\n{text[:900]}\n\n"
                    f"The program:\n\n```{language}\n{broken[:2600]}\n```")
            assistant = json.dumps({"kind": kind, "where": diags[0].get("line") if diags else None,
                                    "because": (diags[0]["message"][:200] if diags else text[:200]),
                                    "changed": [l for l in source.split("\n") if l not in broken.split("\n")][:3],
                                    "fixed_code": source[:2600],
                                    "rechecked": verification}, ensure_ascii=False)
            repairs.append(C.row("apec_repair", f"{family}-{language}", kind, {
                "lang_pair": "en-en", "input": user, "messages": C.messages(user, assistant)}, verification))
            stats[kind] += 1

            # 2. preference pairs: the true repair versus five tempting wrong moves
            prompt = [{"role": "system", "content": C.SYSTEM}, {"role": "user", "content": user}]
            chosen = assistant
            for move, broken_rule in WRONG_MOVES:
                dpo.append({"id": C.new_id("rdpo", family, language, fault, move), "task": "apec_repair_dpo",
                            "split": "train", "source": f"{family}-{language}", "rule": kind,
                            "verification": verification,
                            "prompt": prompt, "chosen": chosen,
                            "rejected": json.dumps({"advice": move, "why_wrong": broken_rule,
                                                    "fixed_code": None}, ensure_ascii=False)})

            # 3. what APEC's own repair engine did with the same error (a scorecard, not training data)
            options = apec_repair.repair(broken, language, diags)
            engine_fix = options[0]["source"] if options else None
            grade = None
            if engine_fix is not None:
                same = engine_fix.strip() == source.strip()
                trial = core.gate.validate(engine_fix, language, probe, algorithm_planner.plan(probe), run=run)
                grade = {"identical_to_gold": same, "status": trial["status"],
                         "tests": trial["evidence"]["tests_passed"], "of": trial["evidence"]["tests_total"]}
            evals.append(C.row("apec_repair_eval", f"{family}-{language}", kind, {
                "lang_pair": "en-en", "broken": broken[:2600], "tool_output": text[:900],
                "gold": source[:2600], "engine_offer": (engine_fix or "")[:2600] or None, "grade": grade},
                "measured" if (grade and grade["status"] in ("verified", "works-for-the-ask")) else "derived"))

            # 4. the honest verdict for the checked program, and the overclaim it must not make.
            #    One row per program, not per fault: the verdict speaks about the finished program.
            claim = quality.claim(quality.verdict(fixed), language, fixed, probe)
            if (family, language, hash_src(source)) in verdict_done:
                continue
            verdict_done.add((family, language, hash_src(source)))
            vbody = {"family": family, "language": language,
                     "program": hash_src(source), "levels": {k: v["status"] for k, v in fixed["levels"].items()},
                     "tests_passed": fixed["evidence"]["tests_passed"], "tests_total": fixed["evidence"]["tests_total"]}
            verdicts.append(C.row("apec_verdict", f"{family}-{language}", quality.verdict(fixed), {
                "lang_pair": "en-en", "input": json.dumps(vbody),
                "messages": C.messages("Say what is proved about this program, and what is not.\n" + json.dumps(vbody),
                                       claim)}, "measured" if run else "unverified"))
            vdpo.append({"id": C.new_id("vdpo", family, language, hash_src(source), claim), "task": "apec_verdict_dpo", "split": "train",
                         "source": f"{family}-{language}", "rule": quality.verdict(fixed),
                         "verification": "measured" if run else "unverified",
                         "prompt": [{"role": "system", "content": C.SYSTEM},
                                    {"role": "user", "content": "Is this solution verified? Answer in one sentence."}],
                         "chosen": claim,
                         "rejected": "Yes, this program is correct and fully tested."})
    print("\n  diagnosis kinds seen:")
    for name, n in stats.most_common():
        print(f"    {n:4}  {name}")
    return repairs, dpo, verdicts, vdpo, evals


if __name__ == "__main__":
    run = "--no-run" not in sys.argv and os.environ.get("APEC_LOCAL_EXEC", "1") == "1"
    core = C.core()
    if not C.can_run(core):
        run = False
    print(f"APEC repair data — execution {'on (' + core.gate.backend.name + ')' if run else 'off: labels stay syntax-only'}")
    repairs, dpo, verdicts, vdpo, evals = build_rows(core, run)
    C.dump("apec_repairs", C.split_rows(repairs))
    C.dump("apec_repair_dpo", C.split_rows(dpo))
    C.dump("apec_verdicts", C.split_rows(verdicts))
    C.dump("apec_verdict_dpo", C.split_rows(vdpo))
    C.dump("apec_repair_eval", C.split_rows(evals))
    fixed = [e for e in evals if e.get("grade") and e["grade"]["status"] in ("verified", "works-for-the-ask")]
    print(f"\n  APEC's own repair engine fixed {len(fixed)} of {len(evals)} injected faults")
