"""The themed widgets of tkinter, for Indimi."""

import tkinter as _tk
from tkinter import _loop

_PAPER = {"background": "#f0f0f0", "foreground": "#000000"}


class Style:
    """Keeps style settings and uses the main ones: colours, fonts, padding."""
    _settings = {}

    def __init__(self, master=None):
        pass

    def configure(self, style, query_opt=None, **options):
        self._settings.setdefault(style, {}).update(options)
        for widget in list(_tk._widgets.values()):
            if isinstance(widget, _Themed) and style in widget._styles():
                widget._use_style()

    def map(self, style, query_opt=None, **options):
        return {}

    def lookup(self, style, option, state=None, default=None):
        return self._settings.get(style, {}).get(option, default or "")

    def layout(self, style, layoutspec=None):
        return []

    def theme_use(self, name=None):
        return "default" if name is None else None

    def theme_names(self):
        return ("default", "clam", "alt", "classic")

    def element_create(self, *args, **options):
        pass


class _Themed:
    _ttk = "TFrame"

    def __init__(self, master=None, **options):
        options.pop("class_", None)
        super().__init__(master, **options)
        self._use_style()

    def _styles(self):
        name = str(self._options.get("style") or self._ttk)
        parts = name.split(".")
        return [".", *(".".join(parts[i:]) for i in range(len(parts) - 1, -1, -1))]

    def _use_style(self):
        values = {}
        for name in self._styles():
            values.update(Style._settings.get(name, {}))
        known = {key: value for key, value in values.items()
                 if key in ("background", "foreground", "font", "padding", "borderwidth", "relief")
                 and key not in self._options}
        if known:
            _loop.send("set", self._number, self._wire(known))

    def state(self, spec=None):
        disabled = str(self.cget("state")) == "disabled"
        if spec is None:
            return ("disabled",) if disabled else ()
        for word in ([spec] if isinstance(spec, str) else spec):
            if word == "disabled":
                self.configure(state="disabled")
            elif word == "!disabled":
                self.configure(state="normal")
            elif word == "readonly":
                self.configure(state="readonly")

    def instate(self, spec, callback=None, *args):
        now = str(self.cget("state") or "normal")
        good = all((word.lstrip("!") == now) != word.startswith("!") for word in spec)
        if good and callback:
            return callback(*args)
        return good

    def configure(self, cnf=None, **options):
        result = super().configure(cnf, **options)
        if "style" in options or (isinstance(cnf, dict) and "style" in cnf):
            self._use_style()
        return result

    config = configure


Widget = _tk.Widget


class Frame(_Themed, _tk.Frame):
    _ttk = "TFrame"


class LabelFrame(_Themed, _tk.LabelFrame):
    _ttk = "TLabelframe"


class Label(_Themed, _tk.Label):
    _ttk = "TLabel"
    _defaults = {**_tk.Label._defaults, "borderwidth": 0, "anchor": "w", "padx": 0, "pady": 0}


class Button(_Themed, _tk.Button):
    _ttk = "TButton"
    _defaults = {**_tk.Button._defaults, "borderwidth": 1, "background": "#e6e6e6", "padx": 8}


class Entry(_Themed, _tk.Entry):
    _ttk = "TEntry"
    _defaults = {**_tk.Entry._defaults, "borderwidth": 1, "relief": "solid"}


class Spinbox(_Themed, _tk.Spinbox):
    _ttk = "TSpinbox"

    def set(self, value):
        self._store(str(value))


class Checkbutton(_Themed, _tk.Checkbutton):
    _ttk = "TCheckbutton"


class Radiobutton(_Themed, _tk.Radiobutton):
    _ttk = "TRadiobutton"


class Scrollbar(_Themed, _tk.Scrollbar):
    _ttk = "TScrollbar"


class PanedWindow(_Themed, _tk.PanedWindow):
    _ttk = "TPanedwindow"


Labelframe, Panedwindow, Menubutton = LabelFrame, PanedWindow, _tk.Menubutton


class Scale(_Themed, _tk.Scale):
    _ttk = "TScale"
    _defaults = {**_tk.Scale._defaults, "resolution": 0, "orient": "horizontal",
                 "showvalue": 0, "to": 1.0}


class Separator(_Themed, _tk.Frame):
    _ttk = "TSeparator"
    _kind = "Separator"
    _defaults = {"orient": "horizontal", "background": "#b5bcc5"}


class Sizegrip(_Themed, _tk.Frame):
    pass


class Combobox(_Themed, _tk.Entry):
    _ttk = "TCombobox"
    _kind = "Combobox"
    _defaults = {**_tk.Entry._defaults, "borderwidth": 1, "relief": "solid"}

    def _values(self):
        values = self._options.get("values", ())
        return [str(v) for v in (values.split() if isinstance(values, str) else values)]

    def current(self, index=None):
        values = self._values()
        if index is None:
            return values.index(self._value) if self._value in values else -1
        if not 0 <= index < len(values):
            raise _tk.TclError(f"Index {index} out of range")
        self._store(values[index])

    def set(self, value):
        self._store(str(value))

    def _on_page(self, kind, event):
        if kind == "pick":
            self._store(event["value"])
            self._fire({"kind": "Virtual", "virtual": "<<ComboboxSelected>>"})
        elif kind == "open":
            if callable(self._options.get("postcommand")):
                self._options["postcommand"]()
        else:
            super()._on_page(kind, event)


class OptionMenu(_tk.OptionMenu):
    def __init__(self, master, variable, default=None, *values, **options):
        if default is not None:
            variable.set(default)
        super().__init__(master, variable, *(values or (default or "",)), **options)


class Progressbar(_Themed, _tk.Widget):
    _ttk = "TProgressbar"
    _kind = "Progressbar"
    _defaults = {"length": 100, "maximum": 100, "value": 0, "mode": "determinate",
                 "orient": "horizontal"}
    _timer = None

    def _linked(self, options):
        if "variable" in options:
            self._watch("variable", options["variable"],
                        lambda: self.configure(value=self._watching["variable"][0].get()))

    def step(self, amount=1.0):
        top = float(self.cget("maximum"))
        self.configure(value=(float(self.cget("value")) + amount) % top)

    def start(self, interval=50):
        self.stop()

        def move():
            if self.winfo_exists():
                self.step()
                self._timer = self.after(interval or 50, move)
        self._timer = self.after(interval or 50, move)

    def stop(self):
        if self._timer:
            self.after_cancel(self._timer)
            self._timer = None


class Notebook(_Themed, _tk.Widget):
    _ttk = "TNotebook"
    _kind = "Notebook"
    _defaults = {"background": "#f0f0f0"}

    def __init__(self, master=None, **options):
        self._pages, self._current = [], None
        super().__init__(master, **options)

    def add(self, child, **options):
        self._pages.append([child, {"text": "", **options}])
        child._manager = "notebook"
        _loop.send("arrange", child._number, "notebook", {})
        if self._current is None:
            self._current = child
        self._show()

    def insert(self, position, child, **options):
        self.add(child, **options)

    def _show(self):
        _loop.send("set", self._number, {
            "tabs": [[child._number, str(options["text"])] for child, options in self._pages
                     if options.get("state") != "hidden"],
            "current": self._current._number if self._current else 0})

    def _which(self, tab):
        if isinstance(tab, int):
            return self._pages[tab][0]
        if tab == "current":
            return self._current
        return next(child for child, _ in self._pages if str(child) == str(tab))

    def select(self, tab=None):
        if tab is None:
            return str(self._current or "")
        self._current = self._which(tab)
        self._show()
        self._fire({"kind": "Virtual", "virtual": "<<NotebookTabChanged>>"})

    def index(self, tab):
        if tab == "end":
            return len(self._pages)
        return [child for child, _ in self._pages].index(self._which(tab))

    def tab(self, tab, option=None, **options):
        values = self._pages[self.index(tab)][1]
        if option:
            return values.get(option, "")
        values.update(options)
        self._show()
        return values

    def tabs(self):
        return tuple(str(child) for child, _ in self._pages)

    def forget(self, tab):
        child = self._which(tab)
        self._pages = [page for page in self._pages if page[0] is not child]
        if self._current is child:
            self._current = self._pages[0][0] if self._pages else None
        child._forget()
        self._show()

    hide = forget

    def _on_page(self, kind, event):
        if kind == "tab":
            self.select(next(i for i, (c, _) in enumerate(self._pages) if c._number == event["tab"]))


class Treeview(_Themed, _tk.Widget, _tk.YView):
    """A table. Rows can hold other rows; all rows are shown open."""
    _ttk = "Treeview"
    _kind = "Treeview"
    _defaults = {"height": 10, "selectmode": "extended", "show": "tree headings"}

    def __init__(self, master=None, **options):
        self._rows, self._order, self._chosen = {}, {"": []}, []
        self._heads, self._sizes, self._count, self._colours = {}, {}, 0, {}
        super().__init__(master, **options)

    def _columns(self):
        columns = self._options.get("columns", ())
        return columns.split() if isinstance(columns, str) else [str(c) for c in columns]

    def _name(self, column):
        if isinstance(column, int):
            return self._columns()[column]
        if str(column).startswith("#") and column != "#0":
            return self._columns()[int(column[1:]) - 1]
        return str(column)

    def _walk(self, parent="", depth=0):
        for row in self._order.get(parent, []):
            yield row, depth
            yield from self._walk(row, depth + 1)

    def _show(self):
        show = str(" ".join(self._options["show"]) if isinstance(self._options.get("show"), (list, tuple))
                   else self.cget("show"))
        names = (["#0"] if "tree" in show else []) + self._columns()
        rows = []
        for row, depth in self._walk():
            values = [str(v) for v in self._rows[row]["values"]]
            cells = ([self._rows[row]["text"]] if "tree" in show else []) + \
                [values[i] if i < len(values) else "" for i in range(len(self._columns()))]
            style = {}
            for tag in self._rows[row]["tags"]:
                style.update(self._colours.get(tag, {}))
            rows.append({"id": row, "cells": cells, "depth": depth, "style": style})
        _loop.send("set", self._number, {
            "heads": [{"text": str(self._heads.get(n, {}).get("text", "")), "name": n,
                       "width": self._sizes.get(n, {}).get("width", 200),
                       "anchor": str(self._sizes.get(n, {}).get("anchor", "w")),
                       "command": bool(self._heads.get(n, {}).get("command"))} for n in names],
            "headings": "headings" in show, "rows": rows, "chosen": self._chosen})

    def _linked(self, options):
        if {"columns", "show"} & set(options):
            self._show()

    def heading(self, column, option=None, **options):
        values = self._heads.setdefault(self._name(column), {})
        if option:
            return values.get(option, "")
        values.update(options)
        self._show()
        return values

    def column(self, column, option=None, **options):
        values = self._sizes.setdefault(self._name(column), {})
        if option:
            return values.get(option, "")
        values.update(options)
        self._show()
        return values

    def insert(self, parent, index, iid=None, **options):
        if iid is None:
            self._count += 1
            iid = f"I{self._count:03X}"
        iid = str(iid)
        if iid in self._rows:
            raise _tk.TclError(f"Item {iid} already exists")
        values = options.get("values", ())
        self._rows[iid] = {"text": str(options.get("text", "")), "parent": parent,
                           "values": values.split() if isinstance(values, str) else list(values),
                           "tags": self._tuple(options.get("tags", ()))}
        inside = self._order.setdefault(parent, [])
        inside.insert(len(inside) if index == "end" else int(index), iid)
        self._show()
        return iid

    @staticmethod
    def _tuple(value):
        return (value,) if isinstance(value, str) else tuple(value)

    def delete(self, *items):
        for item in _tk._flat(items):
            for child in list(self._order.get(item, [])):
                self.delete(child)
            if item not in self._rows:
                raise _tk.TclError(f"Item {item} not found")
            self._order[self._rows[item]["parent"]].remove(item)
            del self._rows[item]
        self._chosen = [i for i in self._chosen if i in self._rows]
        self._show()

    def get_children(self, item=None):
        return tuple(self._order.get(item or "", ()))

    def parent(self, item):
        return self._rows[item]["parent"]

    def index(self, item):
        return self._order[self._rows[item]["parent"]].index(item)

    def exists(self, item):
        return item in self._rows

    def move(self, item, parent, index):
        self._order[self._rows[item]["parent"]].remove(item)
        self._rows[item]["parent"] = parent
        inside = self._order.setdefault(parent, [])
        inside.insert(len(inside) if index == "end" else int(index), item)
        self._show()

    def item(self, item, option=None, **options):
        if item not in self._rows:
            raise _tk.TclError(f"Item {item} not found")
        row = self._rows[item]
        if not options:
            values = {"text": row["text"], "image": "", "values": list(row["values"]),
                      "open": True, "tags": list(row["tags"])}
            return values[option] if option else values
        for key, value in options.items():
            if key == "tags":
                value = self._tuple(value)
            if key != "open":
                row[key] = value
        self._show()

    def set(self, item, column=None, value=None):
        names, values = self._columns(), self._rows[item]["values"]
        if column is None:
            return dict(zip(names, values))
        place = names.index(self._name(column))
        if value is None:
            return values[place]
        values += [""] * (place + 1 - len(values))
        values[place] = value
        self._show()

    def selection(self):
        return tuple(self._chosen)

    def selection_set(self, *items):
        self._chosen = [str(i) for i in _tk._flat(items)]
        self._show()
        self._fire({"kind": "Virtual", "virtual": "<<TreeviewSelect>>"})

    def selection_add(self, *items):
        self.selection_set(*self._chosen, *items)

    def selection_remove(self, *items):
        gone = set(_tk._flat(items))
        self.selection_set(*(i for i in self._chosen if i not in gone))

    def focus(self, item=None):
        if item is None:
            return self._chosen[-1] if self._chosen else ""

    def see(self, item):
        _loop.send("see", self._number, [row for row, _ in self._walk()].index(item))

    def tag_configure(self, tag, option=None, **options):
        self._colours.setdefault(tag, {}).update(
            {key: _tk._css(value) for key, value in options.items() if "ground" in key})
        self._show()

    _over = ("", "")

    def identify_row(self, y):
        return self._over[0]

    def identify_column(self, x):
        return self._over[1]

    def _on_page(self, kind, event):
        if kind == "choose":
            self._chosen = event["chosen"]
            self._fire({"kind": "Virtual", "virtual": "<<TreeviewSelect>>"})
        elif kind == "over":
            self._over = (event["row"], event["column"])
        elif kind == "heading":
            command = self._heads.get(event["name"], {}).get("command")
            if command:
                command()


