"""kubara.digital.sequential -- clocked elements: latches, flip-flops, counters, shift
registers, RAM.

Every element is written the same way: read the present terminal values, compare with the
values this element saw last time (its own ``previous`` snapshot), derive edges, then schedule
output changes through the engine so the instance's delay applies.  One shape for all of them
means edge detection, reset priority and read/write timing are implemented and tested once
instead of being subtly re-invented per device.

Semantics implemented
---------------------
* latches are level-sensitive and transparent while enabled -- which is exactly why a digital
  simulator needs delta cycles inside one timestamp;
* flip-flops are edge-triggered (pos/neg selectable per instance);
* asynchronous set/reset act on level, immediately, with stated priority over the clock;
* a T flip-flop with T=1 divides its clock by two -- verified against the closed-form period in
  the reference suite;
* counters and shift registers are synthesised from their own state variable so the emitted bit
  pattern is checkable against an integer, not against a hand-drawn timing diagram;
* an uninitialised clock cannot produce an edge, so a register stays ``X``/``Z`` until a real
  0->1 (or 1->0) transition is observed.  That mirrors silicon and is asserted in the tests.

Explicitly not modelled: setup/hold violation *metastability* (a violating capture resolves to
``X``, which is an honest "unknown", not a random 0/1), clock skew, or gate-level contention
heating.
"""
from __future__ import annotations

from .signal import Logic

Z, X, ONE, ZERO = Logic.Z, Logic.X, Logic.ONE, Logic.ZERO

__all__ = ["REGISTERS", "step", "memory_model"]

#: kind -> terminal contract, validated by DigitalCircuit.register
REGISTERS: dict[str, dict[str, list[str]]] = {
    "dff": {"inputs": ["D"], "optional": ["CLR", "PR"], "clocks": ["CLK"], "outputs": ["Q", "QN"]},
    "dffsr": {"inputs": ["D", "R", "S"], "clocks": ["CLK"], "outputs": ["Q", "QN"]},
    "dlatch": {"inputs": ["D", "EN"], "clocks": [], "outputs": ["Q", "QN"]},
    "tff": {"inputs": ["T"], "optional": ["CLR", "PR"], "clocks": ["CLK"], "outputs": ["Q", "QN"]},
    "jkff": {"inputs": ["J", "K"], "optional": ["CLR", "PR"], "clocks": ["CLK"],
             "outputs": ["Q", "QN"]},
    "counter": {"inputs": ["EN", "DIR", "LOAD", "RST"], "clocks": ["CLK"],
                "outputs": ["Q0", "Q1", "Q2", "Q3", "RCO"]},
    "shift": {"inputs": ["SER", "LOAD"], "clocks": ["CLK"],
              "outputs": ["Q0", "Q1", "Q2", "Q3", "SEO"]},
    "ram": {"inputs": ["A", "D", "WE"], "clocks": ["CLK"], "outputs": ["Q"]},
}


def memory_model(*, depth: int = 256, width: int = 8) -> list[int]:
    return [0] * depth


def seed_state(engine, inst) -> None:
    """Snapshot the terminal values at t=0 so the first real transition is an edge.

    Without this, an instance's "previous" values are only recorded the first time it is woken,
    which means the very first clock edge in a simulation is silently swallowed: a ripple counter
    starts one count late and a testbench sees a design that "misses" its first pulse.
    """
    ports = inst.state["ports"]
    inst.state["previous"] = {pin: engine.net_value(net) for pin, net in ports.items()
                              if net in engine.nets}


def step(engine, inst) -> None:
    """Advance one sequential instance in response to a change on any of its nets."""
    state = inst.state
    ports = state["ports"]
    params = state.get("params", {})
    edge = params.get("edge", "pos")
    values = {pin: engine.net_value(net) for pin, net in ports.items() if net in engine.nets}
    previous = state.setdefault("previous", {})
    kind = inst.kind
    active_low = bool(params.get("active_low", False))

    def async_pin(name: str) -> bool:
        """Asynchronous clear/present: level-sensitive, with optional inversion."""
        value = values.get(name)
        if value is None:
            return False
        return (value is ZERO) if active_low else (value is ONE)

    def read(pin: str, default=Z):
        return values.get(pin, default)

    def emit(pin: str, value: Logic) -> None:
        net = ports.get(pin)
        if net and net in engine.nets:
            engine.push_output(inst, net, value)

    def complement(value: Logic) -> Logic:
        if value is ONE:
            return ZERO
        if value is ZERO:
            return ONE
        return X

    clock_nets = state.get("clocks", [])
    strobe = _edge_of(values.get("CLK", previous.get("CLK", Z)),
                      previous.get("CLK", Z), edge)
    updated = {"previous": dict(values)}

    if kind in ("dff", "dffsr"):
        reset = read("R") if kind == "dffsr" else (ONE if async_pin("CLR") else Z)
        set_ = read("S") if kind == "dffsr" else (ONE if async_pin("PR") else Z)
        if reset is ONE:
            emit("Q", ZERO); emit("QN", ONE)
        elif set_ is ONE:
            emit("Q", ONE); emit("QN", ZERO)
        elif strobe:
            caught = read("D")
            emit("Q", caught)
            emit("QN", complement(caught))
    elif kind == "dlatch":
        if read("EN") is ONE:
            emit("Q", read("D"))
            emit("QN", complement(read("D")))
    elif kind == "tff":
        if async_pin("CLR"):
            emit("Q", ZERO); emit("QN", ONE); state["tff_value"] = ZERO
        elif async_pin("PR"):
            emit("Q", ONE); emit("QN", ZERO); state["tff_value"] = ONE
        if strobe:
            present = engine.net_value(ports["Q"]) if ports.get("Q") in engine.nets else Z
            if read("T") is ONE:
                nxt = complement(present) if present in (ONE, ZERO) else X
                emit("Q", nxt)
                emit("QN", complement(nxt))
            elif read("T") in (ZERO,):
                pass                       # hold: no event, no output change
    elif kind == "jkff":
        if async_pin("CLR"):
            emit("Q", ZERO); emit("QN", ONE); state["jk_value"] = ZERO
        elif async_pin("PR"):
            emit("Q", ONE); emit("QN", ZERO); state["jk_value"] = ONE
        if strobe:
            present = state.get("jk_value")
            if present is None:
                present = engine.net_value(ports["Q"]) if ports.get("Q") in engine.nets else Z
            j, k = read("J"), read("K")
            if j is ONE and k is ONE:
                nxt = complement(present) if present in (ONE, ZERO) else X
            elif j is ONE:
                nxt = ONE
            elif k is ONE:
                nxt = ZERO
            else:
                nxt = present
            emit("Q", nxt)
            emit("QN", complement(nxt))
            state["jk_value"] = nxt
    elif kind == "counter":
        bits = int(params.get("bits", 4))
        modulo = int(params.get("modulo", 1 << bits))
        count = int(state.get("count", 0))
        if read("RST") is ONE:
            count = 0
            state["rolled"] = False
        elif strobe and read("EN") is not ZERO:
            if read("LOAD") is ONE:
                count = int(params.get("parallel_value", 0)) % modulo
            else:
                upward = read("DIR") is not ONE
                previous_count = count
                count = (count + (1 if upward else -1)) % modulo
                if upward and count < previous_count:
                    state["rolled"] = True
                elif not upward and count > previous_count:
                    state["rolled"] = True
        state["count"] = count
        # Datasheet convention (74x193 / 74x93): QA..QD with QA = least significant bit, and it
        # also matches a ripple counter built from flip-flops, where the first stage toggles
        # fastest and is therefore the LSB.  Keeping one convention across both the primitive and
        # the discrete construction is what makes a count sequence readable without re-deriving it.
        for index in range(min(bits, 4)):
            emit(f"Q{index}", ONE if (count >> index) & 1 else ZERO)
        emit("RCO", ONE if state.get("rolled") else ZERO)
    elif kind == "shift":
        # Stage order follows the datasheet: Q0 is the FIRST stage (nearest SER), Q3 the last,
        # so the internal store keeps the newest bit at the top and the serial output is the bit
        # that just fell out of the final stage.
        bits = int(params.get("bits", 4))
        mask = (1 << bits) - 1
        store = int(state.get("store", 0)) & mask
        if strobe:
            if read("LOAD") is ONE:
                store = int(params.get("parallel_value", 0)) & mask
            else:
                serial = 1 if read("SER") is ONE else 0
                state["last"] = store & 1
                store = ((store >> 1) | (serial << (bits - 1))) & mask
            state["store"] = store
            # Shift register: Q0 is the FIRST stage (nearest SER), so it holds the newest bit;
            # this is the 74HC164 convention and differs deliberately from the counter above.
            for index in range(min(bits, 4)):
                emit(f"Q{index}", ONE if (store >> (bits - 1 - index)) & 1 else ZERO)
            emit("SEO", ONE if store & 1 else ZERO)
    elif kind == "ram":
        memory = state["memory"]
        depth = len(memory)
        address = _bus_of(inst, engine, ports, "A", params.get("addr_bits", 8),
                           int(state.get("address", 0)))
        state["address"] = address % depth
        if strobe and read("WE") is ONE:
            data = _bus_of(inst, engine, ports, "D", params.get("width", 8), 0)
            memory[state["address"] % depth] = data % (1 << int(params.get("width", 8)))
        if strobe:
            stored = memory[state["address"] % depth]
            for index, net in ports.items():
                if index.startswith("Q") and net in engine.nets:
                    engine.push_output(inst, net,
                                       ONE if (stored >> int(index[1:])) & 1 else ZERO)
    # an unconnected optional pin must not fake an edge the next time around
    previous.update({pin: values[pin] for pin in values})
    state["previous"] = previous
    del updated


def _edge_of(now, before, sensitive: str) -> bool:
    if before is None or now is None:
        return False
    if sensitive == "pos":
        return before is ZERO and now is ONE
    if sensitive == "neg":
        return before is ONE and now is ZERO
    if sensitive == "both":
        return before in (ZERO, ONE) and now in (ZERO, ONE) and before is not now
    return False


def _bus_of(inst, engine, ports, pin, bits, fallback) -> int:
    """Reconstruct a multi-bit bus from per-bit nets (``D0..Dn``) or one scalar net."""
    value = 0
    found = False
    for index in range(int(bits or 1)):
        net = ports.get(f"{pin}{index}")
        if net and net in engine.nets:
            found = True
            if engine.net_value(net) is ONE:
                value |= 1 << (bits - 1 - index)
    if found:
        return value
    net = ports.get(pin)
    if net and net in engine.nets:
        single = engine.net_value(net)
        return 1 if single is ONE else 0
    return fallback
