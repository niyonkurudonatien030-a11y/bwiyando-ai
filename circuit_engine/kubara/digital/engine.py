"""kubara.digital.engine -- the event-driven digital simulator.

How a digital simulator actually works
--------------------------------------
Nothing in a gate network changes continuously: a node holds a value until some event
changes it.  So the engine keeps a **time-ordered event queue** and advances directly from
one event instant to the next -- it never integrates, and the step size is therefore not a
source of numerical error at all.  That is the fundamental difference from the analog
solver, and the reason analog and digital need separate engines before they can be bridged.

Three levels of "now"
---------------------
Same-instant changes must be sequenced, so time is not the only ordering key:

* **time** -- simulation seconds; events pop in increasing order;
* **delta cycle** -- zero-delay propagation *within* one instant, run to a fixed point.
  A combinational path with 40 gates settles in 40 delta cycles at the same timestamp;
* **iteration** -- one delta step.

A zero-delay combinational loop therefore never converges, and the engine detects that
(``max_delta``) and raises, instead of hanging -- which is exactly the bug class that
silent-hang behaviour hides in a real design.

What this is *not*
------------------
Not a Verilog simulator.  There is no HDL parser yet; this is the kernel a hardware
behaviour simulator is built on: four-state values, inertial/transport propagation,
scheduled updates, clocking, and memory elements.  The HDL layer becomes part of the
milestone that follows, and the roadmap says so rather than pretending.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field

from ..core.errors import KubaraError
from .gates import evaluate
from .sequential import REGISTERS, memory_model
from .signal import Delay, Logic, resolve_wire

Z, X, ONE, ZERO = Logic.Z, Logic.X, Logic.ONE, Logic.ZERO

__all__ = ["DigitalCircuit", "DigitalRun", "Net", "Instance", "Waveform"]


class DigitalError(KubaraError):
    stage = "digital"


@dataclass
class Net:
    name: str
    value: Logic = Z
    drivers: list = field(default_factory=list)
    fans: list = field(default_factory=list)
    strength: str = "drive"

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"Net({self.name}={str(self.value)})"


@dataclass
class Instance:
    name: str
    kind: str
    inputs: list[str]
    outputs: list[str]
    delay: Delay = field(default_factory=Delay)
    state: dict = field(default_factory=dict)
    select: str | None = None


@dataclass
class Waveform:
    """Time/value transitions for one net -- the digital equivalent of a trace."""

    name: str
    times: list[float] = field(default_factory=list)
    values: list[Logic] = field(default_factory=list)

    def value_at(self, t: float) -> Logic:
        if not self.times or t < self.times[0]:
            return self.values[0] if self.values else Z
        latest = self.values[0]
        for stamp, value in zip(self.times, self.values):
            if stamp > t:
                break
            latest = value
        return latest

    def to_bits(self, samples: list[float]) -> str:
        return "".join(str(self.value_at(t)) for t in samples)

    def edges(self, *, to: Logic | None = None, frm: Logic | None = None) -> list[float]:
        out = []
        for index in range(1, len(self.times)):
            a, b = self.values[index - 1], self.values[index]
            if (frm is None or a is frm) and (to is None or b is to):
                out.append(self.times[index])
        return out

    def period_estimate(self) -> float | None:
        """Average spacing of rising edges; ``None`` if fewer than two edges."""
        rises = self.edges(frm=ZERO, to=ONE)
        if len(rises) < 2:
            return None
        return (rises[-1] - rises[0]) / (len(rises) - 1)


@dataclass
class DigitalRun:
    duration: float
    events: int
    delta_cycles: int
    max_delta_at_once: int
    waveforms: dict[str, Waveform]
    final: dict[str, Logic]
    clock_edges: int = 0

    def trace(self, net: str) -> Waveform:
        return self.waveforms[net]

    def value(self, net: str, t: float) -> Logic:
        return self.waveforms[net].value_at(t)

    def table(self, nets: list[str], samples: list[float]) -> list[list[str]]:
        return [[str(self.waveforms[name].value_at(t)) for name in nets] for t in samples]

    def to_json(self) -> dict:
        return {"duration": self.duration, "events": self.events,
                "delta_cycles": self.delta_cycles, "clock_edges": self.clock_edges,
                "final": {k: str(v) for k, v in self.final.items()},
                "waveforms": {k: {"times": w.times, "values": [str(v) for v in w.values]}
                              for k, w in self.waveforms.items()}}


class DigitalCircuit:
    """A structural netlist of gates, registers and memories plus the scheduler."""

    def __init__(self, name: str = "digital"):
        self.name = name
        self.nets: dict[str, Net] = {}
        self.instances: list[Instance] = []
        self.by_output: dict[str, list[Instance]] = {}
        self.inputs: list[str] = []
        self.clock_specs: list[dict] = []
        self.t_span: list[float] = []
        self.max_delta = 50_000

    # ------------------------------------------------------------------ build
    def net(self, name: str) -> Net:
        if name not in self.nets:
            self.nets[name] = Net(name)
        return self.nets[name]

    def input(self, *names: str, value: Logic = Z) -> list[str]:
        for name in names:
            node = self.net(name)
            node.drivers.append(("primary", value))
            node.value = value
            if name not in self.inputs:
                self.inputs.append(name)
        return list(names)

    def const(self, name: str, value: Logic) -> str:
        node = self.net(name)
        node.drivers.append(("const", value))
        node.value = value
        return name

    def output(self, *names: str) -> list[str]:
        for name in names:
            self.net(name)
        return list(names)

    def gate(self, kind: str, name: str, inputs: list[str], output: str,
             *, delay: float | tuple[float, float] | Delay = 0.0,
             select: str | None = None) -> Instance:
        kind = kind.upper()
        inst = Instance(name=name, kind=kind, inputs=list(inputs), outputs=[output],
                        delay=_as_delay(delay), select=select)
        return self._add(inst)

    def register(self, kind: str, name: str, ports: dict[str, str],
                 *, delay: float | Delay = 0.0, params: dict | None = None) -> Instance:
        """Sequential element.  ``ports`` maps the element's pin names to net names."""
        if kind not in REGISTERS:
            raise DigitalError(f"unknown sequential element '{kind}' "
                               f"(have: {', '.join(sorted(REGISTERS))})")
        spec = REGISTERS[kind]
        missing = [pin for pin in spec["inputs"] + spec["clocks"] if pin not in ports]
        if missing:
            raise DigitalError(f"{name} ({kind}): missing ports {missing}")
        unknown = [pin for pin in ports
                   if pin not in spec["inputs"] + spec.get("optional", []) + spec["clocks"]
                   + spec["outputs"]]
        if not any(pin in ports for pin in spec["outputs"]):
            raise DigitalError(f"{name} ({kind}): no output port connected")
        if unknown:
            raise DigitalError(f"{name} ({kind}): unknown port(s) {unknown}; "
                               f"this element has {', '.join(spec['inputs'] + spec.get('optional', []) + spec['clocks'] + spec['outputs'])}")
        # The scheduler is event driven: an element only re-evaluates when a net it is
        # *sensitive* to changes, so the clock nets must be in the input list even though the
        # data pins are what the element samples.  Leaving them out is how a flip-flop ends up
        # silently ignoring its clock.
        sensitive = spec["inputs"] + spec["clocks"] + [p for p in spec.get("optional", [])
                                                        if p in ports]
        inst = Instance(name=name, kind=kind, inputs=[ports[p] for p in sensitive],
                        outputs=[ports[p] for p in spec["outputs"] if p in ports],
                        delay=_as_delay(delay),
                        state={"ports": ports, "params": params or {},
                               "data": [ports[p] for p in spec["inputs"]],
                               "clocks": [ports[p] for p in spec["clocks"]]})
        return self._add(inst)

    def ram(self, name: str, *, address: str, data_in: str, write_enable: str,
            clock: str, data_out: str, depth: int = 256, width: int = 8,
            asynchronous: bool = False) -> Instance:
        storage = memory_model(depth=depth, width=width)
        ports = {"A": address, "D": data_in, "WE": write_enable, "CLK": clock, "Q": data_out}
        inst = Instance(name=name, kind="ram",
                        inputs=[address, data_in, write_enable] + ([] if asynchronous else [clock]),
                        outputs=[data_out], delay=Delay(),
                        state={"ports": ports, "params": {"depth": depth, "width": width,
                                                          "asynchronous": asynchronous},
                               "data": [address, data_in, write_enable],
                               "clocks": [] if asynchronous else [clock], "memory": storage})
        return self._add(inst)

    def _add(self, inst: Instance) -> Instance:
        for net_name in inst.inputs + inst.outputs + ([inst.select] if inst.select else []):
            self.net(net_name)
        self.instances.append(inst)
        for net_name in inst.outputs:
            self.by_output.setdefault(net_name, []).append(inst)
        for net_name in inst.inputs + ([inst.select] if inst.select else []):
            self.net(net_name).fans.append(inst)
        return inst

    def initialise(self, net: str, value: Logic) -> str:
        """Force a net's value at t=0 (simulation setup, not hardware behaviour).

        A flip-flop with no reset legitimately stays ``X`` forever in a four-state
        simulator.  Tests and reference designs use this to state the initial condition
        explicitly rather than pretending an unknown is a zero.
        """
        node = self.net(net)
        node.drivers.append(("initial", value))
        node.value = value
        return net

    def drive(self, net: str, schedule: list[tuple[float, str]]) -> str:
        """Force a net to given values at given times -- a testbench stimulus source.

        Without this the engine can only react to clocks, and every sequential test would have
        to be written as a clocked circuit.  Values are ``"0"``, ``"1"``, ``"z"`` or ``"x"``.
        """
        node = self.net(net)
        points = sorted(((float(t), Logic.parse(v)) for t, v in schedule))
        if not points:
            raise DigitalError(f"drive('{net}') needs at least one (time, value) point")
        node.drivers.append(("stimulus", points))
        if points[0][0] <= 0.0:
            node.value = points[0][1]
        return net

    def drive(self, net: str, schedule: list) -> str:
        """Force a net at given times: ``circuit.drive("a", [(15e-9, "1"), (30e-9, "0")])``.

        Testbenches need arbitrary stimulus, not just clocks.  Values use the same four-state
        grammar as everything else (0, 1, z, x).
        """
        node = self.net(net)
        points = sorted(((float(when), Logic.parse(str(kind))) for when, kind in schedule))
        if not points:
            raise DigitalError(f"drive('{net}') needs at least one (time, value) pair")
        node.drivers.append(("stimulus", points))
        if points[0][0] <= 0.0:
            node.value = points[0][1]
        return net

    def clock(self, net: str, *, frequency: float, duty: float = 0.5,
              t0: float = 0.0, t1: float | None = None, cycles: int | None = None) -> str:
        """Schedule a square-clock source.  Edges are generated lazily by the scheduler."""
        if frequency <= 0:
            raise DigitalError("clock frequency must be positive")
        node = self.net(net)
        node.drivers.append(("clock", None))
        if node.value is Logic.Z:
            # A clock source starts low.  Leaving it Z would mean the very first edge is
            # Z -> 1, which is not a 0 -> 1 transition, so an edge-triggered register would
            # legitimately miss the first clock -- correct simulator behaviour, surprising
            # testbench behaviour.
            node.value = Logic.ZERO
        self.clock_specs.append({"net": net, "frequency": frequency, "duty": duty,
                                 "t0": t0, "t1": t1, "cycles": cycles})
        return net

    # ------------------------------------------------------------------ analysis
    def combinational_depth(self) -> int:
        """Longest zero/positive-delay path, used to sanity-check the schedule."""
        order, cycle = self._topological()
        if cycle:
            raise DigitalError(
                f"combinational loop through: {cycle} -- a gate network must be acyclic "
                "unless the feedback passes through a clocked element")
        depth: dict[str, int] = {}
        for net_name in order:
            depth[net_name] = 0
        for inst in self.instances:
            if inst.kind in REGISTERS or inst.kind.startswith("ram"):
                continue
            local = max((depth.get(name, 0) for name in inst.inputs), default=0) + 1
            for out in inst.outputs:
                depth[out] = max(depth.get(out, 0), local)
        return max(depth.values(), default=0)

    def _topological(self):
        """Kahn's algorithm over the net -> instance -> net dependency graph.

        Clocked elements cut the graph, and so does any gate with a **non-zero delay**: a
        feedback path that takes real time (a latch, a ring oscillator) is what every digital
        simulator must accept, because propagation resolves it.  A feedback path made only of
        ideal zero-delay gates has no resolution rule at all -- the value on the net would have
        to be its own cause -- so that is the case reported as a combinational loop.
        """
        indegree: dict[str, int] = {name: 0 for name in self.nets}
        graph: dict[str, list[str]] = {name: [] for name in self.nets}
        cut: set[str] = set()
        for inst in self.instances:
            clocked = inst.kind in REGISTERS or inst.kind.startswith("ram")
            delayed = any(getattr(inst.delay, name, 0.0) > 0.0 for name in ("rise", "fall", "disable"))
            if clocked or delayed:
                cut |= set(inst.outputs)
                continue
            for out in inst.outputs:
                for inp in inst.inputs + ([inst.select] if inst.select else []):
                    graph[inp].append(out)
                    indegree[out] = indegree.get(out, 0) + 1
        queue = [name for name, deg in indegree.items() if deg == 0]
        order: list[str] = []
        while queue:
            node = queue.pop(0)
            order.append(node)
            for nxt in graph[node]:
                indegree[nxt] -= 1
                if indegree[nxt] == 0:
                    queue.append(nxt)
        stuck = sorted(name for name in set(self.nets) - set(order) if name not in cut)
        if stuck:
            return order, ", ".join(stuck[:6])
        return order, ""


    def undriven_outputs(self) -> list[str]:
        return [name for name, node in self.nets.items()
                if not node.drivers and name not in self.by_output]

    def contentions(self) -> list[str]:
        """Nets driven by more than one instance output (multi-driver, i.e. X in silicon)."""
        return [name for name, drivers in self.by_output.items() if len(drivers) > 1]

    # ------------------------------------------------------------------ simulation
    def simulate(self, until: float, *, sample_interval: float | None = None,
                 record: list[str] | None = None) -> DigitalRun:
        """Run to ``until`` seconds and return the recorded waveforms."""
        loop = self._topological()[1]
        if loop:
            raise DigitalError(f"combinational loop detected through nets: {loop}")
        engine = _Scheduler(self, until)
        return engine.run(sample_interval=sample_interval, record=record)


def _as_delay(delay) -> Delay:
    if isinstance(delay, Delay):
        return delay
    if isinstance(delay, (int, float)):
        return Delay(delay, delay)
    if isinstance(delay, tuple) and len(delay) == 2:
        return Delay(delay[0], delay[1])
    raise DigitalError(f"cannot interpret delay {delay!r}")


# --------------------------------------------------------------------------
# scheduler
# --------------------------------------------------------------------------
class _Scheduler:
    def __init__(self, circuit: DigitalCircuit, until: float):
        self.circuit = circuit
        self.until = until
        self.heap: list[tuple[float, int, str, Logic]] = []
        self.sequence = 0
        self.now = 0.0
        self.events = 0
        self.delta_cycles = 0
        self.max_delta_at_once = 0
        self.clock_edges = 0
        self.wave: dict[str, list[tuple[float, Logic]]] = {
            name: [(0.0, node.value)] for name, node in circuit.nets.items()}
        self.pending_delta: list[tuple[str, Logic]] = []
        self.scheduled: dict[str, Logic] = {}

    # ---- the small surface the sequential elements are allowed to use ------
    @property
    def nets(self) -> dict[str, Net]:
        return self.circuit.nets

    def net_value(self, name: str) -> Logic:
        node = self.circuit.nets.get(name)
        return node.value if node else Z

    def push_output(self, inst: Instance, net: str, value: Logic) -> None:
        """An instance drives a net: scheduled by its own rise/fall/disable delay."""
        present = self.net_value(net)
        self.push(net, value, inst.delay.for_transition(present, value))

    def schedule(self, net: str, value: Logic, after: float) -> None:
        # heappush, never append: a bare append leaves the list out of heap order and events are
        # then popped at the wrong simulation time -- which produces plausible-looking but
        # time-scrambled waveforms, the most dangerous kind of digital-simulator bug.
        heapq.heappush(self.heap, (self.now + max(0.0, after), self.sequence, net, value))
        self.sequence += 1

    def push(self, net: str, value: Logic, after: float) -> None:
        if after <= 0.0:
            self.pending_delta.append((net, value))
        else:
            self.schedule(net, value, after)

    def apply(self, net: str, value: Logic) -> bool:
        node = self.circuit.net(net)
        if node.value is value:
            return False
        node.value = value
        self.wave[net].append((self.now, value))
        self.events += 1
        for inst in list(self.circuit.net(net).fans):
            self._trigger(inst)
        for inst in self.circuit.by_output.get(net, []):
            pass
        return True

    def _trigger(self, inst: Instance) -> None:
        if inst.kind in REGISTERS or inst.kind.startswith("ram"):
            from .sequential import step as sequential_step
            sequential_step(self, inst)
            return
        values = [self.circuit.net(name).value for name in inst.inputs]
        select = self.circuit.net(inst.select).value if inst.select else None
        try:
            result = evaluate(inst.kind, values, select)
        except KeyError as exc:                     # pragma: no cover - unknown gate name
            raise DigitalError(str(exc)) from exc
        delay = inst.delay.for_transition(self.circuit.net(inst.outputs[0]).value, result)
        self.push(inst.outputs[0], result, delay)

    def run(self, *, sample_interval: float | None, record: list[str] | None) -> DigitalRun:
        circuit = self.circuit
        # Sequential elements learn their terminal values at t=0 first, then every gate is
        # evaluated, so a register sees its first real transition as an edge instead of as the
        # moment it discovered the clock.
        for inst in circuit.instances:
            if inst.kind in REGISTERS or inst.kind.startswith("ram"):
                from .sequential import seed_state
                seed_state(self, inst)
        for inst in circuit.instances:
            self._trigger(inst)
        for node in circuit.nets.values():
            self._plan_stimulus(node)
        for spec in circuit.clock_specs:
            self._plan_clock(spec)
        for node in circuit.nets.values():
            self._plan_stimulus(node)
        self._delta_settle()
        while self.heap:
            stamp, _, net, value = heapq.heappop(self.heap)
            if stamp > self.until:
                break
            self.now = stamp
            self.pending_delta = [(net, value)]
            local = 0
            while self.pending_delta:
                batch, self.pending_delta = self.pending_delta, []
                for target, next_value in batch:
                    self.apply(target, next_value)
                local += 1
                self.delta_cycles += 1
                if local > self.circuit.max_delta:
                    raise DigitalError(
                        f"{local} delta cycles at t={stamp:.6e} s without settling: an "
                        "unbounded zero-delay loop or an oscillating network")
            self.max_delta_at_once = max(self.max_delta_at_once, local)
        times = sorted({t for stamp in self.wave.values() for t, _ in stamp})
        if sample_interval:
            grid = [i * sample_interval for i in range(int(self.until / sample_interval) + 1)]
            times = sorted(set(times) | set(grid))
        # Guarantee monotonic time per net.  Two events can be recorded with identical
        # timestamps in whatever order the delta loop reached them (a clock edge and the register
        # output it triggers), and an unsorted transcript makes a reader pick the stale value --
        # which shows up as a divider that "never toggles" even though the waveform is correct.
        waveforms = {}
        for name, transcript in sorted(self.wave.items()):
            transcript.sort(key=lambda pair: (pair[0], 0))
            waveform = Waveform(name)
            for stamp, value in transcript:
                if waveform.values and waveform.values[-1] is value:
                    continue
                waveform.times.append(stamp)
                waveform.values.append(value)
            if not waveform.times:
                waveform.times = [0.0]
                waveform.values = [Z]
            waveforms[name] = waveform
        return DigitalRun(duration=self.until, events=self.events,
                          delta_cycles=self.delta_cycles,
                          max_delta_at_once=self.max_delta_at_once,
                          waveforms=waveforms,
                          final={name: node.value for name, node in circuit.nets.items()},
                          clock_edges=self.clock_edges)

    def _plan_stimulus(self, node: Net) -> None:
        for kind, payload in node.drivers:
            if kind != "stimulus":
                continue
            for time, value in payload:
                if self.now < time <= self.until:
                    heapq.heappush(self.heap, (time, self.sequence, node.name, value))
                    self.sequence += 1

    def _plan_stimulus(self, node: Net) -> None:
        for kind, payload in node.drivers:
            if kind != "stimulus":
                continue
            for when, value in payload:
                if self.now < when <= self.until:
                    heapq.heappush(self.heap, (when, self.sequence, node.name, value))
                    self.sequence += 1

    def _plan_clock(self, spec: dict) -> None:
        period = 1.0 / spec["frequency"]
        high = period * spec["duty"]
        t0 = spec["t0"]
        t1 = spec["t1"] if spec["t1"] is not None else self.until
        edge = 0
        while True:
            rise = t0 + edge * period
            fall = rise + high
            if rise > t1:
                break
            heapq.heappush(self.heap, (rise, self.sequence, spec["net"], ONE))
            self.sequence += 1
            if fall <= t1:
                heapq.heappush(self.heap, (fall, self.sequence, spec["net"], ZERO))
                self.sequence += 1
            edge += 1
            if spec.get("cycles") and edge >= spec["cycles"]:
                break
        self.clock_edges_spec = getattr(self, "clock_edges_spec", 0) + edge

    def _delta_settle(self) -> None:
        local = 0
        while self.pending_delta:
            batch, self.pending_delta = self.pending_delta, []
            for net, value in batch:
                self.apply(net, value)
            local += 1
            self.delta_cycles += 1
            if local > self.circuit.max_delta:
                raise DigitalError("combinational network did not settle at t=0")
        self.max_delta_at_once = max(self.max_delta_at_once, local)
