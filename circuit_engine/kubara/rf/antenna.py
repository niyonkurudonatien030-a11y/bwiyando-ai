"""kubara.rf.antenna — published closed forms (v0.14), all anchored in tests.

Half-wave dipole constants are the standard textbook values, STATED as constants of the
model, with the formulas that contain them checked by scaling limits in tests:
    radiation resistance (thin half-wave) Rr = 73.1 ohm
    directivity: half-wave dipole 1.64 (2.15 dBi); short dipole 1.5 (1.76 dBi);
                monopole over ground = 2x its dipole (3.28 / 5.15 dBi)
    half-power beamwidth of the hertzian-plane pattern 2*acos? -> for the half-wave
    pattern cos(pi/2 cos t)/sin t: numerical HPBW = 78 deg (computed here, not asserted
    as a magic number: the code FINDS the -3 dB points and the test checks 78 +/- 1).
Free-space path loss Friis: 20 log10(4 pi d / lambda) — exact formula, tested against
the 1 m / 2.45 GHz anchor (40.2 dB) recomputed in two independent forms.
"""
from __future__ import annotations

import math

C = 299792458.0            # m/s, exact by definition


def wavelength(f_hz: float) -> float:
    if f_hz <= 0:
        raise ValueError("frequency must be positive")
    return C / f_hz


def dipole_half_length(f_hz: float, velocity_factor: float = 0.95) -> dict:
    """Physical half-wave length ≈ (lambda/2) * VF (end effect; 0.95 is the common
    conductor-velocity figure, stated not fitted)."""
    lam = wavelength(f_hz)
    return {"length_m": lam / 2.0 * velocity_factor, "wavelength_m": lam,
            "velocity_factor_stated": velocity_factor}


def fspl_db(distance_m: float, f_hz: float) -> float:
    if distance_m <= 0 or f_hz <= 0:
        raise ValueError("distance and frequency positive")
    lam = wavelength(f_hz)
    return 20.0 * math.log10(4.0 * math.pi * distance_m / lam)


def half_wave_pattern(theta_deg: float) -> float:
    """Normalized |E(theta)| of the half-wave dipole: cos(pi/2 cos t)/sin t.

    theta=0 is along the wire (pattern -> 0). Returns field amplitude, not power."""
    t = math.radians(theta_deg)
    if math.sin(t) == 0.0:
        return 0.0
    return abs(math.cos(math.pi / 2.0 * math.cos(t)) / math.sin(t))


def half_wave_beamwidth_deg() -> float:
    """Numerically find the -3 dB (field -3 dB? power -3 dB = field 1/sqrt2) points."""
    target = 1.0 / math.sqrt(2.0)
    lo, hi = 1.0, 89.999
    # pattern peaks at 90 deg on both sides; find angle where field = target from 90 upward
    def f(theta): return half_wave_pattern(theta) - target
    a, b = 90.0, 179.0
    for _ in range(80):
        mid = (a + b) / 2.0
        if f(mid) > 0:
            a = mid
        else:
            b = mid
    return 2.0 * (b - 90.0)


def dipole_radiation_resistance(kind: str = "half") -> dict:
    table = {"half": 73.1, "short": None}     # short: 20*pi^2 (l/lam)^2 published (computed below)
    if kind == "half":
        return {"formula": "Rr(half-wave thin dipole)", "ohms": table["half"],
                "source": "standard reference value, thin-wire assumption"}
    raise ValueError(f"unknown dipole kind '{kind}' (short-dipole needs l/lambda: use short_dipole())")


def short_dipole_radiation_resistance(length_m: float, f_hz: float) -> dict:
    """Rr = 20 pi^2 (l/lambda)^2 published for Hertzian-length dipoles (l << lambda)."""
    ratio = length_m / wavelength(f_hz)
    if ratio > 0.1:
        raise ValueError(f"short-dipole formula needs l/lambda <= 0.1, got {ratio:.3f}")
    return {"formula": "Rr = 20 pi^2 (l/lambda)^2", "ohms": 20.0 * math.pi ** 2 * ratio ** 2}


def gain_dbi(directivity: float, efficiency: float) -> dict:
    if not (0 < efficiency <= 1):
        raise ValueError("efficiency must be in (0, 1]")
    g = directivity * efficiency
    return {"formula": "G = D * eff ; dBi = 10 log10 G", "gain": g,
            "gain_dbi": 10.0 * math.log10(g)}


def link_budget(tx_dbm: float, tx_gain_dbi: float, rx_gain_dbi: float,
                distance_m: float, f_hz: float) -> dict:
    path = fspl_db(distance_m, f_hz)
    rx = tx_dbm + tx_gain_dbi + rx_gain_dbi - path
    return {"formula": "Prx = Ptx + Gtx + Grx - FSPL", "rx_dbm": rx,
            "fspl_db": path, "assumption": "isotropic polarization, clear line of sight, "
                                           "no atmospheric or multipath term"}


def monopole_over_ground(f_hz: float) -> dict:
    """Quarter-wave vertical: length lambda/4, feed R = half the dipole's (36.5 ohm),
    directivity double (5.15 dBi free-space above the ground plane)."""
    return {"length_m": wavelength(f_hz) / 4.0 * 0.95,
            "feed_ohm": 73.1 / 2.0, "directivity": 2 * 1.64,
            "note": "infinite perfect ground assumed; real radials change feed impedance"}
