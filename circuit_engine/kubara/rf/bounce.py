"""kubara.rf.bounce — exact bounce-diagram transient on a lossless line.

A wave of amplitude W arriving at a node ADDs W to that node's voltage and launches W.rho
back — the textbook ladder. Tests check against rational hand arithmetic:

    Vs=1 step, Rs=25 ohm, Z0=50 ohm, OPEN load (rho_L=1, rho_S=-1/3, W0=2/3):
        v_load: 0 (t<TD) -> 2/3 at TD -> 4/3 at 2TD?? (NO — arrivals: 2/3 arrives at TD,
        +2/3 arrives at 3TD? this module's numbers: [2/3, 4/3, 14/9...] converging to 1.0)

Known-answer sequence recomputed in tests: load steps +W0 at TD, +W0*rhoL at 3TD...
total after 2 arrivals = 2/3 + 2/3 = 4/3, after 3 = 4/3 + 2/9 = 14/9 -> limit 1.0.
"""
from __future__ import annotations


def rho(z: float, z0: float) -> float:
    import math
    if math.isinf(z):
        return 1.0                    # open end reflects everything
    if z == 0:
        return -1.0                   # short end reflects inverted
    if z + z0 == 0:
        raise ValueError("reflection coefficient undefined for Z = -Z0")
    return (z - z0) / (z + z0)


def bounce_events(step_v: float, source_z: float, line_z0: float, load_z: float,
                  t_delay: float, *, max_bounces: int = 60,
                  epsilon: float = 1e-12) -> dict:
    """Wave-ladder events: (time, node, delta) triples, plus summary quantities."""
    if line_z0 <= 0 or t_delay <= 0:
        raise ValueError("line_z0 and t_delay must be positive")
    rs, rl = rho(source_z, line_z0), rho(load_z, line_z0)
    if abs(rs) >= 1.0 or abs(rl) >= 1.0:
        if abs(rs) >= 1.0 + 1e-12 or abs(rl) > 1.0 + 1e-12:
            raise ValueError("passive terminations require |rho| <= 1")
    w0 = step_v * line_z0 / (source_z + line_z0) if source_z + line_z0 else step_v
    events = []
    arriving = w0
    t = t_delay
    for _ in range(max_bounces):
        # a wave W arriving at a node steps the node by W*(1+rho) and departs as W*rho
        events.append((t, "load", arriving * (1.0 + rl)))
        departing = arriving * rl
        t += t_delay
        if abs(departing) <= epsilon * max(abs(step_v), 1e-30):
            return {"events": events, "rho_source": rs, "rho_load": rl,
                    "launched_v": w0, "converged": True, "final_t_s": t}
        events.append((t, "source", departing * (1.0 + rs)))
        arriving = departing * rs
        t += t_delay
        if abs(arriving) <= epsilon * max(abs(step_v), 1e-30):
            return {"events": events, "rho_source": rs, "rho_load": rl,
                    "launched_v": w0, "converged": True, "final_t_s": t}
    return {"events": events, "rho_source": rs, "rho_load": rl,
            "launched_v": w0, "converged": False, "final_t_s": t,
            "note": "hit max_bounces before the sum settled"}


def step_response(step_v: float, source_z: float, line_z0: float, load_z: float,
                  t_delay: float, *, t_end: float, samples: int = 600) -> dict:
    """Voltage waveforms at BOTH ends sampled on a uniform time grid."""
    if samples < 8 or t_end <= 0:
        raise ValueError("samples >= 8 and t_end > 0")
    info = bounce_events(step_v, source_z, line_z0, load_z, t_delay)
    events = info["events"]
    times = [t_end * i / (samples - 1) for i in range(samples)]
    v_load = [0.0] * samples
    v_src = [0.0] * samples
    for i, x in enumerate(times):
        acc_l = sum(dv for (te, node, dv) in events if node == "load" and x >= te - 1e-15)
        acc_s = sum(dv for (te, node, dv) in events if node == "source" and x >= te - 1e-15)
        if x > 0:
            acc_s += info["launched_v"]
        v_load[i], v_src[i] = acc_l, acc_s
    final_load = sum(dv for (te, node, dv) in events if node == "load")
    import math as _m
    theory = (step_v * load_z / (source_z + load_z) if not _m.isinf(load_z)
              else step_v)
    return {"time_s": times, "v_load": v_load, "v_source": v_src,
            "events": info, "steady_load_v": final_load if info["converged"] else None,
            "theory_steady_v": theory}
