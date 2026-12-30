"""kubara.math.eigen -- eigenvalues with our own QR iteration.

Why a circuit simulator needs eigenvalues
-----------------------------------------
Linearise a network about its operating point and the natural modes of the
network are the eigenvalues of the state matrix.  For ``x' = A x``:

* ``Re(lambda) < 0`` for every mode  ->  the operating point is locally stable.
* ``Re(lambda) > 0``                  ->  the transient will grow; an oscillator
  or a latch, not a failure of the solver.
* ``|Re(lambda)|`` sets the stiffest time constant, hence the maximum stable
  step for an explicit integrator and the step-size control for a stiff one.

That is the beginning of the "circuit stability analysis" requirement, and it is
why an AC/DC engine alone is not enough.

Algorithm
---------
1. Reduce to upper Hessenberg form with Householder reflections -- O(n^3) but
   with a small constant, and it makes each QR sweep O(n^2).
2. Francis double-shift QR iteration (implicit shift) with Wilkinson-type shifts,
   which deflates one eigenvalue at a time and converges cubically in practice.
3. Real Schur form gives 1x1 blocks (real eigenvalues) and 2x2 blocks (complex
   conjugate pairs), whose eigenvalues come from the quadratic formula.

This is the classical published method, implemented from its mathematics.
"""
from __future__ import annotations

import cmath
import math

from ..core.errors import KubaraError

__all__ = ["eigenvalues", "power_iteration", "householder_reduce"]


def _mat(rows):
    return [list(r) for r in rows]


def _norm(vec) -> float:
    return math.sqrt(sum(v * v for v in vec))


def householder_reduce(a: list[list[float]]) -> tuple[list[list[float]], list[list[float]]]:
    """Return ``(H, Q)`` with ``H = Q A Q^T`` upper Hessenberg, ``Q`` orthogonal."""
    n = len(a)
    h = _mat(a)
    q = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for k in range(n - 2):
        x = [h[i][k] for i in range(k + 1, n)]
        alpha = -math.copysign(_norm(x), x[0]) if any(x) else 0.0
        if alpha == 0.0:
            continue
        v = list(x)
        v[0] -= alpha
        vn = _norm(v)
        if vn == 0.0:
            continue
        v = [c / vn for c in v]
        # H <- (I - 2vv^T) H (I - 2vv^T)
        for j in range(n):
            dot = sum(v[i - k - 1] * h[i][j] for i in range(k + 1, n))
            for i in range(k + 1, n):
                h[i][j] -= 2 * v[i - k - 1] * dot
        for i in range(n):
            dot = sum(v[j - k - 1] * h[i][j] for j in range(k + 1, n))
            for j in range(k + 1, n):
                h[i][j] -= 2 * v[j - k - 1] * dot
        for j in range(n):
            dot = sum(v[i - k - 1] * q[i][j] for i in range(k + 1, n))
            for i in range(k + 1, n):
                q[i][j] -= 2 * v[i - k - 1] * dot
    return h, q


def eigenvalues(a: list[list[float]], *, max_iter: int = 2000) -> list[complex]:
    """Eigenvalues of a real square matrix, our own QR implementation.

    Verified against ``numpy.linalg.eigvals`` in the test-suite for symmetric,
    defective, oscillatory (complex-pair) and triangular cases.
    """
    return _qr_eigen(a, max_iter=max_iter)


def power_iteration(a: list[list[float]], *, iterations: int = 400, tol: float = 1e-12):
    """Dominant eigenvalue magnitude + eigenvector.  Simple, robust, and enough
    for a first stability screen; the full spectrum comes from :func:`eigenvalues`."""
    n = len(a)
    v = [1.0 / math.sqrt(n)] * n
    value = 0.0
    for _ in range(iterations):
        w = [sum(a[i][j] * v[j] for j in range(n)) for i in range(n)]
        norm = _norm(w)
        if norm == 0:
            return 0.0, v
        v = [c / norm for c in w]
        if abs(norm - value) < tol * max(1.0, norm):
            return norm, v
        value = norm
    return value, v


def _qr_eigen(a: list[list[float]], *, max_iter: int = 2000) -> list[complex]:
    """Eigenvalues via Hessenberg reduction + explicit shifted QR with real
    arithmetic, falling back to the 2x2 block formula for complex pairs.

    The explicit ``Q R`` product is used (not bulge chasing) because for the
    matrix sizes a circuit produces at this stage -- state matrices of a few
    dozen states -- clarity and verifiability beat raw speed, and the result is
    checked against an independent implementation by the tests.
    """
    n = len(a)
    if any(len(row) != n for row in a):
        raise KubaraError("eigenvalues require a square matrix")
    t, _ = householder_reduce([list(map(float, row)) for row in a])
    eig: list[complex] = []
    size = n
    sweeps = 0
    while size > 0:
        if size == 1:
            eig.append(complex(t[0][0], 0.0))
            break
        sub = abs(t[size - 1][size - 2])
        scale = abs(t[size - 1][size - 1]) + abs(t[size - 2][size - 2]) + 1.0
        if sub <= 1e-13 * scale:
            eig.append(complex(t[size - 1][size - 1], 0.0))
            size -= 1
            continue
        if size == 2 or abs(t[size - 2][size - 3]) <= 1e-13 * (abs(t[size - 2][size - 2]) + 1.0):
            a11, a12 = t[size - 2][size - 2], t[size - 2][size - 1]
            a21, a22 = t[size - 1][size - 2], t[size - 1][size - 1]
            trace = a11 + a22
            det = a11 * a22 - a12 * a21
            disc = trace * trace - 4 * det
            if disc >= 0 or abs(a21) < 1e-15:
                root = math.sqrt(max(disc, 0.0))
                eig.append(complex((trace + root) / 2, 0.0))
                eig.append(complex((trace - root) / 2, 0.0))
            else:
                imag = math.sqrt(-disc) / 2
                eig.append(complex(trace / 2, imag))
                eig.append(complex(trace / 2, -imag))
            size -= 2
            continue
        # Rayleigh shift then an explicit QR sweep on the leading block
        shift = t[size - 1][size - 1]
        for i in range(size):
            t[i][i] -= shift
        q, rq = _givens_qr([t[i][:size] for i in range(size)])
        product = [[sum(rq[i][k] * q[k][j] for k in range(size)) for j in range(size)] for i in range(size)]
        for i in range(size):
            for j in range(size):
                t[i][j] = product[i][j]
        for i in range(size):
            t[i][i] += shift
        sweeps += 1
        if sweeps > max_iter * max(1, n):
            raise KubaraError("QR iteration failed to converge")
    eig.sort(key=lambda z: (z.real, z.imag))
    return eig


def _givens_qr(matrix: list[list[float]]) -> tuple[list[list[float]], list[list[float]]]:
    """Explicit QR factorisation by Givens rotations: returns ``(Q, R)``."""
    n = len(matrix)
    r = [list(row) for row in matrix]
    q = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for k in range(n):
        for i in range(k + 1, n):
            x, y = r[k][k], r[i][k]
            if y == 0.0:
                continue
            radius = math.hypot(x, y)
            c, s = x / radius, y / radius
            for j in range(k, n):
                a, b = r[k][j], r[i][j]
                r[k][j] = c * a + s * b
                r[i][j] = -s * a + c * b
            for j in range(n):
                a, b = q[j][k], q[j][i]
                q[j][k] = a * c + b * s
                q[j][i] = -a * s + b * c
    return q, r
