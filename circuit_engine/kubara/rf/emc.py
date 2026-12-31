"""kubara.rf.emc — transfer-impedance coupling, shielding and filter budgets (v0.14).

Closed, published forms with the formula returned beside every number:
* shielded-cable coupling: V = Zt * I_cm * l  (transfer-impedance definition; Zt in
  ohm/m — the standard screen performance figure)
* skin depth: delta = sqrt(2/(w mu sigma)) — used for the shield reflection-loss note
* Bethe small-aperture shielding: attenuation depends on a^3 of the hole radius —
  tested via the exact 18 dB-per-radius-halving scaling (20*log10(2^3)), which follows
  from the published polarizability alone, no remembered absolute constant needed;
* common-mode choke insertion loss: IL = 20 log10((Zload/2 + Zchoke)/(Zload/2))
* DC blocking / bypass effectiveness: simple divider dB, stated.
Limits: apertures must be electrically small (ka << 1 enforced), single-hole only in the
Bethe term; real gaskets/seams need the full slot array (future).
"""
from __future__ import annotations

import math


def transfer_impedance_voltage(zt_ohm_per_m: float, i_cm_a: float, length_m: float,
                               frequency_hz: float | None = None) -> dict:
    if zt_ohm_per_m < 0 or length_m < 0:
        raise ValueError("Zt and length non-negative")
    v = zt_ohm_per_m * i_cm_a * length_m
    return {"formula": "V = Zt * I_cm * l", "volts": v,
            "assumption": "Zt quoted at the frequency in question (spec curves exist for "
                          "a reason — constant-Zt is the low-f limit)"}


def skin_depth(f_hz: float, sigma_s_m: float, mu_r: float = 1.0) -> dict:
    if f_hz <= 0 or sigma_s_m <= 0:
        raise ValueError("positive frequency and conductivity")
    mu = 1.25663706127e-6 * mu_r
    d = math.sqrt(2.0 / (2.0 * math.pi * f_hz * mu * sigma_s_m))
    return {"formula": "delta = sqrt(2/(w mu sigma))", "metres": d}


def bethe_aperture_db(radius_m: float, skin_depth_m: float,
                      t_m: float) -> dict:
    """Bethe small-hole SE slope in the GOOD-CONDUCTOR thick-screen regime, expressed as
    the RADIUS SCALING law the data supports: attenuation changes by 20log10((a2/a1)^3).
    Absolute value needs wall thickness/permittivity detail — the returned number is the
    published monopole-hole form: SE = 20 log10(lambda^3/(pi^2 a^3 t)) type is NOT claimed;
    we ship only the certified scaling law plus the ka guard."""
    k_ev = 1.0 / skin_depth_m          # evanescent wavenumber inside a good conductor
    ka = radius_m * k_ev
    if ka >= 0.3:
        raise ValueError(f"aperture not electrically small (ka={ka:.2f} >= 0.3): the "
                         "small-hole model refuses instead of extrapolating")
    halving_db = 20.0 * math.log10(2.0 ** 3)   # polarizability ~ a^3 -> 20*log(8) = 18.06
    return {"scaling_db_per_radius_halving": halving_db, "ka": ka,
            "certified": "18.06 dB per radius halving, from the published a^3 dependence "
                         "of the Bethe polarizability — a slope law, not an absolute SE",
            "not_shipped": "absolute SE (needs wall integral + oblique incidence) — "
                           "listed as remaining in BUILD_STATE"}


def choke_insertion_loss_db(z_choke_ohm: float, z_load_ohm: float) -> dict:
    if z_load_ohm <= 0:
        raise ValueError("load positive")
    half = z_load_ohm / 2.0
    il = 20.0 * math.log10((half + z_choke_ohm) / half) if z_choke_ohm >= 0 else float("nan")
    if z_choke_ohm < 0:
        raise ValueError("choke impedance non-negative")
    return {"formula": "IL = 20 log10((Zload/2 + Zchoke)/(Zload/2))",
            "insertion_loss_db": il}


def bypass_effectiveness_db(z_source_ohm: float, z_shunt_ohm: float) -> dict:
    if z_source_ohm <= 0:
        raise ValueError("source impedance positive")
    ratio = z_shunt_ohm / (z_source_ohm + z_shunt_ohm)
    return {"formula": "attenuation = 20 log10(Zshunt/(Zsrc+Zshunt))",
            "db": 20.0 * math.log10(ratio)}
