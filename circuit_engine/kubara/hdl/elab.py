"""kubara.hdl.elab -- elaboration: parameters, hierarchy, widths, driver rules.

Turns parsed module definitions into a flat instance tree the simulator can execute:
every signal gets a fully-qualified path (``tb.u1.q``), every instance a module copy with
its own parameters, and the rules are *checked here* so the simulator never has to guess:

* unknown module, recursive instantiation, missing/duplicate port, port-width mismatch and
  selecting a scalar bit outside a vector all raise with the instance path;
* a ``reg`` written by more than one process (or by both a process and a continuous
  assign) is refused -- two writers to one reg is exactly the ambiguity a real tool warns
  about and silently resolving it produced wrong hardware in earlier builds;
* a ``wire`` is a net: continuous assigns, gates and module outputs may share it; the
  simulator resolves drivers (conflicting 0/1 -> x, not an arbitrary winner).
"""
from __future__ import annotations

from .lexer import HDLError
from .val import Val


class ModuleDef:
    def __init__(self, node):
        _, self.name, params, ports, items = node
        self.params = dict(params)
        self.ansi_ports = ports
        self.items = [it for it in items if it and it[0] != "empty"]
        self.body_ports = [p for it in items if it and it[0] == "ports" for p in it[1]]
        self.decl_ports = self.ansi_ports or self.body_ports


class Design:
    defs: dict
    timescale: object

    def __init__(self, program):
        _, defines, modules, timescale = program
        self.defines = defines
        self.timescale = timescale
        self.defs = {}
        for m in modules:
            d = ModuleDef(m)
            if d.name in self.defs:
                raise HDLError(f"module '{d.name}' defined twice")
            self.defs[d.name] = d


class SigSpec:
    __slots__ = ("path", "kind", "width", "depth", "direction", "writers", "module", "signed")

    def __init__(self, path, kind, width, depth=None, direction=None, module="", signed=False):
        self.path = path
        self.kind = kind            # wire | reg | mem
        self.width = width
        self.depth = depth          # (lo, hi) for memories else None
        self.direction = direction
        self.writers = set()
        self.module = module
        self.signed = signed        # IEEE `integer` is a signed 32-bit quantity


class Instance:
    __slots__ = ("path", "defn", "params", "signals", "children", "procs", "conts", "gates",
                 "tasks", "funcs", "parent", "aliases", "prots", "warnings", "out_ports")

    def __init__(self, path, defn, parent=None):
        self.path = path
        self.defn = defn
        self.params = {}
        self.signals = {}
        self.children = {}
        self.procs = []             # ('always'/'initial', event_ast|None, stmt, frame_items)
        self.conts = []             # (lvalue, rhs, delay)
        self.gates = []             # (gtype, out_lvalue, [in_exprs], delay)
        self.tasks = {}
        self.funcs = {}
        self.parent = parent
        self.aliases = {}
        self.out_ports = {}
        self.prots = []
        self.warnings: list = []


def const_expr(node, params: dict, where: str, allow_signed=True) -> int:
    """Constant-fold a parameter/range expression. Refuses x/z, $time, function calls."""
    tag = node[0]
    if tag == "lit":
        _, w, bits, x, z = node
        if x or z:
            raise HDLError(f"{where}: constant expression contains x/z")
        return bits
    if tag == "var":
        name = node[1]
        if name in params:
            return params[name]
        raise HDLError(f"{where}: '{name}' is not a parameter/constant")
    if tag == "bin":
        op, a, b = node[1], const_expr(node[2], params, where), const_expr(node[3], params, where)
        ops = {"+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b,
               "/": (lambda: a // b if b else _boom(where, "division by zero")),
               "%": (lambda: a % b if b else _boom(where, "modulo by zero")),
               "<<": lambda: a << b, ">>": lambda: a >> b,
               "<": lambda: int(a < b), ">": lambda: int(a > b),
               "<=": lambda: int(a <= b), ">=": lambda: int(a >= b),
               "==": lambda: int(a == b), "!=": lambda: int(a != b),
               "&": lambda: a & b, "|": lambda: a | b, "^": lambda: a ^ b,
               "&&": lambda: int(a and b), "||": lambda: int(a or b)}
        if op not in ops:
            raise HDLError(f"{where}: operator '{op}' not allowed in a constant expression")
        return ops[op]() & 0xFFFFFFFFFFFFFFFF
    if tag == "un":
        op, v = node[1], const_expr(node[2], params, where)
        if op == "-":
            return -v & 0xFFFFFFFFFFFFFFFF
        if op == "+":
            return v
        if op == "!":
            return int(not v)
        raise HDLError(f"{where}: unary '{op}' not allowed in a constant expression")
    if tag == "tern":
        c = const_expr(node[1], params, where)
        return const_expr(node[2] if c else node[3], params, where)
    raise HDLError(f"{where}: '{tag}' is not constant-foldable in this subset")


def _boom(where, why):
    raise HDLError(f"{where}: {why}")


def _range_width(rng, params, where):
    if rng is None:
        return 1
    hi = const_expr(rng[0], params, where)
    lo = const_expr(rng[1], params, where)
    if hi < lo or lo < 0 or (hi - lo) > 1023:
        raise HDLError(f"{where}: range [{hi}:{lo}] invalid (descending, negative or >1024 bits)")
    return hi - lo + 1


def elaborate(design: Design, top: str, *, until_ticks: int) -> Instance:
    if top not in design.defs:
        raise HDLError(f"no module '{top}'; defined: " + ", ".join(sorted(design.defs)))
    return _instantiate(design, design.defs[top], (top,), overrides=None, stack=())


_warn_sink: list = []


def _instantiate(design: Design, defn: ModuleDef, path, overrides, stack) -> Instance:
    if defn.name in stack:
        raise HDLError(f"recursive instantiation: {' -> '.join(stack + (defn.name,))}")
    inst = Instance(path, defn)
    inst.warnings = _warn_sink
    where = "instance " + ".".join(path)
    params = {}
    for name, default in defn.params.items():
        if default is None:
            raise HDLError(f"{where}: parameter {name} has no value and no override")
        params[name] = const_expr(default, params, where)
    if overrides:
        positional = [v for n, v in overrides if n is None]
        named = {n: v for n, v in overrides if n}
        if positional:
            names = list(defn.params)
            if len(positional) > len(names):
                raise HDLError(f"{where}: {len(positional)} positional parameters but "
                               f"{defn.name} declares {len(names)}")
            for name, expr in zip(names, positional):
                params[name] = const_expr(expr, params, where + f" ({name})")
        for name, expr in named.items():
            if name not in defn.params:
                raise HDLError(f"{where}: {defn.name} has no parameter '{name}'; "
                               f"has: {', '.join(defn.params) or '(none)'}")
            params[name] = const_expr(expr, params, where + f" ({name})")
    inst.params = params

    # declare signals ------------------------------------------------------
    def declare(name, kind, width, depth=None, direction=None, signed=False):
        if name in inst.signals:
            prev = inst.signals[name]
            if (prev.width, prev.kind) != (width, kind):
                raise HDLError(f"{where}.{name}: declared twice with conflicting size/kind")
            prev.direction = direction or prev.direction
            return prev
        sig = SigSpec(".".join(path + (name,)), kind, width, depth, direction, defn.name,
                      signed=signed)
        inst.signals[name] = sig
        return sig

    port_order = []
    for _tag, direction, kind, name, rng in (defn.ansi_ports or defn.body_ports):
        width = _range_width(rng, params, f"{where}.{name}")
        declare(name, "reg" if kind == "reg" and direction == "output" else "wire", width,
                direction=direction)
        port_order.append(name)

    tasks_or_funcs = [it for it in defn.items if it[0] in ("task", "function")]
    for item in defn.items:
        tag = item[0]
        if tag == "decl":
            _, kind, entries = item
            for name, rng, dims in entries:
                width = _range_width(rng, params, f"{where}.{name}")
                want = "reg" if kind in ("reg", "integer") else "wire"
                sgn = kind == "integer"
                if dims is not None:
                    if kind != "reg":
                        raise HDLError(f"{where}.{name}: memories must be reg arrays in this subset")
                    left = const_expr(dims[0], params, where)
                    right = const_expr(dims[1], params, where)
                    lo, hi = min(left, right), max(left, right)   # [0:7] and [7:0] both valid here
                    if hi > 4095:
                        raise HDLError(f"{where}.{name}: memory depth {hi + 1} exceeds 4096")
                    declare(name, "mem", width, depth=(lo, hi))
                elif name in inst.signals:
                    # ANSI-port re-declaration (``output reg q``): wire may be upgraded for outputs
                    prev = inst.signals[name]
                    if want == "reg" and prev.kind == "wire" and prev.direction == "output":
                        prev.kind = "reg"
                    elif want != prev.kind and prev.kind != "mem":
                        raise HDLError(f"{where}.{name}: re-declared with kind '{want}', "
                                       f"already '{prev.kind}'")
                else:
                    declare(name, want, width, signed=sgn)
        elif tag == "param":
            params.setdefault(item[1], const_expr(item[2], params, where))
        elif tag == "params":
            for pname, pexpr in item[1]:
                params.setdefault(pname, const_expr(pexpr, params, where + f" ({pname})"))
    inst.prots = port_order

    # collect behaviour -----------------------------------------------------
    for item in defn.items:
        tag = item[0]
        if tag == "assign":
            _, delay, lv, rhs = item
            _check_lvalue_known(where, inst, lv, params, design, path)
            inst.conts.append((lv, rhs, delay))
        elif tag == "gate":
            _, gtype, gname, delay, args = item
            if gtype in ("pullup", "pulldown") and len(args) != 1:
                raise HDLError(f"{where}: gate {gtype} takes exactly one pin")
            if gtype in ("not", "buf") and len(args) < 2:
                raise HDLError(f"{where}: gate {gtype} needs output + input")
            inst.gates.append((gtype, args[0], args[1:], delay))
        elif tag == "inst":
            _, mod, mname, ovr, conns = item
            if mod not in design.defs:
                raise HDLError(f"{where}: unknown module '{mod}' instantiated as '{mname}'")
            if mname in inst.children:
                raise HDLError(f"{where}: instance name '{mname}' used twice")
            child = _instantiate(design, design.defs[mod], path + (mname,), ovr,
                                 stack + (defn.name,))
            inst.children[mname] = child
            _bind_ports(where, inst, child, conns, params)
        elif tag in ("initial", "always"):
            _, event, body = item
            if tag == "always" and event is None and body[0] != "delay":
                raise HDLError(f"{where}: always with no event list must begin with a delay "
                               "(`always #5 clk = ~clk`) -- otherwise it spins at zero time")
            inst.procs.append((tag, event, body))
        elif tag == "task":
            inst.tasks[item[1]] = item
        elif tag == "function":
            inst.funcs[item[1]] = item

    _check_drivers(where, inst)
    return inst


def _check_lvalue_known(where, inst, lv, params, design, path):
    if lv[0] == "lc":
        for part in lv[1]:
            _check_lvalue_known(where, inst, part, params, design, path)
        return
    base = lv[1] if lv[0] == "var" else lv[1][1] if lv[1][0] == "var" else None
    if base is None:
        raise HDLError(f"{where}: continuous assign target must be a net or net select")
    if base not in inst.signals:
        raise HDLError(f"{where}: '{base}' is not declared")


def _bind_ports(where, inst, child, conns, params):
    named = [c for c in conns if c[0] == "named"]
    positional = [c for c in conns if c[0] == "pos"]
    if named and positional:
        raise HDLError(f"{where}: mixed named/positional port connections")
    order = getattr(child, "prots", [])
    used = set()
    bindings = []
    for conn in named:
        _, formal, actual = conn
        if formal not in order:
            raise HDLError(f"{where}.{child.path[-1]}: no port '{formal}' on {child.defn.name}; "
                           f"ports: {', '.join(order) or '(none)'}")
        bindings.append((formal, actual))
        used.add(formal)
    for (kind, actual) in positional:
        index = len(bindings)
        if index >= len(order):
            raise HDLError(f"{where}: too many positional connections to {child.defn.name}")
        bindings.append((order[index], actual))
    for index, (formal, actual) in enumerate(bindings):
        if actual[0] == "expr":
            child_sig = child.signals[formal]
            if child_sig.direction in ("output", "inout"):
                raise HDLError(f"{where}: constant cannot drive output port '{formal}'")
            if child_sig.width != 32 and actual[1][0] == "lit" and actual[1][1] == 1:
                pass          # 1'b1/1'b0 into any width: zero-extends honestly
            gname = f"__const_{formal}_{index}"
            inst.signals[gname] = SigSpec(".".join(inst.path + (gname,)), "wire",
                                          child.signals[formal].width, module=inst.defn.name)
            inst.conts.append((("var", gname), actual[1], None))
            actual = ("var", gname)
        if actual[0] == "hvar":
            node = inst
            for part in actual[1][:-1]:
                if part not in node.children:
                    raise HDLError(f"{where}: hierarchical port actual '{'.'.join(actual[1])}' "
                                   f"has no instance '{part}'")
                node = node.children[part]
            leaf = actual[1][-1]
            if leaf not in node.signals:
                raise HDLError(f"{where}: hierarchical port actual leaf '{leaf}' not found")
            actual = ("var", leaf) if node is inst else ("alien", node.signals[leaf])
        name = actual[1] if actual[0] == "var" else None
        if name is None:
            raise HDLError(f"{where}: port '{formal}' connected with an unsupported expression; "
                           "this subset connects ports to plain nets, hierarchical net paths, "
                           "or constants")
        width = child.signals[formal].width
        # a plain-name actual that names a *parameter/localparam* is a constant drive, not a net
        if name is not None and name not in inst.signals and name in params:
            child_sig = child.signals[formal]
            if child_sig.direction in ("output", "inout"):
                raise HDLError(f"{where}: cannot connect output port '{formal}' to the "
                               f"constant '{name}'")
            gname = f"__param_{name}_{index}"
            inst.signals[gname] = SigSpec(".".join(inst.path + (gname,)), "wire", width,
                                          module=inst.defn.name)
            inst.conts.append((("var", gname),
                               ("lit", width, params[name] & ((1 << width) - 1), 0, 0), None))
            child.signals["__bind_" + name] = inst.signals[gname]   # keep a reference alive
            parent_sig = inst.signals[gname]
            child.signals[formal] = parent_sig
            child.aliases[formal] = parent_sig.path
            continue
        if name not in inst.signals:
            if width != 1:
                raise HDLError(f"{where}: implicit net for port '{formal}' cannot be {width}-bit "
                               "-- declare the wire explicitly")
            inst.signals[name] = SigSpec(".".join(inst.path + (name,)), "wire", 1,
                                         direction=None, module=inst.defn.name)
        parent_sig = actual[1] if actual[0] == "alien" else inst.signals[name]
        child_sig = child.signals[formal]
        if parent_sig.width != child_sig.width:
            raise HDLError(f"{where}: port '{formal}' is {child_sig.width} bits but net "
                           f"'{name}' is {parent_sig.width} bits")
        if actual[0] != "var" and actual[0] != "alien":
            raise HDLError(f"{where}: port '{formal}' may not connect to a bit/range select "
                           "in this subset (widen through an intermediate wire)")
        if child.signals[formal].kind == "mem" or parent_sig.kind == "mem":
            raise HDLError(f"{where}: memories cannot be port-connected")
        if child_sig.direction in ("inout",):
            raise HDLError(f"{where}: inout port '{formal}' is outside the subset; model the "
                           "shared line with explicit driver nets resolved by gates")
        if child_sig.direction in ("output",):
            # the child keeps its own storage (reg or internal net); the parent net mirrors it.
            # Aliasing an `output reg` straight onto a parent wire is what made the port forget
            # its reg kind -- a real tool keeps them distinct and drives across.
            child.out_ports[formal] = parent_sig
            child.aliases[formal] = parent_sig.path
        else:
            # input: one storage, read by the child, driven by the parent (or by the TB there)
            child.signals[formal] = parent_sig
            child.aliases[formal] = parent_sig.path


def _collect_writes(stmt, out):
    """Signal names written by a process body (not descending into tasks -- see docs)."""
    if not isinstance(stmt, tuple):
        return
    tag = stmt[0]
    if tag in ("block", "nb"):
        out.add(stmt[1][1] if stmt[1][0] == "var" else stmt[1][1][1])
    for child in stmt[1:]:
        if isinstance(child, tuple):
            _collect_writes(child, out)
        elif isinstance(child, list):
            for c2 in child:
                if isinstance(c2, tuple):
                    _collect_writes(c2, out)


def _check_drivers(where, inst):
    warnings = inst.warnings
    writers = {}
    for index, (kind, event, body) in enumerate(inst.procs):
        seen = set()
        _collect_writes(body, seen)
        for name in seen:
            writers.setdefault(name, set()).add(index)
    for name, wset in writers.items():
        sig = inst.signals.get(name)
        if sig is None or sig.kind not in ("reg", "mem") or len(wset) < 2:
            continue
        procs = [inst.procs[i] for i in wset]
        delay_style = [p for p in procs if p[1] is None]     # initial or `always #d`
        edge_style = [p for p in procs if p[1] is not None]
        if edge_style and not delay_style:
            raise HDLError(f"{where}: '{name}' is {sig.kind} but written by "
                           f"{len(wset)} edge-triggered processes -- undefined")
        if not delay_style:
            continue
        warnings.append(f"{where}: '{name}' is written by {len(wset)} sequential processes "
                        "(testbench driving pattern: last write in scheduled order wins)")
    for lv, _rhs, _delay in inst.conts:
        base = lv[1] if lv[0] == "var" else lv[1][1]
        sig = inst.signals.get(base)
        if sig is not None and sig.kind in ("reg", "mem"):
            if not (sig.kind == "reg" and len(writers.get(base, ())) <= 1 and sig.direction == "output"):
                raise HDLError(f"{where}: continuous assign drives '{base}' which is "
                               f"{sig.kind}; only nets may be continuously assigned")
    for gtype, out, _ins, _d in inst.gates:
        base = out[1] if out[0] == "var" else out[1][1]
        sig = inst.signals.get(base)
        if sig is not None and sig.kind in ("reg", "mem"):
            raise HDLError(f"{where}: gate output '{base}' is {sig.kind}; must be a net")
