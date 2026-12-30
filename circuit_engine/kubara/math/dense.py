"""kubara.math.dense -- our own dense linear algebra kernel.

Why this exists
---------------
Modified Nodal Analysis produces  A x = b  where A is the stamp matrix of the
circuit.  Every Kubara analysis (DC, transient, AC) needs that system solved,
repeatedly.  This module is the reference implementation of that solve: we
write the factorisation ourselves so that the correctness and the performance
of the whole platform are inside our own control.

Algorithm
---------
LU factorisation with partial (row) pivoting, i.e.  P A = L U.

    A[i,j] = sum_k L[i,k] U[k,j]

with L unit lower-triangular.  Partial pivoting picks, in column ``c``, the row
with the largest magnitude remaining entry and swaps it to position ``c``.
That keeps every multiplier |L[i,c]| <= 1 and is numerically stable for the
non-symmetric systems that MNA produces.

Cost: n^3/3 flops for the factorisation, n^2 for each subsequent solve.  That
is why the sparse path in :mod:`kubara.math.sparse` matters for big boards,
but the dense path stays as the ground truth that the sparse path is tested
against.

The implementation is generic over ``float`` and ``complex`` because AC
small-signal analysis solves complex systems.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

from ..core.errors import LinearAlgebraError

__all__ = [
    "DenseMatrix", "zeros", "identity", "from_rows", "lu_factor", "lu_solve", "solve",
    "inverse", "identity_like", "matmul", "transpose", "infinity_norm", "residual_norm", "matvec",
]


# --------------------------------------------------------------------------
# container
# --------------------------------------------------------------------------
class DenseMatrix:
    """Row-major dense matrix holding real or complex entries."""

    __slots__ = ("rows", "cols", "data")

    def __init__(self, rows: int, cols: int, data: list | None = None):
        if rows < 0 or cols < 0:
            raise ValueError("matrix dimensions must be non-negative")
        self.rows = rows
        self.cols = cols
        if data is None:
            data = [0.0] * (rows * cols)
        elif len(data) != rows * cols:
            raise ValueError("data length does not match matrix shape")
        self.data = data

    # -- access ----------------------------------------------------------
    def __getitem__(self, key: tuple[int, int]):
        i, j = key
        return self.data[i * self.cols + j]

    def __setitem__(self, key: tuple[int, int], value) -> None:
        i, j = key
        self.data[i * self.cols + j] = value

    def row(self, i: int) -> list:
        off = i * self.cols
        return self.data[off:off + self.cols]

    def copy(self) -> "DenseMatrix":
        return DenseMatrix(self.rows, self.cols, list(self.data))

    def square(self) -> bool:
        return self.rows == self.cols

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"DenseMatrix({self.rows}x{self.cols})"

    def to_rows(self) -> list[list]:
        return [self.row(i) for i in range(self.rows)]


def zeros(n: int, m: int | None = None) -> DenseMatrix:
    return DenseMatrix(n, n if m is None else m)


def identity(n: int) -> DenseMatrix:
    mat = zeros(n, n)
    for i in range(n):
        mat[i, i] = 1.0
    return mat


def from_rows(rows: Iterable[Sequence]) -> DenseMatrix:
    table = [list(r) for r in rows]
    if not table:
        return zeros(0, 0)
    width = len(table[0])
    if any(len(r) != width for r in table):
        raise LinearAlgebraError("ragged input: every row must have equal length")
    flat = [v for r in table for v in r]
    return DenseMatrix(len(table), width, flat)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _mag(value) -> float:
    """Magnitude that works for both float and complex entries."""
    if isinstance(value, complex):
        return math.hypot(value.real, value.imag)
    return abs(value)


def infinity_norm(vec: Sequence) -> float:
    if not vec:
        return 0.0
    return max(_mag(v) for v in vec)


def matmul(a: DenseMatrix, b: DenseMatrix) -> DenseMatrix:
    if a.cols != b.rows:
        raise LinearAlgebraError(f"shape mismatch in matmul {a.rows}x{a.cols} * {b.rows}x{b.cols}")
    ac, bc = a.cols, b.cols
    out = zeros(a.rows, b.cols)
    for i in range(a.rows):
        for k in range(ac):
            aik = a[i, k]
            if aik == 0:
                continue
            for j in range(bc):
                out[i, j] = out[i, j] + aik * b[k, j]
    return out


def transpose(a: DenseMatrix) -> DenseMatrix:
    out = zeros(a.cols, a.rows)
    for i in range(a.rows):
        for j in range(a.cols):
            out[j, i] = a[i, j]
    return out


def matvec(a: DenseMatrix, x: Sequence):
    out = [0.0] * a.rows
    for i in range(a.rows):
        acc = 0.0
        base = i * a.cols
        for j in range(a.cols):
            acc += a.data[base + j] * x[j]
        out[i] = acc
    return out


def residual_norm(a: DenseMatrix, x: Sequence, b: Sequence) -> float:
    """||A x - b||_inf -- used everywhere we must prove a solve is correct."""
    ax = matvec(a, x)
    return infinity_norm([ax[i] - b[i] for i in range(len(b))])


# --------------------------------------------------------------------------
# LU factorisation (Doolittle, in place, partial pivoting)
# --------------------------------------------------------------------------
def lu_factor(a: DenseMatrix) -> tuple[DenseMatrix, list[int], int]:
    """Return ``(lu, pivot, sign)`` with ``P A = L U``.

    ``pivot[i]`` is the original row index now sitting at position ``i``.
    ``sign`` is +1/-1 from the row swaps (used by :func:`det`).
    Raises :class:`LinearAlgebraError` only for non-square input; singular
    matrices are detected by callers through a zero pivot test.
    """
    if not a.square():
        raise LinearAlgebraError(f"LU needs a square matrix, got {a.rows}x{a.cols}")
    lu = a.copy()
    n = lu.rows
    pivot = list(range(n))
    sign = 1
    data = lu.data
    cols = n

    for c in range(n):
        # ---- partial pivot: largest |A[i,c]| for i >= c
        prow = c
        pmax = data[c * cols + c]
        for r in range(c + 1, n):
            v = data[r * cols + c]
            if _mag(v) > _mag(pmax):
                pmax, prow = v, r
        if _mag(pmax) == 0.0:
            continue  # singular; leave a zero on the diagonal
        if prow != c:
            data[c * cols:(c + 1) * cols], data[prow * cols:(prow + 1) * cols] = (
                data[prow * cols:(prow + 1) * cols],
                data[c * cols:(c + 1) * cols],
            )
            pivot[c], pivot[prow] = pivot[prow], pivot[c]
            sign = -sign

        inv = 1.0 / data[c * cols + c]
        for r in range(c + 1, n):
            base = r * cols
            factor = data[base + c] * inv
            if factor == 0:
                continue
            data[base + c] = factor
            for k in range(c + 1, n):
                data[base + k] -= factor * data[c * cols + k]
    return lu, pivot, sign


def lu_solve(lu: DenseMatrix, pivot: Sequence[int], b: Sequence) -> list:
    """Solve ``A x = b`` from the factorisation ``(lu, pivot)`` produced by
    :func:`lu_factor`.  Forward then back substitution in the permuted system.
    """
    n = lu.rows
    if len(b) != n:
        raise LinearAlgebraError(f"rhs length {len(b)} does not match system size {n}")
    return _lu_triangular(lu, pivot, b)


def _lu_triangular(lu: DenseMatrix, pivot: Sequence[int], b: Sequence) -> list:
    n = lu.rows
    rhs = [b[pivot[i]] if len(pivot) == n else b[i] for i in range(n)]
    # forward substitution, L unit diagonal
    for i in range(n):
        acc = rhs[i]
        row = i * n
        for j in range(i):
            acc -= lu.data[row + j] * rhs[j]
        rhs[i] = acc
    # back substitution
    for i in range(n - 1, -1, -1):
        diag = lu[i, i]
        if diag == 0:
            raise LinearAlgebraError(
                "singular matrix: zero pivot detected (floating node or ideal-source conflict)"
            )
        acc = rhs[i]
        for j in range(i + 1, n):
            acc -= lu[i, j] * rhs[j]
        rhs[i] = acc / diag
    return rhs


def solve(a: DenseMatrix, b: Sequence, refine: int = 2) -> list:
    """Solve ``A x = b`` densely.  Convenience wrapper around factor+solve."""
    lu, pivot, _ = lu_factor(a)
    x = _lu_triangular(lu, pivot, b)
    if refine > 1:
        # iterative refinement using the original matrix, not the factors
        for _ in range(refine - 1):
            res = [b[i] - matvec(a, x)[i] for i in range(a.rows)]
            x = [x[i] + _lu_triangular(lu, pivot, res)[i] for i in range(a.rows)]
    return x


def inverse(a: DenseMatrix) -> "DenseMatrix":
    """Dense inverse by solving against the identity, using our own LU."""
    if not a.square():
        raise LinearAlgebraError("inverse requires a square matrix")
    n = a.rows
    lu, pivot, _ = lu_factor(a)
    out = zeros(n, n)
    for column in range(n):
        e = [1.0 if i == column else 0.0 for i in range(n)]
        x = _lu_triangular(lu, pivot, e)
        for i in range(n):
            out[i, column] = x[i]
    return out


def identity_like(a: "DenseMatrix") -> "DenseMatrix":
    return identity(a.rows)


def det(a: DenseMatrix):
    if not a.square():
        raise LinearAlgebraError("determinant requires a square matrix")
    lu, pivot, sign = lu_factor(a)
    acc = float(sign)
    for i in range(a.rows):
        acc *= lu[i, i]
    return acc
