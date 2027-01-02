# APEC training data (generated, not hand-written)

All files in `training/apec_data/` are produced by `training/apec_*.py` from two sources only:
PIE's verified example library (`pie_engine/data/library`) and programs APEC's own recipes write.
No label comes from a model's opinion, and every row states how it was obtained.

A row's `verification` is one of:
- `measured` — a compiler, interpreter or test really ran on this machine
- `derived` — produced deterministically from the library record or the IR
- `authored` — a hand-written request in `training/apec_family_prompts.py` (Kinyarwanda/French rows carry `lang_draft: 1`)
- `syntax-only` / `ran-differently` / `unverified` — the weaker truth; do not treat these as proof

| file | kind | rows | tasks | verification |
|---|---|---|---|---|
| apec_specs.jsonl.gz | sft | 1062 | apec_ask_or_assume, apec_code_to_ir, apec_ir_to_plan, apec_request_to_ir, apec_verdict | derived:6, measured:364, unverified:692 |
| apec_family_labels.jsonl.gz | labels | 402 | apec_family | authored:138, derived:264 |
| apec_label_disagreements.jsonl | review | 131 | apec_label_review | derived:131 |
| apec_repairs.jsonl.gz | sft | 99 | apec_repair | measured:99 |
| apec_repair_dpo.jsonl.gz | dpo | 594 | apec_repair_dpo | measured:594 |
| apec_repair_eval.jsonl.gz | eval | 99 | apec_repair_eval | derived:57, measured:42 |
| apec_verdicts.jsonl.gz | sft | 38 | apec_verdict | measured:38 |
| apec_verdict_dpo.jsonl.gz | dpo | 38 | apec_verdict_dpo | measured:38 |
| apec_ask.jsonl.gz | sft | 12 | apec_ask | derived:12 |
| apec_ask_dpo.jsonl.gz | dpo | 36 | apec_ask_dpo | derived:36 |
| apec_request_variants.jsonl | eval | 51 | apec_request_variant | authored:51 |
| apec_manual.jsonl.gz | manual | 20 | apec_manual | derived:2, measured:14, unverified:4 |

Total rows: **2582**, of which **1189** carry measured evidence.

## How each file is used
- `apec_specs` — SFT (`messages`, ChatML-shaped like `ikiyando_sft.jsonl`): request → IR, code → IR, IR → plan, evidence → verdict.
- `apec_repairs` — SFT: broken code + the real tool message → diagnosis JSON + the exact correct program.
- `apec_repair_dpo`, `apec_verdict_dpo`, `apec_ask_dpo` — preference pairs in `prompt/chosen/rejected`, same shape as `ikiyando_dpo.jsonl`.
- `apec_family_labels` — supervised family/language classification plus the engine's own prediction, so it is also a report.
- `apec_repair_eval`, `apec_request_variants`, `apec_label_disagreements` — held-out material for measuring the engine (not for training).
- `apec_manual` — capability answers, in `knowledge/manuals/apec.md` form, describing what recipes pass *right now*.

## Reproduce
```bash
python3 training/apec_gen.py      # specs + family labels + disagreements
python3 training/apec_repairs.py  # fault injection against real compilers
python3 training/apec_ask.py      # ask-instead-of-guessing rows
python3 training/apec_manual.py   # capability manual from live runs
python3 training/apec_audit.py    # per-family precision/recall of the current engine
python3 training/apec_verify.py --card   # this card, and the checks behind it
```

## Limits worth knowing
- The library is 264 records, C-heavy (197 C, 43 Python), so family coverage is uneven: families like `matrix`,
  `unit_converter` and `oop_class` have few real programs behind them.
- Only programs whose record declares an expected output are executed; the rest are labelled `derived`/`unverified`.
- Compiler wording depends on the installed toolchain, so repair rows name the version of gcc/node used when they are built.
- Kinyarwanda and French request phrasings are drafts: a speaker must read them before they train a model.

