"""kubara.circuit.mna -- Modified Nodal Analysis assembly.

The matrix, in block form
-------------------------
::

        | G   B |  | v |   | i_rhs |
        |-------|·|---| = |-------|
        | C   D |  | j |   | e_rhs |

* ``G`` : the node-node conductance matrix.  Each element stamps a 2x2 or 3x3
  block, and because every stamping rule comes from KCL, ``G`` is symmetric
  **with respect to the element set that is reciprocal** (a conductance
  contributes the same to ``G[p,n]`` and ``G[n,p]``); non-reciprocal devices such
  as ``G``/``F`` dependent sources break that symmetry, which is exactly why the
  solver must not assume symmetry.
* ``B, C`` : the incidence of element currents (voltage sources, inductors) into
  the KCL rows.
* ``D`` : the element's own constitutive equations (``v+ - v- = V``, ``v = L di/dt``).
* ``b`` : independent sources and Newton/companion history terms.

Row numbering
-------------
Rows ``1 .. n`` are the node equations; rows ``n+1 .. n+m`` are element
equations, allocated by :meth:`MNASystem.reserve` in netlist order.  Row ``0`` is
never used: ground is not an unknown, it is the reference that makes node
voltages meaningful.

Two independent proofs that the assembly is right are available and both are used
by the verification suite: :meth:`kcl_residual` measures how well Kirchhoff's
current law actually holds at the returned solution, and the matrix can be
compared against a hand-built one.
"""
from __future__ import annotations

from typing import Iterable

from ..core.errors import TopologyError
from ..math.sparse import SparseMatrix

__all__ = ["MNASystem"]


class MNASystem:
    """An assembled (or being-assembled) MNA system."""

    def __init__(self, node_count: int, *, complex_system: bool = False):
        self.node_count = node_count
        self.extra_rows: list[tuple[str, object]] = []
        self.rows_by_name: dict[str, int] = {}
        self.size = node_count
        self.complex_system = complex_system
        self._entries: dict[tuple[int, int], object] = {}
        self._rhs: list = [0.0] * (node_count + 1)

    # -- allocation -------------------------------------------------------
    def reserve(self, name: str, element=None) -> int:
        """Give an element the next element-equation row; returns the 1-based row."""
        if name in self.rows_by_name:
            raise TopologyError(f"duplicate MNA unknown for '{name}'")
        self.size += 1
        row = self.size
        self.extra_rows.append((name, element))
        self.rows_by_name[name] = row
        if len(self._rhs) <= row:
            self._rhs.extend([0.0] * (row + 1 - len(self._rhs)))
        return row

    def source_row(self, name: str) -> int:
        row = self.rows_by_name.get(name)
        if row is None or row <= self.node_count:
            raise TopologyError(
                f"'{name}' is not a voltage source with a solvable current unknown"
            )
        return row

    def element_row_map(self) -> dict[str, int]:
        return dict(self.rows_by_name)

    # -- stamping ---------------------------------------------------------
    def clear(self) -> None:
        self._entries.clear()
        zero = 0j if self.complex_system else 0.0
        self._rhs = [zero] * (self.size + 1)

    def add(self, row: int, col: int, value) -> None:
        if row <= 0 or col <= 0:
            return          # ground is the reference: it has no row and no column
        if row > self.size or col > self.size:
            raise TopologyError(f"stamp ({row},{col}) exceeds system size {self.size}")
        key = (row, col)
        self._entries[key] = self._entries.get(key, 0) + value

    def add_rhs(self, row: int, value) -> None:
        if row <= 0:
            return
        if row > self.size:
            raise TopologyError(f"rhs stamp {row} exceeds system size {self.size}")
        self._rhs[row] = self._rhs[row] + value

    def clear_rhs(self) -> None:
        self._rhs = [0j if self.complex_system else 0.0] * (self.size + 1)

    # -- products ---------------------------------------------------------
    def matrix(self) -> SparseMatrix:
        """Convert to a 0-based :class:`SparseMatrix`.

        MNA rows are 1-based (row 0 is reserved for ground, which is never an
        unknown); the linear algebra kernels are 0-based, so this is the one place
        the two conventions meet.
        """
        mat = SparseMatrix(self.size, self.size)
        for (r, c), v in self._entries.items():
            mat.add(r - 1, c - 1, v)
        return mat.finalize()

    def rhs(self) -> list:
        return list(self._rhs[1:self.size + 1])

    def graph(self) -> dict[int, set[int]]:
        """Adjacency of non-zero couplings -- used for topology diagnostics."""
        out: dict[int, set[int]] = {i: set() for i in range(1, self.size + 1)}
        for (r, c) in self._entries:
            out[r].add(c)
            out[c].add(r)
        return out

    def entry(self, row: int, col: int):
        """1-based access to an assembled entry, for tests and hand checks."""
        return self._entries.get((row, col), 0)

    def diagonal_dominance(self) -> tuple[int, list[tuple[int, float]]]:
        """Count rows that are diagonally dominant and list the worst offenders.

        Diagonal dominance is not required for a solve, but it predicts Newton
        behaviour: a row with a tiny diagonal relative to its off-diagonals is
        usually a floating node or a source loop about to break convergence.
        """
        weak: list[tuple[int, float]] = []
        dominant = 0
        for i in range(1, self.size + 1):
            diag = abs(self._entries.get((i, i), 0))
            off = sum(abs(v) for (r, c), v in self._entries.items() if r == i and c != i)
            if diag >= off and diag > 0:
                dominant += 1
            elif diag < 1e-9 * max(off, 1.0):
                weak.append((i, diag / (off or 1.0)))
        return dominant, weak

    def kcl_residual(self, x: list, elements: Iterable) -> float:
        """Max |sum of currents leaving a node| over all nodes.

        Recomputed directly from the device reports, not from the matrix, so it is
        an independent statement of Kirchhoff's current law.  A solver can return a
        vector that satisfies its own linearised system yet still violate KCL if a
        stamp is wrong -- this is the check that catches that class of bug.
        """
        imbalance = [0.0] * (self.node_count + 1)
        for el in elements:
            for term in kcl_terms(el, x):
                node, current = term
                if node:
                    imbalance[node] += current
        return max((abs(v) for v in imbalance[1:]), default=0.0)


def kcl_terms(element, x: list) -> list[tuple[int, float]]:
    """Currents *leaving* each node into ``element``, recomputed from its equations.

    Delegates to the device, never to the matrix.  The point of the KCL check is to
    confirm the solution satisfies Kirchhoff's current law when currents are
    recomputed from the device definitions -- an independent statement from "the
    linear system I built is internally consistent".
    """
    return element.kcl_terms(x)
