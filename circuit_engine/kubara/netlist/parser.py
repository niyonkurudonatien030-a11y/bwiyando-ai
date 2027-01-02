"""kubara.netlist.parser -- our own netlist reader for SPICE-compatible text.

This is a real parser, not a call into someone else's: tokenizer, grammar per
element type, unit-aware number handling, model-card collection, analysis
directives, and errors that name the offending line.

Why accept SPICE text at all
----------------------------
The netlist *language* is a published, open interchange format and refusing to
read it would isolate us from every reference circuit in the literature.  Reading
a format is not depending on an engine: our parser builds our own
:class:`~kubara.circuit.circuit.Circuit`, and our own solver analyses it.  We can
therefore cross-check against ngspice while the execution path stays ours.

Design decisions worth knowing
------------------------------
* tokens split on whitespace and commas, but parentheses are protected so
  ``PULSE(0 5 1n 1n 1n 10u 20u)`` survives intact;
* an unparsable value is an error, never a silent zero;
* unknown element types and unsupported directives raise with the line text --
  pretending to simulate a circuit you did not fully read is the most dangerous
  failure mode a simulator can have;
* ``.include``/``.lib``/``.control`` are deliberately rejected: this module must not
  touch the filesystem, because it is reachable from the network API.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

from ..circuit.circuit import Circuit
from ..circuit.devices import (CurrentSource, Inductor, VoltageSource, Waveform)
from ..circuit.devices import coupled_inductors
from ..circuit.hierarchy import Instance, Scope, expand_bus, expand_buses, extract_subckts
from ..circuit.models import MODEL_SPECS, Model, parse_model_line
from ..circuit.semiconductors import BJT, MOSFET, VoltageSwitch
from ..core.errors import NetlistError  # noqa: F401  (re-exported for callers)
from ..core.units import T_NOMINAL_K, parse_value

__all__ = ["Netlist", "parse_netlist", "split_tokens", "parse_waveform", "BANNED_DIRECTIVES",
           "expand_bus", "expand_buses"]

#: directives that would let a netlist reach outside the solver
BANNED_DIRECTIVES = (".include", ".inc", ".lib", ".control", ".endc", ".shell", ".exec",
                     ".save", ".global", ".opdot")

ELEMENT_PREFIXES = set("RCLVIDEFGHDSQMPKXOYUN")
NODE_STOP = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)")


from ..core.lex import normalise_model_tokens as _normalise_model_tokens
from ..core.lex import split_tokens as _split_tokens


def split_tokens(line: str) -> list[str]:
    """Re-exported from :mod:`kubara.core.lex` (single implementation)."""
    return _split_tokens(line)


def _looks_like_number(token: str) -> bool:
    try:
        parse_value(token)
        return True
    except Exception:
        return False


def parse_waveform(tokens: list[str], index: int, *, kind: str = "V") -> tuple[Waveform, int]:
    """Read a source specification: ``DC 5``, ``AC 1 45``, ``PULSE(...)``, ``SIN(...)``,
    ``EXP(...)``, ``PWL(...)``.

    SPICE lets the modifiers appear in any order and lets a shape follow ``DC``
    (``V1 a b DC 0 PULSE(0 5 ...)``), so the loop consumes tokens until none applies.
    Recognising a shape requires looking *before* the parenthesis: ``PULSE(0 5)`` arrives
    from the tokeniser as a single protected token, and matching the whole token against
    the shape names is the bug that turns a stimulus into a silent zero.
    """
    dc = 0.0
    ac: complex | None = None
    shape = "dc"
    params: dict[str, float] = {}
    i = index
    consumed_any = False
    while i < len(tokens):
        token = tokens[i]
        head = token.split("(", 1)[0].lower()
        if head == "dc":
            if i + 1 >= len(tokens):
                raise NetlistError("DC modifier without a value")
            dc = parse_value(tokens[i + 1])
            i += 2
            consumed_any = True
            continue
        if head == "ac":
            if i + 1 >= len(tokens):
                raise NetlistError("AC modifier without a value")
            magnitude = parse_value(tokens[i + 1])
            phase = 0.0
            if i + 2 < len(tokens) and _looks_like_number(tokens[i + 2]):
                phase = parse_value(tokens[i + 2])
            ac = magnitude * complex(math.cos(math.radians(phase)), math.sin(math.radians(phase)))
            i += 2 + (1 if phase else 0)
            consumed_any = True
            continue
        if head in ("pulse", "sin", "pwl", "exp") and "(" in token:
            shape = head
            params = _shape_arguments(shape, token.partition("(")[2].rstrip(")"))
            i += 1
            consumed_any = True
            continue
        if head in ("pulse", "sin", "pwl", "exp"):
            raise NetlistError(f"source shape '{token}' is missing its argument list")
        if _looks_like_number(token) and shape == "dc" and not consumed_any and i == index:
            dc = parse_value(token)
            i += 1
            consumed_any = True
            continue
        break
    return Waveform(shape, dc=dc, ac=ac, params=params), i


def _shape_arguments(kind: str, body: str) -> dict:
    """Positional parameters of a source shape, per the published SPICE grammar."""
    numbers: list[float] = []
    for piece in split_tokens(body.replace("(", " ").replace(")", " ")):
        if piece and not piece.startswith(("t1=", "t2=", "v1=", "v2=")):
            numbers.append(parse_value(piece))
    padded = numbers + [0.0] * (8 - len(numbers))
    if kind == "pulse":
        v1, v2, td, tr, tf, pw, per = padded[:7]
        if tr <= 0:
            tr = max(pw * 1e-6, 1e-12)
        if tf <= 0:
            tf = max(pw * 1e-6, 1e-12)
        return {"v1": v1, "v2": v2, "td": td, "tr": tr, "tf": tf, "pw": pw, "per": per}
    if kind == "sin":
        offset, amp, freq, td, theta, freq2 = padded[:6]
        return {"offset": offset, "amp": amp, "freq": freq, "td": td, "theta": theta,
                "freq2": freq2}
    if kind == "exp":
        v1, v2, td1, tau1, td2, tau2 = padded[:6]
        return {"v1": v1, "v2": v2, "td1": td1, "tau1": max(tau1, 1e-15), "td2": td2,
                "tau2": max(tau2, 1e-15)}
    if kind == "pwl":
        if len(numbers) < 4 or len(numbers) % 2:
            raise NetlistError("PWL needs an even number of (time value) pairs, at least two")
        times = numbers[0::2]
        values = numbers[1::2]
        if any(b <= a for a, b in zip(times, times[1:])):
            raise NetlistError("PWL times must increase strictly")
        return {"times": times, "values": values}
    raise NetlistError(f"unknown source shape '{kind}'")


@dataclass
class Netlist:
    """Parsed netlist: the circuit plus what the engineer asked to do with it."""

    circuit: Circuit
    analyses: list[dict] = field(default_factory=list)
    probes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    lines: int = 0
    #: hierarchy bookkeeping (subckt instances, path map); empty for a flat netlist
    hierarchy: object = None
    #: instances requested but expandable only after .subckt bodies were read
    instances: list = field(default_factory=list)
    #: ``K`` lines collected during the parse, applied once every element exists
    couplings: list = field(default_factory=list)

    def to_json(self) -> dict:
        return {"title": self.circuit.title, "summary": self.circuit.summary(),
                "analyses": self.analyses, "probes": self.probes, "warnings": self.warnings,
                "lines": self.lines}


class _HierarchyBookkeeping:
    """Path map produced while flattening: what came from where."""

    def __init__(self) -> None:
        self.net_paths: dict[str, str] = {}
        self.element_paths: dict[str, str] = {}
        self.labels: dict[str, str] = {}
        self.tree: list[dict] = []

    def document(self) -> dict:
        return {"instances": self.tree, "elements": dict(self.element_paths),
                "instance_count": len(self.tree)}


class _ParserState:
    def __init__(self, circuit: Circuit):
        self.circuit = circuit
        self.pending: list[str] = []


def _resolve_inductor(circuit: Circuit, ref: str, scope=None):
    """Find an inductor by local or flattened name."""
    for candidate in ([scope.mangle(ref), ref] if scope is not None else [ref]):
        element = circuit.get(candidate)
        if element is not None and element.kind == "L":
            return element
        for stored in circuit.elements:
            if stored.kind == "L" and stored.name.upper().endswith("_" + ref):
                return stored
    return None


def parse_netlist(text: str, *, models: dict[str, Model] | None = None,
                  temperature: float = 300.0) -> Netlist:
    """Parse netlist text into a :class:`Netlist`.

    ``models`` lets a caller supply vetted model cards (for instance from
    ``models/kubara-discrete-models.lib``) that the text may reference by name.
    """
    circuit = Circuit("untitled", temperature_k=temperature)
    circuit.tnom_k = T_NOMINAL_K
    for name, model in (models or {}).items():
        circuit.add_model(model)
    result = Netlist(circuit=circuit)
    result.hierarchy = _HierarchyBookkeeping()
    physical = [ln for ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    joined: list[tuple[int, str]] = []
    for number, raw in enumerate(physical, start=1):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("+"):            # continuation of the previous element
            if not joined:
                raise NetlistError("continuation line before any element", line_no=number, line=line)
            joined[-1] = (joined[-1][0], joined[-1][1] + " " + line[1:].strip())
            continue
        joined.append((number, line))
    result.lines = len(joined)
    # Hierarchical pre-pass: pull every .subckt out of the document, together with the global net
    # names, before anything is built.  Model cards inside a subckt are legal SPICE and are hoisted
    # so an instance's body can reference them; .param/.global in a body stays with the block.
    top_lines, subckts, global_names, hoisted = extract_subckts(joined)
    circuit.globals = set(global_names)
    for number, line in hoisted:
        stripped = _strip_comment(line).strip()
        if stripped.startswith(".model"):
            try:
                _parse_directive(stripped, circuit, result, number)
            except NetlistError:
                raise
            except Exception as exc:
                raise NetlistError(str(exc), line_no=number, line=line) from exc
    # pass 1: model cards and parameters, so an element may reference a .model that
    # appears later in the file (legal SPICE, and very common in practice)
    for number, line in top_lines:
        stripped = _strip_comment(line).strip()
        if stripped.startswith(".model") or stripped.startswith(".param") or stripped == ".end":
            try:
                _parse_directive(stripped, circuit, result, number, subckts)
            except NetlistError:
                raise
            except Exception as exc:
                raise NetlistError(str(exc), line_no=number, line=line) from exc
    # pass 2: elements (top level + recursive subckt expansion) and analysis directives
    root = Scope(globals_=global_names)
    for number, line in top_lines:
        _parse_line(line, circuit, result, number, subckts, root, "")
    if not circuit.elements:
        raise NetlistError("the netlist contains no circuit elements")
    # Coupling is applied last: a K line may name inductors defined after it, and inside a subcircuit
    # the flattened reference is prefixed. Both spellings are accepted, because the schematic sheet and
    # the netlist have to be able to say the same thing about the same transformer.
    for cname, a, b, k in result.couplings:
        ia, ib = _resolve_inductor(circuit, a, scope=None), _resolve_inductor(circuit, b, scope=None)
        if ia is None or ib is None:
            missing = a if ia is None else b
            raise NetlistError(
                f"{cname}: couples to '{missing}', which is not an inductor in this circuit "
                "(a K line names two L references, and inside a subcircuit either the local or the "
                "flattened name is accepted)")
        coupled_inductors(ia, ib, k)
    # Temperature is applied only once the whole file has been read: a device built before the
    # .temp line would otherwise keep the reference temperature and simulate a cold circuit that
    # the engineer had just asked to be hot.  See _apply_temperature.
    _apply_temperature(circuit, result)
    for name, model in circuit.models.items():
        model.tnom_k = circuit.tnom_k
    if result.hierarchy and result.hierarchy["instances"] if isinstance(result.hierarchy, dict) else result.hierarchy.tree:
        circuit.hierarchy = result.hierarchy.document()
        result.hierarchy = circuit.hierarchy
    else:
        result.hierarchy = None
    return result


# --------------------------------------------------------------------------
# hierarchy
# --------------------------------------------------------------------------
_NODE_COUNTS = {"R": 2, "C": 2, "L": 2, "V": 2, "I": 2, "D": 2, "E": 4, "G": 4,
                "M": 4, "S": 4, "O": 5, "Y": 8, "U": 5, "N": 2, "Q": (3, 4), "P": (2, 3)}
_HIER_ELEMENT_HEADS = set("RCLVIDEFGHDSQMOYUN")


def _node_count(kind: str, tokens: list[str]) -> int:
    """How many leading tokens of an element line are net names (buses already expanded)."""
    allowed = _NODE_COUNTS.get(kind)
    if allowed is None:
        return 2
    if isinstance(allowed, tuple):
        # Q (BJT) accepts 3 or 4 terminals and P (probe/custom) 2 or 3: the model name, which is
        # the terminator, is not a node -- the same disambiguation the junction builder uses.
        return allowed[1] if len(tokens) > allowed[1] else allowed[0]
    return allowed


def _instantiate(instance: Instance, subckts: dict[str, Subckt], circuit: Circuit,
                 result: Netlist, scope: Scope, path: str, line_no: int,
                 subckts_local: dict[str, Subckt] | None = None,
                 depth: int = 0) -> None:
    """Expand one ``X`` line: bind ports, rename nets and refs, then parse the block body."""
    if depth > 16:
        raise NetlistError(
            f"instance '{path or instance.ref}': subckt nesting deeper than 16 levels -- a "
            "recursive definition, not a design", line_no=line_no)
    library = subckts_local if subckts_local is not None else subckts
    cell = library.get(instance.cell.upper()) or subckts.get(instance.cell.upper())
    if cell is None:
        names = ", ".join(sorted(library)) or "(none defined)"
        raise NetlistError(
            f"instance {instance.ref}: subcircuit '{instance.cell}' is not defined in this "
            f"document (known: {names}). Kubara refuses rather than emitting an empty black box.",
            line_no=line_no)
    if len(instance.nodes) != len(cell.ports):
        raise NetlistError(
            f"instance {instance.ref}: {len(instance.nodes)} net(s) connected to subckt "
            f"'{cell.name}', which declares {len(cell.ports)} port(s): {' '.join(cell.ports)}",
            line_no=line_no)
    prefix = scope.mangle(instance.ref)
    netmap: dict[str, str] = {}
    for port, external in zip(cell.ports, instance.nodes):
        netmap[port] = global_names_passthrough(scope, external)
    # every other net in the body becomes private to this instance
    child = Scope(prefix, netmap=netmap, parent=scope,
                  globals_=scope.globals_ or set(), params=dict(circuit.params),
                  ports=list(cell.ports))
    if scope.prefix == "":
        # top-level instance: local nets are prefixed, ports keep the caller's names
        child.params = {**{k.upper(): _as_text(v) for k, v in circuit.params.items()},
                        **{k.upper(): _as_text(v) for k, v in cell.params.items()},
                        **{k.upper(): _as_text(v) for k, v in instance.params.items()}}
    else:
        child.params = {**scope.params,
                        **{k.upper(): _as_text(v) for k, v in cell.params.items()},
                        **{k.upper(): _as_text(v) for k, v in instance.params.items()}}
    instance_path = f"{path}/{instance.ref}" if path else instance.ref
    reported_params = {}
    for key, raw in child.params.items():
        try:
            reported_params[key] = float(parse_value(str(raw), name=key))
        except Exception:                                # noqa: BLE001 - a token value stays text
            reported_params[key] = raw
    result.hierarchy.tree.append({"path": instance_path, "cell": cell.name,
                                  "ports": list(cell.ports),
                                  "bound_nets": list(child.map_net(p) for p in cell.ports),
                                  "params": reported_params, "depth": depth,
                                  "parent_path": path or "TOP"})
    # nested blocks inside this cell are visible only to this instance
    nested = dict(cell.nested)
    for number, raw in cell.lines:
        line = _strip_comment(raw).strip()
        if not line or line[0] == "*":
            continue
        line = _substitute_params(line, child)
        if line[0] == ".":
            try:
                _parse_directive(line, circuit, result, number, nested, child)
            except NetlistError:
                raise
            except Exception as exc:
                raise NetlistError(str(exc), line_no=number, line=raw) from exc
            continue
        tokens = split_tokens(line)
        ref, rest = tokens[0], tokens[1:]
        head = ref[0].upper()
        if head == "X":
            child_instance = _read_instance(rest, ref, number)
            _instantiate(child_instance, subckts, circuit, result, child, instance_path,
                         number, nested, depth + 1)
            continue
        if head == "K":
            # ``K1 L1 L2 0.99`` inside a subckt body: the two coil references are local names, so
            # they are registered in their flattened form and resolved by the same final pass that
            # handles top-level coupling. A transformer therefore works as a reusable block, which is
            # the only way a multi-winding component is usable in a hierarchy at all.
            if len(rest) < 3:
                raise NetlistError(f"{ref}: expected K<id> <inductor1> <inductor2> <coupling>",
                                   line_no=number, line=raw)
            kvalue = parse_value(rest[2], name=f"{ref} coupling coefficient")
            if abs(kvalue) > 1.0 + 1e-9:
                raise NetlistError(f"{ref}: coupling coefficient {kvalue:g} is not physical "
                                   "(use -1..1)", line_no=number, line=raw)
            def flatten_coil(local):
                # coils keep their kind letter in a flattened reference (L1 under X1 -> LX1_1)
                head = local[0].upper()
                return head + child.instance_tag(local)

            result.couplings.append((child.mangle(ref), flatten_coil(rest[0]),
                                     flatten_coil(rest[1]), float(kvalue)))
            result.hierarchy.element_paths[child.mangle(ref)] = f"{instance_path}/{ref}"
            continue
        if head not in _HIER_ELEMENT_HEADS:
            raise NetlistError(f"unknown element type '{head}'", line_no=number, line=raw)
        builder = _BUILDERS.get(head)
        if builder is None:
            raise NetlistError(f"element type '{head}' is not implemented", line_no=number, line=raw)
        count = _node_count(head, rest)
        if count > len(rest):
            raise NetlistError(f"{ref}: expected {count} node(s), found {len(rest)}",
                               line_no=number, line=raw)
        nodes = expand_buses(rest[:count]) if "[" in "".join(rest[:count]) else list(rest[:count])
        if len(nodes) != count:
            # a bus on one terminal and a scalar on another; recount after expansion
            count = len(nodes)
        tail = rest[count:]
        # The engine takes an element's kind from the first character of its reference, so a
        # flattened name keeps the original head letter and appends the instance path:
        # subckt body "R1" under instance "X1" becomes "RX1_1" while its hierarchy path reads
        # "X1/R1" -- legal flat netlist names, human-readable paths.
        renamed_ref = head + child.instance_tag(ref)
        mapped_nodes = [child.map_net(n) for n in nodes]
        flat_line = " ".join([renamed_ref] + mapped_nodes + tail)
        try:
            _BUILDERS_SCOPED[head](flat_line, circuit, result, number, subckts, child, instance_path)
        except NetlistError:
            raise
        except (IndexError, KeyError) as exc:
            raise NetlistError(f"malformed element line inside {cell.name}: {exc}",
                               line_no=number, line=raw) from exc
        except Exception as exc:
            raise NetlistError(f"cannot build element: {exc}", line_no=number, line=raw) from exc
        result.hierarchy.element_paths[renamed_ref] = f"{instance_path}/{ref}"
    # record the port binding so a report can show X1/in -> net A
    for port in cell.ports:
        result.hierarchy.net_paths.setdefault(child.map_net(port), child.map_net(port))


_PARAM_REF = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def _substitute_params(line: str, scope: Scope) -> str:
    """Replace ``{NAME}`` with the instance/subckt/default value, innermost scope first.

    An unresolved name is an error rather than a silent zero: a parameterised subckt that quietly
    becomes a 0-ohm resistor is the kind of bug that only shows up in the lab.
    """
    missing: list[str] = []

    def replace(match: "re.Match[str]") -> str:
        key = match.group(1).upper()
        value = scope.value(key)
        if value is None:
            missing.append(match.group(1))
            return match.group(0)
        return value

    out = _PARAM_REF.sub(replace, line)
    if missing:
        name = "/".join(sorted(set(missing)))
        hint = ""
        if scope and name.lower() in [p.lower() for p in scope.ports]:
            hint = (f" -- '{name}' is a port of this subcircuit; connect it by writing the plain "
                    "name (Vb in n1 1k), not in braces")
        raise NetlistError(
            f"'{name}' is not defined as a parameter (.param, subckt default, or on the X "
            f"line){hint}", line=line)
    return out


def global_names_passthrough(scope: Scope, net: str) -> str:
    """A connection to a declared global net keeps its name at every level of the tree."""
    if scope.is_global(net):
        return net
    return scope.map_net(net)


def _as_text(value) -> str:
    if isinstance(value, float):
        return repr(value) if value != int(value) or abs(value) >= 1e16 else str(int(value))
    return str(value)


def _read_instance(tokens: list[str], ref: str, line_no: int) -> Instance:
    """Parse ``node... CELL [PARAM=value]`` after the reference."""
    if len(tokens) < 2:
        raise NetlistError(f"{ref}: an X line needs node name(s) then a subcircuit name",
                           line_no=line_no)
    params: dict[str, str] = {}
    # The cell name is the last token without '=', parameters follow it in any order in practice.
    cell_index = None
    for index in range(len(tokens) - 1, -1, -1):
        if "=" not in tokens[index]:
            cell_index = index
            break
    if cell_index is None or cell_index == 0:
        raise NetlistError(f"{ref}: no subcircuit name found in the X line", line_no=line_no)
    node_tokens = tokens[:cell_index]
    cell = tokens[cell_index]
    for token in tokens[cell_index + 1:]:
        key, _, raw = token.partition("=")
        if not raw:
            raise NetlistError(f"{ref}: instance parameter '{token}' needs NAME=VALUE",
                               line_no=line_no, line=token)
        params[key.upper()] = raw
    nodes = expand_buses(node_tokens)
    return Instance(ref=ref, nodes=nodes, cell=cell.upper(), params=params, line_no=line_no)


def set_analysis_temperature(circuit: Circuit, temperature_k: float) -> None:
    """Engine-level override: analysis temperature from the API/CLI, applied to a parsed circuit."""
    if temperature_k <= 0.0:
        raise NetlistError("analysis temperature must be positive kelvin")
    circuit.temperature_k = float(temperature_k)
    _apply_temperature(circuit, Netlist(circuit=circuit))


def _apply_temperature(circuit: Circuit, result: Netlist) -> bool:
    """Propagate ``circuit.temperature_k`` into every model card, device and passive.

    This pass exists because ``.temp`` may legally appear *after* the elements it governs: a
    model card read before the directive would otherwise keep the reference temperature and
    silently simulate a cold circuit.  The engine's whole M2 temperature story depends on this
    being a single ordered step, and it returns whether anything actually moved so the report
    can say "fixed at TNOM" rather than implying a shift that did not happen.
    """
    moved = False
    for model in circuit.models.values():
        model.tnom_k = circuit.tnom_k
        if abs(model.temperature_k - circuit.temperature_k) > 1e-9:
            model.set_temperature(circuit.temperature_k)
            moved = True
    for element in circuit.elements:
        if hasattr(element, "tnom_k"):
            element.tnom_k = circuit.tnom_k
        if hasattr(element, "configure") and hasattr(element, "temperature_k"):
            if abs(element.temperature_k - circuit.temperature_k) > 1e-9:
                element.set_temperature(circuit.temperature_k)
                moved = True
        elif hasattr(element, "set_temperature") and hasattr(element, "nominal_value"):
            if abs(element.temperature_k - circuit.temperature_k) > 1e-9:
                element.set_temperature(circuit.temperature_k)
                moved = True
    if moved:
        result.warnings.append(
            f"analysis temperature {circuit.temperature_k:.2f} K "
            f"({circuit.temperature_k - 273.15:.2f} degC) applied to "
            f"{len(circuit.models)} model card(s) at reference {circuit.tnom_k:.2f} K")
    return moved


def normalise_model_tokens(tokens: list[str]) -> list[str]:
    """Re-exported from :mod:`kubara.core.lex` (single implementation).

    It used to live here, which forced ``kubara.circuit.models`` to import the netlist layer to
    reach it -- a dependency-direction violation the architecture test is right to forbid, because
    a Circuit must never need a parser.
    """
    return _normalise_model_tokens(tokens)


def _strip_comment(line: str) -> str:
    for marker in ("$", ";"):
        pos = line.find(marker)
        if pos > 0 and (pos == 0 or line[pos - 1] in " \t"):
            line = line[:pos]
    return line


def _parse_line(line: str, circuit: Circuit, result: Netlist, number: int,
                subckts: dict | None = None, scope: Scope | None = None,
                path: str = "") -> None:
    line = _strip_comment(line).strip()
    if not line:
        return
    if line.startswith("*"):
        if not circuit.title or circuit.title == "untitled":
            circuit.title = line.lstrip("* ").strip() or circuit.title
        return
    if line.startswith("."):
        try:
            _parse_directive(line, circuit, result, number)
        except NetlistError:
            raise
        except Exception as exc:
            raise NetlistError(str(exc), line_no=number, line=line) from exc
        return
    head = line[0].upper()
    if head not in ELEMENT_PREFIXES:
        raise NetlistError(f"unknown element type '{head}'", line_no=number, line=line)
    tokens = split_tokens(line)
    name, tokens = tokens[0], tokens[1:]
    if head == "X":
        if subckts is None:
            raise NetlistError(
                f"{name}: subcircuit instances need a hierarchical netlist; this document declares "
                "no .subckt blocks", line_no=number, line=line)
        instance = _read_instance(tokens, name, number)
        _instantiate(instance, subckts, circuit, result, scope or Scope(), path, number)
        result.instances.append(instance)
        return
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name):
        raise NetlistError(f"invalid element name '{name}'", line_no=number, line=line)
    if name in circuit.by_name:
        raise NetlistError(f"duplicate element name '{name}'", line_no=number, line=line)
    builder = _BUILDERS.get(head)
    if builder is None:  # pragma: no cover - ELEMENT_PREFIXES mirrors _BUILDERS
        raise NetlistError(f"element type '{head}' is not implemented", line_no=number, line=line)
    try:
        builder(name, tokens, circuit, result)
    except NetlistError:
        raise
    except (IndexError, KeyError) as exc:
        raise NetlistError(f"malformed element line: {exc}", line_no=number, line=line) from exc
    except Exception as exc:
        raise NetlistError(f"cannot build element: {exc}", line_no=number, line=line) from exc


# --------------------------------------------------------------------------
# per-type builders
# --------------------------------------------------------------------------
def _nodes(tokens: list[str], count: int) -> tuple[list[str], list[str]]:
    if len(tokens) < count:
        raise NetlistError(f"expected {count} nodes, found {len(tokens)}")
    return tokens[:count], tokens[count:]


#: attribute tokens accepted on an element line (beyond value/nodes/model)
ELEMENT_ATTRIBUTES = {
    "TC1": "tc1", "TC2": "tc2", "TC": "tc",            # passive temperature coefficients
    "THJA": "thja_k_per_w", "THJC": "thja_k_per_w",    # K/W junction-to-ambient (or case)
    "RTH": "thja_k_per_w", "CTH": "cth_j_per_k",       # J/K lumped thermal capacitance
    "TA": "ta_k",                                      # ambient for this device, kelvin
    "AREA": "area", "M": "area",                       # instance area / multiplier
    "IC": "ic", "RS": "rs",                            # passives: initial condition / series R
}
#: attributes read elsewhere (by the value parser) which must still pass the whitelist
_PASS_THROUGH_ATTRIBUTES = {"ic", "rs"}


def read_attributes(tokens, *, name: str) -> dict:
    """``TC1=+3.8e-3 THJA=62 CTH=0.0035 AREA=4`` -> a validated attribute dict.

    Unknown attributes raise: a typo in a temperature coefficient must not silently become "no
    temperature dependence", which is the kind of mistake that reads perfectly in a report.
    """
    out: dict[str, float] = {}
    for token in tokens:
        if "=" not in token:
            continue
        key, _, raw = token.partition("=")
        key = key.upper()
        if key not in ELEMENT_ATTRIBUTES:
            raise NetlistError(
                f"{name}: '{key}' is not an element attribute Kubara implements "
                f"(known: {', '.join(sorted(ELEMENT_ATTRIBUTES))})")
        attribute = ELEMENT_ATTRIBUTES[key]
        if attribute in _PASS_THROUGH_ATTRIBUTES:
            continue                                  # consumed by the positional value parser
        value = parse_value(raw, name=f"{name}.{key}")
        if attribute == "ta_k":
            # SPICE-style: an ambient below 200 is a Celsius reading, above it kelvin.
            value = value + 273.15 if value < 200.0 else value
        out[attribute] = out.get(attribute, 0.0) + value if attribute == "tc" else value
    if "tc" in out and "tc1" not in out:
        out["tc1"] = out.pop("tc")
    else:
        out.pop("tc", None)
    return out


def apply_element_attributes(element, attributes: dict, *, name: str) -> None:
    """Move parsed attributes onto the element, in the one order that keeps validation honest."""
    if "area" in attributes and hasattr(element, "area"):
        element.area = attributes["area"]
        if hasattr(element, "configure"):
            element.configure()
    for key in ("tc1", "tc2"):
        if key in attributes:
            setattr(element, key, attributes[key])
    if any(key in attributes for key in ("tc1", "tc2")) and hasattr(element, "nominal_value"):
        element.set_temperature(element.temperature_k)      # re-derive from the new coefficients
    for key in ("thja_k_per_w", "cth_j_per_k", "ta_k"):
        if key in attributes:
            setattr(element, key, attributes[key])
    if "thja_k_per_w" in attributes or "cth_j_per_k" in attributes:
        if (attributes.get("thja_k_per_w", 0.0) or 0.0) < 0 or (attributes.get("cth_j_per_k", 0.0) or 0.0) < 0:
            raise NetlistError(f"{name}: thermal resistance and capacitance must be >= 0")


def _passive(name, tokens, circuit, result):
    kind = name[0].upper()
    nodes, rest = _nodes(tokens, 2)
    if not rest:
        raise NetlistError(f"{name}: missing value")
    # "R1 a b 1k" and "R1 a b 1kohm" are the same thing; the unit is decoration.
    value = parse_value(re.sub(r"(?i)^(.*?)(ohms?|\u03a9|farness|farads?|henrys?|m?h|megohms?)$", r"\1", rest[0].strip()) or rest[0], name=name)
    extra = {}
    for token in rest[1:]:
        if "=" in token:
            key, _, raw = token.partition("=")
            extra[key.upper()] = parse_value(raw, name=f"{name}.{key}")
    attributes = read_attributes(rest[1:], name=name)
    tnom, temperature = circuit.tnom_k, circuit.temperature_k
    if kind == "R":
        element = circuit.add_resistor(name, nodes, value)
        apply_element_attributes(element, attributes, name=name)
    elif kind == "C":
        try:
            from ..circuit.devices import Capacitor
            element = circuit.add(Capacitor(name, [circuit.node(n) for n in nodes], value,
                                   ic=extra.get("IC", 0.0), tnom_k=tnom,
                                   temperature_k=temperature))
        except ValueError as exc:
            raise NetlistError(str(exc)) from exc
        apply_element_attributes(element, attributes, name=name)
    elif kind == "L":
        from ..circuit.devices import Inductor
        element = circuit.add(Inductor(name, [circuit.node(n) for n in nodes], value,
                              ic=extra.get("IC", 0.0), series_r=extra.get("RS", 0.0),
                              tnom_k=tnom, temperature_k=temperature))
        apply_element_attributes(element, attributes, name=name)
    else:
        raise NetlistError(f"{name}: unsupported passive type '{kind}'")


def _source(name, tokens, circuit, result):
    nodes, rest = _nodes(tokens, 2)
    waveform, _ = parse_waveform(rest, 0, kind=name[0].upper())
    if name[0].upper() == "V":
        try:
            circuit.add_voltage_source(name, nodes, waveform)
        except ValueError as exc:
            raise NetlistError(f"{name}: {exc}") from exc
    else:
        circuit.add_current_source(name, nodes, waveform)


def _controlled(name, tokens, circuit, result):
    kind = name[0].upper()
    if kind in ("E", "G"):
        nodes, rest = _nodes(tokens, 4)
        if not rest:
            raise NetlistError(f"{name}: missing gain")
        gain = parse_value(rest[0], name=name)
        if kind == "E":
            from ..circuit.devices import VCVS
            circuit.add(VCVS(name, [circuit.node(n) for n in nodes[:2]],
                             [circuit.node(n) for n in nodes[2:]], gain))
        else:
            from ..circuit.devices import VCCS
            circuit.add(VCCS(name, [circuit.node(n) for n in nodes[:2]],
                             [circuit.node(n) for n in nodes[2:]], gain))
        return
    nodes, rest = _nodes(tokens, 2)
    if len(rest) < 2:
        raise NetlistError(f"{name}: needs a controlling voltage-source name and a gain")
    control, gain = rest[0], parse_value(rest[1], name=name)
    if control not in circuit.by_name:
        raise NetlistError(f"{name}: controlling source '{control}' is not defined")
    if kind == "F":
        from ..circuit.devices import CCCS
        circuit.add(CCCS(name, [circuit.node(n) for n in nodes], control, gain))
    else:
        from ..circuit.devices import CCVS
        circuit.add(CCVS(name, [circuit.node(n) for n in nodes], control, gain))


def _junction(name, tokens, circuit, result):
    """Positional node lists with model-name disambiguation.

    ``Q1 C B MOD`` (3 nodes) and ``Q1 C B E SUB MOD`` (4 nodes + substrate) are both
    legal SPICE, and the extra token is a *name* either way, so the parser decides by
    matching the trailing token against the model cards it already knows and falls
    back to the maximum-arity reading.  A forward-referenced ``.model`` is resolved by
    the prescan pass in :func:`parse_netlist`.
    """
    kind = name[0].upper()
    arities = {"D": (2,), "Q": (3, 4), "M": (4,)}[kind]
    nodes: list[str] = []
    model_token: str | None = None
    if tokens and tokens[-1].upper() in circuit.models:
        candidate = tokens[:-1]
        if len(candidate) in arities:
            nodes, model_token = candidate, tokens[-1]
    if model_token is None:
        for arity in sorted(arities, reverse=True):
            if len(tokens) > arity:
                nodes, model_token = tokens[:arity], tokens[arity]
                break
    if model_token is None:
        raise NetlistError(
            f"{name}: expected {' or '.join(str(a) for a in arities)} node(s) then a model name, "
            f"got {tokens}")
    model = circuit.model(model_token.upper())
    node_ids = [circuit.node(n) for n in nodes]
    from ..circuit.expansion import expand_series_resistances
    from ..circuit.semiconductors import BJT, Diode, MOSFET
    factory = {"D": Diode, "Q": BJT, "M": MOSFET}[kind]
    attributes = read_attributes(tokens[len(nodes) + 1:], name=name)
    device = circuit.add(factory(name, node_ids, model,
                                 area=attributes.get("area", 1.0),
                                 temperature_k=model.temperature_k))
    apply_element_attributes(device, attributes, name=name)
    # RS/RB/RC/RE/RG/RD become real nodes + resistors (see circuit/expansion.py)
    expand_series_resistances(circuit, device, model)


def _switch(name, tokens, circuit, result):
    nodes, rest = _nodes(tokens, 4)
    if not rest:
        raise NetlistError(f"{name}: needs a vswitch model")
    model = circuit.model(rest[0].upper())
    circuit.add(VoltageSwitch(name, [circuit.node(n) for n in nodes[:2]],
                              [circuit.node(n) for n in nodes[2:]], model))


def _behavioural(name, tokens, circuit, result):
    """``O``/``Y``/``U``/``N`` lines: fixed node count followed by a model name."""
    from ..circuit.behaviour import DCMotor, LogicGate, OpAmp, Timer555
    factory, count, kind = {"O": (OpAmp, 5, "opamp"), "Y": (Timer555, 8, "timer555"),
                            "U": (LogicGate, 5, "logic"), "N": (DCMotor, 2, "motor")}[name[0].upper()]
    nodes, rest = _nodes(tokens, count)
    if len(rest) != 1:
        raise NetlistError(f"{name}: expected {count} nodes then one {kind.upper()} model name")
    model = circuit.model(rest[0].upper())
    if model.kind != kind:
        raise NetlistError(f"{name}: model '{model.name}' is a {model.kind}, not a {kind}")
    params = {key: model.p(key) for key in MODEL_SPECS[kind]}
    circuit.add(factory(name, [circuit.node(n) for n in nodes], params))


def _unsupported(name, tokens, circuit, result):
    raise NetlistError(
        f"element '{name}' (type {name[0].upper()}) is recognised but not implemented yet; "
        "see docs/ROADMAP.md")


def _scoped(builder):
    """Adapt a top-level builder to a flattened line coming from a subckt body.

    The line has already had its reference names prefixed and its net names mapped by
    :func:`_instantiate`, so the builder itself needs no knowledge of hierarchy -- that is the
    point of flattening first: one set of element builders, one set of physics, one set of
    verification results, at every level of a design.
    """
    def wrapped(flat_line: str, circuit: Circuit, result: Netlist, number: int,
                _subckts=None, _scope=None, _path: str = "") -> None:
        tokens = split_tokens(flat_line)
        builder(tokens[0], tokens[1:], circuit, result)
        element = circuit.get(tokens[0])
        if _scope is not None and element is not None:
            element.hier_path = _scope.path_of(tokens[0])
    return wrapped


def _coupling(name: str, tokens: list[str], circuit: Circuit, result: Netlist) -> None:
    """``K1 L1 L2 0.999`` -- magnetic coupling between two inductors (the sign of k is the dots).

    Applied after the whole document is built, because a K line may name inductors defined later and
    because a hierarchical netlist knows them by their flattened names. Both spellings resolve.
    """
    if len(tokens) < 3:
        raise NetlistError(f"{name}: expected K<id> <inductor1> <inductor2> <coupling>")
    a, b = tokens[0], tokens[1]
    try:
        k = parse_value(tokens[2], name=f"{name} coupling coefficient")
    except Exception as exc:                          # noqa: BLE001 - keep the parser's error type
        raise NetlistError(f"{name}: coupling coefficient is not a number ({exc})") from exc
    if abs(k) > 1.0 + 1e-9:
        raise NetlistError(
            f"{name}: coupling coefficient {k:g} is not physical. Use -1..1: at |k|=1 the coils "
            "share every line of flux, which is an idealisation, not a number above it.")
    result.couplings.append((name, a.upper(), b.upper(), float(k)))


_BUILDERS_SCOPED = {key: _scoped(builder) for key, builder in
                    {"R": _passive, "C": _passive, "L": _passive, "V": _source, "I": _source,
                     "E": _controlled, "G": _controlled, "F": _controlled, "H": _controlled,
                     "D": _junction, "Q": _junction, "M": _junction, "S": _switch,
                     "O": _behavioural, "Y": _behavioural, "U": _behavioural,
                     "N": _behavioural}.items()}
_BUILDERS = {
    "R": _passive, "C": _passive, "L": _passive,
    "V": _source, "I": _source,
    "E": _controlled, "G": _controlled, "F": _controlled, "H": _controlled,
    "D": _junction, "Q": _junction, "M": _junction,
    "S": _switch,
    "O": _behavioural, "Y": _behavioural, "U": _behavioural, "N": _behavioural,
    "P": _unsupported, "K": _coupling, "X": _unsupported,
}


# --------------------------------------------------------------------------
# directives
# --------------------------------------------------------------------------
def value_or(raw: str):
    """Numbers stay numbers; anything else (``METHOD=euler``) is kept as a lowercase token."""
    try:
        return parse_value(raw)
    except Exception:
        return raw.strip().lower()


def _parse_directive(line: str, circuit: Circuit, result: Netlist, number: int,
                     subckts: dict | None = None, scope: Scope | None = None) -> None:
    tokens = split_tokens(line)
    verb = tokens[0].lower()
    if verb in BANNED_DIRECTIVES:
        raise NetlistError(
            f"directive '{verb}' is not accepted: a netlist must not read files, "
            "run commands or change the solver environment", line_no=number, line=line)
    if verb == ".end":
        return
    if verb == ".model":
        name, kind, params = parse_model_line(normalise_model_tokens(tokens))
        circuit.add_model(Model(name=name, kind=kind, params=params,
                                provenance="netlist", license="see model library"))
        return
    if verb == ".param":
        for token in tokens[1:]:
            key, _, raw = token.partition("=")
            if not raw:
                raise NetlistError(f".param '{token}' needs NAME=VALUE", line_no=number, line=line)
            value = parse_value(raw, name=key)
            if scope is not None and scope.prefix:
                scope.params[key.upper()] = _as_text(value)
            else:
                circuit.params[key] = value
        return
    if verb in (".subckt", ".ends"):
        raise NetlistError(
            f"directive '{verb}' appears outside its block; subckt bodies are collected by "
            "extract_subckts before parsing", line_no=number, line=line)
    if verb in (".global", ".globpar"):
        for token in tokens[1:]:
            circuit.globals.add(token.upper())
        return
    if verb == ".ends":
        return
    if verb == ".temp":
        if len(tokens) < 2:
            raise NetlistError(".temp needs a temperature", line_no=number, line=line)
        value = parse_value(tokens[1])
        # SPICE convention: .TEMP is in degrees Celsius.  A number above 200 can only be a
        # kelvin request, and is honoured as one rather than silently becoming 473 degC.
        circuit.temperature_k = value + 273.15 if value < 200.0 else value
        circuit.temperature_explicit = True
        return
    if verb == ".ic":
        result.warnings.append(".ic is accepted but only element IC= is implemented")
        return
    if verb == ".options":
        for token in tokens[1:]:
            key, _, raw = token.partition("=")
            if not raw:
                raise NetlistError(f".options '{token}' needs NAME=VALUE", line_no=number, line=line)
            key = key.upper()
            if key in ("TEMP", "TNOM"):
                value = parse_value(raw)
                kelvin = value + 273.15 if value < 200.0 else value
                if key == "TEMP":
                    circuit.temperature_k = kelvin
                else:
                    circuit.tnom_k = kelvin
                continue
            if key in ("RELTOL", "ABSTOL", "VNTOL", "ITL1", "ITL4", "METHOD", "HMAX", "TNAME"):
                circuit.options[key.lower()] = value_or(raw)
                continue
            raise NetlistError(f".options {key} is not implemented by this engine",
                               line_no=number, line=line)
        return
    if verb in (".op",):
        result.analyses.append({"type": "dc"})
        return
    if verb == ".dc":
        if len(tokens) < 5:
            raise NetlistError(".dc needs SOURCE START STOP STEP", line_no=number, line=line)
        result.analyses.append({"type": "dc", "source": tokens[1], "start": parse_value(tokens[2]),
                                "stop": parse_value(tokens[3]), "step": parse_value(tokens[4])})
        return
    if verb == ".tran":
        if len(tokens) < 3:
            raise NetlistError(".tran needs TSTEP TSTOP", line_no=number, line=line)
        entry: dict = {"type": "tran", "step": parse_value(tokens[1]), "stop": parse_value(tokens[2])}
        if len(tokens) > 3:
            entry["tstart"] = parse_value(tokens[3])
        if len(tokens) > 4:
            entry["method"] = tokens[4].lower()
        result.analyses.append(entry)
        return
    if verb == ".ac":
        if len(tokens) < 4:
            raise NetlistError(".ac needs OCT|DEC|LIN NPOINTS FSTART FSTOP", line_no=number, line=line)
        points = int(parse_value(tokens[2]))
        start, stop = parse_value(tokens[3]), parse_value(tokens[4]) if len(tokens) > 4 else start
        result.analyses.append({"type": "ac", "sweep": tokens[1].lower(), "points": points,
                                "start": start, "stop": stop})
        return
    if verb in (".probe", ".print", ".save"):
        for token in tokens[1:]:
            result.probes.append(token)
        return
    raise NetlistError(f"directive '{verb}' is not supported", line_no=number, line=line)
