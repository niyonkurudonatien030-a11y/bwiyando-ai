/* Kubara Lab — circuit API (interpreter bindings for the integrated engine)
 * ------------------------------------------------------------------
 * KNL netlist text in, engineering results out. Every result is a struct with
 * NAMED node fields, so a student reads v(out) rather than guessing which matrix
 * column a node became. All analysis uses js/circuit/mna.js — the same Newton
 * core for DC, transient and small-signal AC.
 */
(function () {
  'use strict';
  const A0 = z => (Array.isArray(z) ? (typeof z[0] === 'number' ? z[0] : 0) : typeof z === 'number' ? z : 0);
  const cellOf = arr => cellv(1, arr.length, arr.map(x => (typeof x === 'string' ? str(x, true) : x)));
  const crow = (re, im) => (im && im.some ? mat(1, re.length, re, im) : row(re));
  function kv(v) { if (typeof v === 'string') return str(v, true); if (Array.isArray(v)) return row(v.map(x => (typeof x === 'string' ? str(x, true) : x))); return v; }
  const named = o => { const p = Object.create(null); for (const k in o) { const v = o[k]; p[k] = (v && typeof v === 'object' && (v.t === 'm' || v.t === 'cell' || v.t === 'struct')) ? v : kv(v); } return struct(p); };

  /* A netlist arrives either as one string or as a cell array of lines. Kubara
   * string literals cannot hold a raw newline, so the Circuit workspace and the
   * bundled examples use the cell form:
   *     nl = {"V1 a 0 dc 5", "R1 a b 1k", "R2 b 0 1k"};
   */
  function txt(v) { if (typeof v === 'string') return v; if (isStr(v)) return S(v); if (v && v.t === 'cell') { const o = []; for (const x of v.d) o.push(txt(x)); return o.join('\n'); } return null; }
  function parseNet(t) {
    if (t && t.t === 'cell') { const o = []; for (const x of t.d) o.push(S(x)); return o.join('\n'); }
    if (typeof t === 'string') return t;
    if (isStr(t)) return S(t);
    err('A netlist must be text or a cell array of netlist lines, e.g. kubara_dc({"V1 a 0 dc 5", "R1 a 0 1k"}).');
  }
  function txt2(v) { if (typeof v === 'string') return v; if (isStr(v)) return S(v); err('A node or component name must be given as text in quotes.'); }
  function compiled(t) {
    const parsed = KNL.parse(parseNet(t));
    const res = KNL.validate(parsed, KMNA, KC);
    if (res.errors.length) err('The netlist has ' + res.errors.length + ' problem' + (res.errors.length > 1 ? 's' : '') + ':\n - ' + res.errors.map(e => 'line ' + e[0] + ': ' + e[1]).join('\n - '));
    return res;
  }
  function opt(a, i, d) {
    if (a[i] === undefined) return Object.assign({}, d);
    const v = a[i];
    if (v && v.t === 'struct') {
      const o = {};
      for (const [k, x] of v.d[0]) {
        const val = (x && x.t === 'm' && x.d && x.d.length) ? (x.d.length === 1 ? x.d[0] : x) : x;
        o[k] = val; o[k.toLowerCase()] = val;
      }
      return Object.assign({}, d, o);
    }
    if (typeof v === 'number') return Object.assign({}, d, { value: v });
    return Object.assign({}, d);
  }
  function dcOpts(r, o) { return { tolI: o.tol || r.opts.tolI, tolV: o.tolv || r.opts.tol, maxIter: o.maxiter || r.opts.maxiter, gmin: r.opts.gmin }; }

  /* Operating-region and small-signal parameter extraction for transistors. */
  function classify(c, dev, node) {
    const out = Object.create(null);
    for (const d of c.devs) {
      const cur = dev[d.name]; if (!cur) continue;
      const n = d.nodes.map(k => (k in node ? node[k] : 0));
      if (d.kind === 'Q') {
        const ic = A0(cur[0]), ib = A0(cur[1]), ie = A0(cur[2]);
        const vce = n[0] - n[2], vbe = n[1] - n[2], sg = d.p.pnp ? -1 : 1;
        const region = Math.abs(ib) <= 1e-15 && Math.abs(ic) <= 1e-13 ? 'cutoff'
          : (sg * vce <= (d.p.pnp ? -0.25 : 0.25) && sg * vbe > 0.4) ? 'saturation'
            : (sg * vbe > 0.4 ? 'forward-active' : 'cutoff');
        const gm = Math.abs(ic) / KC.T_NOM;
        Object.assign(out, {
          [d.name]: region, [d.name + '_region']: region,
          [d.name + '_ic']: ic, [d.name + '_ib']: ib, [d.name + '_vce']: vce, [d.name + '_vbe']: vbe,
          [d.name + '_beta']: Math.abs(ib) > 1e-18 ? ic / ib : Infinity,
          [d.name + '_gm']: gm,
          [d.name + '_rpi']: gm > 0 ? Math.max(1, d.p.bf) / gm : Infinity,
          [d.name + '_ro']: Number.isFinite(d.p.va) && d.p.va !== 0 && Math.abs(ic) > 1e-15 ? Math.abs(d.p.va) / Math.abs(ic) : Infinity
        });
      } else if (d.kind === 'M') {
        const id = A0(cur[0]), vgs = n[1] - n[2], vds = n[0] - n[2];
        const sg = d.p.pch ? -1 : 1, ugs = sg * vgs, uds = sg * vds;
        const vth = d.p.vt0 === undefined ? (d.p.vt || 1) : d.p.vt0;
        const region = ugs <= vth ? 'cutoff' : (uds >= ugs - vth ? 'saturation' : 'triode');
        const kn = (d.p.kp || 0) * (d.p.w || 1) / (d.p.l || 1) * (d.p.mult || 1);
        Object.assign(out, {
          [d.name]: region, [d.name + '_region']: region, [d.name + '_id']: id, [d.name + '_vgs']: ugs, [d.name + '_vds']: uds,
          [d.name + '_gm']: Math.max(0, kn * Math.max(0, ugs - vth) * (1 + (d.p.lambda || 0) * Math.abs(vds))),
          [d.name + '_ro']: (d.p.lambda && Math.abs(id) > 1e-15) ? 1 / (Math.abs(d.p.lambda) * Math.abs(id)) : Infinity
        });
      } else if (d.kind === 'D') {
        const i = A0(cur[0]), v = n[0] - n[1];
        Object.assign(out, { [d.name]: i > 1e-9 ? 'conducting' : i < -1e-9 ? 'reverse' : 'off', [d.name + '_region']: i > 1e-9 ? 'conducting' : i < -1e-9 ? 'reverse' : 'off', [d.name + '_v']: v, [d.name + '_i']: i, [d.name + '_rd']: i > 1e-9 ? KC.T_NOM / i : Infinity });
      }
    }
    return out;
  }

  var KMAX = function (a) { var m = -Infinity; for (var i = 0; i < a.length; i++) { if (typeof a[i] === 'number' && a[i] > m) m = a[i]; } return m; };
  var KMIN = function (a) { var m = Infinity; for (var i = 0; i < a.length; i++) { if (typeof a[i] === 'number' && a[i] < m) m = a[i]; } return m; };
  def({
    /* ---- 1. netlist inspection ------------------------------------------- */
    kubara_netlist: a => {
      need(a, 1, 'kubara_netlist');
      const r = compiled(a[0]);
      return named({
        nodes: cellOf(r.circuit.nodes.concat(['ground'])),
        components: cellOf(r.circuit.devs.map(d => d.name + ' ' + KNL.kindName(d.kind) + ' [' + d.nodes.join(',') + ']')),
        component_count: r.circuit.devs.length,
        models: cellOf(Object.keys(r.models)),
        analysis: r.analysis ? r.analysis.kind : 'operating point',
        unknowns_estimate: r.circuit.nodes.length
      });
    },

    /* ---- 2. DC operating point ------------------------------------------- */
    kubara_dc: a => {
      need(a, 1, 'kubara_dc');
      const r = compiled(a[0]), o = opt(a, 1, {}), s = KMNA.dc(r.circuit, dcOpts(r, o));
      const nv = {}; for (const k in s.node) nv[k] = s.node[k]; nv.ground = 0;
      const cu = {};
      for (const d of r.circuit.devs) {
        const c = s.dev[d.name];
        if (!c) { cu[d.name] = 0; continue; }
        if (d.kind === 'Q') cu[d.name] = row([-A0(c[0]), -A0(c[1]), -A0(c[2])]);      // into C, B, E
        else if (d.kind === 'M') cu[d.name] = row([-A0(c[0]), -A0(c[1]), -A0(c[2]), -A0(c[3])]); // into D, G, S, B
        else if (d.kind === 'T') cu[d.name] = row([A0(Array.isArray(c[0]) ? c[0] : c[0]), A0(c[1])]);
        else cu[d.name] = A0(c[0]);
      }
      const pw = {};
      for (const d of r.circuit.devs) {
        const c = s.dev[d.name]; if (!c) continue;
        if (d.kind === 'Q') pw[d.name] = Math.abs((s.node[d.nodes[0]] - s.node[d.nodes[2]]) * A0(c[0])) + Math.abs((s.node[d.nodes[1]] - s.node[d.nodes[2]]) * A0(c[1]));
        else if (d.kind === 'M') pw[d.name] = Math.abs((s.node[d.nodes[0]] - s.node[d.nodes[2]]) * A0(c[0]));
        else { const v1 = d.nodes[0] in s.node ? s.node[d.nodes[0]] : 0, v2 = d.nodes[1] in s.node ? s.node[d.nodes[1]] : 0; pw[d.name] = A0(c[0]) * (v1 - v2); }
      }
      return named(Object.assign({
        converged: !!s.converged, iterations: s.iterations, residual: s.residual,
        node: named(nv), current: named(cu), power: named(pw),
        nodes: cellOf(r.circuit.nodes), components: cellOf(r.circuit.devs.map(d => d.name))
      }, classify(r.circuit, s.dev, s.node)));
    },

    /* ---- 3. transient analysis ------------------------------------------- */
    kubara_tran: a => {
      need(a, 1, 'kubara_tran');
      const r = compiled(a[0]), o = opt(a, 1, {});
      const an = r.analysis && r.analysis.kind === 'tran' ? r.analysis : null;
      let tEnd = o.tEnd !== undefined ? o.tEnd : o.end;
      let steps = o.steps;
      if (tEnd === undefined && a[1] !== undefined && typeof a[1] === 'number' + '') { try { tEnd = N(a[1]); } catch (e) { tEnd = undefined; } }
      if (steps === undefined && a[2] !== undefined) { try { steps = Math.floor(N(a[2])); } catch (e) { steps = undefined; } }
      if (tEnd === undefined && an) tEnd = an.tStop;
      if (steps === undefined && an) steps = Math.max(2, Math.round(an.tStop / an.printStep));
      if (!(tEnd > 0)) err('kubara_tran needs a stop time: kubara_tran(netlist, {tEnd: 0.01, steps: 2000}), or put a ".tran 1u 10m" line in the netlist.');
      if (!(steps >= 2)) steps = Math.max(2, Math.round(tEnd / (an ? an.printStep : tEnd / 1000)));
      const s = KMNA.tran(r.circuit, Object.assign({ tEnd, steps, int: (o.method || o.int || r.opts.method === 'be' ? 'be' : 'trap'), tolI: r.opts.tolI, tolV: r.opts.tol, maxIter: r.opts.maxiter, gmin: r.opts.gmin }, { noDC: !!o.uic }));
      const nd = {}; for (let i = 0; i < r.circuit.nodes.length; i++) nd[r.circuit.nodes[i]] = row(s.node[i]);
      const cu = {};
      for (const d of r.circuit.devs) {
        const arr = s.dev[d.name] || [];
        if (d.kind === 'Q') { cu[d.name + '_c'] = row(arr.map(a2 => -A0(a2[0]))); cu[d.name + '_b'] = row(arr.map(a2 => -A0(a2[1]))); cu[d.name + '_e'] = row(arr.map(a2 => -A0(a2[2]))); }
        else if (d.kind === 'M') { cu[d.name + '_d'] = row(arr.map(a2 => -A0(a2[0]))); cu[d.name + '_g'] = row(arr.map(a2 => -A0(a2[1]))); cu[d.name + '_s'] = row(arr.map(a2 => -A0(a2[2]))); }
        else cu[d.name] = row(arr.map(a2 => A0(Array.isArray(a2) ? a2[0] : a2)));
      }
      for (const nm in s.branch) cu['i_' + nm] = row(s.branch[nm]);
      return named({
        time: row(s.t), node: named(nd), current: named(cu),
        converged: s.ok, failed_steps: s.failedSteps, max_iterations: s.maxIter,
        step_seconds: s.h, method: s.int === 'be' ? 'backward-euler' : 'trapezoidal',
        warnings: cellOf(s.warn.slice(0, 10).map(w => String(w))), op_converged: s.op ? !!s.op.converged : true
      });
    },

    /* ---- 4. small-signal AC analysis ------------------------------------- */
    kubara_ac: a => {
      need(a, 1, 'kubara_ac');
      const r = compiled(a[0]), o = opt(a, 1, {});
      let f = o.freqs ? M(o.freqs).d.slice() : null;
      if (!f) { const an = r.analysis && r.analysis.kind === 'ac' ? r.analysis : null; if (!an) err('kubara_ac needs frequencies: pass {freqs: logspace(...)}, or add ".ac dec 10 10 1e6" to the netlist.'); f = freqList(an); }
      const s = KMNA.ac(r.circuit, { freqs: f, tolI: r.opts.tolI, tolV: r.opts.tol, maxIter: r.opts.maxiter, gmin: r.opts.gmin });
      const mag = {}, phg = {}, cx = {};
      for (let i = 0; i < r.circuit.nodes.length; i++) {
        const nm = r.circuit.nodes[i], m = [], p = [];
        for (let k = 0; k < f.length; k++) { m.push(Math.hypot(s.node[i][k], s.nodeIm[i][k])); p.push(Math.atan2(s.nodeIm[i][k], s.node[i][k]) * 180 / Math.PI); }
        mag[nm] = row(m); phg[nm] = row(p); cx[nm] = crow(s.node[i], s.nodeIm[i]);
      }
      return named({
        frequency: row(f), magnitude: named(mag), phase_deg: named(phg), node: named(cx),
        db: named(Object.keys(mag).reduce((acc, k) => { acc[k] = row(mag[k].d.map(x => 20 * Math.log10(Math.max(1e-30, x)))); return acc; }, {})),
        points: f.length, unit: str('volts (magnitude), degrees (phase)', true)
      });
    },

    /* ---- 5. run whatever the netlist asks for ---------------------------- */
    kubara_sim: a => {
      need(a, 1, 'kubara_sim');
      const txt = parseNet(a[0]);
      const r = KNL.validate(KNL.parse(txt), KMNA, KC);
      if (r.errors.length) err('The netlist is invalid:\n - ' + r.errors.map(e => 'line ' + e[0] + ': ' + e[1]).join('\n - '));
      const k = r.analysis ? r.analysis.kind : 'dc';
      if (k === 'tran') return B.kubara_tran([str(txt, true), opt(a, 1, {})]);
      if (k === 'ac') return B.kubara_ac([str(txt, true), opt(a, 1, {})]);
      if (k === 'dc') { const s = B.kubara_dc([str(txt, true)]); return s; }
      return B.kubara_dc([str(txt, true)]);
    },

    /* ---- 6. measured amplifier metrics (from the linearised network) ----- */
    /* mid-band voltage gain v(out)/v(in) at a frequency, complex */
    kubara_gain: a => {
      need(a, 3, 'kubara_gain');
      const r = compiled(a[0]), ni = txt2(a[1]), no = txt2(a[2]), fq = a[3] === undefined ? 1e4 : N(a[3]);
      const s = KMNA.ac(r.circuit, { freqs: [fq], tolI: r.opts.tolI, tolV: r.opts.tol, maxIter: r.opts.maxiter, gmin: r.opts.gmin });
      const gi = r.circuit.nodes.indexOf(ni), go = r.circuit.nodes.indexOf(no);
      if (gi < 0 || go < 0) err('kubara_gain: unknown node' + (gi < 0 ? ' "' + ni + '"' : '') + (go < 0 ? ' "' + no + '"' : '') + '. Known nodes: ' + r.circuit.nodes.join(', '));
      const vr = s.node[go][0], vi = s.nodeIm[go][0], ur = s.node[gi][0], ui = s.nodeIm[gi][0];
      const den = ur * ur + ui * ui;
      if (!(den > 0)) err('kubara_gain: the input node ' + ni + ' has no small-signal excitation at ' + fq + ' Hz.');
      const gr = (vr * ur + vi * ui) / den, gi2 = (vi * ur - vr * ui) / den;
      return named({
        gain: mat(1, 1, [gr], [gi2]), magnitude: Math.hypot(gr, gi2),
        magnitude_db: 20 * Math.log10(Math.max(1e-30, Math.hypot(gr, gi2))),
        phase_deg: Math.atan2(gi2, gr) * 180 / Math.PI, frequency: fq,
        input: str(ni, true), output: str(no, true)
      });
    },
    /* input impedance looking into a node (small-signal, at the DC operating point) */
    kubara_zin: a => {
      need(a, 2, 'kubara_zin');
      return impedance(a, 'in');
    },
    kubara_zout: a => {
      need(a, 2, 'kubara_zout');
      return impedance(a, 'out');
    },

    /* ---- 7. DC sweep of a parameter or source ---------------------------- */
    kubara_sweep: a => {
      need(a, 4, 'kubara_sweep');
      const txt = parseNet(a[0]);
      const name = txt2(a[1]), from = N(a[2]), to = N(a[3]), n = a[4] === undefined ? 20 : Math.max(2, Math.floor(N(a[4])));
      const what = a[5] ? txt2(a[5]) : null;
      const out = { value: [], node: Object.create(null), current: Object.create(null), converged: true };
      let firstSeen = false, names = null;
      for (let k = 0; k < n; k++) {
        const v = n === 1 ? from : from + (to - from) * k / (n - 1);
        const mod = KNL.validate(KNL.parse(setParam(txt, name, v, what)), KMNA, KC);
        if (mod.errors.length) err('kubara_sweep: ' + mod.errors.map(e => e[1]).join(' | '));
        const s = KMNA.dc(mod.circuit, dcOpts(mod, {}));
        if (!s.converged) out.converged = false;
        out.value.push(v);
        if (!firstSeen) { names = mod.circuit.nodes.slice(); for (const nm of names) out.node[nm] = []; for (const d of mod.circuit.devs) out.current[d.name] = []; firstSeen = true; }
        for (const nm of names) out.node[nm].push(s.node[nm] === undefined ? NaN : s.node[nm]);
        for (const d of mod.circuit.devs) out.current[d.name].push(s.dev[d.name] ? A0(s.dev[d.name][0]) : NaN);
      }
      const nn = {}, cc = {};
      for (const k2 in out.node) nn[k2] = row(out.node[k2]);
      for (const k2 in out.current) cc[k2] = row(out.current[k2]);
      return named({ swept: str(name, true), value: row(out.value), node: named(nn), current: named(cc), converged: out.converged });
    },

    /* ---- 9. single-branch helpers used by examples and the UI ------------- */
    kubara_node: (a, n, I) => {
      need(a, 2, 'kubara_node');
      const r = compiled(a[0]);
      const s = KMNA.dc(r.circuit, dcOpts(r, {}));
      const nm = txt2(a[1]);
      if (!(nm in s.node)) err('kubara_node: no node named "' + nm + '". Available: ' + r.circuit.nodes.join(', '));
      return s.node[nm];
    }
  });

  function impedance(a, which) {
    const txt = parseNet(a[0]), port = txt2(a[1]), o = opt(a, 2, {});
    const fq = a[2] !== undefined && !isNaN(Number(a[2])) ? Number(a[2]) : (o.f || 1e4);
    const parsed = KNL.parse(txt);
    const r = KNL.validate(parsed, KMNA, KC);
    if (r.errors.length) err(r.errors.map(e => 'line ' + e[0] + ': ' + e[1]).join(' | '));
    if (!(r.circuit.nodes.indexOf(port) >= 0)) err('kubara_z' + which + ': unknown node "' + port + '". Nodes: ' + r.circuit.nodes.join(', '));
    /* add a 1 A AC test source into the port and remove other AC excitations */
    const saved = parsed.raw;
    const stripped = saved.split('\n').map(l => l.replace(/\bac\b\s*[0-9.]+(\s+[0-9.-]+)?/gi, 'ac 0')).join('\n');
    const withTest = stripped + '\n* Kubara test source\nITEST 0 ' + port + ' ac 1 0\n';
    const t = KNL.validate(KNL.parse(withTest), KMNA, KC);
    const s = KMNA.ac(t.circuit, { freqs: [fq], tolI: t.opts.tolI, tolV: t.opts.tol, maxIter: t.opts.maxiter, gmin: t.opts.gmin });
    const pi = t.circuit.nodes.indexOf(port);
    const vr = s.node[pi][0], vi = s.nodeIm[pi][0];
    /* Z = V / 1A, but subtract any pre-existing response of the real sources */
    const zR = vr;
    return named({
      impedance: mat(1, 1, [zR], [vi]), magnitude: Math.hypot(zR, vi),
      resistance: zR, reactance: vi,
      phase_deg: Math.atan2(vi, zR) * 180 / Math.PI,
      frequency: fq, port: str(port, true),
      note: str('computed as the phasor voltage produced by a 1 A test current at the port', true)
    });
  }

  /* Rewrite one component value in netlist text (used by kubara_sweep). */
  function setParam(text, name, val, which) {
    const parsed = KNL.parse(text);
    const dev = parsed.devices.filter(d => d.name.toLowerCase() === String(name).toLowerCase())[0];
    if (!dev) err('kubara_sweep: no component named "' + name + '" is in the netlist.');
    const need = { R: 2, C: 2, L: 2, V: 2, I: 2, D: 2, Q: 3, M: 4, E: 4, G: 4, S: 4, O: 3, T: 4 }[dev.kind] || 2;
    const slot = 1 + need + (['D', 'Q', 'M', 'O'].indexOf(dev.kind) >= 0 ? 1 : 0);
    const lines = String(text).split('\n');
    let hit = false;
    for (let i = 0; i < lines.length; i++) {
      const tt = lines[i].trim();
      if (!tt || tt[0] === '*' || tt[0] === '%' || tt[0] === '.') continue;
      const words = tt.split(/[\s,]+/).filter(w => w.length);
      if (words[0] && words[0].toLowerCase() === String(name).toLowerCase()) {
        const idx = parseInt(which, 10);
        if (!isNaN(idx)) { if (words[idx] === undefined) err('kubara_sweep: "' + name + '" has no token ' + idx + '.'); words[idx] = String(val); }
        else {
          let at2 = slot;
          while (at2 < words.length && !Number.isFinite(KNL.value(String(words[at2]).trim()))) at2++;
          if (at2 < words.length) words[at2] = String(val); else words.push(String(val));
        }
        lines[i] = words.join(' '); hit = true; break;
      }
    }
    if (!hit) err('kubara_sweep: the line for "' + name + '" could not be found.');
    return lines.join('\n');
  }
})();
