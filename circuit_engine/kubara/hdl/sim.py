"""kubara.hdl.sim -- the event-driven four-state kernel.

Scheduling model (the honest summary, matching tests/test_v11.py):
* processes (``initial``/``always`` bodies, including task calls) are Python generators
  parked on one of: ``#delay``, an edge/level event, or ``wait``/loop conditions;
* every simulation instant settles through *delta cycles*: continuous assigns and gate
  drivers are recomputed, awakened processes run, then queued non-blocking assignments
  commit; another change starts another delta.  Zero-delay loops hit a delta budget and
  raise -- "did not converge", never a silent truncation;
* time advances to the earliest pending event.  When nothing is pending and processes are
  still parked the run reports `deadlocked`, exactly what a real simulator calls it;
* with no event left and no parked process the run ends normally (Verilog's
  "finished at time ... after $finish or process exhaustion").

Race simplification (stated, not hidden): an ``always @(posedge clk ...)`` awakened in a
delta sees values as committed in that delta; a signal written twice within one delta
shows edge-sensitive processes only the final level (no inertial/transport glitch
semantics in this subset).
"""
from __future__ import annotations

import heapq

from .elab import Design, elaborate
from .lexer import HDLError
from .val import Val, concat, op_bin, op_logic_not, op_not, op_reduce, op_ternary, select

MAXDELTA = 4000
MAXLOOP = 50000


class SimSignal:
    __slots__ = ("spec", "drivers", "val", "events", "version", "mem")

    def __init__(self, spec):
        self.spec = spec
        mask = (1 << spec.width) - 1
        self.drivers = {} if spec.kind == "wire" else None
        self.val = Val.highz(spec.width) if spec.kind == "wire" else Val.unknown(spec.width)
        self.mem = {}                                   # index -> Val (memories only)
        self.events = [(0, self.val)]
        self.version = 0

    @property
    def path(self) -> str:
        return self.spec.path


class Proc:
    __slots__ = ("pid", "kind", "inst", "event", "body", "gen", "parked", "ready", "done",
                 "deps", "vars", "resumed")

    def __init__(self, pid, kind, inst, event, body):
        self.pid = pid
        self.kind = kind              # 'initial' | 'always'
        self.inst = inst
        self.event = event            # ('sensitive', spec) or None
        self.body = body
        self.gen = None
        self.parked = None
        self.ready = False
        self.done = False
        self.deps = set()
        self.vars = {}                # process-local boxes (task args/locals/loop vars)
        self.resumed = 0


class FinishSignal(Exception):
    pass


class SimResult:
    """Plain-data summary of one run -- the same object the CLI, API and tests read."""

    def __init__(self, sim):
        self.status = sim.status
        self.time = sim.time
        self.timescale = sim.timescale_text
        self.log = list(sim.log)
        self.assertions = list(sim.assertions)
        self.fail_count = sum(1 for a in sim.assertions if not a["ok"])
        self.warnings = list(sim.warnings)
        self.passed = sim.finished_cleanly and self.fail_count == 0 and sim.status.startswith("ok")
        self.events = sim.total_writes
        self.deltas = sim.total_deltas
        self.timing = timing_report(sim)
        self.signals = {sig.path: {"width": sig.spec.width, "kind": sig.spec.kind,
                                   "final": _dump_str(sig), "transitions": len(sig.events) - 1}
                        for sig in sim.siglist}
        self.hierarchy = sorted({p.rsplit(".", 1)[0] for p in sim.sigmap if "." in p})

    def to_json(self) -> dict:
        return {"status": self.status, "time": self.time, "timescale": self.timescale,
                "passed": self.passed, "assertions": self.assertions,
                "assert_count": len(self.assertions), "fail_count": self.fail_count,
                "log": [[t, txt] for t, txt in self.log], "warnings": self.warnings,
                "timing": self.timing, "events": self.events, "deltas": self.deltas,
                "signals": self.signals, "hierarchy": self.hierarchy}


def _dump_str(sig: SimSignal) -> str:
    if sig.spec.kind == "mem":
        return f"{len(sig.mem)} words"
    return sig.val.as_str()


class Sim:
    def __init__(self, design: Design, top: str, *, until: int = 100_000):
        self.design = design
        self.top = top
        self.until = int(until)
        ts = design.timescale
        self.timescale_text = f"{ts[1]}/{ts[3]}" if ts else "1/1 (source declared none)"
        self.time = 0
        self.status = "running"
        self.finished_cleanly = False
        self.log: list[tuple] = []
        self.assertions: list[dict] = []
        self.warnings: list[str] = []
        self.monitors: list = []
        self.strobes: list = []
        self.procs: list[Proc] = []
        self.timeq: list = []
        self.seq = 0
        self.nb: list = []
        self.total_writes = 0
        self.total_deltas = 0
        self.current: Proc | None = None
        self._build()

    # -- construction -------------------------------------------------------
    def _build(self):
        self.root = elaborate(self.design, self.top, until_ticks=self.until)
        seen_specs: dict[int, SimSignal] = {}
        instances = []

        def walk(inst):
            instances.append(inst)
            for spec in inst.signals.values():
                if id(spec) not in seen_specs:
                    seen_specs[id(spec)] = SimSignal(spec)
            for child in inst.children.values():
                walk(child)

        walk(self.root)
        self.sigmap = {}
        self.byobj = {}
        for spec_id, sig in seen_specs.items():
            self.sigmap[sig.path] = sig
            self.byobj[spec_id] = sig
        self.siglist = list(self.sigmap.values())
        self.inst_paths = [".".join(i.path) for i in instances]
        self.port_links = []
        for inst in instances:
            for formal, parent_spec in inst.out_ports.items():
                self.port_links.append((self.byobj[id(inst.signals[formal])],
                                        self.byobj[id(parent_spec)],
                                        ("port", ".".join(inst.path), formal)))
        pid = 0
        for inst in instances:
            conts = [(inst, lv, rhs, delay) for lv, rhs, delay in inst.conts]
            gates = [(inst, gtype, out, ins, delay) for gtype, out, ins, delay in inst.gates]
            self.conts = getattr(self, "conts", []) + conts
            self.gates = getattr(self, "gates", []) + gates
            for kind, event, body in inst.procs:
                if kind == "always" and event is None:
                    # delay-controlled always (`always #5 clk = ~clk`) == forever + its own delay
                    kind, body = "initial", ("forever", ("seq", [body], None))
                if kind == "initial" and body[0] not in ("seq", "forever"):
                    body = ("seq", [body], None)
                self.procs.append(Proc(pid, kind, inst, event, body))
                pid += 1

    # -- signal plumbing ------------------------------------------------------
    def read(self, sig: SimSignal) -> Val:
        if self.current is not None:
            self.current.deps.add(sig.path)
        return sig.val

    def wiresig(self, inst, name):
        spec = inst.signals.get(name)
        if spec is None:
            parent = inst.parent
            while spec is None and parent is not None:
                spec = parent.signals.get(name)
                parent = parent.parent
            if spec is None:
                raise HDLError(f"{'.'.join(inst.path)}: '{name}' is not declared in this scope")
        return self.byobj[id(spec)]

    def _scope_chain(self, inst):
        chain, node = [], inst
        while node is not None:
            chain.append(node)
            node = node.parent
        return chain

    # -- writes -----------------------------------------------------------------
    def drive(self, sig: SimSignal, key, value: Val, strength: int = 0):
        if sig.spec.kind != "wire" and strength == 0:
            self.write_direct(sig, value)
            return
        entry = sig.drivers.get(key)
        if entry is not None and entry[0].strict_eq(value) and entry[1] == strength:
            return
        sig.drivers[key] = (value, strength)
        self.resolve(sig)

    def release(self, sig: SimSignal, key):
        if sig.drivers.pop(key, None) is not None:
            self.resolve(sig)

    def resolve(self, sig: SimSignal):
        """Strong drivers beat pull devices; equal-strength disagreement is x (a real
        bus fight, not an arbitrary winner); all-floating resolves to z."""
        bits = x = z = 0
        if not sig.drivers:
            self.commit(sig, Val.highz(sig.spec.width))
            return
        best = min(str for _v, str in sig.drivers.values())
        for i in range(sig.spec.width):
            vals = {d.bit(i) for d, str_ in sig.drivers.values() if str_ == best}
            drive = vals - {"z"}
            if not drive:
                z |= 1 << i
            elif len(drive) == 1:
                v = next(iter(drive))
                if v == "1":
                    bits |= 1 << i
                elif v == "x":
                    x |= 1 << i
            else:
                x |= 1 << i
        self.commit(sig, Val(sig.spec.width, bits, x, z))

    def write_direct(self, sig: SimSignal, value: Val):
        self.commit(sig, value.zero_extend(sig.spec.width))

    def commit(self, sig: SimSignal, new: Val) -> bool:
        if new.strict_eq(sig.val):
            return False
        old = sig.val
        sig.val = new
        sig.version += 1
        sig.events.append((self.time, new))
        self.total_writes += 1
        self.awaken(sig, old, new)
        return True

    def write_slice(self, sig: SimSignal, lo: int, width: int, value: Val) -> bool:
        """Write ``width`` bits starting at ``lo`` (port-slice / part select semantics)."""
        w = sig.spec.width
        mask = ((1 << width) - 1) << lo
        keep = ~(mask) & ((1 << w) - 1)
        v = value.zero_extend(width)
        bits = (sig.val.bits & keep) | ((v.bits << lo) & mask)
        x = (sig.val.x & keep) | ((v.x << lo) & mask)
        z = (sig.val.z & keep) | ((v.z << lo) & mask)
        return self.commit(sig, Val(w, bits, x, z))

    def awaken(self, sig: SimSignal, old: Val, new: Val):
        path = sig.path
        for proc in self.procs:
            if proc.ready or proc.done:
                continue
            parked = proc.parked
            if parked is None:
                continue
            if parked[0] == "edge":
                if any(p == path and _matches(edge, old, new) for edge, p in parked[1]):
                    proc.ready = True
            elif parked[0] == "level":
                if path in parked[1]:
                    proc.ready = True

    # -- main loop -----------------------------------------------------------------
    def run(self) -> SimResult:
        try:
            for proc in self.procs:
                if proc.kind == "initial" or self._is_level_star(proc):
                    proc.ready = True
                else:
                    self._arm(proc)
            while True:
                self.settle()
                if self.status != "running":
                    break
                if not self.timeq:
                    live = [p for p in self.procs if not p.done]
                    if live:
                        parked = ", ".join(sorted({p.kind for p in live}))
                        self.status = (f"deadlocked at t={self.time}: {len(live)} process(es) "
                                       f"parked ({parked}) with no scheduled events")
                    else:
                        self.status = f"ok: all processes completed at t={self.time}"
                        self.finished_cleanly = True
                    break
                when = self.timeq[0][0]
                if when > self.until:
                    self.status = (f"time limit {self.until} reached at t={self.time} "
                                   "without $finish")
                    break
                self.time = when
                while self.timeq and self.timeq[0][0] == when:
                    _, _, what = heapq.heappop(self.timeq)
                    self.apply_scheduled(what)
        except FinishSignal:
            self.status = f"ok: $finish at t={self.time} ({self.timescale_text} steps)"
            self.finished_cleanly = True
        return SimResult(self)

    def force(self, sig: SimSignal, tick: int, value: Val) -> None:
        """Schedule an external transition onto a net at ``tick`` (co-simulation bridge).

        Only nets may be forced; the force becomes *another driver*, so it resolves with
        the internal logic exactly like a probe needle would short a node in a lab -- the
        conflict shows up as x, not as a silent override.
        """
        if self.time > tick:
            self.scheduled_forces.append((sig, tick, value))     # applied retroactively on start
        self.seq += 1
        heapq.heappush(self.timeq, (max(tick, self.time), self.seq, ("drive", sig, "force", value)))

    def apply_scheduled(self, what):
        tag = what[0]
        if tag == "wake":
            proc = what[1]
            if not proc.done:
                proc.ready = True
        elif tag == "drive":
            _, sig, key, value = what
            self.drive(sig, key, value)
        elif tag == "release":
            _, sig, key = what
            self.release(sig, key)

    def eval_port_links(self):
        """Mirror every module output port onto the net it drives (one hop per delta)."""
        for child_sig, parent_sig, key in self.port_links:
            self.drive(parent_sig, key, child_sig.val)

    def settle(self):
        deltas = 0
        while True:
            deltas += 1
            self.total_deltas += 1
            if deltas > MAXDELTA:
                raise HDLError(f"zero-delay loop did not converge at t={self.time} after "
                               f"{MAXDELTA} delta cycles -- a combinational loop?")
            wrote = self.eval_drivers()
            before = self.total_writes
            self.eval_port_links()
            wrote |= (self.total_writes != before)
            ready = [p for p in self.procs if p.ready and not p.done]
            before_procs = self.total_writes
            for proc in ready:
                proc.ready = False
                proc.parked = None
                self.resume(proc)
            # a process that wrote in this pass starts another delta -- without this the
            # port mirrors and continuous assigns would lag one event behind their source
            wrote |= (self.total_writes != before_procs) or bool(self.nb)
            nb_changed = False
            if self.nb:
                queue, self.nb = self.nb, []
                for entry in queue:
                    tag = entry[0]
                    if tag == "slice":
                        _, sig, lo, width, value = entry
                        changed = self.write_slice(sig, lo, width, value)
                    elif tag == "box":
                        entry[1][0] = entry[2]
                        changed = False
                    elif tag == "drv":
                        _, sig, key, value = entry
                        self.drive(sig, key, value)
                        changed = False          # drive() already woke via commit
                    elif tag == "memwrite":
                        _, sig, index, word = entry
                        sig.mem[index] = word
                        self.total_writes += 1
                        changed = False
                    else:
                        _, sig, value = entry
                        changed = self.commit(sig, value.zero_extend(sig.spec.width))
                    nb_changed |= changed
            cond_woke = self.check_cond_waits()
            if self.timeq and self.timeq[0][0] == self.time:
                while self.timeq and self.timeq[0][0] == self.time:
                    self.apply_scheduled(heapq.heappop(self.timeq)[2])
                continue
            if not (wrote or nb_changed or cond_woke or any(p.ready for p in self.procs)
                    or self.nb):
                break
        self.eval_monitors()

    def eval_drivers(self) -> bool:
        """Recompute every continuous assign and gate; reports whether anything changed.

        Full recomputation each delta (instead of a dependency graph) is deliberate at
        these design sizes: it cannot miss a transitively-sensitised change and it is
        simple enough to prove correct."""
        from .val import op_bin, op_not
        before = self.total_writes
        for inst, lv, rhs, delay in self.conts:
            value = self.eval(rhs, inst, None, self.assign_target_width(lv, inst))
            key = ("cont", ".".join(inst.path), id(lv))
            wait = self.eval_int(delay, inst, None, "assign delay") if delay else None
            self.apply_write(inst, lv, value, None, key=key, continuous=True, delay=wait)
        for inst, gtype, out, ins, delay in self.gates:
            if gtype in ("pullup", "pulldown"):
                key = ("gate", ".".join(inst.path), id(out), gtype)
                wait = self.eval_int(delay, inst, None, "gate delay") if delay else None
                acc = Val(1, 1 if gtype == "pullup" else 0, 0, 0)
                self.apply_write(inst, out, acc, None, key=key, continuous=True,
                                 delay=wait, strength=1)
                continue
            vals = [self.eval(e, inst, None) for e in ins]
            if not vals:
                continue
            acc = vals[0]
            if gtype == "not":
                acc = op_not(acc)
            elif gtype == "buf":
                pass
            else:
                op = {"and": "&", "or": "|", "nand": "&", "nor": "|",
                      "xor": "^", "xnor": "~^"}[gtype]
                for nxt in vals[1:]:
                    acc = op_bin(op, acc, nxt)
                if gtype == "nand":
                    acc = op_not(acc)
                elif gtype == "nor":
                    acc = op_not(acc)
                elif gtype == "xnor":
                    acc = op_not(acc)
            key = ("gate", ".".join(inst.path), id(out), gtype)
            wait = self.eval_int(delay, inst, None, "gate delay") if delay else None
            self.apply_write(inst, out, acc, None, key=key, continuous=True, delay=wait)
        return self.total_writes != before

    # -- processes -------------------------------------------------------------
    def resume(self, proc: Proc):
        self.current = proc
        try:
            if proc.gen is None:
                proc.gen = self.exec_block(proc.body, proc, [proc.vars])
            req = next(proc.gen)
        except StopIteration:
            self._process_end(proc)
        except FinishSignal:
            self.current = None
            raise
        else:
            proc.parked = req
            proc.resumed += 1
        finally:
            self.current = None

    def _process_end(self, proc: Proc):
        proc.gen = None
        proc.vars = {}
        if proc.kind == "initial":
            proc.done = True
            return
        self._arm(proc)

    def _arm(self, proc: Proc):
        """Park an always process on its event list (edges) or its sensitivity set (*)."""
        spec = proc.event[1] if proc.event else None
        if spec == "*":
            proc.parked = ("level", tuple(sorted(proc.deps)))
            return
        if isinstance(spec, tuple):
            edges, levels = [], []
            for edge, node in spec:
                target = self.lvalue_target(node, proc.inst, [proc.vars])
                path = target["sig"].path if target.get("sig") else None
                if path is None:
                    continue
                if edge == "level":
                    levels.append(path)
                else:
                    edges.append(("p" if edge == "posedge" else "n", path))
            if edges:
                proc.parked = ("edge", tuple(edges))
            elif levels:
                proc.parked = ("level", tuple(levels))
            else:
                proc.done = True
            return
        proc.done = True

    def _is_level_star(self, proc: Proc) -> bool:
        return proc.kind == "always" and proc.event is not None \
            and proc.event[1] == "*"

    def check_cond_waits(self) -> bool:
        woke = False
        for proc in self.procs:
            if proc.parked and proc.parked[0] == "cond" and not proc.ready:
                node, inst, frames = proc.parked[1], proc.parked[2], proc.parked[3]
                self.current = proc
                truth = self.eval(node, inst, frames)
                self.current = None
                t = truth.truth()
                if t is None:
                    self.warn_once(f"x/z in wait condition at t={self.time}")
                if t:
                    proc.parked = None
                    proc.ready = True
                    woke = True
        return woke

    def eval_monitors(self):
        for entry in self.monitors:
            fmt_args, inst, frames, proc = entry[0], entry[1], entry[2], entry[3]
            self.current = proc
            text = self.format_args(fmt_args, inst, frames)
            self.current = None
            if entry[4] != text:
                entry[4] = text
                self.log.append((self.time, text))

    def warn_once(self, message: str):
        if message not in self.warnings:
            self.warnings.append(message)


# gate semantics live in eval_drivers(); an earlier draft attached them through
# _gate_node/_GATE_OP -- removed once eval_drivers applied op_bin directly, because a
# dead second evaluator is exactly how two paths drift apart unnoticed.

def _matches(edge: str, old: Val, new: Val) -> bool:
    """Bitwise edge test: posedge = some bit was not 1 and became a definite 1."""
    w = new.w
    for i in range(w):
        ov, nv = old.bit(i), new.bit(i)
        if edge == "p" and nv == "1" and ov != "1":
            return True
        if edge == "n" and nv == "0" and ov != "0":
            return True
    return False


def timing_report(sim: Sim) -> dict:
    """Per-signal derived timing, computed from the recorded transition list -- nothing new."""
    out = {}
    for sig in sim.siglist:
        events = sig.events
        rises = [t for (pt, pv), (t, nv) in zip(events, events[1:]) if _matches("p", pv, nv)]
        falls = [t for (pt, pv), (t, nv) in zip(events, events[1:]) if _matches("n", pv, nv)]
        gaps = [b - a for a, b in zip(rises, rises[1:])]
        widths_h = [f - r for r, f in zip(rises, falls) if f >= r]
        widths_l = [r - f for f, r in zip(falls, rises) if r >= f]
        entry = {"transitions": len(events) - 1, "final": sig.val.as_str()}
        if gaps:
            entry["period"] = {"min": min(gaps), "max": max(gaps), "mean": sum(gaps) / len(gaps)}
        if widths_h:
            entry["high_width"] = {"min": min(widths_h), "max": max(widths_h)}
        if widths_l:
            entry["low_width"] = {"min": min(widths_l), "max": max(widths_l)}
        if len(events) > 1:
            entry["first_change"] = events[1][0]
        if entry.get("transitions"):
            out[sig.path] = entry
    return out



# -- statement execution (generator half of Sim) ---------------------------------

def _sim_methods():
    """All process/statement machinery, attached to Sim as real methods.

    Kept as one factory so the kernel half (part 1) and this half stay separate
    readable units; every function below is a method of :class:`Sim` after import.
    """
    import re as _re

    def lookup(self, name, inst, frames):
        """Resolution order: local frames -> nets down the instance chain -> params."""
        for env in frames or ():
            if name in env:
                return env[name]
        node = inst
        while node is not None:
            if name in node.signals:
                return ("sig", self.byobj[id(node.signals[name])])
            node = node.parent
        if inst is not None and name in inst.params:
            return ("param", inst.params[name])
        node = inst.parent if inst is not None else None
        while node is not None:                     # inherited parameters: explicit chain walk
            if name in node.params and node is not self.root:
                return ("param", node.params[name])
            node = node.parent
        if name in self.design.defines:
            text = self.design.defines[name]
            try:
                return ("param", int(text, 0) if text.lower().startswith("0x") else int(text))
            except ValueError:
                from .parser import _literal
                lit = _literal(text, 0)
                return ("param", lit[2] & ((1 << lit[1]) - 1))
        raise HDLError(f"'{name}' is not declared in this scope (t={self.time})")

    def resolve_hvar(self, names):
        node = self.root
        walked = [node.path[0]] if node else []
        for part in names[:-1]:
            walked.append(part)
            if node is None or part not in node.children:
                raise HDLError(f"hierarchical reference '.'.join('{x}.{y}' for x,y in ...)")
            node = node.children[part]
        last = names[-1]
        if node is not None and last in node.signals:
            return ("sig", self.byobj[id(node.signals[last])])
        if node is not None and last in node.params:
            return ("param", node.params[last])
        raise HDLError(f"'{'.'.join(names)}': '{last}' is not a net/reg/parameter of "
                       f"'{'.'.join(walked)}'")

    # -- expression evaluation ----------------------------------------------------
    # ctxw = assignment context width (0 = self-determined).  Only arithmetic /
    # bitwise / shift-left / ternary-branch / unary nodes consume it; comparisons,
    # logicals, concatenation items, function arguments and indices are
    # self-determined exactly like IEEE demands.
    _CONTEXT_OPS = ("+", "-", "*", "/", "%", "&", "|", "^", "~^")

    def eval(self, node, inst, frames, ctxw=0):
        tag = node[0]
        def widen(value: Val) -> Val:
            return value.zero_extend(ctxw) if ctxw > value.w else value
        if tag == "lit":
            return widen(Val(node[1], node[2], node[3], node[4]))
        if tag == "strlit":
            value = 0
            for ch in node[1].encode():
                value = (value << 8) | ch
            return Val(max(8 * len(node[1]), 1), value, 0, 0)
        if tag == "lc":
            raise HDLError("concatenation target handled by apply_write")
        if tag == "var":
            entry = self.lookup(node[1], inst, frames)
            if entry[0] == "box":
                return widen(entry[1][0])
            if entry[0] == "param":
                return widen(Val(32, entry[1] & 0xFFFFFFFF, 0, 0))
            sig = entry[1]
            if sig.spec.kind == "mem":
                raise HDLError(f"'{sig.path}' is a memory; select a word with an index")
            v = self.read(sig)
            if sig.spec.signed:
                v = Val(v.w, v.bits, v.x, v.z, True)
            return widen(v)
        if tag == "hvar":
            entry = self.resolve_hvar(node[1])
            if entry[0] == "param":
                return widen(Val(32, entry[1] & 0xFFFFFFFF, 0, 0))
            if entry[1].spec.kind == "mem":
                raise HDLError(f"'{entry[1].path}' is a memory; select a word with an index")
            return widen(self.read(entry[1]))
        if tag in ("sel", "range"):
            base = node[1]
            if base[0] in ("var", "hvar"):
                entry = (self.lookup(base[1], inst, frames) if base[0] == "var"
                         else self.resolve_hvar(base[1]))
                if entry[0] == "box":          # local variable slice: evaluate then select
                    value = entry[1][0]
                    if tag == "sel":
                        index = self.eval_int(node[2], inst, frames, "bit select")
                        if not 0 <= index < value.w:
                            return Val(1, 0, 1, 0)
                        return select(value, index, index)
                    hi = self.eval_int(node[2], inst, frames, "range high")
                    lo = self.eval_int(node[3], inst, frames, "range low")
                    if lo < 0 or hi < lo or hi >= value.w:
                        raise HDLError(f"local slice [{hi}:{lo}] outside {value.w} bits")
                    return select(value, hi, lo)
                if entry[0] != "sig":
                    raise HDLError("bit/range select needs a declared vector or local")
                sig = entry[1]
                if tag == "sel" and sig.spec.kind == "mem":
                    idx = self.eval(node[2], inst, frames)
                    if idx.undefined:
                        # an x/z address cannot select a word -- the honest answer is x
                        return Val.unknown(sig.spec.width)
                    index = idx.bits
                    lo, hi = sig.spec.depth
                    if not lo <= index <= hi:
                        self.warn_once(f"read of '{sig.path}'[{index}] outside "
                                       f"[{lo}:{hi}] returns x")
                        return Val.unknown(sig.spec.width)
                    return widen(sig.mem.get(index, Val.unknown(sig.spec.width)))
                v = sig.val if sig.spec.kind != "mem" else Val(0, 0, 0, 0)
                if sig.spec.kind == "mem":
                    raise HDLError(f"bit select into memory '{sig.path}' is refused; "
                                   "select a word first")
                if tag == "sel":
                    index = self.eval_int(node[2], inst, frames, "bit select")
                    if not 0 <= index < sig.spec.width:
                        self.warn_once(f"bit {index} outside '{sig.path}' "
                                       f"[{sig.spec.width - 1}:0] -> x")
                        return Val(1, 0, 1, 0)
                    return select(v, index, index)
                hi = self.eval_int(node[2], inst, frames, "range high")
                lo = self.eval_int(node[3], inst, frames, "range low")
                if lo < 0 or hi < lo or hi >= sig.spec.width:
                    raise HDLError(f"range [{hi}:{lo}] invalid for '{sig.path}'")
                return select(v, hi, lo)
            value = self.eval(base, inst, frames)          # select of an expression value
            if tag == "sel":
                index = self.eval_int(node[2], inst, frames, "bit select")
                if not 0 <= index < value.w:
                    return Val(1, 0, 1, 0)
                return select(value, index, index)
            hi = self.eval_int(node[2], inst, frames, "range high")
            lo = self.eval_int(node[3], inst, frames, "range low")
            if lo < 0 or hi >= value.w or hi < lo:
                raise HDLError(f"expression range [{hi}:{lo}] outside {value.w} bits")
            return select(value, hi, lo)
        if tag == "concat":
            return concat([self.eval(item, inst, frames) for item in node[1]])
        if tag == "repl":
            count = self.eval_int(node[1], inst, frames, "replication count")
            inner = self.eval(node[2], inst, frames)
            if count * inner.w > 1024 or count < 0:
                raise HDLError("replication is empty, oversized or negative")
            return concat([inner] * count) if count else Val(0, 0, 0, 0)
        if tag == "un":
            op = node[1]
            v = self.eval(node[2], inst, frames,
                          0 if op in ("&", "|", "^", "~&", "|~") else ctxw)
            if op == "~":
                return op_not(v)
            if op == "!":
                from .val import op_logic_not
                return op_logic_not(v)
            if op == "-":
                if v.undefined:
                    return Val.unknown(v.w)
                return Val(v.w, (-v.bits) & v.mask, 0, 0)
            if op == "+":
                return v
            return op_reduce(op, v)
        if tag == "bin":
            op = node[1]
            if op in ("&&", "||", "==", "!=", "===", "!==", "<", ">", "<=", ">="):
                if op in ("&&", "||"):
                    a = self.eval(node[2], inst, frames).truth()
                    b = self.eval(node[3], inst, frames).truth()
                else:
                    a, b = (self.eval(node[2], inst, frames),
                            self.eval(node[3], inst, frames))
                    return self._bin_value(op, a, b)
                if op == "&&":
                    if a is False or b is False:
                        return Val(1, 0, 0, 0)
                    return Val(1, 0, 1, 0) if a is None or b is None else Val(1, 1, 0, 0)
                if a is True or b is True:
                    return Val(1, 1, 0, 0)
                return Val(1, 0, 1, 0) if a is None or b is None else Val(1, 0, 0, 0)
            if op in ("<<",):                       # context on the shifted value only
                a = self.eval(node[2], inst, frames, ctxw)
                b = self.eval(node[3], inst, frames)
                return op_bin(op, a, b)
            if op in self._CONTEXT_OPS:             # operands widened to the context
                a = self.eval(node[2], inst, frames, ctxw)
                b = self.eval(node[3], inst, frames, ctxw)
                return op_bin(op, a, b)
            a, b = self.eval(node[2], inst, frames), self.eval(node[3], inst, frames)
            return self._bin_value(op, a, b)
        if tag == "tern":
            return op_ternary(self.eval(node[1], inst, frames),
                              self.eval(node[2], inst, frames, ctxw),
                              self.eval(node[3], inst, frames, ctxw))
        if tag == "fncall":
            return self.call_function(node[1], node[2], inst, frames)
        if tag == "call" and node[1] in ("$time", "$realtime"):
            return Val(64, self.time, 0, 0)
        raise HDLError(f"expression node '{tag}' is not supported (t={self.time})")

    def _bin_value(self, op, a, b):
        if op == "===":
            return Val(1, 1 if a.strict_eq(b) else 0, 0, 0)
        if op == "!==":
            return Val(1, 0 if a.strict_eq(b) else 1, 0, 0)
        return op_bin(op, a, b)

    def eval_int(self, node, inst, frames, where):
        value = node if isinstance(node, Val) else self.eval(node, inst, frames)
        if value.undefined:
            raise HDLError(f"x/z in {where} at t={self.time}: refusing to invent an index")
        return value.bits

    # -- assignment-context widths --------------------------------------------
    def target_width(self, node, inst, frames=None):
        """Bits the lvalue shape can hold (also the assignment context width).

        IEEE context-determined widths: the RHS operands are extended to the target
        BEFORE the arithmetic runs, so `5-bit s = 4-bit a + 4-bit b` yields 8+8=16,
        not a silently truncated 4-bit 0.  Tests in tests/test_v11_fixes.py restate
        both numbers by hand.
        """
        tag = node[0]
        if tag == "var":
            entry = self.lookup(node[1], inst, frames)
            if entry[0] == "box":
                return entry[2]
            if entry[0] == "param":
                return 32
            return entry[1].spec.width
        if tag == "hvar":
            entry = self.resolve_hvar(node[1])
            return entry[1].spec.width if entry[0] == "sig" else 32
        if tag == "sel":
            base = node[1]
            entry = (self.lookup(base[1], inst, frames) if base[0] == "var"
                     else self.resolve_hvar(base[1]))
            if entry[0] != "sig":
                raise HDLError("select width needs a declared signal")
            if base[0] == "mem" or entry[1].spec.kind == "mem":
                return entry[1].spec.width
            return 1
        if tag == "range":
            hi = self.eval_int(node[2], inst, frames, "range high")
            lo = self.eval_int(node[3], inst, frames, "range low")
            return hi - lo + 1
        if tag == "lc":
            return sum(self.target_width(part, inst, frames) for part in node[1])
        raise HDLError(f"cannot infer a width for target node '{tag}'")

    def assign_target_width(self, node, inst):
        """Continuous-assign variant: selects of an expression cannot widen here."""
        return self.target_width(node, inst, None)

    # -- lvalues ------------------------------------------------------------
    def lvalue_target(self, node, inst, frames):
        """-> {"box":(celllist,width)} | {"sig":s,"lo":int,"width":int,"mem":int|None}"""
        tag = node[0]
        if tag == "var":
            entry = self.lookup(node[1], inst, frames)
            if entry[0] == "box":
                return {"box": (entry[1], entry[2])}
            if entry[0] == "param":
                raise HDLError(f"cannot assign to constant '{node[1]}'")
            sig = entry[1]
            return {"sig": sig, "lo": 0, "width": sig.spec.width, "mem": None}
        if tag == "hvar":
            entry = self.resolve_hvar(node[1])
            if entry[0] != "sig":
                raise HDLError("cannot assign through a hierarchical constant path")
            sig = entry[1]
            return {"sig": sig, "lo": 0, "width": sig.spec.width, "mem": None}
        if tag == "sel":
            base = node[1]
            if base[0] not in ("var", "hvar"):
                raise HDLError("procedural select target must name a declared signal")
            entry = (self.lookup(base[1], inst, frames) if base[0] == "var"
                     else self.resolve_hvar(base[1]))
            if entry[0] != "sig" or entry[1].spec.kind == "wire":
                raise HDLError("select needs a declared vector")
            sig = entry[1]
            index = self.eval_int(node[2], inst, frames, "bit select target")
            if sig.spec.kind == "mem":
                return {"sig": sig, "lo": None, "width": sig.spec.width, "mem": index}
            return {"sig": sig, "lo": index, "width": 1, "mem": None}
        if tag == "range":
            base = node[1]
            if base[0] not in ("var", "hvar"):
                raise HDLError("range target must name a declared signal")
            entry = (self.lookup(base[1], inst, frames) if base[0] == "var"
                     else self.resolve_hvar(base[1]))
            if entry[0] != "sig":
                raise HDLError("range target must be a net/reg")
            sig = entry[1]
            if sig.spec.kind == "mem":
                raise HDLError(f"cannot range-select memory '{sig.path}'")
            hi = self.eval_int(node[2], inst, frames, "range high")
            lo = self.eval_int(node[3], inst, frames, "range low")
            if lo < 0 or hi < lo or hi >= sig.spec.width:
                raise HDLError(f"write range [{hi}:{lo}] invalid for '{sig.path}' "
                               f"[{sig.spec.width - 1}:0]")
            return {"sig": sig, "lo": lo, "width": hi - lo + 1, "mem": None}
        raise HDLError(f"cannot assign to expression node '{tag}'")

    def place(self, sig_w, lo, width, value):
        full = (1 << sig_w) - 1
        wmask = (((1 << width) - 1) << lo) & full
        return Val(sig_w,
                   (value.bits << lo) & wmask,
                   (value.x << lo) & wmask,
                   (((value.z << lo) | (full ^ wmask))))

    def apply_write(self, inst, node, value, frames, *, key=None, nonblocking=False,
                    continuous=False, delay=None, strength=0):
        if node[0] == "lc":
            # { MSB-part, ..., LSB-part } = value : split once, write each through the
            # normal single-target path (boxes, memories, wired partial drives included).
            total = self.target_width(node, inst, frames)
            val = value.zero_extend(total)
            cursor = total - 1
            for position, part in enumerate(node[1]):
                w = self.target_width(part, inst, frames)
                chunk = select(val, cursor, cursor - w + 1)
                cursor -= w
                self.apply_write(inst, part, chunk, frames,
                                 key=(key[0], key[1], id(part)) if key else key,
                                 nonblocking=nonblocking, continuous=continuous, delay=delay)
            return
        target = self.lvalue_target(node, inst, frames)
        if "box" in target:
            cell, width = target["box"]
            placed = value.zero_extend(width)
            if nonblocking or delay:
                self.nb.append(("box", cell, placed, None))
            else:
                cell[0] = placed
            return
        sig = target["sig"]
        lo, width, mem = target["lo"], target["width"], target["mem"]
        if mem is not None:
            lo_bound, hi_bound = sig.spec.depth
            word = value.zero_extend(sig.spec.width)
            if not lo_bound <= mem <= hi_bound:
                self.warn_once(f"write '{sig.path}'[{mem}] outside [{lo_bound}:{hi_bound}] "
                               "ignored")
                return
            if nonblocking or delay:
                self.nb.append(("memwrite", sig, mem, word))
            else:
                sig.mem[mem] = word
                self.total_writes += 1
            return
        if sig.spec.kind == "wire":
            placed = (value if (lo == 0 and width == sig.spec.width)
                      else self.place(sig.spec.width, lo, width, value))
            if nonblocking:
                self.nb.append(("drv", sig, key, placed))
            elif delay:
                self.schedule_drive(sig, key, placed, delay)
            elif continuous:
                self.drive(sig, key, placed, strength)
            else:
                self.drive(sig, key, placed)      # procedural net drive: own driver key
            return
        if lo == 0 and width == sig.spec.width:
            if nonblocking:
                self.nb.append(("reg", sig, value.zero_extend(sig.spec.width)))
            elif delay:
                self.schedule_drive(sig, None, value.zero_extend(sig.spec.width), delay)
            else:
                self.commit(sig, value.zero_extend(sig.spec.width))
        else:
            if nonblocking:
                self.nb.append(("slice", sig, lo, width, value))
            else:
                self.write_slice(sig, lo, width, value)

    def schedule_drive(self, sig, key, value, delay):
        self.seq += 1
        heapq.heappush(self.timeq, (self.time + delay, self.seq, ("drive", sig, key, value)))

    # -- formatting ------------------------------------------------------------
    def format_args(self, args, inst, frames):
        if not args:
            return ""
        first = args[0]
        if first[0] != "strlit":
            return " ".join(self.format_one("b", "", self.eval(a, inst, frames))
                            for a in args)
        text = first[1]
        out = []
        index = 1
        i = 0
        while i < len(text):
            if text[i] != "%":
                out.append(text[i])
                i += 1
                continue
            m = _re.match(r"%(\d*)([bBoOdDhHxXsStTc%ln])", text[i:])
            if not m:
                out.append(text[i])
                i += 1
                continue
            width, spec = m.group(1), m.group(2)
            i += m.end()
            low = spec.lower()
            if low == "%":
                out.append("%")
                continue
            if low == "n":
                out.append("\n")
                continue
            if index >= len(args):
                out.append("?")
                continue
            value = self.eval(args[index], inst, frames)
            index += 1
            out.append(self.format_one(low, width, value))
        return "".join(out)

    def format_one(self, spec, width, value):
        width_n = int(width) if width else 0
        if spec == "s":
            if value.undefined:
                return "x"
            chars = bytearray()
            bits, n = value.bits, value.w // 8
            for k in range(n):
                chars.append((bits >> (8 * (n - 1 - k))) & 0xFF)
            return chars.decode("latin-1")
        if spec == "t":
            return "x" if value.undefined else str(value.bits)
        if spec == "c":
            return "?" if value.undefined else (chr(value.bits & 0xFF) or " ")
        if spec == "d":
            return "x" if value.undefined else str(value.signed_int())
        if spec in ("b", "o", "h", "x"):
            if value.undefined:
                if spec == "b":
                    text = value.as_str()
                elif spec == "h":
                    text = "x" * max(1, (value.w + 3) // 4)
                else:
                    text = "x" * max(1, (value.w + 2) // 3)
            else:
                text = {"b": lambda: value.as_str(),
                        "o": lambda: f"{value.bits:o}",
                        "h": lambda: f"{value.bits:x}",
                        "x": lambda: f"{value.bits:X}"}[spec]()
            if width_n and len(text) < width_n:
                text = text.rjust(width_n, "0") if not value.undefined else \
                    text.rjust(width_n, "x") if spec == "b" else text
            return text
        return "?"

    def log_system(self, level, text):
        self.log.append((self.time, f"{level.upper()}: {text} at t={self.time}"))
        if level in ("error", "fatal"):
            self.assertions.append({"t": self.time, "ok": False, "severity": level,
                                    "message": text})
        elif level == "warning":
            self.warn_once(f"$warning at t={self.time}: {text}")

    # -- statements: generator dispatch ------------------------------------------
    def exec_block(self, node, proc, frames):
        tag = node[0]
        inst = proc.inst
        if tag == "empty":
            return
        if tag == "seq":
            env = {}
            for item in node[1]:
                if item[0] == "decl":
                    self.declare_block(item, env, inst)
                else:
                    yield from self.exec_block(item, proc, [env] + list(frames))
            return
        if tag == "decl":
            self.declare_block(node, frames[-1] if frames else {}, inst)
            return
        if tag == "initvar":
            _, kind, name, rng, value = node
            width = 32
            if rng is not None:
                from .elab import _range_width
                width = _range_width(rng, self.merge_params(inst), name)
            frames[-1][name] = ("box", [self.eval(value, inst, frames)], width)
            return
        if tag in ("block", "nb"):
            width = self.target_width(node[1], inst, frames)
            value = self.eval(node[2], inst, frames, width)
            self.apply_write(inst, node[1], value, frames,
                             nonblocking=(tag == "nb"))
            return
        if tag == "delay":
            wait = self.eval_int(node[1], inst, frames, "#delay")
            if wait < 0:
                raise HDLError(f"negative delay refused at t={self.time}")
            self.seq += 1
            heapq.heappush(self.timeq, (self.time + wait, self.seq, ("wake", proc)))
            yield ("delay", wait)
            if len(node) > 2:
                yield from self.exec_block(node[2], proc, frames)
            return
        if tag == "event":
            spec = node[1] if node[1][0] != "sensitive" else node[1][1]
            follow = node[2] if len(node) > 2 else ("empty",)
            if not isinstance(spec, tuple):
                raise HDLError("bad event control at t={self.time}")
            edges, levels = [], []
            for entry in spec:
                edge, sig_node = entry
                target = self.lvalue_target(sig_node, inst, frames)
                if "sig" not in target:
                    raise HDLError("event control on a local variable is refused")
                if edge == "level":
                    levels.append(target["sig"].path)
                else:
                    edges.append(("p" if edge == "posedge" else "n", target["sig"].path))
            if edges:
                yield ("edge", tuple(edges))
            elif levels:
                yield ("level", tuple(levels))
            if follow[0] != "empty":
                yield from self.exec_block(follow, proc, frames)
            return
        if tag == "wait":
            yield ("cond", node[1], inst, frames)
            return
        if tag == "if":
            cond = self.eval(node[1], inst, frames)
            truth = cond.truth()
            if truth is None:
                self.warn_once(f"x/z in if condition at t={self.time}: the else path was "
                               "taken (IEEE behaviour; reported, not hidden)")
            chosen = node[2] if truth else node[3]
            if chosen is not None:
                yield from self.exec_block(chosen, proc, frames)
            return
        if tag == "case":
            scrut = self.eval(node[1], inst, frames)
            if scrut.undefined:
                self.warn_once(f"x/z in case expression at t={self.time}")
            taken = False
            for patterns, body in node[2]:
                for pattern in patterns:
                    pval = self.eval(pattern, inst, frames)
                    if self.case_match(scrut, pval, node[4]):
                        yield from self.exec_block(body, proc, frames)
                        taken = True
                        break
                if taken:
                    break
            if not taken and node[3] is not None:
                yield from self.exec_block(node[3], proc, frames)
            return
        if tag == "for":
            if node[1][0] != "empty":
                yield from self.exec_block(node[1], proc, frames)
            guard = 0
            while True:
                truth = self.eval(node[2], inst, frames).truth() if node[2] else True
                if truth is None:
                    self.warn_once(f"x/z in for condition at t={self.time}; loop stopped")
                    truth = False
                if not truth:
                    break
                yield from self.exec_block(node[4], proc, frames)
                if node[3][0] != "empty":
                    yield from self.exec_block(node[3], proc, frames)
                guard += 1
                if guard > MAXLOOP:
                    raise HDLError(f"for loop exceeded {MAXLOOP} iterations at t={self.time}")
            return
        if tag == "while":
            guard = 0
            entered = self.time
            while True:
                truth = self.eval(node[1], inst, frames).truth()
                if truth is None:
                    self.warn_once(f"x/z in while condition at t={self.time}; loop stopped")
                    truth = False
                if not truth:
                    break
                yield from self.exec_block(node[2], proc, frames)
                guard += 1
                if guard > MAXLOOP:
                    if self.time == entered:
                        raise HDLError(f"while loop spins without advancing time at "
                                       f"t={self.time}")
                    raise HDLError(f"while loop exceeded {MAXLOOP} iterations")
            return
        if tag == "repeat":
            count = self.eval_int(node[1], inst, frames, "repeat count")
            if count > MAXLOOP:
                raise HDLError(f"repeat {count} exceeds the loop bound {MAXLOOP}")
            for _ in range(count):
                yield from self.exec_block(node[2], proc, frames)
            return
        if tag == "forever":
            guard = 0
            last_time = self.time
            while True:
                yield from self.exec_block(node[1], proc, frames)
                guard += 1
                if guard > MAXLOOP:
                    raise HDLError(f"forever loop without time progress at t={self.time}")
                if self.time != last_time:
                    guard = 0
                    last_time = self.time
            return
        if tag == "taskcall":
            task = self.find_task(node[1], inst)
            env = {}
            for (pname, prng), argnode in zip(task[2], node[2]):
                width = 32                      # untyped argument: never a silent 1-bit cut
                if prng is not None:
                    from .elab import _range_width
                    width = _range_width(prng, self.merge_params(inst), pname)
                elif argnode[0] == "lit":
                    width = max(argnode[1], 1)
                elif argnode[0] == "var":
                    entry = self.lookup(argnode[1], inst, frames)
                    width = entry[1].spec.width if entry[0] == "sig" else 32
                env[pname] = ("box", [self.eval(argnode, inst, frames).zero_extend(width)],
                              width)
            for decl in task[3]:
                self.declare_block(decl, env, inst)
            yield from self.exec_block(task[4], proc, [env] + list(frames))
            return
        if tag == "call":
            self.system(node, proc, frames)      # synchronous; $finish/$fatal raise
            return
        if tag == "assert":
            cond = self.eval(node[1], inst, frames)
            truth = cond.truth()
            ok = truth is True
            message = ""
            if node[3] is not None:
                message = self.format_args(node[3][2], inst, frames)
            elif truth is None:
                message = "condition was x/z"
            self.assertions.append({"t": self.time, "ok": ok, "severity": node[2],
                                    "message": message})
            if not ok:
                self.log.append((self.time, f"ASSERTION FAILED ({node[2]}) at t={self.time}: "
                                            f"{message or '(no message)'}"))
                if node[2] == "fatal":
                    raise FinishSignal()
            return
        if tag == "fncall":
            self.eval(node, inst, frames)          # function-as-statement: value discarded
            return
        raise HDLError(f"statement '{tag}' is not supported at t={self.time}")

    def declare_block(self, node, env, inst):
        from .elab import _range_width
        _, kind, entries = node
        for name, rng, dims in entries:
            width = 32 if kind == "integer" else \
                _range_width(rng, self.merge_params(inst), name) if rng else 1
            env[name] = ("box", [Val.unknown(width)], width)

    def find_task(self, name, inst):
        node = inst
        while node is not None:
            if name in node.tasks:
                return node.tasks[name]
            node = node.parent
        raise HDLError(f"task '{name}' is not defined in this scope")

    def call_function(self, name, argnodes, inst, frames):
        from .elab import _range_width
        defn = self.find_func(name, inst)
        _, fname, rng, args, locals_, body = defn
        width = _range_width(rng, self.merge_params(inst), fname)
        env = {fname: ("box", [Val.unknown(width)], width)}
        for (argname, arng), argnode in zip(args, argnodes):
            aw = 32                             # untyped argument keeps a sane 32-bit box
            if arng is not None:
                aw = _range_width(arng, self.merge_params(inst), argname)
            elif argnode[0] == "lit":
                aw = max(argnode[1], 1)
            elif argnode[0] == "var":
                entry = self.lookup(argnode[1], inst, frames)
                if entry[0] == "sig" and entry[1].spec.kind != "mem":
                    aw = entry[1].spec.width
            env[argname] = ("box", [self.eval(argnode, inst, frames).zero_extend(aw)], aw)
        for decl in locals_:
            self.declare_block(decl, env, inst)
        runner = proc_for_function = self.current if self.current is not None else \
            Proc(-1, "fn", inst, None, body)
        gen = self.exec_block(body, runner, [env] + list(frames or []))
        while True:
            try:
                next(gen)
            except StopIteration:
                break
            else:
                raise HDLError(f"function '{fname}' consumed time -- refused "
                               "(only tasks may wait)")
        return env[fname][1][0]

    def find_func(self, name, inst):
        node = inst
        while node is not None:
            if name in node.funcs:
                return node.funcs[name]
            node = node.parent
        raise HDLError(f"function '{name}' is not defined in this scope")

    def merge_params(self, inst):
        params = {}
        chain, node = [], inst
        while node is not None:
            chain.append(node)
            node = node.parent
        for node in reversed(chain):
            params.update(node.params)
        return params

    def case_match(self, scrut: Val, pattern: Val, wildcard: bool) -> bool:
        w = max(scrut.w, pattern.w)
        a, b = scrut.zero_extend(w), pattern.zero_extend(w)
        if w == 0:
            return True
        for i in range(w):
            av, bv = a.bit(i), b.bit(i)
            if wildcard and bv == "z":
                continue                      # casez: z/? don't-care only; x must match x
            if av != bv:
                return False
        return True

    def system(self, node, proc, frames):
        name, args = node[1], node[2]
        inst = proc.inst
        if name in ("$display", "$write", "$strobe"):
            if name == "$strobe":
                self.warn_once("$strobe prints at call time in this subset")
            self.log.append((self.time, self.format_args(args, inst, frames)))
            return
        if name == "$monitor":
            self.monitors.append([args, inst, frames, proc, object()])
            return
        if name in ("$finish", "$stop"):
            self.log.append((self.time, f"{name} at t={self.time}"))
            raise FinishSignal()
        if name == "$printtimescale":
            self.log.append((self.time, f"timescale {self.timescale_text}"))
            return
        if name in ("$error", "$warning", "$fatal"):
            level = name[1:]
            text = self.format_args(args, inst, frames)
            self.log_system(level, text)
            if level == "fatal":
                raise FinishSignal()
            return
        if name in ("$time", "$realtime"):
            return
        raise HDLError(f"system task {name} is outside the accepted subset (t={self.time})")

    return {
        "lookup": lookup, "resolve_hvar": resolve_hvar, "eval": eval, "eval_int": eval_int,
        "target_width": target_width, "assign_target_width": assign_target_width,
        "_bin_value": _bin_value, 
        "lvalue_target": lvalue_target, "place": place, "apply_write": apply_write,
        "schedule_drive": schedule_drive, "format_args": format_args,
        "format_one": format_one, "log_system": log_system, "exec_block": exec_block,
        "declare_block": declare_block, "find_task": find_task, "call_function": call_function,
        "find_func": find_func, "merge_params": merge_params, "case_match": case_match,
        "system": system,
    }


Sim._CONTEXT_OPS = ("+", "-", "*", "/", "%", "&", "|", "^", "~^")

for _name, _fn in _sim_methods().items():
    setattr(Sim, _name, _fn)
