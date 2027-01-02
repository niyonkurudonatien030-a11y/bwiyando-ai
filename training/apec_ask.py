"""Teaches APEC to ask instead of inventing, and to state an assumption out loud.

Two ways a request can be incomplete, both handled by APEC's own ambiguity table:
  -ask      : a value that changes the answer is missing -> the right behaviour is a question
  -assume   : the same request, allowed to continue      -> the assumption must appear in the answer

Datasets (training/apec_data/):
  apec_ask.jsonl.gz       SFT   vague request -> the question that must be asked
  apec_ask_dpo.jsonl.gz   DPO   chosen = ask / state it, rejected = invent quietly
  apec_request_variants   plain .jsonl: the same task in EN/RW/FR plus a field-removed version, so the
                          understanding stage can be replayed and measured

Run:  python3 training/apec_ask.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apec_common as C                                          # noqa: E402
from apec_family_prompts import REQUESTS, VAGUE                  # noqa: E402

from pie.apec.understanding import ambiguity_detector, intent_parser  # noqa: E402

SILENT_INVENTIONS = [
    "Uses 50 as the pass mark and never mentions it.",
    "Chooses five students because five was in an earlier example.",
    "Puts the marks in the program as fixed numbers, so nothing is read.",
    "Writes it in Python although C was asked.",
    "Prints only the average and leaves the passing out of the answer.",
]


def ask_rows():
    """Rows where the correct answer is a question."""
    out = []
    for text, field in VAGUE:
        ir = intent_parser.parse(text)
        ambiguity_detector.detect(ir)
        questions = ambiguity_detector.open_questions(ir)
        if not questions:
            continue
        answer = ("Before I write code: " + " ".join(questions) +
                  " If you prefer, I can state my assumption and continue with it written down.")
        out.append(C.row("apec_ask", f"missing-{field}", ir.family,
                         {"lang_pair": "en-en", "request": text, "missing_field": field,
                          "blocking": [q.get("field") for q in ir.unknowns if q.get("blocking")],
                          "messages": C.messages(text, answer)}, "derived"))
    for family, entry in REQUESTS.items():
        ir = intent_parser.parse(entry["en"][0], language=entry["language"])
        ambiguity_detector.detect(ir)
        blocking = [q for q in ir.unknowns if q.get("blocking")]
        for gap in blocking[:1]:
            out.append(C.row("apec_ask", f"{family}:{gap['field']}", family, {
                "lang_pair": "en-en", "request": entry["en"][0], "missing_field": gap["field"],
                "messages": C.messages(entry["en"][0], f"Before I write this: {gap['question']}")}, "derived"))
    return out


def ask_dpo(rows):
    """Same prompt: asking (chosen) against inventing quietly (rejected)."""
    out = []
    for r in rows:
        prompt = [{"role": "system", "content": C.SYSTEM}, {"role": "user", "content": r["messages"][1]["content"]}]
        chosen = r["messages"][2]["content"]
        for wrong in SILENT_INVENTIONS[:3]:
            out.append({"id": C.new_id("adpo", r["id"], wrong), "task": "apec_ask_dpo", "split": r["split"],
                        "source": r["source"], "rule": r["rule"], "verification": "derived",
                        "prompt": prompt, "chosen": chosen,
                        "rejected": json.dumps({"answer": "Here is the code.", "what_went_wrong": wrong},
                                               ensure_ascii=False)})
    return out


def variants():
    """The same task said three ways, plus a version with a required value cut out."""
    out = []
    for family, entry in REQUESTS.items():
        if family == "general":
            continue
        base = intent_parser.parse(entry["en"][0], language=entry["language"])
        ambiguity_detector.resolve(base, "assume")
        for locale in ("en", "rw", "fr"):
            line = entry[locale][0] if entry.get(locale) else None
            if not line:
                continue
            got = intent_parser.parse(line, language=entry["language"])
            out.append({"id": C.new_id("variant", family, locale), "task": "apec_request_variant", "split": "train",
                        "source": family, "rule": entry["language"], "lang_pair": f"{locale}-{entry['language']}",
                        "request": line, "gold_family": family, "seen_family": got.family,
                        "gold_ir": base.to_dict(), "seen_ir": got.to_dict(),
                        "agree": got.family == family, "lang_draft": locale != "en", "verification": "authored"})
    return out


if __name__ == "__main__":
    rows = C.split_rows(ask_rows())
    C.dump("apec_ask", rows)
    C.dump("apec_ask_dpo", C.split_rows(ask_dpo(rows)))
    path = C.dump("apec_request_variants", variants(), compress=False)
    same = sum(v["agree"] for v in variants())
    print(f"  cross-language request family kept: {same} of {len(variants())}")
    print("done")
