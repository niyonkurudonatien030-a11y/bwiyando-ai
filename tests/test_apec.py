"""BWIYANDO APEC: does the pipeline really work?  Run: python tests/test_apec.py

It runs without an AI key. Where a jail for execution is available the tests check programs that
were compiled and run; where there is none, they check that APEC says so instead of pretending.
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "pie_engine"))
if not os.path.exists(os.path.join(ROOT, "pie_engine", "pie", "apec")):      # tested inside PIE's tree
    sys.path.insert(0, os.path.join(ROOT, "..", "pie_engine"))

from pie.apec import VERSION, Apec                                            # noqa: E402
from pie.apec.generation import builder, emitters, samples                    # noqa: E402
from pie.apec.intelligence import diagnosis, knowledge, quality, repair       # noqa: E402
from pie.apec.ir import validator as ir_validator                             # noqa: E402
from pie.apec.ir.schema import TaskIR                                         # noqa: E402
from pie.apec.planning import algorithm_planner, dependency_planner, task_decomposer  # noqa: E402
from pie.apec.understanding import ambiguity_detector, intent_parser          # noqa: E402
from pie.apec.validation import gate as gate_module, test_engine              # noqa: E402

MARKS = "Write a Python program that calculates the average of five students' marks and identifies those who passed."

# ---------- 1. understanding: the sentence becomes a task ----------
ir = intent_parser.parse(MARKS)
assert ir.family == "marks_analysis", ir.family
assert ir.language == "python"
assert ir.value("count") == 5, ir.constraints
assert ir.outputs == ["class_average", "passed_students", "failed_students"]

# the pass mark was never stated: APEC must notice, not invent quietly
gaps = [u["field"] for u in ir.unknowns]
assert "pass_mark" in gaps, gaps
assert any(u["blocking"] and u["field"] == "pass_mark" for u in ir.unknowns)
asked = ambiguity_detector.open_questions(ir)
assert asked and "pass mark" in asked[0].lower(), asked

ambiguity_detector.resolve(ir, "assume")
assert ir.value("pass_mark") == 50
assert any(a["field"] == "pass_mark" and a["source"] == "default" for a in ir.assumptions)
assert not ambiguity_detector.open_questions(ir)
task_decomposer.decompose(ir)                     # operations are planned before the IR is judged

from pie.apec.ir.schema import LANGUAGES                                     # noqa: E402
assert intent_parser.parse("andika porogaramu ya C y'imibare", language="c").language == "c"

# ---------- 2. the IR itself is validated ----------
ok, found = ir_validator.check({"family": "marks_analysis", "language": "python", "operations": [], "outputs": []})
assert not ok and any("no operations" in f["message"] for f in found)
ok, found = ir_validator.check({"family": "no_such_family", "language": "python", "operations": ["x"], "outputs": ["y"]})
assert not ok
ok, found = ir_validator.check(ir.to_dict())
assert ok, [f for f in found if f["level"] == "error"]
assert json.loads(ir.to_json())["family"] == "marks_analysis"
assert TaskIR.from_dict(ir.to_dict()).key == ir.key

# ---------- 3. planning: steps, algorithm, dependencies ----------
same_again = intent_parser.parse(MARKS, language="python")
ambiguity_detector.resolve(same_again, "assume")
task_decomposer.decompose(same_again)
assert ir.signature() == same_again.signature()          # the same request gives the same library key
steps = [s["name"] for s in task_decomposer.decompose(ir)]
assert steps.index("collect_input") < steps.index("calculate_average") < steps.index("identify_passed_students")
assert "validate_input" in steps
plan = algorithm_planner.plan(ir)
assert plan["complexity"] == "O(n)" and plan["edge_cases"] and plan["invariant"]
deps = dependency_planner.dependencies(ir, emitters.emit_average(ir, True)["python"])
assert deps["files"][0].endswith(".py") and deps["toolchain"]["binary"] in ("python3", "python")
web = intent_parser.parse("make a landing page for my portfolio", language="html")
assert dependency_planner.project_files(web) == ["index.html", "style.css", "app.js"], web.family

# ---------- 4. the reference oracle knows the answer by itself ----------
ref = samples.reference(ir)
assert abs(ref["average"] - sum(ref["values"]) / len(ref["values"])) < 1e-9
assert ref["passed"] + ref["failed"] == len(ref["values"])

# ---------- 5. generation: every recipe is written, then checked ----------
core = Apec(allow_local=os.environ.get("APEC_LOCAL_EXEC") == "1", max_attempts=4)
can_run = core.gate.backend is not None
verified = failed = 0
for family, emit in emitters.FAMILY_EMITTERS.items():
    probe = TaskIR(family=family, language="python", constraints={"count": 5, "pass_mark": 50, "max_value": 100,
                                                                 "precision": 2, "file_name": "marks.txt"},
                   goal=family.replace("_", " "), raw=family)
    task_decomposer.decompose(probe)
    made = emit(probe) or {}
    assert made, family
    for language, source in made.items():
        probe.language = language
        report = core.gate.validate(source, language, probe, algorithm_planner.plan(probe))
        assert report["levels"]["syntax"]["status"] == "passed", (family, language, report["levels"]["syntax"])
        if can_run:
            assert report["levels"]["executed"]["status"] == "passed", (family, language, report["levels"])
            assert report["levels"]["functional"]["status"] == "passed", (family, language, report["tests"])
            assert report["levels"]["edge_cases"]["status"] in ("passed", "not-applicable"), (family, language, report["tests"])
            verified += 1
        else:
            failed += 1
assert verified > 20 or not can_run, verified

# ---------- 6. validation reports what it did NOT do ----------
quiet = Apec(gate=gate_module.Gate(), max_attempts=1)                    # no jail asked for
report = quiet.gate.validate("print('x')", "python", TaskIR(family="average"), algorithm_planner.plan(
    intent_parser.parse("average of 5 marks")), run=False)
assert report["levels"]["executed"]["status"] == "not-attempted"
assert quality.verdict(report) == "syntax-ok"
assert "not compiled, not run and not tested" in quality.claim("syntax-ok", "python", report)

# ---------- 7. diagnosis reads the real error text ----------
GCC = 'main.c:5:5: error: expected \',\' or \';\' before \'int\'\nmain.c:7:9: warning: unused variable \'x\'\n'
diags = diagnosis.diagnose("c", GCC, "")
assert diags and diags[0]["kind"] == "missing-semicolon" and diags[0]["line"] == 5
assert diagnosis.diagnose("python", "", "Traceback (most recent call last):\n  "
                                        'File "main.py", line 3\nNameError: name \'math\' is not defined')[0]["kind"] == "py-name"
assert diagnosis.diagnose("c", "main.c:2:10: fatal error: implicit declaration of function 'strlen'", "")[0]["kind"] == "implicit-declaration"
assert diagnosis.symbol_missing(diagnosis.diagnose("c", "implicit declaration of function 'sqrt'", "")[0])[1] == "math.h"
assert diagnosis.explain(diags)[0].startswith("c reported")

# ---------- 8. repair: small, named, provable changes ----------
broken_c = '#include <stdio.h>\n\nint main(void) {\n    int marks[5] = {1, 2, 3, 4, 5}\n    int t = 0;\n' \
           '    for (int i = 0; i < 5; i++) { t += marks[i] }\n    printf("%d\\n", t);\n    return 0;\n}\n'
fixed = repair.repair(broken_c, "c", diagnosis.diagnose("c", "main.c:5:5: error: expected ',' or ';' before 'int'", ""))
assert fixed and fixed[0]["rule"] == "missing-semicolon" and ";" in fixed[0]["source"].split("\n")[3]
no_math = "import mathx\n\nprint(math.sqrt(4))\n".replace("mathx", "sys")
offered = repair.repair(no_math, "python", diagnosis.diagnose("python", "", 'File "main.py", line 3\n'
                                                                            "NameError: name 'math' is not defined"))
assert offered and "import math" in offered[0]["source"]
js = "function f() {\n  return 1;\n"
assert repair.repair(js, "javascript", diagnosis.diagnose("javascript", "", "SyntaxError: Unexpected end of input"))
assert repair.repair("int main(void) { return 0; }\n", "c", [{"kind": "no-main", "line": None, "message": "x"}]) == []

# ---------- 9. knowledge: only what was proved is remembered ----------
store = knowledge.Knowledge()
store.remember(ir, plan, "print(1)", {"levels": {"syntax": {"status": "passed"}}, "score": 0.9}, attempts=1)
assert store.by_signature(ir.signature(), "python")["code"] == "print(1)"
row = store.by_signature(ir.signature(), "python")
store.db.execute("UPDATE apec_solutions SET code = 'tampered' WHERE hash = ?", (row["hash"],))
assert store.by_signature(ir.signature(), "python") is None          # a changed program is not the tested one
store.lesson(ir, "missing-semicolon", "gcc complained")
assert store.lessons_for("marks_analysis")[0]["rule"] == "missing-semicolon"
assert store.stats()["lessons"] == 1

# ---------- 10. the loop: a broken program becomes a tested one ----------
answer = core.solve(MARKS)
assert answer["status"] in ("verified", "works-for-the-ask", "syntax-ok"), answer["status"]
assert answer["code"] and "PASS_MARK" in answer["code"]
assert any(a["field"] == "pass_mark" for a in answer["assumptions"])
assert answer["evidence"]["levels"]["syntax"] == "passed"
if can_run:
    assert answer["status"] == "verified" and answer["score"] > 0.9, answer["short"]
    assert all(t["verdict"] == "passed" for t in answer["tests"])

asked = core.solve(MARKS, mode="ask")
assert asked["status"] == "needs-input" and asked["code"] is None
assert any("pass mark" in q.lower() for q in asked["questions"])

if can_run:
    healed = core.solve("fix this C program", broken_c, "c")
    assert healed["status"] == "verified", healed["short"]
    assert len(healed["attempts"]) >= 2, healed["attempts"]
    assert any("repair" == e["stage"] for e in healed["trace"])
    first = healed["attempts"][0]
    assert first["tests"] < healed["attempts"][-1]["tests"]
else:
    broken_answer = core.solve("fix this python program", "print(1\n", "python")
    assert broken_answer["status"] in ("syntax-ok", "partial", "ran", "failed")
    assert broken_answer["attempts"], broken_answer["trace"]

# ---------- 11. a request nothing can write is admitted, not faked ----------
vague = core.solve("make me something nice about nothing in particular")
assert vague["status"] in ("needs-input", "not-solved", "not-planned"), vague["status"]

# ---------- 12. the API shape that pie/service.py will mount ----------
from pie.apec import api                                                     # noqa: E402
assert api.VERSION == VERSION
body = api.plan_only({"message": MARKS})
assert body["ir_valid"] and body["ir"]["family"] == "marks_analysis" and body["plan"]["algorithm"]
assert "python" in body["languages_this_recipe_writes"]
whole = json.dumps(api.stats(), sort_keys=True)
assert "execution" in whole
review = api.review({"code": "int main(void) { return 0; }\n", "language": "c", "message": "check this"})
assert review["language"] == "c" and review["levels"]["syntax"]["status"] == "passed" and "claim" in review

print(f"BWIYANDO APEC {VERSION}: OK" + ("" if can_run else "  (execution off: compiled checks skipped)"))
