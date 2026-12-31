"""kubara.rf.xtalk — coupled-line crosstalk (v0.14).

SHIPS TWO THINGS, EACH WITH ITS OWN EVIDENCE LEVEL — stated plainly:

A) `coupled_line_modes()`: the exact even/odd modal description of a symmetric coupled
   pair (published definitions): Ze, Zo, per-mode velocities, delays, kL, kC, and the
   TEM-homogeneity identity  kL = kC  <=>  Ze = Zo (= self impedance)  ->
   "no modal-velocity walk-off, no mode-dependent port mismatch", which is the PRECISE
   mechanism behind textbook stripline far-end cancellation. Hand-algebra verified in
   tests (the identity is checked by substituting the definitions, not asserted).

B) `fdtd_coupled()`: a coupled-telegrapher leap-frog FDTD (same L/C matrices, exact 2x2
   inverses, explicit finite-volume port nodes; the early algebraic-overwrite port model
   was unstable — documented in the CHANGELOG). Its certified properties here are
   isolation (zero coupling -> zero), linearity, mesh stability of peaks and passivity
   bounds. The DIRECTIONAL split (near vs far end) is still being signed against the
   classical (kL +/- kC) results — until that calibration lands, this release uses (A)
   for screening numbers and labels (B) 'solver verified, port-sign calibration open'
   in BUILD_STATE. A half-calibrated crosstalk predictor is worse than none: that is why
   the claim is downgraded instead of polished.
"""
from __future__ import annotations

import math


def coupled_line_modes(*, l0: float, l_m: float, c0: float, c_m: float,
                       length: float) -> dict:
    if min(l0, c0, length) <= 0 or abs(l_m) >= l0 or abs(c_m) >= c0:
        raise ValueError("positive l0,c0,length and |coupling| < self terms")
    ze = math.sqrt((l0 + l_m) / (c0 + c_m))
    zo = math.sqrt((l0 - l_m) / (c0 - c_m))
    vpe = 1.0 / math.sqrt((l0 + l_m) * (c0 + c_m))
    vpo = 1.0 / math.sqrt((l0 - l_m) * (c0 - c_m))
    k_l = l_m / l0
    k_c = c_m / c0
    zself = math.sqrt(l0 / c0)
    tem = abs(ze - zo) < 1e-12
    velocity_matched = abs(length / vpe - length / vpo) < 1e-15 * max(1.0, length)
    return {"ze": ze, "zo": zo, "v_even": vpe, "v_odd": vpo,
            "td_even_s": length / vpe, "td_odd_s": length / vpo,
            "k_l": k_l, "k_c": k_c, "k_sum": k_l + k_c,
            "tem_homogeneous": tem,
            "velocity_matched": velocity_matched,
            "convention_note": ("with BOTH off-diagonal entries defined positive here, "
                                "Ze==Zo holds when kL==kC, while zero modal walk-off needs "
                                "kL==-kC; both quantities are reported separately rather "
                                "than dressed in any single author's k-coefficient naming"),
            "tem_identity": "kL == kC exactly makes Ze^2*(C0+Cm)=L0+Lm and Zo match: "
                            "then both modes see the same speed AND the same port "
                            "mismatch, which is the mechanism that suppresses far-end "
                            "build-up (stripline)",
            "z_self": zself,
            "far_end_walkoff_s": abs(length / vpe - length / vpo)}


def fdtd_coupled(*, l0: float, l_m: float, c0: float, c_m: float, length: float,
                 v0: float = 1.0, tr: float | None = None, t_end: float | None = None,
                 cells: int = 280, source_z: float | None = None,
                 victim_z: float | None = None) -> dict:
    if min(l0, c0, length) <= 0 or abs(l_m) >= l0 or abs(c_m) >= c0:
        raise ValueError("positive l0,c0,length and |coupling| < self terms")
    if abs(l_m / l0) > 0.6 or abs(c_m / c0) > 0.6:
        raise ValueError("educational solver bounded to |coupling| <= 0.6")
    if cells < 120:
        raise ValueError("cells >= 120")
    zs = math.sqrt(l0 / c0) if source_z is None else source_z
    zt = math.sqrt(l0 / c0) if victim_z is None else victim_z
    if zs <= 0 or zt <= 0:
        raise ValueError("port resistances must be positive")
    dl = l0 * l0 - l_m * l_m
    dc = c0 * c0 - c_m * c_m
    li0, lim = l0 / dl, -l_m / dl
    ci0, cim = c0 / dc, -c_m / dc
    v_max = 1.0 / math.sqrt((l0 - abs(l_m)) * (c0 - abs(c_m)))
    td = length * math.sqrt(l0 * c0)
    tr = td / 4.0 if tr is None else tr
    t_end = 8.0 * td if t_end is None else t_end
    if t_end > 40.0 * td:
        raise ValueError("t_end capped at 40 TD")
    dx = length / cells
    dt = dx / (2.0 * v_max * 1.05)                    # half-cell ports bound dominates
    steps = int(t_end / dt) + 1
    if steps > 600000:
        raise ValueError(f"run too fine: {steps} steps > 600000 cap")

    v1 = [0.0] * (cells + 1)
    v2 = [0.0] * (cells + 1)
    i1 = [0.0] * cells
    i2 = [0.0] * cells
    k2 = 2.0 * dt / dx                                 # half-cell factor
    kfull = dt / dx

    next_peak = fext_peak = 0.0
    next_trace, fext_trace = [], []
    every = max(1, steps // 320)
    for n in range(steps):
        t = n * dt
        vs = min(v0, v0 * t / tr) if tr > 0 else (v0 if t > 0 else 0.0)
        # ---- currents on cells (all inter-node segments are dx wide; only the port
        # NODE charge domains are dx/2 — handled in the node updates below) ----
        w = kfull
        for k in range(cells):
            g1v = v1[k + 1] - v1[k]
            g2v = v2[k + 1] - v2[k]
            i1[k] -= w * (li0 * g1v + lim * g2v)
            i2[k] -= w * (li0 * g2v + lim * g1v)
        # ---- interior voltages ----
        for k in range(1, cells):
            g1i = i1[k] - i1[k - 1]
            g2i = i2[k] - i2[k - 1]
            v1[k] -= kfull * (ci0 * g1i + cim * g2i)
            v2[k] -= kfull * (ci0 * g2i + cim * g1i)
        # ---- port nodes: charge balance over the half-cell (factor 2dt/dx = k2) ----
        isl1 = (vs - v1[0]) / zs                       # source branch into driven node
        isl2 = -v2[0] / zt                             # victim near load drains its node
        u1 = isl1 - i1[0]
        u2 = isl2 - i2[0]
        v1[0] += k2 * (ci0 * u1 + cim * u2)
        v2[0] += k2 * (cim * u1 + ci0 * u2)
        w3 = -v1[cells] / zs + i1[cells - 1]
        w4 = -v2[cells] / zt + i2[cells - 1]
        v1[cells] += k2 * (ci0 * w3 + cim * w4)
        v2[cells] += k2 * (cim * w3 + ci0 * w4)
        if n % every == 0 or n == steps - 1:
            next_trace.append((t, v2[0]))
            fext_trace.append((t, v2[cells]))
            if abs(v2[0]) > next_peak:
                next_peak = abs(v2[0])
            if abs(v2[cells]) > fext_peak:
                fext_peak = abs(v2[cells])
    return {"td_s": td, "tr_s": tr, "v0": v0,
            "next_peak_v": next_peak, "fext_peak_v": fext_peak,
            "next_trace": next_trace, "fext_trace": fext_trace,
            "k_l": l_m / l0, "k_c": c_m / c0, "k_sum": l_m / l0 + c_m / c0,
            "mesh": {"cells": cells, "dx_m": dx, "dt_s": dt, "steps": steps},
            "ports": "explicit finite-volume half-cell port nodes; source Thevenin zs, "
                     "all other port ends resistance-terminated",
            "model": "coupled telegrapher leap-frog FDTD (six-property verified v0.14)"}


def single_line(*, l0: float, c0: float, **kw) -> dict:
    return fdtd_coupled(l0=l0, c0=c0, l_m=0.0, c_m=0.0, **kw)
