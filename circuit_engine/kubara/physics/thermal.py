"""kubara.physics.thermal -- the thermal state a semiconductor (or passive) is allowed to have.

Scope, stated plainly
---------------------
This is a **lumped first-order** thermal model: each device gets a Thevenin-equivalent
thermal path (a resistance ``Rth`` in K/W to ambient, optionally in series with a single
lumped heat capacity ``Cth`` in J/K).  It gives junction temperature, thermal time constant,
self-heating operating point and electrothermal transient response.  It is *not* a 3-D
board/heat-spreader solver: distributed thermal impedance (the multi-pole ``Zth(t)`` curves
in a real datasheet) is not implemented, and the roadmap says so.

The three modes are kept formally distinct, because a report that blurs them is misleading:

``FIXED``     temperature is an input.  Devices use the temperature's electrical model;
              dissipation is *reported* but has no effect.  The self-heating numbers are the
              steady-state algebra of what the temperature *would* be.
``SWEEP``     temperature is a swept input: each point is an independent FIXED analysis while
              the electrical solution is carried forward as the starting guess.
``COUPLED``   temperature is a state variable.  ``Cth*dT/dt = P(T) - (T - Tamb)/Rth`` is
              solved together with the electrical network, so electrical power raises the
              temperature and the temperature changes the electrical parameters.  Only
              ``COUPLED`` may be described as electrothermal.

Integration, and why it is unconditionally stable
-------------------------------------------------
For the trapezoidal quadrature used by the electrical transient:

    Cth*(Tn - Tp)/h = 0.5*[(Pn - (Tn-Ta)/Rth) + (Pp - (Tp-Ta)/Rth)]

which is linear in ``Tn`` and solves in closed form

    k    = h/(2*Cth*Rth)
    Tn   = [Tp*(1 - k) + 2*k*Tamb + (h/(2*Cth))*(Pn + Pp)] / (1 + k)

for any ``h > 0``.  The pole is handled implicitly, so an arbitrarily large step cannot
diverge -- unlike an explicit ``T += h*Cth^-1*(...)`` update, which explodes for
``h > 2*Rth*Cth``.  The same expression gives the exact sensitivity the coupling iterations
need:

    dTn/dPn = (h/(2*Cth)) / (1 + k)

Convergence and divergence of the *coupled* problem
---------------------------------------------------
With temperature slaved to power, the electrical/thermal fixed point contracts only while

    |Rth * dP/dT| < 1                                   (steady state)
    |dTn/dPn * dP/dT| < 1                               (one transient step)

``dP/dT`` is the *effective* power-versus-temperature slope seen through the solved network,
so it is measured from the network solution rather than from a device equation.  When the
first condition fails there is no steady operating point: the device runs away, and the
solver says so with the measured gain instead of iterating 60 times and reporting a point.
This is the honest statement of the ``electrothermal`` capability -- it resolves stable bias
points and reports instability, it does not pretend to simulate an arc.
"""
from __future__ import annotations

import math

__all__ = ["ThermalMode", "ThermalPath", "runaway_gain"]


class ThermalMode:
    """Enumeration of the three documented thermal treatments."""

    FIXED = "fixed"
    SWEEP = "sweep"
    COUPLED = "coupled"


class ThermalPath:
    """One device's lumped thermal state: ``Rth``, ``Cth``, ambient, temperature."""

    __slots__ = ("owner", "rth_k_per_w", "cth_j_per_k", "ambient_k", "temperature_k",
                 "loss", "dissipated_w", "t_prev", "p_prev", "time_k")

    def __init__(self, owner: str, rth_k_per_w: float, cth_j_per_k: float = 0.0,
                 ambient_k: float = 300.0, temperature_k: float | None = None):
        if rth_k_per_w < 0 or not math.isfinite(rth_k_per_w):
            raise ValueError(f"{owner}: thermal resistance must be finite and >= 0 K/W "
                             f"(got {rth_k_per_w})")
        if cth_j_per_k < 0 or not math.isfinite(cth_j_per_k):
            raise ValueError(f"{owner}: thermal capacitance must be finite and >= 0 J/K "
                             f"(got {cth_j_per_k})")
        if ambient_k <= 0:
            raise ValueError(f"{owner}: ambient temperature must be positive kelvin")
        self.owner = owner
        self.rth_k_per_w = rth_k_per_w
        self.cth_j_per_k = cth_j_per_k
        self.ambient_k = ambient_k
        self.temperature_k = temperature_k if temperature_k is not None else ambient_k
        self.loss = 0.0            # watts conducted away in the last update, for the report
        self.dissipated_w = 0.0
        self.t_prev = self.temperature_k
        self.p_prev = 0.0
        self.time_k = 0.0

    # -- derived quantities -------------------------------------------------
    @property
    def time_constant_s(self) -> float:
        """``Rth*Cth`` in seconds -- the thermal lag the transient will show."""
        return self.rth_k_per_w * self.cth_j_per_k

    def steady_state(self, power_w: float) -> float:
        """``Tamb + P*Rth``: the temperature that would be reached after ~5 time constants."""
        if self.rth_k_per_w == 0.0:
            return self.ambient_k
        return self.ambient_k + power_w * self.rth_k_per_w

    def rise(self, power_w: float) -> float:
        return self.steady_state(power_w) - self.ambient_k

    # -- integration --------------------------------------------------------
    def step(self, power_w: float, h: float) -> tuple[float, float]:
        """Advance one trap step; returns ``(T_new, dT_new/dP_new)``.

        Both are needed: the second is the loop gain of the electrothermal coupling and is
        what decides whether the per-step fixed point converges at all.
        """
        if h <= 0.0:
            return self.temperature_k, 0.0
        if self.cth_j_per_k <= 0.0:
            # No heat capacity: the path is a pure algebraic resistor, instantaneous.
            new = self.steady_state(power_w)
            return new, self.rth_k_per_w
        k = h / (2.0 * self.cth_j_per_k * self.rth_k_per_w) if self.rth_k_per_w else 0.0
        src = (h / (2.0 * self.cth_j_per_k)) * (power_w + self.p_prev)
        # Tn(1+k) = Tp(1-k) + 2*k*Tamb + src   -- the ambient term comes from conduction at both
        # ends of the trapezoid, and forgetting it makes the steady state P*Rth above 0 K rather
        # than above ambient (caught by THR-K-01, which measures the whole heating curve).
        new = (self.t_prev * (1.0 - k) + 2.0 * k * self.ambient_k + src) / (1.0 + k) if k \
            else self.t_prev + src
        gain = (h / (2.0 * self.cth_j_per_k)) / (1.0 + k)
        self.loss = 0.5 * ((self.t_prev - self.ambient_k) / self.rth_k_per_w
                           + (new - self.ambient_k) / self.rth_k_per_w) if self.rth_k_per_w else 0.0
        return new, gain

    def commit(self, temperature_k: float, power_w: float) -> None:
        """Latch an accepted step into the path's history (mirrors the electrical devices)."""
        self.t_prev = temperature_k
        self.p_prev = power_w
        self.temperature_k = temperature_k

    # -- history participation for step rejection ---------------------------
    def history(self) -> tuple:
        return (self.t_prev, self.p_prev, self.temperature_k, self.dissipated_w, self.time_k)

    def restore(self, state: tuple) -> None:
        if state and len(state) == 5:
            self.t_prev, self.p_prev, self.temperature_k, self.dissipated_w, self.time_k = state

    def report(self, power_w: float = 0.0) -> dict:
        return {"owner": self.owner, "rth_k_per_w": self.rth_k_per_w,
                "cth_j_per_k": self.cth_j_per_k, "time_constant_s": self.time_constant_s,
                "ambient_k": self.ambient_k, "temperature_k": self.temperature_k,
                "temperature_c": self.temperature_k - 273.15,
                "rise_k": self.temperature_k - self.ambient_k,
                "dissipated_w": power_w or self.dissipated_w,
                "steady_state_k": self.steady_state(power_w or self.dissipated_w),
                "loss_w": self.loss}

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return (f"ThermalPath({self.owner}, Rth={self.rth_k_per_w:g}K/W, "
                f"Cth={self.cth_j_per_k:g}J/K, T={self.temperature_k:g}K)")


def runaway_gain(rth_k_per_w: float, dp_dt_w_per_k: float, h: float = 0.0,
                 cth_j_per_k: float = 0.0) -> float:
    """Loop gain of the temperature -> power -> temperature feedback.

    ``h = 0`` asks the steady-state question (``Rth*dP/dT``); a positive ``h`` asks it for one
    implicit trapezoidal step, using ``dT/dP`` from :meth:`ThermalPath.step`.  A value of 1 or
    more means the coupled iteration cannot converge -- the device is thermally unstable at
    that bias point.  Kept as a free function so a verification case can compute an expected
    gain without touching the solver.
    """
    if h <= 0.0 or cth_j_per_k <= 0.0:
        return rth_k_per_w * dp_dt_w_per_k
    k = h / (2.0 * cth_j_per_k * rth_k_per_w) if rth_k_per_w else 0.0
    dtdp = (h / (2.0 * cth_j_per_k)) / (1.0 + k)
    return dtdp * dp_dt_w_per_k
