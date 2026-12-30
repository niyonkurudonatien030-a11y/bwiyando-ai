"""kubara.physics.moscharge -- charge-conserved MOSFET terminal charges (level 1, quasi-static).

What this module implements, and why this particular partition
--------------------------------------------------------------
The MOSFET is modelled as four charge-carrying electrodes whose stored charges are
functions of ``(Vgs, Vds, Vbs)``.  Two families of models are in circulation:

* **Meyer's capacitances** -- assign the whole channel charge to the gate.  Simple, but the
  resulting 4x4 capacitance matrix is *not* symmetric and not current-conserving; a
  charge-based Meyer model injects or destroys charge at the source/drain during switching
  (Meyer 1964; the defect and its consequences are discussed in Ward 1983 and in Slotman &
  van Roermund).  It also gives a MOSFET switching loss that does not integrate to the
  correct gate charge.
* **Ward / quasi-Fermi (charge-conserved) partition** -- split the channel charge between
  source and drain by *where in the channel it physically sits*, so that
  ``QG + QD + QS + QB = 0`` holds identically and the capacitance matrix is symmetric.

Kubara implements the second.  The statement of the model, all of it derived below, is:

    Qch        = integral over the channel of the inversion charge
    QS, QD     = the quasi-Fermi split of Qch (source-weighted / drain-weighted)
    Qdep       = fixed depletion charge under the channel, assigned to the bulk
    QG         = -(Qch + Qdep)  + overlap charges
    QB         = +Qdep          - overlap charges - junction charges
    QD, QS    += drain/source junction (bulk) depletion charges with opposite sign

so the four terminal charges sum to zero **by construction**, to rounding only.

Derivation of the split (the long-channel, square-law, gradual-channel-approximation case)
------------------------------------------------------------------------------------------
Let ``U`` be the (smoothed) gate overdrive and ``v(x)`` the channel potential measured from
the source, so the mobile charge per unit area is ``q(x) = -Cox*(U - v(x))``.  Constant
drift current along the channel gives

    Id = mu*Cox*W*(U - v)*dv/dx        =>      x(v) = L*(U*v - v^2/2)/A,
                                                 A   = U*Vd - Vd^2/2

where ``Vd`` is the channel voltage at the drain end (``min(Vds, U)`` once the channel
pinches).  Note that ``dx/dv = L*(U - v)/A``, so the charge *per unit channel voltage* is

    q(v) = -(Cox*L/A)*(U - v)^2                                   ... (i)

The quasi-Fermi (Ward) partition weights each slice by how strongly it is coupled to the
source, ``(1 - x/L)``, and gives the remainder to the drain:

    QS = integral(0->Vd) q(v)*(1 - x(v)/L) dv      QD = Qch - QS   ... (ii)

which guarantees ``QS + QD = Qch`` exactly.  Two limits check the construction: at
``Vd -> 0`` the profile is uniform, ``x(v)/L`` is a good linear map, and ``QS = QD = Qch/2``
(terminal symmetry) (iii) at pinch, ``Vd = U``:  ``Qch = -(2/3)Cox*W*L*U``,
``QS = -(2/5)Cox*W*L*U``, ``QD = -(4/15)Cox*W*L*U``, i.e. one third of the stored inversion
charge sits beyond half the channel length -- these are the published saturated numbers and
:mod:`kubara.verify.references_charge` asserts them from closed-form, not from this code.

Carrying out the integrals (ii) with the substitution ``psi = Vd/U`` yields, after
cancelling the common ``psi^2`` factor so the expression stays regular at ``Vds = 0``,

    Qch = -Cox*W*L*U * (1 - psi + psi^2/3) / (1 - psi/2)
    QS  = -Cox*W*L*U * (1/2 - 2psi/3 + psi^2/3 - psi^3/15) / (1 - psi/2)^2
    QD  = Qch - QS

with the frozen values ``psi = 1`` in saturation.  Three properties of this closed form
matter for a transient solver and are true analytically:

1. ``psi -> 1``: ``dQch/dVds -> 0`` and ``dQS/dVds -> 0`` (both carry a factor ``(1-psi)``),
   so freezing at the pinch point is **C1 continuous** -- no capacitance step at the
   triode/saturation boundary, hence no step-function in ``dQ/dt`` when a device enters
   saturation mid-step.
2. ``psi`` is used with its *sign* (negative ``Vds`` is legal: the channel simply tilts the
   other way and the drain-side charge grows), so the model is analytic through
   ``Vds = 0`` and reproduces source/drain symmetry automatically.  No branch, no kink.
3. The expressions are polynomials divided by ``(1 - psi/2)^2``, which only vanishes at
   ``psi = 2`` -- outside the model's domain (``|psi| <= 1`` by construction in the
   forward direction, and bounded by the pinch clamp otherwise).

Weak inversion and smoothing
----------------------------
``U`` is a soft overdrive,``U = n*Vt*ln(1 + exp(Vgt/(n*Vt)))``: it equals ``Vgt`` to
exponentially small error above threshold and decays exponentially below it, so the charges
never need a region switch at ``Vgt = 0`` and their derivatives do not vanish there.  The
inversion fraction multiplying the depletion charge is

    f_inv = 1 - exp(-U/(n*Vt)) = logistic(Vgt/(n*Vt))

i.e. the depletion charge grows in with the same exponential law as the current model's
subthreshold tail -- the charge and the current are given the same weak-inversion physics.

Channel-length modulation
-------------------------
With ``LAMBDA > 0`` the inverted channel shortens: ``L_eff = L / (1 + LAMBDA*(Vds - U))``
for ``Vds > U`` and ``L`` otherwise.  This rational form (rather than ``L*(1-lam*dV)``) is
 chosen because its slope is *zero* at ``Vds = U``: the charge model stays C1 across the
 saturation boundary even with CLM on.  Charge is proportional to ``L_eff``, the clamp to
 ``[0, 1]`` of the factor means CLM can only ever *remove* channel charge, never negate it.

Explicitly NOT modelled here (declared, not hidden): velocity saturation, drain-induced
barrier lowering, accumulation charge below threshold (the substrate junction capacitors
CBS/CBD are the path for that charge in this level), gate-induced drain leakage, quantum
inversion-layer centroid correction to ``Tox``, and non-quasi-static (NQS) distributed
channel effects.  Section "limitations" of docs/M2_PHYSICS.md repeats this with the
frequency range over which the quasi-static assumption holds.
"""
from __future__ import annotations

import math

from ..math.dual import Dual, constant

__all__ = ["soft_overdrive", "split_functions", "intrinsic_charges", "overlap_charge"]


def soft_overdrive(vgt, n_vt, n: int = 1) -> Dual:
    """``U = n*Vt*ln(1 + exp(Vgt/(n*Vt)))`` -- the smoothed gate overdrive, as a ``Dual``.

    ``n_vt`` may itself be a ``Dual`` -- and in the device it *is*, because the swing factor
    ``n = 1 + GAMMA/(2*sqrt(2*phi_f - Vbs))`` depends on the bulk bias.  Treating it as a plain
    float was a genuine defect caught by ``CHG-M-04``: the gate-to-body trans-capacitance then
    dropped the ``d(n*Vt)/dVbs`` term, and the analytic matrix disagreed with a finite difference
    of the device's own charge by 0.3 % in weak inversion -- precisely the region where a
    subthreshold design margin is read off.

    Asymptotics, which the verification suite measures rather than assumes:

    * ``Vgt >> n*Vt``:  ``U = Vgt + n*Vt*exp(-Vgt/(n*Vt))`` -- the ideal overdrive to better than
      1e-15 relative, so the strong-inversion charge limits stay exactly the textbook forms;
    * ``Vgt << 0``:     ``U -> n*Vt*exp(Vgt/(n*Vt))`` -- exponentially small stored charge, with
      ``dU/dVgt`` shrinking by the same factor, so the gate capacitance collapses in weak
      inversion the way a real device's does;
    * everywhere: value and first derivatives are continuous; no region switch is involved.

    The exponential is clamped along its own tangent above 40 so a large Newton overshoot cannot
    produce ``inf``, and the underflow branch below -40 is written out because a clamped ``exp``
    there would return an exact zero and lose the subthreshold slope.
    """
    nv = Dual.of(n_vt, n)
    v = Dual.of(vgt, n)
    if nv.x <= 0.0:
        raise ValueError("soft_overdrive needs a positive n*Vt")
    s = v / nv
    if s.x > 40.0:
        # ln(1+e^s) = s + ln(1+e^-s): the correction is below 5e-17, so U = Vgt + n*Vt*e^-40
        return v + nv * constant(math.exp(-40.0), n)
    if s.x < -40.0:
        e = math.exp(s.x)                        # exp_clamped would return an exact 0 here
        exp_dual = Dual(e, tuple(e * g for g in s.g))
        return nv * exp_dual
    return nv * (constant(1.0, n) + s.exp()).log()


def split_functions(psi):
    """``(S_ch, S_qs)`` such that ``Qch = -Cox*W*L*U*S_ch`` and ``QS = -Cox*W*L*U*S_qs``.

    ``psi`` is the (dimensionless, signed, pinch-clamped) drain-to-overdrive ratio.  Both
    returned ``Dual``s carry ``d/d(psi)``, which the caller chains onto ``Vds`` and ``U``.

    S_ch = (1 - p + p^2/3) / (1 - p/2)
    S_qs = (1/2 - 2p/3 + p^2/3 - p^3/15) / (1 - p/2)^2

    The polynomials are the evaluated forms of the integrals (i)/(ii) in the module
    docstring, with ``psi^2`` cancelled so ``psi = 0`` gives ``S_ch = 1`` (uniform channel
    charge of ``Cox*U`` per unit area) and ``S_qs = 1/2`` (terminal symmetry) exactly.
    """
    p = psi if isinstance(psi, Dual) else constant(float(psi), 1)
    n = len(p.g)
    half = 1.0 - p * 0.5
    s_ch = (constant(1.0, n) - p + (p * p) / 3.0) / half
    qs_num = constant(0.5, n) - p * (2.0 / 3.0) + (p * p) / 3.0 - (p * p * p) / 15.0
    s_qs = qs_num / (half * half)
    return s_ch, s_qs


def inversion_fraction(vgt, n_vt: float, n: int = 1) -> Dual:
    """``f_inv = logistic(Vgt/(n*Vt))``: 1 in strong inversion, ``exp(Vgt/nVt)`` below."""
    v = Dual.of(vgt, n)
    return (Dual.of(vgt, n) / n_vt).logistic()


def intrinsic_charges(vgs, vds, vbs, *, vto: float, gamma: float, two_phi: float,
                      cox: float, w: float, lam: float, area: float, thermal_voltage: float,
                      n_vt=None, n: int = 3) -> dict:
    """Intrinsic terminal charges ``QG, QD, QS, QB`` with exact gradients.

    Parameters
    ----------
    vgs, vds, vbs : ``Dual`` node-voltage differences in the device's *internal*
        (n-channel) frame, with ``n = 3`` partials ordered ``(vgs, vds, vbs)``.
    vto    : zero-bias threshold at the device's temperature, volts.
    gamma  : body-effect coefficient, V/sqrt(V) (already temperature-scaled).
    two_phi: surface potential ``2*phi_f``, volts (temperature-scaled).
    cox    : gate-oxide capacitance per unit **area**, F/m^2.
    w, area: channel width in m and ``W*L`` in m^2 from the caller; length is taken as
             ``area / w`` so the caller's own W/L convention stays in one place.
    lam    : channel-length-modulation coefficient, 1/V (0 disables the length factor).
    n_vt   : ``n*Vt``, the weak-inversion slope voltage (n = subthreshold swing factor).

    Returns a dict of ``Dual`` charges plus plain diagnostic scalars.  The four charges
    sum to zero identically: ``QG`` is computed as ``-(Qch + Qdep)`` and ``QB`` as
    ``+Qdep`` while ``QS + QD`` is ``Qch`` by the partition's construction.
    """
    g = (vgs, vds, vbs)
    for i, value in enumerate(g):
        if len(value.g) != n:
            raise ValueError(f"intrinsic_charges expects arity {n} duals")
    # -- threshold with body effect, differentiating through Vbs ------------------
    root = (constant(max(two_phi, 1e-6), n) - vbs).sqrt(1e-9)
    ref = math.sqrt(max(two_phi, 1e-6))
    vt_local = constant(vto + (0.0 if not gamma else -gamma * ref), n) + constant(gamma, n) * root
    vgt = vgs - vt_local
    # Swing factor as a Dual: n*Vt = Vt*(1 + GAMMA/(2*sqrt(2*phi_f - Vbs))).  Carrying its own
    # gradient is required for the body trans-capacitances to be exact.
    if n_vt is None:
        n_vt = constant(thermal_voltage, n) * (constant(1.0, n)
                                               + constant(gamma / 2.0, n) / root)
    # -- smoothed overdrive and the pinch-clamped drain ratio --------------------
    u = soft_overdrive(vgt, n_vt, n)
    length = (area / w) if w else 0.0
    over = max(lam, 0.0) * max(vds.x - u.x, 0.0)
    if u.x <= 1e-9:
        # No inversion layer at all (deep weak inversion): the split ratio is undefined, but
        # every charge that uses it carries the factor U, so pinning psi = 0 gives the correct
        # vanishing limit without ever forming 0/0.
        psi = constant(0.0, n)
    elif vds.x >= u.x:
        psi = constant(1.0, n)                       # frozen: dpsi/dnode = 0
    else:
        psi = vds / u
    s_ch, s_qs = split_functions(psi)
    # -- channel-length modulation reduces the inverted area ----------------------
    if over > 0.0:
        l_factor = constant(1.0, n) / (constant(1.0, n) + constant(max(lam, 0.0), n) * (vds - u))
    else:
        l_factor = constant(1.0, n)
    quantum = constant(-cox * area, n) * u * l_factor
    qch = quantum * s_ch
    qs = quantum * s_qs
    qd = qch - qs
    # -- depletion charge, scaled by the same exponential that gives tail current --
    f_inv = inversion_fraction(vgt, n_vt, n)
    root_b = root
    qdep = (constant(-cox * area, n) * constant(gamma, n) * root_b) * f_inv
    qg = -qch - qdep
    qb = qdep
    return {"qg": qg, "qd": qd, "qs": qs, "qb": qb,
            "qch": qch, "qdep": qdep, "u": u, "vgt": vgt, "vt": vt_local,
            "psi": psi.x, "f_inv": f_inv.x, "l_factor": l_factor.x,
            "cox": cox, "length": length, "s_ch": s_ch.x,
            "s_qs": s_qs.x, "s_qd": (s_ch - s_qs).x}


def overlap_charge(node_a, node_b, capacitance: float, n: int) -> Dual:
    """Linear two-terminal charge ``C*(va - vb)`` on electrode ``a`` (``-`` on ``b``).

    Overlap and junction capacitors are geometric/2-terminal, so they are stamped as exact
    charge *pairs*, which is why they cannot break conservation no matter what their value.
    """
    return constant(capacitance, n) * (node_a - node_b)
