"""Runs programs in 42 languages for Indimi and for the chat.

The programs run on two free public services, never on this server:
Wandbox (wandbox.org) and Compiler Explorer (godbolt.org).
"""
import json
import os
import re
import threading
import time
from urllib.parse import quote

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
WANDBOX = os.environ.get("WANDBOX_URL") or "https://wandbox.org"
GODBOLT = os.environ.get("GODBOLT_URL") or "https://godbolt.org"
LANGUAGES = {x["id"]: x for x in json.load(open(os.path.join(HERE, "apps", "indimi_languages.json"), encoding="utf-8"))}
SERVICES = {"wandbox": "Wandbox", "godbolt": "Compiler Explorer"}
ALIAS = {"c++": "cpp", "c#": "csharp", "js": "javascript", "node": "javascript", "ts": "typescript", "py": "python", "python3": "python",
         "golang": "go", "rs": "rust", "sh": "bash", "shell": "bash", "visual basic": "vb", "f#": "fsharp", "sqlite": "sql", "asm": "assembly"}
MAX_TEXT = 200_000
_cache, _lock, _busy = {}, threading.Lock(), threading.Semaphore(6)


class ServiceError(Exception):
    """The service could not be used. Another service may still work."""


def language(name):
    key = str(name or "").strip().lower()
    key = ALIAS.get(key, key)
    lang = LANGUAGES.get(key) or next((x for x in LANGUAGES.values() if x["name"].lower() == key), None)
    if not lang or not (lang.get("wandbox") or lang.get("godbolt")):
        raise ValueError("This language does not run on the server. Languages: " + ", ".join(
            x["id"] for x in LANGUAGES.values() if x.get("wandbox") or x.get("godbolt")))
    return lang


def _json(url, data=None, timeout=15):
    try:
        h = {"Accept": "application/json", "User-Agent": "Indimi code studio"}
        r = requests.post(url, json=data, headers=h, timeout=timeout) if data is not None else requests.get(url, headers=h, timeout=timeout)
    except requests.Timeout:
        raise ServiceError("took too long to answer")
    except requests.RequestException:
        raise ServiceError("could not be reached")
    if r.status_code != 200:
        raise ServiceError(f"answered with error {r.status_code}")
    try:
        return r.json()
    except ValueError:
        raise ServiceError("sent an answer that could not be read")


def _remember(key, load):
    """Lists of compilers are kept for six hours. An old list is better than none."""
    with _lock:
        saved = _cache.get(key)
    if saved and time.time() - saved[0] < 6 * 3600:
        return saved[1]
    try:
        value = load()
    except ServiceError:
        if saved:
            return saved[1]
        raise
    with _lock:
        _cache[key] = (time.time(), value)
    return value


_unstable = re.compile(r"head|trunk|\bdev\b", re.I)


def _wandbox(lang):
    everything = _remember("wandbox", lambda: _json(WANDBOX + "/api/list.json"))
    found = [{"id": c["name"], "label": f"{c.get('display-name', '')} {c.get('version', '')}".strip()[:60], "service": "wandbox"}
             for c in everything if c.get("language") == lang["wandbox"]]
    stable = [c for c in found if not _unstable.search(c["id"])]
    best = next((c for c in stable if lang.get("prefer") and re.search(lang["prefer"], c["id"])), None) or (stable or found or [None])[0]
    return [best] + [c for c in found if c is not best] if best else []


def _numbers(name):
    m = re.search(r"\d+(?:\.\d+)+", name)
    return [int(x) for x in m.group(0).split(".")] if m else [0]


def _godbolt(lang):
    gid = quote(lang["godbolt"], safe="")
    everything = _remember("godbolt:" + gid, lambda: _json(f"{GODBOLT}/api/compilers/{gid}?fields=id,name,supportsExecute"))
    found = [{"id": c["id"], "label": c["name"], "service": "godbolt"} for c in everything
             if c.get("supportsExecute") and re.search(lang["pick"], c["name"])]
    return sorted(found, key=lambda c: _numbers(c["label"]), reverse=True)[:20]


LISTERS = {"wandbox": _wandbox, "godbolt": _godbolt}


def versions(lang):
    out, problem = [], None
    for s in LISTERS:
        if lang.get(s):
            try:
                out += LISTERS[s](lang)
            except ServiceError as e:
                problem = problem or e
    if not out:
        raise problem or ServiceError("offers no compiler for this language")
    return out


def _clean(t):
    t = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", str(t or ""))
    return t if len(t) <= MAX_TEXT else t[:MAX_TEXT] + "\n[The output was too long and was cut here.]"


def _int(x):
    try:
        return int(x or 0)
    except (TypeError, ValueError):
        return 0


def _run_wandbox(lang, version, code, stdin):
    a = _json(WANDBOX + "/api/compile.json", {"compiler": version["id"], "code": code, "stdin": stdin,
                                              "compiler-option-raw": lang.get("options") or "", "save": False}, 45)
    code_, out, err = _int(a.get("status")), _clean(a.get("program_output")), _clean(a.get("program_error"))
    comp, sig = _clean("\n".join(x for x in (a.get("compiler_output"), a.get("compiler_error")) if x)), a.get("signal") or ""
    stage = "compile" if code_ and comp and not out and not err and not sig else "run"
    return {"ok": not code_ and not sig, "stage": stage, "exit": code_, "signal": sig, "stdout": out, "stderr": err, "compiler": comp}


def _run_godbolt(lang, version, code, stdin):
    a = _json(f"{GODBOLT}/api/compiler/{quote(version['id'], safe='')}/compile", {
        "source": code, "compiler": version["id"], "lang": lang["godbolt"], "allowStoreCodeDebug": False,
        "options": {"userArguments": "", "executeParameters": {"args": [], "stdin": stdin}, "compilerOptions": {"executorRequest": True},
                    "filters": {"execute": True}, "tools": [], "libraries": []}}, 45)
    lines = lambda x: "\n".join(l.get("text", "") for l in x or [])
    build = a.get("buildResult") or {}
    built = a.get("didExecute") is not False and not _int(build.get("code")) > 0
    code_ = _int(a.get("code") if built else build.get("code") or a.get("code"))
    late = bool(a.get("timedOut"))
    comp = "\n".join(x for x in (lines(build.get("stdout")), lines(build.get("stderr"))) if x)
    if not built and not comp:
        comp = "\n".join(x for x in (lines(a.get("stdout")), lines(a.get("stderr"))) if x)
    return {"ok": built and not code_ and not late, "stage": "run" if built else "compile", "exit": code_,
            "signal": "Time limit reached" if late else "", "stdout": _clean(lines(a.get("stdout"))) if built else "",
            "stderr": _clean(lines(a.get("stderr"))) if built else "", "compiler": _clean(comp)}


RUNNERS = {"wandbox": _run_wandbox, "godbolt": _run_godbolt}


def run(lang, code, stdin="", version=""):
    """Compile and run. Without a chosen version the second service is tried when the first one is down."""
    if len(code) + len(stdin) > 100_000:
        raise ValueError("The program is too long.")
    if not _busy.acquire(timeout=20):
        raise ServiceError("is busy: many programs are running now")
    try:
        problems = []
        for s in LISTERS:
            if not lang.get(s):
                continue
            try:
                have = LISTERS[s](lang)
                chosen = next((v for v in have if v["id"] == version), None) if version else (have or [None])[0]
                if not chosen:
                    if not version:
                        problems.append(f"{SERVICES[s]} offers no compiler for this language")
                    continue
                t = time.time()
                r = RUNNERS[s](lang, chosen, code, stdin)
                return {**r, "ms": int((time.time() - t) * 1000), "version": chosen["label"], "service": SERVICES[s]}
            except ServiceError as e:
                problems.append(f"{SERVICES[s]} {e}")
        if not problems:
            raise ValueError("That compiler version is not available.")
        raise ServiceError(". ".join(problems))
    finally:
        _busy.release()
