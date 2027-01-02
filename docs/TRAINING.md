# Training APEC: what there is to learn, and how it learns

APEC gets better in two places at once. This is the honest version of "training him" for a system with no
GPU in the loop — the second one is what runs every day, the first one is what you bank for later.

## Loop 1 — runtime learning, no model, works today

| Where | File | What it stores | When it writes |
|---|---|---|---|
| Verified solutions | `pie/apec/intelligence/knowledge.py` → SQLite `APEC_KNOWLEDGE_DB` | signature, IR, plan, code, gate levels, score, attempts | every time a program passes the gate |
| Lessons | same table set, `apec_lessons` | family, language, diagnosis kind, the tool's message | every unrepaired failure and every repair that did not help |

That is the whole loop: after N visits, common school tasks hit a program that was already compiled and
tested, and the answer arrives faster. Nothing is trusted from memory: a remembered program is replayed
through the gate, and if its code is not the code that was tested (hash mismatch) it is refused.

```bash
python3 -m pie.apec --stats          # solutions, lessons, average score by language
```

## Loop 2 — data you can bank for a real model

`training/apec_*.py` build datasets out of two trusted sources: **PIE's verified example library**
(264 records with title/description/keywords/difficulty/stdin/expected_output) and **programs APEC's recipes
write** (which can be compiled and run). Every row carries `verification: measured | derived | authored |
syntax-only | unverified`, and the builders refuse to invent labels:

1. **`apec_specs`** — request → IR, code → IR, IR → plan, evidence → verdict sentence. This is the middle
   layer your design called for: the model learns the task representation, not just code text.
2. **`apec_repairs` / `apec_repair_dpo`** — a correct program, one injected fault, **the real compiler
   message**, and the one true fix (the original). Rejected sides are the tempting wrong moves: deleting
   the reported line, calling an error a warning, moving punctuation to the end of the file, claiming
   success without recompiling.
3. **`apec_verdicts` / `apec_verdict_dpo`** — gate levels + test counts → the honest sentence. The rejected
   side is always the overclaim ("yes, fully tested"). This is what stops a fine-tuned model from
   pretending.
4. **`apec_ask` / `apec_ask_dpo`** — a request missing a critical value → the question that must be asked
   ("What is the pass mark?"). Rejected: inventing 50 quietly. This is the behaviour from your note.
5. **`apec_family_labels`** — family and language labels for the classifier, with the engine's own
   prediction beside every label, and **`apec_label_disagreements`** = the misses to fix next.
6. **`apec_manual`** → `knowledge/manuals/apec.md` — a capability manual generated from live runs, so the
   assistant can answer "what does PIE do for matrices?" with what is true today.

```bash
python3 training/apec_gen.py           # specs + labels + disagreements
python3 training/apec_repairs.py       # fault injection against real compilers
python3 training/apec_ask.py           # ask-instead-of-guessing rows
python3 training/apec_manual.py        # capability manual from live runs
python3 training/apec_audit.py         # per-family precision / recall / F1 of the current engine
python3 training/apec_verify.py --card # checks every row, then writes apec_data/DATA_CARD.md
```

Row shapes follow your existing files: `messages` like `ikiyando_sft.jsonl`, `prompt/chosen/rejected` like
`ikiyando_dpo.jsonl`, plus `task/split/source/rule`. `training/finetune_colab.py` reads `json.loads(line)["messages"]`,
so the SFT files drop into that pipeline; `training/evaluate.py` reads `question/choices/answer_index`, which
is what `apec_repair_eval` and `apec_family_labels` are shaped to extend later.

## What the last run showed (real numbers, this machine)

- 18/18 family assertions in a hand list after correcting `FAMILY_RULES` from the label file
  (`primes` needed a bare singular "prime", `matrices` plural, SQL was winning on the lone word "records",
  and `binary search` was being read as `number_base`).
- Repair coverage measured on injected faults: APEC's own repair engine fixed **42 of the 99** faults that
  a tool actually reported. The rest are written as `apec_repair_eval` rows — that file is the target list
  for new repair rules, and it is data for DPO rather than proof of ability.
- The label audit exposed `requirement_extractor.quantities()` over-reach: it pulled a `count` out of
  words like "three-digit" and "short integer". That is why some IRs claim a count the person never gave;
  those rows are marked `derived`, and tightening it is the next fix.

## Deliberate limits

- Kinyarwanda and French request phrasings are drafts (`lang_draft: 1`), the same way your Kirundi lines are
  drafts. A fluent speaker must read them before they train words.
- Only 3 of 264 library records carry `stdin`, so behavioural labels for interactive programs are
  measured only when APEC supplies its own sample input; otherwise the row says `syntax-only`.
- The library is C-heavy (197 C, 43 Python, 7 JS, 6 C++, 4 SQL), so `matrix`, `unit_converter`, `oop_class`
  and `file_records` have thin coverage. Adding programs there adds labels — the fastest way to grow this
  data set is writing more verified examples, not generating text.
- No dataset asks a model to certify correctness. Certification stays with the compilers and the gate, so a
  fine-tuned model can be fluent without being allowed to lie.
