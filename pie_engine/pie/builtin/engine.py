"""The built-in engine: understand the request, find verified material, answer, and check it.
It is retrieval, templates and rules. It does not reason like a large language model."""
import re

from pie.builtin import analyze, convert, library, natural, projects
from pie.builtin.languages import ADAPTERS
from pie.builtin.validate import sql_output, validate
from pie.execution.models import ExecutionRequest
from pie.execution.sandbox import SandboxUnavailable

NAMES = natural.NAMES
STARTER_SCORE = 1.0


def status(**k):
    """Each value reports an operation that really happened; None means it was not done."""
    return dict({"generated": False, "parsed": None, "syntax_validated": None, "compiled": None, "executed": None, "tests_passed": None}, **k)


class Engine:
    def __init__(self, sandbox=None):
        self.sandbox = sandbox          # None: code is never run

    # -- checking -------------------------------------------------------------
    def check(self, code, language, stdin="", expected=None, run=False, generated=False):
        checked = validate(code, language)
        passed = checked["status"] == "passed"
        ran = checked["status"] in ("passed", "failed")
        st = status(generated=generated)
        if ran:
            st["parsed"] = passed
            st["syntax_validated"] = passed
        output = None
        if language == "sql" and ran:
            st["executed"] = passed
            _, output = sql_output(code)
        if run and passed and language in ("c", "cpp", "python", "javascript"):
            if self.sandbox is None:
                checked["findings"].append({"level": "style", "message": "Not run: code execution is switched off on this server.", "line": None, "hint": None})
            else:
                try:
                    r = self.sandbox.execute(ExecutionRequest(language, code, stdin=stdin))
                    st["executed"] = r.status == "completed"
                    st["compiled"] = r.metadata.get("compiled")
                    output = r.stdout
                    if r.status != "completed":
                        checked["findings"].append({"level": "error", "message": ("Time limit reached. " if r.timed_out else "") + r.stderr[-600:],
                                                    "line": None, "hint": analyze.error_message_help(r.stderr)["suggestion"]})
                except (SandboxUnavailable, ValueError) as e:
                    checked["findings"].append({"level": "style", "message": f"Not run: {e}", "line": None, "hint": None})
        if expected is not None and output is not None and st["executed"] is not None:
            st["tests_passed"] = bool(st["executed"]) and output.strip() == expected.strip()
        return {"status": st, "method": checked["method"], "findings": checked["findings"], "output": output}

    # -- the four jobs --------------------------------------------------------
    def generate(self, prompt, language=None, run=False):
        locale = natural.locale_of(prompt)
        text = natural.to_english(prompt, locale)
        language = natural.language_of(prompt, given=language) or natural.language_of(text)
        web = projects.kind_of(text)
        if web and language in (None, "html", "css", "javascript"):
            title = (re.search(r'(?:called|named|titled)\s+"?([^".\n]{1,60})', prompt, re.I) or [None, "My " + web + " page"])[1]
            files = projects.generate(web, title)
            checks = {n: validate(t, {"html": "html", "css": "css", "js": "javascript"}[n.rsplit(".", 1)[1]])["status"]
                      for n, t in files.items() if n.rsplit(".", 1)[-1] in ("html", "css", "js")}
            ok = all(v == "passed" for v in checks.values())
            return self._answer("generate", "html", locale, f"A {web} project from a template, in {len(files)} files. Replace the sample words with yours.",
                                files=files, project={"kind": web, "title": title}, checks=checks,
                                status=status(generated=True, parsed=ok, syntax_validated=ok), sources=["template:" + web])
        adapter = ADAPTERS.get(language or "python")
        assumed = "" if language else " You did not name a language, so this is Python."
        made = adapter.generate(text)
        if made is None:
            hits = library.search(text, language=adapter.key, limit=3)
            if not hits or hits[0][0] < STARTER_SCORE:
                return self._answer("generate", adapter.key, locale,
                                    f"I cannot write this reliably without an AI model: nothing in my verified {NAMES[adapter.key]} library matches it. "
                                    "Try naming a topic (loops, functions, files, classes, forms, joins ...).", solved=False,
                                    related=[self._card(e) for e in adapter.knowledge()[:6]])
            e = hits[0][1]
            made = dict(title=e["title"], code=e["code"], stdin=e["stdin"], expected=e["expected_output"], explanation=e["description"], source=e["id"])
            related = [self._card(x) for _, x in hits[1:]]
            note = "This is the closest verified example, not a solution written for your exact words. Adapt it to your problem."
        else:
            related, note = [], "Built from your request with a fixed recipe."
        report = self.check(made["code"], adapter.key, made.get("stdin", ""), made.get("expected"), run, generated=True)
        return self._answer("generate", adapter.key, locale, f"{made['title']}. {made['explanation']} {note}{assumed}",
                            code=made["code"], stdin=made.get("stdin", ""), expected_output=made.get("expected"),
                            explanation=adapter.explain(made["code"]), tests=adapter.tests(made["code"]), related=related,
                            sources=[made.get("source", "recipe")], **report)

    def explain(self, code, language=None, prompt=""):
        language = natural.language_of(prompt, code, language)
        locale = natural.locale_of(prompt)
        if language not in ADAPTERS:
            return self._answer("explain", language, locale, "I could not tell which language this is. Choose one.", solved=False)
        rows = ADAPTERS[language].explain(code)
        return self._answer("explain", language, locale, f"What the {NAMES[language]} code says, line by line.", explanation=rows,
                            solved=bool(rows))

    def debug(self, code, language=None, error="", prompt="", run=False):
        language = natural.language_of(prompt, code, language)
        locale = natural.locale_of(prompt)
        if language not in ADAPTERS:
            return self._answer("debug", language, locale, "I could not tell which language this is. Choose one.", solved=False)
        report = self.check(code, language, run=run)
        more = ADAPTERS[language].analyse(code)
        findings = report["findings"] + more
        report["findings"] = findings
        extra = analyze.error_message_help(error) if error.strip() else None
        if extra and extra["category"] == "unknown-error":
            extra = None
        for x in findings:
            if "undefined reference to `main" in x["message"]:
                x.update(level="style", message="There is no main function, so this was checked but not run.")
        errors = sum(f["level"] == "error" for f in findings)
        others = len(findings) - errors
        reply = (f"{errors} confirmed error(s) and {others} other point(s)." if findings
                 else "No problem found by these checks. That does not prove the code is correct.")
        if extra:
            reply += f" Your error message looks like a {extra['category']}: {extra['suggestion']}"
        return self._answer("debug", language, locale, reply, error_help=extra, **report)

    def convert(self, code, source=None, target="cpp", prompt="", run=False):
        locale = natural.locale_of(prompt)
        source = natural.language_of("", code, source)
        if source != "python" or target != "cpp":
            return self._answer("convert", target, locale, "Built-in conversion handles only simple Python to C++.", solved=False)
        try:
            out = convert.python_to_cpp(code)
        except convert.Unsupported as e:
            return self._answer("convert", "cpp", locale, f"I will not guess. I cannot convert {e}.", solved=False)
        report = self.check(out, "cpp", run=run, generated=True)
        return self._answer("convert", "cpp", locale, "Converted from Python. Check number types: C++ integers can overflow.",
                            code=out, **report)

    # -- one message ----------------------------------------------------------
    def chat(self, message, code="", language=None, run=False):
        fenced = re.search(r"```(\w+[+]*)?\n(.*?)```", message, re.S)
        if fenced and not code.strip():
            code, language = fenced.group(2), language or fenced.group(1)
            message = (message[:fenced.start()] + message[fenced.end():]).strip() or "explain"
        elif not code.strip() and "\n" in message:
            head, _, rest = message.partition("\n")
            if natural.guess(rest):
                message, code = head, rest
        locale = natural.locale_of(message)
        text = natural.to_english(message, locale)
        intent = natural.intent_of(text, code)
        if code.strip():
            if intent == "convert":
                target = "cpp" if natural.language_of(text) in (None, "python") else natural.language_of(text)
                return self.convert(code, target=target, prompt=message, run=run)
            if intent == "explain":
                return self.explain(code, language, message)
            return self.debug(code, language, message, message, run)
        if intent == "debug" and re.search(r"Error|error:|Traceback|undefined|segmentation", message):
            help_ = analyze.error_message_help(message)
            return self._answer("debug", natural.language_of(text, given=language), locale,
                                f"This looks like a {help_['category']}. {help_['suggestion']} Paste the code too, so I can check it.",
                                error_help=help_)
        return self.generate(message, language, run)

    @staticmethod
    def _card(e):
        return {k: e[k] for k in ("id", "title", "language", "topic", "difficulty")}

    @staticmethod
    def _answer(intent, language, locale, reply, solved=True, **extra):
        intro = natural.INTRO[locale] + "\n" if solved and locale != "en" else ""
        base = dict(intent=intent, language=language, locale=locale, reply=intro + reply, solved=solved, provider="built-in",
                    status=status(), findings=[], sources=[])
        base.update(extra)
        return base
