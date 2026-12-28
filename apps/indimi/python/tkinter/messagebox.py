"""Message windows for Indimi's tkinter."""

from . import TclError, _loop

INFO, WARNING, ERROR, QUESTION = "info", "warning", "error", "question"
OK, CANCEL, YES, NO, RETRY, ABORT, IGNORE = "ok", "cancel", "yes", "no", "retry", "abort", "ignore"


def _show(title, message, icon, buttons, options):
    parts = [str(message or ""), str(options.get("detail", ""))]
    answer = _loop.ask("dialog", {
        "title": str(title or ""), "message": "\n\n".join(p for p in parts if p),
        "icon": str(options.get("icon", icon)), "buttons": buttons})
    if answer is None:
        if len(buttons) > 1:
            raise TclError("questions need a newer browser, such as the latest Chrome or Edge")
        return buttons[0]
    return answer


def showinfo(title=None, message=None, **options):
    return _show(title, message, INFO, [OK], options)


def showwarning(title=None, message=None, **options):
    return _show(title, message, WARNING, [OK], options)


def showerror(title=None, message=None, **options):
    return _show(title, message, ERROR, [OK], options)


def askquestion(title=None, message=None, **options):
    return _show(title, message, QUESTION, [YES, NO], options)


def askyesno(title=None, message=None, **options):
    return askquestion(title, message, **options) == YES


def askokcancel(title=None, message=None, **options):
    return _show(title, message, QUESTION, [OK, CANCEL], options) == OK


def askretrycancel(title=None, message=None, **options):
    return _show(title, message, WARNING, [RETRY, CANCEL], options) == RETRY


def askyesnocancel(title=None, message=None, **options):
    answer = _show(title, message, QUESTION, [YES, NO, CANCEL], options)
    return None if answer == CANCEL else answer == YES
