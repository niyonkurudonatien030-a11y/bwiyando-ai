"""Engine 4: what to try first. Ordered by how much is known about the answer:

  1. the person's own code            (a fix request)
  2. a program APEC already verified  (re-checked, never trusted blindly)
  3. a recipe written from the IR     (deterministic, no model)
  4. the closest verified example     (labelled as material to adapt, not as a solution)
  5. an optional local or hosted model, asked with the IR and the plan, never with the raw sentence

Anything coming from 4 or 5 must still pass the whole gate before APEC calls it an answer.
"""
import os
import re

from pie.apec.generation import emitters

try:
    from pie.builtin import library as _library
except ImportError:
    _library = None

FENCE = re.compile(r"```(?:[a-zA-Z0-9+#]*\+*)?\n([\s\S]*?)```")


def prompt_for(ir, plan, cases=()):
    """The model is asked in terms of the task representation. This is the bridge the design doc asks for."""
    lines = [
        "You are writing a program for BWIYANDO PIE. Work from this task representation, not from guesses.",
        "",
        "TASK REPRESENTATION (JSON):",
        ir.to_json(),
        "",
        "ENGINEERING PLAN:",
        f"- algorithm: {plan.get('algorithm')}",
        f"- data structures: {', '.join(plan.get('data_structures', []))}",
        f"- complexity: {plan.get('complexity')}",
        f"- the program must always satisfy: {plan.get('invariant')}",
    ]
    if plan.get("edge_cases"):
        lines.append("- cases that must be handled without crashing: " + ", ".join(c["name"] for c in plan["edge_cases"]))
    lines += ["", "TESTS YOUR CODE WILL BE RUN AGAINST (stdin -> what must appear):"]
    for case in list(cases)[:6]:
        lines.append(f"- {case['name']}: stdin {case.get('stdin', '')!r}; "
                     + (f"numbers {case['numbers']}" if case.get("numbers") else case.get("kind", "graceful")))
    lines += ["", "Rules for your answer:",
              "- Reply with one fenced code block only, and nothing else.",
              f"- Use the language '{ir.language}'. Complete program, no placeholders, no TODO.",
              "- Refuse bad input with a message instead of crashing, and handle empty input.",
              "- If a value was assumed (like a pass mark), put that assumption in a comment.",
              "- Do not claim the code was tested. Tests are run afterwards by PIE."]
    return "\n".join(lines)


def extract_code(text, language):
    """The program out of a model's reply. Fenced first, whole reply if there is no fence."""
    if not text:
        return None
    blocks = FENCE.findall(text)
    body = max(blocks, key=len).strip() if blocks else text.strip()
    if not body or len(body) > 60_000:
        return None
    return body + ("\n" if not body.endswith("\n") else "")


def from_model(ir, plan, cases, orchestrator=None):
    """Ask a model if one is configured. Returns (code, note) or (None, why_not)."""
    if orchestrator is None:
        try:
            from pie.builtin import providers
            orchestrator = providers.from_env(os.environ)
        except Exception:
            return None, "no model provider is configured"
    if orchestrator is None:
        return None, "no model provider is configured"
    try:
        answer = orchestrator.respond(prompt_for(ir, plan, cases), temperature=0.1, max_tokens=2000)
    except Exception as e:
        return None, f"the model did not answer ({type(e).__name__})"
    code = extract_code(answer.text, ir.language)
    return (code, f"a draft from {answer.provider}; it is only an answer if it passes the gate") if code else (None, "the model's reply held no code")


def first_attempts(ir, plan, cases, given_code="", knowledge=None, orchestrator=None, use_model=True):
    """A list of things worth trying, best first."""
    out = []
    if given_code.strip():
        out.append({"source": "your code", "code": given_code, "note": "Checked exactly as you wrote it."})
        return out
    if knowledge is not None:
        saved = knowledge.by_signature(ir.signature(), ir.language)
        if saved:
            out.append({"source": f"verified library (sha {saved['hash'][:8]})", "code": saved["code"],
                        "note": "A program APEC already proved for this same task. It is tested again now."})
    why, code = emitters.build(ir)
    if code:
        out.append({"source": f"recipe:{ir.family}", "code": code, "note": "Written from your request with the recipe for this kind of task."})
    elif why:
        out.append({"source": "recipe", "code": None, "note": why})
    if _library is not None:
        try:
            hits = _library.search(ir.goal or ir.family, language=ir.language, limit=2)
        except Exception:
            hits = []
        for score, example in hits[:1]:
            if code:
                break
            out.append({"source": f"example:{example['id']}", "code": example["code"],
                        "note": "The closest verified example, not written for your exact words. Adapt it."})
    if use_model or not any(a.get("code") for a in out):
        made, note = from_model(ir, plan, cases, orchestrator)
        if made:
            out.append({"source": "model draft", "code": made, "note": "AI text. It counts only if the gate accepts it."})
        elif not any(a.get("code") for a in out):
            out.append({"source": None, "code": None, "note": note})
    return out
