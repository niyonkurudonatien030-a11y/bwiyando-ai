"""kubara.pcb.parasitics — routed traces become stated RLC sections (v0.13).

Per net, from board geometry ONLY (no field solver):
  R = rho_cu(T) * length / (width * copper_thickness)      (published 1.7241e-8 ohm·m @20C,
                                                            alpha 0.00393/K)
  per-unit-length delay tau_d = sqrt(ee_eff)/c  with Hammerstad's effective permittivity,
  L = Z0 * delay, C = delay / Z0                            (lossless-line identity — the
                                                            SAME microstrip() the impedance
                                                            page publishes; the two views
                                                            cannot drift apart)
Tests restate R and TD by independent arithmetic to 1e-12 — a wrong constant here is a
wrong test failure, not a silently plausible report.

Scope notes (BUILD_STATE): DC resistance only (skin effect not modelled), one RLC section
per trace run per net, and injection currently reports the parameter set rather than
rewriting the schematic text (expansion is listed as remaining work).
"""
from __future__ import annotations

import math

from .stackup import microstrip, microstrip_er_eff

RHO_CU_20C = 1.7241e-8      # ohm·m, published value for annealed copper at 20 C
ALPHA_CU = 0.00393          # 1/K near room temperature (published)
C_LIGHT = 299792458.0       # m/s — exact by definition
MIL_M = 25.4e-6             # exact
OZ_M = 34.79e-6             # 1 oz copper electrodeposited thickness, industry figure


def trace_length_mil(board, net: str, layer: str | None = None) -> int:
    """Manhattan length of one net's copper (sum of its segment extents)."""
    total = 0
    for (name, layer_name, x0, y0, x1, y1) in board.traces:
        if name != net or (layer and layer_name != layer):
            continue
        total += abs(x1 - x0) + abs(y1 - y0)
    return total


def extract(board, *, preset: str = "2L-FR4", copper_oz: float = 1.0,
            temp_c: float = 45.0) -> dict:
    from .stackup import PRESETS

    if preset not in PRESETS:
        raise KeyError(f"unknown stackup preset '{preset}'; have {sorted(PRESETS)}")
    if copper_oz <= 0:
        raise ValueError("copper weight must be positive")
    p = PRESETS[preset]
    th_m = copper_oz * OZ_M
    w_m = board.rules.trace_width * MIL_M
    rho = RHO_CU_20C * (1.0 + ALPHA_CU * (temp_c - 20.0))
    per_net = {}
    for net in sorted(board.nets):
        length_mil = trace_length_mil(board, net)
        if length_mil <= 0:
            continue
        length_m = length_mil * MIL_M
        r = rho * length_m / (w_m * th_m)
        z0 = microstrip(board.rules.trace_width, p["h_top_mil"], p["er"])
        ee = microstrip_er_eff(board.rules.trace_width, p["h_top_mil"], p["er"])
        td = length_m * math.sqrt(ee) / C_LIGHT
        per_net[net] = {"length_mil": length_mil, "series_r": r, "series_l_h": z0 * td,
                        "shunt_c_f": td / z0, "z0_ohm": z0, "delay_s": td,
                        "er_eff": ee}
    return {"preset": preset, "copper_oz": copper_oz, "temp_c": temp_c,
            "constants": {"rho_cu_20C_ohm_m": RHO_CU_20C, "alpha_cu_per_k": ALPHA_CU,
                          "c_m_s": C_LIGHT, "oz_m": OZ_M},
            "nets": per_net,
            "model": "DC R + lossless-line L/C ladder from microstrip Z0/effective-eps; "
                     "one section per net in this build"}


def as_subckt_lines(extraction: dict) -> list[str]:
    """Render the extraction as SPICE R/L/C cards (per-net pi), for a netlist author
    to paste or for tests to solve. Ground-referenced capacitors split each side."""
    lines = []
    for i, (net, v) in enumerate(sorted(extraction["nets"].items())):
        mid = f"pnode{i}"
        lines.append(f"* net {net}: R={v['series_r']:.4e} L={v['series_l_h']:.4e} "
                     f"C={v['shunt_c_f']:.4e} TD={v['delay_s']:.4e}s")
        lines.append(f"RP{i} {net}A {mid} {v['series_r']:.6g}")
        lines.append(f"LP{i} {mid} {net}B {v['series_l_h']:.6g}")
        lines.append(f"CP{i}A {mid} 0 {v['shunt_c_f'] / 2:.6g}")
        lines.append(f"CP{i}B {net}B 0 {v['shunt_c_f'] / 2:.6g}")
    return lines
