"""kubara.physics.junction -- one implementation of pn-junction charge, used everywhere.

Definition and sign convention
------------------------------
For a junction with ``v`` measured **p-side minus n-side**, the charge stored on the p
electrode is

    Qj(v) = integral( C(v') dv', 0 -> v )        C(v) = CJO * (1 - v/phi)^-M

and the n electrode carries ``-Qj(v)``.  Because the charge is *defined as the integral of
the capacitance*, the derivative ``dQj/dv`` **is** the capacitance -- that identity is not
assumed anywhere, it is what :mod:`kubara.verify.references_charge` measures by quadrature
(its own independent summation of ``C(v)``) and what ``KERNEL-02`` measures against a
central finite difference.  Getting this pair inconsistent is the single most common way a
hand-written charge model stops conserving charge.

Closed form for the integral (0 <= M < 1)
-----------------------------------------
    Qj(v) = CJO*phi/(1-M) * ( 1 - (1 - v/phi)^(1-M) )

Verification: ``dQj/dv = CJO*phi/(1-M) * (1-M)*(1-v/phi)^-M * (1/phi) = CJO*(1-v/phi)^-M`` --
exact, no approximation.  ``M = 1`` is the logarithmic limit handled on its own branch.

Forward-bias breakpoint (the ``FC`` law)
----------------------------------------
``(1 - v/phi)^-M`` diverges at ``v = phi``.  The published SPICE remedy, which is what the
``FC`` parameter means, is to continue the *capacitance* above the knee
``v_k = phi*(1 - FC)`` with its own tangent, i.e.

    C(v) = Ck + C'k*(v - v_k)          for v > v_k
    Q(v) = Qk + Ck*(v - v_k) + C'k*(v - v_k)^2 / 2

so ``Q`` is continuous in value *and slope* at the knee.  A C0 capacitance (a hard step in
``C``) shows up in a transient as a spike in ``d2Q/dt2`` that the error controller pays for
in rejected steps; the quadratic is free.

Model range: the tangent continuation is only meaningful up to roughly the built-in
potential, where the exponential injection term takes over physically.  Beyond that the
capacitance keeps growing linearly and over-states a real device.  Stated, not hidden --
see docs/M2_PHYSICS.md "documented limitations".
"""
from __future__ import annotations

import math

from ..math.dual import Dual, constant

__all__ = ["depletion_charge", "depletion_capacitance", "charge_pair", "RADICAND_FLOOR"]

#: Floor on ``(1 - v/phi)``.  A Newton iterate may walk past the built-in potential; the
#: floor keeps the model finite there and carries a zero gradient through the floor
#: (dclamp semantics), so the ill-defined region can never *create* charge.
RADICAND_FLOOR = 1e-9


def depletion_charge(v, cjo: float, phi: float, m: float, fc: float,
                     n: int | None = None) -> Dual:
    """Junction charge ``Qj(v)`` on the p electrode, as a ``Dual`` in ``v``.

    ``v`` may be a plain float (``n`` then gives the arity of the surrounding expression,
    default 1) or a :class:`Dual`.  ``.x`` is coulombs, ``.g`` is ``C(v) * dv/d(variables)``.
    """
    base = Dual.of(v, n if n is not None else 1)
    n = len(base.g)
    v = base
    if not cjo or phi <= 0.0:
        return constant(0.0, n)
    if not (0.0 <= m <= 1.0) or not (0.0 < fc <= 0.9999):
        # Refuse rather than clip: a grading coefficient outside [0,1] has no closed-form
        # integral here and an FC outside (0,1) has no knee.  models.py enforces the same
        # range at the parameter level, so reaching this line means a hand-built device.
        raise ValueError(f"junction charge needs 0<=M<=1 and 0<FC<=0.9999 (got M={m}, FC={fc})")
    phi = max(phi, 1e-6)
    knee = phi * (1.0 - fc)
    zero_g = tuple(0.0 for _ in v.g)
    if v.x <= knee:
        factor = Dual(1.0 - v.x / phi, tuple(-g / phi for g in v.g))
        if factor.x <= RADICAND_FLOOR:
            factor = Dual(RADICAND_FLOOR, zero_g)
        if m == 1.0:
            return constant(-cjo * phi, n) * factor.log()
        return constant(cjo * phi / (1.0 - m), n) * (constant(1.0, n) - factor ** (1.0 - m))
    f = max(fc, RADICAND_FLOOR)
    cap_k = cjo * f ** (-m)
    q_k = (cjo * phi / (1.0 - m) * (1.0 - f ** (1.0 - m)) if m < 1.0
           else cjo * phi * math.log(1.0 / f))
    dcap = cjo * m / phi * f ** (-m - 1.0)
    dv = v - constant(knee, n)
    return (constant(q_k, n) + constant(cap_k, n) * dv
            + constant(0.5 * dcap, n) * dv * dv)


def depletion_capacitance(v: float, cjo: float, phi: float, m: float, fc: float) -> float:
    """``C(v) = dQj/dv`` in plain arithmetic (the AC audit path and the reference side)."""
    if not cjo or phi <= 0.0:
        return 0.0
    if not (0.0 <= m <= 1.0) or not (0.0 < fc <= 0.9999):
        raise ValueError(f"junction capacitance needs 0<=M<=1 and 0<FC<=0.9999 (got {m}, {fc})")
    phi = max(phi, 1e-6)
    knee = phi * (1.0 - fc)
    if v <= knee:
        return cjo * max(1.0 - v / phi, RADICAND_FLOOR) ** (-m)
    f = max(fc, RADICAND_FLOOR)
    return cjo * f ** (-m) + cjo * m / phi * f ** (-m - 1.0) * (v - knee)


def charge_pair(q: float):
    """``(+q`` on the p terminal, ``-q`` on the n terminal)``: the conserving pair."""
    return q, -q
