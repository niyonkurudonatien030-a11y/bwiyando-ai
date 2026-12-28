"""Small question windows for Indimi's tkinter."""

from . import TclError, _loop, messagebox


def _ask(title, prompt, change, options):
    wrong = ""
    while True:
        answer = _loop.ask("dialog", {
            "title": str(title or ""), "message": f"{prompt}{wrong}", "icon": "question",
            "buttons": ["ok", "cancel"], "field": str(options.get("initialvalue") or ""),
            "secret": bool(options.get("show"))})
        if answer is None:
            raise TclError("questions need a newer browser, such as the latest Chrome or Edge")
        if answer == "cancel":
            return None
        try:
            value = change(answer["text"])
        except ValueError:
            wrong = "\n\nThat is not a number. Try again."
            continue
        low, high = options.get("minvalue"), options.get("maxvalue")
        if low is not None and value < low:
            wrong = f"\n\nThe smallest allowed value is {low}."
        elif high is not None and value > high:
            wrong = f"\n\nThe largest allowed value is {high}."
        else:
            return value


def askstring(title, prompt, **options):
    return _ask(title, prompt, str, options)


def askinteger(title, prompt, **options):
    return _ask(title, prompt, int, options)


def askfloat(title, prompt, **options):
    return _ask(title, prompt, float, options)
