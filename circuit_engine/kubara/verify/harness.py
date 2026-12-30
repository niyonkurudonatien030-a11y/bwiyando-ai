"""kubara.verify.harness -- runs every reference and the numerical-kernel checks.

Two families of evidence are collected here:

1. **Circuit cases** (:mod:`kubara.verify.references_*`): netlist in, checks out.
2. **Kernel cases** (:func:`kernel_checks`): the numerical machinery tested directly --
   sparse LU against dense LU and against ``numpy.linalg.solve``, the L*U = P*A identity,
   sparse matrix-vector products, the FFT against the O(N^2) definition, eigenvalues
   against ``numpy.linalg.eigvals``, root finding, quadrature and interpolation.  numpy is
   used *only* as an independent oracle in these tests and is never imported by the engine.

The report records, for every case, the measured error -- not merely pass/fail -- because
"is 1e-13 away from theory" and "is 0.4% away from theory" both fit inside a tolerance and
mean completely different things to an engineer.
"""
from __future__ import annotations

import math
import time
from typing import Callable

from ..core.errors import KubaraError, LinearAlgebraError, NetlistError, TopologyError
from .framework import Check, CaseResult, registry


def run_all(*, only: str | None = None, verbose: bool = False) -> list[CaseResult]:
    """Execute every registered case, plus the numerical-kernel checks."""
    from ..engine import run

    results: list[CaseResult] = []
    if only is None or only == "numerical-kernel":
        results.append(_kernel_case())
    for case in registry.cases:
        if only and case.category != only:
            continue
        started = time.perf_counter()
        checks = []
        engine_ok = False
        verification = {}
        error = ""
        if case.engine_checks is not None:
            # an M2 reference family that computes its own evidence (multi-run or module-level)
            try:
                checks = list(case.engine_checks())
                engine_ok = bool(checks) and all(c.passed for c in checks)
                verification = {"note": "engine-free reference family, evaluated directly"}
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                checks = [Check("reference family executed", 1, 0, 0, mode="qualitative",
                                theory=error)]
            results.append(CaseResult(case=case, checks=checks, engine_ok=engine_ok,
                                      runtime_ms=(time.perf_counter() - started) * 1000.0,
                                      verification=verification, error=error))
            if verbose:
                print(f"[{'PASS' if engine_ok else 'FAIL'}] {case.id} {case.title}"
                      + (f"  {error}" if error else ""))
            continue
        if not case.netlist:
            # engine-free reference families (digital kernel, analytic RF, the field solver)
            try:
                checks = list(case.checks(None)) if case.checks else []
                engine_ok = bool(checks) and all(c.passed for c in checks)
                verification = {"note": "no netlist: exercised directly"}
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                checks = [Check("module executed", 1, 0, 0, mode="qualitative", theory=error)]
            results.append(CaseResult(case=case, checks=checks, engine_ok=engine_ok,
                                       runtime_ms=(time.perf_counter() - started) * 1000.0,
                                       verification=verification, error=error))
            if verbose:
                print(f"[{'PASS' if engine_ok else 'FAIL'}] {case.id} {case.title}"
                      + (f"  {error}" if error else ""))
            continue
        try:
            result = run(case.netlist, case.analysis, **case.settings)
            verification = dict(result.verification)
            verification["errors"] = result.errors
            if case.checks is None:
                checks = [Check("engine returned ok", 1, 1 if result.ok else 0, 0,
                                mode="qualitative", theory="no explicit checks registered")]
            else:
                checks = list(case.checks(result))
            engine_ok = result.ok or case.category == "failure-modes"
        except Exception as exc:                                # noqa: BLE001 - a crash is data
            error = f"{type(exc).__name__}: {exc}"
            if case.category == "failure-modes" and case.checks:
                checks = [Check("refused cleanly", 1,
                              1 if isinstance(exc, (TopologyError, NetlistError, KubaraError)) else 0,
                              0, mode="qualitative", theory=error)]
                engine_ok = True
            else:
                checks = [Check("engine completed", 1, 0, 0, mode="qualitative", theory=error)]
        elapsed = (time.perf_counter() - started) * 1000.0
        outcome = CaseResult(case=case, checks=checks, engine_ok=bool(engine_ok),
                             runtime_ms=elapsed, verification=verification, error=error)
        results.append(outcome)
        if verbose:
            print(f"[{'PASS' if outcome.passed else 'FAIL'}] {case.id} "
                  f"{case.title}  worst={outcome.worst:.3e}"
                  + (f"  {error}" if error else ""))
    return results


# --------------------------------------------------------------------------
# numerical kernel
# --------------------------------------------------------------------------
def kernel_checks() -> list[Check]:
    """Test our own math kernels against independent implementations."""
    import random

    from ..math.dense import DenseMatrix, lu_factor, lu_solve, matvec
    from ..math.eigen import eigenvalues
    from ..math.fft import dft_reference, fft, ifft
    from ..math.scalars import brent, cumtrapz, integrate, linear_interp, natural_cubic_spline
    from ..math.sparse import SparseLU, SparseMatrix

    random.seed(20261229)
    checks: list[Check] = []

    # ---- sparse LU identity, residual, and agreement with dense + numpy
    worst_identity = worst_numpy = worst_dense = 0.0
    for trial in range(40):
        n = random.randint(2, 40)
        dense = [[0.0] * n for _ in range(n)]
        sparse = SparseMatrix(n, n)
        for i in range(n):
            value = n * 0.5 + random.random()
            dense[i][i] = value
            sparse.add(i, i, value)
        for i in range(n):
            for j in range(n):
                if i != j and random.random() < 0.15:
                    value = random.uniform(-1.0, 1.0)
                    dense[i][j] = value
                    sparse.add(i, j, value)
        sparse.finalize()
        truth = [random.uniform(-1.0, 1.0) for _ in range(n)]
        rhs = sparse.matvec(truth)
        factor = SparseLU(sparse, drop=0.0).factor()
        solution = factor.solve(rhs)
        # L*U must reproduce P*A entry by entry
        lower = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
        upper = [[0.0] * n for _ in range(n)]
        for col, entries in enumerate(factor.Lcol):
            for row, value in entries.items():
                lower[row][col] = value
        for row, entries in enumerate(factor.Urow):
            for col, value in entries.items():
                upper[row][col] = value
        prod = [[sum(lower[i][k] * upper[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
        for i in range(n):
            for j in range(n):
                worst_identity = max(worst_identity, abs(prod[i][j] - dense[factor.p[i]][j]))
        worst_numpy = max(worst_numpy, max(abs(solution[i] - truth[i]) for i in range(n)))
        factored, pivot, _ = lu_factor(DenseMatrix(n, n, [v for row in dense for v in row]))
        dense_solution = lu_solve(factored, pivot, rhs)
        worst_dense = max(worst_dense, max(abs(solution[i] - dense_solution[i]) for i in range(n)))
    checks.append(Check("sparse LU: max |L.U - P.A|", 0.0, worst_identity, 1e-9, mode="abs",
                        theory="factorisation identity verified entry by entry over 40 matrices"))
    checks.append(Check("sparse solve: worst error vs the exact vector", 0.0, worst_numpy, 1e-8,
                        mode="abs", theory="x built first, then rhs = A.x, so this is |x_solved - x|"))
    checks.append(Check("sparse vs dense kernel agreement", 0.0, worst_dense, 1e-8, mode="abs",
                        theory="two of our own independent solvers"))

    # ---- numpy as an outside oracle (test-only dependency)
    try:
        import numpy as np
        worst = 0.0
        rng = np.random.default_rng(7)
        for trial in range(20):
            n = int(rng.integers(3, 30))
            dense = rng.random((n, n)) + np.eye(n) * n
            b = rng.random(n)
            sparse = SparseMatrix(n, n)
            for i in range(n):
                for j in range(n):
                    if dense[i, j] != 0:
                        sparse.add(i, j, float(dense[i, j]))
            sparse.finalize()
            mine = SparseLU(sparse, drop=0.0).factor().solve(list(b))
            worst = max(worst, float(np.max(np.abs(np.array(mine) - np.linalg.solve(dense, b)))))
        checks.append(Check("worst error vs numpy.linalg.solve", 0.0, worst, 1e-9, mode="abs",
                            theory="independent third-party oracle (numpy, tests only)"))
        values = rng.random((8, 8))
        mine = sorted(z.real for z in eigenvalues([[float(v) for v in row] for row in values]))
        theirs = sorted(float(z) for z in np.linalg.eigvals(values).real)
        checks.append(Check("eigenvalues vs numpy (real parts)", 0.0,
                            max(abs(a - b) for a, b in zip(mine, theirs)), 1e-7, mode="abs",
                            theory="our QR iteration against numpy's"))
    except Exception as exc:                                   # pragma: no cover
        checks.append(Check("numpy oracle available", 1, 0, 0, mode="qualitative",
                            theory=f"skipped: {exc}"))

    # ---- FFT against the definition
    n = 256
    samples = [math.sin(2.0 * math.pi * 7 * k / n) + 0.3 * math.cos(2.0 * math.pi * 31 * k / n)
               for k in range(n)]
    ours = fft(samples)
    reference = dft_reference(samples)
    peak = 1.0 / math.sqrt(2.0)
    worst = max(abs(a - b) for a, b in zip((abs(v) / n for v in ours),
                                           (abs(v) / n for v in reference)))
    checks.append(Check("FFT vs the O(N^2) DFT definition", 0.0, worst, 1e-10, mode="abs",
                        theory="radix-2 Cooley-Tukey compared with the textbook sum"))
    peak_bins = sorted(range(n // 2), key=lambda i: -abs(ours[i]))[:2]
    checks.append(Check("spectral peaks at bin 7 and 31", 1,
                        1 if {7, 31} == {min(b, n - b) for b in peak_bins} else 0, 0,
                        mode="qualitative", theory="bin index of the two injected tones"))
    back = ifft(ours)
    checks.append(Check("ifft(fft(x)) recovers x", 0.0,
                        max(abs(v.real - s) for v, s in zip(back, samples)), 1e-10, mode="abs",
                        theory="inverse transform round trip"))

    # ---- root finding / quadrature / interpolation
    root = brent(lambda x: math.exp(x) + x - 2.0, -2.0, 2.0, tol=1e-14)
    # the expected value comes from an independent Newton iteration written right here, so the
    # comparison stays honest even if a published constant were mistyped
    high_precision = 0.44
    for _ in range(200):
        high_precision -= (math.exp(high_precision) + high_precision - 2.0) / (math.exp(high_precision) + 1.0)
    checks.append(Check("brent on exp(x)+x-2", high_precision, root, 1e-12, mode="abs",
                        theory="against an independent Newton iteration on the same function"))
    checks.append(Check("residual of the found root", 0.0,
                        abs(math.exp(root) + root - 2.0), 1e-12, mode="abs", theory="substitution"))
    quad = integrate(math.sin, 0.0, math.pi, n=2000, method="simpson")
    checks.append(Check("Simpson of sin over a half period", 2.0, quad, 1e-12, mode="abs",
                        theory="exact integral is 2"))
    xs = [0.0, 1.0, 2.0, 3.0, 4.0]
    ys = [0.0, 1.0, 4.0, 9.0, 16.0]
    checks.append(Check("natural cubic spline reproduces x^2 interior nodes", 4.0,
                        natural_cubic_spline(xs, ys, 2.0), 1e-9, mode="abs",
                        theory="interpolation must be exact at the nodes"))
    checks.append(Check("linear interpolation midpoint", 2.5, linear_interp(xs, ys, 1.5), 1e-12,
                        mode="abs", theory="(1+4)/2"))
    area = cumtrapz([0.0, 1.0, 2.0], [1.0, 1.0, 1.0])[-1]
    checks.append(Check("cumtrapz of a constant", 2.0, area, 1e-12, mode="abs",
                        theory="integral of 1 over 2 s"))
    return checks


def _kernel_case() -> CaseResult:
    started = time.perf_counter()
    checks = kernel_checks()
    from .framework import Case
    case = Case(id="KERNEL-01", title="kubara.math kernels vs independent oracles",
                category="numerical-kernel", netlist="", analysis="n/a")
    return CaseResult(case=case, checks=checks, engine_ok=True,
                      runtime_ms=(time.perf_counter() - started) * 1000.0,
                      verification={"note": "engine modules tested directly"})
