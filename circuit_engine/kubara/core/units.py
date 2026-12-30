"""kubara.core.units -- engineering number parsing and physical constants.

SPICE engineering notation
--------------------------
``1k7`` means 1.7e3, ``4M7`` means 4.7e6, ``10u`` means 1e-5, ``1 Meg`` means
1e6 and a bare number is a plain float.  ``k``/``K`` are milli/micro/nano/pico
scaled exactly as published in the SPICE convention; note the deliberate
ambiguity that ``Meg`` (not ``M``) is required for 1e6 in some tools because
``M`` historically meant milli.  We follow ngspice's modern reading -- ``M`` =
mega -- and document it here rather than leaving it as folklore.

Nothing in the parser guesses.  An unparsable value is an error, because a
silently-zeroed resistor is how a "working" simulation ends up lying.
"""
from __future__ import annotations

import math
import re

from .errors import UnitError

__all__ = [
    "SI_PREFIXES",
    "parse_value",
    "format_eng",
    "ELEMENT_SUFFIXES",
    "Q_ELECTRON",
    "K_BOLTZMANN",
    "EPSILON_0",
    "MU_0",
    "C_LIGHT",
    "T_NOMINAL_K",
    "thermal_voltage",
    "clamp",
    "soft_exp",
    "soft_max",
]

#: single/multi-letter scale factors accepted in a value token
SI_PREFIXES: dict[str, float] = {
    "": 1.0, "a": 1e-18, "f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6,
    "µ": 1e-6, "m": 1e-3, "c": 1e-2, "d": 1e-1, "k": 1e3, "K": 1e3,
    "M": 1e6, "G": 1e9, "T": 1e12, "meg": 1e6, "MEG": 1e6, "Meg": 1e6,
}

#: unit letters that may trail a value without changing it ("1kohm", "10pF")
ELEMENT_SUFFIXES = re.compile(
    r"(?:ohm|ohms|Ω|V|volt|volts|A|a?amp|amps|F|farad|H|henry|henrys|s|sec|seconds)?$",
    re.IGNORECASE,
)

_NUMBER = r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?"
_PURE = re.compile(rf"^{_NUMBER}$")

#: scale letters, longest first so "meg"/"MEG" wins over "m"/"M"
_SCALE: tuple[tuple[str, float], ...] = (
    ("meg", 1e6), ("MEG", 1e6), ("Meg", 1e6), ("MEG", 1e6),
    ("a", 1e-18), ("f", 1e-15), ("p", 1e-12), ("n", 1e-9),
    ("u", 1e-6), ("\u00b5", 1e-6), ("m", 1e-3), ("c", 1e-2), ("d", 1e-1),
    ("k", 1e3), ("K", 1e3), ("M", 1e6), ("G", 1e9), ("T", 1e12),
)

#: unit words that may follow a value without changing it (SPICE ignores them)
_UNITS = {"", "ohm", "ohms", "\u03a9", "v", "volt", "volts", "a", "amp", "amps",
          "f", "farad", "farads", "h", "henry", "henrys", "s", "sec", "second",
          "seconds", "hz", "khz", "mhz", "ghz", "m", "mil", "mm", "cm", "in", "inch",
          "db", "nm", "um", "\u00b5m"}


def parse_value(token: str | float | int, *, name: str = "value") -> float:
    """Convert an engineering/SPICE value token into a float.

    Accepted forms (all from the published SPICE convention):
    ``5``, ``1k``, ``10u``, ``4.7u``, ``1Meg``/``1M`` (mega), ``1k7`` (=1.7e3, the
    decimal-point shorthand), ``100nF`` (a trailing unit word is decoration), and
    ``1.5e3``.  Anything else raises: guessing that a typo is zero is how a simulator
    quietly reports a working answer for a circuit nobody built.
    """
    if isinstance(token, (int, float)):
        return float(token)
    text = str(token).strip().replace("_", "").replace(" ", "")
    if not text:
        raise UnitError(f"{name}: empty value")
    pure = _PURE.match(text)
    if pure:
        return float(text)
    match = re.match(rf"^(?P<head>{_NUMBER})(?P<tail>.*)$", text)
    if not match:
        raise UnitError(f"{name}: '{token}' is not an engineering value")
    head, tail = match.group("head"), match.group("tail")
    if tail and tail.lower() in _UNITS and tail.lower() not in {k.lower() for k, _ in _SCALE}:
        # "5ohm", "10mil": a plain unit word with no scale letter
        return float(head)
    scale = None
    for suffix, factor in _SCALE:
        if tail.startswith(suffix):
            scale = factor
            tail = tail[len(suffix):]
            break
    if scale is None:
        raise UnitError(f"{name}: '{token}' has no recognised scale factor "
                        f"(known: {', '.join(sorted({s for s, _ in _SCALE}))})")
    value = float(head) * scale
    if tail and re.match(r"^[\d.]+$", tail):
        # SPICE shorthand: 1k7 == 1.7 k, 4M7 == 4.7 M.  The digits continue the fraction.
        digits = tail.lstrip(".")
        if "." in digits:
            raise UnitError(f"{name}: '{token}' has a second decimal point")
        value += scale * float(digits) * (10.0 ** -len(digits))
        tail = ""
    if tail.lower() not in _UNITS and tail not in _UNITS:
        raise UnitError(f"{name}: '{token}' has unparsable trailing text '{tail}'")
    if not math.isfinite(value):
        raise UnitError(f"{name}: '{token}' is not finite")
    return value


def format_eng(value: float, unit: str = "", digits: int = 4) -> str:
    """Format 1700 -> '1.7k', 1.23e-9 -> '1.23n' for human-readable reports."""
    if value == 0 or not math.isfinite(value):
        return f"{value:g}{unit}"
    magnitude = abs(value)
    for cutoff, prefix in ((1e12, "T"), (1e9, "G"), (1e6, "M"), (1e3, "k"),
                           (1.0, ""), (1e-3, "m"), (1e-6, "u"), (1e-9, "n"),
                           (1e-12, "p"), (1e-15, "f")):
        if magnitude >= cutoff:
            return f"{value / cutoff:.{digits}g}{prefix}{unit}"
    return f"{value:.{digits}g}{unit}"


# --------------------------------------------------------------------------
# physical constants (CODATA 2018, SI-defined exact values where applicable)
# --------------------------------------------------------------------------
Q_ELECTRON = 1.602176634e-19      # C, exact by SI definition
K_BOLTZMANN = 1.380649e-23        # J/K, exact by SI definition
EPSILON_0 = 8.8541878128e-12      # F/m
MU_0 = 1.25663706212e-6           # H/m
C_LIGHT = 299792458.0             # m/s, exact
T_NOMINAL_K = 300.0               # conventional SPICE "room temperature"


def thermal_voltage(temperature_k: float = T_NOMINAL_K) -> float:
    """V_T = kT/q.  At 300 K this is 25.85 mV and is the scale of every diode
    and junction-transistor equation we write."""
    return K_BOLTZMANN * temperature_k / Q_ELECTRON


# --------------------------------------------------------------------------
# numerics that every device equation needs
# --------------------------------------------------------------------------
def clamp(value: float, low: float, high: float) -> float:
    return low if value < low else high if value > high else value


def soft_exp(x: float, limit: float = 60.0) -> float:
    """exp() that cannot overflow.  Above ``limit`` we continue with the tangent
    line, which keeps the Jacobian finite while preserving value+derivative
    continuity at the breakpoint.  Every pn-junction equation goes through here.
    """
    if x > limit:
        e = math.exp(limit)
        return e * (1.0 + (x - limit))
    if x < -limit:
        return math.exp(-limit)
    return math.exp(x)


def soft_max(a: float, b: float, epsilon: float = 1e-9) -> tuple[float, float]:
    """Smooth-ish max of two values plus its derivative w.r.t. the larger one.

    Region boundaries in transistor models are discontinuous in the derivative;
    a tiny soft switch keeps Newton converging without measurably changing the
    physics.  Returns ``(value, weight)`` where ``weight`` selects the active
    derivative branch.
    """
    d = a - b
    if abs(d) <= epsilon:
        t = 0.5 + d / (2 * epsilon)
        return (a * t + b * (1 - t), t)
    return (a, 1.0) if d > 0 else (b, 0.0)
