"""Engine 5 (part 2): tests that are really run. Cases come from the plan, so they test what was
asked rather than what the code happens to do. A case 'passes', 'fails', or 'was not run'."""
import re

CRASH_PATTERNS = (
    r"Traceback \(most recent call last\)",
    r"Segmentation fault",
    r"Floating point exception",
    r"MemoryError",
    r"RecursionError",
    r"Killed",
    r"at .*\(.*:\d+:\d+\)",                       # a Node stack frame
    r"Unhandled PromiseRejection",
    r"^\s*throw",
)
GOODBYE = re.compile(r"\b(Please|cannot|not in|No |nothing|invalid|too large|Empty|Skipped)\b")


def _numbers(text):
    return [float(t) for t in re.findall(r"\d+(?:\.\d+)?", text or "")]


def cases(ir, plan, source=""):
    """Everything the program must survive, in order."""
    out = []
    normal = plan.get("normal") or {}
    if ir.family != "web_page":
        out.append(dict(name="the request itself", kind=normal.get("kind", "functional"),
                        stdin=normal.get("stdin", ""), numbers=normal.get("numbers", []),
                        words=normal.get("words", [])))
    for edge in plan.get("edge_cases", []):
        out.append(dict(name=edge["name"], kind=edge.get("kind", "graceful"), stdin=edge.get("stdin", ""),
                        expect=edge.get("expect"), numbers=[], words=[]))
    out.append({"name": "letters where numbers belong", "kind": "graceful", "stdin": "abc def\n", "numbers": [], "words": []})
    out.append({"name": "a value far out of range", "kind": "graceful", "stdin": "999999\n", "numbers": [], "words": []})
    return out


def grade(case, result):
    """One verdict for one case, with the reason in plain words."""
    if result.get("status") == "unavailable":
        return {"name": case["name"], "verdict": "not run", "reason": result.get("error") or "no execution backend"}
    if result.get("status") == "compile-failed":
        return {"name": case["name"], "verdict": "did not compile", "reason": (result.get("stderr") or "")[:400]}
    if result.get("timed_out"):
        return {"name": case["name"], "verdict": "failed", "reason": "it did not finish in the time allowed"}
    out, err = result.get("stdout", "") or "", result.get("stderr", "") or ""
    crash = next((p for p in CRASH_PATTERNS if re.search(p, err)), None)
    if crash:
        return {"name": case["name"], "verdict": "failed", "reason": "the program crashed: " + err.strip().split("\n")[0][:200]}
    if case["kind"] == "functional":
        missing = [n for n in case.get("numbers", []) if not _close(out, n)]
        absent = [w for w in case.get("words", []) if str(w).lower() not in out.lower()]
        if not out.strip():
            return {"name": case["name"], "verdict": "failed", "reason": "it printed nothing"}
        if missing or absent:
            tells = (["expected the number " + _show(n) for n in missing] + ["expected the word '" + w + "'" for w in absent])
            return {"name": case["name"], "verdict": "failed", "reason": "; ".join(tells) + ". It printed: " + out.strip()[:220]}
        if result.get("exit_code") not in (0, None):
            return {"name": case["name"], "verdict": "failed", "reason": "the answer was there but the program still reported a failure"}
        return {"name": case["name"], "verdict": "passed", "reason": "the numbers the task asks for are in the output"}
    if case["kind"] == "runs":
        if not out.strip():
            return {"name": case["name"], "verdict": "failed", "reason": "it ran but printed nothing"}
        if result.get("exit_code") not in (0, None):
            return {"name": case["name"], "verdict": "failed", "reason": "it stopped with an error: "
                                + (err.strip() or out.strip()).split("\n")[-1][:200]}
        return {"name": case["name"], "verdict": "passed", "reason": "it runs and prints an answer"}
    if case["kind"] == "exact":
        want = str(case.get("expect", "")).strip()
        if want and want in out.strip():
            return {"name": case["name"], "verdict": "passed", "reason": f"the output holds {want}"}
        return {"name": case["name"], "verdict": "failed", "reason": f"expected {want}, got " + (out.strip() or err.strip())[:200]}
    # graceful: awkward input must be answered, never crash, never go silent
    if not out.strip() and not err.strip():
        return {"name": case["name"], "verdict": "failed", "reason": "awkward input produced no message at all"}
    refused = result.get("exit_code") not in (0, None) or GOODBYE.search(out) or GOODBYE.search(err)
    if refused:
        return {"name": case["name"], "verdict": "passed", "reason": "it refused the input with a message"}
    if out.strip():
        return {"name": case["name"], "verdict": "passed", "reason": "it kept working instead of crashing"}
    return {"name": case["name"], "verdict": "failed", "reason": "it said nothing useful about awkward input"}


def _show(value):
    return str(int(value)) if float(value) == int(value) else str(value)


def _close(text, want):
    """Did the program print that number, allowing for rounding in the last decimal it shows?"""
    given = _numbers(text)
    return any(abs(g - float(want)) <= max(0.01, abs(float(want)) * 0.002) for g in given)
