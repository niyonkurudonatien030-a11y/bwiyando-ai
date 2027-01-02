"""The feedback loop's decisions, kept out of the controller so they can be argued about and tested.

The rule that matters: a repair is kept only when the checks get better. Otherwise the previous
program comes back. Failure sends work to the planner stage (another recipe, another source, or a
question to the person) — never to a confident-sounding excuse."""

GOOD = ("verified", "works-for-the-ask")
ACCEPTABLE = ("ran", "compiled", "syntax-ok")


def _level(report, name):
    levels = report.get("levels", {})
    return 1 if levels.get(name, {}).get("status") == "passed" else 0


def key(report):
    """How good an attempt was: passing tests first, then the checks it really cleared, then score."""
    tests = report.get("tests", [])
    passed = sum(t["verdict"] == "passed" for t in tests)
    errors = sum(1 for f in report.get("findings", []) if f.get("level") in ("error", "security"))
    from pie.apec.intelligence.quality import score
    return (-passed, -_level(report, "syntax"), -_level(report, "compiled") - _level(report, "executed"),
            -score(report), errors)


def failure_set(report):
    """(kind, line, message) of everything the tools still complain about."""
    return {(d.get("kind"), d.get("line"), (d.get("message") or "")[:60])
            for d in report.get("diagnostics", [])} or {((f.get("message") or "")[:60]) for f in report.get("findings", [])}


def is_better(candidate, current):
    """Same score but a different error is still progress: on a tie the newer attempt wins, because it
    comes after a change the tools asked for."""
    if current is None:
        return True
    return key(candidate) <= key(current)


def needs_work(report):
    """Is there a failure worth repairing? A check that was not attempted is not a failure."""
    if report.get("status") in GOOD:
        return False
    levels = report.get("levels", {})
    if levels.get("syntax", {}).get("status") != "passed":
        return True
    return any(levels.get(name, {}).get("status") == "failed" for name in ("compiled", "executed", "functional", "edge_cases"))


def can_fix(report, diagnostics):
    """Are there errors we know how to repair with an actual named cause?"""
    from pie.apec.intelligence.repair import repair
    code = report.get("code", "")
    return bool(code) and bool(repair(code, report["language"], diagnostics))


def after_repair(before, after):
    """Keep a repair when it passes, scores better, or makes an error that is now gone.
    'continue' means: this change was real progress, diagnose what is left."""
    if not after:
        return "keep-previous"
    if after.get("status") in GOOD:
        return "accept"
    if is_better(after, before):
        return "continue"
    if failure_set(after) and failure_set(after) != failure_set(before):
        return "continue"
    return "revert"


def stop(report, attempt, budget, sources_left, no_repair):
    """(stop?, why). Returns the reason the person is told when a loop ends early."""
    if report.get("status") in GOOD:
        return True, None
    if attempt >= budget:
        return True, "the repair budget of " + str(budget) + " attempts is used up"
    if no_repair and not sources_left:
        return True, "nothing more is known about this task" + ("" if not sources_left else "")
    return False, None
