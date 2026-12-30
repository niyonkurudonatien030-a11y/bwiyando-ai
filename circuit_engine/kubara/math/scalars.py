"""kubara.math.scalars -- 1-D numerics used by the engines.

Contents
--------
``brent``           root of a scalar function (Brent's method: bisection safety
                    plus inverse-quadratic speed).
``bisection``       bracketed fallback that cannot diverge.
``newton_1d``       derivative-based refinement.
``derivative``      central / 5-point numerical differentiation.
``integrate``       composite Simpson + trapezoid.
``cumtrapz``        running integral (charge from current).
``linear_interp``, ``natural_cubic_spline``  waveform and datasheet interpolation.
``mean/std/correlation/linreg``  statistics for Monte-Carlo and noise work.

Why not just call a library
---------------------------
Because the platform's behaviour under stress -- bad brackets, discontinuous
functions, NaN sources -- has to be something we control and can explain.  Every
routine here is compared against an independent implementation in the test suite.
"""
from __future__ import annotations

import math

from ..core.errors import KubaraError

__all__ = [
    "brent", "bisection", "newton_1d", "derivative", "integrate", "cumtrapz",
    "linear_interp", "natural_cubic_spline", "mean", "stddev", "correlation",
    "linear_regression", "rms",
]

_TINY = 1e-300


def brent(f, lo: float, hi: float, *, tol: float = 1e-12, max_iter: int = 120) -> float:
    """Solve ``f(x) = 0`` on a bracketing interval.  Robust, super-linear."""
    flo, fhi = f(lo), f(hi)
    if flo == 0:
        return lo
    if fhi == 0:
        return hi
    if flo * fhi > 0:
        raise KubaraError(f"brent: [{lo}, {hi}] does not bracket a root ({flo:.3g}, {fhi:.3g})")
    if abs(flo) < abs(fhi):
        lo, hi, flo, fhi = hi, lo, fhi, flo
    c, fc = lo, flo
    d = e = hi
    mflag = True
    for _ in range(max_iter):
        if abs(fhi) < tol or abs(hi - lo) < tol * max(1.0, abs(hi)):
            return hi
        if flo != fhi and fhi != fc and flo != fc:
            # inverse quadratic interpolation
            s = (lo * fhi * fc / ((flo - fhi) * (flo - fc))
                 + hi * flo * fc / ((fhi - flo) * (fhi - fc))
                 + c * flo * fhi / ((fc - flo) * (fc - fhi)))
        else:
            s = hi - fhi * (hi - lo) / (fhi - flo if fhi != flo else _TINY)  # secant
        cond1 = not ((3 * lo + hi) / 4 < s < hi or hi < s < (3 * lo + hi) / 4)
        cond2 = mflag and abs(s - hi) >= abs(hi - c) / 2
        cond3 = (not mflag) and abs(s - hi) >= abs(c - d) / 2
        cond4 = mflag and abs(hi - c) < tol
        cond5 = (not mflag) and abs(c - d) < tol
        if cond1 or cond2 or cond3 or cond4 or cond5:
            s = (lo + hi) / 2
            mflag = True
        else:
            mflag = False
        fs = f(s)
        d, e = c, hi
        c, fc = hi, fhi
        if flo * fs < 0:
            hi, fhi = s, fs
        else:
            lo, flo = s, fs
        if abs(flo) < abs(fhi):
            lo, hi, flo, fhi = hi, lo, fhi, flo
    raise KubaraError(f"brent: no convergence in {max_iter} iterations")


def bisection(f, lo: float, hi: float, *, tol: float = 1e-12, max_iter: int = 200) -> float:
    flo, fhi = f(lo), f(hi)
    if flo * fhi > 0:
        raise KubaraError("bisection: interval does not bracket a root")
    for _ in range(max_iter):
        mid = (lo + hi) / 2
        fm = f(mid)
        if fm == 0 or (hi - lo) / 2 < tol * max(1.0, abs(mid)):
            return mid
        if flo * fm < 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    raise KubaraError("bisection: iteration limit reached")


def newton_1d(f, df, x0: float, *, tol: float = 1e-12, max_iter: int = 60) -> float:
    x = x0
    for _ in range(max_iter):
        fx = f(x)
        if abs(fx) < tol:
            return x
        d = df(x)
        if d == 0:
            raise KubaraError("newton_1d: zero derivative")
        step = fx / d
        x -= step
        if abs(step) < tol * max(1.0, abs(x)):
            return x
    raise KubaraError("newton_1d: iteration limit reached")


def derivative(f, x: float, *, order: int = 2, step: float | None = None) -> float:
    """Numerical first derivative.  ``order=2`` central (O(h^2)),
    ``order=4`` five-point (O(h^4))."""
    h = step if step is not None else max(abs(x), 1.0) * 1e-5
    if order == 2:
        return (f(x + h) - f(x - h)) / (2 * h)
    return (-f(x + 2 * h) + 8 * f(x + h) - 8 * f(x - h) + f(x - 2 * h)) / (12 * h)


def integrate(f, lo: float, hi: float, *, n: int = 1000, method: str = "simpson") -> float:
    """Composite quadrature.  Simpson needs an even panel count."""
    if n % 2 and method == "simpson":
        n += 1
    h = (hi - lo) / n
    if method == "trapezoid":
        acc = 0.5 * (f(lo) + f(hi))
        acc += sum(f(lo + i * h) for i in range(1, n))
        return acc * h
    acc = f(lo) + f(hi)
    for i in range(1, n):
        acc += f(lo + i * h) * (4 if i % 2 else 2)
    return acc * h / 3


def cumtrapz(xs: list[float], ys: list[float]) -> list[float]:
    """Running integral of ``ys`` over ``xs`` -- e.g. charge from current."""
    out = [0.0]
    for i in range(1, len(xs)):
        out.append(out[-1] + (xs[i] - xs[i - 1]) * (ys[i] + ys[i - 1]) / 2)
    return out


def linear_interp(xs: list[float], ys: list[float], x: float) -> float:
    """Piecewise-linear evaluation, the semantics of a SPICE ``PWL`` source."""
    if not xs or len(xs) != len(ys):
        raise KubaraError("linear_interp: xs and ys must be equally sized and non-empty")
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    lo, hi = 0, len(xs) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if xs[mid] <= x:
            lo = mid
        else:
            hi = mid
    span = xs[hi] - xs[lo]
    if span == 0:
        return ys[hi]
    return ys[lo] + (ys[hi] - ys[lo]) * (x - xs[lo]) / span


def natural_cubic_spline(xs: list[float], ys: list[float], x: float) -> float:
    """C2-continuous interpolation (natural end conditions).

    Used for datasheet curves where linear interpolation would create artificial
    kinks -- e.g. a MOSFET output-characteristic table.
    """
    n = len(xs)
    if n != len(ys) or n < 2:
        raise KubaraError("spline needs matching arrays of length >= 2")
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    if any(step <= 0 for step in h):
        raise KubaraError("spline: x values must be strictly increasing")
    if n == 2:                                    # a line is its own spline
        slope = (ys[1] - ys[0]) / h[0]
        return ys[0] + slope * (x - xs[0])
    # Thomas algorithm on the tridiagonal system for the second derivatives c[]
    ll = [1.0]
    mm = [0.5]
    zz = [0.0]
    for i in range(1, n - 1):
        ll.append(2 * (xs[i + 1] - xs[i - 1]) - h[i - 1] * mm[i - 1])
        mm.append(h[i] / ll[i])
        zz.append((3 / h[i] * (ys[i + 1] - ys[i]) - 3 / h[i - 1] * (ys[i] - ys[i - 1])
                   - h[i - 1] * zz[i - 1]) / ll[i])
    ll.append(1.0)
    mm.append(0.0)
    zz.append(0.0)
    c = [0.0] * n
    b = [0.0] * (n - 1)
    d = [0.0] * (n - 1)
    for j in range(n - 2, -1, -1):
        c[j] = zz[j] - mm[j] * c[j + 1]
        b[j] = (ys[j + 1] - ys[j]) / h[j] - h[j] * (c[j + 1] + 2 * c[j]) / 3
        d[j] = (c[j + 1] - c[j]) / (3 * h[j])

    if x >= xs[-1]:
        i = n - 2
    elif x <= xs[0]:
        i = 0
    else:
        lo, hi = 0, n - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if xs[mid] <= x:
                lo = mid
            else:
                hi = mid
        i = lo
    t = x - xs[i]
    return ys[i] + b[i] * t + c[i] * t * t + d[i] * t ** 3


# --------------------------------------------------------------------------
# statistics
# --------------------------------------------------------------------------
def mean(values) -> float:
    values = list(values)
    return sum(values) / len(values) if values else 0.0


def stddev(values, sample: bool = True) -> float:
    values = list(values)
    if len(values) < 2:
        return 0.0
    mu = mean(values)
    return math.sqrt(sum((v - mu) ** 2 for v in values) / (len(values) - (1 if sample else 0)))


def rms(values) -> float:
    values = list(values)
    return math.sqrt(sum(v * v for v in values) / len(values)) if values else 0.0


def correlation(a, b) -> float:
    a, b = list(a), list(b)
    if len(a) != len(b) or len(a) < 2:
        raise KubaraError("correlation needs equal-length series of >= 2 points")
    ma, mb = mean(a), mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return num / den if den else 0.0


def linear_regression(xs, ys) -> tuple[float, float, float]:
    """Return ``(slope, intercept, r_squared)`` by ordinary least squares."""
    xs, ys = list(xs), list(ys)
    n = len(xs)
    if n < 2 or n != len(ys):
        raise KubaraError("linear_regression needs >= 2 matching points")
    mx, my = mean(xs), mean(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    if sxx == 0:
        raise KubaraError("linear_regression: zero variance in x")
    slope = sxy / sxx
    intercept = my - slope * mx
    ss_tot = sum((y - my) ** 2 for y in ys)
    ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys))
    r2 = 1 - ss_res / ss_tot if ss_tot else 1.0
    return slope, intercept, r2
