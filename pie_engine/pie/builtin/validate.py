"""Check code in a separate, limited process."""
import json
import os
import subprocess
import sys
import threading

from pie.builtin.checks import finding, result

_WORKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "worker.py")
_BUSY = threading.BoundedSemaphore(2)


def _call(request, language):
    if not _BUSY.acquire(timeout=10):
        return {"check": result("busy", None, [finding("style", "The checker is busy. Try again.")]), "output": ""}
    try:
        p = subprocess.run([sys.executable, "-I", _WORKER] + (["node"] if language == "javascript" else []),
                           input=json.dumps(request), capture_output=True, text=True, timeout=25,
                           env={"PATH": os.environ.get("PATH", "")})
        return json.loads(p.stdout)
    except (subprocess.TimeoutExpired, ValueError, OSError):
        return {"check": result("failed", None, [finding("error", "The checker could not finish this code.")]), "output": ""}
    finally:
        _BUSY.release()


def validate(code, language):
    return _call({"code": code, "language": language}, language)["check"]


def sql_output(code):
    reply = _call({"code": code, "language": "sql", "sql_output": True}, "sql")
    return reply["check"], reply.get("output", "")
