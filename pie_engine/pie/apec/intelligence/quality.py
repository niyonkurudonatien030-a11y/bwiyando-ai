"""Engine 7 (part 1): what was actually proved. A score is only as good as the evidence behind it,
and the sentence handed to the person says no more than that evidence."""

VERDICTS = ("verified", "works-for-the-ask", "ran", "compiled", "syntax-ok", "partial", "failed")

WEIGHTS = {"syntax": 0.15, "compiled": 0.10, "executed": 0.20, "functional": 0.30, "edge_cases": 0.15, "security": 0.10}


def score(report):
    """0.0 to 1.0, from the gate's own levels. Nothing here is a guess about quality."""
    levels = report.get("levels", {})
    total = 0.0
    for level, weight in WEIGHTS.items():
        state = levels.get(level, {}).get("status")
        if state in ("passed", "not-applicable"):
            total += weight
        elif state == "partial":
            total += weight / 2
    tests = report.get("tests", [])
    ran = [t for t in tests if t["verdict"] in ("passed", "failed")]
    if ran:
        ratio = sum(t["verdict"] == "passed" for t in ran) / len(ran)
        total = total * 0.7 + ratio * 0.3
    return round(min(total, 1.0), 3)


def verdict(report):
    levels = report.get("levels", {})
    def state(level):
        return levels.get(level, {}).get("status")
    if state("syntax") != "passed":
        return "failed"
    if state("security") == "failed":
        return "partial"
    if state("functional") == "passed" and state("executed") == "passed":
        return ("verified" if state("edge_cases") in ("passed", "not-applicable") else "works-for-the-ask")
    if state("executed") == "passed":
        return "ran"
    if state("compiled") == "passed":
        return "compiled"
    return "syntax-ok"


def claim(kind, language, report, ir=None, attempts=1):
    """The sentence that goes under the code. It cannot claim more than the gate proved."""
    levels = report.get("levels", {})
    def state(level):
        return levels.get(level, {}).get("status")
    tests = report.get("tests", [])
    passed = sum(t["verdict"] == "passed" for t in tests)
    if kind == "verified":
        edge = f"{passed} of {len(tests)} cases" if tests else "the cases in the plan"
        return (f"This {language} program was compiled and run, and it printed the answer your request asks for "
                f"({edge} passed, {attempts} attempt{'s' if attempts != 1 else ''}).")
    if kind == "works-for-the-ask":
        return f"The program ran and answered the question, but {passed} of {len(tests)} input cases were not clean."
    if kind == "ran":
        return ("The program ran without crashing. The output was not compared with a reference answer, "
                "so read it and check it yourself.")
    if kind == "compiled":
        return "The compiler accepted the program. It was not run, so its behaviour is not proved."
    if kind == "syntax-ok":
        return ("The code passed a syntax check. It was not compiled, not run and not tested here — "
                "that is a review, not a verified solution.")
    if kind == "partial":
        return "It works, but a check you should read carefully was raised against it."
    return "This did not pass the checks. The error is shown exactly as the tool reported it."


def findings_to_show(report, limit=8):
    order = {"error": 0, "security": 1, "suspected": 2, "style": 3}
    found = sorted(report.get("findings", []), key=lambda f: order.get(f.get("level"), 9))
    return found[:limit]


def summary(report, ir=None, attempts=1):
    kind = verdict(report)
    return {"verdict": kind, "score": score(report), "claim": claim(kind, (ir or {}).language if ir else report["language"],
                                                                    report, ir, attempts),
            "proved": {k: v.get("status") for k, v in report.get("levels", {}).items()}}
