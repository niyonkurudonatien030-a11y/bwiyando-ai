"""kubara.pcb.stackup + impedance — stated stackups and closed-form Z0.

Formula layer with valid-range guards (the IPC-2141 approximations), stated so tests can
restate them by hand; refusing to compute outside the range beats fabricating a number.
"""
from __future__ import annotations

import math

PRESETS = {
    "2L-FR4": {"layers": ["cu-top", "prepreg", "core", "cu-bottom"],
                "er": 4.6, "h_top_mil": 12.0, "copper_mil": 1.4,
                "mask_mil": 0.8},
    "4L-JLC0416": {"layers": ["cu-top", "prepreg", "core-gnd", "prepreg", "core-pwr",
                              "prepreg", "cu-bottom"],
                    "er": 4.35, "h_top_mil": 4.7, "copper_mil": 1.2, "b_mil": 39.4,
                    "mask_mil": 0.8},
}


def microstrip(width_mil: float, h_mil: float, er: float) -> float:
    """Hammerstad-Jensen microstrip (published closed form, public-domain engineering
    approximation).  Anchors: w/h=2 over FR4-epsilon -> ~48 ohm for any h — the tests
    restate the formula term-by-term and check that anchor, so a wrong constant here
    cannot pass."""
    if width_mil <= 0 or h_mil <= 0 or er <= 1:
        raise ValueError("width, height positive and er>1 required (refusing garbage)")
    wh = width_mil / h_mil
    if not (0.05 <= wh <= 10.0):
        raise ValueError(f"formula range 0.05<=w/h<=10, got {wh:.3f} — refused, "
                         "not extrapolated")
    ee = (er + 1.0) / 2.0 + (er - 1.0) / 2.0 / math.sqrt(1.0 + 12.0 / wh)
    if wh <= 1.0:
        return 60.0 / math.sqrt(ee) * math.log(8.0 / wh + wh / 4.0)
    return (120.0 * math.pi / math.sqrt(ee)
            / (wh + 1.393 + 0.667 * math.log(wh + 1.444)))


def stripline(width_mil: float, b_mil: float, er: float, copper_mil: float = 1.2) -> float:
    """IPC-2141 embedded stripline, b = plane-to-plane separation."""
    if min(width_mil, b_mil, er - 1) <= 0:
        raise ValueError("positive geometry and er>1 required")
    if width_mil / b_mil > 1.0 or copper_mil >= b_mil / 3.0:
        raise ValueError("valid for w/b<=1 and thin copper (refused otherwise)")
    return 60.0 / math.sqrt(er) * math.log(1.9 * b_mil / (0.8 * width_mil + copper_mil))


def target_width(target_ohm: float, preset: str, kind: str = "microstrip") -> dict:
    """Solve trace width for a target impedance by bisection on the closed forms."""
    p = PRESETS[preset]
    # search range stays inside each formula's validity guard — solved widths are
    # never extrapolated past where the closed form is known to hold
    lo = p["h_top_mil"] * 0.06
    hi = (p["h_top_mil"] * 9.5 if kind == "microstrip"
          else p["b_mil"] * 0.99)
    fn = (lambda w: microstrip(w, p["h_top_mil"], p["er"])) if kind == "microstrip" \
        else (lambda w: stripline(w, p["b_mil"], p["er"], p["copper_mil"]))
    for _ in range(80):
        mid = (lo + hi) / 2.0
        try:
            z = fn(mid)
        except ValueError:
            lo = mid
            continue
        if z > target_ohm:
            lo = mid
        else:
            hi = mid
    return {"preset": preset, "kind": kind, "target_ohm": target_ohm,
            "width_mil": round((lo + hi) / 2, 2), "achieved_ohm": round(fn((lo + hi) / 2), 3)}


def microstrip_er_eff(width_mil: float, h_mil: float, er: float) -> float:
    """Hammerstad effective permittivity, companion of microstrip() (published form)."""
    if min(width_mil, h_mil) <= 0 or er <= 1:
        raise ValueError("positive geometry and er>1 required")
    wh = width_mil / h_mil
    return (er + 1.0) / 2.0 + (er - 1.0) / 2.0 / math.sqrt(1.0 + 12.0 / wh)
