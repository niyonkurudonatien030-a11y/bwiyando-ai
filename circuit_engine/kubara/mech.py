"""kubara.mech — closed-form mechanics for boards and packages (v0.13).

Everything here is a published formula, computed in SI floats, with the formula string
returned next to every result (a number whose equation you cannot see is decoration).
Tests restate each anchor arithmetically and check limits (zero load -> zero deflection,
doubling length -> 8x cantilever tip deflection), so a wrong constant cannot hide.

Scope: prismatic Euler-Bernoulli beams (cantilever + simply supported), axial stress and
buckling, thermal strain stress, copper-mass corner stiffness (FE-free, formula-only),
PCB bow from CTE mismatch strain of the two-face copper area fraction. Fatigue, SHEAR
deflection, plates/SMICS, and any FEM are NOT modelled — listed in BUILD_STATE.
"""
from __future__ import annotations

import math

MATERIALS = {        # E [GPa], density [kg/m^3], CTE [1/K], published handbook values
    "steel":     (200.0, 7850.0, 12.0e-6),
    "alu":       (69.0,  2700.0, 23.0e-6),
    "copper":    (110.0, 8960.0, 17.0e-6),
    "fr4":       (22.0,  1900.0, 16.0e-6),      # in-plane, glass cloth typical
    "silicon":   (169.0, 2330.0, 2.6e-6),
}


def _mat(name):
    if name not in MATERIALS:
        raise KeyError(f"unknown material '{name}'; have {sorted(MATERIALS)}")
    e_gpa, rho, cte = MATERIALS[name]
    return e_gpa * 1e9, rho, cte            # E returned in Pa


def rect_i(b_m: float, h_m: float) -> float:
    """Second moment of area of a rectangle about its neutral axis. b*h^3/12."""
    if b_m <= 0 or h_m <= 0:
        raise ValueError("beam section dimensions must be positive")
    return b_m * h_m ** 3 / 12.0


def cantilever_tip(load_n: float, length_m: float, b_m: float, h_m: float,
                   material: str) -> dict:
    e, _rho, _cte = _mat(material)
    i = rect_i(b_m, h_m)
    if length_m <= 0:
        raise ValueError("length must be positive")
    delta = load_n * length_m ** 3 / (3.0 * e * i)
    stress = abs(load_n) * length_m * (h_m / 2.0) / i
    return {"formula": "tip = F L^3 / 3EI ; stress = F L c / I",
            "deflection_m": delta, "max_bending_pa": stress, "section_i_m4": i}


def simply_supported_mid(load_n: float, length_m: float, b_m: float, h_m: float,
                         material: str) -> dict:
    e, _rho, _ = _mat(material)
    i = rect_i(b_m, h_m)
    delta = load_n * length_m ** 3 / (48.0 * e * i)
    stress = abs(load_n) * length_m * (h_m / 2.0) / (4.0 * i)
    return {"formula": "mid = F L^3 / 48EI ; stress = F L / 8I * c",
            "deflection_m": delta, "max_bending_pa": stress, "section_i_m4": i}


def axial(stress_case: str, force_n: float, area_m2: float, ext_m: float, material: str,
          length_m: float) -> dict:
    e, _rho, _ = _mat(material)
    if area_m2 <= 0 or length_m <= 0:
        raise ValueError("area and length positive")
    strain = force_n * length_m / (e * area_m2)
    name = "extension" if stress_case == "load" else "compression"
    return {"formula": f"{name} = F L / A E ; stress = F / A",
            "delta_m": strain, "stress_pa": force_n / area_m2}


def euler_buckling(load_n: float, length_m: float, b_m: float, h_m: float,
                   material: str, end_condition: str = "pinned") -> dict:
    """Critical load P_cr = k PI^2 E I / L^2, k per end condition (published table)."""
    e, _rho, _ = _mat(material)
    i = rect_i(b_m, h_m)
    k_table = {"pinned": 1.0, "fixed": 4.0, "fixed-free": 0.25, "one-end-free": 0.25,
               "cantilever": 0.25}                      # effective-length factors (published)
    if end_condition not in k_table:
        raise ValueError(f"unknown end condition '{end_condition}'; have {sorted(k_table)}")
    k = k_table[end_condition]
    p_cr = k * math.pi ** 2 * e * i / length_m ** 2
    return {"formula": "P_cr = k pi^2 E I / L^2 (k: pinned=1, fixed=4, fixed-free=0.25)",
            "critical_n": p_cr, "applied_n": load_n, "margin": p_cr / load_n if load_n else None}


def thermal_stress(delta_t_k: float, material: str, clamped: bool = True) -> dict:
    e, _rho, cte = _mat(material)
    stress = e * cte * delta_t_k if clamped else 0.0
    return {"formula": "sigma = E alpha dT (fully constrained) ; strain = alpha dT",
            "stress_pa": stress, "strain": cte * delta_t_k, "free_expansion_m_per_m":
            cte * delta_t_k}


def cantilever_freq_hz(length_m: float, b_m: float, h_m: float, material: str) -> dict:
    """First flexural mode: f = (1.875^2 / 2 pi) sqrt(EI/(rho A)) / L^2 (Rayleigh, exact
    Euler-Bernoulli coefficient beta_1 L = 1.8751)."""
    e, rho, _ = _mat(material)
    i = rect_i(b_m, h_m)
    a = b_m * h_m
    beta = 1.8751
    f = (beta ** 2 / (2.0 * math.pi)) * math.sqrt(e * i / (rho * a)) / length_m ** 2
    return {"formula": "f1 = beta1^2/(2pi) sqrt(EI/rhoA) / L^2, beta1L=1.8751",
            "first_mode_hz": f}


def pcb_bow(delta_t_k: float, board_t_m: float, copper_top_frac: float,
            copper_bot_frac: float, cte_board: float = 16e-6,
            cte_cu: float = 17e-6) -> dict:
    """Upper-bound curvature from CTE mismatch strain of the copper skin (Stoney-like,
    equal-thickness simplification).  States its assumption; tests pin symmetry cases:
    balanced copper -> zero bow, one-sided -> curvature sign flips."""
    # Simplified bimorph bending: curvature is driven by the MISMATCH MOMENT
    # (top copper fraction minus bottom), so unbalanced one-sided copper bows the
    # board either way — symmetric copper gives zero.  Stated as an upper-bound
    # simplification (equal biaxial modulus, thin skin), not a plate solver.
    diff = copper_top_frac - copper_bot_frac
    kappa = 6.0 * (cte_cu - cte_board) * delta_t_k * diff / board_t_m
    bow_m = kappa * 0.25 ** 2 / 2.0
    return {"formula": "kappa = 6 (a_cu - a_fr4) dT (f_top - f_bot) / t  (simplified, upper bound)",
            "curvature_per_m": kappa, "sagitta_250mm_m": bow_m,
            "assumption": "thin isotropic copper skin, equal biaxial modulus, in-plane CTE only; "
                          "a real panel bow needs plate/viscoelastic analysis (not modelled)"}


def package_stiffness(pad_count: int, lead_len_m: float, lead_w_m: float,
                      lead_t_m: float, material: str = "copper") -> dict:
    total = 0.0
    for _ in range(pad_count):
        total += 3.0 * _mat(material)[0] * rect_i(lead_w_m, lead_t_m) / lead_len_m ** 3
    return {"formula": "k_total = n * 3EI/L^3 (parallel leads, cantilever basis)",
            "n_per_m": total, "note": "ignores pad plate bending and solder fillet"}
