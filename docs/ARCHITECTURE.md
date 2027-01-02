# APEC architecture

## The one data structure everything shares

```python
TaskIR(family, language, title, goal, inputs, operations, constraints,
       outputs, assumptions, unknowns, features, locale, key, raw)
```

Every engine reads and writes this object, and every claim in the final answer is traceable to it:

- `constraints` — what the person said (or what was assumed with a reason)
- `unknowns` — what the person did **not** say, with a question and whether it blocks coding
- `assumptions` — the unknowns that were allowed to be filled, each with `source` and `reason`
- `operations` — the plan's steps, which are also the test list's backbone
- `signature()` — a hash of family+language+inputs+operations+constraints+outputs+features: the key
  of the verified-solution store, so the same task finds the same proven program

## Engines, and the files that hold them

| # | Engine | Files | Contract |
|---|---|---|---|
| 1 | Task understanding | `understanding/intent_parser.py` | sentence → `TaskIR`. Language, locale and intent come from PIE's own word tables (`pie/builtin/natural.py`), family from a rule list |
| 1b | Requirement extraction | `understanding/requirement_extractor.py` | counts, pass mark, scale, file/table names, requested features, where input comes from |
| 2 | Ambiguity detection | `understanding/ambiguity_detector.py` | `GAPS` table per field: default, question, whether a wrong guess would change the answer |
| 3 | Decomposition | `planning/task_decomposer.py` | `FAMILY_STEPS` + feature additions (`menu`, `file_output`, `join`) → ordered, de-duplicated operations |
| 3b | Algorithm planning | `planning/algorithm_planner.py` | algorithm, data structures, complexity, an invariant, the edge-case list, the normal case |
| 3c | Dependency planning | `planning/dependency_planner.py` | files, headers/imports the code really uses, toolchain presence, warnings (e.g. `-lm`) |
| 4 | Code generation | `generation/emitters.py` (recipes), `generation/builder.py` (what to try), `generation/samples.py` (reference oracle) | IR → source. Priority: your code → verified store → recipe → closest verified example → optional model draft |
| 5 | Validation | `validation/gate.py`, `validation/test_engine.py`, `validation/backends.py` | six levels, each with the tool output kept as evidence |
| 6 | Diagnosis | `intelligence/diagnosis.py` | real compiler/interpreter text → `{kind, line, message, confidence}`; 22 rules, verified at import |
| 6b | Repair | `intelligence/repair.py` | only changes the tool's message names: add `;`, add the missing `#include`, add `import math`, close blocks that are provably open, un-tab, add the missing `:` |
| 7 | Quality | `intelligence/quality.py` | `verdict`, `score`, and `claim()` — the sentence that cannot exceed the evidence |
| 7b | Knowledge | `intelligence/knowledge.py` | SQLite: solutions with their evidence (integrity-checked by hash on read), and lessons from failures |
| — | Orchestration | `orchestration/controller.py`, `feedback_loop.py`, `trace.py` | the loop, its stopping rules, and the record of what happened |

## The loop, in code terms

```python
for source in best_first_sources:                 # builder.first_attempts()
    report = gate.validate(source.code, ...)      # 6 levels, real tools
    best   = better(best, report)
    while needs_work(report) and budget_left():
        diagnostics = diagnose(report.evidence)   # the tool's own words
        options     = repair(current_code, diagnostics)
        trial       = gate.validate(options[0].source, ...)
        action      = after_repair(current, trial)  # accept | continue | revert
        current     = trial if action != "revert" else current
```

Three details make this engineering rather than theatre:

1. **`after_repair`** accepts a change only when a check that previously failed now passes, or when
   the failure set genuinely moved (the old error is gone). Otherwise the earlier program comes back
   and the failed idea is recorded as a lesson.
2. **`needs_work`** distinguishes "failed" from "not attempted". If nothing could run, APEC does not
   spin uselessly repairing a program that was never compiled — it reports `syntax-ok` and says why.
3. **Budget** is bounded (`max_attempts`, default 4, max 8) and each attempt is in the trace with the
   number of tests that passed at that moment.

## What is deliberately *not* here

- **No reasoning model.** Deterministic rules write the programs APEC claims to solve. Where the
  request is outside every recipe, APEC says so, or asks a model for a *draft* and then tests it.
- **No server-side execution by default.** Your rule "programs are never run on this server" stands:
  execution needs a jail that proves it works (`NamespaceSandbox.probe()`), else nothing runs.
- **No trust in cached answers.** A stored program is replayed through the gate. If the code on disk
  is not the code that was tested (hash mismatch), the store refuses to return it.
- **No silent assumption.** Anything filled in appears in `assumptions` and in the answer text.

## How the answer reads

```
status    verified | works-for-the-ask | ran | compiled | syntax-ok | partial | failed
claim     "This python program was compiled and run, and it printed the answer your request
           asks for (7 of 7 cases passed, 1 attempt)."
short     syntax yes | compiled n/a | ran yes | answer yes | bad input yes | unsafe calls yes
evidence  {levels: {...}, backend: "linux-namespaces", unproved: [...], cases: 7}
attempts  [{source: "your code", status: "failed", tests: 0},
           {source: "your code + missing-semicolon", status: "failed", tests: 0},
           {source: "your code + missing-semicolon", status: "verified", tests: 4}]
trace     [{stage: "diagnose", message: "c reported a missing-semicolon on line 5: ..."}]
```
