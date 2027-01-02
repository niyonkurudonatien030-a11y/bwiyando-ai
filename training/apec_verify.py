"""Checks the APEC datasets and writes their data card.

Every file is read back from disk and tested for the things that break training runs: a row without an
answer, an embedded JSON string that does not parse, a DPO pair whose chosen and rejected sides are
identical, a split that is missing, a row whose verification word is not one of the four allowed ones.

Run:  python3 training/apec_verify.py --card      (--card also rewrites apec_data/DATA_CARD.md)
"""
import collections
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "apec_data")

VERIFICATION_WORDS = {"measured", "derived", "authored", "unverified", "syntax-only", "ran-differently"}

FILES = {
    "apec_specs.jsonl.gz": ("sft", ["apec_request_to_ir", "apec_code_to_ir", "apec_ir_to_plan", "apec_verdict", "apec_ask_or_assume"], ["messages"]),
    "apec_family_labels.jsonl.gz": ("labels", None, ["request", "family", "predicted", "language"]),
    "apec_label_disagreements.jsonl": ("review", None, ["request", "gold", "predicted"]),
    "apec_repairs.jsonl.gz": ("sft", ["apec_repair"], ["messages", "input"]),
    "apec_repair_dpo.jsonl.gz": ("dpo", ["apec_repair_dpo"], ["prompt", "chosen", "rejected"]),
    "apec_repair_eval.jsonl.gz": ("eval", ["apec_repair_eval"], ["broken", "gold", "tool_output"]),
    "apec_verdicts.jsonl.gz": ("sft", ["apec_verdict"], ["messages"]),
    "apec_verdict_dpo.jsonl.gz": ("dpo", ["apec_verdict_dpo"], ["prompt", "chosen", "rejected"]),
    "apec_ask.jsonl.gz": ("sft", ["apec_ask"], ["messages"]),
    "apec_ask_dpo.jsonl.gz": ("dpo", ["apec_ask_dpo"], ["prompt", "chosen", "rejected"]),
    "apec_request_variants.jsonl": ("eval", None, ["request", "gold_ir", "seen_ir"]),
    "apec_manual.jsonl.gz": ("manual", ["apec_manual"], ["q_en", "a_en", "q_rw"]),
}


def load(name):
    path = os.path.join(DATA, name)
    if not os.path.exists(path):
        return None
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def pair_text(value):
    if isinstance(value, list):
        return " ".join(str(v.get("content", v)) for v in value)
    return str(value)


def check(name, kind, tasks, fields):
    rows = load(name)
    problems = []
    if rows is None:
        return {"file": name, "rows": 0, "status": "MISSING", "problems": ["file not built"]}
    ids = collections.Counter(r.get("id") for r in rows)
    for i, r in enumerate(rows):
        for field in ("id", "task", "split", "source", "verification") + tuple(fields or ()):
            if field not in r or r[field] in (None, "", []):
                if not (field == "source" and r.get("source", "") == ""):
                    problems.append(f"row {i}: '{field}' missing or empty")
        if r.get("verification") not in VERIFICATION_WORDS:
            problems.append(f"row {i}: verification '{r.get('verification')}' is not one of {sorted(VERIFICATION_WORDS)}")
        if tasks and r.get("task") not in tasks:
            problems.append(f"row {i}: unexpected task '{r.get('task')}'")
        for blob in ("ir", "plan", "diagnosis", "grade", "gold_ir", "seen_ir"):
            if isinstance(r.get(blob), str):
                try:
                    json.loads(r[blob])
                except ValueError:
                    problems.append(f"row {i}: {blob} is not valid JSON")
        if kind == "manual":
            if not r.get("a_en", "").strip() or not r.get("q_en", "").strip():
                problems.append(f"row {i}: a manual entry needs both questions and an answer")
        if kind == "sft":
            msgs = r.get("messages") or []
            if len(msgs) != 3 or msgs[-1]["role"] != "assistant" or not pair_text(msgs[-1]["content"]).strip():
                problems.append(f"row {i}: messages must be system/user/assistant with an assistant answer")
        if kind == "dpo":
            if pair_text(r.get("chosen")) == pair_text(r.get("rejected")):
                problems.append(f"row {i}: chosen and rejected are identical")
            if not r.get("chosen") or not r.get("rejected"):
                problems.append(f"row {i}: DPO row needs both sides")
        if r.get("split") not in ("train", "valid", "test"):
            problems.append(f"row {i}: split '{r.get('split')}' is not train/valid/test")
    repeats = [k for k, v in ids.items() if v > 1]
    if repeats:
        problems.append(f"{len(repeats)} ids are repeated (first: {repeats[0]})")
    by_task = dict(collections.Counter(r["task"] for r in rows))
    by_verif = dict(collections.Counter(r["verification"] for r in rows))
    return {"file": name, "kind": kind, "rows": len(rows), "tasks": by_task, "verification": by_verif,
            "status": "OK" if not problems else f"{len(problems)} problems", "problems": problems[:12]}


def main(write_card):
    report = [check(name, kind, tasks, fields) for name, (kind, tasks, fields) in FILES.items()]
    total = sum(r["rows"] for r in report)
    print(f"{'file':34}{'rows':>7}  status")
    for r in report:
        print(f"{r['file']:34}{r['rows']:>7}  {r['status']}")
        for problem in r["problems"][:4]:
            print(f"      - {problem}")
    print(f"\ntotal rows: {total}")
    measured = sum(r.get("verification", {}).get("measured", 0) for r in report)
    print(f"rows carrying measured evidence: {measured} ({measured / max(total, 1):.0%})")
    if write_card:
        with open(os.path.join(DATA, "DATA_CARD.md"), "w", encoding="utf-8") as f:
            f.write(card(report, total, measured))
        print(f"wrote {os.path.relpath(os.path.join(DATA, 'DATA_CARD.md'), HERE)}")
    bad = [r for r in report if r["status"].endswith("problems") or r["status"] == "MISSING"]
    return 1 if bad else 0


def card(report, total, measured):
    lines = ["# APEC training data (generated, not hand-written)", "",
             "All files in `training/apec_data/` are produced by `training/apec_*.py` from two sources only:",
             "PIE's verified example library (`pie_engine/data/library`) and programs APEC's own recipes write.",
             "No label comes from a model's opinion, and every row states how it was obtained.", "",
             "A row's `verification` is one of:",
             "- `measured` — a compiler, interpreter or test really ran on this machine",
             "- `derived` — produced deterministically from the library record or the IR",
             "- `authored` — a hand-written request in `training/apec_family_prompts.py` (Kinyarwanda/French rows carry `lang_draft: 1`)",
             "- `syntax-only` / `ran-differently` / `unverified` — the weaker truth; do not treat these as proof", "",
             "| file | kind | rows | tasks | verification |", "|---|---|---|---|---|"]
    for r in report:
        lines.append(f"| {r['file']} | {r.get('kind', '-')} | {r['rows']} | "
                     f"{', '.join(sorted(r.get('tasks', {}))) or '-'} | {', '.join(f'{k}:{v}' for k, v in sorted(r.get('verification', {}).items())) or '-'} |")
    lines += ["", f"Total rows: **{total}**, of which **{measured}** carry measured evidence.", "",
              "## How each file is used",
              "- `apec_specs` — SFT (`messages`, ChatML-shaped like `ikiyando_sft.jsonl`): request → IR, code → IR, IR → plan, evidence → verdict.",
              "- `apec_repairs` — SFT: broken code + the real tool message → diagnosis JSON + the exact correct program.",
              "- `apec_repair_dpo`, `apec_verdict_dpo`, `apec_ask_dpo` — preference pairs in `prompt/chosen/rejected`, same shape as `ikiyando_dpo.jsonl`.",
              "- `apec_family_labels` — supervised family/language classification plus the engine's own prediction, so it is also a report.",
              "- `apec_repair_eval`, `apec_request_variants`, `apec_label_disagreements` — held-out material for measuring the engine (not for training).",
              "- `apec_manual` — capability answers, in `knowledge/manuals/apec.md` form, describing what recipes pass *right now*.", "",
              "## Reproduce",
              "```bash", "python3 training/apec_gen.py      # specs + family labels + disagreements",
              "python3 training/apec_repairs.py  # fault injection against real compilers",
              "python3 training/apec_ask.py      # ask-instead-of-guessing rows",
              "python3 training/apec_manual.py   # capability manual from live runs",
              "python3 training/apec_audit.py    # per-family precision/recall of the current engine",
              "python3 training/apec_verify.py --card   # this card, and the checks behind it", "```", "",
              "## Limits worth knowing",
              "- The library is 264 records, C-heavy (197 C, 43 Python), so family coverage is uneven: families like `matrix`,",
              "  `unit_converter` and `oop_class` have few real programs behind them.",
              "- Only programs whose record declares an expected output are executed; the rest are labelled `derived`/`unverified`.",
              "- Compiler wording depends on the installed toolchain, so repair rows name the version of gcc/node used when they are built.",
              "- Kinyarwanda and French request phrasings are drafts: a speaker must read them before they train a model.", ""]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main("--card" in sys.argv))
