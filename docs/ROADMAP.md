# Roadmap: where APEC goes from 0.1

Your note set the stages. Here they are, with what this package already covers and what is left.

## Stage 1 — foundation (done)

- `TaskIR`, its validator, the gap table, `ask` vs `assume`.
- Understanding reuses PIE's Kinyarwanda / French / Swahili word tables, so a request in Kinyarwanda
  plans the same IR as the English one.
- **Left:** more families (matrix, sorting variants, string cases); Kinyarwanda quantity words beyond
  the current list; extracting two tasks from one long message (currently the first).

## Stage 2 — planning (done)

- Ordered operations, algorithm choice, complexity, invariants, edge-case list, files and toolchain.
- **Left:** cost-aware choices (array vs file when n is large); multi-file project planning; a planner
  that reads the *person's* own code and matches their style instead of APEC's.

## Stage 3 — generation (partly)

- 14 families × python/c/cpp/javascript (+ sql). Each program refuses bad input, handles empty input,
  and prints the assumption in a comment where one was made.
- **Left:** more languages, in priority order: Java, C#, TypeScript, PHP, R, MATLAB/Octave (you already
  have Kubara for `.m`), Assembly for teaching, and Verilog for the digital-design work in
  `pie_engine/data/library/python/own/quine-mccluskey.py` and `ce-design.py`. Each new language costs
  exactly two things: an emitter and a backend entry in `validation/backends.py:RUNNERS`.

## Stage 4 — validation (done, with one gap)

- Syntax through PIE's checker process (which already refuses risky `#include`s and trigraphs),
  real compile, real run, functional comparison against the reference oracle, seven awkward-input
  cases, security patterns.
- **Left, and it matters:** a `Dockerfile.sandbox` you build once and pin by digest, so
  `PIE_APEC_DOCKER_IMAGES` can be filled on Render and the public site can finally say "compiled and
  run". Also: per-language linters (clang-tidy, ESLint, Stylelint, ruff) as extra `findings`, and a
  time/memory report so "O(n)" in the plan is checked against measured runs.

## Stage 5 — self-correction (done in a narrow, honest way)

- 7 deterministic repair kinds, each tied to words the tool itself printed; each change re-tested;
  reverted when it does not help; failures remembered as lessons.
- **Left:** repairs that restructure instead of punctuate (extract a function, fix an off-by-one from a
  failing boundary test, replace a `<=` overflow with `<`), a repair that reads a *failing test* rather
  than a compiler message (needs the expected values to come from the IR — the reference oracle is
  already there), and regression testing: after a repair, re-run every earlier passing case.

## Stage 6 — knowledge improvement (started)

- Verified solutions with hash-checked integrity, replayed before reuse; lessons table; `stats()`.
- **Left:** mine your `pie_engine/data/library` (and `artofc.json`, `engineering.json`) into APEC's
  store so every hand-verified example becomes a "solution the gate accepts"; score solutions by how
  often visitors reuse them; let `learning.py`'s approved answers feed the same store, with the owner's
  approval step you already built; and retire programs that later fail after a toolchain change.

## Stage 7 — local intelligence (not started, deliberately last)

When stages 4–6 are solid, a small local model becomes useful rather than decorative: `LocalProvider`
in your `pie/builtin/providers.py` already accepts Ollama or llama.cpp on localhost, and
`generation.builder.from_model` already asks it **with the IR and the plan**, not the raw sentence, and
**gates whatever comes back**. Points:

1. Fine-tune on Ikiyando/PIE data (`training/finetune_colab.py`, 17,370 examples) — the target is
   code + repair for the *same* languages the gate can prove.
2. Keep the rule: a model may propose, never certify. `verified` remains a gate word, not a model word.
3. Retrieval before inference: BM25 + verified store first, weights second.

## The two things I would not do

- **Do not split the seven engines into separate services.** One shared IR, one set of results, one
  loop — that is what makes a repair provable. Microservices would only give you seven places to lose
  the thread.
- **Do not let a "tests passed" badge exist without a tool log behind it.** The moment an answer can
  claim more than the evidence, APEC becomes the thing your students already know: a chatbot.

## Immediate next work, in order

1. Pin a Docker sandbox image set → public site gains real execution.
2. Mine `pie_engine/data/library` into the verified store (a day of scripting, big quality gain).
3. Two more families (matrix, string cases) + Java/TypeScript emitters.
4. Failing-test-driven repair (use `_normal_case` expectations, not only compiler text).
5. A weekly job: run APEC over every stored solution, retire the ones a toolchain change broke.
6. A page under `apps/pie/` showing the IR, the plan and the test table next to the code — the
   teaching value is bigger than the code itself.
