"""The controller: seven engines, one shared task representation, one controlled feedback loop.

    understand -> ask or assume -> plan -> write -> validate -> diagnose -> repair -> judge -> remember

The loop is bounded, and every claim in the answer comes from what the validators really reported.
"""
from pie.apec.generation import builder
from pie.apec.intelligence import diagnosis, knowledge as knowledge_module, quality, repair as repair_module
from pie.apec.ir import validator as ir_validator
from pie.apec.orchestration import feedback_loop
from pie.apec.orchestration.trace import Trace
from pie.apec.planning import algorithm_planner, dependency_planner, task_decomposer
from pie.apec.understanding import ambiguity_detector, intent_parser
from pie.apec.validation import gate as gate_module, test_engine

MAX_ATTEMPTS = 4


class Apec:
    def __init__(self, gate=None, knowledge=None, orchestrator=None, use_model=False,
                 max_attempts=MAX_ATTEMPTS, allow_local=None):
        self.use_model = use_model
        self.max_attempts = max(1, min(int(max_attempts), 8))
        if allow_local is None:
            import os
            allow_local = os.environ.get("APEC_LOCAL_EXEC") == "1"
        self.gate = gate or gate_module.Gate(allow_local=allow_local)
        self.knowledge = knowledge if knowledge is not None else knowledge_module.Knowledge()
        self.orchestrator = orchestrator

    # -- one request ----------------------------------------------------------
    def solve(self, prompt="", code="", language=None, mode="assume", run=True, remember=True):
        trace = Trace()
        ir = intent_parser.parse(prompt, code, language)
        trace.add("understand", f"{ir.family} in {ir.language}: {ir.title}",
                  {"inputs": ir.inputs, "constraints": ir.constraints, "outputs": ir.outputs})
        ambiguity_detector.resolve(ir, mode)
        questions = [] if ambiguity_detector.reviewing(ir) else ambiguity_detector.open_questions(ir)
        if questions:
            trace.add("ask", "the request leaves out something that changes the answer")
            asked = _ask_text(ir, questions)
            return {"status": "needs-input", "solved": False, "score": 0.0, "short": "nothing written yet",
                    "claim": "I asked first, because a value you did not give would change the whole answer.",
                    "questions": questions, "ir": ir.to_dict(), "language": ir.language, "code": None,
                    "plan": None, "steps": [], "tests": [], "findings": [], "attempts": [],
                    "assumptions": ir.assumptions, "trace": trace.as_list(), "reply": asked,
                    "answer": asked, "evidence": {"levels": {}, "unproved": list(gate_module.LEVELS),
                                                  "cases": 0, "backend": None}}
        steps = task_decomposer.decompose(ir)
        plan = algorithm_planner.plan(ir)
        trace.add("decompose", " -> ".join(s["name"] for s in steps))
        trace.add("plan", f"{plan['algorithm']}; {plan['complexity']}; must survive: "
                          + ", ".join(c["name"] for c in plan["edge_cases"]) if plan["edge_cases"] else plan["algorithm"])
        ok, ir_findings = ir_validator.check(ir.to_dict())
        if not ok:
            trace.add("plan", "the task representation is incomplete: "
                      + "; ".join(f["message"] for f in ir_findings if f["level"] == "error")[:300])
        if not ok:
            return self._bad_plan(ir, plan, deps, steps, cases, ir_findings, trace)
        cases = test_engine.cases(ir, plan)
        deps = dependency_planner.dependencies(ir, code)
        if deps["toolchain"].get("binary") and not deps["toolchain"]["present"] and ir.language in ("c", "cpp", "javascript"):
            trace.add("toolchain", f"{deps['toolchain']['binary']} is not installed here, so nothing can be compiled")

        attempts, best, spent = [], None, 0
        sources = builder.first_attempts(ir, plan, cases, given_code=code, knowledge=self.knowledge,
                                        orchestrator=self.orchestrator, use_model=self.use_model)
        for entry in sources:
            if not entry.get("code"):
                trace.add("generate", "no source available: " + entry.get("note", "nothing matched"))
                continue
            spent += 1
            trace.add("generate", f"try {entry['source']} ({len(entry['code'])} characters)")
            report = self._attempt(ir, plan, entry, run)
            attempts.append(report)
            best = report if best is None else (report if feedback_loop.is_better(report, best) else best)
            if report["status"] in feedback_loop.GOOD:
                break
            if feedback_loop.needs_work(report):
                best = self._repair_loop(ir, plan, entry, report, attempts, best, trace, run, spent)
            if best["status"] in feedback_loop.GOOD:
                break
        trace.add("validate", gate_module.short(best) if best else "nothing was written")
        result = self._finish(ir, plan, deps, steps, cases, best, attempts, trace, remember, mode)
        return result

    # -- one program, fully checked ------------------------------------------
    def _attempt(self, ir, plan, entry, run):
        report = self.gate.validate(entry["code"], ir.language, ir, plan, run=run)
        report["source"] = entry["source"]
        report["note"] = entry["note"]
        report["code"] = entry["code"]
        report["diagnostics"] = self._diagnose(report)
        return report

    # -- diagnose, repair, prove the repair helped ----------------------------
    def _repair_loop(self, ir, plan, entry, report, attempts, best, trace, run, spent):
        current, code = report, entry["code"]
        tried = {report.get("code", entry["code"])}
        for round_number in range(1, self.max_attempts + 1):
            if spent >= self.max_attempts:
                trace.add("repair", f"the budget of {self.max_attempts} attempts is used up")
                break
            diagnostics = self._diagnose(current)
            offered = repair_module.repair(code, ir.language, diagnostics)
            if diagnostics and round_number == 1:
                words = diagnosis.explain(diagnostics)
                trace.add("diagnose", (words[0] if words else "the tool reported a failure"),
                          {"count": len(diagnostics), "repairable": [o["rule"] for o in offered]})
            if not offered:
                for d in diagnostics[:3]:
                    self.knowledge.lesson(ir, d["kind"], d["message"])
                if round_number == 1:
                    trace.add("repair", "the failure has no safe automatic fix; it is reported as it is")
                break
            improved = None
            for option in offered:
                if spent >= self.max_attempts or option["source"] in tried:
                    continue
                tried.add(option["source"])
                spent += 1
                trial = self._attempt(ir, plan, {"source": f"{entry['source']} + {option['rule']}",
                                                "code": option["source"], "note": option["reason"]}, run)
                attempts.append(trial)
                trace.add("repair", f"{option['rule']} (round {round_number}): tests "
                                    f"{trial['evidence']['tests_passed']}/{trial['evidence']['tests_total']} against "
                                    f"{current['evidence']['tests_passed']}/{current['evidence']['tests_total']}")
                choice = feedback_loop.after_repair(current, trial)
                if choice in ("accept", "continue"):
                    improved = trial
                    break
                self.knowledge.lesson(ir, option["rule"], trial.get("note", "the change did not help"))
            if improved is None:
                trace.add("repair", "the change made nothing better, so the earlier program is kept")
                break
            current = improved
            best = current if feedback_loop.is_better(current, best) else best
            code = current["code"]
            if current["status"] in feedback_loop.GOOD:
                trace.add("repair", f"the program passes now, after {round_number} repair round(s)")
                break
        return best

    def _diagnose(self, report):
        evidence = report.get("evidence", {})
        return diagnosis.diagnose(report["language"], evidence.get("compile_output", ""),
                                  evidence.get("stderr", ""), report.get("findings", []))

    # -- the answer -----------------------------------------------------------
    def _finish(self, ir, plan, deps, steps, cases, best, attempts, trace, remember, mode):
        if best is None:
            return self._nothing_written(ir, plan, deps, steps, trace)
        levels = best.get("levels", {})
        if best["status"] in feedback_loop.GOOD:
            if remember:
                self.knowledge.remember(ir, plan, best["code"], {"levels": levels, "score": quality.score(best)},
                                        attempts=len(attempts))
        else:
            for f in best.get("findings", [])[:3]:
                if f.get("level") in ("error", "security"):
                    self.knowledge.lesson(ir, "unrepaired", f["message"])
        judged = quality.summary(best, ir, attempts=len(attempts))
        unproved = [name for name, state in judged["proved"].items() if state in ("failed", "not-attempted")]
        return {
            "status": judged["verdict"], "score": judged["score"], "claim": judged["claim"],
            "reply": _reply(ir, best, judged, mode), "code": best["code"], "language": ir.language,
            "files": deps["files"], "steps": [s["name"] for s in steps], "plan": plan,
            "ir": ir.to_dict(), "assumptions": ir.assumptions, "questions": [],
            "tests": best.get("tests", []), "findings": quality.findings_to_show(best),
            "diagnosis": diagnosis.explain(diagnosis.diagnose(ir.language,
                                                              best.get("evidence", {}).get("compile_output", ""),
                                                              best.get("evidence", {}).get("stderr", ""),
                                                              best.get("findings", []))) if best["status"] not in feedback_loop.GOOD else [],
            "attempts": [{"source": a.get("source"), "status": a["status"], "score": quality.score(a),
                          "tests": a["evidence"]["tests_passed"], "of": a["evidence"]["tests_total"]}
                         for a in attempts],
            "evidence": {"backend": levels.get("executed", {}).get("backend") or best["evidence"].get("backend"),
                         "levels": {k: v.get("status") for k, v in levels.items()},
                         "unproved": unproved, "cases": len(cases), "language": ir.language},
            "short": gate_module.short(best), "trace": trace.as_list(), "solved": judged["verdict"] in feedback_loop.GOOD,
        }

    def _bad_plan(self, ir, plan, deps, steps, cases, ir_findings, trace):
        """The task representation itself was wrong, so no code was written. Say what is missing."""
        errors = [f["message"] for f in ir_findings if f["level"] == "error"]
        return {"status": "not-planned", "solved": False, "score": 0.0,
                "reply": "I could not turn this request into a task I can build and test:\n"
                         + "\n".join(f"- {m}" for m in errors[:6])
                         + "\nAdd the language and what the program must print, and I can plan it.",
                "claim": "Nothing was written: the task was not defined well enough to plan.",
                "code": None, "language": ir.language, "files": deps["files"], "steps": [s["name"] for s in steps],
                "plan": plan, "ir": ir.to_dict(), "ir_findings": ir_findings, "assumptions": ir.assumptions,
                "questions": ir.questions(), "tests": [], "findings": [], "attempts": [],
                "short": "planning failed", "evidence": {"levels": {}, "unproved": list(gate_module.LEVELS),
                                                          "cases": len(cases), "backend": None},
                "trace": trace.as_list()}

    def _nothing_written(self, ir, plan, deps, steps, trace):
        advice = ("I can plan this task but I cannot write it reliably without guessing. I can: "
                  + ", ".join(sorted(set(dependency_planner.project_files(ir))))
                  + "\nSay the word and I will ask a model for a draft and then test it here.")
        return {"status": "not-solved", "solved": False, "reply": advice, "score": 0.0,
                "claim": quality.claim("failed", ir.language, {"levels": {}, "tests": []}, ir),
                "code": None, "language": ir.language, "files": deps["files"], "plan": plan, "steps": [s["name"] for s in steps],
                "ir": ir.to_dict(), "assumptions": ir.assumptions, "questions": ir.questions(),
                "tests": [], "findings": [], "attempts": [], "short": "nothing was written",
                "evidence": {"levels": {}, "unproved": list(gate_module.LEVELS), "cases": 0, "backend": None},
                "trace": trace.as_list()}

    def stats(self):
        return self.knowledge.stats()


def _ask_text(ir, questions):
    said = [f"Assuming {a['field']} = {a['value']}" for a in ir.assumptions[:4]]
    return ("Before I write code, two things in your request would change the answer:\n"
            + "\n".join(f"- {q}" for q in questions)
            + ("\n\nI could also state my own assumptions (" + "; ".join(said) + ") and show you the code." if said else ""))


def _reply(ir, best, judged, mode):
    head = f"{judged['claim']}"
    assumptions = [f"{a['field']} = {a['value']} ({a['reason']})" for a in ir.assumptions]
    if assumptions and mode == "assume":
        head += "\nI assumed: " + "; ".join(assumptions[:4]) + "."
    return head
