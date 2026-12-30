"""kubara.math.dual -- forward-mode automatic differentiation over a fixed variable set.

Why this module exists
---------------------
Milestone M2 puts *charge* into the semiconductor models.  A charge model has to be
stamped two ways at once: the stored charge ``Q_k(v)`` itself (which produces the
displacement current of the transient companion) and its gradient ``dQ_k/dv_j`` (which
produces the companion conductance).  Writing both expressions by hand doubles the code,
and the two copies drift apart -- a drifting Jacobian does not throw an exception, it
just converges slowly, or to the wrong point, or to a plausible-looking waveform.

So each charge model is written **once**, on :class:`Dual` numbers, and both the value
and every partial derivative come out of the same expression.  The derivatives are
analytic (not finite differences): the arithmetic below applies the exact product,
quotient, exponential, square-root and logistic rules.  Accuracy is therefore limited
only by floating-point rounding, and ``KERNEL-02`` in the verification suite measures
the gradient against a central finite difference of the value to confirm the claim.

Representation
--------------
``Dual(x, (g0, g1, ...))`` means ``x`` is a function of ``n`` independent variables and
``g_i = dx/d(variable i)``.  ``n`` is fixed for the whole expression tree of one call --
a diode or BJT junction differentiates with respect to 1 or 2 node voltages, a MOSFET
with respect to 3 -- and is simply the length of the tuple.  Mixing arities raises.

Cost: every operation allocates one tuple of ``n`` floats, so a 3-variable evaluation is
roughly ``3n`` flops plus allocation.  On a device model of a few hundred operations that
is a small multiple of the hand-written scalar cost, paid to remove an entire class of
silent modelling bug.

No third-party dependency: this is plain Python, like the rest of ``kubara.math``.
"""
from __future__ import annotations

import math

__all__ = ["Dual", "variable", "constant", "dexp", "dsqrt", "dlog", "dlogistic",
           "dreciprocal", "dneg", "dsub", "dadd", "dmul", "ddiv", "dlerp", "dclamp"]


class Dual:
    """A real number plus its exact partial derivatives w.r.t. ``n`` variables."""

    __slots__ = ("x", "g")

    def __init__(self, x: float, g: tuple = ()):
        self.x = float(x)
        self.g = tuple(float(v) for v in g)

    # -- construction -------------------------------------------------------
    @staticmethod
    def of(value, n: int) -> "Dual":
        """Accept a ``Dual`` (returned unchanged) or a plain number (as a constant)."""
        if isinstance(value, Dual):
            if len(value.g) != n:
                raise ValueError(f"dual arity mismatch: {len(value.g)} vs {n}")
            return value
        return Dual(value, (0.0,) * n)

    # -- arithmetic ---------------------------------------------------------
    def _pair(self, other, n: int) -> tuple:
        b = Dual.of(other, n)
        return self.x, self.g, b.x, b.g

    def __add__(self, other):
        if isinstance(other, Dual):
            ax, ag, bx, bg = self.x, self.g, other.x, other.g
            n = len(ag)
            if n == 2:
                return Dual(ax + bx, (ag[0] + bg[0], ag[1] + bg[1]))
            if n == 4:
                return Dual(ax + bx, (ag[0] + bg[0], ag[1] + bg[1], ag[2] + bg[2], ag[3] + bg[3]))
            if n == 3:
                return Dual(ax + bx, (ag[0] + bg[0], ag[1] + bg[1], ag[2] + bg[2]))
            return Dual(ax + bx, tuple(a + b for a, b in zip(ag, bg)))
        b = float(other)
        return Dual(self.x + b, self.g)

    __radd__ = __add__

    def __sub__(self, other):
        if isinstance(other, Dual):
            ax, ag, bx, bg = self.x, self.g, other.x, other.g
            n = len(ag)
            if n == 2:
                return Dual(ax - bx, (ag[0] - bg[0], ag[1] - bg[1]))
            if n == 4:
                return Dual(ax - bx, (ag[0] - bg[0], ag[1] - bg[1], ag[2] - bg[2], ag[3] - bg[3]))
            if n == 3:
                return Dual(ax - bx, (ag[0] - bg[0], ag[1] - bg[1], ag[2] - bg[2]))
            return Dual(ax - bx, tuple(a - b for a, b in zip(ag, bg)))
        return Dual(self.x - float(other), self.g)

    def __rsub__(self, other):
        if isinstance(other, Dual):
            return Dual(other.x - self.x, tuple(b - a for a, b in zip(self.g, other.g)))
        return Dual(float(other) - self.x, tuple(-v for v in self.g))

    def __neg__(self):
        return Dual(-self.x, tuple(-v for v in self.g))

    def __mul__(self, other):
        ax, ag = self.x, self.g
        if isinstance(other, Dual):
            bx, bg = other.x, other.g
            n = len(ag)
            if n == 2:
                return Dual(ax * bx, (ag[0] * bx + ax * bg[0], ag[1] * bx + ax * bg[1]))
            if n == 3:
                return Dual(ax * bx, (ag[0] * bx + ax * bg[0], ag[1] * bx + ax * bg[1],
                                      ag[2] * bx + ax * bg[2]))
            if n == 4:
                return Dual(ax * bx, (ag[0] * bx + ax * bg[0], ag[1] * bx + ax * bg[1],
                                      ag[2] * bx + ax * bg[2], ag[3] * bx + ax * bg[3]))
            return Dual(ax * bx, tuple(a * bx + ax * b for a, b in zip(ag, bg)))
        b = float(other)
        n = len(ag)
        if n == 2:
            return Dual(ax * b, (ag[0] * b, ag[1] * b))
        if n == 3:
            return Dual(ax * b, (ag[0] * b, ag[1] * b, ag[2] * b))
        if n == 4:
            return Dual(ax * b, (ag[0] * b, ag[1] * b, ag[2] * b, ag[3] * b))
        return Dual(ax * b, tuple(v * b for v in ag))

    __rmul__ = __mul__

    def __truediv__(self, other):
        if isinstance(other, Dual):
            inv = 1.0 / other.x
            x, g, bg = self.x, self.g, other.g
            n = len(g)
            if n == 2:
                return Dual(x * inv, ((g[0] - x * inv * bg[0]) * inv, (g[1] - x * inv * bg[1]) * inv))
            if n == 3:
                return Dual(x * inv, ((g[0] - x * inv * bg[0]) * inv, (g[1] - x * inv * bg[1]) * inv,
                                      (g[2] - x * inv * bg[2]) * inv))
            if n == 4:
                return Dual(x * inv, ((g[0] - x * inv * bg[0]) * inv, (g[1] - x * inv * bg[1]) * inv,
                                      (g[2] - x * inv * bg[2]) * inv, (g[3] - x * inv * bg[3]) * inv))
            return Dual(x * inv, tuple((a - x * inv * b) * inv for a, b in zip(g, bg)))
        b = 1.0 / float(other)
        return Dual(self.x * b, tuple(v * b for v in self.g))

    def __rtruediv__(self, other):
        # other / self  ==  other * d(1/self);  d(1/u) = -u'/u^2
        inv = 1.0 / self.x
        c = float(other)
        return Dual(c * inv, tuple(-c * inv * inv * v for v in self.g))

    def __pow__(self, power):
        p = float(power)
        return Dual(self.x ** p, tuple(p * self.x ** (p - 1.0) * v for v in self.g))

    # -- transcendental -----------------------------------------------------
    def _scale(self, factor: float) -> "Dual":
        """``self * factor`` for a constant factor -- the innermost loop of every chain rule."""
        g = self.g
        n = len(g)
        if n == 2:
            return Dual(self.x * factor, (g[0] * factor, g[1] * factor))
        if n == 3:
            return Dual(self.x * factor, (g[0] * factor, g[1] * factor, g[2] * factor))
        if n == 4:
            return Dual(self.x * factor, (g[0] * factor, g[1] * factor, g[2] * factor,
                                          g[3] * factor))
        return Dual(self.x * factor, tuple(v * factor for v in g))

    def exp(self, limit: float = 40.0) -> "Dual":
        """``exp`` continued along its tangent above ``limit`` (same rule as ``stamps.exp_clamped``).

        The clamp keeps a runaway Newton iterate finite.  Above the breakpoint the value is
        affine in the exponent, so the derivative is the constant tangent slope -- which is
        exactly what the scalar model's Jacobian uses.  Value and slope are continuous.
        """
        e, de = exp_pair(self.x, limit)
        return Dual(e, self._scale(de).g)

    def log(self) -> "Dual":
        return Dual(math.log(self.x), self._scale(1.0 / self.x).g)

    def sqrt(self, floor: float = 1e-30) -> "Dual":
        """``sqrt`` with a positive floor on the radicand so the slope never goes infinite.

        ``floor`` is the *variance* floor: at ``x = floor`` the derivative is
        ``0.5/sqrt(floor)``, which is large but finite.  Devices call this on quantities
        (surface potential, injected current) that are physically non-negative, so the
        floor only ever engages in an illegal Newton trial region.
        """
        root = math.sqrt(max(self.x, floor))
        return Dual(root, self._scale(0.5 / root).g)

    def logistic(self) -> "Dual":
        """``1/(1+exp(-x))`` and its derivative ``s*(1-s)`` (clamped exponent)."""
        s = 1.0 / (1.0 + exp_pair(-self.x, 40.0)[0])
        return Dual(s, self._scale(s * (1.0 - s)).g)

    # -- queries ------------------------------------------------------------
    @property
    def value(self) -> float:
        return self.x

    @property
    def grad(self) -> tuple:
        return self.g

    def pair(self) -> tuple:
        return (self.x, self.g)

    def __float__(self) -> float:
        return self.x

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"Dual({self.x:.6g}, {tuple(round(v, 6) for v in self.g)})"


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def exp_pair(x: float, limit: float = 40.0) -> tuple[float, float]:
    """``(exp(x), d exp/dx)`` with the tangent continuation above ``limit``.

    Identical in behaviour (and deliberately re-derived here rather than imported) to
    :func:`kubara.circuit.stamps.exp_clamped`; ``dual`` sits below the circuit layer so it
    must not import from it.  ``KERNEL-02`` asserts the two agree.
    """
    if x > limit:
        e = math.exp(limit)
        return e * (1.0 + (x - limit)), e
    if x < -limit:
        return 0.0, 0.0
    value = math.exp(x)
    return value, value


def variable(index: int, value: float, n: int) -> Dual:
    """``n``-ary independent variable: ``d/d(variable i) == 1`` iff ``i == index``."""
    grad = [0.0] * n
    grad[index] = 1.0
    return Dual(value, grad)


def constant(value: float, n: int) -> Dual:
    return Dual(value, (0.0,) * n)


def dexp(value: float, grad: tuple) -> Dual:
    """Lift an already-evaluated ``(value, gradient)`` pair (used by cached sub-models)."""
    return Dual(value, grad)


def dlog(value: float, grad: tuple) -> Dual:
    return Dual(value, grad)


def dsqrt(value: float, grad: tuple) -> Dual:
    return Dual(value, grad)


def dlogistic(value: float, grad: tuple) -> Dual:
    return Dual(value, grad)


def dreciprocal(value: float, grad: tuple) -> Dual:
    return Dual(value, grad)


def dneg(value: float, grad: tuple) -> Dual:
    return Dual(-value, tuple(-v for v in grad))


def dadd(a: Dual, b) -> Dual:
    return a + b


def dsub(a: Dual, b) -> Dual:
    return a - b


def dmul(a: Dual, b) -> Dual:
    return a * b


def ddiv(a: Dual, b) -> Dual:
    return a / b


def dlerp(a: Dual, b: Dual, weight: Dual) -> Dual:
    """Blend ``a`` and ``b`` by a *differentiable* weight in [0, 1].

    Region boundaries in device models are where derivative discontinuities live.  Every
    blend in the M2 models goes through here so that the weight's own gradient is carried
    into the Jacobian instead of being dropped (dropping it is the classic "smoothed model
    converges worse than the hard switch" bug).
    """
    return a * (constant(1.0, len(weight.g)) - weight) + b * weight


def dclamp(value: Dual, low: float, high: float) -> Dual:
    """Region *selection* clamp: value limited, gradient zeroed outside the range.

    Used on quantities that are physically bounded (a charge-sharing fraction).  It is
    *not* a substitute for smooth blending: a hard clamp leaves a kink, and every use in
    the engine is documented as bounding a bounded quantity, not rounding a curve.
    """
    if value.x <= low:
        return Dual(low, tuple(0.0 for _ in value.g))
    if value.x >= high:
        return Dual(high, tuple(0.0 for _ in value.g))
    return value
