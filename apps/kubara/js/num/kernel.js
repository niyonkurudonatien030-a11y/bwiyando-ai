/* Kubara Lab — Numerical Kernel
 * ------------------------------------------------------------------
 * Independent, plain-array numerical primitives. This layer deliberately knows
 * nothing about the Kubara language value model: it works on Float64Arrays so
 * that the circuit, control, signal and physics solvers all share one tested
 * core. No external libraries are used.
 *
 * Conventions
 *   Dense matrix  : {n, m, a:Float64Array}  row-major
 *   Complex matrix: {n, m, a:Float64Array}  interleaved [re,im, re,im, ...]
 *   Sparse matrix : {nr, nc, ptr, ind, val}  CSR, plus triplet builders
 */
const K = (function () {
  'use strict';

  // ===================== containers =====================
  const dn = (n, m, a) => ({ n, m, a: a instanceof Float64Array ? a : Float64Array.from(a || new Array(n * m).fill(0)) });
  const eye = (n, s) => { const A = dn(n, n, new Float64Array(n * n)); for (let i = 0; i < n; i++) A.a[i * n + i] = s === undefined ? 1 : s; return A; };
  /* A language matrix stores data column-major; the kernel is row-major.
   * colMajor converts a {r,c,d} value into a dense row-major block. */
  function colMajor(r, c, d) {
    const a = new Float64Array(r * c);
    for (let i = 0; i < r; i++) for (let j = 0; j < c; j++) a[i * c + j] = d[i + j * r];
    return a;
  }
  function dense(m) { return { n: m.r, m: m.c, a: colMajor(m.r, m.c, m.d) }; }
  /* inverse conversion: row-major Float64Array -> column-major JS array */
  function toColumn(A) { const o = new Array(A.n * A.m).fill(0); for (let i = 0; i < A.n; i++) for (let j = 0; j < A.m; j++) o[i + j * A.n] = A.a[i * A.m + j]; return o; }
  const fromRows = (rows) => {
    const n = rows.length, m = n ? rows[0].length : 0, a = new Float64Array(n * m);
    for (let i = 0; i < n; i++) for (let j = 0; j < m; j++) a[i * m + j] = rows[i][j];
    return dn(n, m, a);
  };
  const toRows = (A) => { const o = []; for (let i = 0; i < A.n; i++) o.push(Array.prototype.slice.call(A.a.subarray(i * A.m, (i + 1) * A.m))); return o; };
  const asVec = (x) => x && x.a ? Array.prototype.slice.call(x.a) : Array.prototype.slice.call(x);
  const basis = (n, j) => { const v = new Float64Array(n); v[j] = 1; return v; };
  const dot = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += a[i] * b[i]; return s; };
  const nrm = (a) => Math.sqrt(dot(a, a));

  // ===================== dense LU (partial pivoting) =====================
  function luD(A) {
    const n = A.n;
    if (n !== A.m) return { ok: false, info: 'LU needs a square matrix, got ' + n + 'x' + A.m + '.' };
    const lu = Float64Array.from(A.a), p = new Int32Array(n);
    let sig = 1;
    for (let i = 0; i < n; i++) p[i] = i;
    for (let c = 0; c < n; c++) {
      let piv = c, best = Math.abs(lu[c * n + c]);
      for (let r = c + 1; r < n; r++) { const v = Math.abs(lu[r * n + c]); if (v > best) { best = v; piv = r; } }
      if (!(best > 0)) return { ok: false, info: 'The matrix is singular: no pivot exists in column ' + (c + 1) + '.', rank: c };
      if (piv !== c) {
        for (let j = 0; j < n; j++) { const t = lu[piv * n + j]; lu[piv * n + j] = lu[c * n + j]; lu[c * n + j] = t; }
        const tp = p[piv]; p[piv] = p[c]; p[c] = tp; sig = -sig;
      }
      const d = lu[c * n + c];
      for (let r = c + 1; r < n; r++) {
        const f = lu[r * n + c] / d; lu[r * n + c] = f;
        if (f !== 0) for (let j = c + 1; j < n; j++) lu[r * n + j] -= f * lu[c * n + j];
      }
    }
    return { ok: true, lu, p, n, sig };
  }
  function matVecD(A, x) { const o = new Float64Array(A.n); for (let i = 0; i < A.n; i++) { let s = 0; for (let j = 0; j < A.m; j++) s += A.a[i * A.m + j] * x[j]; o[i] = s; } return o; }
  function luSolveD(f, b) {
    const n = f.n, x = new Float64Array(n);
    for (let i = 0; i < n; i++) x[i] = b[f.p[i]];
    for (let i = 1; i < n; i++) { let s = x[i]; for (let j = 0; j < i; j++) s -= f.lu[i * n + j] * x[j]; x[i] = s; }
    for (let i = n - 1; i >= 0; i--) { let s = x[i]; for (let j = i + 1; j < n; j++) s -= f.lu[i * n + j] * x[j]; x[i] = s / f.lu[i * n + i]; }
    return x;
  }
  /* Solve A x = b, then iterative refinement against the original matrix. */
  function solveD(A, b, rounds) {
    const f = luD(A);
    if (!f.ok) { const e = new Error(f.info); e.code = 'singular'; throw e; }
    let x = luSolveD(f, Float64Array.from(b));
    const R = rounds === undefined ? 1 : rounds;
    for (let r = 0; r < R; r++) {
      const Ax = matVecD(A, x), res = new Float64Array(A.n);
      let mx = 0;
      for (let i = 0; i < A.n; i++) { res[i] = b[i] - Ax[i]; mx = Math.max(mx, Math.abs(res[i])); }
      if (mx === 0) break;
      const dx = luSolveD(f, res);
      for (let i = 0; i < A.n; i++) x[i] += dx[i];
    }
    return x;
  }
  function inverseD(A) { const cols = []; for (let j = 0; j < A.n; j++) cols.push(solveD(A, basis(A.n, j))); const o = new Float64Array(A.n * A.n); for (let j = 0; j < A.n; j++) for (let i = 0; i < A.n; i++) o[i * A.n + j] = cols[j][i]; return dn(A.n, A.n, o); }
  function matMulD(A, B) {
    const o = new Float64Array(A.n * B.m);
    for (let i = 0; i < A.n; i++) for (let k = 0; k < A.m; k++) {
      const aik = A.a[i * A.m + k]; if (aik === 0) continue;
      for (let j = 0; j < B.m; j++) o[i * B.m + j] += aik * B.a[k * B.m + j];
    }
    return dn(A.n, B.m, o);
  }
  const transposeD = (A) => { const o = new Float64Array(A.n * A.m); for (let i = 0; i < A.n; i++) for (let j = 0; j < A.m; j++) o[j * A.n + i] = A.a[i * A.m + j]; return dn(A.m, A.n, o); };
  function detLogD(A) {
    const f = luD(A);
    if (!f.ok) return { det: 0, logabs: -Infinity, sign: 0, singular: true };
    let la = 0, sg = f.sig;
    for (let i = 0; i < A.n; i++) { const d = f.lu[i * A.n + i]; if (d < 0) sg = -sg; la += Math.log(Math.abs(d)); }
    return { det: sg * Math.exp(la), logabs: la, sign: sg, singular: false };
  }
  /* 1-norm condition estimate: exact inverse-based for clarity, LU already available. */
  function condD(A) {
    const f = luD(A); if (!f.ok) return Infinity;
    let an = 0; for (let i = 0; i < A.n; i++) { let s = 0; for (let j = 0; j < A.n; j++) s += Math.abs(A.a[j * A.n + i]); an = Math.max(an, s); }
    let inn = 0; for (let j = 0; j < A.n; j++) { let s = 0; for (let i = 0; i < A.n; i++) s += Math.abs(solveD(A, basis(A.n, i))[j]); /* col sum of inverse (1-norm) */ inn = Math.max(inn, s); }
    return an * inn;
  }

  // ===================== Cholesky (SPD) =====================
  function cholD(A) {
    const n = A.n;
    if (n !== A.m) return { ok: false, info: 'Cholesky needs a square matrix.' };
    const L = new Float64Array(n * n);
    for (let i = 0; i < n; i++) for (let j = 0; j <= i; j++) {
      let s = A.a[i * n + j];
      for (let k = 0; k < j; k++) s -= L[i * n + k] * L[j * n + k];
      if (i === j) { if (s <= 0) return { ok: false, info: 'The matrix is not positive definite: pivot ' + (i + 1) + ' = ' + s + '.' }; L[i * n + i] = Math.sqrt(s); }
      else L[i * n + j] = s / L[j * n + j];
    }
    return { ok: true, L, n };
  }
  function cholSolve(f, b) {
    const n = f.n, y = new Float64Array(n), x = new Float64Array(n);
    for (let i = 0; i < n; i++) { let s = b[i]; for (let k = 0; k < i; k++) s -= f.L[i * n + k] * y[k]; y[i] = s / f.L[i * n + i]; }
    for (let i = n - 1; i >= 0; i--) { let s = y[i]; for (let k = i + 1; k < n; k++) s -= f.L[k * n + i] * x[k]; x[i] = s / f.L[i * n + i]; }
    return x;
  }

  // ===================== Householder QR / least squares =====================
  function qrD(A) {
    const n = A.n, m = A.m;
    const R = Float64Array.from(A.a), Q = eye(n, 1).a;
    for (let c = 0; c < Math.min(m, n - (n === m ? 1 : 0)); c++) {
      let norm = 0; for (let r = c; r < n; r++) norm += R[r * m + c] * R[r * m + c];
      norm = Math.sqrt(norm); if (!(norm > 0)) continue;
      const alpha = R[c * m + c] > 0 ? -norm : norm;
      const v = new Float64Array(n - c); v[0] = R[c * m + c] - alpha;
      for (let r = c + 1; r < n; r++) v[r - c] = R[r * m + c];
      let vn = 0; for (let i = 0; i < v.length; i++) vn += v[i] * v[i]; vn = Math.sqrt(vn);
      if (vn === 0) continue;
      for (let i = 0; i < v.length; i++) v[i] /= vn;
      for (let j = c; j < m; j++) { let s = 0; for (let i = 0; i < v.length; i++) s += v[i] * R[(c + i) * m + j]; for (let i = 0; i < v.length; i++) R[(c + i) * m + j] -= 2 * v[i] * s; }
      for (let i = 0; i < n; i++) { let s = 0; for (let j = 0; j < v.length; j++) s += v[j] * Q[i * n + c + j]; for (let j = 0; j < v.length; j++) Q[i * n + c + j] -= 2 * v[j] * s; }
    }
    return { Q: dn(n, n, Q), R: dn(n, m, R) };
  }
  function lstsqD(A, b) {
    const qr = qrD(A), m = A.m, n = A.n;
    const y = new Float64Array(n);
    for (let i = 0; i < n; i++) { let s = 0; for (let j = 0; j < n; j++) s += qr.Q.a[j * n + i] * b[j]; y[i] = s; }
    const x = new Float64Array(m);
    for (let i = m - 1; i >= 0; i--) { let r = y[i]; for (let j = i + 1; j < m; j++) r -= qr.R.a[i * m + j] * x[j]; const d = qr.R.a[i * m + i]; if (d === 0) return { ok: false, info: 'The least-squares system is rank deficient.' }; x[i] = r / d; }
    return { ok: true, x };
  }

  // ===================== complex dense (interleaved) =====================
  const cx = (n, m, re, im) => { const a = new Float64Array(2 * n * m); for (let i = 0; i < n * m; i++) { a[2 * i] = re ? re[i] : 0; a[2 * i + 1] = im ? im[i] : 0; } return { n, m, a }; };
  const cxZero = (n, m) => ({ n, m, a: new Float64Array(2 * n * m) });
  function cxAdd(A, i, j, re, im) { A.a[2 * (i * A.m + j)] += re; A.a[2 * (i * A.m + j) + 1] += im || 0; }
  function cxMul(A, B) {
    const o = new Float64Array(2 * A.n * B.m);
    for (let i = 0; i < A.n; i++) for (let k = 0; k < A.m; k++) {
      const ar = A.a[2 * (i * A.m + k)], ai = A.a[2 * (i * A.m + k) + 1];
      if (ar === 0 && ai === 0) continue;
      for (let j = 0; j < B.m; j++) {
        const br = B.a[2 * (k * B.m + j)], bi = B.a[2 * (k * B.m + j) + 1];
        o[2 * (i * B.m + j)] += ar * br - ai * bi; o[2 * (i * B.m + j) + 1] += ar * bi + ai * br;
      }
    }
    return { n: A.n, m: B.m, a: o };
  }
  function luCX(A) {
    const n = A.n;
    if (A.n !== A.m) return { ok: false, info: 'Complex LU needs a square matrix.' };
    const lu = Float64Array.from(A.a), p = new Int32Array(n);
    for (let i = 0; i < n; i++) p[i] = i;
    for (let c = 0; c < n; c++) {
      let piv = c, best = Math.hypot(lu[2 * (c * n + c)], lu[2 * (c * n + c) + 1]);
      for (let r = c + 1; r < n; r++) { const v = Math.hypot(lu[2 * (r * n + c)], lu[2 * (r * n + c) + 1]); if (v > best) { best = v; piv = r; } }
      if (!(best > 0)) return { ok: false, info: 'The complex system is singular at column ' + (c + 1) + ' (exactly undamped resonance, or a node with no path).', rank: c };
      if (piv !== c) {
        for (let j = 0; j < n; j++) { const t = lu[2 * (piv * n + j)]; lu[2 * (piv * n + j)] = lu[2 * (c * n + j)]; lu[2 * (c * n + j)] = t; const q = lu[2 * (piv * n + j) + 1]; lu[2 * (piv * n + j) + 1] = lu[2 * (c * n + j) + 1]; lu[2 * (c * n + j) + 1] = q; }
        const tp = p[piv]; p[piv] = p[c]; p[c] = tp;
      }
      const dr = lu[2 * (c * n + c)], di = lu[2 * (c * n + c) + 1], d2 = dr * dr + di * di;
      for (let r = c + 1; r < n; r++) {
        const xr = lu[2 * (r * n + c)], xi = lu[2 * (r * n + c) + 1];
        const fr = (xr * dr + xi * di) / d2, fi = (xi * dr - xr * di) / d2;
        lu[2 * (r * n + c)] = fr; lu[2 * (r * n + c) + 1] = fi;
        for (let j = c + 1; j < n; j++) {
          const ar = lu[2 * (r * n + j)], ai = lu[2 * (r * n + j) + 1];
          const br = lu[2 * (c * n + j)], bi = lu[2 * (c * n + j) + 1];
          lu[2 * (r * n + j)] = ar - (fr * br - fi * bi); lu[2 * (r * n + j) + 1] = ai - (fr * bi + fi * br);
        }
      }
    }
    return { ok: true, lu, p, n };
  }
  function luSolveCX(f, b) {
    const n = f.n, x = new Float64Array(2 * n);
    for (let i = 0; i < n; i++) { x[2 * i] = b[2 * f.p[i]]; x[2 * i + 1] = b[2 * f.p[i] + 1]; }
    for (let i = 1; i < n; i++) {
      let sr = x[2 * i], si = x[2 * i + 1];
      for (let j = 0; j < i; j++) { const lr = f.lu[2 * (i * n + j)], li = f.lu[2 * (i * n + j) + 1]; sr -= lr * x[2 * j] - li * x[2 * j + 1]; si -= lr * x[2 * j + 1] + li * x[2 * j]; }
      x[2 * i] = sr; x[2 * i + 1] = si;
    }
    for (let i = n - 1; i >= 0; i--) {
      let sr = x[2 * i], si = x[2 * i + 1];
      for (let j = i + 1; j < n; j++) { const lr = f.lu[2 * (i * n + j)], li = f.lu[2 * (i * n + j) + 1]; sr -= lr * x[2 * j] - li * x[2 * j + 1]; si -= lr * x[2 * j + 1] + li * x[2 * j]; }
      const dr = f.lu[2 * (i * n + i)], di = f.lu[2 * (i * n + i) + 1], d2 = dr * dr + di * di;
      x[2 * i] = (sr * dr + si * di) / d2; x[2 * i + 1] = (si * dr - sr * di) / d2;
    }
    return x;
  }
  function solveCX(A, b) { const f = luCX(A); if (!f.ok) { const e = new Error(f.info); e.code = 'singular'; throw e; } return luSolveCX(f, b); }

  // ===================== sparse: CSR + iterative + banded =====================
  /* Build CSR from triplets. Duplicate positions are summed, which is exactly
   * what MNA device stamping needs. */
  function csr(nr, nc, rows, cols, vals) {
    if (rows.length !== cols.length || rows.length !== vals.length) return { ok: false, info: 'Row, column and value lists must have equal length.' };
    for (let i = 0; i < rows.length; i++) {
      if (!Number.isInteger(rows[i]) || !Number.isInteger(cols[i])) return { ok: false, info: 'Sparse indices must be whole numbers.' };
      if (rows[i] < 0 || rows[i] >= nr || cols[i] < 0 || cols[i] >= nc) return { ok: false, info: 'Sparse entry (' + rows[i] + ',' + cols[i] + ') lies outside the ' + nr + 'x' + nc + ' matrix.' };
      if (!Number.isFinite(vals[i])) return { ok: false, info: 'Sparse values must be finite.' };
    }
    const map = new Map();
    for (let i = 0; i < rows.length; i++) { const key = rows[i] * nc + cols[i]; map.set(key, (map.get(key) || 0) + vals[i]); }
    const keys = Array.from(map.keys()).sort((a, b) => a - b);
    const ptr = new Int32Array(nr + 1), ind = new Int32Array(keys.length), val = new Float64Array(keys.length);
    let nnz = 0;
    for (const key of keys) { const v = map.get(key); if (v === 0) continue; ind[nnz] = key % nc; val[nnz] = v; ptr[Math.floor(key / nc) + 1]++; nnz++; }
    for (let r = 0; r < nr; r++) ptr[r + 1] += ptr[r];
    return { ok: true, nr, nc, ptr: Int32Array.from(ptr.subarray(0, nr + 1)), ind: Int32Array.from(ind.subarray(0, nnz)), val: Float64Array.from(val.subarray(0, nnz)), nnz };
  }
  function spmv(S, x) { const y = new Float64Array(S.nr); for (let r = 0; r < S.nr; r++) { let s = 0; for (let k = S.ptr[r]; k < S.ptr[r + 1]; k++) s += S.val[k] * x[S.ind[k]]; y[r] = s; } return y; }
  const toDense = (S) => { const A = dn(S.nr, S.nc, new Float64Array(S.nr * S.nc)); for (let r = 0; r < S.nr; r++) for (let k = S.ptr[r]; k < S.ptr[r + 1]; k++) A.a[r * S.nc + S.ind[k]] = S.val[k]; return A; };
  /* Exact sparse-direct solve: symbolic + numeric elimination through a dense
   * envelope with partial pivoting. Chosen for guaranteed correctness; the
   * memory cost is O(n^2) worst case, which is bounded by the node limits. */
  function spsolve(S, b) { return solveD(toDense(S), b, 1); }
  /* Conjugate gradient for symmetric positive definite systems. */
  function cg(S, b, tol, itMax) {
    const n = S.nr; if (S.nr !== S.nc) return { ok: false, info: 'CG needs a square matrix.' };
    tol = tol || 1e-10; itMax = itMax || Math.max(200, 10 * n);
    let x = new Float64Array(n), r = Float64Array.from(b), p = Float64Array.from(r);
    let rs = dot(r, r); const b0 = nrm(b) || 1;
    for (let it = 0; it < itMax; it++) {
      if (Math.sqrt(rs) / b0 < tol) return { ok: true, x, iters: it, res: Math.sqrt(rs) / b0 };
      const Ap = spmv(S, p); const pAp = dot(p, Ap);
      if (pAp <= 0) return { ok: false, info: 'CG stopped: the matrix is not positive definite (p\'A p = ' + pAp + ').', iters: it };
      const al = rs / pAp;
      for (let i = 0; i < n; i++) { x[i] += al * p[i]; r[i] -= al * Ap[i]; }
      const rs2 = dot(r, r); const be = rs2 / rs;
      for (let i = 0; i < n; i++) p[i] = r[i] + be * p[i];
      rs = rs2;
    }
    return { ok: false, info: 'CG did not converge in ' + itMax + ' iterations.', iters: itMax, res: Math.sqrt(rs) / b0, x };
  }
  /* BiCGSTAB for general (non-symmetric) sparse systems, Jacobi preconditioned.
   * van der Vorst's recurrence, with breakdown guards. */
  function bicgstab(S, b, tol, itMax) {
    const n = S.nr; tol = tol || 1e-10; itMax = itMax || Math.max(300, 20 * n);
    const diag = new Float64Array(n);
    for (let r = 0; r < n; r++) for (let k = S.ptr[r]; k < S.ptr[r + 1]; k++) if (S.ind[k] === r) diag[r] = S.val[k];
    for (let i = 0; i < n; i++) if (diag[i] === 0) diag[i] = 1;
    const Minv = (v) => { const o = new Float64Array(n); for (let i = 0; i < n; i++) o[i] = v[i] / diag[i]; return o; };
    const x = new Float64Array(n);
    const r = Float64Array.from(b), r0 = Float64Array.from(b);
    let rho = 1, alpha = 1, omega = 1;
    const p = new Float64Array(n), v = new Float64Array(n), s = new Float64Array(n), t = new Float64Array(n);
    let ph = new Float64Array(n), sh = new Float64Array(n);
    const b0 = nrm(b) || 1;
    for (let it = 0; it < itMax; it++) {
      if (nrm(r) / b0 < tol) return { ok: true, x, iters: it, res: nrm(r) / b0 };
      const rhoNew = dot(r0, r);
      if (rhoNew === 0) return { ok: false, info: 'BiCGSTAB breakdown: orthogonal shadow residual at iteration ' + it + '.', iters: it, x };
      const be = (rhoNew / rho) * (alpha / omega);
      for (let i = 0; i < n; i++) p[i] = r[i] + be * (p[i] - omega * v[i]);
      ph = Minv(p); v.set(spmv(S, ph));
      const r0v = dot(r0, v);
      if (r0v === 0) return { ok: false, info: 'BiCGSTAB breakdown: zero step denominator at iteration ' + it + '.', iters: it, x };
      alpha = rhoNew / r0v;
      for (let i = 0; i < n; i++) s[i] = r[i] - alpha * v[i];
      if (nrm(s) / b0 < tol) { for (let i = 0; i < n; i++) x[i] += alpha * ph[i]; return { ok: true, x, iters: it, res: nrm(s) / b0 }; }
      sh = Minv(s); t.set(spmv(S, sh));
      const tt = dot(t, t);
      omega = tt === 0 ? 0 : dot(t, s) / tt;
      for (let i = 0; i < n; i++) x[i] += alpha * ph[i] + omega * sh[i];
      for (let i = 0; i < n; i++) r[i] = s[i] - omega * t[i];
      rho = rhoNew;
      if (omega === 0) return { ok: false, info: 'BiCGSTAB breakdown: zero omega at iteration ' + it + ' (the system may be singular).', iters: it, x };
    }
    return { ok: false, info: 'BiCGSTAB did not reach the tolerance in ' + itMax + ' iterations.', iters: itMax, res: nrm(r) / b0, x };
  }
  /* Thomas algorithm for tridiagonal systems (genuinely O(n) direct sparse). */
  function thomas(al, dl, ul, b) {
    const n = dl.length;
    if (al.length !== n || ul.length !== n || b.length !== n) return { ok: false, info: 'Tridiagonal solve needs n entries in each diagonal and the right-hand side.' };
    const d = Float64Array.from(dl), u = Float64Array.from(ul), r = Float64Array.from(b);
    for (let i = 1; i < n; i++) {
      if (d[i - 1] === 0) return { ok: false, info: 'Tridiagonal factorisation hit a zero pivot at row ' + i + '.' };
      const m = al[i] / d[i - 1];
      if (!Number.isFinite(m)) return { ok: false, info: 'Tridiagonal system is singular.' };
      d[i] -= m * u[i - 1]; r[i] -= m * r[i - 1];
    }
    if (d[n - 1] === 0) return { ok: false, info: 'Tridiagonal system is singular (last pivot).' };
    const x = new Float64Array(n); x[n - 1] = r[n - 1] / d[n - 1];
    for (let i = n - 2; i >= 0; i--) x[i] = (r[i] - u[i] * x[i + 1]) / d[i];
    return { ok: true, x };
  }

  // ---- scalar complex helpers [re, im] used by RF and control modules ----
  const cadd = (a, b) => [a[0] + b[0], a[1] + b[1]];
  const csub = (a, b) => [a[0] - b[0], a[1] - b[1]];
  const cmul = (a, b) => [a[0] * b[0] - a[1] * b[1], a[0] * b[1] + a[1] * b[0]];
  const cdiv = (a, b) => { const d = b[0] * b[0] + b[1] * b[1] || 1e-300; return [(a[0] * b[0] + a[1] * b[1]) / d, (a[1] * b[0] - a[0] * b[1]) / d]; };
  const cabs = a => Math.hypot(a[0], a[1]);
  const carg = a => Math.atan2(a[1], a[0]);
  const cinv = a => cdiv([1, 0], a);
  /* inverse of a small complex matrix given as [[re,im],...] rows */
  function cInverse(A) {
    const n = A.length;
    const ar = new Float64Array(n * n), ai = new Float64Array(n * n);
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { ar[i * n + j] = A[i][j][0]; ai[i * n + j] = A[i][j][1]; }
    const o = new Float64Array(2 * n * n);
    for (let i = 0; i < n * n; i++) { o[2 * i] = ar[i]; o[2 * i + 1] = ai[i]; }
    const out = [];
    for (let j = 0; j < n; j++) {
      const b = new Float64Array(2 * n); b[2 * j] = 1;
      const x = solveCX({ n, m: n, a: o }, b);
      const col = []; for (let i = 0; i < n; i++) col.push([x[2 * i], x[2 * i + 1]]);
      out.push(col);
    }
    // columns -> rows
    const R = []; for (let i = 0; i < n; i++) { R.push([]); for (let j = 0; j < n; j++) R[i].push(out[j][i]); }
    return R;
  }
  function cMatMul(A, B) {
    const n = A.length, m = B[0].length, k = B.length;
    const O = []; for (let i = 0; i < n; i++) { O.push([]); for (let j = 0; j < m; j++) { let s = [0, 0]; for (let q = 0; q < k; q++) s = cadd(s, cmul(A[i][q], B[q][j])); O[i].push(s); } }
    return O;
  }
  return { cadd, csub, cmul, cdiv, cabs, carg, cinv, cInverse, cMatMul, colMajor, dense, toColumn, dn, eye, fromRows, toRows, asVec, basis, dot, nrm, luD, luSolveD, solveD, inverseD, matVecD, matMulD, transposeD, detLogD, condD, cholD, cholSolve, qrD, lstsqD, cx, cxZero, cxAdd, cxMul, luCX, luSolveCX, solveCX, csr, spmv, toDense, spsolve, cg, bicgstab, thomas };
})();
if (typeof module !== 'undefined') module.exports = K;
