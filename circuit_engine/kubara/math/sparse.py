"""kubara.math.sparse -- our own sparse kernel: CSR storage + direct LU with partial pivoting.

Why circuits want a sparse solver
---------------------------------
MNA stamps one small block per device.  For a board with ``n`` nodes the matrix
is ``n x n`` but only ``O(nnz)`` entries are non-zero, with ``nnz`` a small
multiple of ``n``.  Dense LU costs ``n^3/3`` operations, so a 2000-node
mainboard means 2.7e9 operations *per Newton iteration*.  Sparse LU costs about
``O(nnz * fill)``, which is why every serious SPICE-class engine is sparse.

Implementation
--------------
Right-looking sparse LU, written from the published algorithm description, with
threshold partial pivoting and optional drop tolerance for fill control:

    for each column j:
        the trailing values still held in column j give the pivot
        (largest magnitude among rows whose position >= j)
        swap row j with the pivot row -- O(1), see note below
        U(j, *)   <- the surviving entries at positions <= j
        L(i, j)   <- A(i, j) / U(j, j)  for the positions i > j
        for every column k > j touched by row j:
            A(:, k) -= L(:, j) * U(j, k)

Row interchanges are O(1) because every working entry is keyed by the *original*
row index while ``ipos`` maps an original row to its current position.  Only the
final factors are converted to position-indexed form so the triangular solves
stay simple.

Everything here is verified against :mod:`kubara.math.dense` and against
``numpy.linalg.solve`` in ``tests/test_math.py``, and :meth:`SparseLU.residual`
reports ``||A x - b||_inf`` so a solve can always be audited rather than trusted.
"""
from __future__ import annotations

import math

from ..core.errors import LinearAlgebraError

__all__ = ["SparseMatrix", "SparseLU", "solve_sparse"]


class SparseMatrix:
    """Compressed-sparse-row matrix assembled from (row, col, value) triplets.

    Duplicate triplets accumulate, which is exactly what circuit stamping needs:
    two devices sharing a node pair contribute their conductances additively.
    """

    __slots__ = ("rows", "cols", "row_ptr", "col_idx", "values", "_sym")

    def __init__(self, rows: int, cols: int):
        self.rows = rows
        self.cols = cols
        self.row_ptr = [0] * (rows + 1)
        self.col_idx: list[int] = []
        self.values: list = []
        self._sym: dict[tuple[int, int], object] = {}

    # -- construction ----------------------------------------------------
    def add(self, row: int, col: int, value) -> None:
        if not (0 <= row < self.rows and 0 <= col < self.cols):
            raise LinearAlgebraError(f"stamp outside matrix: ({row},{col}) in {self.rows}x{self.cols}")
        if value == 0:
            return
        key = (row, col)
        self._sym[key] = self._sym.get(key, 0) + value

    def add_block(self, cells) -> None:
        for row, col, value in cells:
            self.add(row, col, value)

    def finalize(self) -> "SparseMatrix":
        """Collapse accumulated triplets into CSR.  Must be called before solving."""
        self._sym = {k: v for k, v in self._sym.items() if v != 0}
        by_row: dict[int, list[tuple[int, object]]] = {}
        for (r, c), v in self._sym.items():
            by_row.setdefault(r, []).append((c, v))
        self.row_ptr = [0] * (self.rows + 1)
        self.col_idx = []
        self.values = []
        for r in range(self.rows):
            for c, v in sorted(by_row.get(r, [])):
                self.col_idx.append(c)
                self.values.append(v)
            self.row_ptr[r + 1] = len(self.col_idx)
        return self

    # -- queries ---------------------------------------------------------
    @property
    def nnz(self) -> int:
        return len(self.values)

    def density(self) -> float:
        total = self.rows * self.cols
        return self.nnz / total if total else 0.0

    def get(self, row: int, col: int):
        return self._sym.get((row, col), 0)

    def columns(self) -> dict[int, dict[int, object]]:
        """``{col: {row: value}}`` view used by the column-oriented factorisation."""
        out: dict[int, dict[int, object]] = {}
        for (r, c), v in self._sym.items():
            out.setdefault(c, {})[r] = v
        return out

    def matvec(self, x: list) -> list:
        out = [0] * self.rows
        for i in range(self.rows):
            acc = 0
            for k in range(self.row_ptr[i], self.row_ptr[i + 1]):
                acc += self.values[k] * x[self.col_idx[k]]
            out[i] = acc
        return out

    def to_dense(self):
        from .dense import DenseMatrix
        mat = DenseMatrix(self.rows, self.cols, [0] * (self.rows * self.cols))
        for (r, c), v in self._sym.items():
            mat.data[r * self.cols + c] = v
        return mat

    def copy(self) -> "SparseMatrix":
        clone = SparseMatrix(self.rows, self.cols)
        for (r, c), v in self._sym.items():
            clone.add(r, c, v)
        return clone.finalize()


class SparseLU:
    """Direct sparse LU: ``P A = L U`` with partial pivoting.

    Parameters
    ----------
    drop:
        Fill-in drop threshold, relative to the largest entry in the matrix.
        ``0.0`` keeps every fill entry (exact within rounding); a value such as
        ``1e-13`` bounds memory growth on very large systems at the cost of an
        approximation we measure in the tests.
    """

    def __init__(self, matrix: SparseMatrix, *, drop: float = 0.0):
        self.A = matrix
        self.drop = drop
        self.n = matrix.rows
        # position-indexed final factors
        self.Lcol: list[dict[int, object]] = []
        self.Urow: list[dict[int, object]] = []
        self.Lrow: list[dict[int, object]] = []
        self.p: list[int] = []
        self.filled = 0
        self.pivot_growth = 0.0
        self._factored = False

    # -- factorisation ---------------------------------------------------
    def factor(self) -> "SparseLU":
        n = self.n
        if self.A.cols != n:
            raise LinearAlgebraError("sparse LU requires a square matrix")
        # Dual views of the working matrix.  Right-looking LU must read *row j*
        # (to obtain U) and *column j* (to obtain L) at every step, and it writes
        # into the trailing submatrix, so keeping both orientations updated is
        # what buys the O(1) row interchange: entries stay keyed by their
        # ORIGINAL row index and ``p`` / ``ipos`` provide the permutation.
        R: list[dict[int, object]] = [dict() for _ in range(n)]
        C: list[dict[int, object]] = [dict() for _ in range(n)]
        for (r, c), v in self.A._sym.items():
            R[r][c] = v
            C[c][r] = v
        p = list(range(n))            # position -> original row
        ipos = list(range(n))         # original row -> position
        L_orig: list[dict[int, object]] = [dict() for _ in range(n)]
        U_rows: list[dict[int, object]] = [{} for _ in range(n)]
        scale = max((_mag(v) for v in self.A.values), default=1.0) or 1.0
        threshold = self.drop * scale
        swaps = 0
        fill = 0

        for j in range(n):
            row_orig = p[j]
            # ---- pivot: largest |A(i,j)| over positions i >= j --------------
            pivot_orig, pivot_val = None, None
            for orig, value in C[j].items():
                if ipos[orig] >= j and (pivot_val is None or _mag(value) > _mag(pivot_val)):
                    pivot_orig, pivot_val = orig, value
            if pivot_val is None or _mag(pivot_val) <= threshold:
                raise LinearAlgebraError(
                    f"singular system: no usable pivot while eliminating column {j}. "
                    "Typical causes: a node with no DC path to ground, two ideal "
                    "voltage sources in parallel, or a voltage-source current loop."
                )
            row_orig = pivot_orig
            pivot_val = R[row_orig][j]        # the row view is authoritative for U
            if ipos[row_orig] != j:                       # O(1) row interchange
                other = p[j]
                a, b = ipos[row_orig], ipos[other]
                p[a], p[b] = p[b], p[a]
                ipos[p[a]], ipos[p[b]] = a, b
                swaps += 1

            # ---- U row j = the surviving entries of row j at columns >= j ---
            urow = {c: v for c, v in R[row_orig].items() if c >= j}
            U_rows[j] = urow

            # ---- multipliers from column j below the diagonal ---------------
            inv = 1.0 / pivot_val
            lower: dict[int, object] = {}
            for orig, value in C[j].items():
                if orig == row_orig or ipos[orig] <= j:
                    continue        # rows above the pivot were consumed earlier
                l = value * inv
                if _mag(l) > threshold:
                    lower[orig] = l
            L_orig[j] = lower
            C[j] = {}               # column j is finished; release its entries
            fill += len(lower) + len(urow)
            if not lower:
                continue

            # ---- right-looking update of the trailing submatrix -------------
            for k, u in urow.items():
                if k <= j:
                    continue
                colk = C[k]
                for orig, l in lower.items():
                    new = R[orig].get(k, 0) - l * u
                    if _mag(new) > threshold:
                        R[orig][k] = new
                        colk[orig] = new
                    else:
                        R[orig].pop(k, None)
                        colk.pop(orig, None)
            self.pivot_growth = max(self.pivot_growth, len(lower) + len(urow))

        # ---- convert to position-indexed factors for the triangular solves --
        self.p = p
        self.Lcol = []
        self.Lrow = [dict() for _ in range(n)]
        for j in range(n):
            column = {ipos[orig]: value for orig, value in L_orig[j].items()}
            self.Lcol.append(column)
            for pos, value in column.items():
                self.Lrow[pos][j] = value
        self.Urow = U_rows
        self.filled = sum(len(d) for d in self.Lcol) + sum(len(d) for d in self.Urow)
        self.swaps = swaps
        self.fill_in = fill
        self._factored = True
        return self

    # -- triangular solves ----------------------------------------------
    def solve(self, b: list) -> list:
        if not self._factored:
            raise LinearAlgebraError("solve() called before factor()")
        n = self.n
        if len(b) != n:
            raise LinearAlgebraError(f"rhs length {len(b)} != system size {n}")
        y = [b[self.p[i]] for i in range(n)]
        for i in range(n):                     # forward: (L y = P b), unit diagonal
            acc = y[i]
            for col, l in self.Lrow[i].items():
                acc -= l * y[col]
            y[i] = acc
        x: list = [0] * n
        for i in range(n - 1, -1, -1):         # back: (U x = y)
            row = self.Urow[i]
            diag = row.get(i, 0)
            if diag == 0:
                raise LinearAlgebraError(f"singular factor: zero diagonal at row {i}")
            acc = y[i]
            for col, u in row.items():
                if col > i:
                    acc -= u * x[col]
            x[i] = acc / diag
        return x

    def nnz_factors(self) -> int:
        return self.filled

    def residual(self, x: list, b: list) -> float:
        """``||A x - b||_inf`` -- the only honest proof that a solve solved."""
        ax = self.A.matvec(x)
        return max((abs(ax[i] - b[i]) for i in range(self.n)), default=0.0)


def solve_sparse(matrix: SparseMatrix, b: list, *, drop: float = 0.0) -> list:
    return SparseLU(matrix, drop=drop).factor().solve(b)


def _mag(value) -> float:
    """Magnitude for real or complex entries without isinstance() in hot loops
    being wrong for numpy scalars."""
    if isinstance(value, complex):
        return math.hypot(value.real, value.imag)
    return abs(value)
