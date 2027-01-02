"""Writes a teaching manual about APEC itself, in the format app.py reads (knowledge/manuals/*.md) and
as JSONL rows for the Train screen.

Every capability sentence comes from running APEC now, not from memory: which languages a recipe writes,
whether its program really compiled and passed the test cases, which routes exist. When the engine
changes, rebuild the manual and it tells the truth again.

Run:  python3 training/apec_manual.py        (writes knowledge/manuals/apec.md and apec_data/apec_manual.jsonl.gz)
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apec_common as C                                          # noqa: E402
from apec_family_prompts import REQUESTS                         # noqa: E402

from pie.apec import VERSION, api, routes                        # noqa: E402
from pie.apec.generation import emitters                         # noqa: E402
from pie.apec.intelligence import quality                        # noqa: E402
from pie.apec.ir.schema import FAMILIES                          # noqa: E402
from pie.apec.planning import algorithm_planner, task_decomposer   # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
POST = ("python3", "c", "cpp", "javascript", "sql", "html", "css")


def probe(core, family, entry, run):
    """Ask APEC to build this family in each language it claims, and keep what the tools say."""
    made, proofs = {}, {}
    ir = C.TaskIR(family=family, language=entry.get("language", "python"),
                  constraints={"count": 5, "pass_mark": 50, "max_value": 100, "precision": 2},
                  goal=entry["en"][0], raw=entry["en"][0])
    task_decomposer.decompose(ir)
    emit = emitters.FAMILY_EMITTERS.get(family)
    if not emit:
        return made, proofs
    for language, source in (emit(ir) or {}).items():
        ir.language = language
        plan = algorithm_planner.plan(ir)
        if not run:
            made[language] = "written by the recipe; not compiled here"
            continue
        report = core.gate.validate(source, language, ir, plan)
        made[language] = quality.claim(report["status"], language, report, ir)
        proofs[language] = {"status": report["status"], "levels": {k: v["status"] for k, v in report["levels"].items()},
                            "tests": f"{report['evidence']['tests_passed']}/{report['evidence']['tests_total']}",
                            "backend": report["evidence"].get("backend")}
    return made, proofs


def lines(core, run):
    """The manual entries: (english question, english answer, rw question, source, proofs)."""
    entries = []
    for family in FAMILIES:
        entry = REQUESTS.get(family)
        if not entry:
            continue
        built, proofs = probe(core, family, entry, run)
        langs = ", ".join(sorted(built)) or "no recipe writes this family yet"
        summary = "; ".join(f"{k}: {('verified' if v.get('status') in ('verified', 'works-for-the-ask') else v.get('status'))}"
                            for k, v in proofs.items()) or "not compiled on this machine"
        answer = (f"APEC handles '{family}' with the recipe in pie/apec/generation/emitters.py. "
                  f"It writes: {langs}. Planned steps: "
                  + ", ".join(task_decomposer.steps_for(C.TaskIR(family=family, language=entry.get('language', 'python'),
                                                                goal=entry["en"][0], raw=entry["en"][0]))) + ". "
                  + (f"Checked now: {summary}." if proofs else "Nothing was compiled on this machine, so this is the design, not a proof."))
        entries.append({"q_en": f"What does APEC do for a {family.replace('_', ' ')} request?", "a_en": answer,
                        "q_rw": f"APEC ikora iki ku {family.replace('_', ' ')}?", "source": f"recipe:{family}",
                        "proofs": proofs, "verification": "measured" if proofs else "unverified",
                        "built": sorted(built)})
    listed = [f"POST {p}" for p in sorted(routes.POST_ROUTES)] + [f"GET {p}" for p in sorted(routes.GET_ROUTES)]
    entries.append({"q_en": "Which routes does APEC add to PIE?",
                    "a_en": "Mounted by pie/apec/routes.py: " + ", ".join(listed) +
                            ". They need no model key. Running programs needs a jail (see INTEGRATION.md).",
                    "q_rw": "APEC yongeraho inzira zihe muri PIE?", "source": "routes", "proofs": {},
                    "verification": "derived", "built": listed})
    claims = {level: quality.claim(level, "python", {"levels": {}, "tests": []}) for level in
              ("verified", "ran", "compiled", "syntax-ok", "failed")}
    entries.append({"q_en": "What do APEC's verdict words mean?",
                    "a_en": " | ".join(f"{k}: {v}" for k, v in claims.items()),
                    "q_rw": "Amagambo APEC ikoresha mu gusobanura ibyo yagenzura asobanura iki?",
                    "source": "verdicts", "proofs": {}, "verification": "derived", "built": sorted(claims)})
    return entries


def to_markdown(entries, stats):
    out = [f"# Bwiyando APEC (version {VERSION})", "",
           "APEC plans, writes, compiles, runs, repairs and tests programs. It answers in four steps:",
           "understand the request into a task representation, ask or assume what is missing, write the "
           "program from a recipe or a verified example, then check it with real tools and report only "
           "what the checks proved.", "", "## What its recipes write, checked on this machine", ""]
    for e in entries:
        if not e["source"].startswith("recipe:"):
            continue
        out.append(f"### {e['q_en']}")
        out.append(e["a_en"])
        out.append("")
    out.append("## Routes")
    out.append(", ".join(x for e in entries if e["source"] == "routes" for x in e["built"]))
    out.append("")
    out.append("## Verdict words")
    for line in [x for x in entries if x["source"] == "verdicts"]:
        out.append(line["a_en"])
    out.append("")
    out.append(f"## Knowledge store: {stats}")
    out.append("")
    out.append("_Generated by training/apec_manual.py at engine version %s. Rebuild it after changing a recipe._" % VERSION)
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    run = os.environ.get("APEC_LOCAL_EXEC", "1") == "1" and "--no-run" not in sys.argv
    core = C.core()
    run = run and C.can_run(core)
    print(f"APEC manual build — {'compiling recipes now' if run else 'reading recipes without compiling'}")
    entries = lines(core, run)
    C.dump("apec_manual", [C.row("apec_manual", e["source"], "capability",
                                 {"lang_pair": "en-rw", "q_en": e["q_en"], "a_en": e["a_en"], "q_rw": e["q_rw"],
                                  "built": e["built"]}, e["verification"]) for e in entries])
    folder = os.path.join(HERE, "apec_data")
    with open(os.path.join(folder, "apec_manual.json"), "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=1, ensure_ascii=False)
    target = os.path.join(REPO, "knowledge", "manuals")
    os.makedirs(target, exist_ok=True)
    with open(os.path.join(target, "apec.md"), "w", encoding="utf-8") as f:
        f.write(to_markdown(entries, core.stats()))
    print(f"  wrote knowledge/manuals/apec.md ({len(entries)} entries, execution {'on' if run else 'off'})")
