"""tkinter for Indimi: the common parts of tkinter, drawn on a web page.

It follows the names and rules of Python's own tkinter, so programs written
here also run on a computer. Rare features raise an error that says so.
"""

import itertools
import math
import os
import re
import sys

import indimi_loop as _loop
from .constants import *  # noqa: F401,F403
from . import constants as _constants

TkVersion = TclVersion = 8.6
wantobjects = 1
READABLE, WRITABLE, EXCEPTION = 2, 4, 8
_default_root = None
_support_default_root = True
_numbers = itertools.count(1)
_widgets = {}
_images = {}
_variables = {}


class TclError(Exception):
    pass


# ---------------------------------------------------------------- colours

_COLOURS = dict(pair.split(":") for pair in """
aliceblue:f0f8ff antiquewhite:faebd7 aqua:00ffff aquamarine:7fffd4 azure:f0ffff beige:f5f5dc
bisque:ffe4c4 black:000000 blanchedalmond:ffebcd blue:0000ff blueviolet:8a2be2 brown:a52a2a
burlywood:deb887 cadetblue:5f9ea0 chartreuse:7fff00 chocolate:d2691e coral:ff7f50
cornflowerblue:6495ed cornsilk:fff8dc crimson:dc143c cyan:00ffff darkblue:00008b darkcyan:008b8b
darkgoldenrod:b8860b darkgray:a9a9a9 darkgreen:006400 darkgrey:a9a9a9 darkkhaki:bdb76b
darkmagenta:8b008b darkolivegreen:556b2f darkorange:ff8c00 darkorchid:9932cc darkred:8b0000
darksalmon:e9967a darkseagreen:8fbc8f darkslateblue:483d8b darkslategray:2f4f4f
darkslategrey:2f4f4f darkturquoise:00ced1 darkviolet:9400d3 deeppink:ff1493 deepskyblue:00bfff
dimgray:696969 dimgrey:696969 dodgerblue:1e90ff firebrick:b22222 floralwhite:fffaf0
forestgreen:228b22 fuchsia:ff00ff gainsboro:dcdcdc ghostwhite:f8f8ff gold:ffd700 goldenrod:daa520
gray:808080 green:008000 greenyellow:adff2f grey:808080 honeydew:f0fff0 hotpink:ff69b4
indianred:cd5c5c indigo:4b0082 ivory:fffff0 khaki:f0e68c lavender:e6e6fa lavenderblush:fff0f5
lawngreen:7cfc00 lemonchiffon:fffacd lightblue:add8e6 lightcoral:f08080 lightcyan:e0ffff
lightgoldenrodyellow:fafad2 lightgray:d3d3d3 lightgreen:90ee90 lightgrey:d3d3d3 lightpink:ffb6c1
lightsalmon:ffa07a lightseagreen:20b2aa lightskyblue:87cefa lightslategray:778899
lightslategrey:778899 lightsteelblue:b0c4de lightyellow:ffffe0 lime:00ff00 limegreen:32cd32
linen:faf0e6 magenta:ff00ff maroon:800000 mediumaquamarine:66cdaa mediumblue:0000cd
mediumorchid:ba55d3 mediumpurple:9370db mediumseagreen:3cb371 mediumslateblue:7b68ee
mediumspringgreen:00fa9a mediumturquoise:48d1cc mediumvioletred:c71585 midnightblue:191970
mintcream:f5fffa mistyrose:ffe4e1 moccasin:ffe4b5 navajowhite:ffdead navy:000080 oldlace:fdf5e6
olive:808000 olivedrab:6b8e23 orange:ffa500 orangered:ff4500 orchid:da70d6 palegoldenrod:eee8aa
palegreen:98fb98 paleturquoise:afeeee palevioletred:db7093 papayawhip:ffefd5 peachpuff:ffdab9
peru:cd853f pink:ffc0cb plum:dda0dd powderblue:b0e0e6 purple:800080 rebeccapurple:663399
red:ff0000 rosybrown:bc8f8f royalblue:4169e1 saddlebrown:8b4513 salmon:fa8072 sandybrown:f4a460
seagreen:2e8b57 seashell:fff5ee sienna:a0522d silver:c0c0c0 skyblue:87ceeb slateblue:6a5acd
slategray:708090 slategrey:708090 snow:fffafa springgreen:00ff7f steelblue:4682b4 tan:d2b48c
teal:008080 thistle:d8bfd8 tomato:ff6347 turquoise:40e0d0 violet:ee82ee wheat:f5deb3 white:ffffff
whitesmoke:f5f5f5 yellow:ffff00 yellowgreen:9acd32
""".split())
_SYSTEM = {"systembuttonface": "f0f0f0", "systemwindow": "ffffff",
           "systemwindowtext": "000000", "systemhighlight": "0078d7",
           "systembuttontext": "000000"}


def _rgb(colour):
    """Turn a Tk colour into (red, green, blue), each from 0 to 255."""
    text = str(colour).strip()
    if text.startswith("#"):
        digits = text[1:]
        size, rest = divmod(len(digits), 3)
        try:
            if rest == 0 and 1 <= size <= 4:
                top = 16 ** size - 1
                return tuple(round(int(digits[i * size:(i + 1) * size], 16)
                                   * 255 / top) for i in range(3))
        except ValueError:
            pass
        raise TclError(f'invalid color name "{colour}"')
    name = text.lower().replace(" ", "")
    code = _COLOURS.get(name) or _SYSTEM.get(name)
    if code:
        return tuple(int(code[i:i + 2], 16) for i in (0, 2, 4))
    gray = re.fullmatch(r"gr[ae]y(\d{1,3})", name)
    if gray and int(gray[1]) <= 100:
        return (int(int(gray[1]) * 2.55 + .5),) * 3
    shade = re.fullmatch(r"([a-z]+)([1-4])", name)
    if shade and shade[1] in _COLOURS:
        base = {"green": "00ff00", "maroon": "ff34b3"}.get(shade[1], _COLOURS[shade[1]])
        part = (1, .932, .804, .545)[int(shade[2]) - 1]
        return tuple(round(int(base[i:i + 2], 16) * part) for i in (0, 2, 4))
    raise TclError(f'unknown color name "{colour}"')


def _css(colour):
    return "" if colour in ("", None) else "#%02x%02x%02x" % _rgb(colour)


# ---------------------------------------------------------------- small helpers

def _flat(values):
    for value in values:
        if isinstance(value, (tuple, list)) or (
                hasattr(value, "__iter__") and not isinstance(value, (str, bytes))):
            yield from _flat(value)
        else:
            yield value


_flatten = lambda values: tuple(_flat(values))  # noqa: E731


def _pixels(value):
    """Sizes may be numbers or text such as "10", "2c", "1i", "5m", "12p"."""
    if isinstance(value, (int, float)):
        return value
    match = re.fullmatch(r"\s*(-?[\d.]+)\s*([cimp]?)\s*", str(value))
    if not match:
        raise TclError(f'bad screen distance "{value}"')
    scale = {"": 1, "c": 96 / 2.54, "i": 96, "m": 96 / 25.4, "p": 96 / 72}[match[2]]
    number = float(match[1]) * scale
    return int(number) if number == int(number) else number


def _yes(value):
    if isinstance(value, str):
        low = value.lower()
        if low in ("1", "true", "yes", "on"):
            return True
        if low in ("0", "false", "no", "off", ""):
            return False
        raise TclError(f'expected boolean value but got "{value}"')
    return bool(value)


def getboolean(value):
    return _yes(value)


getint, getdouble = int, float


def _font(value):
    """Describe a font for the page."""
    if not value:
        return None
    if hasattr(value, "actual"):
        return value._wire()
    if isinstance(value, str):
        braces = re.match(r"\{([^}]*)\}\s*(.*)", value)
        if braces:
            parts = [braces[1], *braces[2].split()]
        elif value in ("TkDefaultFont", "TkTextFont", "TkMenuFont"):
            return None
        elif value == "TkFixedFont":
            parts = ["Courier"]
        else:
            words = value.split()
            first = next((i for i, w in enumerate(words)
                          if re.fullmatch(r"-?\d+", w) or w in
                          ("bold", "italic", "underline", "overstrike", "normal")), len(words))
            parts = [" ".join(words[:first]), *words[first:]]
    else:
        parts = [part for item in value for part in
                 ([item] if item is value[0] else str(item).split())]
    result = {"family": str(parts[0]), "size": 9, "styles": []}
    for part in parts[1:]:
        if re.fullmatch(r"-?\d+(\.\d+)?", str(part)):
            result["size"] = int(float(part))
        else:
            result["styles"].append(str(part))
    return result


def _need_root(what="create a window"):
    global _default_root
    if _default_root is None:
        _default_root = Tk()
    return _default_root


def _get_default_root(what=None):
    return _need_root()


def NoDefaultRoot():
    pass


# ---------------------------------------------------------------- variables

class Variable:
    _default = ""

    def __init__(self, master=None, value=None, name=None):
        _need_root()
        self._name = name or f"PY_VAR{next(_numbers)}"
        self._watchers = []
        self._traces = []
        _variables[self._name] = self
        self._value = self._default if value is None else value

    def __str__(self):
        return self._name

    def get(self):
        return self._value

    def set(self, value):
        self._value = value
        for watcher in list(self._watchers):
            watcher()
        for mode, function, _ in list(self._traces):
            if "write" in mode or "w" in mode:
                function(self._name, "", "write")

    initialize = set

    def trace_add(self, mode, callback):
        name = f"trace{next(_numbers)}"
        self._traces.append((mode, callback, name))
        return name

    def trace_remove(self, mode, name):
        self._traces = [t for t in self._traces if t[2] != name]

    def trace_info(self):
        return [((mode,), name) for mode, _, name in self._traces]

    trace_variable = trace = trace_add

    def trace_vdelete(self, mode, name):
        self.trace_remove(mode, name)

    def __eq__(self, other):
        return isinstance(other, Variable) and self._name == other._name

    __hash__ = object.__hash__


class StringVar(Variable):
    def get(self):
        return self._value if isinstance(self._value, str) else str(self._value)


class IntVar(Variable):
    _default = 0

    def get(self):
        try:
            return int(self._value)
        except (TypeError, ValueError):
            try:
                return int(float(self._value))
            except (TypeError, ValueError):
                raise TclError(f'expected floating-point number but got "{self._value}"') from None


class DoubleVar(Variable):
    _default = 0.0

    def get(self):
        try:
            return float(self._value)
        except (TypeError, ValueError):
            raise TclError(f'expected floating-point number but got "{self._value}"') from None


class BooleanVar(Variable):
    _default = False

    def get(self):
        return _yes(self._value)


# ---------------------------------------------------------------- events

class EventType(str):
    pass


class Event:
    def __init__(self, **values):
        self.x = self.y = self.x_root = self.y_root = 0
        self.width = self.height = self.delta = self.state = self.keycode = 0
        self.char = self.keysym = ""
        self.num = "??"
        self.widget = None
        self.__dict__.update(values)

    def __repr__(self):
        return f"<{self.type} event x={self.x} y={self.y} keysym={self.keysym!r}>"


_EVENT_NAMES = {"ButtonPress": "Button", "KeyPress": "Key"}
_MODIFIERS = {"Control", "Shift", "Alt", "Lock", "Command", "Option", "Meta", "Mod1",
              "B1", "B2", "B3", "Button1", "Button2", "Button3", "Double", "Triple", "Any"}
_KINDS = {"Button", "ButtonRelease", "Motion", "Enter", "Leave", "Key", "KeyRelease",
          "FocusIn", "FocusOut", "Configure", "MouseWheel", "Destroy", "Map", "Unmap",
          "Expose", "Visibility", "Activate", "Deactivate"}


def _sequence(text):
    """Change "<Control-KeyPress-s>" into one fixed spelling."""
    if text.startswith("<<"):
        return text
    if not text.startswith("<"):
        if len(text) != 1:
            raise TclError(f'bad event type or keysym "{text}"')
        return f"Key-{text}"
    parts = [part for part in re.split(r"[-\s]+", text[1:-1]) if part] or ["minus"]
    modifiers, kind, detail = [], "", ""
    for part in parts:
        part = _EVENT_NAMES.get(part, part)
        if part in _MODIFIERS and not kind:
            if part != "Any":
                modifiers.append(part.replace("Button", "B"))
        elif part in _KINDS:
            kind = part
        elif not kind and part.isdigit():
            kind, detail = "Button", part
        else:
            kind, detail = kind or "Key", part
    if not kind:
        raise TclError(f'no event type or button # or keysym in "{text}"')
    return "-".join([*sorted(modifiers), kind, *([detail] if detail else [])])


def _candidates(event):
    """The sequences that match an event, the most exact one first."""
    kind, detail = event["kind"], str(event.get("detail", ""))
    held = [m for m in event.get("held", [])]
    sets = [held] if held else []
    if len(held) > 1:
        sets += [[m] for m in held]
    sets.append([])
    if event.get("clicks", 1) >= 2:
        extra = "Triple" if event["clicks"] >= 3 else "Double"
        sets = [[extra, *s] for s in sets] + sets
    for group in sets:
        start = "-".join([*sorted(group), kind])
        if detail:
            yield f"{start}-{detail}"
        yield start


_bound_everywhere = {}


def _dispatch(event):
    """Receive one event from the page."""
    kind, number = event["type"], event.get("id")
    if kind == "figure-closed":
        sys.modules["indimi_mpl"].close(number)
        return
    if kind == "sizes":
        changed = []
        for number, x, y, width, height in event["sizes"]:
            widget = _widgets.get(number)
            if widget:
                if widget._told != (width, height):
                    changed.append(widget)
                widget._place, widget._size = (x, y), (width, height)
                widget._told = widget._size
        # Tell the program only when every new size is known.
        for widget in changed:
            widget._fire({"kind": "Configure"}, width=widget._size[0], height=widget._size[1])
        return
    widget = _widgets.get(number)
    if widget is None:
        return
    if kind == "bind":
        widget._from_page(event)
    else:
        widget._on_page(kind, event)


_loop.handler = _dispatch


# ---------------------------------------------------------------- widgets

_ALIASES = {"bg": "background", "fg": "foreground", "bd": "borderwidth",
            "vcmd": "validatecommand", "invcmd": "invalidcommand"}
_COLOUR_OPTIONS = {
    "background", "foreground", "activebackground", "activeforeground",
    "disabledforeground", "disabledbackground", "readonlybackground",
    "highlightbackground", "highlightcolor", "insertbackground",
    "selectbackground", "selectforeground", "selectcolor", "troughcolor",
    "buttonbackground"}
_OPTIONS = _COLOUR_OPTIONS | set("""
activeborderwidth activerelief activestyle anchor aspect bigincrement bitmap borderwidth
buttoncursor buttondownrelief buttonuprelief class_ class closeenough colormap columns
command compound confine container cursor default digits direction displaycolumns
elementborderwidth exportselection font format from_ to height highlightthickness image
increment indicatoron insertborderwidth insertofftime insertontime insertwidth
invalidcommand jump justify label labelanchor labelwidget length listvariable maximum menu
mode offrelief offvalue onvalue orient overrelief padx pady padding phase postcommand relief
repeatdelay repeatinterval resolution screen scrollregion selectborderwidth selectimage
selectmode setgrid show showvalue sliderlength sliderrelief spacing1 spacing2 spacing3 state
style tabs tabstyle takefocus tearoff text textvariable tickinterval title tristateimage
tristatevalue underline undo autoseparators maxundo validate validatecommand value values
variable visual width wrap wraplength xscrollcommand xscrollincrement yscrollcommand
yscrollincrement name use tearoffcommand postcommand type blockcursor endline startline
inactiveselectbackground insertunfocussed offset handlesize handlepad opaqueresize sashwidth
sashrelief sashpad showhandle sashcursor
""".split())
_PIXEL_OPTIONS = {"borderwidth", "highlightthickness", "wraplength", "length",
                  "sliderlength", "insertwidth"}
_PYTHON_ONLY = {"command", "textvariable", "variable", "listvariable", "validatecommand",
                "invalidcommand", "xscrollcommand", "yscrollcommand", "postcommand", "class_",
                "class", "name", "labelwidget", "tearoffcommand"}


class Misc:
    # Programs often take half of the screen's width, so half of it fits here.
    _screen = (max(600, 2 * (int(os.environ.get("INDIMI_WIDTH", 640)) - 30)), 600)
    master = None
    _tclCommands = ()

    # ---- options

    def _clean(self, options):
        result = {}
        for key, value in options.items():
            key = _ALIASES.get(key, key)
            if key != "from_" and key != "class_":
                key = key.rstrip("_")
            key = "from_" if key == "from" else key
            if key not in _OPTIONS:
                raise TclError(f'unknown option "-{key}"')
            if value is None:
                continue
            result[key] = value
        return result

    def _wire(self, options):
        """Change option values into something the page understands."""
        result = {}
        for key, value in options.items():
            if key in _PYTHON_ONLY:
                if key == "command" and value:
                    result["hascommand"] = True
                elif key in ("xscrollcommand", "yscrollcommand"):
                    result[key[0] + "scroll"] = bool(value)
            elif key in _COLOUR_OPTIONS:
                result[key] = _css(value)
            elif key == "font":
                result[key] = _font(value)
            elif key == "image":
                result[key] = getattr(value, "_number", None) or _image_number(value)
            elif key in _PIXEL_OPTIONS or key in ("padx", "pady"):
                result[key] = _pixels(value) if not isinstance(value, (tuple, list)) \
                    else [_pixels(v) for v in value]
            elif key in ("width", "height"):
                result[key] = float(_pixels(value))
            elif key == "menu":
                result[key] = value._number if value else 0
            elif key == "scrollregion":
                numbers = value.split() if isinstance(value, str) else (value or ())
                result[key] = [float(_pixels(n)) for n in numbers]
            elif key in ("values", "columns", "displaycolumns", "padding"):
                items = value.split() if isinstance(value, str) else \
                    [value] if isinstance(value, (int, float)) else list(value)
                result[key] = [str(item) for item in items]
            elif isinstance(value, (bool, int, float)):
                result[key] = value
            else:
                result[key] = str(value)
        return result

    def configure(self, cnf=None, **options):
        options = {**(cnf if isinstance(cnf, dict) else {}), **options}
        if isinstance(cnf, str):
            return (cnf, cnf, cnf, "", self.cget(cnf))
        if not options:
            return {key: (key, key, key, "", value) for key, value in self._options.items()}
        clean = self._clean(options)
        wire = self._wire(clean)
        self._options.update(clean)
        self._linked(clean)
        if wire:
            _loop.send("set", self._number, wire)

    config = configure

    def cget(self, key):
        key = _ALIASES.get(key, key)
        if key == "from":
            key = "from_"
        if key not in _OPTIONS:
            raise TclError(f'unknown option "-{key}"')
        return self._options.get(key, self._defaults.get(key, ""))

    __getitem__ = cget

    def __setitem__(self, key, value):
        self.configure({key: value})

    def keys(self):
        return sorted({*self._options, *self._defaults})

    def _linked(self, options):
        """Follow variables given as options."""
        if "textvariable" in options:
            self._watch("textvariable", options["textvariable"], self._text_changed)

    def _watch(self, slot, variable, function):
        old = self._watching.pop(slot, None)
        if old and old[1] in old[0]._watchers:
            old[0]._watchers.remove(old[1])
        if isinstance(variable, str):
            variable = _variables.get(variable)
        if variable:
            variable._watchers.append(function)
            self._watching[slot] = (variable, function)
            function()

    def _text_changed(self):
        text = str(self._watching["textvariable"][0]._value)
        self._options["text"] = text
        _loop.send("set", self._number, {"text": text})

    # ---- events

    def _bind(self, table, sequence, function, add):
        if sequence is None:
            return tuple(table)
        name = _sequence(sequence)
        if function is None:
            return table.get(name, "")
        if "Motion" in name:
            _loop.send("motion")
        if add in ("+", True):
            table.setdefault(name, []).append(function)
        else:
            table[name] = [function] if function else []
        return f"bind{next(_numbers)}"

    def bind(self, sequence=None, func=None, add=None):
        return self._bind(self._bindings, sequence, func, add)

    def bind_all(self, sequence=None, func=None, add=None):
        return self._bind(_bound_everywhere, sequence, func, add)

    def bind_class(self, class_name, sequence=None, func=None, add=None):
        table = _bound_classes.setdefault(class_name, {})
        return self._bind(table, sequence, func, add)

    def unbind(self, sequence, funcid=None):
        self._bindings.pop(_sequence(sequence), None)

    def unbind_all(self, sequence):
        _bound_everywhere.pop(_sequence(sequence), None)

    def _fire(self, event, **values):
        """Run the functions bound to an event. True if one said "break"."""
        info = Event(type=EventType(event["kind"]), widget=self, **values)
        names = [event["virtual"]] if "virtual" in event else list(_candidates(event))
        tables = [self._bindings, _bound_classes.get(self.winfo_class(), {})]
        top = self.winfo_toplevel()
        if top is not self and event["kind"] not in ("Configure", "Enter", "Leave"):
            tables.append(top._bindings)
        tables.append(_bound_everywhere)
        for table in tables:
            for name in names:
                if table.get(name):
                    for function in list(table[name]):
                        if _loop.guarded(function, info) == "break":
                            return True
                    break
        return False

    def _from_page(self, event):
        if event["kind"] in ("Button", "ButtonRelease", "Motion", "Key", "KeyRelease"):
            Misc._pointer = (event.get("xr", 0), event.get("yr", 0))
        num = event.get("detail") if event["kind"].startswith("Button") else "??"
        self._fire(event, x=event.get("x", 0), y=event.get("y", 0),
                   x_root=event.get("xr", 0), y_root=event.get("yr", 0),
                   char=event.get("char", ""), num=num,
                   keysym=event.get("detail", "") if event["kind"].startswith("Key") else "",
                   keycode=event.get("code", 0), delta=event.get("delta", 0),
                   state=event.get("state", 0))

    _pointer = (0, 0)

    def _on_page(self, kind, event):
        if kind == "command":
            self.invoke()

    def event_generate(self, sequence, **values):
        if sequence.startswith("<<"):
            self._fire({"kind": "Virtual", "virtual": sequence}, **values)
        else:
            parts = _sequence(sequence).split("-")
            kind = next(p for p in parts if p in _KINDS)
            detail = parts[-1] if parts[-1] != kind else ""
            held = [p for p in parts if p in _MODIFIERS]
            self._fire({"kind": kind, "detail": detail, "held": held}, **values)

    def event_add(self, virtual, *sequences):
        for sequence in sequences:
            self.bind_all(sequence, lambda event: event.widget.event_generate(virtual), "+")

    # ---- time

    def after(self, ms, func=None, *args):
        if func is None:
            _loop.sleep(ms / 1000)
            return None
        delay = 0 if ms == "idle" else int(ms)
        return f"after#{_loop.after(delay, lambda: func(*args))}"

    def after_idle(self, func, *args):
        return self.after(0, func, *args)

    def after_cancel(self, name):
        if name:
            _loop.cancel(int(str(name).split("#")[-1]))

    def update(self):
        self._alive()
        _loop.update()

    def update_idletasks(self):
        self._alive()
        _loop.update()

    def _alive(self):
        if self._number not in _widgets:
            raise TclError('can\'t invoke "update" command: application has been destroyed')

    def mainloop(self, n=0):
        self._quit_asked = False
        root = self._root()
        root._quit_asked = False
        _loop.run(lambda: root._number in _widgets and not root._quit_asked)

    def quit(self):
        self._root()._quit_asked = True

    def wait_window(self, window=None):
        window = window or self
        self._must_wait("wait_window()")
        _loop.run(lambda: window._number in _widgets)

    def wait_variable(self, variable):
        self._must_wait("wait_variable()")
        changed = []
        watcher = lambda: changed.append(1)  # noqa: E731
        variable._watchers.append(watcher)
        _loop.run(lambda: not changed and self._root()._number in _widgets)
        variable._watchers.remove(watcher)

    def wait_visibility(self, window=None):
        _loop.update()

    @staticmethod
    def _must_wait(what):
        if not _loop.can_wait():
            raise TclError(f"{what} needs a newer browser, such as the latest Chrome or Edge")

    # ---- the family of a widget

    def _root(self):
        widget = self
        while widget.master is not None:
            widget = widget.master
        return widget

    def winfo_toplevel(self):
        widget = self
        while not isinstance(widget, Wm):
            widget = widget.master
        return widget

    def __str__(self):
        return self._w

    def winfo_children(self):
        return list(self.children.values())

    def nametowidget(self, name):
        for widget in _widgets.values():
            if widget._w == str(name):
                return widget
        raise KeyError(name)

    def winfo_exists(self):
        return int(self._number in _widgets)

    def winfo_class(self):
        return self._kind

    def winfo_name(self):
        return self._w.rsplit(".", 1)[-1]

    def winfo_parent(self):
        return str(self.master or "")

    def winfo_id(self):
        return self._number

    def winfo_ismapped(self):
        return int(self._manager != "" or isinstance(self, Wm))

    winfo_viewable = winfo_ismapped

    def winfo_manager(self):
        return self._manager

    def _guess(self, side):
        size = self._size or (0, 0)
        if self._size:
            return size[side]
        value = self._options.get(("width", "height")[side],
                                  self._defaults.get(("width", "height")[side], 1))
        return int(_pixels(value or 1)) if self._kind in ("Canvas", "Frame", "Tk", "Toplevel") else 1

    def winfo_width(self):
        return self._guess(0)

    def winfo_height(self):
        return self._guess(1)

    winfo_reqwidth, winfo_reqheight = winfo_width, winfo_height

    def winfo_x(self):
        return self._place[0]

    def winfo_y(self):
        return self._place[1]

    def winfo_rootx(self):
        return self._place[0] + (self.master.winfo_rootx() if not isinstance(self, Wm) else 0)

    def winfo_rooty(self):
        return self._place[1] + (self.master.winfo_rooty() if not isinstance(self, Wm) else 0)

    def winfo_geometry(self):
        return f"{self.winfo_width()}x{self.winfo_height()}+{self.winfo_x()}+{self.winfo_y()}"

    def winfo_screenwidth(self):
        return self._screen[0]

    def winfo_screenheight(self):
        return self._screen[1]

    def winfo_pointerx(self):
        return Misc._pointer[0]

    def winfo_pointery(self):
        return Misc._pointer[1]

    def winfo_pointerxy(self):
        return Misc._pointer

    def winfo_rgb(self, colour):
        return tuple(value * 257 for value in _rgb(colour))

    def winfo_pixels(self, value):
        return int(_pixels(value))

    def winfo_fpixels(self, value):
        return float(_pixels(value))

    def winfo_depth(self):
        return 24

    # ---- focus and other services

    def focus_set(self):
        Misc._focus = self
        _loop.send("focus", self._number)

    focus = focus_force = focus_set
    _focus = _told = None

    def focus_get(self):
        return Misc._focus if Misc._focus and Misc._focus._number in _widgets else None

    def grab_set(self):
        pass

    grab_release = grab_set_global = grab_set

    def grab_current(self):
        return None

    def bell(self, displayof=0):
        pass

    def option_add(self, *args):
        pass

    def option_clear(self):
        pass

    _clipboard = ""

    def clipboard_clear(self):
        Misc._clipboard = ""

    def clipboard_append(self, text):
        Misc._clipboard += str(text)
        _loop.send("clipboard", Misc._clipboard)

    def clipboard_get(self):
        if not Misc._clipboard:
            raise TclError('CLIPBOARD selection doesn\'t exist or form "STRING" not defined')
        return Misc._clipboard

    selection_get = clipboard_get

    def register(self, func, subst=None, needcleanup=1):
        return func

    _register = register

    def tk_setPalette(self, *args, **options):
        colour = args[0] if args else options.get("background")
        if colour:
            self.configure(background=colour)

    def image_names(self):
        return tuple(str(image) for image in _images.values())

    def lift(self, above=None):
        _loop.send("lift", self._number)

    tkraise = lift

    def lower(self, below=None):
        _loop.send("lower", self._number)

    def destroy(self):
        for child in list(self.children.values()):
            child.destroy()
        if self._number not in _widgets:
            return
        self._fire({"kind": "Destroy"})
        for slot in list(self._watching):
            self._watch(slot, None, None)
        _widgets.pop(self._number, None)
        if self.master is not None:
            self.master.children.pop(self.winfo_name(), None)
        _loop.send("destroy", self._number)

    # ---- layout of the widgets inside this one

    def pack_propagate(self, flag=None):
        if flag is None:
            return self._propagate
        self._propagate = _yes(flag)
        _loop.send("propagate", self._number, self._propagate)

    propagate = grid_propagate = pack_propagate

    def _managed(self, manager):
        return [w for w in _widgets.values() if w._manager == manager and w._inside is self]

    def pack_slaves(self):
        return self._managed("pack")

    slaves = pack_slaves

    def grid_slaves(self, row=None, column=None):
        return [w for w in reversed(self._managed("grid"))
                if (row is None or w._geometry["row"] == row)
                and (column is None or w._geometry["column"] == column)]

    def place_slaves(self):
        return self._managed("place")

    def _track(self, axis, index, cnf, options):
        options = {**(cnf or {}), **options}
        clean = {key: _pixels(value) for key, value in options.items() if key != "uniform"}
        for number in _flat([index]):
            _loop.send("track", self._number, axis, int(number), clean)

    def grid_columnconfigure(self, index, cnf=None, **options):
        self._track("column", index, cnf, options)

    def grid_rowconfigure(self, index, cnf=None, **options):
        self._track("row", index, cnf, options)

    columnconfigure, rowconfigure = grid_columnconfigure, grid_rowconfigure

    def grid_size(self):
        inside = self.grid_slaves()
        return (max((w._geometry["column"] + w._geometry["columnspan"] for w in inside), default=0),
                max((w._geometry["row"] + w._geometry["rowspan"] for w in inside), default=0))

    size = grid_size


_bound_classes = {}


class Pack:
    def _arrange(self, manager, options):
        self._manager, self._geometry = manager, options
        _loop.send("arrange", self._number, manager, {**options, "in": self._inside._number})

    def _place_in(self, options, enemy=None):
        """Find the widget to put this one in, and check that it is free."""
        inside = options.get("in_") or options.get("in") or \
            (self._inside if self._manager else None) or self.master
        if enemy and inside._managed(enemy):
            mine = "pack" if enemy == "grid" else "grid"
            raise TclError(f"cannot use geometry manager {mine} inside {inside} which already "
                           f"has slaves managed by {enemy}")
        self._inside = inside

    def pack_configure(self, cnf=None, **options):
        options = {**(cnf or {}), **options}
        old = self._geometry if self._manager == "pack" else {}
        values = {"side": "top", "fill": "none", "expand": False, "anchor": "center",
                  "padx": 0, "pady": 0, "ipadx": 0, "ipady": 0, **old}
        for key, value in options.items():
            if key in ("in_", "in"):
                continue
            if key in ("before", "after"):
                values[key] = value._number
            elif key == "expand":
                values[key] = _yes(value)
            elif key in ("padx", "pady"):
                values[key] = _pads(value)
            elif key in ("ipadx", "ipady"):
                values[key] = _pixels(value)
            elif key in ("side", "fill", "anchor"):
                values[key] = str(value)
            else:
                raise TclError(f'bad option "-{key}": must be -after, -anchor, -before, -expand, '
                               "-fill, -in, -ipadx, -ipady, -padx, -pady, or -side")
        if values["side"] not in ("top", "bottom", "left", "right"):
            raise TclError(f'bad side "{values["side"]}": must be top, bottom, left, or right')
        self._place_in(options, "grid")
        self._arrange("pack", values)

    pack = pack_configure

    def pack_forget(self):
        if self._manager == "pack":
            self._forget()

    def _forget(self):
        self._manager = ""
        _loop.send("arrange", self._number, "", {})

    forget = pack_forget

    def pack_info(self):
        if self._manager != "pack":
            raise TclError(f'window "{self}" isn\'t packed')
        return {"in": self._inside, **self._geometry}


class Grid:
    def grid_configure(self, cnf=None, **options):
        options = {**(cnf or {}), **options}
        old = self._geometry if self._manager in ("grid", "grid-hidden") else {}
        values = {"row": None, "column": 0, "rowspan": 1, "columnspan": 1, "sticky": "",
                  "padx": 0, "pady": 0, "ipadx": 0, "ipady": 0, **old}
        for key, value in options.items():
            if key in ("in_", "in"):
                continue
            if key in ("row", "column", "rowspan", "columnspan"):
                values[key] = int(value)
                if values[key] < (1 if key.endswith("span") else 0):
                    raise TclError(f'bad {key} value "{value}": must be a non-negative integer')
            elif key in ("padx", "pady"):
                values[key] = _pads(value)
            elif key in ("ipadx", "ipady"):
                values[key] = _pixels(value)
            elif key == "sticky":
                text = "".join(value) if isinstance(value, (tuple, list)) else str(value)
                values[key] = "".join(c for c in text.lower() if c in "nsew")
            else:
                raise TclError(f'bad option "-{key}": must be -column, -columnspan, -in, -ipadx, '
                               "-ipady, -padx, -pady, -row, -rowspan, or -sticky")
        self._place_in(options, "pack")
        if values["row"] is None:
            values["row"] = self._inside.grid_size()[1]
        self._arrange("grid", values)

    grid = grid_configure

    def grid_forget(self):
        if self._manager == "grid":
            self._geometry = {}
            self._forget()

    def grid_remove(self):
        if self._manager == "grid":
            self._forget()
            self._manager = "grid-hidden"

    def grid_info(self):
        return {"in": self._inside, **self._geometry} if self._manager == "grid" else {}


class Place:
    def place_configure(self, cnf=None, **options):
        options = {**(cnf or {}), **options}
        old = self._geometry if self._manager == "place" else {}
        values = {"x": 0, "y": 0, "relx": 0, "rely": 0, "anchor": "nw", **old}
        for key, value in options.items():
            if key in ("in_", "in", "bordermode"):
                continue
            if key in ("x", "y", "width", "height"):
                values[key] = _pixels(value)
            elif key in ("relx", "rely", "relwidth", "relheight"):
                values[key] = float(value)
            elif key == "anchor":
                values[key] = str(value)
            else:
                raise TclError(f'bad option "-{key}" for place')
        self._place_in(options)
        self._arrange("place", values)

    place = place_configure

    def place_forget(self):
        if self._manager == "place":
            self._forget()

    def place_info(self):
        return {"in": self._inside, **self._geometry} if self._manager == "place" else {}


def _pads(value):
    if isinstance(value, (tuple, list)):
        return [_pixels(value[0]), _pixels(value[-1])]
    return _pixels(value)


class Wm:
    def title(self, text=None):
        if text is None:
            return self._title
        self._title = str(text)
        _loop.send("window", self._number, {"title": self._title})

    wm_title = title

    def geometry(self, text=None):
        if text is None:
            return self.winfo_geometry()
        match = re.fullmatch(r"=?(?:(\d+)x(\d+))?(?:([+-]-?\d+)([+-]-?\d+))?", str(text).strip())
        if not match:
            raise TclError(f'bad geometry specifier "{text}"')
        values = {}
        if match[1]:
            values.update(width=int(match[1]), height=int(match[2]))
            self._size = (values["width"], values["height"])
        elif not match[3]:
            values.update(width=None, height=None)
        if match[3]:
            values.update(x=int(match[3].replace("+-", "-")), y=int(match[4].replace("+-", "-")))
        _loop.send("window", self._number, values)

    wm_geometry = geometry

    def resizable(self, width=None, height=None):
        if width is None:
            return self._resizable
        self._resizable = (_yes(width), _yes(height if height is not None else True))
        _loop.send("window", self._number, {"resizable": self._resizable})

    wm_resizable = resizable

    def minsize(self, width=None, height=None):
        if width is not None:
            _loop.send("window", self._number, {"minwidth": width, "minheight": height or 1})

    wm_minsize = minsize

    def maxsize(self, width=None, height=None):
        return self._screen

    wm_maxsize = maxsize

    def protocol(self, name=None, func=None):
        if func is None:
            return self._protocols.get(name, "")
        self._protocols[name] = func

    wm_protocol = protocol

    def withdraw(self):
        self._state = "withdrawn"
        _loop.send("window", self._number, {"hidden": True})

    wm_withdraw = withdraw

    def deiconify(self):
        self._state = "normal"
        _loop.send("window", self._number, {"hidden": False})

    wm_deiconify = deiconify

    def iconify(self):
        self.withdraw()
        self._state = "iconic"

    def state(self, new=None):
        if new is None:
            return self._state
        if new in ("withdrawn", "iconic"):
            self.withdraw()
        else:
            self.deiconify()
        self._state = new

    wm_state = state

    def _ignored(self, *args, **options):
        return ""

    iconbitmap = wm_iconbitmap = iconphoto = wm_iconphoto = _ignored
    attributes = wm_attributes = overrideredirect = wm_overrideredirect = _ignored
    transient = wm_transient = iconname = aspect = positionfrom = sizefrom = _ignored
    group = command = client = focusmodel = _ignored

    def _on_page(self, kind, event):
        if kind == "close":
            function = self._protocols.get("WM_DELETE_WINDOW")
            if function:
                function()
            else:
                self.destroy()


class BaseWidget(Misc):
    _kind = "Frame"
    _defaults = {}

    def _start(self, master, kind, options):
        self._number = next(_numbers)
        self.master = master
        self.children = {}
        self._options, self._bindings, self._watching = {}, {}, {}
        self._manager, self._geometry, self._inside = "", {}, master
        self._size, self._place, self._propagate = None, (0, 0), True
        self.tk = self
        _widgets[self._number] = self
        if master is not None:
            base = options.pop("name", None)
            if not base:
                word = type(self).__name__.lower()
                count = master._counts.get(word, 0) + 1
                master._counts[word] = count
                base = f"!{word}{count if count > 1 else ''}"
            self._w = (master._w if master._w != "." else "") + "." + base
            master.children[base] = self
        else:
            self._w = "."
        self._counts = {}
        clean = self._clean(options)
        wire = {**self._wire(self._defaults), **self._wire(clean)}
        self._options.update(clean)
        _loop.send("new", self._number, kind, master._number if master else 0, wire)
        self._linked(clean)

    def __init__(self, master=None, widgetName=None, cnf=None, kw=None, extra=()):
        options = {**(cnf or {}), **(kw or {})}
        self._start(master if master is not None else _need_root(), self._kind, options)


class Tk(Wm, Misc):
    _kind = "Tk"
    _defaults = {"background": "#f0f0f0"}
    _start = BaseWidget._start

    def __init__(self, screenName=None, baseName=None, className="tk", useTk=True, **ignored):
        global _default_root
        self._setup(None, {})
        if _default_root is None:
            _default_root = self

    def _setup(self, master, options):
        self._title, self._protocols = "tk", {}
        self._state, self._resizable, self._quit_asked = "normal", (True, True), False
        self._start(master, self._kind, options)

    def destroy(self):
        global _default_root
        Misc.destroy(self)
        if _default_root is self:
            _default_root = None

    def report_callback_exception(self, kind, error, trace):
        _loop.show_error()


def Tcl(*args, **options):
    raise TclError("Tcl() is not available in Indimi. Use Tk().")


class Widget(BaseWidget, Pack, Place, Grid):
    def __init__(self, master=None, cnf=None, **options):
        BaseWidget.__init__(self, master, self._kind, cnf, options)

    info = Pack.pack_info


class Toplevel(BaseWidget, Wm):
    _kind = "Toplevel"
    _defaults = {"background": "#f0f0f0"}
    _setup = Tk._setup
    _on_page = Wm._on_page

    def __init__(self, master=None, cnf=None, **options):
        self._setup(master or _need_root(), {**(cnf or {}), **options})


class Frame(Widget):
    _kind = "Frame"
    _defaults = {"background": "#f0f0f0", "borderwidth": 0, "relief": "flat"}


class LabelFrame(Frame):
    _kind = "Labelframe"
    _defaults = {"background": "#f0f0f0", "borderwidth": 2, "relief": "groove"}


class PanedWindow(Frame):
    _kind = "Panedwindow"

    def add(self, child, **options):
        side = "left" if self.cget("orient") != "vertical" else "top"
        child.pack(side=side, fill="both", expand=True)

    def forget(self, child=None):
        if child is not None:
            child.pack_forget()

    remove = forget

    def panes(self):
        return tuple(self.pack_slaves())


class Label(Widget):
    _kind = "Label"
    _defaults = {"background": "#f0f0f0", "foreground": "#000000", "borderwidth": 2,
                 "padx": 1, "pady": 1, "anchor": "center"}


class Message(Label):
    _kind = "Message"


class Button(Widget):
    _kind = "Button"
    _defaults = {"background": "#f0f0f0", "foreground": "#000000", "borderwidth": 2,
                 "relief": "raised", "state": "normal"}

    def invoke(self):
        if str(self.cget("state")) != "disabled" and callable(self._options.get("command")):
            return self._options["command"]()

    def flash(self):
        pass


class _Toggle(Button):
    """What Checkbutton and Radiobutton share."""
    _defaults = {**Button._defaults, "relief": "flat", "anchor": "center"}

    def __init__(self, master=None, cnf=None, **options):
        Widget.__init__(self, master, cnf, **options)
        if "variable" not in self._options:
            self.configure(variable=self._own_variable())

    def _linked(self, options):
        Misc._linked(self, options)
        if "variable" in options:
            self._watch("variable", options["variable"], self._show)
        elif {"value", "onvalue"} & set(options) and "variable" in self._watching:
            self._show()

    def _variable(self):
        return self._watching["variable"][0]

    def _show(self):
        same = str(self._variable()._value) == str(self._selected())
        if isinstance(self._variable()._value, bool):
            same = str(int(self._variable()._value)) == str(int(_yes(self._selected()))) \
                if str(self._selected()) in ("0", "1", "True", "False") else same
        _loop.send("set", self._number, {"checked": same})

    def select(self):
        self._variable().set(self._selected())


class Checkbutton(_Toggle):
    _kind = "Checkbutton"

    def _own_variable(self):
        return IntVar()

    def _selected(self):
        return self._options.get("onvalue", 1)

    def _off(self):
        return self._options.get("offvalue", 0)

    def deselect(self):
        self._variable().set(self._off())

    def toggle(self):
        chosen = str(self._variable()._value) in (
            str(self._selected()), str(bool(self._selected())) if self._selected() in (0, 1) else "\0")
        self.deselect() if chosen else self.select()

    def invoke(self):
        if str(self.cget("state")) != "disabled":
            self.toggle()
            return Button.invoke(self)


class Radiobutton(_Toggle):
    _kind = "Radiobutton"

    def _own_variable(self):
        return _variables.get("selectedButton") or StringVar(name="selectedButton")

    def _selected(self):
        return self._options.get("value", "")

    def deselect(self):
        if str(self._variable()._value) == str(self._selected()):
            self._variable().set("")

    def invoke(self):
        if str(self.cget("state")) != "disabled":
            self.select()
            return Button.invoke(self)


class XView:
    def xview(self, *args):
        return self._view("x", args)

    def xview_moveto(self, fraction):
        self._view("x", ("moveto", fraction))

    def xview_scroll(self, number, what):
        self._view("x", ("scroll", number, what))

    def _view(self, axis, args):
        if not args:
            return (0.0, 1.0)
        if args[0] == "moveto":
            _loop.send("scroll", self._number, axis, "to", float(args[1]))
        elif args[0] == "scroll":
            _loop.send("scroll", self._number, axis, str(args[2]), int(args[1]))


class YView(XView):
    def yview(self, *args):
        return self._view("y", args)

    def yview_moveto(self, fraction):
        self._view("y", ("moveto", fraction))

    def yview_scroll(self, number, what):
        self._view("y", ("scroll", number, what))


class Entry(Widget, XView):
    _kind = "Entry"
    _defaults = {"background": "#ffffff", "foreground": "#000000", "borderwidth": 2,
                 "relief": "sunken", "width": 20, "state": "normal"}

    def __init__(self, master=None, cnf=None, **options):
        self._value, self._cursor, self._selection = "", 0, (0, 0)
        Widget.__init__(self, master, cnf, **options)

    def _text_changed(self):
        self._store(str(self._watching["textvariable"][0]._value), link=False)

    def _store(self, value, cursor=None, link=True):
        self._value = value
        self._cursor = min(len(value), len(value) if cursor is None else cursor)
        self._selection = (0, 0)
        _loop.send("set", self._number, {"value": value, "cursor": self._cursor})
        if link and "textvariable" in self._watching:
            self._watching["textvariable"][0].set(value)

    def _allowed(self, value, reason):
        check, mode = self._options.get("validatecommand"), str(self._options.get("validate", "none"))
        if not check or mode not in ("key", "all", reason):
            return True
        check = check if isinstance(check, (tuple, list)) else (check,)
        old = self._value
        added = value if len(value) > len(old) else ""
        if added:
            start = next((i for i, c in enumerate(value) if i >= len(old) or old[i] != c), 0)
            added = value[start:start + len(value) - len(old)]
        parts = {"%P": value, "%s": old, "%S": added, "%d": "1" if added else "0",
                 "%i": str(self._cursor), "%V": reason, "%v": mode, "%W": self._w}
        return bool(check[0](*(parts.get(part, part) for part in check[1:])))

    def _on_page(self, kind, event):
        if kind == "input":
            value = event["value"]
            if not self._allowed(value, "key"):
                bad = self._options.get("invalidcommand")
                if bad:
                    (bad[0] if isinstance(bad, (tuple, list)) else bad)()
                self._store(self._value, self._cursor, link=False)
                return
            self._value, self._cursor = value, event["cursor"]
            self._selection = (event["cursor"], event["cursor"])
            if "textvariable" in self._watching:
                variable, own = self._watching["textvariable"]
                variable._watchers.remove(own)
                variable.set(value)
                variable._watchers.append(own)
                if str(variable._value) != value:
                    self._text_changed()
        elif kind == "select":
            self._cursor, self._selection = event["end"], (event["start"], event["end"])
        else:
            Widget._on_page(self, kind, event)

    def get(self):
        return self._value

    def index(self, where):
        text = str(where)
        if text == "end":
            return len(self._value)
        if text == "insert":
            return self._cursor
        if text in ("sel.first", "sel.last"):
            if self._selection[0] == self._selection[1]:
                raise TclError(f'selection isn\'t in widget {self}')
            return self._selection[text == "sel.last"]
        try:
            return max(0, min(int(where), len(self._value)))
        except ValueError:
            raise TclError(f'bad entry index "{where}"') from None

    def _writable(self):
        return str(self.cget("state")) not in ("disabled", "readonly")

    def insert(self, index, string):
        if self._writable():
            at, string = self.index(index), str(string)
            self._store(self._value[:at] + string + self._value[at:], at + len(string))

    def delete(self, first, last=None):
        if self._writable():
            start = self.index(first)
            end = self.index(last) if last is not None else start + 1
            if end > start:
                self._store(self._value[:start] + self._value[end:], start)

    def icursor(self, index):
        self._cursor = self.index(index)
        _loop.send("set", self._number, {"cursor": self._cursor})

    def select_range(self, start, end):
        self._selection = (self.index(start), self.index(end))
        _loop.send("set", self._number, {"selection": self._selection})

    selection_range = select_range

    def select_clear(self):
        self._selection = (0, 0)
        self.icursor(self._cursor)

    selection_clear = select_clear

    def select_present(self):
        return self._selection[0] != self._selection[1]

    selection_present = select_present

    def selection_get(self):
        return self._value[self.index("sel.first"):self.index("sel.last")]


class Spinbox(Entry):
    _kind = "Spinbox"

    def __init__(self, master=None, cnf=None, **options):
        Entry.__init__(self, master, cnf, **options)
        if not self._value:
            values = self._options.get("values")
            if values:
                self._store(str(list(values)[0]))
            elif "from_" in self._options:
                self._store(self._written(float(self._options["from_"])))

    def _written(self, number):
        if self._options.get("format"):
            return self._options["format"] % number
        step = float(self._options.get("increment", 1))
        whole = number == int(number) and step == int(step)
        return str(int(number)) if whole else f"{number:.10g}"

    def _on_page(self, kind, event):
        if kind == "spin":
            self.invoke("buttonup" if event["up"] else "buttondown")
        else:
            Entry._on_page(self, kind, event)

    def invoke(self, element="buttonup"):
        if str(self.cget("state")) == "disabled":
            return
        way = 1 if element == "buttonup" else -1
        values = self._options.get("values")
        wrap = _yes(self._options.get("wrap", False))
        if values:
            values = [str(value) for value in values]
            place = (values.index(self._value) if self._value in values else -way) + way
            place = place % len(values) if wrap else max(0, min(place, len(values) - 1))
            self._store(values[place])
        else:
            low, high = float(self._options.get("from_", 0)), float(self._options.get("to", 0))
            try:
                number = float(self._value)
            except ValueError:
                number = low
            number = round(number + way * float(self._options.get("increment", 1)), 10)
            if number > high:
                number = low if wrap else high
            if number < low:
                number = high if wrap else low
            self._store(self._written(number))
        if callable(self._options.get("command")):
            self._options["command"]()


class Text(Widget, YView):
    _kind = "Text"
    _defaults = {"background": "#ffffff", "foreground": "#000000", "borderwidth": 1,
                 "relief": "sunken", "width": 80, "height": 24, "state": "normal",
                 "font": "TkFixedFont", "wrap": "char"}

    def __init__(self, master=None, cnf=None, **options):
        self._value, self._cursor, self._selection = "", 0, (0, 0)
        self._marks, self._tags = {}, {}
        Widget.__init__(self, master, cnf, **options)

    def _on_page(self, kind, event):
        if kind == "input":
            self._value, self._cursor = event["value"], event["cursor"]
            self._selection = (self._cursor, self._cursor)
            self._modified = True
            self._fire({"kind": "Virtual", "virtual": "<<Modified>>"})
        elif kind == "select":
            self._cursor, self._selection = event["end"], (event["start"], event["end"])

    _modified = False

    def _offset(self, where):
        """Turn an index such as "2.0" or "end-1c" into a position."""
        text = str(where).strip()
        match = re.match(r"(\d+)\.(\d+|end)|(end|insert|current|sel\.first|sel\.last|[A-Za-z_]\w*(?:\.first|\.last)?)", text)
        if not match:
            raise TclError(f'bad text index "{where}"')
        value, size = self._value, len(self._value)
        if match[1]:
            lines = value.split("\n")
            row = int(match[1]) - 1
            if row < 0:
                at = 0
            elif row >= len(lines):
                at = size + 1
            else:
                column = len(lines[row]) if match[2] == "end" else min(int(match[2]), len(lines[row]))
                at = sum(len(line) + 1 for line in lines[:row]) + column
        else:
            word = match[3]
            if word == "end":
                at = size + 1
            elif word in ("insert", "current"):
                at = self._cursor
            elif word in ("sel.first", "sel.last"):
                if self._selection[0] == self._selection[1]:
                    raise TclError(f'text doesn\'t contain any characters tagged with "sel"')
                at = self._selection[word == "sel.last"]
            elif word in self._marks:
                at = self._marks[word]
            else:
                raise TclError(f'bad text index "{where}"')
        for sign, count, unit in re.findall(
                r"([+-])\s*(\d+)\s*(c|chars?|l|lines?)\w*", text[match.end():]):
            change = int(count) * (1 if sign == "+" else -1)
            if unit.startswith("c"):
                at += change
            else:
                row, column = self._row_column(min(at, size))
                at = self._offset(f"{max(1, row + change)}.{column}")
        rest = text[match.end():]
        if "linestart" in rest:
            at = value.rfind("\n", 0, min(at, size)) + 1
        elif "lineend" in rest:
            end = value.find("\n", min(at, size))
            at = size if end < 0 else end
        return max(0, min(at, size + 1))

    def _row_column(self, at):
        before = self._value[:at]
        return before.count("\n") + 1, len(before) - before.rfind("\n") - 1

    def index(self, where):
        at = self._offset(where)
        if at > len(self._value):
            return f"{self._value.count(chr(10)) + 2}.0"
        return "%d.%d" % self._row_column(at)

    def _store(self, value, cursor):
        self._value, self._cursor = value, max(0, min(cursor, len(value)))
        self._selection = (self._cursor, self._cursor)
        _loop.send("set", self._number, {"value": value, "cursor": self._cursor})

    def get(self, index1, index2=None):
        start = self._offset(index1)
        end = start + 1 if index2 is None else self._offset(index2)
        return (self._value + "\n")[start:end]

    def insert(self, index, chars, *args):
        if str(self.cget("state")) == "disabled":
            return
        at, chars = min(self._offset(index), len(self._value)), str(chars)
        cursor = self._cursor + (len(chars) if at <= self._cursor else 0)
        self._store(self._value[:at] + chars + self._value[at:], cursor)

    def delete(self, index1, index2=None):
        if str(self.cget("state")) == "disabled":
            return
        start = self._offset(index1)
        end = start + 1 if index2 is None else self._offset(index2)
        if end > start:
            cursor = self._cursor
            if cursor > start:
                cursor = max(start, cursor - (end - start))
            self._store(self._value[:start] + self._value[end:], cursor)

    def replace(self, index1, index2, chars, *args):
        at = self.index(index1)
        self.delete(index1, index2)
        self.insert(at, chars)

    def see(self, index):
        _loop.send("see", self._number, min(self._offset(index), len(self._value)))

    def mark_set(self, name, index):
        at = min(self._offset(index), len(self._value))
        if name == "insert":
            self._cursor = at
            _loop.send("set", self._number, {"cursor": at})
        self._marks[name] = at

    def search(self, pattern, index, stopindex=None, nocase=None, regexp=None, count=None, **other):
        flags = re.IGNORECASE if nocase else 0
        found = re.compile(pattern if regexp else re.escape(pattern), flags).search(
            self._value, min(self._offset(index), len(self._value)),
            self._offset(stopindex) if stopindex else len(self._value))
        if not found:
            return ""
        if count is not None:
            count.set(found.end() - found.start())
        return self.index(f"1.0+{found.start()}c")

    def edit_modified(self, value=None):
        if value is None:
            return self._modified
        self._modified = _yes(value)

    # Coloured parts of a text are not drawn, but programs that use them run.
    def tag_add(self, name, index1, *args):
        if name == "sel":
            self._selection = (self._offset(index1), min(self._offset(args[0]), len(self._value)))
            _loop.send("set", self._number, {"selection": self._selection})

    def tag_configure(self, name, cnf=None, **options):
        self._tags[name] = options

    tag_config = tag_configure

    def tag_remove(self, name, *args):
        pass

    def tag_names(self, index=None):
        return ("sel", *self._tags)

    def tag_ranges(self, name):
        return ()

    def tag_delete(self, *names):
        for name in names:
            self._tags.pop(name, None)

    def edit_undo(self):
        pass

    edit_redo = edit_reset = edit_separator = edit_undo


class Listbox(Widget, YView):
    _kind = "Listbox"
    _defaults = {"background": "#ffffff", "foreground": "#000000", "borderwidth": 1,
                 "relief": "sunken", "width": 20, "height": 10, "selectmode": "browse",
                 "state": "normal"}

    def __init__(self, master=None, cnf=None, **options):
        self._items, self._chosen, self._active = [], [], 0
        Widget.__init__(self, master, cnf, **options)

    def _linked(self, options):
        if "listvariable" in options:
            self._watch("listvariable", options["listvariable"], self._from_variable)

    def _from_variable(self):
        value = self._watching["listvariable"][0]._value
        self._items = [str(v) for v in (value.split() if isinstance(value, str) else value)]
        self._show()

    def _show(self):
        self._chosen = [i for i in self._chosen if i < len(self._items)]
        _loop.send("set", self._number, {"items": self._items, "chosen": self._chosen})

    def _on_page(self, kind, event):
        if kind == "choose":
            self._chosen, self._active = event["chosen"], event["active"]
            self._fire({"kind": "Virtual", "virtual": "<<ListboxSelect>>"})

    def index(self, where):
        if isinstance(where, (tuple, list)) and len(where) == 1:
            where = where[0]        # the result of curselection()
        text = str(where)
        if text == "end":
            return len(self._items)
        if text in ("active", "anchor"):
            return self._active
        try:
            return int(text)
        except ValueError:
            raise TclError(f'bad listbox index "{where}"') from None

    def _range(self, first, last):
        start = self.index(first)
        end = start if last is None else self.index(last)
        end = min(end, len(self._items) - 1)
        if str(first) == "end":
            start = len(self._items) - 1
        return max(0, start), end

    def insert(self, index, *elements):
        at = max(0, min(self.index(index), len(self._items)))
        self._items[at:at] = [str(e) for e in elements]
        self._chosen = [i + len(elements) if i >= at else i for i in self._chosen]
        self._show()

    def delete(self, first, last=None):
        start, end = self._range(first, last)
        count = end - start + 1
        if count > 0:
            del self._items[start:end + 1]
            self._chosen = [i if i < start else i - count for i in self._chosen
                            if not start <= i <= end]
            self._show()

    def get(self, first, last=None):
        start, end = self._range(first, last)
        if last is None:
            return self._items[start] if 0 <= start < len(self._items) else ""
        return tuple(self._items[start:end + 1])

    def size(self):
        return len(self._items)

    def curselection(self):
        return tuple(sorted(self._chosen))

    def selection_set(self, first, last=None):
        start, end = self._range(first, last)
        self._chosen = sorted({*self._chosen, *range(start, end + 1)})
        self._show()

    select_set = selection_set

    def selection_clear(self, first, last=None):
        start, end = self._range(first, last)
        self._chosen = [i for i in self._chosen if not start <= i <= end]
        self._show()

    select_clear = selection_clear

    def selection_includes(self, index):
        return self.index(index) in self._chosen

    def activate(self, index):
        self._active = self.index(index)

    def see(self, index):
        _loop.send("see", self._number, self.index(index))

    def itemconfigure(self, index, cnf=None, **options):
        colours = {_ALIASES.get(key, key): _css(value) for key, value in {**(cnf or {}), **options}.items()}
        _loop.send("item", self._number, self.index(index), colours)

    itemconfig = itemconfigure

    def nearest(self, y):
        return self._active


class Scale(Widget):
    _kind = "Scale"
    _defaults = {"background": "#f0f0f0", "foreground": "#000000", "from_": 0, "to": 100,
                 "resolution": 1, "orient": "vertical", "length": 100, "showvalue": 1,
                 "state": "normal"}

    def __init__(self, master=None, cnf=None, **options):
        self._value = None
        Widget.__init__(self, master, cnf, **options)
        if self._value is None:
            self.set(self.cget("from_"), False)

    def _linked(self, options):
        if "variable" in options:
            self._watch("variable", options["variable"], self._from_variable)

    def _from_variable(self):
        self._store(self._watching["variable"][0].get())

    def _store(self, value):
        low, high = float(self.cget("from_")), float(self.cget("to"))
        step = float(self.cget("resolution"))
        value = max(min(low, high), min(float(value), max(low, high)))
        if step > 0:
            value = round(round(value / step) * step, 10)
        self._value = int(value) if value == int(value) and step == int(step) else value
        _loop.send("set", self._number, {"value": self._value})

    def _on_page(self, kind, event):
        if kind == "slide":
            self.set(event["value"])

    def get(self):
        return self._value

    def set(self, value, tell=True):
        old = self._value
        self._store(value)
        if "variable" in self._watching:
            variable, own = self._watching["variable"]
            variable._watchers.remove(own)
            variable.set(self._value)
            variable._watchers.append(own)
        if tell and old != self._value and callable(self._options.get("command")):
            self._options["command"](str(self._value))


class Scrollbar(Widget):
    """The page shows its own scrollbars, so this one stays hidden."""
    _kind = "Scrollbar"

    def set(self, first, last):
        self._ends = (float(first), float(last))

    _ends = (0.0, 1.0)

    def get(self):
        return self._ends


class Menu(Widget):
    _kind = "Menu"

    def __init__(self, master=None, cnf=None, **options):
        self._entries = []
        Widget.__init__(self, master, cnf, **options)

    def _show(self):
        entries = []
        for entry in self._entries:
            entries.append({"type": entry["type"], "label": str(entry.get("label", "")),
                            "accelerator": str(entry.get("accelerator", "")),
                            "disabled": str(entry.get("state", "")) == "disabled",
                            "menu": entry["menu"]._number if entry.get("menu") else 0,
                            "checked": self._checked(entry)})
        _loop.send("set", self._number, {"entries": entries})

    @staticmethod
    def _checked(entry):
        variable = entry.get("variable")
        if variable is None:
            return False
        value = entry.get("value", "") if entry["type"] == "radiobutton" else entry.get("onvalue", 1)
        return str(variable._value) == str(value) or (value == 1 and variable._value is True)

    def _add(self, kind, cnf, options, at=None):
        entry = {**(cnf or {}), **options, "type": kind}
        self._entries.insert(len(self._entries) if at is None else at, entry)
        if entry.get("variable") is not None:
            entry["variable"]._watchers.append(self._show)
        self._show()

    def add(self, itemType, cnf=None, **options):
        self._add(itemType, cnf, options)

    def add_command(self, cnf=None, **options):
        self._add("command", cnf, options)

    def add_cascade(self, cnf=None, **options):
        self._add("cascade", cnf, options)

    def add_separator(self, cnf=None, **options):
        self._add("separator", cnf, options)

    def add_checkbutton(self, cnf=None, **options):
        self._add("checkbutton", cnf, options)

    def add_radiobutton(self, cnf=None, **options):
        self._add("radiobutton", cnf, options)

    def insert_command(self, index, cnf=None, **options):
        self._add("command", cnf, options, self.index(index))

    def index(self, where):
        if where in ("end", "last"):
            return len(self._entries) - 1 if self._entries else None
        if isinstance(where, int):
            return where
        for i, entry in enumerate(self._entries):
            if entry.get("label") == where:
                return i
        raise TclError(f'bad menu entry index "{where}"')

    def entryconfigure(self, index, cnf=None, **options):
        self._entries[self.index(index)].update({**(cnf or {}), **options})
        self._show()

    entryconfig = entryconfigure

    def entrycget(self, index, option):
        return self._entries[self.index(index)].get(option, "")

    def delete(self, first, last=None):
        if self._entries:
            start = self.index(first)
            del self._entries[start:(self.index(last) if last is not None else start) + 1]
            self._show()

    def invoke(self, index):
        entry = self._entries[self.index(index)]
        variable = entry.get("variable")
        if entry["type"] == "checkbutton" and variable is not None:
            variable.set(entry.get("offvalue", 0) if self._checked(entry) else entry.get("onvalue", 1))
        elif entry["type"] == "radiobutton" and variable is not None:
            variable.set(entry.get("value", entry.get("label", "")))
        if callable(entry.get("command")):
            return entry["command"]()

    def _on_page(self, kind, event):
        if kind == "menu":
            self.invoke(event["index"])

    def tk_popup(self, x, y, entry=""):
        _loop.send("popup", self._number, x, y)

    post = tk_popup

    def unpost(self):
        pass


class Menubutton(Label):
    _kind = "Menubutton"
    _defaults = {**Button._defaults}


class OptionMenu(Widget):
    _kind = "Optionmenu"
    _defaults = {"background": "#f0f0f0", "foreground": "#000000"}

    def __init__(self, master, variable, value, *values, **options):
        command = options.pop("command", None)
        self._variable, self._choices = variable, [str(v) for v in (value, *values)]
        Widget.__init__(self, master, None, **options)
        self._options["command"] = command
        _loop.send("set", self._number, {"values": self._choices})
        self._watch("textvariable", variable, self._text_changed)

    def _text_changed(self):
        _loop.send("set", self._number, {"value": str(self._variable._value)})

    def _on_page(self, kind, event):
        if kind == "pick":
            self._variable.set(event["value"])
            if self._options.get("command"):
                self._options["command"](event["value"])


# ---------------------------------------------------------------- images

def _image_number(image):
    if image in ("", None):
        return 0
    for number, known in _images.items():
        if str(known) == str(image):
            return number
    raise TclError(f'image "{image}" doesn\'t exist')


class Image:
    def __init__(self, imgtype="photo", name=None, cnf=None, master=None, **options):
        _need_root()
        self._number = next(_numbers)
        self.name = name or f"pyimage{self._number}"
        self._size = (int(options.get("width", 0)), int(options.get("height", 0)))
        self._pixels = {}
        self._options = options
        _images[self._number] = self
        data, path = options.get("data"), options.get("file")
        if path:
            try:
                with open(path, "rb") as file:
                    data = file.read()
            except OSError:
                raise TclError(f'couldn\'t open "{path}": no such file or directory') from None
        if data:
            self._load(data)

    def _load(self, data):
        import base64
        import struct
        if isinstance(data, str):
            data = base64.b64decode(data)
        kind = "png" if data[:4] == b"\x89PNG" else "gif" if data[:3] == b"GIF" else \
            "jpeg" if data[:2] == b"\xff\xd8" else None
        if kind is None:
            raise TclError("couldn't recognize image data")
        if kind == "png":
            self._size = struct.unpack(">II", data[16:24])
        elif kind == "gif":
            self._size = struct.unpack("<HH", data[6:10])
        self._send(f"data:image/{kind};base64,{base64.b64encode(data).decode()}")

    def _send(self, address):
        _loop.send("image", self._number, address)

    def __str__(self):
        return self.name

    def width(self):
        return self._size[0]

    def height(self):
        return self._size[1]

    def configure(self, **options):
        if options.get("data") or options.get("file"):
            Image.__init__(self, name=self.name, **options)

    config = configure

    def __getitem__(self, key):
        return self._options.get(key, "")

    def __setitem__(self, key, value):
        self.configure(**{key: value})


class PhotoImage(Image):
    def __init__(self, name=None, cnf=None, master=None, **options):
        Image.__init__(self, "photo", name, cnf, master, **options)

    def put(self, data, to=None):
        """Set pixels: a colour, or rows such as "{red blue} {green white}"."""
        x, y = (to[0], to[1]) if to else (0, 0)
        if isinstance(data, str):
            rows = [row.split() for row in re.findall(r"\{([^}]*)\}", data)] or [data.split()]
        else:
            rows = [row.split() if isinstance(row, str) else list(row) for row in data]
        if to and len(to) == 4:
            rows = [[rows[0][0]] * (to[2] - x)] * (to[3] - y)
        points = [[x, y, [[_css(c) for c in row] for row in rows]]]
        for j, row in enumerate(rows):
            for i, colour in enumerate(row):
                self._pixels[x + i, y + j] = colour
        self._size = (max(self._size[0], x + max(map(len, rows))), max(self._size[1], y + len(rows)))
        _loop.send("pixels", self._number, *self._size, points)

    def get(self, x, y):
        return _rgb(self._pixels.get((x, y), "#000000"))

    def blank(self):
        self._pixels.clear()
        _loop.send("image", self._number, "")

    def _resized(self, x, y):
        new = PhotoImage()
        new._size = (max(1, math.ceil(self._size[0] * x)), max(1, math.ceil(self._size[1] * y)))
        _loop.send("resize", new._number, self._number, *new._size)
        return new

    def copy(self):
        return self._resized(1, 1)

    def zoom(self, x, y=""):
        return self._resized(x, y or x)

    def subsample(self, x, y=""):
        return self._resized(1 / x, 1 / (y or x))


class BitmapImage(Image):
    pass


# ---------------------------------------------------------------- canvas

_ITEM_COLOURS = {"fill", "outline", "activefill", "activeoutline", "disabledfill"}
_ITEM_OPTIONS = _ITEM_COLOURS | set("""
width activewidth dash dashoffset arrow arrowshape smooth splinesteps capstyle joinstyle tags
state start extent style text font anchor justify angle image activeimage window height stipple
outlinestipple offset underline""".split())


class Canvas(Widget, YView):
    _kind = "Canvas"
    _defaults = {"background": "#f0f0f0", "borderwidth": 0, "highlightthickness": 2,
                 "highlightbackground": "#f0f0f0", "width": 378, "height": 265, "relief": "flat"}

    def __init__(self, master=None, cnf=None, **options):
        self._items, self._next, self._tagged = {}, itertools.count(1), {}
        self._offset, self._hover, self._boxes = (0, 0), None, {}
        Widget.__init__(self, master, cnf, **options)

    # ---- making items

    def _create(self, kind, args, options):
        if args and isinstance(args[-1], dict):
            options = {**args[-1], **options}
            args = args[:-1]
        points = [float(_pixels(p)) for p in _flat(args)]
        if len(points) % 2:
            raise TclError(f"wrong # coordinates: expected an even number, got {len(points)}")
        if kind in ("rectangle", "oval", "arc") and len(points) != 4:
            raise TclError(f"wrong # coordinates: expected 4, got {len(points)}")
        if kind == "line" and len(points) < 4:
            raise TclError(f"wrong # coordinates: expected at least 4, got {len(points)}")
        if kind in ("rectangle", "oval", "arc"):
            points = [min(points[0], points[2]), min(points[1], points[3]),
                      max(points[0], points[2]), max(points[1], points[3])]
        number = next(self._next)
        item = {"kind": kind, "points": points, "tags": (), "options": {}}
        self._items[number] = item
        wire = self._item_wire(item, options)
        _loop.send("draw", self._number, number, kind, points, wire)
        return number

    def _item_wire(self, item, options):
        result = {}
        for key, value in options.items():
            key = key.rstrip("_")
            if key not in _ITEM_OPTIONS:
                raise TclError(f'unknown option "-{key}"')
            if key == "tags":
                item["tags"] = tuple(value.split()) if isinstance(value, str) else tuple(map(str, _flat([value])))
                continue
            item["options"][key] = value
            if key in _ITEM_COLOURS:
                result[key] = _css(value)
            elif key == "font":
                result[key] = _font(value)
            elif key == "image":
                result[key] = getattr(value, "_number", None) or _image_number(value)
            elif key == "window":
                result[key] = value._number if value else 0
            elif key == "width":
                result[key] = float(_pixels(value or 0))
            elif key == "dash":
                if isinstance(value, str):
                    value = [int(v) for v in value.split()] if value[:1].isdigit() else [6, 4]
                result[key] = [value] if isinstance(value, int) else list(value or ())
            elif isinstance(value, (int, float, bool)):
                result[key] = value
            else:
                result[key] = str(value)
        return result

    def create_line(self, *args, **options):
        return self._create("line", args, options)

    def create_rectangle(self, *args, **options):
        return self._create("rectangle", args, options)

    def create_oval(self, *args, **options):
        return self._create("oval", args, options)

    def create_arc(self, *args, **options):
        return self._create("arc", args, options)

    def create_polygon(self, *args, **options):
        return self._create("polygon", args, options)

    def create_text(self, *args, **options):
        return self._create("text", args, options)

    def create_image(self, *args, **options):
        return self._create("image", args, options)

    create_bitmap = create_image

    def create_window(self, *args, **options):
        number = self._create("window", args, options)
        if options.get("window"):
            options["window"]._manager = "canvas"
        return number

    # ---- finding items

    def _find(self, who):
        if isinstance(who, int):
            return [who] if who in self._items else []
        text = str(who)
        if text.isdigit():
            return [int(text)] if int(text) in self._items else []
        if text == "all":
            return list(self._items)
        if text == "current":
            return [self._hover] if self._hover in self._items else []
        if "&&" in text or "||" in text:
            result = [set(self._find(p.strip())) for p in re.split(r"&&|\|\|", text)]
            wanted = set.intersection(*result) if "&&" in text else set.union(*result)
            return [i for i in self._items if i in wanted]
        return [i for i, item in self._items.items() if text in item["tags"]]

    def find_withtag(self, who):
        return tuple(self._find(who))

    def find_all(self):
        return tuple(self._items)

    def _box(self, number):
        """The rectangle around one item."""
        item = self._items[number]
        points, options = item["points"], item["options"]
        kind = item["kind"]
        if not points or str(options.get("state", "")) == "hidden":
            return None
        if kind in ("text", "image", "window"):
            width, height = self._natural(kind, options)
            anchor = str(options.get("anchor", "center"))
            x = points[0] - (0 if "w" in anchor else width if "e" in anchor[-1:] else width / 2)
            y = points[1] - (0 if anchor[:1] == "n" else height if anchor[:1] == "s" else height / 2)
            return x, y, x + width, y + height
        extra = float(options.get("width", 1) or 0) / 2 if kind == "line" or options.get("outline", "x") else 0
        return (min(points[0::2]) - extra, min(points[1::2]) - extra,
                max(points[0::2]) + extra, max(points[1::2]) + extra)

    @staticmethod
    def _natural(kind, options):
        if kind == "image":
            image = options.get("image")
            image = image if hasattr(image, "_size") else _images.get(_image_number(image))
            return image._size if image else (0, 0)
        if kind == "window":
            widget = options.get("window")
            size = (widget._size if widget else None) or (0, 0)
            return float(options.get("width") or size[0]), float(options.get("height") or size[1])
        from .font import _measure
        return _measure(str(options.get("text", "")), options.get("font"), options.get("width", 0))

    def bbox(self, *who):
        boxes = [box for name in who for number in self._find(name) if (box := self._box(number))]
        if not boxes:
            return None
        return (math.floor(min(b[0] for b in boxes)) - 1, math.floor(min(b[1] for b in boxes)) - 1,
                math.ceil(max(b[2] for b in boxes)) + 1, math.ceil(max(b[3] for b in boxes)) + 1)

    def _distance(self, number, x, y):
        """How far a point is from an item. 0 means inside it."""
        item = self._items[number]
        box, points, options = self._box(number), item["points"], item["options"]
        if box is None:
            return math.inf
        half = float(options.get("width", 1) or 0) / 2 if item["kind"] not in ("text", "window") else 0
        if item["kind"] == "line" or (item["kind"] == "polygon" and points):
            closed = item["kind"] == "polygon"
            ends = points + points[:2] if closed else points
            near = min((_to_segment(x, y, *ends[i:i + 4]) for i in range(0, len(ends) - 3, 2)),
                       default=math.inf)
            if closed and options.get("fill", "black") != "" and _inside(x, y, points):
                return 0
            return max(0, near - half)
        if item["kind"] in ("oval", "arc"):
            cx, cy = (points[0] + points[2]) / 2, (points[1] + points[3]) / 2
            rx, ry = max((points[2] - points[0]) / 2, .5), max((points[3] - points[1]) / 2, .5)
            part = math.hypot((x - cx) / rx, (y - cy) / ry)
            edge = abs(part - 1) * min(rx, ry)
            if part <= 1 and options.get("fill"):
                return 0
            return max(0, edge - half)
        if item["kind"] == "rectangle" and not options.get("fill") and \
                box[0] <= x <= box[2] and box[1] <= y <= box[3]:
            return max(0, min(x - points[0], points[2] - x, y - points[1], points[3] - y) - half)
        return math.hypot(max(box[0] - x, 0, x - box[2]), max(box[1] - y, 0, y - box[3]))

    def find_closest(self, x, y, halo=None, start=None):
        best = min(reversed(list(self._items)), key=lambda i: self._distance(i, x, y), default=None)
        return () if best is None else (best,)

    def find_overlapping(self, x1, y1, x2, y2):
        return tuple(i for i in self._items if (b := self._box(i)) and
                     b[0] <= x2 and b[2] >= x1 and b[1] <= y2 and b[3] >= y1)

    def find_enclosed(self, x1, y1, x2, y2):
        return tuple(i for i in self._items if (b := self._box(i)) and
                     b[0] >= x1 and b[2] <= x2 and b[1] >= y1 and b[3] <= y2)

    def find_above(self, who):
        order = list(self._items)
        found = self._find(who)
        return tuple(order[order.index(found[-1]) + 1:][:1]) if found else ()

    # ---- changing items

    def coords(self, who, *points):
        found = self._find(who)
        points = [float(_pixels(p)) for p in _flat(points)]
        if not points:
            return list(self._items[found[0]]["points"]) if found else []
        if found:
            self._items[found[0]]["points"] = points
            _loop.send("coords", self._number, found[0], points)

    def move(self, who, dx, dy):
        dx, dy = float(_pixels(dx)), float(_pixels(dy))
        for number in self._find(who):
            item = self._items[number]
            item["points"] = [p + (dy if i % 2 else dx) for i, p in enumerate(item["points"])]
            _loop.send("coords", self._number, number, item["points"])

    def moveto(self, who, x="", y=""):
        box = self.bbox(who)
        if box:
            self.move(who, 0 if x == "" else x - box[0], 0 if y == "" else y - box[1])

    def scale(self, who, x0, y0, sx, sy):
        for number in self._find(who):
            item = self._items[number]
            item["points"] = [(y0 + (p - y0) * sy) if i % 2 else (x0 + (p - x0) * sx)
                              for i, p in enumerate(item["points"])]
            _loop.send("coords", self._number, number, item["points"])

    def itemconfigure(self, who, cnf=None, **options):
        options = {**(cnf if isinstance(cnf, dict) else {}), **options}
        found = self._find(who)
        if not options:
            return {key: (key, "", "", "", value) for key, value in
                    (self._items[found[0]]["options"] if found else {}).items()}
        for number in found:
            wire = self._item_wire(self._items[number], options)
            if wire:
                _loop.send("item", self._number, number, wire)

    itemconfig = itemconfigure

    def itemcget(self, who, option):
        found = self._find(who)
        if not found:
            return ""
        if option == "tags":
            return " ".join(self._items[found[0]]["tags"])
        item = self._items[found[0]]
        default = {"fill": "black" if item["kind"] in ("line", "text", "polygon") else "",
                   "outline": "" if item["kind"] == "polygon" else "black", "width": "1.0"}
        return str(item["options"].get(option, default.get(option, "")))

    def delete(self, *who):
        for name in who:
            for number in self._find(name):
                del self._items[number]
                self._tagged.pop(number, None)
                _loop.send("erase", self._number, number)

    def type(self, who):
        found = self._find(who)
        return self._items[found[0]]["kind"] if found else None

    def _reorder(self, moving, at):
        order = [i for i in self._items if i not in moving]
        order[at:at] = moving
        self._items = {i: self._items[i] for i in order}
        _loop.send("order", self._number, order)

    def tag_raise(self, who, above=None):
        moving = self._find(who)
        rest = [i for i in self._items if i not in moving]
        target = [i for i in self._find(above) if i in rest] if above is not None else []
        if moving:
            self._reorder(moving, rest.index(target[-1]) + 1 if target else len(rest))

    lift = tkraise = tag_raise

    def tag_lower(self, who, below=None):
        moving = self._find(who)
        rest = [i for i in self._items if i not in moving]
        target = [i for i in self._find(below) if i in rest] if below is not None else []
        if moving:
            self._reorder(moving, rest.index(target[0]) if target else 0)

    lower = tag_lower

    def gettags(self, who):
        found = self._find(who)
        return self._items[found[0]]["tags"] if found else ()

    def addtag_withtag(self, tag, who):
        for number in self._find(who):
            item = self._items[number]
            if tag not in item["tags"]:
                item["tags"] = (*item["tags"], tag)

    def dtag(self, who, tag=None):
        for number in self._find(who):
            item = self._items[number]
            item["tags"] = tuple(t for t in item["tags"] if t != (tag or who))

    def insert(self, who, index, text):
        for number in self._find(who):
            old = str(self._items[number]["options"].get("text", ""))
            at = len(old) if index == "end" else int(index)
            self.itemconfigure(number, text=old[:at] + text + old[at:])

    def dchars(self, who, first, last=None):
        for number in self._find(who):
            old = str(self._items[number]["options"].get("text", ""))
            end = len(old) if last == "end" else int(first if last is None else last) + 1
            self.itemconfigure(number, text=old[:int(first)] + old[end:])

    # ---- events of items

    def tag_bind(self, who, sequence=None, func=None, add=None):
        key = int(who) if str(who).isdigit() else str(who)
        if sequence and any(word in sequence for word in ("Motion", "Enter", "Leave")):
            _loop.send("motion")
        return self._bind(self._tagged.setdefault(key, {}), sequence, func, add)

    def tag_unbind(self, who, sequence, funcid=None):
        key = int(who) if str(who).isdigit() else str(who)
        self._tagged.get(key, {}).pop(_sequence(sequence), None)

    def _tables(self, number):
        if number not in self._items:
            return []
        return [table for key in (number, *self._items[number]["tags"], "all")
                if (table := self._tagged.get(key))]

    _held = None

    def _from_page(self, event):
        if self._tagged and "x" in event:
            x, y = self.canvasx(event["x"]), self.canvasy(event["y"])
            over = next((i for i in reversed(list(self._items))
                         if self._distance(i, x, y) <= 1), None)
            # While a button is down, the item that was clicked gets the events.
            if self._held is None and over != self._hover:
                self._tell(self._hover, {**event, "kind": "Leave", "detail": ""})
                self._hover = over
                self._tell(over, {**event, "kind": "Enter", "detail": ""})
            if event["kind"] == "Button":
                self._held = over
            self._tell(over if self._held is None else self._held, event)
            if event["kind"] == "ButtonRelease":
                self._held = None
        Widget._from_page(self, event)

    def _tell(self, number, event):
        info = Event(type=EventType(event["kind"]), widget=self, x=event["x"], y=event["y"],
                     x_root=event.get("xr", 0), y_root=event.get("yr", 0),
                     num=event.get("detail", "??"), state=event.get("state", 0),
                     delta=event.get("delta", 0))
        for table in self._tables(number):
            for name in _candidates(event):
                if table.get(name):
                    for function in list(table[name]):
                        _loop.guarded(function, info)
                    break

    def _on_page(self, kind, event):
        if kind == "offset":
            self._offset = (event["x"], event["y"])

    # ---- positions

    def canvasx(self, x, gridspacing=None):
        value = float(x) + self._offset[0]
        return round(value / gridspacing) * gridspacing if gridspacing else value

    def canvasy(self, y, gridspacing=None):
        value = float(y) + self._offset[1]
        return round(value / gridspacing) * gridspacing if gridspacing else value

    def configure(self, cnf=None, **options):
        result = Widget.configure(self, cnf, **options)
        region = self._options.get("scrollregion")
        if region and ({"scrollregion", "width"} & {*options, *(cnf if isinstance(cnf, dict) else ())}):
            # The page sends the exact value later, when the size is known.
            numbers = [float(n) for n in (region.split() if isinstance(region, str) else region)]
            edge = _pixels(self.cget("borderwidth")) + _pixels(self.cget("highlightthickness"))
            self._offset = (numbers[0] - edge, numbers[1] - edge)
        return result

    config = configure

    def scan_mark(self, x, y):
        self._scan = (x, y)

    def scan_dragto(self, x, y, gain=10):
        pass

    def postscript(self, *args, **options):
        raise TclError("postscript() is not available in Indimi")


def _to_segment(x, y, x1, y1, x2, y2):
    length = (x2 - x1) ** 2 + (y2 - y1) ** 2
    part = 0 if not length else max(0, min(1, ((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) / length))
    return math.hypot(x - x1 - part * (x2 - x1), y - y1 - part * (y2 - y1))


def _inside(x, y, points):
    found = False
    pairs = list(zip(points[0::2], points[1::2]))
    for (x1, y1), (x2, y2) in zip(pairs, pairs[1:] + pairs[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            found = not found
    return found


def mainloop(n=0):
    _need_root().mainloop(n)


def image_names():
    return _need_root().image_names()


__all__ = [name for name in globals() if not name.startswith("_")
           and name not in ("itertools", "math", "os", "re", "sys", "constants")]
