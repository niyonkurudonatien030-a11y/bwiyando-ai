"""kubara.circuit.hierarchy -- subcircuit blocks, naming scopes and bus expansion.

Structural support for hierarchical netlists, used by :mod:`kubara.netlist.parser` (which owns the
recursive parse) and by :mod:`kubara.project.compiler` (which owns sheet hierarchy).  Nothing here
knows about MNA or device physics: a subcircuit is *text plus a naming scope*, which is what keeps
one set of element builders and one set of verification results valid at every level of a design.

Provided:

* :class:`Scope` -- a naming context. ``map_net`` sends a local port or local net to the flattened
  net name; ``mangle`` does the same for element references and model names; ``lookup`` resolves a
  net already in flattened form. The root scope is the identity, so a flat netlist behaves exactly
  as it did before hierarchy existed.
* :func:`expand_bus` -- ``D[7:0]`` -> ``[D7 ... D0]`` (MSB first, the hardware convention; ascending
  ranges are accepted and expanded low-to-high because the direction has to be explicit to mean
  anything).
* :func:`extract_subckts` -- splits a document into top-level lines plus nested ``.subckt`` blocks,
  and collects ``.global``/``.globpar`` names.
* :class:`Subckt` / :func:`parse_subckt_line` -- the declaration itself, including parameter defaults.

Nested definitions are kept in the parent block, so a three-level tree expands without any global
registry.  Self-instantiation is refused by the parser with an instance path, not by recursion depth.
"""
from __future__ import annotations

import re

from ..core.errors import NetlistError
from ..core.units import parse_value

__all__ = ["Scope", "Subckt", "Instance", "expand_bus", "extract_subckts", "parse_subckt_line"]

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_BUS = re.compile(r"^(?P<name>[A-Za-z_][A-Za-z0-9_]*?)\[\s*(?P<hi>\d+)\s*(?::\s*(?P<lo>\d+))?\s*\]$")


class Scope:
    """Naming context for one level of the hierarchy."""

    __slots__ = ("prefix", "netmap", "parent", "globals_", "params", "ports")

    def __init__(self, prefix: str = "", *, netmap: dict[str, str] | None = None,
                 parent: "Scope | None" = None, globals_: set[str] | None = None,
                 params: dict[str, str] | None = None, ports: list[str] | None = None):
        self.prefix = prefix
        self.netmap = netmap or {}
        self.parent = parent
        self.globals_ = globals_ or set()
        self.params = params or {}
        self.ports = ports or []

    # -- nets ---------------------------------------------------------------
    def is_global(self, name: str) -> bool:
        """Whether ``name`` is a declared global net (SPICE net names are case-insensitive)."""
        return name in ("0", "000") or name.upper() in self.globals_

    def map_net(self, name: str) -> str:
        """Local net (port or internal) -> flat net name."""
        if self.is_global(name) or name == "0":
            return name
        if not self.prefix:
            return name
        mapped = self.netmap.get(name)
        if mapped is not None:
            return mapped
        return f"{self.prefix}_{name}"

    def through(self, name: str) -> str:
        """Map a net *declared on this scope's interface*, i.e. as seen from its parent."""
        if self.is_global(name) or name == "0" or not self.prefix:
            return name
        return self.netmap.get(name, f"{self.prefix}_{name}")

    # -- references ---------------------------------------------------------
    def mangle(self, ref: str) -> str:
        return f"{self.prefix}_{ref}" if self.prefix else ref

    def instance_tag(self, ref: str) -> str:
        """Flattened suffix for an element reference, keeping the kind letter outside.

        ``X1`` instantiating body element ``R1`` yields ``X1_1``: the head letter is re-attached by
        the caller because the engine reads an element's kind from the first character.
        """
        if not self.prefix:
            return ref
        tail = ref[1:] if ref[:1].isalpha() else ref
        return f"{self.prefix}_{tail}"

    def path_of(self, ref: str) -> str:
        """Dotted hierarchical path, for reports and the UI breadcrumb."""
        parts: list[str] = []
        scope: Scope | None = self
        while scope is not None and scope.prefix:
            parts.append(scope.prefix)
            scope = scope.parent
        return "/".join(list(reversed(parts)) + [ref]) if parts else ref

    # -- parameters ---------------------------------------------------------
    def value(self, key: str) -> str | None:
        key = key.upper()
        scope: Scope | None = self
        while scope is not None:
            if key in scope.params:
                return scope.params[key]
            scope = scope.parent
        return None

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"Scope(prefix={self.prefix!r}, ports={len(self.ports)})"


class Subckt:
    """One ``.subckt`` definition with its body and nested definitions."""

    __slots__ = ("name", "ports", "params", "lines", "nested", "line_no")

    def __init__(self, name: str, ports: list[str], params: dict[str, float],
                 lines: list, *, line_no: int = 0):
        self.name = name
        self.ports = ports
        self.params = params
        self.lines = lines
        self.nested: dict[str, Subckt] = {}
        self.line_no = line_no

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"Subckt({self.name}, {len(self.ports)} ports, {len(self.lines)} lines)"


class Instance:
    """One ``Xref nodes... cell [param=value]`` request."""

    __slots__ = ("ref", "nodes", "cell", "params", "line_no")

    def __init__(self, ref: str, nodes: list[str], cell: str,
                 params: dict[str, str] | None = None, line_no: int = 0):
        self.ref = ref
        self.nodes = nodes
        self.cell = cell
        self.params = params or {}
        self.line_no = line_no


def expand_bus(token: str) -> list[str]:
    """Expand one net token, which may be a scalar, a single bit or a range."""
    token = token.strip()
    match = _BUS.match(token)
    if not match:
        return [token]
    base = match.group("name")
    hi = int(match.group("hi"))
    lo = int(match.group("lo")) if match.group("lo") is not None else hi
    if hi > 4095 or lo > 4095:
        raise NetlistError(f"bus '{token}' exceeds the 4096-bit index limit")
    count = abs(hi - lo) + 1
    if count > 1024:
        raise NetlistError(f"bus '{token}' is wider than 1024 bits")
    step = -1 if hi >= lo else 1
    return [f"{base}{bit}" for bit in range(hi, lo + step, step)]


def expand_buses(tokens: list[str]) -> list[str]:
    out: list[str] = []
    for token in tokens:
        out.extend(expand_bus(token))
    return out


def parse_subckt_line(tokens: list[str]) -> tuple[str, list[str], dict[str, float]]:
    """``.subckt amp in out gain=40 vdd=5`` -> (name, bus-expanded ports, default params)."""
    if len(tokens) < 3:
        raise NetlistError("a .subckt line needs: .subckt NAME port ... [PARAM=value ...]")
    name = tokens[1].upper()
    if not _IDENT.match(name):
        raise NetlistError(f"invalid subcircuit name '{name}'")
    ports: list[str] = []
    params: dict[str, float] = {}
    for token in tokens[2:]:
        if "=" in token:
            key, _, raw = token.partition("=")
            if not _IDENT.match(key):
                raise NetlistError(f"subckt '{name}': invalid parameter name '{key}'")
            try:
                params[key.upper()] = parse_value(raw, name=f"{name}.{key}")
            except Exception as exc:                          # noqa: BLE001
                raise NetlistError(f"subckt '{name}': parameter '{key}' is not a number "
                                   f"({exc})") from exc
            continue
        ports.extend(expand_bus(token))
    if not ports:
        raise NetlistError(f"subckt '{name}' declares no ports")
    return name, ports, params


def extract_subckts(lines: list[tuple[int, str]], *,
                    allowed_prefixes: str = "RCLVIDEFGHSQM") -> tuple[list[tuple[int, str]], dict[str, Subckt], set[str], list[tuple[int, str]]]:
    """Split a document into top-level lines, subckt definitions and global net names.

    Returns ``(top_lines, subckts, globals_, stray_directives)``.  ``stray_directives`` carries
    subckt-local directives (``.model``, ``.param``) that must be visible at top level after
    expansion, which keeps model cards inside a block legal the way SPICE users expect.
    """
    top: list[tuple[int, str]] = []
    subckts: dict[str, Subckt] = {}
    globals_: set[str] = set()
    stray: list[tuple[int, str]] = []
    stack: list[tuple[int, str, list[str], dict[str, float], list[tuple[int, str]]]] = []

    def strip_comment(line: str) -> str:
        for marker in ("$", ";"):
            pos = line.find(marker)
            if pos > 0 and line[pos - 1] in " \t":
                line = line[:pos]
        return line

    for number, raw in lines:
        line = strip_comment(raw).strip()
        if not line or line[0] == "*":
            if stack:
                stack[-1][4].append((number, raw))
            else:
                top.append((number, raw))
            continue
        lowered = line.lower()
        if lowered.startswith(".subckt"):
            from ..core.lex import split_tokens
            name, ports, params = parse_subckt_line(split_tokens(line))
            stack.append((number, name, ports, params, []))
            continue
        if lowered in (".ends", ".endc") or lowered.startswith((".ends ", ".endc ")):
            if not stack:
                raise NetlistError(f"line {number}: .ends without a matching .subckt")
            number0, name, ports, params, body = stack.pop()
            if name in subckts:
                raise NetlistError(f"subckt '{name}' is defined twice (line {number0} and {number})")
            block = Subckt(name, ports, params, body, line_no=number0)
            # nested definitions move into the parent block's own table
            nested_top, nested_blocks, nested_globals, nested_stray = extract_subckts(
                body, allowed_prefixes=allowed_prefixes)
            block.lines = nested_top + [(n, l) for n, l in nested_stray]
            block.nested = nested_blocks
            globals_.update(nested_globals)
            if stack:
                stack[-1][4].append((number0, f".subckt {name} {' '.join(ports)}"))
                stack[-1][4].extend(nested_top)
                stray.extend((n, l) for n, l in nested_stray)
            else:
                subckts[name] = block
                stray.extend(nested_stray)
            continue
        if lowered.startswith((".global", ".globpar")):
            from ..core.lex import split_tokens
            names = set(tok.upper() for tok in split_tokens(line)[1:])
            if stack:
                stack[-1][4].append((number, line))
            globals_.update(names)
            continue
        if stack:
            stack[-1][4].append((number, raw))
            if lowered.startswith((".model", ".param")):
                stray.append((number, raw))
            continue
        top.append((number, raw))
    if stack:
        number0, name, _ports, _params, _body = stack[-1]
        raise NetlistError(f"subckt '{name}' opened on line {number0} is never closed by .ends")
    return top, subckts, globals_, stray
