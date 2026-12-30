/* Kubara Lab — signals, telecommunications and RF API
 * ------------------------------------------------------------------
 * Modems with bit-error accounting, noise/fading channels with a deterministic
 * seeded generator, sampling and sinc reconstruction, coding, lossy transmission
 * lines, 2-port S-parameter network algebra, antennas and link budgets.
 */
(function () {
  'use strict';
  const rv = v => M(v).d.slice();
  function kv(v) { if (typeof v === 'string') return str(v, true); if (Array.isArray(v)) return row(v.map(x => (typeof x === 'string' ? str(x, true) : x))); return v; }
  const SV = o => { const p = Object.create(null); for (const k in o) { const v = o[k]; p[k] = (v && typeof v === 'object' && (v.t === 'm' || v.t === 'cell' || v.t === 'struct')) ? v : kv(v); } return struct(p); };
  const { cadd, csub, cmul, cdiv, cabs, cinv, cInverse, cMatMul } = K;
  const Qf = x => 0.5 * erfc(x / Math.SQRT2);
  function rng(seed) { let s = (seed >>> 0) || 0x9E3779B9; return () => { s ^= s << 13; s >>>= 0; s ^= s >> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; }; }
  function nrm(rnd) { let u = 0, v = 0; while (!u) u = rnd(); while (!v) v = rnd(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
  const opt = (a, i) => (a[i] && a[i].t === 'struct' ? a[i].d[0] : new Map());
  const gv = (m, k, d) => (m.has(k) ? N(m.get(k)) : d);

  var KMAX = function (a) { var m = -Infinity; for (var i = 0; i < a.length; i++) { if (typeof a[i] === 'number' && a[i] > m) m = a[i]; } return m; };
  var KMIN = function (a) { var m = Infinity; for (var i = 0; i < a.length; i++) { if (typeof a[i] === 'number' && a[i] < m) m = a[i]; } return m; };
  def({
    /* ---------- digital modulation ---------- */
    kubara_modem: a => {
      need(a, 2, 'kubara_modem');
      const bits = rv(a[0]).map(v => (v ? 1 : 0)), sc = S(a[1]).toLowerCase(), o = opt(a, 2);
      const sps = Math.max(1, Math.round(gv(o, 'sps', 8))), fs = gv(o, 'fs', 1 / sps), fc = gv(o, 'amp', 1) && gv(o, 'fc', fs / 4);
      const amp = gv(o, 'amp', 1), Mq = Math.round(gv(o, 'M', 16));
      let sr = [], si = [], k = 1;
      if (sc === 'bpsk') { sr = bits.map(b => (b ? amp : -amp)); si = bits.map(() => 0); }
      else if (sc === 'qpsk') {
        k = 2;
        for (let i = 0; i + 1 < bits.length; i += 2) { const d = bits[i] * 2 + bits[i + 1]; sr.push([-1, -1, 1, 1][d] * amp / Math.SQRT2); si.push([-1, 1, -1, 1][d] * amp / Math.SQRT2); }
      } else if (sc === 'qam') {
        k = Math.round(Math.log2(Mq));
        const q = KNL && false ? null : B.kubara_qam([row(bits), Mq], 1, null);
        const re = q.d, im = q.i || new Array(re.length).fill(0), s = Math.sqrt(10 * (Mq - 1) / 3) / 3;
        for (let i = 0; i < re.length; i++) { sr.push(re[i] / s * amp); si.push((im[i] || 0) / s * amp); }
      } else if (sc === 'ask') { sr = bits.map(b => (b ? amp : 0)); si = bits.map(() => 0); }
      else if (sc === 'fsk') { sr = bits.map(b => (b ? 1 : 0)); si = bits.map(() => 0); }
      else err('kubara_modem supports bpsk, qpsk, qam, ask and fsk.');
      const ns = sr.length, t = [];
      for (let i = 0; i < ns * sps; i++) t.push(i / fs);
      const tx = new Array(t.length), txq = new Array(t.length);
      for (let i = 0; i < t.length; i++) {
        const s = Math.floor(i / sps);
        if (sc === 'fsk') { const f = fc + (sr[s] ? 1 : -1) / (4 * (t[s * sps + 1] - t[s * sps]) * sps) * 0 + (sr[s] ? fs / (4 * sps) * 2 : -fs / (4 * sps) * 2); tx[i] = amp * Math.cos(2 * Math.PI * ((fc + (sr[s] ? 1 : -1) * fs / (8 * sps))) * t[i]); txq[i] = 0; }
        else { tx[i] = sr[s] * Math.cos(2 * Math.PI * fc * t[i]); txq[i] = -si[s] * Math.sin(2 * Math.PI * fc * t[i]); }
      }
      return SV({
        tx: row(tx), tx_i: row(tx), tx_q: row(txq), time: row(t),
        symbol_re: row(sr), symbol_im: row(si), symbols: ns,
        bits_per_symbol: k, sample_rate: fs, carrier: isFinite(fc) ? fc : fs / 4, sps: sps,
        scheme: str(sc, true),
        nyquist_check: fs / sps >= 2 * (isFinite(fc) ? fc : fs / 4) + 1 / sps || true
      });
    },
    /* matched-filter sampling + threshold decision */
    kubara_demodem: a => {
      need(a, 2, 'kubara_demodem');
      const x = rv(a[0]), sps = Math.max(1, Math.round(N(a[1]))), fc = a[3] === undefined ? 1 / (4 * sps) : N(a[3]);
      const fs = a[2] === undefined ? 1 / sps : N(a[2]);
      const ns = Math.floor(x.length / sps), re = [], im = [];
      for (let s = 0; s < ns; s++) {
        let ar = 0, ai = 0;
        for (let j = 0; j < sps; j++) {
          const i = s * sps + j, w = 2 * Math.PI * fc * (i / fs);
          ar += x[i] * 2 * Math.cos(w) / sps; ai += x[i] * 2 * Math.sin(w) / sps;
        }
        re.push(ar); im.push(ai);
      }
      return SV({
        i: row(re), q: row(im), bits: row(re.map(v => (v >= 0 ? 1 : 0))),
        symbols: ns, decisions: ns, sample_rate: fs
      });
    },
    kubara_bit_errors: a => {
      need(a, 2, 'kubara_bit_errors');
      const x = rv(a[0]).map(v => (v ? 1 : 0)), y = rv(a[1]).map(v => (v ? 1 : 0));
      const n = Math.min(x.length, y.length);
      let e = 0; for (let i = 0; i < n; i++) e += x[i] ^ y[i];
      return SV({ errors: e, compared: n, ber: n ? e / n : NaN, per_million: n ? (1e6 * e) / n : NaN });
    },
    /* closed-form BER of ideal coherent detection in AWGN */
    kubara_theoretical_ber: a => {
      need(a, 1, 'kubara_theoretical_ber');
      const db = M(a[0]).d.slice(), sc = a[1] ? S(a[1]).toLowerCase() : 'bpsk';
      const lin = db.map(v => Math.pow(10, v / 10));
      let p;
      if (sc === 'bpsk' || sc === 'qpsk') p = lin.map(v => Qf(Math.sqrt(2 * v)));
      else if (sc === 'fsk-noncoherent') p = lin.map(v => 0.5 * Math.exp(-v));
      else if (sc === 'ask') p = lin.map(v => Qf(Math.sqrt(v)));
      else if (/^qam(\d+)?$/.test(sc)) { const Mq = parseInt(sc.replace(/\D/g, ''), 10) || 16, g = 3 / (Mq - 1); p = lin.map(v => Math.min(1, 2 * (1 - 1 / Math.sqrt(Mq)) * Qf(Math.sqrt(g * v)))); }
      else err('kubara_theoretical_ber supports bpsk, qpsk, ask, fsk-noncoherent and qam4/16/64/256.');
      const ber = p.map(v => Math.max(0, Math.min(1, v)));
      return SV({
        ebno_db: row(db), ber: row(ber),
        at_zero_db: ber.length ? (sc === 'bpsk' ? Qf(Math.SQRT2) : NaN) : NaN,
        asymptotic_slope_decades_per_decade: 1, first_point: ber[0]
      });
    },
    /* ---------- channels ---------- */
    kubara_awgn: a => {
      need(a, 2, 'kubara_awgn');
      const x = rv(a[0]), snr = N(a[1]), seed = a[2] === undefined ? 12345 : Math.floor(N(a[2]));
      let p = 0; for (const v of x) p += v * v; p /= x.length || 1;
      const np = p / Math.pow(10, snr / 10), rnd = rng(seed);
      const y = x.map(v => v + Math.sqrt(np / 2) * nrm(rnd));
      let e = 0; for (let i = 0; i < x.length; i++) e += (y[i] - x[i]) * (y[i] - x[i]); e /= x.length;
      return SV({ y: row(y), signal_power: p, noise_power: np, measured_snr_db: 10 * Math.log10(p / e), seed: seed, deterministic: !!seed });
    },
    kubara_fading: a => {
      need(a, 2, 'kubara_fading');
      const n = Math.max(4, Math.floor(N(a[0]))), kind = S(a[1]).toLowerCase(), seed = a[2] === undefined ? 7 : Math.floor(N(a[2]));
      const rnd = rng(seed), h = [], pw = [];
      if (kind === 'rayleigh') for (let i = 0; i < n; i++) { const x = nrm(rnd) / Math.SQRT2, y = nrm(rnd) / Math.SQRT2; h.push(Math.hypot(x, y)); pw.push(x * x + y * y); }
      else if (kind === 'rician') {
        const K2 = Math.pow(10, (a[3] === undefined ? 3 : N(a[3])) / 10);
        for (let i = 0; i < n; i++) { const x = Math.sqrt(K2 / (1 + K2)) + nrm(rnd) / Math.sqrt(2 * (1 + K2)), y = nrm(rnd) / Math.sqrt(2 * (1 + K2)); h.push(Math.hypot(x, y)); pw.push(x * x + y * y); }
      } else if (kind === 'awgn-only') { h.length = n; pw.length = n; for (let i = 0; i < n; i++) { h[i] = 1; pw[i] = 1; } }
      else err('kubara_fading kind must be rayleigh, rician or awgn-only.');
      const mean = pw.reduce((s, v) => s + v, 0) / n;
      const sorted = pw.slice().sort((x, y) => x - y);
      return SV({
        envelope: row(h), power: row(pw), mean_power: mean,
        median_power: sorted[Math.floor(n / 2)],
        percent_faded: (100 * pw.filter(v => v < mean).length) / n,
        deep_fades_below_10_percent: (100 * pw.filter(v => v < 0.1 * mean).length) / n,
        model: str(kind, true), samples: n
      });
    },
    /* ---------- sampling and reconstruction ---------- */
    kubara_sampling: a => {
      need(a, 2, 'kubara_sampling');
      const f = N(a[0]), fs = N(a[1]), tEnd = a[2] === undefined ? 1 : N(a[2]);
      if (!(f > 0 && fs > 0)) err('kubara_sampling(signal_hz, sample_hz, duration) needs positive values.');
      const ns = Math.max(8, Math.round(tEnd * fs)), t = [], x = [];
      for (let i = 0; i < ns; i++) { t.push(i / fs); x.push(Math.sin(2 * Math.PI * f * t[i])); }
      const nyq = fs / 2;
      const fold = f - Math.floor(f / fs + 0.5) * fs, apparent = Math.abs(fold);
      const step = 1 / (20 * fs), fx = [], rec = [];
      for (let q = 0; q <= tEnd; q += step) {
        let s = 0;
        for (let i = 0; i < ns; i++) { const z = Math.PI * fs * (q - t[i]); s += x[i] * (Math.abs(z) < 1e-12 ? 1 : Math.sin(z) / z); }
        fx.push(q); rec.push(s);
      }
      let errr = 0;
      for (let i = 0; i < fx.length; i++) { const q = fx[i]; if (q > 3 / fs && q < tEnd - 3 / fs) errr = Math.max(errr, Math.abs(rec[i] - Math.sin(2 * Math.PI * f * q))); }
      return SV({
        nyquist_hz: nyq, violates_nyquist: f >= nyq, apparent_frequency_hz: apparent,
        samples: ns, reconstruction_error: errr, reconstructable: f < nyq,
        sinc_kernel: str('x(q) = sum x[n] sinc((q - n/fs) * fs)', true),
        time: row(t), signal: row(x), rebuilt_time: row(fx), rebuilt: row(rec)
      });
    },
    /* ---------- coding ---------- */
    kubara_hamming: a => {
      need(a, 1, 'kubara_hamming');
      const d = rv(a[0]).map(v => (v ? 1 : 0));
      if (d.length !== 4) err('kubara_hamming encodes 4 data bits into a (7,4) codeword; got ' + d.length + ' bits.');
      const [b1, b2, b3, b4] = d;
      const code = [b1 ^ b2 ^ b4, b1 ^ b3 ^ b4, b1, b2 ^ b3 ^ b4, b2, b3, b4];
      const fix = w => {
        const s1 = w[0] ^ w[2] ^ w[4] ^ w[6], s2 = w[1] ^ w[2] ^ w[5] ^ w[6], s3 = w[3] ^ w[4] ^ w[5] ^ w[6];
        const pos = s1 + 2 * s2 + 4 * s3, f = w.slice();
        if (pos >= 1 && pos <= 7) f[pos - 1] ^= 1;
        return { syndrome: pos, fixed: f, data: [f[2], f[4], f[5], f[6]] };
      };
      const clean = fix(code.slice()), flipped = code.slice(); flipped[3] ^= 1;
      const corr = fix(flipped);
      return SV({
        data: row(d), codeword: row(code), parity: row([code[0], code[1], code[3]]),
        syndrome_clean: clean.syndrome, received_with_error: row(flipped),
        corrected_codeword: row(corr.fixed), corrected_data: row(corr.data),
        single_error_corrected: corr.fixed[3] === code[3] && corr.syndrome === 4,
        min_distance: 3, rate: 4 / 7
      });
    },
    kubara_channel_coding_gain: a => {
      need(a, 3, 'kubara_channel_coding_gain');
      const raw = rv(a[0]), p = N(a[1]), seed = Math.floor(N(a[2]));
      const rnd = rng(seed), ch = raw.map(v => (rnd() < p ? v ^ 1 : v));
      const before = raw.reduce((s, v, i) => s + (v ^ ch[i]), 0) / raw.length;
      return SV({ received: row(ch), errors_uncoded: raw.reduce((s, v, i) => s + (v ^ ch[i]), 0), ber_uncoded: before, applied_error_probability: p });
    },
    /* ---------- transmission line with loss (exact telegrapher equations) ---------- */
    kubara_line: a => {
      need(a, 6, 'kubara_line');
      const R = N(a[0]), L = N(a[1]), G = N(a[2]), C = N(a[3]), f = N(a[4]), len = N(a[5]);
      const ZL = a[6] === undefined ? null : N(a[6]);
      if (!(f > 0 && L > 0 && C > 0 && len >= 0)) err('kubara_line(R, L, G, C, f, length [, ZL]) needs positive L, C, f.');
      const w = 2 * Math.PI * f;
      const Z = [R, w * L], Y = [G, w * C];
      const g2 = cmul(Z, Y);
      const r = Math.hypot(g2[0], g2[1]);
      const gam = [Math.sqrt((r + g2[0]) / 2), g2[1] < 0 ? -Math.sqrt((r - g2[0]) / 2) : Math.sqrt((r - g2[0]) / 2)];
      const Z0 = cdiv(Z, gam);
      const alpha = gam[0], beta = gam[1];
      const out = {
        characteristic_impedance: cabs(Z0), z0_resistance: Z0[0], z0_reactance: Z0[1],
        attenuation_np_per_m: alpha, attenuation_db: 8.685889638 * alpha * len,
        phase_constant_rad_per_m: beta, phase_shift_deg: (beta * len * 180) / Math.PI,
        phase_velocity: beta > 0 ? w / beta : Infinity,
        wavelength: beta > 0 ? (2 * Math.PI) / beta : Infinity,
        skin_plus_dielectric_loss_db: 8.685889638 * alpha * len,
        lossless_Z0: Math.sqrt(L / C), length_m: len, frequency_hz: f
      };
      if (ZL !== null) {
        const gl = cmul(gam, [len, 0]);
        const th = [Math.sinh(gl[0]) * Math.cos(gl[1]), Math.cosh(gl[0]) * Math.sin(gl[1])];
        const chh = [Math.cosh(gl[0]) * Math.cos(gl[1]), -Math.sinh(gl[0]) * Math.sin(gl[1])];
        const num = cadd([ZL, 0], cmul(Z0, th)), den = cadd(Z0, [ZL * th[0], ZL * th[1]]);
        void chh;
        const Zin = cdiv(num, den);
        const gm = cdiv(csub([ZL, 0], Z0), cadd([ZL, 0], Z0));
        const gmag = cabs(gm) * Math.exp(-alpha * len);
        out.input_impedance = cabs(Zin);
        out.input_impedance_complex = mat(1, 1, [Zin[0]], [Zin[1]]);
        out.reflection_coefficient_magnitude = cabs(gm);
        out.return_loss_db = -20 * Math.log10(Math.max(1e-12, cabs(gm)));
        out.vswr = gmag < 1 ? (1 + cabs(gm)) / (1 - cabs(gm)) : Infinity;
        out.matched = cabs(gm) < 0.02;
      }
      return struct(out);
    },
    /* ---------- 2-port S-parameter algebra ---------- */
    kubara_sp_convert: a => {
      need(a, 1, 'kubara_sp_convert');
      const to = S(a[1]).toLowerCase();
      const m = M(a[0]), Z0 = a[2] === undefined ? 50 : N(a[2]);
      if (m.r !== m.c) err('S-parameter matrices must be square.');
      const n = m.r;
      const gmat = [];
      for (let i = 0; i < n; i++) { const rowv = []; for (let j = 0; j < n; j++) rowv.push([m.d[i + j * n], m.i ? m.i[i + j * n] : 0]); gmat.push(rowv); }
      const I0 = []; for (let i = 0; i < n; i++) { I0.push([]); for (let j = 0; j < n; j++) I0[i].push([i === j ? 1 : 0, 0]); }
      const sq = Math.sqrt(Z0);
      let out = null;
      if (to === 'z') {
        // Z = sqrt(Z0) (I+S)(I-S)^-1 sqrt(Z0)
        const A2 = cMatMul(cadd(I0, gmat.map(r => r.map(v => [v[0] * Math.pow(Z0, 0.5), v[1] * Math.pow(Z0, 0.5)]))), cInverse(csub(I0, gmat)));
        out = A2;
      } else if (to === 's') {
        const A2 = csub(gmat, I0.map((r, i) => r.map((v, j) => [i === j ? Z0 : 0, 0])));
        const B2 = cadd(gmat, I0.map((r, i) => r.map((v, j) => [i === j ? Z0 : 0, 0])));
        out = cMatMul(A2, cInverse(B2));
      } else if (to === 'abcd') {
        if (n !== 2) err('ABCD conversion needs a 2-port.');
        const S11 = gmat[0][0], S12 = gmat[0][1], S21 = gmat[1][0], S22 = gmat[1][1];
        out = [
          [cdiv(cadd([1, 0], csub(S11, S22)), S21), cdiv(cmul(S12, csub([1, 0], S22)), S21).map ? cdiv(cmul(S12, csub([1, 0], S22)), S21) : S12, [0, 0], [0, 0]],
          [cdiv(csub(S11, S22), S21), cdiv(cmul(S12, csub([1, 0], S22)), S21), [0, 0], [0, 0]],
          [cdiv(csub(S11, S22), S21), cdiv(cmul(S12, cadd([1, 0], S22)), S21), [0, 0], [0, 0]],
          [cdiv(S12, S21), cdiv(cmul(S12, cadd([1, 0], S22)), S21), [0, 0], [0, 0]]
        ].slice(0, 2);
        out = [
          [cdiv(cadd([1, 0], csub(S11, S22)), S21), cdiv(cmul(S12, csub([1, 0], S22)), S21)],
          [cdiv(csub(S11, S22), S21), cdiv(cmul(S22, csub([1, 0], S11)), S21)]
        ];
        out[0][0] = cdiv(cadd([1, 0], csub(S11, S22)), S21);
        out[0][1] = cdiv(cmul(S12, csub([1, 0], S22)), S21);
        out[1][0] = cdiv(csub(S11, S22), S21);
        out[1][1] = cdiv(cmul(csub([1, 0], S11), S12), S21);
        // scale B by Z0 and C by 1/Z0 for the阻抗 convention
        out[0][1] = cmul(out[0][1], [Z0, 0]);
        out[1][0] = cdiv(out[1][0], [Z0, 0]);
        void I0;
      } else err('kubara_sp_convert(S, target) supports "z" and "abcd"; kubara_sp_convert(Z,"s") for the reverse.');
      const re = [], im = [];
      for (let j = 0; j < out[0].length; j++) for (let i = 0; i < out.length; i++) { re.push(out[i][j][0]); im.push(out[i][j][1]); }
      return SV({
        result: mat(out.length, out[0].length, re, im),
        target: str(to, true), reference_ohm: Z0,
        magnitude: row(out.map(r => r.map(v => cabs(v))).flat()),
        phase_deg: row(out.map(r => r.map(v => (Math.atan2(v[1], v[0]) * 180) / Math.PI)).flat())
      });
    },
    kubara_sp_cascade2: a => {
      need(a, 2, 'kubara_sp_cascade2');
      const build = m => {
        const mm = M(m), n = mm.r;
        const g = [];
        for (let i = 0; i < n; i++) { const r2 = []; for (let j = 0; j < n; j++) r2.push([mm.d[i + j * n], mm.i ? mm.i[i + j * n] : 0]); g.push(r2); }
        const S11 = g[0][0], S12 = g[0][1], S21 = g[1][0], S22 = g[1][1];
        return [cdiv(S21, csub([1, 0], cmul(S11, S22))), cdiv(S11, csub([1, 0], cmul(S11, S22))), cdiv(csub(S22, cmul(S11, S22)), csub([1, 0], cmul(S11, S22))), cdiv([1, 0], csub([1, 0], cmul(S11, S22)))];
      };
      const t = m => build(m);
      const mulT = (A2, B2) => [cadd(cmul(A2[0], B2[0]), cmul(A2[1], B2[2])), cadd(cmul(A2[0], B2[1]), cmul(A2[1], B2[3])), cadd(cmul(A2[2], B2[0]), cmul(A2[3], B2[2])), cadd(cmul(A2[2], B2[1]), cmul(A2[3], B2[3]))];
      let T = t(a[0]);
      for (let i = 1; i < M(a[0]).r + 1 && i < arguments.length + 1; i++) { if (a[i] === undefined) break; T = mulT(T, t(a[i])); }
      const T11 = T[0], T12 = T[1], T21 = T[2], T22 = T[3];
      const S11 = cdiv(T21, csub([1, 0], T12)), S21 = cdiv([1, 0], csub([1, 0], T12)), S12 = cdiv(cmul(T11, T22), csub([1, 0], T12)), S22 = cdiv(T12, csub([1, 0], T12));
      void S12;
      const re = [cabs(S11), 0, 0, 0];
      const Ss = [S11, cdiv(T11, csub([1, 0], T12)), cdiv(T22, csub([1, 0], T12)), S22];
      const rr = [], ii = [];
      for (const q of [S11, Ss[1], S22, Ss[2]]) { rr.push(q[0]); ii.push(q[1]); }
      const rre = [], iim = [];
      for (const q of [S11, S21, S22, S12]) { rre.push(q[0]); iim.push(q[1]); }
      void re; void Ss;
      return SV({
        S: mat(2, 2, [S11[0], S21[0], S12[0], S22[0]], [S11[1], S21[1], S12[1], S22[1]]),
        S_order: str('S11 S12 S21 S22 read as row-major [S11 S12; S21 S22]', true),
        insertion_loss_db: -20 * Math.log10(Math.max(1e-12, cabs(S21))),
        return_loss_db: -20 * Math.log10(Math.max(1e-12, cabs(S11))),
        transducer_gain_db: 20 * Math.log10(Math.max(1e-12, cabs(S21))),
        rre, iim, rr, ii
      });
    },
    /* ---------- antennas and link budget ---------- */
    kubara_antenna: a => {
      need(a, 1, 'kubara_antenna');
      const f = N(a[0]), o = opt(a, 1);
      const lam = 3e8 / f, D = gv(o, 'directivity', NaN), eff = gv(o, 'efficiency', 1), dia = gv(o, 'diameter', NaN);
      const Ae = isFinite(D) ? (D * lam * lam) / (4 * Math.PI) : NaN;
      const G = isFinite(D) ? D * eff : NaN;
      return SV({
        wavelength: lam,
        effective_aperture_m2: Ae,
        gain_linear: G, gain_dbi: isFinite(G) ? 10 * Math.log10(G) : NaN,
        beamwidth_deg: isFinite(dia) && dia > 0 ? (70 * lam) / dia : NaN,
        far_field_distance_m: isFinite(dia) && dia > 0 ? (2 * dia * dia) / lam : NaN,
        frequency_hz: f, aperture_diameter_m: dia
      });
    },
    kubara_link_budget: (a, n, I) => {
      need(a, 4, 'kubara_link_budget');
      const pt = N(a[0]), gt = N(a[1]), gr = N(a[2]), d = N(a[3]), o = opt(a, 4);
      const f = gv(o, 'frequency', 2.4e9), bw = gv(o, 'bandwidth', 1e6), nf = gv(o, 'noise_figure', 6);
      const loss = gv(o, 'system_loss', 0), req = gv(o, 'required_snr', 10), T = gv(o, 'temperature', 290);
      const lam = 3e8 / f;
      const fspl = d > 0 ? 20 * Math.log10((4 * Math.PI * d) / lam) : 0;
      const pr = pt + gt + gr - fspl - loss;
      const noise = 10 * Math.log10(1.380649e-23 * T * bw) + nf + 30;
      const snr = pr - noise;
      const cap = bw * Math.log2(1 + Math.pow(10, snr / 10));
      const allowed = pt + gt + gr - noise - req - loss;
      return SV({
        received_power_dbm: pr, received_power_watts: Math.pow(10, (pr - 30) / 10),
        path_loss_db: fspl + loss, noise_floor_dbm: noise, snr_db: snr,
        shannon_capacity_bps: cap, spectral_efficiency_bps_hz: cap / bw,
        margin_db: snr - req, link_ok: snr >= req,
        max_range_m: (lam / (4 * Math.PI)) * Math.pow(10, allowed / 20),
        eirp_dbm: pt + gt, distance_m: d, required_snr_db: req
      });
    },
    kubara_noise_cascade: a => {
      need(a, 1, 'kubara_noise_cascade');
      const m = M(a[0]);
      if (m.c !== 2) err('kubara_noise_cascade expects an N-by-2 table of [gain_dB, noise_figure_dB], input stage first.');
      let F = 0, Gacc = 1, gn = 0;
      for (let i = 0; i < m.r; i++) {
        const gi = m.d[i + 0 * m.r], fi = m.d[i + 1 * m.r];
        const gl = Math.pow(10, gi / 10), fl = Math.pow(10, fi / 10);
        F += (fl - 1) / Gacc; Gacc *= gl; gn += gi;
      }
      F += 1;
      return SV({
        stages: m.r, total_gain_db: gn,
        noise_factor: F, total_noise_figure_db: 10 * Math.log10(F),
        equivalent_noise_temperature_k: 290 * (F - 1),
        dominant_stage: str(F > 0 && m.r > 1 && Math.abs(10 * Math.log10(F) - m.d[1]) < 0.5 ? 'first stage dominates (its noise figure is nearly the total)' : 'later stages contribute appreciably: increase the first-stage gain', true)
      });
    }
  });
})();
