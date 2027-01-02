"""Just enough of FastAPI and pydantic to run the studio's own backend/*.py unchanged, with no new libraries.

Used only inside worker.py. It enforces the same field rules (type, length, range, pattern, validators)."""
import importlib
import json
import re
import sys
import types
import typing

ROUTES = []


class HTTPException(Exception):
    def __init__(self, status_code, detail=""):
        super().__init__(detail)
        self.status_code, self.detail = status_code, detail


class APIRouter:
    def __init__(self, prefix="", **_):
        self.prefix = prefix

    def _add(self, method, path):
        def keep(fn):
            pattern = re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", self.prefix + path)
            ROUTES.append((method, re.compile(pattern + r"\Z"), fn))
            return fn
        return keep

    def get(self, path, **_):
        return self._add("GET", path)

    def post(self, path, **_):
        return self._add("POST", path)


class _Field:
    def __init__(self, default=..., default_factory=None, **rules):
        self.default, self.factory, self.rules = default, default_factory, rules


def Field(default=..., **kw):
    return _Field(default, **kw)


def field_validator(*names, **_):
    def mark(fn):
        real = fn.__func__ if isinstance(fn, classmethod) else fn
        real._checks = names
        return classmethod(real)
    return mark


def _fit(value, kind, where):
    """value converted to the annotated type, or ValueError."""
    origin, args = typing.get_origin(kind), typing.get_args(kind)
    bad = ValueError(f"'{where}' has the wrong type")
    if kind is typing.Any:
        return value
    if origin is typing.Literal:
        if value not in args:
            raise ValueError(f"'{where}' must be one of: {', '.join(map(str, args))}")
        return value
    if origin in (typing.Union, types.UnionType):
        if value is None and type(None) in args:
            return None
        for one in sorted((a for a in args if a is not type(None)), key=lambda a: a is not type(value)):
            try:
                return _fit(value, one, where)
            except ValueError:
                pass
        raise bad
    if origin is list:
        if not isinstance(value, list):
            raise bad
        return [_fit(v, args[0], where) for v in value] if args else value
    if origin is tuple:
        if not isinstance(value, (list, tuple)) or len(value) != len(args):
            raise bad
        return tuple(_fit(v, a, where) for v, a in zip(value, args))
    if origin is dict:
        if not isinstance(value, dict):
            raise bad
        return {_fit(k, args[0], where): _fit(v, args[1], where) for k, v in value.items()} if args else value
    if kind is bool:
        if not isinstance(value, bool):
            raise bad
        return value
    if kind in (int, float):
        if isinstance(value, bool):
            raise bad
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise bad
        if number != number or number in (float("inf"), float("-inf")) or (kind is int and number != int(number)):
            raise bad
        return kind(number)
    if isinstance(kind, type) and not isinstance(value, kind):
        raise bad
    return value


class BaseModel:
    def __init__(self, **given):
        cls = type(self)
        hints = typing.get_type_hints(cls)
        checks = {}
        for klass in reversed(cls.__mro__):
            for name, item in vars(klass).items():
                fn = getattr(item, "__func__", None)
                for field in getattr(fn, "_checks", ()):
                    checks.setdefault(field, []).append(name)
        for name, kind in hints.items():
            spec = getattr(cls, name, ...)
            if not isinstance(spec, _Field):
                spec = _Field(spec)
            if name not in given:
                if spec.factory:
                    value = spec.factory()
                elif spec.default is not ...:
                    value = spec.default
                else:
                    raise ValueError(f"'{name}' is missing")
            else:
                value = _fit(given[name], kind, name)
                _rules(value, spec.rules, name)
                for check in checks.get(name, ()):
                    value = getattr(cls, check)(value)
            setattr(self, name, value)


def _rules(value, rules, name):
    if value is None:
        return
    for rule, limit in rules.items():
        ok = {"min_length": lambda: len(value) >= limit, "max_length": lambda: len(value) <= limit,
              "ge": lambda: value >= limit, "le": lambda: value <= limit, "gt": lambda: value > limit,
              "lt": lambda: value < limit, "pattern": lambda: re.search(limit, value)}.get(rule)
        if ok and not ok():
            raise ValueError(f"'{name}' is outside the allowed range ({rule} {limit})")


def _load():
    if ROUTES:
        return
    fastapi, pydantic = types.ModuleType("fastapi"), types.ModuleType("pydantic")
    fastapi.APIRouter, fastapi.HTTPException = APIRouter, HTTPException
    fastapi.Query = Field     # imported by physics_api, not used for any parameter
    pydantic.BaseModel, pydantic.Field, pydantic.field_validator = BaseModel, Field, field_validator
    sys.modules["fastapi"], sys.modules["pydantic"] = fastapi, pydantic
    for name in ("project_api", "pcb_api", "hdl_api", "automation_api", "physics_api", "em_api"):
        importlib.import_module("backend." + name)


def handle(method, path, body):
    """(status, answer) for one of the studio's /api/... addresses."""
    _load()
    for verb, pattern, fn in ROUTES:
        found = pattern.match(path)
        if not found or verb != method:
            continue
        try:
            given = found.groupdict()
            models = [(k, v) for k, v in typing.get_type_hints(fn).items()
                      if k != "return" and isinstance(v, type) and issubclass(v, BaseModel)]
            for key, model in models:
                if not isinstance(body, dict):
                    return 422, {"detail": "Send a JSON object."}
                given[key] = model(**body)
            return 200, fn(**given)
        except HTTPException as e:
            return e.status_code, {"detail": e.detail}
        except (ValueError, TypeError, KeyError) as e:
            return 422, {"detail": f"{type(e).__name__}: {e}"[:1500]}
    return 404, {"detail": "No such address."}


def catalogue():
    """Every lab address with the fields it takes, read from the code, so new labs need no edits elsewhere."""
    _load()
    out = []
    for verb, pattern, fn in ROUTES:
        path = re.sub(r"\(\?P<(\w+)>\[\^/\]\+\)", r"{\1}", pattern.pattern[:-2])
        fields = {}
        for name, model in typing.get_type_hints(fn).items():
            if name == "return" or not (isinstance(model, type) and issubclass(model, BaseModel)):
                continue
            for field, kind in typing.get_type_hints(model).items():
                spec = getattr(model, field, ...)
                default = spec.default if isinstance(spec, _Field) else spec
                text = str(kind).replace("typing.", "") if typing.get_args(kind) else getattr(kind, "__name__", str(kind))
                if default is not ...:
                    text += f" = {default!r}"
                elif isinstance(spec, _Field) and spec.factory:
                    text += " (optional)"
                if isinstance(spec, _Field) and spec.rules:
                    text += " " + ", ".join(f"{k} {v}" for k, v in spec.rules.items())
                fields[field] = text
        out.append({"method": verb, "path": path, "body": fields, "about": (fn.__doc__ or "").strip().split("\n")[0][:160]})
    return out
