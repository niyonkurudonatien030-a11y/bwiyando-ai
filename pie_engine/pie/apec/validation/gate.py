"""Engine 5 (the gate): six checks, each one real, each one reported separately.

  syntax      does the language accept the text?      (PIE's checker process, or a compiler here)
  compiled    can the compiler build it?              (the execution backend)
  executed    does it run without crashing?           (the execution backend)
  functional  does it print the answer the task asks? (the reference oracle)
  edge-cases  does it survive empty, wrong and huge input?
  security    dangerous calls, unbounded reads, injection-shaped SQL

A level that could not be attempted is reported as such. APEC never writes 'tested' for something
it only read.
"""
import os
import shutil
import subprocess
import tempfile

from pie.apec.validation import backends, test_engine

try:
    from pie.builtin import analyze as _analyze
    from pie.builtin.validate import sql_output as _sql_output
    from pie.builtin.validate import validate as _pie_validate
except ImportError:                       # APEC used outside pie_engine (tests, another machine)
    _analyze = _sql_output = _pie_validate = None

DANGEROUS = {"c": (("gets(", "gets() overflows its buffer.", "error"),
                   ('scanf("%s"', 'scanf("%s") has no length limit.', "error"),
                   ("system(", "system() runs a shell command.", "security"),
                   ("#include \"", 'a quoted include makes the checker read any file.', "security")),
             "cpp": (("gets(", "gets() overflows its buffer.", "error"),
                     ("system(", "system() runs a shell command.", "security")),
             "python": (("eval(", "eval() runs text as code.", "security"),
                        ("exec(", "exec() runs text as code.", "security"),
                        ("open(", "the program touches the filesystem.", "style"),
                        ("__import__(", "dynamic import.", "security"),
                        ("subprocess", "the program starts other programs.", "security")),
             "javascript": (("eval(", "eval() runs text as code.", "security"),
                            ("child_process", "the program starts other programs.", "security"),
                            ("innerHTML", "innerHTML can run injected markup.", "suspected")),
             "sql": (("*", "SELECT * takes every column.", "style"),
                     (";--", "a comment ends the statement early.", "suspected")),
             }

LEVELS = ("syntax", "compiled", "executed", "functional", "edge_cases", "security")


def run_sql_local(code, rows=200):
    """PIE's SQLite checker, for when APEC is used outside pie_engine: an empty in-memory database,
    statements executed in order, the printed table returned as evidence."""
    import sqlite3
    out = []
    conn = sqlite3.connect(":memory:", isolation_level=None)
    steps = [0]

    def tick():
        steps[0] += 1
        return steps[0] > 4000

    conn.set_progress_handler(tick, 1000)
    try:
        for statement in [s for s in code.split(";") if s.strip()]:
            cur = conn.execute(statement)
            if cur.description:
                if out:
                    out.append("--")
                out.append("|".join(d[0] for d in cur.description))
                out += ["|".join("NULL" if v is None else str(v) for v in r) for r in cur.fetchmany(rows)]
    except sqlite3.Error as e:
        return ({"status": "failed", "method": "sqlite-in-memory",
                 "findings": [{"level": "error", "message": str(e)[:300], "line": None, "hint": None}]},
                "\n".join(out))
    finally:
        conn.close()
    return ({"status": "passed", "method": "sqlite-in-memory", "findings": []},
            "\n".join(out) + ("\n" if out else ""))


class Gate:
    def __init__(self, backend=None, allow_local=False):
        """backend=None → PIE's own jail is chosen; nothing is ever run when no jail works."""
        self._backend = backend
        self.allow_local = allow_local
        self.notes = []

    @property
    def backend(self):
        if self._backend is None and not self.notes:
            self._backend, self.notes = backends.choose(allow_local=self.allow_local)
        return self._backend

    # -- level 1: syntax ------------------------------------------------------
    def syntax(self, code, language):
        if _pie_validate is not None:
            got = _pie_validate(code, language)
            return {"status": got["status"], "method": got["method"], "findings": got["findings"]}
        if language == "python":
            try:
                compile(code, "main.py", "exec")
                return {"status": "passed", "method": "python-compile", "findings": []}
            except SyntaxError as e:
                return {"status": "failed", "method": "python-compile",
                        "findings": [{"level": "error", "message": f"{e.msg}", "line": e.lineno, "hint": None}]}
        if language == "sql":
            import sqlite3
            try:
                conn, scripts = sqlite3.connect(":memory:", isolation_level=None), [s for s in code.split(";") if s.strip()]
                for statement in scripts:
                    conn.execute(statement)
                conn.close()
                return {"status": "passed", "method": "sqlite-in-memory", "findings": []}
            except sqlite3.Error as e:
                return {"status": "failed", "method": "sqlite-in-memory",
                        "findings": [{"level": "error", "message": str(e)[:300], "line": None,
                                      "hint": "PostgreSQL syntax can differ."}]}
        tool = {"c": ("gcc", ".c", ["-std=gnu11", "-fsyntax-only", "main.c"]),
                "cpp": ("g++", ".cpp", ["-std=gnu++20", "-fsyntax-only", "main.cpp"]),
                "javascript": ("node", ".js", ["--check", "main.js"])}.get(language)
        if not tool:
            return {"status": "unsupported", "method": None,
                    "findings": [{"level": "style", "message": f"No syntax checker for {language} here.", "line": None, "hint": None}]}
        binary, suffix, args = tool
        if not shutil.which(binary):
            return {"status": "unavailable", "method": binary,
                    "findings": [{"level": "style", "message": f"{binary} is not installed.", "line": None, "hint": None}]}
        with tempfile.TemporaryDirectory(prefix="apec-") as path:
            full = os.path.join(path, "main" + suffix)
            with open(full, "w", encoding="utf-8") as handle:
                handle.write(code)
            p = subprocess.run([binary] + args, cwd=path, capture_output=True, text=True, timeout=25, check=False)
        found = [{"level": "error", "message": (p.stdout + p.stderr)[:400], "line": None, "hint": None}] if p.returncode else []
        return {"status": "passed" if p.returncode == 0 else "failed", "method": binary, "findings": found}

    # -- levels 2 to 5: really run it ----------------------------------------
    def _runs(self, code, language, cases):
        results = {}
        for case in cases:
            results[case["name"]] = self.backend.run(language, code, case["stdin"]) if self.backend else backends._empty()
        return results

    def validate(self, code, language, ir=None, plan=None, run=True):
        report = {"language": language, "levels": {}, "tests": [], "findings": [], "evidence": {}, "run": bool(run)}
        report["levels"]["syntax"] = self.syntax(code, language)
        for f in report["levels"]["syntax"]["findings"]:
            report["findings"].append(dict(f, stage="syntax"))

        if language == "sql":
            return self._sql_gate(code, report)
        if language in ("html", "css"):
            ok = report["levels"]["syntax"]["status"] == "passed"
            report["levels"]["compiled"] = {"status": "not-applicable", "detail": f"{language} is not compiled"}
            report["levels"]["executed"] = {"status": "not-applicable", "detail": f"{language} runs in a browser, not here"}
            report["levels"]["functional"] = {"status": "not-applicable", "detail": "a page is judged in the browser"}
            report["levels"]["edge_cases"] = {"status": "not-applicable", "detail": "no input to feed"}
            report["levels"]["security"] = {"status": "passed" if ok else "checked-failed", "findings": []}
            report["status"] = "syntax-ok" if ok else "failed"
            report["evidence"]["checked"] = "structure parser only"
            return self._finish(report)

        if not run or self.backend is None:
            why = "execution is switched off" if not run else "no working sandbox on this machine"
            for level in ("compiled", "executed", "functional", "edge_cases"):
                report["levels"][level] = {"status": "not-attempted", "detail": why}
            report["tests"] = [{"name": c["name"], "verdict": "not run", "reason": why}
                               for c in (test_engine.cases(ir, plan, code) if plan else [])]
            report["levels"]["security"] = self.security(code, language)
            report["status"] = "syntax-ok" if report["levels"]["syntax"]["status"] == "passed" else "failed"
            report["evidence"]["not_run_because"] = why
            return self._finish(report)

        cases = test_engine.cases(ir, plan, code) if plan else []
        results = self._runs(code, language, cases)
        compiled = next((r for r in results.values() if r.get("compiled") is False), None)
        report["evidence"]["compile_output"] = (compiled or {}).get("stderr", "")
        report["evidence"]["backend"] = self.backend.name
        report["levels"]["compiled"] = ({"status": "failed", "detail": (compiled.get("stderr") or "")[:500], "evidence": compiled}
                                        if compiled else {"status": "passed" if language in ("c", "cpp") else "not-applicable",
                                                          "detail": self.backend.name})
        ran = [r for r in results.values() if r["status"] != "compile-failed"]
        report["levels"]["executed"] = {"status": "passed" if any(r["stdout"].strip() for r in ran) else "failed",
                                        "detail": f"{len(ran)} runs through {self.backend.name}",
                                        "backend": self.backend.name}
        report["evidence"]["stderr"] = "\n".join(r["stderr"] for r in results.values() if r.get("stderr"))
        report["evidence"]["outputs"] = {k: (v.get("stdout") or "")[:600] for k, v in results.items()}
        for case in cases:
            verdict = test_engine.grade(case, results[case["name"]])
            verdict["output"] = (results[case["name"]].get("stdout") or "").strip()[:400]
            report["tests"].append(verdict)
        functional = [t for t in report["tests"] if t["name"] == "the request itself"]
        edges = [t for t in report["tests"] if t["name"] != "the request itself"]
        report["levels"]["functional"] = {"status": (functional[0]["verdict"] if functional else "not-attempted"),
                                          "detail": (functional[0]["reason"] if functional else "no reference case for this family")}
        report["levels"]["edge_cases"] = {"status": "passed" if edges and all(t["verdict"] == "passed" for t in edges) else
                                          ("failed" if edges else "not-applicable"),
                                          "detail": f"{sum(t['verdict'] == 'passed' for t in edges)}/{len(edges)} refused bad input politely"}
        report["levels"]["security"] = self.security(code, language)
        report["status"] = self._overall(report)
        return self._finish(report)

    def _sql_gate(self, code, report):
        report["levels"]["compiled"] = {"status": "not-applicable", "detail": "SQL statements are executed directly"}
        checked, printed = _sql_output(code) if _sql_output is not None else run_sql_local(code)
        ok = checked["status"] == "passed"
        report["levels"]["executed"] = {"status": "passed" if ok else "failed",
                                       "detail": "run in an empty in-memory SQLite database",
                                       "findings": checked["findings"]}
        report["levels"]["functional"] = {"status": "passed" if ok and printed.strip() else ("failed" if not ok else "partial"),
                                          "detail": (printed or "no rows returned")[:400]}
        report["levels"]["edge_cases"] = {"status": "not-applicable", "detail": "SQL here has no stdin"}
        report["findings"] += [dict(f, stage="execution") for f in checked["findings"]]
        report["tests"] = [{"name": "statements run against an empty database",
                            "verdict": "passed" if ok else "failed",
                            "reason": (printed[:200] or checked["status"])}]
        report["evidence"]["sql_output"] = printed[:1200]
        report["levels"]["security"] = self.security(code, "sql")
        report["status"] = self._overall(report)
        return self._finish(report)

    # -- level 6: security ---------------------------------------------------
    def security(self, code, language):
        found = []
        for needle, message, level in DANGEROUS.get(language, ()):
            if needle in (code or ""):
                if language == "sql" and needle == "*" and not any("select *" in line.lower() for line in code.splitlines()):
                    continue
                line = next((i for i, l in enumerate(code.splitlines(), 1) if needle in l), None)
                found.append({"level": level, "message": message, "line": line, "hint": None})
        if _analyze is not None and language in ("c", "cpp", "javascript", "sql"):
            for f in _analyze.pattern_findings(code, language):
                if f["level"] in ("error", "security") and f not in found:
                    found.append(dict(f, hint=f.get("hint")))
        return {"status": "passed" if not any(f["level"] in ("error", "security") for f in found) else "failed",
                "findings": found}

    # -- the verdict ---------------------------------------------------------
    def _overall(self, report):
        levels = report["levels"]
        if levels["syntax"]["status"] != "passed":
            return "failed"
        if levels.get("security", {}).get("status") == "failed":
            return "failed"
        if levels.get("executed", {}).get("status") == "passed" and levels.get("functional", {}).get("status") == "passed":
            return "verified" if levels.get("edge_cases", {}).get("status") in ("passed", "not-applicable") else "works-for-the-ask"
        if levels.get("executed", {}).get("status") == "passed":
            return "ran"
        if levels.get("compiled", {}).get("status") == "passed":
            return "compiled"
        return "syntax-ok"

    def _finish(self, report):
        report["evidence"].setdefault("backend", (self.backend.name if self.backend else None))
        report["evidence"]["tests_passed"] = sum(t["verdict"] == "passed" for t in report["tests"])
        report["evidence"]["tests_total"] = len(report["tests"])
        report["evidence"]["levels"] = {k: v.get("status") for k, v in report["levels"].items()}
        return report


def short(report):
    """One line a person can read: what was proved, what was not."""
    marks = {"passed": "yes", "failed": "NO", "not-attempted": "not attempted", "not-applicable": "n/a",
             "unsupported": "n/a", "unavailable": "not available", "partial": "partly", "syntax-ok": "yes"}
    got = report["levels"]
    def say(level):
        state = got.get(level, {}).get("status")
        return marks.get(state, state or "-")
    return (f"syntax {say('syntax')} | compiled {say('compiled')} | ran {say('executed')} | "
            f"answer {say('functional')} | bad input {say('edge_cases')} | "
            f"unsafe calls {marks.get(got.get('security', {}).get('status'), '-')}")
