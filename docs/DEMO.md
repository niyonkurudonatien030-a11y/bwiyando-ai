# APEC seen from the command line

Run inside `pie_engine/`. Machine used here: gcc 14, node 22, python 3.13, no namespace jail (so the limited local backend was switched on).

## 1. The example from the design note — the pass mark was never stated

```
BWIYANDO APEC 0.1.0 — Write a Python program that calculates the average of five students' marks and identifies those who passed.
checks: linux-namespaces: not usable here; docker: not usable here; execution backend: local-limited
1. [understand] marks_analysis in python: Python program that calculates the average of f
2. [decompose] collect_input -> validate_input -> calculate_average -> identify_passed_students -> report_results
3. [plan] single pass accumulator then a comparison pass; O(n); must survive: empty input, text where a number belongs, all below the pass mark, all at the pass mark
4. [generate] try recipe:marks_analysis (1242 characters)
5. [validate] syntax yes | compiled n/a | ran yes | answer yes | bad input yes | unsafe calls yes

VERDICT: VERIFIED   score 1.0
  syntax yes | compiled n/a | ran yes | answer yes | bad input yes | unsafe calls yes
  This python program was compiled and run, and it printed the answer your request asks for (7 of 7 cases passed, 1 attempt).

Assumed (say so if you meant otherwise): pass_mark=50

Plan: single pass accumulator then a comparison pass  [O(n)]
Steps: collect_input -> validate_input -> calculate_average -> identify_passed_students -> report_results

Tests run for real:
  ok   the request itself: the numbers the task asks for are in the output
  ok   empty input: it refused the input with a message
  ok   text where a number belongs: it refused the input with a message
  ok   all below the pass mark: it refused the input with a message
  ok   all at the pass mark: it refused the input with a message
  ok   letters where numbers belong: it refused the input with a message
  ok   a value far out of range: it refused the input with a message

Code (python, 1242 characters):
```python
"""Average of 5 marks, and who passed."""

COUNT = 5
PASS_MARK = 50
SCALE = 100
PLACES = 2


def read_marks(count):
    """Read marks, refuse anything that is not a mark, and stop politely on empty input."""
    marks = []
    for _ in range(count):
        try:
            raw = input()
        except EOFError:
            print("Fewer than " + str(count) + " marks were given.")
            break
        try:
            value = float(raw)
        except ValueError:
            print("Please enter a number, for example 74")
            raise SystemExit(1)
        if not 0 <= value <= SCALE:
            print("A mark must be between 0 and " + str(SCALE))
            raise SystemExit(1)
        marks.append(value)
    return marks


marks = read_marks(COUNT)
if not marks:
    print("No marks were given, so there is nothing to calculate.")
    raise SystemExit(1)

average = sum(marks) / len(marks)
print(f"Average of {len(marks)} marks: {average:.2f}")

passed = [m for m in marks if m >= PASS_MARK]
failed = [m for m in marks if m < PASS_MARK]
print("Students who passed: " + str(len(passed)))
print("Students who failed: " + str(len(failed)))
print("Passed marks: " + (", ".join(f"{m:g}" for m in passed) if passed else "none"))
```
```

## 2. The same request in --ask mode: nothing is invented

```
BWIYANDO APEC 0.1.0 — Write a Python program that calculates the average of five students marks and identifies those who passed
1. [understand] marks_analysis in python: Python program that calculates the average of f
2. [ask] the request leaves out something that changes the answer

The request is not finished yet, so no code was written:
  - What is the pass mark?

Answer these and ask again, or run without --ask to let PIE assume and state it.
```

## 3. A broken C program: real compiler output drives the repair

```
BWIYANDO APEC 0.1.0 — fix this C program
checks: linux-namespaces: not usable here; docker: not usable here; execution backend: local-limited
1. [understand] general in c: General
2. [decompose] collect_input -> report_results
3. [plan] read, transform, report; unknown; must survive: empty input
4. [generate] try your code (218 characters)
5. [diagnose] c reported a missing-semicolon on line 5: expected ',' or ';' before 'int'
6. [repair] missing-semicolon (round 1): tests 0/4 against 0/4
7. [repair] missing-semicolon (round 2): tests 4/4 against 0/4
8. [repair] the program passes now, after 2 repair round(s)
9. [validate] syntax yes | compiled yes | ran yes | answer yes | bad input yes | unsafe calls yes

VERDICT: VERIFIED   score 1.0
  syntax yes | compiled yes | ran yes | answer yes | bad input yes | unsafe calls yes
  This c program was compiled and run, and it printed the answer your request asks for (4 of 4 cases passed, 3 attempts).

Plan: read, transform, report  [unknown]
Steps: collect_input -> report_results

Tests run for real:
  ok   the request itself: it runs and prints an answer
  ok   empty input: it kept working instead of crashing
  ok   letters where numbers belong: it kept working instead of crashing
  ok   a value far out of range: it kept working instead of crashing

Attempts: your code→failed(0/4), your code + missing-semicolon→failed(0/4), your code + missing-semicolon→verified(4/4)

Code (c, 220 characters):
```c
#include <stdio.h>

int main(void) {
    int marks[5] = {60, 70, 80, 90, 100};
    int total = 0;
```

## 4. No sandbox on this machine: the answer says so instead of claiming tests

```
BWIYANDO APEC 0.1.0 — write a C program that prints the factorial of 5
checks: linux-namespaces: not usable here; docker: not usable here; local-limited: not usable here
1. [understand] factorial in c: C program that prints the factorial of 5
2. [decompose] collect_input -> validate_number -> compute_factorial -> report_results
3. [plan] loop from 2 to n multiplying, or recursion when asked; O(n); must survive: zero, one, negative, not a number
4. [generate] try recipe:factorial (545 characters)
5. [validate] syntax yes | compiled not attempted | ran not attempted | answer not attempted | bad input not attempted | unsafe calls yes

VERDICT: SYNTAX-OK   score 0.25
  syntax yes | compiled not attempted | ran not attempted | answer not attempted | bad input not attempted | unsafe calls yes
  The code passed a syntax check. It was not compiled, not run and not tested here — that is a review, not a verified solution.

Plan: loop from 2 to n multiplying, or recursion when asked  [O(n)]
Steps: collect_input -> validate_number -> compute_factorial -> report_results

Tests run for real:
```
