/* Kubara Lab — numerical computing API
 * ------------------------------------------------------------------
 * Adds capabilities on top of js/lang/library.js using kernels from
 * js/num/kernel.js: sparse systems, conditioning diagnostics, eigen-system
 * verification, cubic-spline interpolation, stiff ODE comparison, and
 * gradient/BFGS optimisation with convergence history.
 * Every function takes the interpreter as its 3rd argument (a, nargout, I).
 */
(function () {
  'use strict';
  const rv = v => M(v).d.slice();
  function kv(v) { if (typeof v === 'string') return str(v, true); if (Array.isArray(v)) return row(v.map(x => (typeof x === 'string' ? str(x, true) : x))); return v; }
  const SV = o => { const p = Object.create(null); for (const k in o) { const v = o[k]; p[k] = (v && typeof v === 'object' && (v.t === 'm' || v.t === 'cell' || v.t === 'struct')) ? v : kv(v); } return struct(p); };

  def({
    /* ---------- sparse linear systems ---------- */
    kubara_sparse_solve: (a, n, I) => {
      need(a, 2, 'kubara_sparse_solve');
      const A = M(a[0]), b = rv(a[1]);
      const method = a[2] ? S(a[2]).toLowerCase() : 'auto';
      if (A.r !== A.c) err('kubara_sparse_solve: the system matrix must be square.');
      const N = A.r;
      if (b.length !== N) err('kubara_sparse_solve: the right-hand side has ' + b.length + ' entries but the matrix is ' + N + 'x' + N + '.');
      const rows = [], cols = [], vals = [];
      for (let c = 0; c < N; c++) for (let r = 0; r < N; r++) { const v = A.d[r + c * N]; if (v !== 0) { rows.push(r); cols.push(c); vals.push(v); } }
      const S0 = K.csr(N, N, rows, cols, vals);
      if (!S0.ok) err(S0.info);
      const dense = K.dense(A);
      const sym = (() => { for (let i = 0; i < N; i++)for (let j = 0; j < N; j++) if (Math.abs(A.d[i + j * N] - A.d[j + i * N]) > 1e-12) return false; return true; })();
      const spd = K.cholD(dense).ok;
      let x = null, algo = '', iters = -1, relres =NaN;
      if (method === 'cg' || (method === 'auto' && sym && spd)) {
        const r0 = K.cg(S0, Float64Array.from(b), 1e-11);
        if (r0.ok) { x = r0.x; algo = 'conjugate gradient (symmetric positive definite)'; iters = r0.iters; relres = r0.res; }
        else if (method === 'cg') err(r0.info);
      }
      if (!x && (method === 'bicgstab' || method === 'auto')) {
        const r0 = K.bicgstab(S0, Float64Array.from(b), 1e-11);
        if (r0.ok) { x = r0.x; algo = 'BiCGSTAB (general sparse, Jacobi preconditioned)'; iters = r0.iters; relres = r0.res; }
        else if (method === 'bicgstab') err(r0.info);
      }
      if (!x) { x = K.solveD(dense, Float64Array.from(b), 1); algo = 'direct LU with partial pivoting and iterative refinement'; }
      const Ax = K.spmv(S0, x);
      let maxAbs = 0, bNorm = 0;
      for (let i = 0; i < N; i++) { maxAbs = Math.max(maxAbs, Math.abs(Ax[i] - b[i])); bNorm = Math.max(bNorm, Math.abs(b[i])); }
      void relres;
      return SV({
        x: simp(col(Array.from(x))), algorithm: str(algo, true),
        iterations: iters, nnz: rows.length, density: rows.length / (N * N),
        residual: maxAbs, relative_residual: maxAbs / (bNorm || 1),
        symmetric: sym, positive_definite: spd, size: N
      });
    },
    /* Tridiagonal Thomas solver - genuinely O(n) */
    kubara_thomas: a => {
      need(a, 4, 'kubara_thomas');
      const r = K.thomas(rv(a[0]), rv(a[1]), rv(a[2]), rv(a[3]));
      if (!r.ok) err(r.info);
      return SV({ x: col(Array.from(r.x)), order: rv(a[1]).length, algorithm: str('Thomas tridiagonal algorithm (O(n))', true) });
    },
    /* 2-D Laplace/Poisson relaxation over a sparse stencil */
    kubara_laplace: a => {
      need(a, 4, 'kubara_laplace');
      const nx = Math.floor(N(a[0])), ny = Math.floor(N(a[1])), bc = M(a[2]), iters = Math.floor(N(a[3]));
      if (!(nx >= 3 && ny >= 3)) err('kubara_laplace needs a grid of at least 3 x 3.');
      if (bc.r !== ny || bc.c !== nx) err('The boundary template must be ' + ny + ' rows by ' + nx + ' columns.');
      if (iters < 1) err('The sweep count must be at least 1.');
      const u = Float64Array.from(bc.d), tmp = new Float64Array(nx * ny);
      const fixed = bc.d.map(v => v !== 0);
      let delta = Infinity, k = 0;
      for (; k < iters; k++) {
        tmp.set(u);
        for (let j = 1; j < ny - 1; j++) for (let i = 1; i < nx - 1; i++) {
          const q = i + j * nx;
          if (fixed[q]) continue;
          u[q] = 0.25 * (u[q - 1] + u[q + 1] + u[q - nx] + u[q + nx]);
        }
        delta = 0;
        for (let q = 0; q < u.length; q++) delta = Math.max(delta, Math.abs(u[q] - tmp[q]));
        if (delta < 1e-13) { k++; break; }
      }
      return SV({ u: mat(ny, nx, Array.from(u)), sweeps: k, max_change: delta, converged: delta < 1e-9, grid: row([ny, nx]) });
    },
    /* ---------- conditioning diagnostics ---------- */
    kubara_condition: a => {
      need(a, 1, 'kubara_condition');
      const A = M(a[0]);
      if (A.r !== A.c) err('kubara_condition needs a square matrix.');
      const N = A.r, Ad = K.dense(A);
      const sv = B.svd ? B.svd([a[0]], 1, null) : null;
      let list = null;
      try { list = sv && sv.d ? sv.d.slice().sort((x, y) => y - x) : (Array.isArray(sv) ? sv.slice().sort((x, y) => y - x) : null); } catch (e) { list = null; }
      const cn = K.condD(Ad), lu = K.luD(Ad), det = K.detLogD(Ad);
      let growth = NaN;
      if (lu.ok) { let amax = 0; for (const v of A.d) amax = Math.max(amax, Math.abs(v)); let umax = 0; for (let i = 0; i < N; i++) for (let j = i; j < N; j++) umax = Math.max(umax, Math.abs(lu.lu[i * N + j])); growth = amax ? umax / amax : 1; }
      const verdict = Math.abs(det.det) < 1e-300 ? 'exactly singular' : cn > 1e12 ? 'numerically singular at double precision' : cn > 1e8 ? 'ill-conditioned: more than 8 digits lost' : 'well conditioned';
      return SV({
        cond_1norm: cn, cond_2norm: list ? list[0] / list[list.length - 1] : NaN,
        smallest_singular_value: list ? list[list.length - 1] : NaN,
        determinant: det.det, log_abs_determinant: det.logabs,
        digits_reliable: Math.max(0, 15.95 - Math.log10(Math.max(1, cn))),
        lu_pivot_growth: growth, lu_ok: !!lu.ok,
        assessment: str(verdict, true), size: N
      });
    },
    /* ---------- eigen-system with residual verification ---------- */
    kubara_eigen_report: a => {
      need(a, 1, 'kubara_eigen_report');
      const A = M(a[0]); if (A.r !== A.c) err('kubara_eigen_report needs a square matrix.');
      const N = A.r;
      const ev = eig(A, true);                     // [V, D] from engine.js
      const V = M(ev[0]), D = M(ev[1]);
      // eig(A,true) returns the diagonal MATRIX D, so read its diagonal entries.
      const lr = new Array(N), li = new Array(N).fill(0);
      for (let j = 0; j < N; j++) { lr[j] = D.d[j + j * N] || 0; li[j] = D.i ? (D.i[j + j * N] || 0) : 0; }
      const Vr = V.d, Vi = V.i ? V.i.slice() : new Array(V.d.length).fill(0);
      let worst = 0, scale = 0;
      for (let j = 0; j < N; j++) {
        for (let i = 0; i < N; i++) {
          let re = 0, im = 0;
          for (let k = 0; k < N; k++) { const av = A.d[i + k * N], vr = Vr[k + j * N], vi = Vi[k + j * N]; re += av * vr; im += av * vi; }
          const er = re - (lr[j] * Vr[i + j * N] - li[j] * Vi[i + j * N]);
          const ei = im - (lr[j] * Vi[i + j * N] + li[j] * Vr[i + j * N]);
          worst = Math.max(worst, Math.hypot(er, ei));
          scale = Math.max(scale, Math.abs(re), Math.abs(im));
        }
      }
      let sym = true;
      for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) if (Math.abs(A.d[i + j * N] - A.d[j + i * N]) > 1e-12) sym = false;
      const absc = Math.max.apply(null, lr), rad = Math.max.apply(null, lr.map((v, i) => Math.hypot(v, li[i])));
      const stable = li.every(v => Math.abs(v) < 1e-7)
        ? (absc < -1e-12 ? 'asymptotically stable (all eigenvalues negative)' : absc > 1e-12 ? 'unstable (a positive eigenvalue exists)' : 'marginally stable (zero eigenvalue present)')
        : (absc < 0 ? 'stable focus (decaying oscillation)' : 'unstable focus (growing oscillation)');
      return SV({
        values: mat(1, N, lr.slice(), li.slice()), vectors: simp(V), residual_max: worst, residual_relative: worst / (scale || 1),
        symmetric: sym, spectral_abscissa: absc, spectral_radius: rad,
        classification: str(stable, true)
      });
    },
    /* ---------- natural cubic spline (tridiagonal, exact) ---------- */
    kubara_spline: (a, n, I) => {
      need(a, 2, 'kubara_spline');
      const x = rv(a[0]), y = rv(a[1]);
      if (x.length < 3) err('kubara_spline needs at least 3 data points.');
      if (y.length !== x.length) err('kubara_spline: x and y must have the same length.');
      for (let i = 1; i < x.length; i++) if (!(x[i] > x[i - 1])) err('kubara_spline needs strictly increasing x values (x[' + i + '] = ' + x[i] + ' is not greater than ' + x[i - 1] + ').');
      const N = x.length, h = new Array(N - 1), rhs = new Array(N).fill(0);
      for (let i = 0; i < N - 1; i++) h[i] = x[i + 1] - x[i];
      for (let i = 1; i < N - 1; i++) rhs[i] = 6 * ((y[i + 1] - y[i]) / h[i] - (y[i] - y[i - 1]) / h[i - 1]);
      const dl = new Array(N).fill(1), lo = new Array(N).fill(0), ul = new Array(N).fill(0);
      lo[0] = 0; ul[0] = 0; dl[0] = 1; rhs[0] = 0;
      dl[N - 1] = 1; lo[N - 1] = 0; ul[N - 1] = 0;
      for (let i = 1; i < N - 1; i++) { dl[i] = 2 * (h[i - 1] + h[i]); ul[i] = h[i - 1]; lo[i] = h[i]; }
      const th = K.thomas(lo, dl, ul, rhs);
      if (!th.ok) err('The spline system could not be solved: ' + th.info);
      const d2 = Array.from(th.x);
      const at = t => {
        let i = 0; while (i < N - 2 && t > x[i + 1]) i++;
        if (t < x[0]) i = 0; if (t > x[N - 1]) i = N - 2;
        const hh = x[i + 1] - x[i], A2 = (x[i + 1] - t) / hh, B2 = (t - x[i]) / hh;
        return A2 * y[i] + B2 * y[i + 1] + ((A2 * A2 * A2 - A2) * d2[i] + (B2 * B2 * B2 - B2) * d2[i + 1]) * hh * hh / 6;
      };
      const q = a[2] ? rv(a[2]) : null;
      const xs = []; for (let i = 0; i < 400; i++) xs.push(x[0] + (x[N - 1] - x[0]) * i / 399);
      return SV({
        x: row(x), y: row(y), second_derivative: row(d2),
        fine_x: row(xs), fine_y: row(xs.map(at)),
        query: q ? row(q.map(at)) : row([]),
        reproduces_nodes: Math.max.apply(null, x.map((v, i) => Math.abs(at(v) - y[i]))),
        method: str('natural cubic spline solved with the Thomas algorithm', true)
      });
    },
    /* ---------- ODE: explicit vs implicit stability comparison ---------- */
    kubara_stiff_test: (a, n, I) => {
      need(a, 3, 'kubara_stiff_test');
      const f = a[0], tEnd = N(a[1]), y0 = rv(a[2]);
      const lam = a[3] === undefined ? -50 : N(a[3]);
      const rhs = (t, y) => M(I.callFn(f, [t, simp(col(y))], 1)[0]).d;
      const steps = Math.max(10, Math.round(tEnd * 50));
      const h = tEnd / steps;
      // explicit Euler
      let ye = y0.slice(), te = 0, ex = [[0, ye.slice()]];
      for (let k = 0; k < steps; k++) { const f0 = rhs(te, ye); ye = ye.map((v, i2) => v + h * f0[i2]); te += h; ex.push([te, ye.slice()]); if (ye.some(v => !Number.isFinite(v))) break; }
      // exact solution of y' = lam*y used as an independent reference
      const ref = ex.map(p => [p[0], y0.map(v => v * Math.exp(lam * p[0]))]);
      // trapezoidal (A-stable) on the same grid
      let zt = y0.slice(), tt = 0, tr = [[0, zt.slice()]];
      for (let k = 0; k < steps; k++) {
        const fn = rhs(tt, zt);
        zt = zt.map((v, i2) => (v + h / 2 * fn[i2]) / (1 - h / 2 * lam));
        tt += h; tr.push([tt, zt.slice()]);
      }
      let eE = 0, eT = 0;
      for (let i = 0; i < ref.length; i++) { eE = Math.max(eE, Math.max.apply(null, ref[i][1].map((v, j) => Math.abs(ex[i][1][j] - v)))); if (tr[i]) eT = Math.max(eT, Math.max.apply(null, ref[i][1].map((v, j) => Math.abs(tr[i][1][j] - v)))); }
      const finite = ex[ex.length - 1][1].every(v => Number.isFinite(v));
      return SV({
        time: row(ex.map(p => p[0])), exact: mat(ref.length, y0.length, ref.flatMap(p => p[1])),
        explicit_euler: mat(ex.length, y0.length, ex.flatMap(p => p[1])),
        trapezoidal: mat(tr.length, y0.length, tr.flatMap(p => p[1])),
        explicit_error: finite ? eE : Infinity, trapezoidal_error: eT,
        explicit_bounded: finite, ratio: finite && eT > 0 ? eE / eT : Infinity,
        h: h, lambda: lam,
        conclusion: str(finite && eE > 10 * eT ? 'the problem is stiff for explicit Euler but trapezoidal remains accurate' : finite ? 'both methods track the reference on this step size' : 'explicit Euler became unbounded: the step size exceeds the stability limit h < 2/|lambda| = ' + (2 / Math.abs(lam)).toExponential(3), true)
      });
    },
    /* ---------- optimisation ---------- */
    kubara_optimize: (a, n, I) => {
      need(a, 2, 'kubara_optimize');
      const f = a[0], x0 = rv(a[1]);
      const mp = a[2] && a[2].t === 'struct' ? a[2].d[0] : new Map();
      const o = new Map(); mp.forEach((v, k) => { o.set(k, v); o.set(String(k).toLowerCase(), v); });
      const method = (o.has('method') ? S(o.get('method')).toLowerCase() : 'bfgs');
      const tol = o.has('tol') ? N(o.get('tol')) : 1e-10;
      const itMax = o.has('iter') ? Math.floor(N(o.get('iter'))) : 300;
      const call = x => M(I.callFn(f, [simp(col(x))], 1)[0]).d[0];
      const gradOf = x => { const g = new Array(x.length), h = 1e-6; for (let i = 0; i < x.length; i++) { const p = x.slice(), q = x.slice(); p[i] += h; q[i] -= h; g[i] = (call(p) - call(q)) / (2 * h); } return g; };
      let x = x0.slice(), hist = [], it = 0, status = '';
      if (method === 'bfgs' || method === 'quasi-newton') {
        const N2 = x.length;
        let Hm = Array.from({ length: N2 }, (_, i) => Array.from({ length: N2 }, (_, j) => i === j ? 1 : 0));
        for (; it < itMax; it++) {
          const g = gradOf(x), gn = Math.sqrt(g.reduce((s, v) => s + v * v, 0));
          hist.push(call(x));
          if (gn < tol) { status = 'converged: gradient norm ' + gn.toExponential(2); break; }
          const p = Array.from({ length: N2 }, (_, i) => -Hm[i].reduce((s, v, j) => s + v * g[j], 0));
          let alpha = 1, fx = call(x), slope = g.reduce((s, v, i) => s + v * p[i], 0), nx = x.slice(), ok = false;
          for (let q = 0; q < 40; q++) {
            nx = x.map((v, i) => v + alpha * p[i]);
            if (call(nx) <= fx + 1e-4 * alpha * slope) { ok = true; break; }
            alpha *= 0.5;
          }
          if (!ok) { status = 'line search failed to decrease the objective'; break; }
          const g2 = gradOf(nx);
          const sV = nx.map((v, i) => v - x[i]), yV = g2.map((v, i) => v - g[i]);
          const sy = sV.reduce((acc, v, i) => acc + v * yV[i], 0);
          if (Math.abs(sy) > 1e-18) {
            const rho = 1 / sy;
            const Hy = Array.from({ length: N2 }, (_, i) => Hm[i].reduce((acc, v, j) => acc + v * yV[j], 0));
            const yHy = yV.reduce((acc, v, i) => acc + v * Hy[i], 0);
            for (let i = 0; i < N2; i++) for (let j = 0; j < N2; j++) Hm[i][j] = Hm[i][j] - rho * (sV[i] * Hy[j] + Hy[i] * sV[j]) + rho * rho * (sy + yHy) * sV[i] * sV[j];
          }
          x = nx;
        }
      } else {
        for (; it < itMax; it++) {
          const g = gradOf(x), gn = Math.sqrt(g.reduce((s, v) => s + v * v, 0));
          hist.push(call(x));
          if (gn < tol) { status = 'converged: gradient norm ' + gn.toExponential(2); break; }
          let alpha = 1, fx = call(x), nx = x, ok = false;
          for (let q = 0; q < 40; q++) { nx = x.map((v, i) => v - alpha * g[i]); if (call(nx) < fx) { ok = true; break; } alpha *= 0.5; }
          if (!ok) { status = 'gradient descent stalled'; break; }
          x = nx;
        }
      }
      if (!status) status = 'stopped at the iteration limit (' + itMax + ')';
      const gF = gradOf(x);
      return SV({
        x: col(x), fmin: call(x), iterations: hist.length,
        gradient_norm: Math.sqrt(gF.reduce((s, v) => s + v * v, 0)),
        history: row(hist), method: str(method, true), status: str(status, true)
      });
    },
    /* ---------- numerical differentiation accuracy study ---------- */
    kubara_derivative_order: (a, n, I) => {
      need(a, 3, 'kubara_derivative_order');
      const f = a[0], x0 = N(a[1]), exact = N(a[2]);
      const h = [], e2 = [], e4 = [];
      for (let k = -10; k <= -2; k++) {
        const d = Math.pow(2, k); h.push(d);
        const fv = t => M(I.callFn(f, [t], 1)[0]).d[0];
        e2.push(Math.abs((fv(x0 + d) - fv(x0)) / d - exact));
        // five-point central difference, fourth order accurate
        e4.push(Math.abs((-fv(x0 + 2 * d) + 8 * fv(x0 + d) - 8 * fv(x0 - d) + fv(x0 - 2 * d)) / (12 * d) - exact));
      }
      const hh = h.slice();
      /* Steps halve from one entry to the next, so the convergence exponent is
       * simply log2(error_k / error_{k+1}). Median over the range where the error
       * is dominated by truncation (not rounding) gives a stable estimate. */
      const slopeHalf = (lv) => {
        const rat = [];
        for (let i = 0; i + 1 < lv.length; i++) {
          const a = lv[i], b = lv[i + 1], ha = hh[i], hb = hh[i + 1];
          if (!(a > 1e-15 && b > 1e-15 && a < 1e-1 && b < 1e-1 && ha !== hb)) continue;
          rat.push(Math.log(b / a) / Math.log(hb / ha));
        }
        if (rat.length < 2) return NaN;
        rat.sort((x, y) => x - y);
        return rat[Math.floor(rat.length / 2)];
      };
      const slope = (lv) => { const m = lv.length; let sx = 0, sy = 0, sxy = 0, sxx = 0; for (let i = 0; i < m; i++) { const X = Math.log2(lv[i] > 0 ? lv[i] : 1e-300), Y = Math.log2(hh[i] > 0 ? hh[i] : 1e-300); sxx += X * X; sx += X; sy += Y; sxy += X * Y; } return (m * sxy - sx * sy) / (m * sxx - sx * sx || 1); };
      return SV({
        step: row(h), forward_error: row(e2), central_error: row(e4),
        forward_convergence_exponent: slopeHalf(e2), central_convergence_exponent: slopeHalf(e4),
        note: str('an exponent near 1 means first order, near 2 means second order; very small steps lose accuracy through rounding', true)
      });
    }
  });
})();
