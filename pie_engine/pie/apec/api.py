"""HTTP-shaped functions, ready to mount inside PIE's own Service. They return plain dicts and
raise ValueError for bad input, which is exactly how pie/service.py already behaves."""
import os

from pie.apec import Apec, VERSION
from pie.apec.generation import emitters
from pie.apec.intelligence import diagnosis, knowledge as knowledge_module
from pie.apec.ir import validator as ir_validator
from pie.apec.planning import algorithm_planner, dependency_planner, task_decomposer
from pie.apec.understanding import ambiguity_detector, intent_parser
from pie.apec.validation import gate as gate_module

_core = None


def core():
    global _core
    if _core is None:
        db = os.environ.get("APEC_KNOWLEDGE_DB")          # a path keeps verified programs between runs
        _core = Apec(gate=gate_module.Gate(allow_local=os.environ.get("APEC_LOCAL_EXEC") == "1"),
                     knowledge=knowledge_module.Knowledge(db or None),
                     use_model=os.environ.get("APEC_USE_MODEL") == "1")
    return _core


def _text(body, key, limit=20_000, required=True):
    value = body.get(key, "")
    if not isinstance(value, str):
        raise ValueError(f"{key} must be text")
    if required and not value.strip():
        raise ValueError(f"{key} is required")
    if len(value) > limit:
        raise ValueError(f"{key} is too long")
    return value


def solve(body):
    return core().solve(prompt=_text(body, "message", required=False) or _text(body, "prompt", required=False),
                        code=body.get("code") or "", language=body.get("language"),
                        mode=body.get("mode", "assume"), run=body.get("run") is not False)


def review(body):
    """Check somebody's code without trying to rewrite it."""
    code = _text(body, "code", 100_000)
    c = core()
    ir = intent_parser.parse(_text(body, "message", required=False), code, body.get("language"))
    language = ir.language if code else (body.get("language") or ir.language)
    task_decomposer.decompose(ir)
    plan = algorithm_planner.plan(ir)
    report = c.gate.validate(code, language, ir, plan, run=body.get("run") is not False)
    tool = report.get("evidence", {})
    return {"language": language, "status": report["status"], "short": gate_module.short(report),
            "levels": report["levels"], "tests": report["tests"], "findings": report["findings"],
            "diagnosis": diagnosis.explain(diagnosis.diagnose(language, tool.get("compile_output", ""),
                                                              tool.get("stderr", ""), report["findings"])),
            "claim": _claim(report, language)}


def _claim(report, language):
    from pie.apec.intelligence import quality
    return quality.claim(quality.verdict(report), language, report)


def plan_only(body):
    """Show the understanding and the plan. Useful in class: the person sees the task written down."""
    ir = intent_parser.parse(_text(body, "message"), "", body.get("language"))
    ambiguity_detector.detect(ir)
    task_decomposer.decompose(ir)
    plan = algorithm_planner.plan(ir)
    ok, findings = ir_validator.check(ir.to_dict())
    return {"ir": ir.to_dict(), "plan": plan, "questions": ir.questions(),
            "dependencies": dependency_planner.dependencies(ir), "ir_valid": ok, "ir_findings": findings,
            "languages_this_recipe_writes": recipe_languages(ir.family)}


def recipe_languages(family):
    """Which languages a recipe really writes, by asking it."""
    emit = emitters.FAMILY_EMITTERS.get(family)
    if emit is None:
        return []
    from pie.apec.ir.schema import TaskIR
    try:
        return sorted((emit(TaskIR(family=family, language="python")) or {}).keys())
    except Exception:
        return []


def stats(query=None):
    return {"version": VERSION, "backend": core().gate.backend.name if core().gate.backend else None,
            "execution": core().gate.backend is not None, "knowledge": core().stats()}


def recall(body):
    """What APEC has already verified for a similar task (and what it learned from failing)."""
    ir = intent_parser.parse(_text(body, "message"), "", body.get("language"))
    store = core().knowledge
    return {"signature": ir.signature(),
            "verified": [dict(r, code=r["code"][:400] + "…") for r in store.similar(ir.family, ir.language, 5)],
            "lessons": store.lessons_for(ir.family, ir.language)}
