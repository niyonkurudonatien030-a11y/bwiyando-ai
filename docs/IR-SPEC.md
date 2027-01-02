# The task representation (IR)

The bridge between a sentence and a program. Real output for the sentence
*"Write a Python program that calculates the average of five students' marks and identifies those who
passed"* — produced by `POST /api/v1/apec/plan` (or `python3 -c "from pie.apec.understanding import intent_parser as p; print(p.parse('...').to_json())"`).

```json
{
  "key": "marks-analysis-python",
  "family": "marks_analysis",
  "title": "Python program that calculates the average of f",
  "language": "python",
  "locale": "en",
  "inputs": { "source": "stdin", "kind": "marks" },
  "operations": ["collect_input", "validate_input", "calculate_average",
                 "identify_passed_students", "report_results"],
  "constraints": { "count": 5, "output_target": "stdout" },
  "outputs": ["class_average", "passed_students", "failed_students"],
  "features": ["aggregate", "user_input"],
  "assumptions": [],
  "unknowns": [
    { "field": "pass_mark", "question": "What is the pass mark?", "default": 50,
      "critical": true, "blocking": true, "why": "The request did not say." },
    { "field": "max_value", "question": "What is the highest mark that is possible?", "default": 100,
      "critical": false, "blocking": false, "why": "The request did not say." },
    { "field": "precision", "question": "How many decimal places do you want?", "default": 2,
      "critical": false, "blocking": false, "why": "The request did not say." },
    { "field": "input_source", "question": "Where do the values come from: keyboard or a file?",
      "default": "stdin", "critical": false, "blocking": false, "why": "The request did not say." }
  ],
  "goal": "Write a Python program that calculates the average of five students' marks and identifies those who passed",
  "raw": "Write a Python program that calculates the average of five students' marks and ..."
}
```

`plan_only` decomposes the steps but does not resolve the gaps, so `operations` is filled while
`pass_mark` is still an unknown. In `solve(..., mode="assume")` that unknown moves into
`constraints`, appears in `assumptions` with its reason, and the answer states it. If the request had
not named Python, `assumptions` would already carry
`{"field": "language", "value": "python", "reason": "You did not name a language.", "source": "default"}`.

Note what the IR already knows: the pass mark is **undefined**, and choosing it changes the answer
(`"critical": true, "blocking": true`). That is the point of the representation.

## Fields

| Field | Meaning | Rules |
|---|---|---|
| `family` | which recipe and which step list applies | one of 18 in `ir/schema.py:FAMILIES` |
| `language` | what to write and how to validate | one of `python, c, cpp, javascript, sql, html, css` |
| `inputs` | where data comes from (`stdin`, `file`, `literal`) and its kind | extracted from the words |
| `constraints` | stated values (count, pass mark, scale, file name, precision) | numbers are bounded; each key is a known field |
| `operations` | the planned steps | filled by the planner, 1..40 items |
| `outputs` | what must come out, so a test can demand it | at least one, or the IR is rejected |
| `features` | requested extras (`function`, `class`, `menu`, `file_output`, `tests`, `recursion`, `review`, …) | known names only |
| `assumptions` | gaps APEC filled, with the reason | never without `field`, `value`, `reason`, `source` |
| `unknowns` | gaps still open | a blocking unknown needs a `question` or a `default` |

## The two legal ways to handle a gap

`ambiguity_detector.resolve(ir, mode)`

- `mode="ask"` → the loop stops. `status: "needs-input"`, `questions: ["What is the pass mark?"]`.
  No code is written, because guessing a critical value would quietly change the answer.
- `mode="assume"` (default) → the gap becomes a stated assumption with `source: "default"`, the
  default lands in `constraints`, and the answer text says *"I assumed: pass_mark = 50 (...)"*.

Silent invention is not offered. That is the whole teaching value of the IR.

## `ir/validator.py` refuses a bad plan

Before any code is written the IR is checked (and the findings are returned as `ir_findings`):

- no family / no language / unknown family → error
- no `operations` → "The IR has no operations: what must the program do?"
- no `outputs` → "The IR has no outputs, so nothing can be tested."
- more than 40 operations → "split this into smaller tasks"
- an assumption without a reason → style finding (shown, not fatal)
- a blocking unknown with neither question nor default → error
- `count` outside 1..10000 → error

## `signature()` — why the same task is solved once

```python
sha256(json({family, language, inputs, operations, constraints, outputs, sorted(features)}))[:16]
```

Two requests that mean the same program produce the same signature, so the verified store can reuse
an answer it already tested. Word order, typos and polite phrases cannot break reuse; a different
pass mark **does** change it, because the answer really is different.
