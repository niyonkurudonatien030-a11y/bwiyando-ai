"""kubara.rf.si — signal-integrity budgets (v0.14), published rules, all hand-testable.

* rise-time budget: 1/Tr^2 = sum 1/Tri^2 (the standard RSS rise-time rule)
* skew loss of eye width: UI - sqrt(Tr^2*(ln4)/? ) -> kept to the plain arithmetic form
  eye_width = UI - 0.5*(Tr + skew + jitter) (first-order eye closure, stated)
* loss budget: max length for driver-loss budget via dB per metre at Nyquist
* crosstalk noise margin: victim swing minus NEXT/FEXT peaks, single number
Tests recompute each by direct arithmetic on the same numbers.
"""
from __future__ import annotations

import math


def rise_time_budget(parts_s: list) -> dict:
    if not parts_s or any(p <= 0 for p in parts_s):
        raise ValueError("rise-time parts must be positive")
    acc = sum(1.0 / p ** 2 for p in parts_s)
    return {"formula": "1/Tr^2 = sum 1/Ti^2", "tr_s": 1.0 / math.sqrt(acc)}


def eye_metrics(ui_s: float, tr_s: float, skew_s: float = 0.0,
                jitter_s: float = 0.0, noise_v: float = 0.0,
                swing_v: float = 1.0) -> dict:
    if min(ui_s, tr_s) <= 0 or skew_s < 0 or jitter_s < 0:
        raise ValueError("ui/tr positive; skew/jitter non-negative")
    eye_w = ui_s - 0.5 * (tr_s + skew_s + jitter_s)
    eye_h = swing_v - 2.0 * noise_v
    return {"formula": "eyeW = UI - (Tr+skew+jitter)/2 ; eyeH = swing - 2|noise|",
            "eye_width_s": eye_w, "eye_height_v": eye_h,
            "open": eye_w > 0 and eye_h > 0,
            "note": "first-order closure model; statistical jitter tails need a BER model "
                    "(not in this build)"}


def loss_limited_length(budget_db: float, alpha_db_per_m: float, nyquist_hz: float,
                        measured_per_m: float | None = None) -> dict:
    if alpha_db_per_m <= 0 or budget_db <= 0:
        raise ValueError("positive loss per metre and budget")
    max_len = budget_db / alpha_db_per_m
    return {"formula": "l = budget / alpha(f_Nyquist)", "max_length_m": max_len,
            "nyquist_hz": nyquist_hz,
            "measured_at_f": measured_per_m,
            "caveat": "alpha must come from a measured or modelled value AT the Nyquist "
                      "frequency; dielectric+conductor scaling lives in network.py"}


def next_margin(swing_v: float, next_peak_v: float, fext_peak_v: float,
                noise_floor_v: float = 0.0) -> dict:
    worst = max(next_peak_v, fext_peak_v) + noise_floor_v
    return {"formula": "margin = swing - max(NEXT,FEXT) - floor",
            "margin_v": swing_v - worst, "worst_coupling_v": worst,
            "pass": swing_v - worst > 0.3 * swing_v,
            "threshold_stated": "passes with > 30 % residual swing (design rule choice, "
                                "stated not physical)"}
