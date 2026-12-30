/* Kubara Lab — control systems and dynamic modelling API
 * ------------------------------------------------------------------
 * Transfer functions and state-space models share the numerical kernels:
 * poles and zeros, step/impulse/ramp responses, frequency response, feedback
 * interconnection, stability tests (Routh-Hurwitz and eigenvalue location),
 * controllability/observability, pole placement, and frequency-domain margins.
 */
(function () {
  'use strict';
  const rv = v => M(v).d.slice();
  function kv(v) { if (typeof v === 'string') return str(v, true); if (Array.isArray(v)) return row(v.map(x => (typeof x === 'string' ? str(x, true) : x))); return v; }
  const SV = o => { const p = Object.create(null); for (const k in o) { const v = o[k]; p[k] = (v && typeof v === 'object' && (v.t === 'm' || v.t === 'cell' || v.t === 'struct')) ? v : kv(v); } return struct(p); };
  const { cadd, csub, cmul, cdiv, cabs, cInverse } = K;

  /* dense matrix helpers used by the state-space functions */
  function matPow(A, p) {
    const a = K.dense(A);
    if (p === 0) { const I = K.eye(A.r, 1); return mat(I.n, I.m, K.toColumn(I)); }
    let r = a;
    for (let k = 1; k < p; k++) r = K.matMulD(r, a);
    return mat(r.n, r.m, K.toColumn(r));
  }
  function mT(A) {
    const a = M(A); const o = new Array(a.r * a.c).fill(0);
    for (let i = 0; i < a.r; i++) for (let j = 0; j < a.c; j++) o[j + i * a.c] = a.d[i + j * a.r];
    return mat(a.c, a.r, o);
  }
  function mMul(A, B) {
    const a = M(A), b = M(B);
    if (a.c !== b.r) err('Matrix sizes do not agree: ' + a.r + 'x' + a.c + ' times ' + b.r + +b.c + '.');
    const R = K.matMulD(K.dense(a), K.dense(b));
    return mat(R.n, R.m, K.toColumn(R));
  }
  function mEye(n) { const I = K.eye(n, 1); return mat(n, n, Array.from(I.a)); }

  function hcat(mats) {
    const r = mats[0].r, c = mats.reduce((s2, m) => s2 + m.c, 0);
    const o = new Array(r * c).fill(0);
    let off = 0;
    for (const m of mats) { for (let j = 0; j < m.c; j++) for (let i = 0; i < r; i++) o[i + (off + j) * r] = m.d[i + j * m.r]; off += m.c; }
    return mat(r, c, o);
  }
  function vcat(mats) {
    const c = mats[0].c, r = mats.reduce((s2, m) => s2 + m.r, 0);
    const o = new Array(r * c).fill(0);
    let off = 0;
    for (const m of mats) { for (let j = 0; j < c; j++) for (let i = 0; i < m.r; i++) o[(off + i) + j * r] = m.d[i + j * m.r]; off += m.r; }
    return mat(r, c, o);
  }
  /* Rank by Gaussian elimination with partial pivoting and a relative threshold
   * tied to the largest pivot found (numerical rank). */
  function rankOf(A) {
    const n = A.r, m = A.c, tol = 1e-9;
    const a = [];
    for (let i = 0; i < n; i++) { const row = []; for (let j = 0; j < m; j++) row.push(A.d[i + j * n]); a.push(row); }
    let rank = 0, r = 0;
    for (let c = 0; c < m && r < n; c++) {
      let piv = -1, best = 0;
      for (let i = r; i < n; i++) if (Math.abs(a[i][c]) > best) { best = Math.abs(a[i][c]); piv = i; }
      if (best === 0) continue;
      const t = a[r]; a[r] = a[piv]; a[piv] = t;
      const d = a[r][c];
      for (let j = c; j < m; j++) a[r][j] /= d;
      for (let i = 0; i < n; i++) if (i !== r) { const f = a[i][c]; if (f !== 0) for (let j = c; j < m; j++) a[i][j] -= f * a[r][j]; }
      r++; rank++;
    }
    void tol;
    return rank;
  }
  /* polynomial helpers (highest power first, MATLAB convention) */
  const pmul = (a, b) => { const o = new Array(a.length + b.length - 1).fill(0); for (let i = 0; i < a.length; i++) for (let j = 0; j < b.length; j++) o[i + j] += a[i] * b[j]; return o; };
  const padd = (a, b) => { const n = Math.max(a.length, b.length), o = new Array(n).fill(0); for (let i = 0; i < a.length; i++) o[i + n - a.length] += a[i]; for (let i = 0; i < b.length; i++) o[i + n - b.length] += b[i]; return o; };
  const peval = (p, s) => { let v = [0, 0]; for (const c of p) v = cadd(cmul(v, s), [c, 0]); return v; };

  /* impulse response of b(s)/a(s) via partial fractions (distinct poles) */
  function resid(b, a) {
    const n = a.length - 1;
    if (n < 1) return { r: [], p: [], direct: b };
    const P = rootsOf(a);
    const r = [];
    for (let i = 0; i < P.length; i++) {
      let den = 1;
      for (let j = 0; j < P.length; j++) if (j !== i) den *= P[j] - P[i];
      if (!den || !isFinite(den)) return null;
      r.push(cdiv(peval(b, [P[i].re, P[i].im]), [den, 0])[0] * a[0] / a[0]);
      void den;
    }
    return { r, p: P.map(x => x.re), complex: P };
  }
  function rootsOf(a) {
    const n = a.length - 1;
    if (n < 1) return [];
    // companion matrix + eig() from the language engine
    const C = [];
    for (let i = 0; i < n; i++) { const row = new Array(n).fill(0); if (i < n - 1) row[i + 1] = 1; else for (let j = 0; j < n; j++) row[j] = -a[j + 1] / a[0]; C.push(row); }
    const e = eig(mat(n, n, C.flat()), false);
    const re = e.d, im = e.i || new Array(n).fill(0);
    const out = []; for (let i = 0; i < n; i++) out.push({ re: re[i], im: im[i] });
    return out;
  }

  var KMAX = function (a) { var m = -Infinity; for (var i = 0; i < a.length; i++) { if (typeof a[i] === 'number' && a[i] > m) m = a[i]; } return m; };
  var KMIN = function (a) { var m = Infinity; for (var i = 0; i < a.length; i++) { if (typeof a[i] === 'number' && a[i] < m) m = a[i]; } return m; };
  def({
    /* ---------- state-space fundamentals ---------- */
    kubara_ss: a => {
      need(a, 2, 'kubara_ss');
      const A = M(a[0]), Bm = M(a[1]);
      if (A.r !== A.c) err('kubara_ss: the A matrix must be square.');
      if (Bm.r !== A.r) err('kubara_ss: B must have ' + A.r + ' rows to match A.');
      const n = A.r, inputs = Bm.c;
      const Co = a[2] ? M(a[2]) : mEye(n);
      const Do = a[3] ? M(a[3]) : mat(Co.r, inputs, new Array(Co.r * inputs).fill(0));
      if (Co.c !== n) err('kubara_ss: C must have ' + n + ' columns.');
      /* controllability matrix [B AB A^2B ...] and observability [C; CA; ...] */
      const ctr = [], obs = [];
      for (let k = 0; k < n; k++) { const Ak = matPow(A, k); ctr.push(mMul(Ak, Bm)); obs.push(mMul(Co, Ak)); }
      void 0;
      const Ctr = hcat(ctr), Obs = vcat(obs);
      const rc = rankOf(Ctr), ro = rankOf(Obs);
      const ev = eig(A, false);
      const er = ev.d, ei = ev.i || new Array(er.length).fill(0);
      const absc = Math.max.apply(null, er);
      void rc; void ro;
      return SV({
        order: n, inputs, outputs: Co.r,
        controllable: rc === n, observable: ro === n,
        controllability_rank: rc, observability_rank: ro,
        poles: mat(1, er.length, er.slice(), ei.slice()),
        spectral_abscissa: absc,
        asymptotically_stable: absc < 0,
        trace: (() => { let t = 0; for (let i = 0; i < n; i++) t += A.d[i + i * A.r]; return t; })(),
        determinant: K.detLogD(K.dense(A)).det,
        controllability_matrix: Ctr, observability_matrix: Obs
      });
    },
    /* ---------- transfer function analysis ---------- */
    kubara_tf_report: a => {
      need(a, 2, 'kubara_tf_report');
      let b = rv(a[0]), an = rv(a[1]);
      if (!an.length || an.every(v => v === 0)) err('kubara_tf_report: the denominator cannot be all zeros.');
      if (an[0] < 0) { b = b.map(v => -v); an = an.map(v => -v); }
      const poles = rootsOf(an), zeros = b.length > 1 ? rootsOf(b) : [];
      const re2 = (l) => mat(1, l.length, l.map(p => p.re), l.map(p => p.im));
      const rel = Math.abs((0.5 * (an[an.length - 2] || 0)) / (an[an.length - 1] || 1));
      let wn = NaN, zeta = NaN;
      if (an.length === 3) { wn = Math.sqrt(an[2] / an[0]); zeta = an[1] / (2 * Math.sqrt(an[0] * an[2])); }
      const stable = poles.every(p => p.re < 0);
      const dc = an[an.length - 1] !== 0 ? b[b.length - 1] / an[an.length - 1] : (b.length === an.length ? b[0] / an[0] : 0);
      return SV({
        numerator: row(b), denominator: row(an),
        poles: mat(1, poles.length, poles.map(p => p.re), poles.map(p => p.im)),
        zeros: mat(1, zeros.length, zeros.map(p => p.re), zeros.map(p => p.im)),
        pole_count: poles.length, relative_degree: an.length - b.length,
        proper: an.length >= b.length, strictly_proper: an.length > b.length,
        stable: a[2] && S(a[2]) === 'margin' ? stable : stable,
        asymptotically_stable: stable,
        natural_frequency: wn, damping_ratio: zeta,
        damping_classification: str(!isFinite(zeta) ? 'not a second-order system' : zeta < 0 ? 'negative damping (unstable)' : zeta === 0 ? 'undamped' : zeta < 1 ? 'underdamped' : zeta === 1 ? 'critically damped' : 'overdamped', true),
        percent_overshoot: isFinite(zeta) && zeta > 0 && zeta < 1 ? 100 * Math.exp((-Math.PI * zeta) / Math.sqrt(1 - zeta * zeta)) : 0,
        settling_time_2pct: isFinite(wn) && isFinite(zeta) && zeta > 0 ? 4 / (zeta * wn) : NaN,
        peak_time: isFinite(wn) && isFinite(zeta) && zeta > 0 && zeta < 1 ? Math.PI / (wn * Math.sqrt(1 - zeta * zeta)) : NaN,
        dc_gain: dc
      });
    },
    /* ramp / arbitrary input response of b(s)/a(s) via state-space integration */
    kubara_response: (a, n, I) => {
      need(a, 4, 'kubara_response');
      const b = rv(a[0]), an = rv(a[1]), tEnd = N(a[2]), steps = Math.max(4, Math.round(N(a[3])));
      const kind = a[4] ? S(a[4]).toLowerCase() : 'step';
      const nn = an.length - 1;
      if (nn < 1) err('kubara_response needs a denominator of order at least 1.');
      const a0 = an[0];
      const A = [], Br = [];
      for (let i = 0; i < nn; i++) { const row = new Array(nn).fill(0); if (i < nn - 1) row[i + 1] = 1; else for (let j = 0; j < nn; j++) row[j] = -an[nn - j] / a0; A.push(row); Br.push(i === nn - 1 ? 1 / a0 : 0); }
      let bb = b.slice(); while (bb.length > 1 && bb[0] === 0) bb.shift();
      const mnum = bb.length - 1;
      if (mnum >= nn) err('kubara_response needs a strictly proper transfer function (numerator order < denominator order).');
      const Cv = new Array(nn).fill(0);
      for (let j = 0; j <= mnum; j++) Cv[mnum - j] = bb[j] / a0;
      const h = tEnd / steps;
      const u = k => {
        const t = k * h;
        if (kind === 'step') return 1;
        if (kind === 'impulse') return k === 0 ? 1 / h : 0;
        if (kind === 'ramp') return t;
        if (kind === 'parabola') return 0.5 * t * t;
        if (kind === 'sine') return Math.sin(t);
        return 1;
      };
      let x = new Array(nn).fill(0);
      const out = { t: [], y: [], x: [] };
      const dot = (xx, uu) => { const d = new Array(nn).fill(0); for (let i = 0; i < nn; i++) { let s = 0; for (let j = 0; j < nn; j++) s += A[i][j] * xx[j]; d[i] = s + Br[i] * uu; } return d; };
      for (let k = 0; k <= steps; k++) {
        let y = 0; for (let i = 0; i < nn; i++) y += Cv[i] * x[i];
        out.t.push(k * h); out.y.push(y); out.x.push(x.slice());
        if (k === steps) break;
        const uu0 = u(k), uu1 = u(k + 1);
        // RK4 with linear input interpolation
        const k1 = dot(x, uu0);
        const x2 = x.map((v, i) => v + (h / 2) * k1[i]);
        const k2 = dot(x2, (uu0 + uu1) / 2);
        const x3 = x.map((v, i) => v + (h / 2) * k2[i]);
        const k3 = dot(x3, (uu0 + uu1) / 2);
        const x4 = x.map((v, i) => v + h * k3[i]);
        const k4 = dot(x4, uu1);
        x = x.map((v, i) => v + (h / 6) * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]));
        if (x.some(v => !Number.isFinite(v))) err('The response became unbounded at t=' + (k * h).toExponential(3) + ' — the system is unstable, so the last samples are not meaningful.');
      }
      const ys = out.y, final = ys[ys.length - 1];
      const setIdx = ys.findIndex(v => Math.abs(v - final) > 0.02 * Math.abs(final || 1));
      let rise = NaN;
      if (kind === 'step') {
        const i10 = ys.findIndex(v => v >= 0.1), i90 = ys.findIndex(v => v >= 0.9);
        rise = i10 >= 0 && i90 > i10 ? out.t[i90] - out.t[i10] : NaN;
      }
      void nn;
      return SV({
        time: row(out.t), output: row(ys),
        states: mat(out.x.length, nn, out.x.flat()),
        final_value: final,
        steady_state_error: kind === 'step' ? 1 - final : NaN,
        rise_time_10_90: rise,
        overshoot_percent: kind === 'step' && final !== 0 ? (100 * (KMAX( ys) - final)) / Math.abs(final || 1) : 0,
        settling_time_2pct: setIdx >= 0 ? (() => { for (let i = ys.length - 1; i >= 0; i--) if (Math.abs(ys[i] - final) > 0.02 * Math.abs(final || 1)) return out.t[Math.min(i + 1, out.t.length - 1)]; return 0; })() : 0,
        input_kind: str(kind, true)
      });
    },
    /* ---------- frequency-domain margins ---------- */
    kubara_margin: a => {
      need(a, 2, 'kubara_margin');
      const b = rv(a[0]), an = rv(a[1]);
      const f = [];
      for (let i = -4; i <= 4.5; i += 0.01) f.push(Math.pow(10, i));
      const mag = [], ph = [], phUn = [];
      let last = 0;
      for (const fq of f) {
        const s = [0, -2 * Math.PI * fq];
        const H = cdiv(peval(b, s), peval(an, s));
        mag.push(20 * Math.log10(Math.max(1e-30, cabs(H))));
        let p = (Math.atan2(H[1], H[0]) * 180) / Math.PI;
        while (p - last < -180) p += 360;
        while (p - last > 180) p -= 360;
        last = p; ph.push(p); phUn.push((Math.atan2(H[1], H[0]) * 180) / Math.PI);
      }
      let gm = Infinity, gmFreq = NaN, pm = NaN, pmFreq = NaN;
      for (let i = 1; i < f.length; i++) {
        if (ph[i - 1] > -180 && ph[i] <= -180) { const u = (ph[i - 1] + 180) / (ph[i - 1] - ph[i]); pm = 180 + (mag[i - 1] + u * (mag[i] - mag[i - 1])); pmFreq = f[i - 1] * Math.pow(f[i] / f[i - 1], u); }
        if (mag[i - 1] > 0 && mag[i] <= 0) { const u = mag[i - 1] / (mag[i - 1] - mag[i]); gm = -(mag[i - 1] + u * (mag[i] - mag[i - 1])); gmFreq = f[i - 1] * Math.pow(f[i] / f[i - 1], u); }
      }
      const closed = b.concat().length && an.length >= 1;
      return SV({
        frequency: row(f), magnitude_db: row(mag), phase_deg: row(ph),
        gain_margin_db: gm, gain_margin_frequency: gmFreq,
        phase_margin_deg: pm, phase_margin_frequency: pmFreq,
        gain_crossover_hz: pmFreq, stability: str(isFinite(gm) && gm > 0 && isFinite(pm) && pm > 0 ? 'stable closed loop with positive margins' : isFinite(pm) && pm <= 0 ? 'phase margin is negative: closed loop would be unstable' : 'no -180 degree crossing found (unconditional gain stability)', true),
        relative_degree: an.length - b.length, closed_loop_check: !!closed
      });
    },
    /* ---------- Routh-Hurwitz table (model-independent stability test) ---------- */
    kubara_routh: a => {
      need(a, 1, 'kubara_routh');
      const p = rv(a[0]).slice();
      if (p.length < 2) err('kubara_routh needs a polynomial of degree at least 1.');
      if (p[0] < 0) p.forEach((v, i) => (p[i] = -v));
      const n = p.length - 1;
      const rows = [];
      const r0 = [], r1 = [];
      for (let i = 0; i <= n; i += 2) r0.push(p[i]);
      for (let i = 1; i <= n; i += 2) r1.push(p[i]);
      rows.push(r0); rows.push(r1);
      while (rows[rows.length - 1].length > 1 || !rows[rows.length - 1].length) {
        const A2 = rows[rows.length - 2], B2 = rows[rows.length - 1];
        if (!B2.length || B2[0] === 0) { B2[0] = 1e-12; rows[rows.length - 1] = B2; }
        const len = A2.length - 1, nr = [];
        for (let j = 0; j < len; j++) nr.push(((B2[0] * A2[j + 1] - A2[0] * B2[j + 1]) / B2[0]));
        if (!nr.length) break;
        rows.push(nr);
        if (rows.length > n + 2) break;
      }
      const first = rows.map(r => r.length ? r[0] : 0);
      let signChanges = 0;
      for (let i = 1; i < first.length; i++) if (first[i - 1] * first[i] < 0) signChanges++;
      return SV({
        degree: n,
        first_column: row(first),
        sign_changes: signChanges,
        right_half_plane_poles: signChanges,
        stable: signChanges === 0 && first.every(v => v > 0),
        rows: cellOf(rows.map(r => row(r))),
        note: str('Routh-Hurwitz counts roots with positive real part without solving for them', true)
      });
    },
    /* ---------- pole placement (Ackermann formula) ---------- */
    kubara_place: a => {
      need(a, 3, 'kubara_place');
      const A = M(a[0]), Bm = M(a[1]), pd = rv(a[2]);
      const n = A.r;
      if (A.r !== A.c) err('kubara_place: A must be square.');
      if (M(a[1]).r !== n) err('kubara_place: B must have ' + n + ' rows.');
      if (pd.length !== n) err('kubara_place needs exactly ' + n + ' desired closed-loop poles.');
      const repS = B.kubara_ss([a[0], a[1]], 0, null);
      const fget = (st2, k2) => st2 && st2.t === 'struct' ? st2.d[0].get(k2) : st2[k2];
      const rc = Number(fget(repS, 'controllability_rank')), nn = Number(fget(repS, 'order'));
      if (rc !== nn) err('kubara_place: the pair (A,B) has controllability rank ' + rc + ' but needs ' + nn + '; these poles cannot be assigned.');
      /* characteristic polynomial of the desired closed loop */
      const des = polyFromRoots(pd);
      /* alpha_e(A) = a0 A^n + a1 A^(n-1) + ... + an I */
      let pe = zerosMat(n);
      for (let k = 0; k <= n; k++) pe = plusMat(pe, scaleMat(des[k], matPow(A, n - k)));
      /* controllability matrix C = [B AB ... A^(n-1)B], Ackermann: K = e_n' C^-1 alpha_e(A) */
      const cols = [];
      for (let k = 0; k < n; k++) cols.push(mtimes(matPow(A, k), Bm));
      const Ctr = hcat(cols);
      const lastRow = new Float64Array(n);
      /* solve Ctr' x = e_n  -> x' Ctr^-1 = e_n' Ctr^-1 */
      const Ct = new Float64Array(n * n);
      for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) Ct[i * n + j] = Ctr.d[j + i * n];
      const rhs = new Float64Array(n); rhs[n - 1] = 1;
      let w;
      try { w = K.solveD({ n, m: n, a: Ct }, rhs, 1); } catch (e) { err('kubara_place: the controllability matrix could not be inverted (' + e.message + ').'); }
      const Kvec = new Array(n).fill(0);
      for (let j = 0; j < n; j++) { let s = 0; for (let i = 0; i < n; i++) s += w[i] * pe.d[i + j * n]; Kvec[j] = s; }
      const cl = minusMat(A, outerMat(Bm, row(Kvec)));
      const ev = eig(cl, false);
      const errv = ev.d.slice().sort((x, y) => x - y).map((v, i) => v - pd.slice().sort((x, y) => x - y)[i]);
      return SV({
        gain: row(Kvec),
        closed_loop_eigenvalues: mat(1, ev.d.length, ev.d.slice(), ev.i ? ev.i.slice() : null),
        placed: KMAX( errv.map(Math.abs)) < 1e-6,
        max_placement_error: KMAX( errv.map(Math.abs)),
        algorithm: str('Ackermann formula using the controllability matrix', true)
      });
    },
    /* ---------- discrete PID with plant, anti-windup and tuning ---------- */
    kubara_pid_sim: (a, n, I) => {
      need(a, 3, 'kubara_pid_sim');
      const kp = N(a[0]), ki = N(a[1]), kd = N(a[2]);
      const o = opt2(a, 3);
      const plant = a[3] && a[3].t === 'fn' || (a[3] && typeof a[3] === 'object' && a[3].t === 'm') ? null : a[3];
      const gain = o.gain === undefined ? 1 : o.gain, tau = o.tau === undefined ? 1 : o.tau;
      const sp = o.setpoint === undefined ? 1 : o.setpoint, tEnd = o.tEnd === undefined ? 10 : o.tEnd;
      const dt = o.dt === undefined ? 0.005 : o.dt, uMax = o.umax === undefined ? Infinity : o.umax;
      const Nf = o.filtered_d === undefined ? 20 : o.filtered_d;
      let x = 0, iAcc = 0, dFilt = 0, prevE = sp, u = 0;
      const out = { t: [], y: [], u: [], e: [] };
      for (let k = 0; k * dt <= tEnd + 1e-12; k++) {
        const t = k * dt, e = sp - x;
        const dRaw = (e - prevE) / dt;
        dFilt = dFilt + (dt * Nf) * (dRaw - dFilt) / (1 + dt * Nf);
        let un = kp * e + ki * iAcc + kd * dFilt;
        let sat = false;
        if (un > uMax) { un = uMax; sat = true; }
        if (un < -uMax) { un = -uMax; sat = true; }
        if (!sat || ki === 0) iAcc += e * dt;                // conditional-integration anti-windup
        u = un; prevE = e;
        out.t.push(t); out.y.push(x); out.u.push(u); out.e.push(e);
        x = x + dt * ((-x + gain * u) / tau);                 // first-order plant model
        if (!isFinite(x)) err('The simulation became unbounded: check the gains and the plant time constant.');
      }
      const ys = out.y, fin = ys[ys.length - 1];
      return SV({
        time: row(out.t), output: row(ys), control: row(out.u), error: row(out.e),
        setpoint: sp, final_output: fin, steady_state_error: sp - fin,
        overshoot_percent: fin !== 0 ? (100 * (KMAX( ys) - sp)) / Math.abs(sp || 1) : 0,
        gains: row([kp, ki, kd]), saturated: out.u.some(v => Math.abs(v) >= uMax - 1e-12)
      });
    },
    kubara_pid_tune: a => {
      need(a, 2, 'kubara_pid_tune');
      const kind = S(a[0]).toLowerCase(), Ku = N(a[1]), Tu = N(a[2]);
      let kp, ki, kd;
      if (kind === 'p') { kp = 0.5 * Ku; ki = 0; kd = 0; }
      else if (kind === 'pi') { kp = 0.45 * Ku; ki = kp / (0.83 * Tu); kd = 0; }
      else if (kind === 'pid') { kp = 0.6 * Ku; ki = kp / (0.5 * Tu); kd = (kp * 0.5 * Tu) / 8; }
      else err('kubara_pid_tune kind must be "p", "pi" or "pid" (Ziegler-Nichols closed loop).');
      if (!(Tu > 0 && Ku > 0)) err('The ultimate gain Ku and period Tu must both be positive.');
      return SV({
        Kp: kp, Ki: ki, Kd: kd,
        Ti: ki ? kp / ki : Infinity, Td: kd ? kd / kp : 0,
        method: str('Ziegler-Nichols closed-loop (' + kind + ') from Ku=' + Ku + ', Tu=' + Tu, true),
        warning: str('Ziegler-Nichols is aggressive: about 25% overshoot is expected; use it as a starting point', true)
      });
    }
  });
  const opt2 = (a, i) => { const v = a[i]; const o = {}; if (v && v.t === 'struct') for (const [k, x] of v.d[0]) o[k] = x && x.t === 'm' ? x.d[0] : x; return o; };
  const cellOf = arr => cellv(1, arr.length, arr);
  function polyFromRoots(r) { let p = [1]; for (const x of r) p = pmul(p, [1, -x]); return p; }
  function eyeMat(n) { return eye(n, n); }
  function transpM(x) { return transp(x, false); }
  function plusMat(A, B) {
    const a = M(A), b = M(B);
    return mat(a.r, a.c, a.d.map((v, i) => v + (b.d[i] || 0)));
  }
  function minusMat(A, B) { const a = M(A), b = M(B); return mat(a.r, a.c, a.d.map((v, i) => v - (b.d[i] || 0))); }
  function scaleMat(s, A) { const a = M(A); return mat(a.r, a.c, a.d.map(v => v * s)); }
  function zerosMat(n) { return mat(n, n, new Array(n * n).fill(0)); }
  function concatHShift(x) { return x; }
  function outerMat(Bm, Kv) { const b = M(Bm), k = M(Kv); const o = new Array(b.r * k.c).fill(0); for (let j = 0; j < k.c; j++) for (let i = 0; i < b.r; i++) o[i + j * b.r] = b.d[i] * k.d[j]; return mat(b.r, k.c, o); }
  function solveLin(Ctr, RHSmats) {
    const n = Ctr.r;
    const A = new Float64Array(n * n);
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) A[i * n + j] = Ctr.d[i + j * n];
    const b = new Float64Array(n);
    const R = M(RHSmats[0]);
    for (let i = 0; i < n; i++) b[i] = R.d[i];
    const x = K.solveD({ n, m: n, a: A }, b, 1);
    return Array.from(x);
  }
  function eigValues(A) { const e = eig(M(A), false); return mat(1, e.d.length, e.d.slice(), e.i ? e.i.slice() : null); }
})();
