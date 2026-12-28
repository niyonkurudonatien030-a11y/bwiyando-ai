"""Fonts for Indimi's tkinter."""

import math

NORMAL, ROMAN, BOLD, ITALIC = "normal", "roman", "bold", "italic"


class Font:
    def __init__(self, root=None, font=None, name=None, exists=False, **options):
        from . import _font
        given = _font(font) or {"family": "TkDefaultFont", "size": 9, "styles": []}
        self.name = name or "font1"
        self._values = {
            "family": given["family"], "size": given["size"],
            "weight": "bold" if "bold" in given["styles"] else "normal",
            "slant": "italic" if "italic" in given["styles"] else "roman",
            "underline": int("underline" in given["styles"]),
            "overstrike": int("overstrike" in given["styles"]), **options}

    def _wire(self):
        values = self._values
        styles = [word for word, on in (
            ("bold", values["weight"] == "bold"), ("italic", values["slant"] == "italic"),
            ("underline", values["underline"]), ("overstrike", values["overstrike"])) if on]
        return {"family": values["family"], "size": int(values["size"]), "styles": styles}

    def __str__(self):
        return self.name

    def actual(self, option=None, displayof=None):
        return self._values[option] if option else dict(self._values)

    def cget(self, option):
        return self._values[option]

    __getitem__ = cget

    def configure(self, **options):
        self._values.update(options)
        # Show the change on every widget that uses this font.
        from . import _loop, _widgets
        for widget in _widgets.values():
            if widget._options.get("font") is self:
                _loop.send("set", widget._number, {"font": self._wire()})

    config = configure

    def __setitem__(self, key, value):
        self.configure(**{key: value})

    def copy(self):
        return Font(**self._values)

    def measure(self, text, displayof=None):
        return math.ceil(_measure(text, self, 0)[0])

    def metrics(self, *options, **kw):
        size = _pixels(self._wire()["size"])
        values = {"ascent": round(size * .95), "descent": round(size * .3),
                  "linespace": round(size * 1.25), "fixed": 0}
        return values[options[0]] if options else values


def _pixels(size):
    return -size if size < 0 else (size or 9) * 96 / 72


def _measure(text, font, wrap):
    """Estimate how much room a text needs, in pixels."""
    from . import _font
    wire = _font(font) or {"family": "", "size": 9, "styles": []}
    size = _pixels(wire["size"])
    fixed = any(word in wire["family"].lower() for word in ("courier", "consol", "mono", "fixed"))

    def width(line):
        if fixed:
            return len(line) * size * .6
        total = sum(.28 if c in "iljI.,:;'|!ft ()[]" else .86 if c in "mwMW@" else
                    .68 if c.isupper() else .53 for c in line)
        return total * size * (1.07 if "bold" in wire["styles"] else 1)

    lines = text.split("\n")
    count = sum(max(1, math.ceil(width(line) / float(wrap))) if wrap else 1 for line in lines)
    widest = max(map(width, lines))
    return (min(widest, float(wrap)) if wrap else widest), count * size * 1.25


def families(root=None, displayof=None):
    return ("Arial", "Courier New", "Georgia", "Helvetica", "Times New Roman", "Verdana")


def nametofont(name, root=None):
    return Font(font=name)


def names(root=None):
    return ("TkDefaultFont", "TkFixedFont", "TkTextFont")
