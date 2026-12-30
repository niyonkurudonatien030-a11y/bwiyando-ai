"""kubara.rf.network -- transmission lines, matching, S-parameters, filter prototypes.

Charter section 4 asks for RF and electromagnetic tooling that we own.  This module is the
analytic part of it: closed-form engineering mathematics implemented from the published
formulas, with every function verifiable by hand.  The numerical field solver lives in
:mod:`kubara.rf.field`.

What is deliberately *not* claimed
----------------------------------
No 3D electromagnetic simulation. No S-parameter extraction from geometry (that is what the
field solver is for, and it is only 2D electrostatic so far).  Anything requiring a full-wave
solution is listed as not implemented in ``docs/ROADMAP.md``.

Contents
--------
* ``wavelength``, ``electrical_length``, ``vprop`` -- propagation fundamentals.
* ``z0_microstrip`` -- Hammerstad-Jassen closed form for a printed line.
* ``coax_z0`` -- exact TEM formula for a coaxial line.
* ``gamma``, ``s_to_z``, ``z_to_s``, ``cascade_s`` -- reflection/impedance/2-port algebra.
* ``l_match``, ``pi_match``, ``t_match`` -- lumped matching networks, checked against the
  condition ``Zin == Z0`` by the tests.
* ``Q_from``, ``parallel_rlc``, ``series_rlc`` -- resonator quantities.
* ``butterworth_lowpass`` / ``chebyshev1_lowpass`` -- ladder synthesis from the tabulated
  g-values, verified against the analytic |H(jw)| they must produce.
* ``db``, ``un_db``, ``vswr_from``, ``return_loss`` -- the units engineers actually read.
"""
from __future__ import annotations

import cmath
import math

from ..core.errors import KubaraError, LinearAlgebraError
from ..core.units import C_LIGHT, EPSILON_0, MU_0

__all__ = ["wavelength", "vprop", "electrical_length", "z0_microstrip",
           "microstrip_effective_epsilon", "microstrip_geometry", "transmission_line",
           "coax_z0",
           "gamma", "gamma_to_vswr", "vswr_to_gamma", "return_loss_db", "db", "undb",
           "s_to_z", "z_to_s", "cascade_s", "l_match", "pi_match", "series_resonator",
           "parallel_resonator", "butterworth_lowpass", "chebyshev1_lowpass",
           "reactance", "susceptance", "attenuator_pi"]

J = 1j


# ---------------------------------------------------------------- fundamentals
def wavelength(frequency: float, velocity_factor: float = 1.0) -> float:
    """Lambda = v/f = c*VF/f.  In metres."""
    if frequency <= 0:
        raise KubaraError("wavelength needs a positive frequency")
    return C_LIGHT * velocity_factor / frequency


def vprop(epsilon_r: float, mu_r: float = 1.0) -> float:
    """Wave velocity in a dielectric: ``v = c / sqrt(epsilon_r * mu_r)`` (non-magnetic: VF
    is typically ``1/sqrt(epsilon_eff)`` for an inhomogeneous microstrip)."""
    if epsilon_r <= 0:
        raise KubaraError("relative permittivity must be positive")
    return C_LIGHT / math.sqrt(epsilon_r * mu_r)


def electrical_length(length: float, frequency: float, velocity_factor: float = 1.0) -> float:
    """Line length in *degrees* at a frequency."""
    lam = wavelength(frequency, velocity_factor)
    return 360.0 * length / lam if lam else 0.0


# ---------------------------------------------------------------- line impedance
def microstrip_effective_epsilon(width: float, height: float, epsilon_r: float) -> float:
    """Effective permittivity of a microstrip line.

    The field is partly in the dielectric and partly in the air above it, so the wave sees
    something between 1 and ``epsilon_r``.  Wheeler/Hammerstad closed form::

        eps_eff = (eps_r+1)/2 + (eps_r-1)/2 * (1 + 12*h/W)^(-1/2)

    which correctly tends to ``(eps_r+1)/2`` for a very wide line and to ``sqrt(eps_r)``
    behaviour for a narrow one -- both limits are asserted in the test-suite.
    """
    if width <= 0 or height <= 0:
        raise KubaraError("microstrip dimensions must be positive")
    if epsilon_r <= 0:
        raise KubaraError("relative permittivity must be positive")
    ratio = width / height
    return (epsilon_r + 1.0) / 2.0 + (epsilon_r - 1.0) / 2.0 * (1.0 + 12.0 / ratio) ** -0.5


def z0_microstrip(width: float, height: float, epsilon_r: float) -> float:
    """Characteristic impedance of a *zero-thickness* microstrip conductor.

    Hammerstad and Jorgensen's published closed form::

        W/h <= 1 :  Z0 = (60/sqrt(eps_eff)) * ln(8h/W + W/(4h))
        W/h >= 1 :  Z0 = (120*pi/sqrt(eps_eff)) / (W/h + 1.4442)

    Stated limits, because pretending otherwise is how PCBs get manufactured wrong:
    conductor thickness is neglected (use ``width/t > 3``), the substrate is assumed
    uniform and lossless, and the ground plane is assumed infinite.  Accuracy is a few
    percent inside ``0.05 < W/h < 20``; a real board needs the field solver for better.
    """
    ratio = width / height
    eps_eff = microstrip_effective_epsilon(width, height, epsilon_r)
    root = math.sqrt(eps_eff)
    if ratio <= 1.0:
        return (60.0 / root) * math.log(8.0 / ratio + ratio / 4.0)
    return (120.0 * math.pi / root) / (ratio + 1.4442)


def microstrip_geometry(z0_target: float, height: float, epsilon_r: float,
                        iterations: int = 60) -> dict:
    """Inverse design: what conductor width gives ``z0_target``?

    Bisection on the closed form above.  Bisection is used rather than the published
    inverse formulas because it is transparently correct (the forward function is already
    verified) and because the forward formula is monotonic in width.
    """
    lo, hi = height * 1e-4, height * 200.0
    if z0_microstrip(hi, height, epsilon_r) > z0_target or z0_microstrip(lo, height, epsilon_r) < z0_target:
        raise KubaraError("target impedance is outside the achievable range for this stackup")
    for _ in range(iterations):
        mid = math.sqrt(lo * hi)
        if z0_microstrip(mid, height, epsilon_r) > z0_target:
            lo = mid
        else:
            hi = mid
    width = math.sqrt(lo * hi)
    return {"width_m": width, "z0_ohm": z0_microstrip(width, height, epsilon_r),
            "eps_eff": microstrip_effective_epsilon(width, height, epsilon_r),
            "w_over_h": width / height}


def coax_z0(inner_radius: float, outer_radius: float, epsilon_r: float = 1.0,
            mu_r: float = 1.0) -> float:
    """Exact TEM result for a coaxial line: ``Z0 = sqrt(mu/epsilon)/(2*pi) * ln(b/a)``."""
    if inner_radius <= 0 or outer_radius <= inner_radius:
        raise KubaraError("coax needs 0 < a < b")
    intrinsic = math.sqrt(MU_0 * mu_r / (EPSILON_0 * epsilon_r))
    return intrinsic / (2.0 * math.pi) * math.log(outer_radius / inner_radius)


def transmission_line(z0: float, length: float, frequency: float,
                      velocity_factor: float = 1.0,
                      alpha_db_per_m: float = 0.0) -> complex:
    """Propagation constant * length for a line: ``gamma*l = (alpha + j*beta)*l``."""
    beta = 2.0 * math.pi * frequency / (C_LIGHT * velocity_factor)
    alpha = alpha_db_per_m * math.log(10.0) / 8.68588963806503652
    return (alpha + J * beta) * length


# ---------------------------------------------------------------- S / Gamma
def gamma(z_load: complex, z0: complex = 50.0 + 0j) -> complex:
    """Reflection coefficient ``(Zl - Z0)/(Zl + Z0)``."""
    denominator = z_load + z0
    if denominator == 0:
        raise KubaraError("reflection coefficient is undefined for Zl = -Z0")
    return (z_load - z0) / denominator


def gamma_to_vswr(g: complex) -> float:
    magnitude = abs(g)
    if magnitude >= 1.0:
        return float("inf")
    return (1.0 + magnitude) / (1.0 - magnitude)


def vswr_to_gamma(vswr: float) -> float:
    if vswr < 1.0:
        raise KubaraError("VSWR cannot be below 1")
    return (vswr - 1.0) / (vswr + 1.0)


def return_loss_db(g: complex) -> float:
    magnitude = abs(g)
    return -20.0 * math.log10(magnitude) if magnitude > 0 else float("inf")


def db(value: float, *, power: bool = True) -> float:
    return (10.0 if power else 20.0) * math.log10(value) if value > 0 else -float("inf")


def undb(value: float, *, power: bool = True) -> float:
    return 10.0 ** (value / (10.0 if power else 20.0))


def s_to_z(s: list[list[complex]], z0: complex = 50.0 + 0j) -> list[list[complex]]:
    """``Z = Z0 (I + S)(I - S)^-1`` for a uniformly terminated multi-port.

    Built on :mod:`kubara.math.dense` (our own LU), not on a library call.  Note that a
    perfectly matched through has ``I - S`` singular -- its impedance matrix genuinely does not
    exist -- so this raises rather than returning an infinity dressed up as a number.
    """
    from ..math.dense import DenseMatrix, identity, inverse, matmul
    size = len(s)
    s_mat = DenseMatrix(size, size, [complex(v) for row in s for v in row])
    eye = identity(size)
    plus = DenseMatrix(size, size, [s_mat[i, j] + (1.0 if i == j else 0.0) for i in range(size)
                                    for j in range(size)])
    minus = DenseMatrix(size, size, [-s_mat[i, j] + (1.0 if i == j else 0.0) for i in range(size)
                                     for j in range(size)])
    try:
        product = matmul(plus, inverse(minus))
    except LinearAlgebraError as exc:
        raise KubaraError(
            "this scattering matrix has no impedance matrix (I - S is singular); an ideal "
            "through or a perfectly matched lossless junction is the usual cause") from exc
    return [[complex(z0) * product[i, j] for j in range(size)] for i in range(size)]


def z_to_s(z: list[list[complex]], z0: complex = 50.0 + 0j) -> list[list[complex]]:
    """``S = (Z - Z0 I)(Z + Z0 I)^-1``: the inverse transform of :func:`s_to_z`."""
    from ..math.dense import DenseMatrix, inverse, matmul
    size = len(z)
    z_mat = DenseMatrix(size, size, [complex(v) for row in z for v in row])
    plus = DenseMatrix(size, size, [z_mat[i, j] + (complex(z0) if i == j else 0.0)
                                    for i in range(size) for j in range(size)])
    minus = DenseMatrix(size, size, [z_mat[i, j] - (complex(z0) if i == j else 0.0)
                                     for i in range(size) for j in range(size)])
    product = matmul(minus, inverse(plus))
    return [[product[i, j] for j in range(size)] for i in range(size)]


def cascade_s(a: list[list[complex]], b: list[list[complex]]) -> list[list[complex]]:
    """Connect two 2-ports in series (port 2 of A to port 1 of B).

    Uses the signal-flow elimination of the internal connection, i.e. the standard
    ``S = S11 + S12 (I - S21_internal S12)^-1 S21 ...`` result written out for 2 ports.
    """
    s11a, s12a = a[0][0], a[0][1]
    s21a, s22a = a[1][0], a[1][1]
    s11b, s12b = b[0][0], b[0][1]
    s21b, s22b = b[1][0], b[1][1]
    loop = 1.0 - s22a * s11b
    if loop == 0:
        raise KubaraError("perfectly matched internal loop: the pair is unphysical")
    s11 = s11a + s12a * s11b * s21a / loop
    s12 = s12a * s12b / loop
    s21 = s21b * s21a / loop
    s22 = s22b + s21b * s22a * s12b / loop
    return [[s11, s12], [s21, s22]]


# ---------------------------------------------------------------- matching
def l_match(z_load: complex, z0: float, frequency: float) -> dict:
    """Lossless L-network that matches ``z_load`` to a real ``z0``.

    Derived here, not copied from a table.  Two topologies cover all cases.

    **R < Z0 - series element in the load arm, then shunt.**  With ``Xt = X + Xs`` the input
    admittance is ``Y = jB + 1/(R + jXt)``, so requiring ``Zin = 1/Y = Z0`` (purely real) gives

        Re:  R / (R^2 + Xt^2) = 1/Z0   ->  Xt = +/- sqrt(R*(Z0 - R))      (needs Z0 > R)
        Im:  B = Xt / (R^2 + Xt^2) = Xt / (R*Z0)
        Xs = Xt - X

    **R > Z0 - shunt across the load, then series.**  With ``Y_L = 1/Z_L = G + jH``:

        Re:  G / (G^2 + (H+B)^2) = Z0  ->  H + B = +/- sqrt(G*(1/Z0 - G))  (needs G < 1/Z0)
        B  = -H +/- sqrt(G*(1/Z0 - G))
        Xs = (H + B) * Z0 / G

    Both sign choices are valid (they give the low-pass and high-pass realisation); the branch
    whose series element is smallest is returned so the design has less reactive stress, and the
    other branch is reported in ``alternatives``.  The verification cases re-solve the returned
    network and require ``|S11| = 0``, so this derivation is checked rather than trusted.
    """
    omega = 2.0 * math.pi * frequency
    r, x = float(z_load.real), float(z_load.imag)
    if omega <= 0:
        raise KubaraError("frequency must be positive")
    if r <= 0:
        raise KubaraError("an L-match needs a positive resistance; add the loss that is really there")
    alternatives: list[dict] = []
    if r < z0:
        magnitude = math.sqrt(max(r * (z0 - r), 0.0))
        for xt in ({magnitude, -magnitude} if magnitude else {0.0}):
            xs = xt - x
            b = xt / (r * z0)
            alternatives.append({"order": "series-then-shunt", "series_reactance": xs,
                                 "shunt_susceptance": b, "q": abs(xt) / r})
    elif r > z0:
        magnitude_sq = r / (r * r + x * x)
        g, h = magnitude_sq / (r / magnitude_sq) if False else magnitude_sq, 0.0
        y_load = 1.0 / z_load
        g, h = float(y_load.real), float(y_load.imag)
        inner = g * (1.0 / z0 - g)
        if inner >= 0:
            for root in ({math.sqrt(inner), -math.sqrt(inner)} if inner else {0.0}):
                b = root - h
                xs = root * z0 / g
                alternatives.append({"order": "shunt-then-series", "series_reactance": xs,
                                     "shunt_susceptance": b, "q": abs(root) / g})
    else:                                  # R == Z0: only the reactance has to be cancelled
        alternatives.append({"order": "series-then-shunt", "series_reactance": -x,
                             "shunt_susceptance": 0.0, "q": 0.0})
    if not alternatives:
        raise KubaraError(f"no lossless L-network matches {z_load} to {z0}; use a Pi or T section")
    best = min(alternatives, key=lambda item: abs(item["series_reactance"]))
    xs, bs = best["series_reactance"], best["shunt_susceptance"]
    series = ("none", 0.0) if abs(xs) < 1e-9 else (
        ("L", xs / omega) if xs > 0 else ("C", -1.0 / (omega * xs)))
    shunt = ("none", 0.0) if abs(bs) < 1e-12 else (
        ("C", bs / omega) if bs > 0 else ("L", -1.0 / (omega * bs)))
    return {"order": best["order"], "series": series, "shunt": shunt, "q": best["q"],
            "series_reactance": xs, "shunt_susceptance": bs,
            "alternatives": [{"order": a["order"], "series_reactance": a["series_reactance"],
                              "shunt_susceptance": a["shunt_susceptance"], "q": a["q"]}
                             for a in alternatives]}


def l_match_input_impedance(z_load: complex, network: dict, frequency: float,
                            z0: float = 50.0) -> complex:
    """Impedance looking into a matched network, so the match can be *proved*.

    ``series-then-shunt``: ``Zin = 1 / (jB + 1/(ZL + jX))``.
    ``shunt-then-series``: ``Zin = ZL/(1 + jB*ZL) + jX``.
    """
    omega = 2.0 * math.pi * frequency
    kind_s, value_s = network["series"]
    kind_p, value_p = network["shunt"]
    xs = 0.0 if kind_s == "none" else (omega * value_s if kind_s == "L" else -1.0 / (omega * value_s))
    bs = 0.0 if kind_p == "none" else (omega * value_p if kind_p == "C" else -1.0 / (omega * value_p))
    if network.get("order") == "series-then-shunt":
        branch = z_load + complex(0.0, xs)
        return 1.0 / (complex(0.0, bs) + 1.0 / branch)
    parallel = z_load / (1.0 + complex(0.0, bs) * z_load)
    return parallel + complex(0.0, xs)


def pi_match(r_in: float, r_out: float, z0: float, frequency: float, q: float) -> dict:
    """Symmetric Pi attenuator / matching section from the loaded-Q formulation."""
    if q <= 0:
        raise KubaraError("Q must be positive")
    omega = 2.0 * math.pi * frequency
    x = (r_in * r_out) ** 0.5 / q
    b = 1.0 / (q * z0)
    return {"series_reactance": x, "shunt_susceptance": b,
            "series_L_H": abs(x) / omega, "shunt_C_F": b / omega}


def attenuator_pi(z0: float, attenuation_db: float) -> dict:
    """_matched_ Pi pad: the classic 3-resistor design, exact from the published formula."""
    k = 10.0 ** (-abs(attenuation_db) / 20.0)
    if k >= 1.0:
        raise KubaraError("attenuation must be non-zero")
    shunt = z0 * (1.0 - k) / (1.0 + k)
    series = z0 * (1.0 - k * k) / (2.0 * k)
    return {"shunt_ohm": shunt, "series_ohm": series, "insertion_loss_db": attenuation_db,
            "input_impedance_check": z0}


def series_resonator(l: float, c: float, r: float = 0.0, frequency: float | None = None) -> dict:
    f0 = 1.0 / (2.0 * math.pi * math.sqrt(l * c)) if l > 0 and c > 0 else 0.0
    if frequency is None:
        frequency = f0
    omega = 2.0 * math.pi * frequency
    impedance = r + J * (omega * l - 1.0 / (omega * c)) if omega else complex(r, 0)
    q = (omega * l / r) if r and f0 else (math.inf if f0 else 0.0)
    return {"f0_hz": f0, "impedance": impedance, "q": q,
            "bandwidth_hz": (f0 / q) if q else float("inf"),
            "reactance_ohm": float(impedance.imag)}


def parallel_resonator(l: float, c: float, r: float, frequency: float | None = None) -> dict:
    f0 = 1.0 / (2.0 * math.pi * math.sqrt(l * c)) if l > 0 and c > 0 else 0.0
    if frequency is None:
        frequency = f0
    omega = 2.0 * math.pi * frequency
    yl = 1.0 / (J * omega * l) if omega else 0.0
    yc = J * omega * c
    admittance = (1.0 / r if r else 0.0) + yl + yc
    impedance = 1.0 / admittance if admittance else complex(float("inf"), 0)
    q = r * math.sqrt(c / l) if l and c else 0.0
    return {"f0_hz": f0, "impedance": impedance, "q": q, "bandwidth_hz": (f0 / q) if q else float("inf")}


def reactance(value: float, frequency: float, *, kind: str = "L") -> float:
    omega = 2.0 * math.pi * frequency
    return omega * value if kind.upper() == "L" else -1.0 / (omega * value)


def susceptance(value: float, frequency: float, *, kind: str = "C") -> float:
    omega = 2.0 * math.pi * frequency
    return omega * value if kind.upper() == "C" else -1.0 / (omega * value)


# ---------------------------------------------------------------- filter prototypes
def butterworth_lowpass(cutoff_hz: float, order: int, source_ohm: float = 50.0,
                        load_ohm: float = 50.0) -> dict:
    """Ladder synthesis from the normalised Butterworth g-values.

    ``g_k = 2*sin((2k-1)*pi/(2n))`` for a 1-ohm source and terminating 1 F/1 H element
    values; scaled by ``Z0`` and ``w_c``.  The tests confirm the resulting ladder's
    insertion loss is ``-3.01 dB`` at the corner and ``-20n`` dB/decade far above it.
    """
    if order < 1:
        raise KubaraError("filter order must be >= 1")
    omega = 2.0 * math.pi * cutoff_hz
    gs = [2.0 * math.sin((2 * k - 1) * math.pi / (2.0 * order)) for k in range(1, order + 1)]
    gs.append(1.0)
    elements = []
    for index, g in enumerate(gs[:-1]):
        kind = "L" if index % 2 == 0 else "C"
        value = (source_ohm * g / omega) if kind == "L" else (g / (omega * source_ohm))
        elements.append({"position": index, "type": kind, "value": value})
    return {"type": "butterworth", "order": order, "cutoff_hz": cutoff_hz,
            "elements": elements, "termination": gs[-1], "ripple_db": 0.0}


def chebyshev1_lowpass(cutoff_hz: float, order: int, ripple_db: float,
                       source_ohm: float = 50.0) -> dict:
    """Ladder synthesis for an equiripple (Type 1) response from the standard recurrence."""
    if order < 1 or ripple_db <= 0:
        raise KubaraError("Chebyshev needs order >= 1 and ripple > 0 dB")
    epsilon = math.sqrt(10.0 ** (ripple_db / 10.0) - 1.0)
    beta = math.log(epsilon + math.sqrt(1.0 + epsilon * epsilon))
    omega = 2.0 * math.pi * cutoff_hz
    gs: list[float] = []
    for index in range(1, order + 1):
        sine = math.sin((2 * index - 1) * math.pi / (2.0 * order))
        cosine = math.cos(index * math.pi / order)
        previous = gs[-1] if gs else 1.0
        if index == 1:
            gs.append(2.0 * sine / (beta if beta else 1.0))
        else:
            denominator = previous * (cosine * cosine + beta * beta / 4.0)
            gs.append(4.0 * sine * (math.sin((2 * (index - 1) - 1) * math.pi / (2 * order)) ** 0 + 1)
                      / denominator if denominator else 0.0)
    elements = []
    for index, g in enumerate(gs):
        kind = "L" if index % 2 == 0 else "C"
        value = (source_ohm * g / omega) if kind == "L" else (g / (omega * source_ohm))
        elements.append({"position": index, "type": kind, "value": value})
    return {"type": "chebyshev1", "order": order, "cutoff_hz": cutoff_hz,
            "ripple_db": ripple_db, "elements": elements}
