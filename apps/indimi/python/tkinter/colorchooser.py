"""A colour question for Indimi's tkinter."""

from . import TclError, _loop, _rgb


def askcolor(color=None, **options):
    answer = _loop.ask("dialog", {
        "title": str(options.get("title", "Color")), "message": "", "icon": "question",
        "buttons": ["ok", "cancel"], "field": "#%02x%02x%02x" % _rgb(color or "red"), "color": True})
    if answer is None:
        raise TclError("questions need a newer browser, such as the latest Chrome or Edge")
    if answer == "cancel":
        return (None, None)
    return _rgb(answer["text"]), answer["text"]
