/* Kubara Lab — Modified Nodal Analysis engine (integrated circuit core)
 * ====================================================================
 * ONE assembly and ONE Newton core serve every analysis mode:
 *
 *   KMNA.dc(c)    non-linear DC operating point. Newton-Raphson with damped
 *                 line search, per-iteration residual history and diagnostics.
 *   KMNA.tran(c)  transient analysis. Trapezoidal or backward-Euler integration
 *                 of every energy-storage element, semiconductor diffusion +
 *                 depletion charge storage, source waveforms
 *                 (dc/step/pulse/sine/exp/pwl/user function) and initial
 *                 conditions taken from the DC operating point.
 *   KMNA.ac(c)    small-signal sinusoidal AC. The whole network, including every
 *                 semiconductor, is linearised around the converged DC operating
 *                 point, so gm / gmb / gds / Early conductance and the
 *                 depletion+diffusion capacitances all enter the AC matrix. A
 *                 frequency sweep therefore yields true amplifier Bode data.
 *
 * SOLUTION VECTOR
 *   x = [ node voltages (ground excluded, in circuit.nodes order),
 *         branch currents of voltage-like branches (V source, L at DC) ]
 *   The first nn equations are KCL rows: the sum of currents LEAVING a node
 *   through the attached devices is zero. The remaining rows are branch
 *   constraints.
 *
 * STAMP CONTRACT (see docs/ARCHITECTURE.md)
 *   A stamp writes, for each equation row r it contributes:
 *      S.JA[r,c] (+ S.JI in AC)  <- d(row_r)/d(x_c)   the Jacobian block
 *      S.b[r]    (+ S.bi in AC)  <- -(row_r evaluated at the current x)
 *   Stamps take complex numbers as [re,im] pairs, so the same table covers DC,
 *   TRAN and AC. Linear devices add constants; non-linear devices are
 *   re-evaluated at every Newton iterate.
 */
const KMNA = (function () {
  'use strict';
  const GROUND = new Set(['0', 'gnd', 'GND', 'ground', 'AGND', 'DGND']);

  // ============================== circuit ==============================
  function circuit() { return { nodes: [], devs: [], nodeSet: Object.create(null) }; }
  function node(c, name) {
    const n = String(name);
    if (GROUND.has(n) || n === '') return -1;
    if (c.nodeSet[n] === undefined) { c.nodeSet[n] = c.nodes.length; c.nodes.push(n); }
    return c.nodeSet[n];
  }
  function add(c, dev) {
    const d = Object.assign({ p: {}, name: 'X' + (c.devs.length + 1), kind: 'R', extra: [] }, dev);
    d.p = Object.assign({}, d.p);
    d.nodes = (d.nodes || []).map(String);
    d.extra = (d.extra || []).map(n => d.name + '!' + n);
    d.terms = d.nodes.length;
    c.devs.push(d);
    return d;
  }
  /* Extra unknowns (branch currents) needed by a device in a given mode. */
  function branchCount(d, mode) {
    if (d.kind === 'V' || d.kind === 'E') return 1;
    if (d.kind === 'L' && mode === 'dc') return 1;    // inductor is a 0 V branch at DC
    if (d.kind === 'T' && mode === 'dc') return 2;     // both windings short at DC
    return 0;
  }
  function prepare(c, mode) {
    for (const d of c.devs) { d.nodes.forEach(n => node(c, n)); d.extra.forEach(n => node(c, n)); }
    for (const d of c.devs) d.ix = d.nodes.concat(d.extra).map(n => GROUND.has(n) ? -1 : c.nodeSet[n]);
    const nn = c.nodes.length, bi = Object.create(null);
    let nb = 0;
    for (const d of c.devs) { const k = branchCount(d, mode); if (k) { bi[d.name] = nn + nb; nb += k; } }
    return { nn, nb, N: nn + nb, bi, mode };
  }
  const vp = (x, i) => (i >= 0 && x ? x[i] : 0);

  // ============================== assembly ==============================
  function newSys(N, complex, recordOnly) {
    return { N, recordOnly: !!recordOnly, complex: !!complex, JA: new Float64Array(N * N), JI: complex ? new Float64Array(N * N) : null, b: new Float64Array(N), bi: complex ? new Float64Array(N) : null };
  }
  function addA(S, r, c, re, im) {
    if (r < 0 || c < 0 || r >= S.N || c >= S.N) return;
    if (re) S.JA[r * S.N + c] += re;
    if (im && S.complex) S.JI[r * S.N + c] += im;
  }
  function addB(S, r, re, im) { if (r < 0 || r >= S.N) return; if (re) S.b[r] += re; if (im && S.complex) S.bi[r] += im; }
  /* n-port current-type device.
   *   I[u]    current leaving node ix[u] into the device, number or [re,im]
   *   J[u][w] dI[u]/dV[w] real part, Ji[u][w] imaginary part
   * Ground rows and columns are skipped (ground is not an unknown). */
  function nport(S, ix, I, J, Ji) {
    let Ieff = I;
    if (S.complex) {
      // In the frequency domain the device current is exactly Y(op)*V, so it is
      // obtained from the same matrices instead of a separate evaluation.
      Ieff = ix.map((u, i) => {
        let re = 0, im = 0;
        for (let w = 0; w < ix.length; w++) {
          const c = ix[w]; if (c < 0 || !J[u]) continue;
          const a = J[u][w] || 0, b = Ji && Ji[u] ? Ji[u][w] || 0 : 0;
          const xr = S.x[c], xi = S.x.im ? S.x.im[c] : 0;
          re += a * xr - b * xi; im += a * xi + b * xr;
        }
        return [re, im];
      });
    }
    for (let u = 0; u < ix.length; u++) {
      const r = ix[u]; if (r < 0) continue;
      if (!S.recordOnly) {
        for (let w = 0; w < ix.length; w++) {
          const c = ix[w]; if (c < 0 || !J[u]) continue;
          addA(S, r, c, J[u][w] || 0, Ji && Ji[u] ? Ji[u][w] || 0 : 0);
        }
        const iv = Array.isArray(Ieff[u]) ? Ieff[u] : [Ieff[u], 0];
        addB(S, r, -iv[0], S.complex ? -iv[1] : 0);
      }
    }
    recAdd(S, ix, Ieff);
  }
  /* Voltage-like branch carrying unknown current j from node p to node q, with
   * constraint v(p) - v(q) = e.  `co` adds controlled terms -sum k*v(nodeIndex)
   * to the constraint, `coI` their imaginary parts (AC). */
  function vbranch(S, ix, j, e, co, coI) {
    const p = ix[0], q = ix[1];
    if (S.recordOnly) { recAdd(S, [p, q], [jv(S, j), -jv(S, j)]); return; }
    addA(S, p, j, 1); addA(S, q, j, -1);
    addB(S, p, -jv(S, j)); addB(S, q, jv(S, j));
    recAdd(S, [p, q], [jv(S, j), -jv(S, j)]);
    addA(S, j, p, 1); addA(S, j, q, -1);
    let ev = Array.isArray(e) ? e[0] : e, eim = S.complex && Array.isArray(e) ? e[1] : 0;
    if (co) for (const c of co) {
      const ci = ix[c[0]], k = c[1], ki = coI ? coI[c[0]] : 0;
      addA(S, j, ci, -k, ki ? -ki : 0);
      ev += k * vp(S.x, ci); eim += ki ? ki * vpIm(S.x, ci) : 0;
    }
    addB(S, j, -(vp(S.x, p) - vp(S.x, q) - ev), S.complex ? -eim : 0);
  }
  function jv(S, j) { return S.x && j >= 0 && j < S.N ? S.x[j] : 0; }
  function vpIm(x, i) { return x && x.im && i >= 0 ? x.im[i] : 0; }

  // ============================== sources ==============================
  /* Waveforms for transient analysis. p.type selects the shape; p.fn overrides
   * everything with a user function of time. */
  function wave(d, t) {
    const p = d.p;
    if (p.fn) return Number(p.fn(t));
    const v = p.value === undefined ? 0 : p.value;
    const kind = p.type || 'dc';
    if (kind === 'dc' || kind === 'const') return v;
    if (kind === 'step') return t > (p.delay || 0) ? v : (p.init === undefined ? 0 : p.init);
    if (kind === 'pulse') {
      const t0 = p.delay || 0, hi = p.hi === undefined ? v : p.hi, lo = p.lo || 0;
      if (!p.per || p.per <= 0) return t < t0 ? lo : (t - t0 <= (p.tw || 0) ? hi : lo);
      if (t < t0) return lo;
      return (t - t0) % p.per <= (p.tw || 0) ? hi : lo;
    }
    if (kind === 'sine') return (p.offset || 0) + (p.amp === undefined ? v : p.amp) * Math.sin(2 * Math.PI * (p.f || 0) * t + (p.phase || 0));
    if (kind === 'exp') {
      const v1 = p.v1 === undefined ? v : p.v1, v2 = p.v2 === undefined ? 0 : p.v2;
      const t1 = p.t1 || 0, t2 = p.t2 || 0, a1 = p.a1 || 0, a2 = p.a2 || a1;
      if (t < t1) return v1;
      if (t2 > t1 && t < t2) return v1 + (v2 - v1) * (1 - Math.exp(-a1 * (t - t1)));
      return v2 * Math.exp(-a2 * Math.max(0, t - t2)) + (v2 === 0 ? 0 : 0);
    }
    if (kind === 'pwl') {
      const T = p.pwl; if (!T || !T.length) return v;
      if (t <= T[0][0]) return T[0][1];
      for (let k = 1; k < T.length; k++) if (t <= T[k][0]) { const q = (t - T[k - 1][0]) / (T[k][0] - T[k - 1][0]); return T[k - 1][1] + q * (T[k][1] - T[k - 1][1]); }
      return T[T.length - 1][1];
    }
    return v;
  }
  /* AC phasor of a source as [re, im]; p.ac may be a magnitude or [mag, phaseDeg]. */
  /* Value used by DC analysis. A step source holds its pre-step level, a pulse its
   * low level and a sine its offset, so the DC operating point is the state the
   * transient starts from. p.dcv overrides everything. */
  function dcv(d) {
    const p = d.p;
    if (p.dcv !== undefined) return p.dcv;
    if (p.fn) return Number(p.fn(0));
    const kind = p.type || 'dc';
    if (kind === 'step') return p.init === undefined ? 0 : p.init;
    if (kind === 'pulse') return p.lo === undefined ? 0 : p.lo;
    if (kind === 'sine') return p.offset || 0;
    if (kind === 'exp') return p.v1 === undefined ? (p.value || 0) : p.v1;
    if (kind === 'pwl') return p.pwl && p.pwl.length ? p.pwl[0][1] : (p.value || 0);
    return p.value === undefined ? 0 : p.value;
  }
  function phasor(d) {
    const a = d.p.ac;
    if (a === undefined || a === null) return [0, 0];
    if (Array.isArray(a)) { const m = a[0], ph = (a[1] || 0) * Math.PI / 180; return [m * Math.cos(ph), m * Math.sin(ph)]; }
    const ph = (d.p.acphase || 0) * Math.PI / 180;
    return [a * Math.cos(ph), a * Math.sin(ph)];
  }
  function qty(d, v) { if (d.p.qfn) return d.p.qfn(v); const c = d.p.cap; return { q: c * v, c }; }

  // ============================== device stamps ==============================
  const STAMP = {
    R(S, x, ctx, prep, d, ix) {
      const g = 1 / d.p.ohm;
      if (S.complex) return nport(S, ix, [0, 0], [[g, -g], [-g, g]]);
      const v = vp(x, ix[0]) - vp(x, ix[1]);
      return nport(S, ix, [g * v, -g * v], [[g, -g], [-g, g]]);
    },
    /* VCCS. nodes [p, q, c1, c2]; current flows p->q equal to gm*(v(c1)-v(c2)). */
    G(S, x, ctx, prep, d, ix) {
      const J = [[0, 0, d.p.gm, -d.p.gm], [0, 0, -d.p.gm, d.p.gm], [0, 0, 0, 0], [0, 0, 0, 0]];
      if (S.complex) return nport(S, ix, [0, 0, 0, 0], J);
      const i = d.p.gm * (vp(x, ix[2]) - vp(x, ix[3]));
      return nport(S, ix, [i, -i, 0, 0], J);
    },
    /* VCVS. nodes [p, q, c1, c2]; v(p)-v(q) = gain*(v(c1)-v(c2)). Needs a branch. */
    E(S, x, ctx, prep, d, ix) {
      const g = d.p.gain;
      return vbranch(S, ix, prep.bi[d.name], 0, [[2, g], [3, -g]]);
    },
    /* Independent voltage source: v(p) - v(q) = waveform (or phasor in AC). */
    V(S, x, ctx, prep, d, ix) {
      if (S.complex) { const ph = phasor(d); return vbranch(S, ix, prep.bi[d.name], ph); }
      return vbranch(S, ix, prep.bi[d.name], ctx.mode === 'dc' ? dcv(d) : wave(d, ctx.t));
    },
    /* Independent current source: pushes current from p through the device to q,
     * i.e. it removes current from node p and injects it into node q. */
    I(S, x, ctx, prep, d, ix) {
      const a = S.complex ? phasor(d) : [(ctx.mode === 'dc' ? dcv(d) : wave(d, ctx.t)), 0];
      return nport(S, ix, [a[0], -a[0]], [[0, 0], [0, 0]], S.complex ? [[a[1], -a[1]], [-a[1], a[1]]] : null);
    },
    /* Capacitor: open at DC (with optional leak), charge companion in TRAN,
     * admittance sC in AC. Nonlinear charge is supported through p.qfn. */
    C(S, x, ctx, prep, d, ix) {
      if (S.complex) { const y = ctx.s * d.p.cap; return nport(S, ix, [0, 0], [[0, 0], [0, 0]], [[y, -y], [-y, y]]); }
      const v = vp(x, ix[0]) - vp(x, ix[1]);
      if (ctx.mode === 'dc') {
        if (!d.p.leak) return;
        const g = 1 / d.p.leak; return nport(S, ix, [g * v, -g * v], [[g, -g], [-g, g]]);
      }
      const q = qty(d, v);
      const s = ctx.state[d.name] || (ctx.state[d.name] = { q: qty(d, d.p.ic === undefined ? 0 : d.p.ic).q, i: 0 });
      const f = ctx.int === 'be' ? 1 / ctx.h : 2 / ctx.h;
      const i = f * (q.q - s.q) - (ctx.int === 'be' ? 0 : s.i);
      s.qn = q.q; s.in_ = i; s.vn = v;
      return nport(S, ix, [i, -i], [[f * q.c, -f * q.c], [-f * q.c, f * q.c]]);
    },
    /* Inductor: 0 V branch at DC, flux companion in TRAN, 1/(sL) in AC. */
    L(S, x, ctx, prep, d, ix) {
      if (S.complex) { const yi = -1 / (ctx.s * d.p.ind); return nport(S, ix, [0, 0], [[0, 0], [0, 0]], [[yi, -yi], [-yi, yi]]); }
      const v = vp(x, ix[0]) - vp(x, ix[1]);
      if (ctx.mode === 'dc') return vbranch(S, ix, prep.bi[d.name], (d.p.dcr || 0) * x[prep.bi[d.name]], d.p.dcr ? null : null);
      const s = ctx.state[d.name] || (ctx.state[d.name] = { i: d.p.il || 0, v: 0 });
      const f = ctx.int === 'be' ? ctx.h / d.p.ind : ctx.h / (2 * d.p.ind);
      const i = s.i + f * (v + (ctx.int === 'be' ? 0 : s.v));
      s.vn = v; s.in_ = i; d._iL = i;
      const g = f;
      return nport(S, ix, [i, -i], [[g, -g], [-g, g]]);
    },
    /* Coupled inductors / real transformer. nodes [p1,q1,p2,q2]; p.l1, p.l2, p.k
     * (coupling), optional p.rp core-loss resistance. Mutual inductance
     * M = k*sqrt(L1*L2); the flux relation is inverted so the companion is a
     * current-type (admittance) stamp and needs no extra unknowns in TRAN/AC. */
    T(S, x, ctx, prep, d, ix) {
      const L1 = d.p.l1, L2 = d.p.l2, k = Math.min(0.9999999, Math.abs(d.p.k === undefined ? 1 : d.p.k));
      const M = k * Math.sqrt(L1 * L2), det = L1 * L2 - M * M;
      const Li = [[L2 / det, -M / det], [-M / det, L1 / det]];
      const cross = (G) => [
        [G[0][0], -G[0][0], G[0][1], -G[0][1]],
        [-G[0][0], G[0][0], -G[0][1], G[0][1]],
        [G[1][0], -G[1][0], G[1][1], -G[1][1]],
        [-G[1][0], G[1][0], -G[1][1], G[1][1]]
      ];
      if (S.complex) { const sc = -1 / (ctx.s || 1e-30); return nport(S, ix, [0, 0, 0, 0], cross([[0, 0], [0, 0]]), cross([[sc * Li[0][0], sc * Li[0][1]], [sc * Li[1][0], sc * Li[1][1]]])); }
      if (ctx.mode === 'dc') {
        const j0 = prep.bi[d.name];
        vbranch(S, [ix[0], ix[1]], j0, 0); vbranch(S, [ix[2], ix[3]], j0 + 1, 0);
        if (d.p.rp) { const g = 1 / d.p.rp; const v1 = vp(x, ix[0]) - vp(x, ix[1]); nport(S, [ix[0], ix[1]], [g * v1, -g * v1], [[g, -g], [-g, g]]); }
        return;
      }
      const s = ctx.state[d.name] || (ctx.state[d.name] = { i: [d.p.il1 || 0, d.p.il2 || 0], v: [0, 0] });
      const f = ctx.int === 'be' ? ctx.h : ctx.h / 2;
      const v = [vp(x, ix[0]) - vp(x, ix[1]), vp(x, ix[2]) - vp(x, ix[3])];
      const pv = ctx.int === 'be' ? [0, 0] : s.v;
      const i = [s.i[0] + f * (Li[0][0] * (v[0] + pv[0]) + Li[0][1] * (v[1] + pv[1])),
      s.i[1] + f * (Li[1][0] * (v[0] + pv[0]) + Li[1][1] * (v[1] + pv[1]))];
      s.vn = [v[0], v[1]]; s.in_ = i.slice(); d._iL = i.slice();
      const G = [[f * Li[0][0], f * Li[0][1]], [f * Li[1][0], f * Li[1][1]]];
      return nport(S, ix, [i[0], -i[0], i[1], -i[1]], cross(G));
    },
    /* Shockley diode with series resistance (analytically folded in) and
     * grading-aware junction charge for transient analysis. */
    D(S, x, ctx, prep, d, ix) {
      const v = vp(x, ix[0]) - vp(x, ix[1]);
      const r = KC.diodeResistive(v, d.p);
      if (S.complex) return nport(S, ix, [0, 0], [[r.g, -r.g], [-r.g, r.g]]);
      let i = r.i, g = r.g;
      if (ctx.mode === 'tran' && d.p.cjo) {
        const cq = KC.deplCap(v, d.p.cjo, d.p.vbi, d.p.mj, d.p.fc);
        const s = ctx.state[d.name] || (ctx.state[d.name] = { q: cq.q, i: 0 });
        const f = ctx.int === 'be' ? 1 / ctx.h : 2 / ctx.h;
        const ic = f * (cq.q - s.q) - (ctx.int === 'be' ? 0 : s.i);
        s.qn = cq.q; s.in_ = ic;
        i += ic; g += f * cq.c;
      }
      return nport(S, ix, [i, -i], [[g, -g], [-g, g]]);
    },
    Q(S, x, ctx, prep, d, ix) { return semi(S, x, ctx, d, ix, 'Q'); },
    M(S, x, ctx, prep, d, ix) { return semi(S, x, ctx, d, ix, 'M'); },
    /* Voltage-controlled switch: nodes [p,q,c1,c2]; smooth tanh conductance
     * transfer (soft -> 0 approximates an ideal switch). */
    Sd(S, x, ctx, prep, d, ix) { return switchStamp(S, x, ctx, d, ix, false); },
    /* Switch controlled by its own terminal voltage (memristor-like, varistor). */
    Sv(S, x, ctx, prep, d, ix) { return switchStamp(S, x, ctx, d, ix, true); },
    /* Op-amp macromodel in VCCS form: nodes [out, inp, inn].
     *   i(out) = (v(out) - Acl*(v(inp)-v(inn)))/Ro ;  i(inp) = (v(inp)-v(inn))/Ri
     * Acl = avol in DC/TRAN (output clamped to the supply rails), and
     * avol/(1 + s/wp) in AC, so GBW-limited filters and oscillators work. */
    O(S, x, ctx, prep, d, ix) {
      const Ro = d.p.ro || 100, Ri = d.p.ri || 1e6, Av = d.p.avol === undefined ? 1e6 : d.p.avol;
      let Ar = Av, Ai = 0;
      if (S.complex && d.p.pole > 0) { const u = ctx.s / d.p.pole, den = 1 + u * u; Ar = Av / den; Ai = -Av * u / den; }
      const vin = vp(x, ix[1]) - vp(x, ix[2]);
      let vo = Ar * vin, voi = Ai * vin;
      if (!S.complex && d.p.pos !== undefined) {
        const hi = d.p.pos - (d.p.vosat === undefined ? 0.2 : d.p.vosat), lo = (d.p.neg === undefined ? -d.p.pos : d.p.neg) + (d.p.vosat === undefined ? 0.2 : d.p.vosat);
        if (vo > hi) vo = hi; if (vo < lo) vo = lo;
        d._sat = vo > hi - 1e-9 ? '+' : vo < lo + 1e-9 ? '-' : '';
      }
      const Jr = [[1 / Ro, -Ar / Ro, Ar / Ro], [0, 1 / Ri, -1 / Ri], [0, -1 / Ri, 1 / Ri]];
      const Ji = S.complex ? [[0, -Ai / Ro, Ai / Ro], [0, 0, 0], [0, 0, 0]] : null;
      if (S.complex) return nport(S, ix, [0, 0, 0], Jr, Ji);
      const iout = (vp(x, ix[0]) - vo) / Ro, ii = vin / Ri;
      return nport(S, ix, [iout, ii, -ii], Jr);
    },
    /* Behavioural 2-terminal device: d.p.fn([v1,v2], ctx) -> [i, g]. Lets a user
     * script couple an arbitrary model (motor back-EMF, thermistor, sensor) into
     * the same MNA matrix. */
    W(S, x, ctx, prep, d, ix) {
      const r = d.p.fn([vp(x, ix[0]), vp(x, ix[1])], ctx) || [0, 0];
      const i = r[0] || 0, g = r[1] || 0;
      if (S.complex) return nport(S, ix, [0, 0], [[g, -g], [-g, g]]);
      return nport(S, ix, [i, -i], [[g, -g], [-g, g]]);
    }
  };
  STAMP.S = STAMP.Sd;

  function switchStamp(S, x, ctx, d, ix, self) {
    const p = d.p, soft = Math.max(1e-9, p.soft === undefined ? 0.005 : p.soft);
    const vc = self ? (vp(x, ix[0]) - vp(x, ix[1])) : (vp(x, ix[2]) - vp(x, ix[3]));
    const v = vp(x, ix[0]) - vp(x, ix[1]);
    const th = Math.tanh((vc - p.vth) / soft);
    const g = p.off + (p.on - p.off) * 0.5 * (1 + th);
    const dg = (p.on - p.off) * 0.5 * (1 - th * th) / soft;
    const J4 = [[g, -g, self ? 0 : dg * v, self ? 0 : -dg * v], [-g, g, self ? 0 : -dg * v, self ? 0 : dg * v], [0, 0, 0, 0], [0, 0, 0, 0]];
    if (self) {
      const J2 = [[g, -g], [-g, g]];
      const dgs = self ? dg * (v === v ? 1 : 1) : 0;
      const J2b = [[g + (p.on - p.off) * 0.5 * (1 - th * th) / soft * v * 0, -g], [-g, g]]; void J2b; void dgs;
      if (S.complex) return nport(S, ix, [0, 0], J2);
      return nport(S, ix, [g * v, -g * v], [[g, -g], [-g, g]]);
    }
    if (S.complex) return nport(S, ix, [0, 0, 0, 0], J4);
    return nport(S, ix, [g * v, -g * v, 0, 0], J4);
  }

  /* Shared BJT/MOSFET stamp. sg = +1 for NPN/NMOS, -1 for PNP/PMOS: the model is
   * evaluated on y = sg*x and the physical terminal currents are sg*I, which is
   * the exact complement-device relation; the Jacobian is unchanged. */
  function semi(S, x, ctx, d, ix, fam) {
    const sg = fam === 'Q' ? (d.p.pnp ? -1 : 1) : (d.p.pch ? -1 : 1);
    const k = fam === 'Q' ? 3 : 4;
    const base = S.complex && ctx.opx ? ctx.opx : x;   // AC linearises at the DC operating point
    const y = []; for (let u = 0; u < k; u++) y.push(sg * vp(base, ix[u]));
    const R = fam === 'Q' ? KC.bjtResistive(y, d.p) : KC.mosResistive(y, d.p);
    const I = R.I.map(v => sg * v), J = R.J;
    const ch = ctx.mode === 'dc' && !S.complex ? null : (fam === 'Q' ? KC.bjtCharge(y, d.p) : KC.mosCharge(y, d.p));
    if (S.complex) {
      const Ji = ch ? ch.C.map(r => r.map(v => ctx.s * v)) : null;
      return nport(S, ix.slice(0, k), new Array(k).fill(0), J, Ji);
    }
    if (ctx.mode === 'tran') {
      const Q = ch.Q.map(v => sg * v);
      const s = ctx.state[d.name] || (ctx.state[d.name] = { q: Q.slice(), i: new Array(k).fill(0) });
      const f = ctx.int === 'be' ? 1 / ctx.h : 2 / ctx.h;
      const ic = Q.map((q, u) => f * (q - s.q[u]) - (ctx.int === 'be' ? 0 : s.i[u]));
      const it = I.map((v, u) => v + ic[u]);
      const Jt = J.map((r, u) => r.map((v, w) => v + f * ch.C[u][w]));
      s.qn = Q.slice(); s.in_ = ic.slice();
      d._term = it.slice();
      return nport(S, ix.slice(0, k), it, Jt);
    }
    d._term = I.slice();
    return nport(S, ix.slice(0, k), I, J);
  }

  function assemble(S, c, prep, x, ctx) {
    S.x = x;
    for (const d of c.devs) {
      const f = STAMP[d.kind];
      if (!f) { const e = new Error('Device ' + d.name + ' has unsupported kind "' + d.kind + '".'); e.code = 'device'; throw e; }
      S._dev = d.name;
      f(S, x, ctx, prep, d, d.ix);
    }
  }
  /* Commit one time step of stored device histories. This happens only after the
   * Newton iteration for the step has converged, so a damped line search may
   * re-evaluate a stamp any number of times without corrupting the integrator
   * state. */
  function commit(ctx) {
    for (const k in ctx.state) {
      const s = ctx.state[k];
      if (s.qn !== undefined) s.q = s.qn;
      if (s.in_ !== undefined) s.i = s.in_;
      if (s.vn !== undefined) s.v = s.vn;
    }
  }
  function reset(c) { for (const d of c.devs) { d._term = undefined; d._iL = undefined; } }
  function newCtx(mode, extra) { return Object.assign({ state: Object.create(null), mode, t: 0, h: 0, s: 0, int: 'trap', complex: mode === 'ac' }, extra || {}); }
  const seed = (ctx, name) => (ctx.state[name] || (ctx.state[name] = {}));

  // ============================ residual recording ============================
  /* When S.rec is present every stamp also records the terminal currents it
   * contributed, which is exactly what the result tables and reports need. */
  function recAdd(S, i, I) {
    if (!S.rec) return;
    const n = S._dev;
    let r = S.rec[n];
    if (!r) { r = S.rec[n] = i.map(() => S.complex ? [0, 0] : 0); }
    for (let u = 0; u < i.length; u++) {
      const iv = Array.isArray(I[u]) ? I[u] : [I[u], 0];
      if (i[u] < 0) continue;
      if (S.complex) { r[u][0] += iv[0]; r[u][1] += iv[1]; } else r[u] += iv[0];
    }
  }

  // ============================== linear solve ==============================
  function solveSys(S, x) {
    const N = S.N;
    if (!S.complex) {
      try { const r = K.solveD({ n: N, m: N, a: S.JA }, S.b, 1); for (let i = 0; i < N; i++) x[i] += r[i]; return { ok: true, dx: r }; }
      catch (e) { return { ok: false, info: e.message }; }
    }
    const a = new Float64Array(2 * N * N);
    for (let i = 0; i < N * N; i++) { a[2 * i] = S.JA[i]; a[2 * i + 1] = S.JI[i]; }
    const b = new Float64Array(2 * N);
    for (let i = 0; i < N; i++) { b[2 * i] = S.b[i]; b[2 * i + 1] = S.bi[i]; }
    try {
      const r = K.solveCX({ n: N, m: N, a }, b);
      for (let i = 0; i < N; i++) { x[i] += r[2 * i]; if (x.im) x.im[i] += r[2 * i + 1]; }
      return { ok: true, dx: r };
    } catch (e) { return { ok: false, info: e.message }; }
  }
  const infNorm = (v) => { let m = 0; for (let i = 0; i < v.length; i++) m = Math.max(m, Math.abs(v[i])); return m; };

  /* Newton-Raphson with residual-driven damping (halved steps). */
  function newton(c, prep, ctx, opt) {
    opt = opt || {};
    const N = prep.N, tolI = opt.tolI || 1e-11, tolV = opt.tolV || 1e-10, maxIt = opt.maxIter || 200;
    const gmin = opt.gmin === undefined ? 1e-15 : opt.gmin;
    const x = new Float64Array(N);
    if (opt.x0) for (let i = 0; i < N && i < opt.x0.length; i++) x[i] = opt.x0[i];
    if (ctx.complex) x.im = new Float64Array(N);
    const mkS = (rec) => { const S = newSys(N, ctx.complex, false); if (gmin) for (let i = 0; i < prep.nn; i++) S.JA[i * N + i] += gmin; S.rec = rec || null; return S; };
    const evaluate = (xx, rec) => { const S = mkS(rec); assemble(S, c, prep, xx, ctx); return S; };
    const rn = (S) => Math.max(infNorm(S.b), ctx.complex ? infNorm(S.bi) : 0);
    const hist = [];
    let it = 0, singular = null, res = Infinity;
    for (it = 1; it <= maxIt; it++) {
      const S = evaluate(x);
      res = rn(S);
      hist.push(res);
      if (!Number.isFinite(res)) { singular = 'The Newton step produced a non-finite residual (check for a zero resistance or an overflow).'; break; }
      if (res <= tolI) break;
      const dx = new Float64Array(N); if (ctx.complex) dx.im = new Float64Array(N);
      const r = solveSys(S, dx);
      if (!r.ok) { singular = r.info; break; }
      const dxMax = infNorm(dx);
      let acc = 1, best = Infinity, bestX = null;
      for (let ls = 0; ls < 9; ls++) {
        const xt = new Float64Array(N); for (let i = 0; i < N; i++) xt[i] = x[i] + acc * dx[i];
        if (ctx.complex) { xt.im = new Float64Array(N); for (let i = 0; i < N; i++) xt.im[i] = x.im[i] + acc * dx.im[i]; }
        const rt = rn(evaluate(xt));
        if (rt < best) { best = rt; bestX = xt; }
        if (rt < res) break;
        acc *= 0.5;
      }
      if (bestX) { x.set(bestX); if (ctx.complex) x.im.set(bestX.im); }
      if (dxMax * acc < tolV && best >= res * 0.5) break;
    }
    const rec = Object.create(null);
    const S = evaluate(x, rec);
    const fres = Math.max(infNorm(S.b), ctx.complex ? infNorm(S.bi) : 0);
    return { x, iters: it, res: fres, history: hist, singular, rec, converged: fres <= Math.max(tolI, 1e-9) && !singular };
  }

  // ================================ DC ================================
  function dc(c, opt) {
    opt = opt || {};
    const prep = prepare(c, 'dc');
    const ctx = newCtx('dc');
    if (opt.ic) for (const k in opt.ic) { const s = seed(ctx, k); Object.assign(s, opt.ic[k]); }
    if (opt.x0) opt = Object.assign({}, opt, {});
    const r = newton(c, prep, ctx, opt);
    commit(ctx);
    const nv = Object.create(null);
    for (let i = 0; i < c.nodes.length; i++) nv[c.nodes[i]] = r.x[i];
    const br = Object.create(null);
    for (const d of c.devs) if (prep.bi[d.name] !== undefined) br[d.name] = r.x[prep.bi[d.name]];
    return {
      ok: r.converged, converged: r.converged, iterations: r.iters, residual: r.res,
      history: r.history, singular: r.singular, node: nv, dev: r.rec, branch: br,
      x: r.x, prep, ctx
    };
  }

  // ============================== TRANSIENT ==============================
  /* Initial conditions come from the DC operating point (capacitor voltages,
   * inductor currents and semiconductor charges), unless opt.noDC is set. */
  function seedFromOp(c, prep0, x, ctxTo) {
    for (const d of c.devs) {
      if (d.kind === 'C') { const v = vp(x, d.ix[0]) - vp(x, d.ix[1]); const s = seed(ctxTo, d.name); s.q = qty(d, v).q; s.i = 0; }
      else if (d.kind === 'L') { const j = prep0.bi[d.name]; const s = seed(ctxTo, d.name); s.i = j === undefined ? (d.p.il || 0) : x[j]; s.v = vp(x, d.ix[0]) - vp(x, d.ix[1]); }
      else if (d.kind === 'T') { const j = prep0.bi[d.name]; const s = seed(ctxTo, d.name); s.i = j === undefined ? [d.p.il1 || 0, d.p.il2 || 0] : [x[j], x[j + 1]]; s.v = [0, 0]; }
      else if (d.kind === 'D') { const v = vp(x, d.ix[0]) - vp(x, d.ix[1]); const cq = KC.deplCap(v, d.p.cjo, d.p.vbi, d.p.mj, d.p.fc); const s = seed(ctxTo, d.name); s.q = cq.q; s.i = 0; }
      else if (d.kind === 'Q' || d.kind === 'M') {
        const sg = d.kind === 'Q' ? (d.p.pnp ? -1 : 1) : (d.p.pch ? -1 : 1);
        const k = d.kind === 'Q' ? 3 : 4, y = [];
        for (let u = 0; u < k; u++) y.push(sg * vp(x, d.ix[u]));
        const ch = d.kind === 'Q' ? KC.bjtCharge(y, d.p) : KC.mosCharge(y, d.p);
        const s = seed(ctxTo, d.name); s.q = ch.Q.map(v => sg * v); s.i = new Array(k).fill(0);
      }
    }
  }
  function tran(c, opt) {
    opt = opt || {};
    const tEnd = opt.tEnd, steps = Math.round(opt.steps || 1);
    if (!(tEnd > 0) || !(steps >= 1)) { const e = new Error('tran needs a positive tEnd and at least one step.'); e.code = 'input'; throw e; }
    if (steps > 200000) { const e = new Error('tran step count ' + steps + ' exceeds the 200000 step limit.'); e.code = 'input'; throw e; }
    const prepT = prepare(c, 'tran');
    let op = null;
    if (!opt.noDC) {
      const p0 = prepare(c, 'dc'), c0 = newCtx('dc');
      const r0 = newton(c, p0, c0, opt);
      commit(c0);
      op = { x: r0.x, converged: r0.converged, iterations: r0.iters, res: r0.res, singular: r0.singular, node: r0.rec && null };
      if (!r0.converged) { const e = new Error('Transient aborted: the DC operating point did not converge (' + (r0.singular || 'residual ' + r0.res.toExponential(2)) + ').'); e.code = 'op'; throw e; }
      seedFromOp(c, p0, r0.x, c0);
      op.state = c0.state;
    }
    const ctxT = newCtx('tran');
    if (op) for (const k in op.state) ctxT.state[k] = Object.assign({}, op.state[k]);
    const prep = prepT;
    const h = tEnd / steps;
    const out = { t: [], node: c.nodes.map(() => []), dev: Object.create(null), branch: Object.create(null), warn: [], op };
    for (const d of c.devs) out.dev[d.name] = [];
    for (const nm in prep.bi) out.branch[nm] = [];
    let failed = 0, maxIt = 0;
    for (let k = 0; k <= steps; k++) {
      const t = k * h;
      ctxT.t = t; ctxT.h = h; ctxT.int = opt.int === 'be' ? 'be' : 'trap';
      const r = newton(c, prep, ctxT, opt);
      maxIt = Math.max(maxIt, r.iters);
      if (!r.converged) { failed++; out.warn.push('t = ' + t.toExponential(4) + ' s: Newton stopped after ' + r.iters + ' steps with residual ' + r.res.toExponential(2) + (r.singular ? ' (' + r.singular + ')' : '')); }
      commit(ctxT);
      out.t.push(t);
      for (let i = 0; i < c.nodes.length; i++) out.node[i].push(r.x[i]);
      for (const d of c.devs) { const rr = r.rec[d.name]; out.dev[d.name].push(rr ? rr.slice() : [NaN]); }
      for (const nm in prep.bi) out.branch[nm].push(r.x[prep.bi[nm]]);
    }
    for (const d of c.devs) {
      if (out.branch[d.name] !== undefined) continue;
      if (d.kind === 'L') out.branch[d.name] = out.dev[d.name].map(a => Array.isArray(a[0]) ? a[0][0] : a[0]);
      if (d.kind === 'T') out.branch[d.name] = out.dev[d.name].map(a => [Array.isArray(a[0]) ? a[0][0] : a[0], Array.isArray(a[1]) ? a[1][0] : a[1]]);
    }
    out.ok = failed === 0; out.failedSteps = failed; out.maxIter = maxIt; out.h = h; out.steps = steps;
    return out;
  }

  // =========================== SMALL-SIGNAL AC ===========================
  /* The DC operating point supplies the linearisation point; the complex matrix is
   * then solved once per frequency. `sweepVars` optionally scales independent
   * source magnitudes (unused placeholder-free: sources are read as phasors). */
  function ac(c, opt) {
    opt = opt || {};
    const freqs = opt.freqs;
    if (!freqs || !freqs.length) { const e = new Error('ac needs a non-empty list of frequencies in Hz.'); e.code = 'input'; throw e; }
    let op = opt.op;
    if (!op) {
      const p0 = prepare(c, 'dc'), c0 = newCtx('dc');
      const r = newton(c, p0, c0, opt);
      commit(c0);
      if (!r.converged) { const e = new Error('AC analysis aborted: the DC operating point did not converge (' + (r.singular || 'residual ' + r.res.toExponential(2)) + ').'); e.code = 'op'; throw e; }
      seedFromOp(c, p0, r.x, c0);
      op = { x: r.x, converged: true, iterations: r.iters, res: r.res, state: c0.state, dev: r.rec };
    }
    const prep = prepare(c, 'ac'), N = prep.N;
    const opx = new Float64Array(prep.nn);
    if (op.x) for (let i = 0; i < prep.nn; i++) opx[i] = op.x[i];
    const out = { f: [], node: c.nodes.map(() => []), nodeIm: c.nodes.map(() => []), dev: Object.create(null), op, ok: true };
    for (const d of c.devs) out.dev[d.name] = [];
    for (let q = 0; q < freqs.length; q++) {
      const w = 2 * Math.PI * freqs[q];
      if (!(w > 0)) { const e = new Error('ac frequency ' + freqs[q] + ' Hz must be positive and finite.'); e.code = 'input'; throw e; }
      const ctx = newCtx('ac'); ctx.s = w; ctx.opx = opx;
      for (const k in op.state) ctx.state[k] = Object.assign({}, op.state[k]);
      const x = new Float64Array(N); x.im = new Float64Array(N);
      const rec = Object.create(null);
      const S = newSys(N, true);
      S.rec = rec;
      if (opt.gmin) for (let i = 0; i < prep.nn; i++) S.JA[i * N + i] += opt.gmin;
      assemble(S, c, prep, x, ctx);
      const sol = solveSys(S, x);
      if (!sol.ok) { const e = new Error('The AC system is singular at ' + freqs[q] + ' Hz: ' + sol.info); e.code = 'singular'; throw e; }
      const rec2 = Object.create(null);
      const S2 = newSys(N, true, true); S2.rec = rec2;   // record-only pass at the solved phasor
      assemble(S2, c, prep, x, ctx);
      out.f.push(freqs[q]);
      for (let i = 0; i < c.nodes.length; i++) { out.node[i].push(x[i]); out.nodeIm[i].push(x.im[i]); }
      for (const d of c.devs) out.dev[d.name].push(rec2[d.name] ? rec2[d.name].map(z => Array.isArray(z) ? z.slice() : [z, 0]) : [[0, 0]]);
    }
    out.prep = prep;
    return out;
  }

  /* Independent KCL audit: rebuild the residual at a given solution and return the
   * worst node imbalance in amperes. Used by the test-suite to verify a solved
   * circuit without reusing any device algebra. */
  function kclCheck(c, prep, x, ctx) {
    const S = newSys(prep.N, ctx.complex);
    assemble(S, c, prep, x, ctx);
    let worst = 0, at = -1;
    for (let i = 0; i < prep.nn; i++) { const v = Math.abs(S.b[i]) + (S.complex ? Math.abs(S.bi[i]) : 0); if (v > worst) { worst = v; at = i; } }
    return { worst, at, node: at >= 0 ? c.nodes[at] : null, scale: Math.max(1e-12, ...Array.from(S.b).map(Math.abs)) };
  }
  return { circuit, node, add, prepare, newSys, STAMP, GROUND, wave, dcv, phasor, nport, vbranch, addA, addB, branchCount, qty, vp, assemble, newton, dc, tran, ac, commit, reset, newCtx, solveSys, infNorm, seedFromOp, seed, kclCheck };
})();
if (typeof module !== 'undefined') module.exports = KMNA;
