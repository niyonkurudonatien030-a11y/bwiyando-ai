"""Connects a Python program to the windows that Indimi draws.

Messages to the page are lists such as ["new", 3, "Button", 1, {...}].
Messages from the page are dictionaries such as {"id": 3, "type": "command"}.
"""

import heapq
import itertools
import json
import sys
import time
import traceback

if sys.platform == "emscripten":        # inside a web browser
    import js
    from pyodide import ffi

    _can_wait = None

    def can_wait():
        """True if this browser lets Python pause while the page works."""
        global _can_wait
        if _can_wait is None:
            try:
                ffi.run_sync(js.indimiSleep(0))
                _can_wait = True
            except Exception:       # Pyodide says that it cannot be done
                _can_wait = False
        return _can_wait

    def _send(text):
        js.indimiSend(text)

    def _receive(milliseconds):
        return ffi.run_sync(js.indimiWait(milliseconds))
else:                                   # on a computer, with `npm run local`
    from indimi_bridge import can_wait, receive as _receive, send as _send

handler = None              # tkinter puts its event function here
detached = False            # mainloop() returned early; the page runs events
_ops = []
_timers = []
_cancelled = set()
_numbers = itertools.count(1)
_answers = {}
_real_sleep = time.sleep


def send(*op):
    _ops.append(op)
    if len(_ops) > 5000:
        flush()


def flush():
    if _ops:
        text = json.dumps(_ops)
        _ops.clear()
        _send(text)


def after(milliseconds, function):
    number = next(_numbers)
    due = time.monotonic() + max(0, milliseconds) / 1000
    heapq.heappush(_timers, (due, number, function))
    return number


def cancel(number):
    _cancelled.add(number)


def guarded(function, *args):
    """Run a callback. Like tkinter, print its errors and carry on."""
    try:
        return function(*args)
    except Exception:
        print("Exception in a window callback", file=sys.stderr)
        show_error()


def show_error():
    report = traceback.TracebackException(*sys.exc_info())
    # Leave out the lines about Indimi itself.
    own = [line for line in report.stack
           if not any(part in line.filename for part in ("indimi", "tkinter/"))]
    report.stack = traceback.StackSummary.from_list(own)
    print("".join(report.format()), end="", file=sys.stderr)


def _run_timers():
    now = time.monotonic()
    ready = []
    while _timers and _timers[0][0] <= now:
        ready.append(heapq.heappop(_timers))
    for _, number, function in ready:
        if number in _cancelled:
            _cancelled.discard(number)
        else:
            guarded(function)


def _next_wait(limit):
    if _timers:
        wait = max(0, (_timers[0][0] - time.monotonic()) * 1000)
        return wait if limit < 0 else min(wait, limit)
    return limit


def _handle(text):
    if not text:
        return
    event = json.loads(text)
    if event["type"] == "answer":
        _answers[event["number"]] = event["value"]
    elif handler:
        guarded(handler, event)


def step(limit=-1):
    """Run timers and one event. Wait up to `limit` ms (-1: no limit)."""
    _run_timers()
    flush()
    _handle(_receive(_next_wait(limit)))


def run(running):
    """The main loop: work until running() is false."""
    global detached
    if not can_wait():
        detached = True
        flush()
        return
    while running():
        step()
    flush()


def tick(text):
    """Used by the page when Python cannot pause: handle one message.

    Returns the time to the next timer, -1 for no timer, -2 for the end.
    """
    try:
        _handle(text)
        _run_timers()
    except SystemExit:
        return -2
    finally:
        flush()
    return _next_wait(-1)


def ask(*op):
    """Send a message and wait for its answer. None if waiting is impossible."""
    number = next(_numbers)
    send(op[0], number, *op[1:])
    flush()
    if not can_wait():
        return None
    while number not in _answers:
        step()
    return _answers.pop(number)


def update():
    """Handle everything that is waiting, then return."""
    flush()
    if can_wait():
        ask("sync")
        _run_timers()
        flush()


def sleep(seconds):
    flush()
    if seconds <= 0 or not can_wait():
        return _real_sleep(max(0, seconds)) if seconds >= 0 else _real_sleep(seconds)
    # Events must stay in the queue, as they do on a computer.
    end = time.monotonic() + seconds
    if sys.platform == "emscripten":
        ffi.run_sync(js.indimiSleep(seconds * 1000))
    else:
        _real_sleep(max(0, end - time.monotonic()))


time.sleep = sleep


def prepare(source):
    """Connect matplotlib, if the program uses it."""
    if "matplotlib" in source or "pandas" in source:
        try:
            import matplotlib.backends
            import indimi_tkagg
        except ImportError:
            return
        sys.modules["matplotlib.backends.backend_tkagg"] = indimi_tkagg
        matplotlib.backends.backend_tkagg = indimi_tkagg


def main(source):
    """Run the visitor's program. Returns True if it ended without an error."""
    import __main__
    __main__.__dict__.update(__name__="__main__", __file__="main.py")
    try:
        import linecache
        linecache.cache["main.py"] = (
            len(source), None, source.splitlines(True), "main.py")
        exec(compile(source, "main.py", "exec"), __main__.__dict__)
        return True
    except SystemExit as error:
        if error.code not in (None, 0):
            print(error.code, file=sys.stderr)
        return error.code in (None, 0)
    except BaseException:
        show_error()
        return False
    finally:
        flush()
        sys.stdout.flush()
        sys.stderr.flush()
