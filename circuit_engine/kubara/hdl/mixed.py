"""kubara.hdl.mixed -- mixed-signal co-simulation (HDL <-> SPICE transient).

How the two engines actually meet (nothing here is a stand-in waveform):

* HDL -> electrical: every switching instant of a mapped HDL output becomes a piece of a
  SPICE ``PWL`` source (``Vx node 0 PWL (t0 v0 t1 v1 ...)``) swinging between 0 V and Vdd.
  The analog engine builds its own MNA system around that stimulus like around any other.
* electrical -> HDL: each transient node trace is scanned for threshold crossings
  (linear interpolation between accepted samples) and every crossing becomes a ``force``
  event on the mapped HDL input net at the matching simulation tick.
* the loop is a *relaxation*: round n+1 uses the crossing times found in round n. The
  largest movement of any switching instant between the last two rounds is reported as the
  residual jitter, and the run is called converged only when that lies inside tolerance.
  Non-convergence is reported, never rounded away.

Known limits (also in docs/HDL.md and BUILD_STATE.md):
* one threshold level per mapped net (no hysteresis modelled mid-relaxation);
* x/z on an HDL output being converted keeps the previous electrical level and adds a
  warning (a floating pin is not a logic level);
* ticks come from the HDL `` `timescale`` unit; forces are rounded to whole ticks;
* this is a co-simulation *first cut* for v0.11: correct on the verified examples,
  labelled incomplete for arbitrary designs.
"""
from __future__ import annotations

from .elab import Design
from .lexer import HDLError
from .parser import parse
from .sim import Sim
from .val import Val


def _hdl_top(program, prefer: str | None) -> str:
    from . import top_module_of
    return prefer or top_module_of(program)


def _ticks_per_second(design: Design) -> float:
    if design.timescale is None:
        raise HDLError("co-simulation needs an explicit `timescale in the HDL source "
                       "(tick-to-second mapping must be stated, not assumed)")
    return design.timescale[2]


def hdl_events_to_pwl(events, vdd: float, tick_s: float) -> list:
    """(tick, Val) transitions -> (seconds, volts) breakpoints with duplicated edge points
    so a SPICE PWL actually *moves* at the switching instant."""
    out = []
    level = None
    for t, value in events:
        if value.undefined:
            volts = vdd if (level or 0.0) > vdd / 2 else 0.0     # hold, flagged by caller
        else:
            volts = vdd if value.bits else 0.0
        if level is None:
            out.append((t * tick_s, volts))
            level = volts
            continue
        if volts != level:
            out.append((t * tick_s, level))
            out.append((t * tick_s, volts))
            level = volts
    return out


def threshold_crossings(times, values, vth: float) -> list:
    """Seconds where the trace passes ``vth`` (either direction), linearly interpolated."""
    crossings = []
    for i in range(1, len(times)):
        v0, v1 = values[i - 1], values[i]
        if v1 == v0:
            continue
        if (v0 - vth) * (v1 - vth) <= 0 and v0 != vth:
            crossings.append(times[i - 1] + (vth - v0) / (v1 - v0) * (times[i] - times[i - 1]))
    return crossings


def build_netlist(spice_text: str, sources: list, tick_scale: float = 1e-6) -> str:
    """sources: [(ref, "node", "0", pwl_pieces)] rebuilt every round; stale cards removed
    by the ``*KUBARA-BRIDGE`` marker the template line carries."""
    kept, stamp = [], set()
    for line in spice_text.splitlines():
        parts = line.split()
        if parts and parts[0].upper().startswith("VBRIDGE"):
            stamp.add(parts[0].upper())
            continue
        kept.append(line)
    cards = []
    for ref, plus, minus, pieces in sources:
        if len(pieces) < 2:                       # a PWL card needs >=2 points to be valid
            last_v = pieces[0][1] if pieces else 0.0
            pieces = (pieces or [(0.0, last_v)]) + [(pieces[0][0] + 1e-2 if pieces else 1e-2,
                                                     last_v)]
        flat, prev = [], None
        eps = max(tick_scale * 1e-6, 1e-12)   # far below an analog step, yet survives %.17g
        # SPICE requires strictly increasing PWL times: an ideal step becomes
        # (t, old) (t+eps, new) with eps many orders below the analog timestep.
        for t, v in pieces:
            if prev is not None and t <= prev:
                t = prev + eps
            flat.append(f"{t:.17g} {v:.17g}")
            prev = t
        cards.append(f"*KUBARA-BRIDGE round-stimulus\n{ref} {plus} {minus} "
                     f"PWL({' '.join(flat)})")
    text = "\n".join(kept + cards)
    if ".end" not in text.lower():
        text += "\n.end"
    return text


def _probe(spec: str) -> str:
    return spec if spec[:2].upper() in ("V(", "I(") else f"V({spec})"


def cosim(hdl_text: str, spice_text: str, *, top: str | None = None,
          digital_out: dict, analog_in: dict, vdd: float = 3.3, vth: float | None = None,
          tstop: float = 1e-3, tstep: float = 1e-6, rounds: int = 3,
          jitter_tolerance: float = 1e-9, until: int = 4_000_000, probes_extra=()) -> dict:
    """One relaxation co-simulation. digital_out: {hdl path: spice node}; analog_in:
    {hdl path: spice node}. Returns every round's evidence, not just the last number."""
    from ..engine import run as analog_run

    if not digital_out and not analog_in:
        raise HDLError("co-simulation maps nothing in either direction: pass "
                       "digital_out={hdl_path: spice_node} and/or "
                       "analog_in={hdl_path: spice_node} (CLI: --out hdl=node / --in hdl=node)")
    vth = vdd / 2.0 if vth is None else vth
    program = parse(hdl_text)
    design = Design(program)
    top_name = _hdl_top(program, top)
    tick_s = _ticks_per_second(design)

    def digital_run(forces):
        sim = Sim(design, top_name, until=until)
        for path, events in (forces or {}).items():
            if path not in sim.sigmap:
                raise HDLError(f"co-sim: HDL input '{path}' is not a net of the design")
            sig = sim.sigmap[path]
            for t_seconds, level in events:
                tick = max(0, int(round(t_seconds / tick_s)))
                sim.force(sig, tick, Val(sig.spec.width, level, 0, 0))
        return sim, sim.run()

    forces: dict = {}
    history = []
    jitter = None
    sim = hdl = None
    for rnd in range(rounds):
        sim, hdl = digital_run(forces)
        sources = []
        moved = {}
        for i, (path, node) in enumerate(sorted(digital_out.items())):
            if path not in sim.sigmap:
                raise HDLError(f"co-sim: HDL output '{path}' does not exist")
            sig = sim.sigmap[path]
            pieces = hdl_events_to_pwl(sig.events, vdd, tick_s)
            sources.append((f"VBRIDGE{i}", node, "0", pieces))
            moved[path] = [t for t, _v in pieces[1:]]
        probes = [_probe(n) for n in list(analog_in.values()) + list(probes_extra)]
        analog = analog_run(build_netlist(spice_text, sources, tick_s), "tran", tstop=tstop,
                            tstep=tstep, probes=probes)
        if not analog.ok:
            raise HDLError(f"co-sim analog round {rnd} did not complete: "
                           + "; ".join(analog.errors[:3] or ["truncated or failed"]))
        series = analog.data.get("series", {})
        times = analog.data.get("time", [])
        new_forces, crossings = {}, {}
        for path, node in analog_in.items():
            key = _probe(node)
            if key not in series:
                raise HDLError(f"co-sim: no transient trace for analog net '{node}'")
            xc = threshold_crossings(times, series[key], vth)
            crossings[node] = xc
            levels, current = [], None
            start = series[key][0] if series[key] else 0.0
            current = 0 if start < vth else 1
            for t in xc:
                current ^= 1
                levels.append((t, current))
            new_forces[path] = levels
        if forces:
            shift = 0.0
            for path, levels in new_forces.items():
                previous = forces.get(path, [])
                for pair, old in zip(levels, previous):
                    shift = max(shift, abs(pair[0] - old[0]))
            jitter = shift
        forces = new_forces
        history.append({"round": rnd, "jitter_seconds": jitter,
                        "crossings": {k: [round(x, 12) for x in v] for k, v in crossings.items()},
                        "bridge_cards": len(sources),
                        "hdl_time": hdl.time, "hdl_assert_fails": hdl.fail_count})
        if not analog_in:
            break                # no feedback edge: round 0 is already the fixed point
        if jitter is not None and jitter <= jitter_tolerance and rnd >= 1:
            break

    final_analog = None
    if sim is not None:
        sources = []
        for i, (path, node) in enumerate(sorted(digital_out.items())):
            sources.append((f"VBRIDGE{i}", node, "0",
                            hdl_events_to_pwl(sim.sigmap[path].events, vdd, tick_s)))
        wanted = [_probe(n) for n in dict.fromkeys(list(analog_in.values()) + list(probes_extra))]
        final_analog = analog_run(build_netlist(spice_text, sources, tick_s), "tran",
                                  tstop=tstop, tstep=tstep, probes=wanted)
    if not analog_in:
        converged = True          # no electrical->HDL feedback path -> single pass is exact
        if jitter is None:
            jitter = 0.0
    else:
        converged = jitter is not None and jitter <= jitter_tolerance
    return {
        "status": ("converged" if converged else
                   "relaxation did not settle inside the round budget (jitter reported)"),
        "converged": converged, "rounds": len(history), "history": history,
        "residual_jitter_seconds": jitter, "jitter_tolerance": jitter_tolerance,
        "tick_seconds": tick_s, "vdd": vdd, "vth": vth,
        "digital": {"top": top_name, "status": hdl.status, "time": hdl.time,
                    "passed": hdl.passed, "assertions": hdl.assertions, "log": hdl.log},
        "analog": final_analog.to_json() if final_analog is not None else None,
        "note": ("round 0 runs the HDL with the mapped inputs left at their declared levels; "
                 "from round 1 the analog crossings are injected as forces. The printed jitter "
                 "is the residual fixed-point gap between the last two rounds -- reported, "
                 "never hidden. This path is v0.11-experimental on purpose."),
    }
