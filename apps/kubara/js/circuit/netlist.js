/* Kubara Lab — KNL: Kubara Netlist Language
 * ------------------------------------------------------------------
 * A small, readable SPICE-flavoured netlist that is compiled into the device
 * list consumed by js/circuit/mna.js. Node names are arbitrary identifiers, so a
 * schematic and a netlist describe the same circuit without renumbering.
 *
 *   * comment (also # and //)
 *   .model NAME npn  bf=150 is=1e-15 va=100 cje=2p tf=0.2n
 *   .model NAME pnp  ...
 *   .model NAME nmos kp=250u vt=0.7 lambda=0.05 cgs=1p w=10 l=1
 *   .model NAME pmos ...
 *   .model NAME diode is=1e-14 n=1 rs=5 cjo=2p
 *   .model NAME opamp avol=1e5 gbw=1e6 ro=50 ri=1e9 pos=5 neg=0 vsat=0.15
 *   V1  n+ n-  dc 5 [ac 1 90] | pulse(...) | sine(...) | exp(...) | pwl(...)
 *   I1  n+ n-  dc 2m [ac 1 0]
 *   R1  n+ n-  1k
 *   C1  n+ n-  10u [ic=0]
 *   L1  n+ n-  1m [il=0]
 *   K1  a1 b1 a2 b2  0.98                (coupling coefficient of L1/L2)
 *   T1  p1 q1 p2 q2  l1=1m l2=10m k=0.99 (coupled inductors / transformer)
 *   D1  a k  DMOD
 *   Q1  c b e QNPN
 *   M1  d g s b NM
 *   S1  p q c1 c2  vth=2 on=1e-2 off=1e-9 soft=0.05
 *   E1  p q c1 c2  10            VCVS
 *   G1  p q c1 c2  1m            VCCS
 *   O1  out +in -in OPAMP
 *   .options  gmin=1e-15 tol=1e-12 maxiter=200 method=trap
 *   .ic  v(n1)=1.5  i(L1)=0
 *   .tran tstep tstop | .ac dec 10 10 1e6 | .dc name start stop step
 *
 * Numbers accept engineering suffixes: 1k=1e3 2.2meg=2.2e6 10u=1e-5 47p=4.7e-11
 * 1n, 1f, 1t, 1g, milli=m, micro=u or µ, and % /100.
 */
const KNL = (function () {
  'use strict';
  const SUFFIX = {
    '': 1, a: 1, f: 1e-15, p: 1e-12, n: 1e-9, u: 1e-6, 'µ': 1e-6, 'μ': 1e-6, m: 1e-3,
    k: 1e3, km: 1e3, meg: 1e6, mep: 1e6, g: 1e9, t: 1e12
  };
  function value(tok) {
    let s = String(tok).trim().toLowerCase();
    if (s === '') return NaN;
    let mult = 1;
    const m = s.match(/^([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)(.*)$/);
    if (!m) return NaN;
    let num = parseFloat(m[1]);
    let rest = m[2].replace(/\s+/g, '');
    if (rest === '%') { mult = 0.01; rest = ''; }
    else if (rest === '°' || rest === 'deg') { mult = 1; rest = 'deg'; }
    else if (rest.length) { if (SUFFIX[rest] === undefined) return NaN; mult = SUFFIX[rest]; }
    return num * mult;
  }

  const KINDS = { r: 'R', c: 'C', l: 'L', v: 'V', i: 'I', d: 'D', q: 'Q', m: 'M', e: 'E', g: 'G', s: 'S', o: 'O', t: 'T', k: 'K' };
  const MPARAM = {
    npn: { is: 1e-15, bf: 100, br: 1, nc: 1, ne: 1, va: Infinity, rb: 0, re: 0, rc: 0, cje: 0, cjc: 0, tf: 0, tr: 0, vbi: 0.75, mj: 0.5, fc: 0.5, pnp: false },
    pnp: { is: 1e-15, bf: 100, br: 1, nc: 1, ne: 1, va: Infinity, rb: 0, re: 0, rc: 0, cje: 0, cjc: 0, tf: 0, tr: 0, vbi: 0.75, mj: 0.5, fc: 0.5, pnp: true },
    nmos: { kp: 2e-4, vt0: 1, lambda: 0, gamma: 0, phi: 0.7, is: 0, n: 1.5, cgs: 0, cgd: 0, cbd: 0, cbs: 0, w: 1, l: 1, mult: 1, rds: Infinity, pch: false },
    pmos: { kp: 2e-4, vt0: -1, lambda: 0, gamma: 0, phi: 0.7, is: 0, n: 1.5, cgs: 0, cgd: 0, cbd: 0, cbs: 0, w: 1, l: 1, mult: 1, rds: Infinity, pch: true },
    diode: { is: 1e-14, n: 1, rs: 0, cjo: 0, vbi: 0.75, mj: 0.5, fc: 0.5 },
    opamp: { avol: 1e6, gbw: 0, ro: 100, ri: 1e9, pos: undefined, neg: undefined, vsat: 0.2 }
  };
  /* Parameter names accepted inline on an instance, per device kind. */
  const INLINE = {
    R: ['ohm', 'len', 'w', 'tc1', 'tc2'], C: ['cap', 'ic', 'leak', '-series-r'],
    L: ['ind', 'il', 'dcr'], D: ['is', 'n', 'rs', 'cjo', 'vbi', 'mj', 'fc', 'tt'],
    Q: ['is', 'bf', 'br', 'nc', 'ne', 'va', 'rb', 're', 'rc', 'cje', 'cjc', 'tf', 'tr', 'vbi', 'mj', 'fc', 'area'],
    M: ['kp', 'vt0', 'vto', 'lambda', 'gamma', 'phi', 'is', 'n', 'cgs', 'cgd', 'cbd', 'cbs', 'w', 'l', 'mult', 'rds', 'igl'],
    V: ['value', 'dc', 'ac', 'type', 'delay', 'init', 'lo', 'hi', 'tw', 'per', 'f', 'amp', 'offset', 'phase', 'v1', 'v2', 't1', 't2', 'a1', 'a2', 'dcv'],
    I: ['value', 'dc', 'ac', 'type', 'delay', 'init', 'lo', 'hi', 'tw', 'per', 'f', 'amp', 'offset', 'phase', 'v1', 'v2', 't1', 't2', 'a1', 'a2', 'dcv'],
    S: ['vth', 'on', 'off', 'soft'], E: ['gain'], G: ['gm'], T: ['l1', 'l2', 'k', 'rp', 'il1', 'il2'],
    O: ['avol', 'gbw', 'pole', 'ro', 'ri', 'pos', 'neg', 'vsat']
  };

  function parse(text) {
    const lines = String(text).replace(/\r/g, '').split('\n');
    const models = Object.create(null);
    const jobs = [];
    const errors = [];
    let opts = { gmin: 1e-15, tol: 1e-12, tolI: 1e-12, maxiter: 200, method: 'trap', tnom: 300 };
    const ic = Object.create(null);
    let analysis = null, sweep = null, printed = [];
    let cont = '';
    for (let ln = 0; ln < lines.length; ln++) {
      let raw = lines[ln];
      if (/^\s*\+/.test(raw) && jobs.length) { jobs[jobs.length - 1].raw += ' ' + raw.replace(/^\s*\+/, ''); continue; }
      raw = raw.replace(/\s*(?:\*|#|\/\/).*$/, '');
      if (!raw.trim()) continue;
      const t = raw.trim().split(/[\s,]+/);
      const head = t[0].toLowerCase();
      if (head === '.model') {
        if (t.length < 3) { errors.push([ln + 1, '.model needs a name and a type.']); continue; }
        const nm = t[1], ty = t[2].toLowerCase();
        if (!MPARAM[ty]) { errors.push([ln + 1, 'Unknown model type "' + ty + '". Use: ' + Object.keys(MPARAM).join(', ') + '.']); continue; }
        const m = Object.assign({ type: ty }, MPARAM[ty]);
        for (let i = 3; i < t.length; i++) {
          const q = t[i].split('=');
          if (q.length !== 2) { errors.push([ln + 1, 'Model parameter "' + t[i] + '" must be name=value.']); continue; }
          const v = numval(q[1]);
          if (v === null) { errors.push([ln + 1, 'Model parameter ' + q[0] + ' needs a number, got "' + q[1] + '".']); continue; }
          if (m[q[0]] === undefined && !(q[0] in m)) { errors.push([ln + 1, 'Model parameter ' + q[0] + ' is not defined for a ' + ty + ' model.']); continue; }
          m[q[0]] = v;
        }
        models[nm] = m;
        continue;
      }
      if (head === '.options' || head === '.opt') {
        for (let i = 1; i < t.length; i++) {
          const q = t[i].split('='); const v = numval(q[1]);
          const k = q[0].toLowerCase();
          if (k === 'method' || q[0] === 'int') { opts.method = q[1]; continue; }
          if (k === 'type') { continue; }
          if (v === null) { errors.push([ln + 1, 'Option ' + q[0] + ' needs a number.']); continue; }
          if (k === 'tol' || k === 'tolv') opts.tol = v;
          else if (k === 'tori' || k === 'toli') opts.tolI = v;
          else if (k === 'maxiter' || k === 'iter') opts.maxiter = Math.round(v);
          else if (k === 'gmin') opts.gmin = v;
          else if (k === 'tnom') opts.tnom = v;
          else errors.push([ln + 1, 'Unknown option "' + q[0] + '".']);
        }
        continue;
      }
      if (head === '.ic') {
        for (let i = 1; i < t.length; i++) {
          const mm = t[i].match(/^[vViI]\(([^)]+)\)[=](.+)$/);
          if (!mm) { errors.push([ln + 1, '.ic entries look like v(n1)=5 or i(L1)=0.']); continue; }
          const v = numval(mm[2]); if (v === null) { errors.push([ln + 1, '.ic value is not a number.']); continue; }
          ic[(mm[1].charAt(0) === 'v' ? 'v:' : 'i:') + mm[1]] = v;
        }
        continue;
      }
      if (head === '.tran') {
        const a = [numval(t[1]), numval(t[2]), numval(t[3]), numval(t[4])];
        if (!(a[0] > 0) || !(a[1] > a[0 ] )) { errors.push([ln + 1, '.tran needs <print-step> <tstop> with tstop > 0.']); continue; }
        analysis = { kind: 'tran', printStep: a[0], tStop: a[1], tStart: a[2] === null || a[2] === NaN ? 0 : a[2], uic: /uic/i.test(raw) };
        continue;
      }
      if (head === '.ac') {
        const ty = (t[1] || '').toLowerCase();
        const n = numval(t[2]), f1 = numval(t[3]), f2 = numval(t[4]);
        if (!/^(dec|oct|list)$/.test(ty) || n === null || f1 === null) { errors.push([ln + 1, '.ac needs dec|oct|list, points, start frequency and stop frequency.']); continue; }
        if (ty !== 'list' && !(f2 > 0 && f1 > 0 && f2 >= f1)) { errors.push([ln + 1, '.ac requires positive frequencies with stop >= start.']); continue; }
        analysis = { kind: 'ac', scale: ty, n: Math.round(n), f1, f2, list: ty === 'list' ? t.slice(2).map(numval).filter(v => v !== null) : null };
        continue;
      }
      if (head === '.dc') {
        const v = t[1], a = numval(t[2]), b = numval(t[3]), c = numval(t[4]);
        if (!v || a === null || b === null) { errors.push([ln + 1, '.dc needs <name> <start> <stop> [step].']); continue; }
        sweep = { name: v, start: a, stop: b, step: c === null ? 0 : c };
        continue;
      }
      if (head === '.print' || head === '.prob' || head === '.save') { printed = printed.concat(t.slice(1)); continue; }
      if (head[0] === '.') { errors.push([ln + 1, 'Unknown directive "' + t[0] + '".']); continue; }
      jobs.push({ ln: ln + 1, raw: raw.trim(), t: t });
    }
    /* Compile component lines into devices. */
    const devices = [];
    for (const j of jobs) {
      const t = j.t, name = t[0];
      const letter = t[0].charAt(0).toLowerCase();
      const kind = KINDS[letter];
      if (!kind) { errors.push([j.ln, 'Component name "' + name + '" must start with R, C, L, V, I, D, Q, M, E, G, S, O, T or K. A 555, op-amp or logic gate cannot be simulated here: use Kubara Circuits.']); continue; }
      if (kind === 'K') {
        if (t.length < 5) { errors.push([j.ln, 'K (coupling) needs two inductor names and a coefficient.']); continue; }
        devices.push({ ln: j.ln, name, kind: 'K', terms: [], model: null, p: { l1: t[1], l2: t[2], k: numval(t[3]) === null ? 1 : numval(t[3]), kname: t[3] }, params: {} });
        continue;
      }
      const need = { R: 2, C: 2, L: 2, V: 2, I: 2, D: 2, Q: 3, M: 4, E: 4, G: 4, S: 4, O: 3, T: 4 }[kind];
      if (t.length < need + 1) { errors.push([j.ln, name + ': a ' + kindName(kind) + ' needs ' + need + ' node terminals.']); continue; }
      let terms = t.slice(1, need + 1);
      if (kind === 'M' && terms.length === 3) terms = [terms[0], terms[1], terms[2], terms[2]];  // 3-terminal part: bulk tied to source
      for (const nm of terms) if (!/^[A-Za-z_][A-Za-z0-9_]*$|^\d+$/.test(nm)) { errors.push([j.ln, name + ': node name "' + nm + '" must be a name or a number.']); }
      let model = null, pos = need + 1;
      if (kind === 'D' || kind === 'Q' || kind === 'M' || kind === 'O') {
        /* a token containing '=' is an inline parameter, not a model name */
        if (t[pos] && /=/.test(t[pos])) model = null;
        else { model = t[pos]; pos++; }
        if (!model && (kind === 'Q' || kind === 'M' || kind === 'D' || kind === 'O') && !INLINE[kind]) { errors.push([j.ln, name + ' needs a model name.']); continue; }
        if (model && !models[model]) { errors.push([j.ln, name + ': model "' + model + '" was never declared with .model.']); continue; }
      }
      const params = Object.create(null);
      let mainValue = null;
      const rest = t.slice(pos);
      if (rest.length && !/=/.test(rest[0]) && !/^(dc|ac|pulse|sine|exp|pwl)$/i.test(rest[0])) {
        mainValue = numval(rest[0]);
        if (mainValue === null) { errors.push([j.ln, name + ': value "' + rest[0] + '" is not a number.']); mainValue = null; }
        else rest.shift();
      }
      for (let i = 0; i < rest.length; i++) {
        const tok = rest[i];
        if (/^(dc|ac|step|pulse|sine|sin|exp|pwl)$/i.test(tok)) {
          const ty = tok.toLowerCase() === 'sin' ? 'sine' : tok.toLowerCase();
          if (ty === 'dc' || ty === 'ac') delete params.type; else params.type = ty;
          const args = [];
          while (i + 1 < rest.length && !/=/i.test(rest[i + 1]) && !/^(dc|ac|step|pulse|sine|sin|exp|pwl)$/i.test(rest[i + 1])) { const v = numval(rest[++i]); args.push(v === null ? rest[i] : v); }
          if (ty === 'dc') { params.dcv = args[0]; params.value = args[0]; delete params.type; }
          else if (ty === 'ac') { params.ac = args.length > 1 ? [args[0], args[1]] : args[0]; delete params.type; }
          else if (ty === 'step') Object.assign(params, { value: args[0], init: args.length > 1 ? args[1] : 0, delay: args[2] === undefined ? 0 : args[2], dcv: args.length > 1 ? args[1] : 0 });
          else if (ty === 'pulse') Object.assign(params, { value: args[1], lo: args[0], hi: args[1], tw: args[2], per: args[3], delay: args[4] });
          else if (ty === 'sine') Object.assign(params, { offset: args[0], amp: args[1], f: args[2], phase: args[3] === undefined ? 0 : args[3], value: args[1] });
          else if (ty === 'exp') Object.assign(params, { v1: args[0], v2: args[1], t1: args[2], t2: args[3], a1: args[4], a2: args[5], value: args[1] });
          else if (ty === 'pwl') { params.pwl = []; for (let q = 0; q + 1 < args.length; q += 2) params.pwl.push([args[q], args[q + 1]]); }
          continue;
        }
        const q = tok.split('=');
        if (q.length !== 2) { errors.push([j.ln, name + ': "' + tok + '" should be name=value.']); continue; }
        const v = numval(q[1]);
        if (v === null) { errors.push([j.ln, name + ': parameter ' + q[0] + ' needs a number, got "' + q[1] + '".']); continue; }
        params[q[0].toLowerCase()] = v;
      }
      if (mainValue === null && params.value !== null && params.value !== undefined) {
        if (kind === 'R') { mainValue = params.value; params.ohm = params.value; }
        else if (kind === 'C') { mainValue = params.value; params.cap = params.value; }
        else if (kind === 'L') { mainValue = params.value; params.ind = params.value; }
        else if (kind === 'E') { mainValue = params.value; params.gain = params.value; }
        else if (kind === 'G') { mainValue = params.value; params.gm = params.value; }
      }
      if (mainValue !== null) {
        if (kind === 'R') params.ohm = mainValue;
        else if (kind === 'C') params.cap = mainValue;
        else if (kind === 'L') params.ind = mainValue;
        else if (kind === 'E') params.gain = mainValue;
        else if (kind === 'G') params.gm = mainValue;
        else if (kind === 'T') params.k = mainValue;
        else if (kind === 'V' || kind === 'I') { params.value = mainValue; if (params.dcv === undefined) params.dcv = mainValue; }
        else if (kind === 'S') params.vth = mainValue;
      }
      devices.push({ ln: j.ln, name, kind, terms, model: model || null, p: params, params });
    }
    return { models, devices, errors, opts, ic, analysis, sweep, printed, raw: text };
  }
  function numval(tok) {
    if (tok === undefined) return null;
    const s = String(tok).trim();
    if (!s) return null;
    const v = value(s);
    return Number.isFinite(v) ? v : null;
  }
  const kindName = k => ({ R: 'resistor', C: 'capacitor', L: 'inductor', V: 'voltage source', I: 'current source', D: 'diode', Q: 'bipolar transistor', M: 'mosfet', E: 'voltage-controlled voltage source', G: 'voltage-controlled current source', S: 'switch', O: 'operational amplifier', T: 'coupled inductors', K: 'mutual coupling' }[k] || k);

  /* Expand a parsed netlist into a KMNA circuit: models + inline parameters are
   * merged into device parameters and validated. */
  function validate(parsed, KM, KC) {
    const c = KM.circuit();
    const seen = Object.create(null);
    const errs = (parsed.errors || []).slice();
    const pnpOf = m => m.type === 'pnp';
    for (const d of parsed.devices) {
      if (seen[d.name]) errs.push([d.ln, 'Duplicate component name "' + d.name + '".']);
      seen[d.name] = 1;
      let p = Object.assign({}, d.p);
      if (d.model && parsed.models[d.model]) {
        const m = parsed.models[d.model];
        if (d.kind === 'Q' && m.type !== 'npn' && m.type !== 'pnp') errs.push([d.ln, d.name + ': model "' + d.model + '" is a ' + m.type + ', but a Q device needs npn or pnp.']);
        if (d.kind === 'M' && m.type !== 'nmos' && m.type !== 'pmos') errs.push([d.ln, d.name + ': model "' + d.model + '" is a ' + m.type + ', but an M device needs nmos or pmos.']);
        if (d.kind === 'D' && m.type !== 'diode') errs.push([d.ln, d.name + ': model "' + d.model + '" must be a diode model.']);
        if (d.kind === 'O' && m.type !== 'opamp') errs.push([d.ln, d.name + ': model "' + d.model + '" must be an opamp model.']);
        p = Object.assign({}, m, p);
        if (d.kind === 'Q') p.vt = KC.T_NOM;
        if (d.kind === 'M') { p.vt = KC.T_NOM; if (p.vto !== undefined) { p.vt0 = p.vto; delete p.vto; } }
  
        if (d.kind === 'D') p.vt = KC.T_NOM;
        if (d.kind === 'O') { if (p.gbw) p.pole = p.gbw / Math.E; else if (!p.pole) p.pole = 0; }
        delete p.type;
      }
      if (d.kind === 'D' && p.vt === undefined) p.vt = KC.T_NOM;
      if (d.kind === 'Q' && p.vt === undefined) p.vt = KC.T_NOM;
      if (d.kind === 'M' && p.vt === undefined) p.vt = KC.T_NOM;
      if (d.kind === 'M') { if (p.vto !== undefined) { p.vt0 = p.vto; delete p.vto; } if (p.vt0 === undefined) p.vt0 = 1; }
      if (d.kind === 'Q') { if (p.bf === undefined) p.bf = 100; if (p.br === undefined) p.br = 1; if (p.nc === undefined) p.nc = 1; if (p.ne === undefined) p.ne = 1; if (p.vbi === undefined) p.vbi = 0.75; if (p.mj === undefined) p.mj = 0.5; if (p.fc === undefined) p.fc = 0.5; if (p.is === undefined) p.is = 1e-15; p.va = p.va === undefined ? Infinity : p.va; }
      if (d.kind === 'D') { if (p.is === undefined) p.is = 1e-14; if (p.n === undefined) p.n = 1; p.rs = p.rs || 0; p.cjo = p.cjo || 0; if (p.vbi === undefined) p.vbi = 0.75; if (p.mj === undefined) p.mj = 0.5; if (p.fc === undefined) p.fc = 0.5; }
      if (d.kind === 'M') { p.lambda = p.lambda || 0; p.gamma = p.gamma || 0; if (p.phi === undefined) p.phi = 0.7; if (p.w === undefined) p.w = 1; if (p.l === undefined) p.l = 1; if (p.mult === undefined) p.mult = 1; if (p.kp === undefined) p.kp = 2e-4; }
      const req = { R: 'ohm', C: 'cap', L: 'ind', T: null, E: 'gain', G: 'gm' }[d.kind];
      if (req && p[req] === undefined) errs.push([d.ln, d.name + ': no ' + req + ' was given.']);
      if (req && Number.isFinite(p[req]) && (d.kind === 'R' && p.ohm <= 0 || d.kind === 'C' && p.cap <= 0 || d.kind === 'L' && p.ind <= 0 || d.kind === 'T' && p.ind <= 0)) errs.push([d.ln, d.name + ': ' + req + ' must be positive (got ' + p[req] + ').']);
      if (d.kind === 'Q') {
        if (!(p.bf > 0)) errs.push([d.ln, d.name + ': bf (forward beta) must be positive.']); p.bf = 100;
        if (!(p.is > 0)) errs.push([d.ln, d.name + ': saturation current is must be positive.']); p.is = 1e-15;
        if (p.va !== undefined && p.va !== Infinity && Math.abs(p.va) < 1e-6) { errs.push([d.ln, d.name + ': the Early voltage va must not be ~0.']); p.va = Infinity; }
      }
      if (d.kind === 'M') {
        if (!(p.kp > 0)) errs.push([d.ln, d.name + ': kp (transconductance parameter) must be positive, got ' + p.kp + '.']);
        if (!(p.w > 0 && p.l > 0)) errs.push([d.ln, d.name + ': the channel width w and length l must both be positive.']);
      }
      if (d.kind === 'S' && p.vth === undefined) errs.push([d.ln, d.name + ': a switch needs a threshold, e.g. vth=2.']);
      if (d.kind === 'V' || d.kind === 'I') {
        if (p.type && !/^(dc|step|pulse|sine|exp|pwl)$/.test(p.type)) errs.push([d.ln, d.name + ': unknown source type "' + p.type + '".']);
        if (p.type === 'ac') delete p.type;
        if (p.type === 'step' && p.init === undefined) p.init = 0;
      }
      const dd = KM.add(c, { kind: d.kind, name: d.name, nodes: d.terms.slice(), p });
      dd.nodes.forEach(n => KM.node(c, n));
    }
    /* Coupling coefficients (K lines) turn two inductors into a transformer. */
    for (const d of parsed.devices) {
      if (d.kind !== 'K') continue;
      const a = c.devs.find(x => x.name === d.p.l1), b = c.devs.find(x => x.name === d.p.l2);
      if (!a || !b || a.kind !== 'L' || b.kind !== 'L') { errs.push([d.ln, 'K line "' + d.name + '" must name two existing inductors.']); continue; }
      if (!(Math.abs(d.p.k) <= 1)) { errs.push([d.ln, 'Coupling coefficient must be between -1 and 1.']); continue; }
      c.devs.splice(c.devs.indexOf(a), 1); c.devs.splice(c.devs.indexOf(b), 1);
      KM.add(c, { kind: 'T', name: d.name || ('K' + d.p.l1 + d.p.l2), nodes: a.nodes.concat(b.nodes), p: { l1: a.p.ind, l2: b.p.ind, k: d.p.k } });
    }
    /* Unused/duplicate checks and floating node warnings. */
    const deg = Object.create(null);
    for (const d of c.devs) for (const n of d.nodes) if (n && !KM.GROUND.has(n)) deg[n] = (deg[n] || 0) + 1;
    for (const n in deg) if (deg[n] < 2) errs.push([0, 'Node "' + n + '" has only one connection, so no current can flow through it.']);
    if (!c.devs.length) errs.push([0, 'The netlist has no components.']);
    return { circuit: c, errors: errs, opts: parsed.opts, ic: parsed.ic, analysis: parsed.analysis, sweep: parsed.sweep, printed: parsed.printed, models: parsed.models };
  }

  return { parse, validate, value, numval, KINDS, MPARAM, SUFFIX, kindName };
})();
if (typeof module !== 'undefined') module.exports = KNL;
