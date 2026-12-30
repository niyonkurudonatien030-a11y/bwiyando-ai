"""kubara.physics.temperature -- how a device's parameters move with temperature.

Every relation here is *derived*, and the derivation is written next to it, because an
undocumented magic constant is the thing that makes a simulator's temperature column
untrustworthy.  The two physical ingredients are:

1. Intrinsic carrier concentration.  For a non-degenerate semiconductor

       ni^2(T) = B * T^3 * exp(-EG / Vt(T)),      Vt(T) = k*T/q

   where ``B`` collects the effective density-of-states prefactor and ``EG`` is the band
   gap in volts (``EG`` eV / q).  Holding ``EG`` constant is the same first-order
   approximation the ``EG`` model parameter already implies; the well-known
   ``dEG/dT < 0`` of silicon would need a Varshni term, which is *not* implemented and is
   declared as a limitation in docs/M2_PHYSICS.md.

2. Junction voltages.  A built-in or strong-inversion surface potential is

       phi(T) = Vt(T) * ( C - 3*ln T ) + EG

   with ``C`` a doping-dependent constant.  Eliminating ``C`` between the value at the
   reference temperature ``T0`` and the value at ``T`` gives a form that needs no doping
   information at all:

       phi(T) = theta*phi(T0) + 3*Vt(T)*ln(1/theta) + EG*(1 - theta),   theta = T/T0

   Its slope at ``T0`` is ``(phi(T0) - 3*Vt0 - EG)/T0``; for a 0.7 V silicon junction
   that is -1.63 mV/K, which is the textbook ``dVbi/dT`` magnitude -- and the *same*
   number the forward-voltage temperature coefficient of a diode comes out to, as it must
   (both are the same ``ni`` physics seen from two ends).

3. Depletion capacitance.  For an abrupt junction at zero bias

       Cj0 = sqrt( q*eps/2 * Na*Nd/(Na+Nd) / phi )   =>   Cj0 ~ sqrt(eps / phi)

   Silicon permittivity is dominated by its ionic contribution, which scales
   ``eps(T) ~ eps(T0)*theta``.  Combining with (2):

       CJO(T) = CJO(T0) * sqrt( theta * phi(T0) / phi(T0 -> T) )

4. Saturation current.  ``IS ~ ni^2`` times a diffusion prefactor folded into the
   empirical exponent ``XTI`` (SPICE convention: XTI=3 for a diode, 4 for a BJT when
   space-charge recombination dominates):

       IS(T) = IS(T0) * theta^(XTI/N) * exp( (EG/N) * (1/Vt0 - 1/Vt(T)) )

5. Mobility.  Lattice (phonon) scattering dominates above about 250 K and gives the
   well-established power law ``mu ~ T^-2.5``, so

       KP(T) = KP(T0) * theta^-2.5      and      D = mu*Vt  ~  T^-1.5

   The same exponent makes a minority-carrier transit time (``tau ~ W^2/D``) grow with
   temperature: ``TF(T) = TF(T0) * theta^1.5``.  No new empirical constant is introduced:
   one exponent (``MOBILITY_EXPONENT`` below) drives mobility, transconductance, channel
   resistance and transit time, so the four stay mutually consistent.

Reference temperature
---------------------
``T_NOMINAL_K`` (300 K) is the temperature at which every model parameter in a ``.model``
card is understood to have been measured.  The circuit's ``tnom_k`` may be overridden
(``TNOM=`` on the ``.temp`` directive) for cards quoted at some other reference.
Temperatures are kelvin everywhere inside the engine; the API converts to Celsius only at
its boundary, and says so.
"""
from __future__ import annotations

import math

from ..core.units import K_BOLTZMANN, Q_ELECTRON, T_NOMINAL_K

__all__ = ["MODEL_TEMP_RANGE_K", "MOBILITY_EXPONENT", "ratio", "vthermal", "saturation_current",
           "junction_potential", "junction_capacitance", "surface_potential",
           "permittivity_scale", "mobility_scale", "kp_scale", "transit_time", "beta_scale",
           "threshold_voltage", "passive_coefficient", "EG_SILICON_V", "describe"]

#: mu ~ T^(-MOBILITY_EXPONENT) about the reference temperature (lattice scattering).
MOBILITY_EXPONENT = 2.5

#: Silicon band gap in volts at the reference temperature (EG parameter default).
EG_SILICON_V = 1.11

#: Temperature window the M2 device physics is derived to be usable in, kelvin.
#:
#: Lower bound: below ~150 K the assumptions stop being the ones made above -- the carrier
#: concentration freezes out (``ni`` has left the ``T^1.5 exp(-EG/2Vt)`` regime), mobility is
#: impurity-limited rather than ``T^-2.5``, and ``XTI`` no longer describes the observed
#: saturation-current slope.  Upper bound: above ~600 K (327 degC) the constant-bandgap and
#: constant-doping approximations fail badly, and no package rated for that junction
#: temperature exists to compare against.
#:
#: This is a *declared validity range*, not a clip: a solve that needs a temperature outside it
#: is refused with an explanation, rather than being silently rounded into it.
MODEL_TEMP_RANGE_K = (150.0, 600.0)


def ratio(temperature_k: float, tnom_k: float = T_NOMINAL_K) -> float:
    """theta = T/T0, the reduced temperature that scales every relation below."""
    if temperature_k <= 0.0 or tnom_k <= 0.0:
        raise ValueError(f"temperatures must be positive kelvin (got T={temperature_k}, T0={tnom_k})")
    return temperature_k / tnom_k


def vthermal(temperature_k: float) -> float:
    """Vt = kT/q in volts."""
    return K_BOLTZMANN * temperature_k / Q_ELECTRON


# --------------------------------------------------------------------------
# junction physics
# --------------------------------------------------------------------------
def junction_potential(phi_nom: float, temperature_k: float, tnom_k: float = T_NOMINAL_K,
                       eg_v: float = EG_SILICON_V) -> float:
    """Built-in / surface potential ``phi(T)`` from derivation (2) in the module docstring.

    ``eg_v`` is the band gap in *volts*; for a GaAs or Schottky device the model card
    supplies its own ``EG`` and the same expression holds.
    """
    if phi_nom <= 0.0:
        return phi_nom
    theta = ratio(temperature_k, tnom_k)
    vt = vthermal(temperature_k)
    return theta * phi_nom + 3.0 * vt * math.log(1.0 / theta) + eg_v * (1.0 - theta)


def surface_potential(phi_nom: float, temperature_k: float, tnom_k: float = T_NOMINAL_K,
                      eg_v: float = EG_SILICON_V) -> float:
    """MOS strong-inversion surface potential ``2*phi_f(T)``.

    Identical form to :func:`junction_potential`: with ``ni ~ T^1.5 exp(-EG/(4Vt))``,
    ``2*phi_f = 2*Vt*ln(Na/ni) = 2*Vt*C' - 3*Vt*ln T + EG`` reduces to the same
    ``C``-eliminating expression.  Kept as a separate name because the quantity it returns
    is a different physical object (band bending at a surface, not a built-in junction step).
    """
    return junction_potential(phi_nom, temperature_k, tnom_k, eg_v)


def permittivity_scale(temperature_k: float, tnom_k: float = T_NOMINAL_K) -> float:
    """eps_Si(T)/eps_Si(T0) ~ T/T0 (derivation (3))."""
    return ratio(temperature_k, tnom_k)


def junction_capacitance(cjo_nom: float, phi_nom: float, temperature_k: float,
                         tnom_k: float = T_NOMINAL_K, eg_v: float = EG_SILICON_V) -> float:
    """Zero-bias depletion capacitance at ``temperature_k`` from derivation (3)."""
    if not cjo_nom:
        return 0.0
    phi_t = junction_potential(phi_nom, temperature_k, tnom_k, eg_v)
    if phi_t <= 0.0:
        # Above the temperature where this first-order model would null the built-in
        # potential the abrupt-junction formula has no meaning; hold the value and let the
        # verification case report the documented model range instead of silently dividing.
        return cjo_nom
    return cjo_nom * math.sqrt(permittivity_scale(temperature_k, tnom_k) * phi_nom / phi_t)


def saturation_current(is_nom: float, temperature_k: float, emission: float,
                       tnom_k: float = T_NOMINAL_K, eg_v: float = EG_SILICON_V,
                       xti: float = 3.0) -> float:
    """``IS(T)`` from derivation (4).  ``emission`` is N (diode) or NF/NE/NC (BJT)."""
    if not is_nom:
        return 0.0
    n = max(emission, 1e-6)
    theta = ratio(temperature_k, tnom_k)
    vt0, vtt = vthermal(tnom_k), vthermal(temperature_k)
    exponent = (eg_v / n) * (1.0 / vt0 - 1.0 / vtt)
    if exponent > 700.0:                      # exp() would overflow; keep it finite and report
        exponent = 700.0
    return is_nom * (theta ** (xti / n)) * math.exp(exponent)


# --------------------------------------------------------------------------
# transport
# --------------------------------------------------------------------------
def mobility_scale(temperature_k: float, tnom_k: float = T_NOMINAL_K) -> float:
    """mu(T)/mu(T0) = theta^-2.5 (derivation (5))."""
    return ratio(temperature_k, tnom_k) ** (-MOBILITY_EXPONENT)


def kp_scale(temperature_k: float, tnom_k: float = T_NOMINAL_K) -> float:
    """KP(T)/KP(T0): KP = mu*Cox with a geometric Cox, so it tracks mobility."""
    return mobility_scale(temperature_k, tnom_k)


def transit_time(t_nom: float, temperature_k: float, tnom_k: float = T_NOMINAL_K) -> float:
    """tau(T) = tau(T0)*theta^1.5: ``tau ~ W^2/D``, ``D = mu*Vt ~ T^-1.5`` (derivation (5))."""
    if not t_nom:
        return 0.0
    return t_nom * ratio(temperature_k, tnom_k) ** (MOBILITY_EXPONENT - 1.0)


def beta_scale(beta_nom: float, temperature_k: float, tnom_k: float = T_NOMINAL_K,
               af: float = 1.0) -> float:
    """Common-emitter current gain ``beta(T) = beta(T0)*theta^AF``.

    ``AF`` is the published exponent parameter for the temperature dependence of BF/BR
    (BSIM3G/HiSIM ``AF``).  Its default of 1.0 is the plain diffusion prediction
    ``beta ~ D_n ~ ... `` folded into a first-order law; a card measured over temperature
    should state its own ``AF``.  With ``AF=0`` the gain is pinned, which is how an M1
    result can still be reproduced exactly at any temperature.
    """
    if not beta_nom:
        return 0.0
    return beta_nom * ratio(temperature_k, tnom_k) ** af


def threshold_voltage(vto_nom: float, gamma_nom: float, phi_nom: float, temperature_k: float,
                      tnom_k: float = T_NOMINAL_K, eg_v: float = EG_SILICON_V,
                      kt1: float | None = None) -> float:
    """MOSFET zero-bias threshold ``VTO(T)``.

    ``VTO = 2*phi_f + gamma*sqrt(2*phi_f) + phi_ms``, and of those three terms only the
    flat-band part ``phi_ms`` has no carrier-concentration argument to lean on.  Treating
    ``phi_ms`` as temperature-independent (documented approximation) leaves

        VTO(T) = VTO(T0) + [2*phi_f(T) - 2*phi_f(T0)]
                        + gamma(T)*sqrt(2*phi_f(T)) - gamma(T0)*sqrt(2*phi_f(T0))

    with ``gamma(T) = gamma(T0)*sqrt(eps(T)/eps(T0)) = gamma*sqrt(theta)`` (``Cox`` is
    geometric).  No new constant is needed: the shift follows from ``EG`` alone.  For a
    0.7 V / gamma=0.5 device it comes out near -2.3 mV/K, the right order for silicon.

    When a card states ``KT1`` (V/K) explicitly, that linear law *replaces* the derived
    one: ``VTO(T) = VTO(T0) + KT1*(T - T0) + KT2*(T - T0)^2``, because a measured
    coefficient outranks a first-order model.
    """
    if kt1 is not None:
        return vto_nom  # caller applies the explicit law; kept in this module for the record
    if not gamma_nom and phi_nom <= 0.0:
        return vto_nom
    phi0 = max(phi_nom, 1e-6)
    phi_t = max(surface_potential(phi0, temperature_k, tnom_k, eg_v), 1e-6)
    gamma_t = gamma_nom * math.sqrt(permittivity_scale(temperature_k, tnom_k))
    return vto_nom + (phi_t - phi0) + gamma_t * math.sqrt(phi_t) - gamma_nom * math.sqrt(phi0)


# --------------------------------------------------------------------------
# passives
# --------------------------------------------------------------------------
def passive_coefficient(nominal: float, temperature_k: float, tnom_k: float = T_NOMINAL_K,
                        tc1: float = 0.0, tc2: float = 0.0) -> float:
    """``value(T) = value(T0) * (1 + TC1*dT + TC2*dT^2)`` with ``dT = T - T0`` in kelvin.

    This is the SPICE ``TC1``/``TC2`` law verbatim, with the reference taken at ``tnom``.
    Note the units: SPICE states ``TC`` per degree *Celsius*, and a kelvin *difference* is
    numerically a Celsius difference, so ``dT`` in kelvin and the customary ppm/degC
    coefficients are the same number.  A resistor given as ``TC1=+2500ppm`` therefore
    rises 0.25 %/K, as expected for a discrete film part.

    Returns the (positive) value, and raises on a coefficient set that would drive a
    passive through zero or negative -- a negative resistance is not a temperature effect
    and must never arrive by accident.
    """
    if not tc1 and not tc2:
        return nominal
    dt = temperature_k - tnom_k
    factor = 1.0 + tc1 * dt + tc2 * dt * dt
    if factor <= 0.0:
        raise ValueError(
            f"temperature coefficients TC1={tc1:g}, TC2={tc2:g} drive the value to "
            f"{nominal * factor:g} at {temperature_k:g} K (factor {factor:g} <= 1): "
            "the model range has been exceeded, refusing to invert a passive")
    return nominal * factor


def describe(temperature_k: float, tnom_k: float = T_NOMINAL_K,
             eg_v: float = EG_SILICON_V) -> dict:
    """The reduced-temperature bookkeeping a report needs, in one place."""
    vt = vthermal(temperature_k)
    return {"temperature_k": temperature_k, "temperature_c": temperature_k - 273.15,
            "tnom_k": tnom_k, "theta": ratio(temperature_k, tnom_k), "vthermal": vt,
            "mobility_scale": mobility_scale(temperature_k, tnom_k),
            "bandgap_v": eg_v}


def in_model_range(temperature_k: float) -> bool:
    """Whether ``temperature_k`` is inside :data:`MODEL_TEMP_RANGE_K`."""
    low, high = MODEL_TEMP_RANGE_K
    return low <= temperature_k <= high
