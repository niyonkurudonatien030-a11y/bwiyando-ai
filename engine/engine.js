/* The bridge between the chat and the owner's two engineering engines.
   Python sends one JSON request on standard input and reads one JSON answer.
     { "tool": "calculate", "operation": "integral", ... }   uses apps/calculator
     { "tool": "circuit", "netlist": "..." }                 uses apps/calculator and apps/circuit
   The mathematics itself lives in those apps, so the chat and the screens always agree. */
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path');
const APPS = path.join(__dirname, '..', 'apps');
const read = f => fs.readFileSync(path.join(APPS, f), 'utf8');
vm.runInThisContext(['cas.js', 'numeric.js', 'circuit.js', 'formulas.js'].map(f => read('calculator/' + f)).join('\n') +
  `;globalThis.T={parse,simp,str,evalN,cstr,num,solveEq,solveSys,algebra,calcDiff,calcInt,calcLim,calcTaylor,laplace,ilaplace,fourier,
   solveODE,solvePDE,matrixTool,distTool,statTool,DIST,FORMS,solveFormula,boolTool,toBase,outBase,runProg,
   parseNet,eng,Circuit,runDC,runTran,runAC,runPhasor,runSweep,runThev};`, { filename: 'calculator' });

/* ---------- MathML -> LaTeX ---------- */
const ENT = { '&lt;': '<', '&gt;': '>', '&amp;': '&', '&nbsp;': ' ', '&quot;': '"' };
const plain = s => String(s).replace(/&(?:lt|gt|amp|nbsp|quot);/g, m => ENT[m]).replace(/&#x2061;/g, '').replace(/&#(\d+);/g, (_, n) => String.fromCharCode(n)).replace(/&#x([0-9a-f]+);/gi, (_, n) => String.fromCharCode(parseInt(n, 16)));
const SYM = { '−': '-', '×': '\\times ', '·': '\\cdot ', '∫': '\\int ', '∑': '\\sum ', '∏': '\\prod ', '±': '\\pm ', '→': '\\to ', '∞': '\\infty ', '≈': '\\approx ', '≤': '\\le ', '≥': '\\ge ', '≠': '\\ne ',
  '∂': '\\partial ', '√': '\\surd ', '∠': '\\angle ', '⇒': '\\Rightarrow ', '⊕': '\\oplus ', 'Δ': '\\Delta ', 'π': '\\pi ', 'α': '\\alpha ', 'β': '\\beta ', 'γ': '\\gamma ', 'δ': '\\delta ', 'ε': '\\varepsilon ', 'η': '\\eta ',
  'θ': '\\theta ', 'λ': '\\lambda ', 'μ': '\\mu ', 'µ': '\\mu ', 'ν': '\\nu ', 'ρ': '\\rho ', 'σ': '\\sigma ', 'τ': '\\tau ', 'φ': '\\varphi ', 'χ': '\\chi ', 'ω': '\\omega ', 'Ω': '\\Omega ', '¯': '\\bar ', '′': "'", '″': "''", '⋯': '\\cdots ', '…': '\\ldots ', '\u00a0': '\\,', '{': '\\{', '}': '\\}', '%': '\\%' };
const sym = s => s.replace(/[^\x20-\x7e]|[{}%]/g, c => SYM[c] ?? c);
const FUN = /^(sin|cos|tan|sec|csc|cot|sinh|cosh|tanh|coth|ln|log|exp|lim|det|max|min|gcd)$/;
function tree(src) {
  const root = { n: 'mrow', k: [] }, stack = [root];
  for (const m of src.matchAll(/<(\/?)([a-z]+)([^>]*?)(\/?)>|([^<]+)/g)) {
    const top = stack[stack.length - 1];
    if (m[5] !== undefined) top.k.push(m[5]);
    else if (m[1]) { if (stack.length > 1) stack.pop(); }
    else { const e = { n: m[2], k: [] }; top.k.push(e); if (!m[4] && m[2] !== 'br') stack.push(e); }
  }
  return root;
}
function tex(e) {
  if (typeof e === 'string') return sym(plain(e));
  const kids = e.k.filter(k => typeof k !== 'string' || k.trim()), t = kids.map(tex), all = t.join('');
  switch (e.n) {
    case 'mi': return FUN.test(all) ? '\\' + all + ' ' : /^[A-Za-z]{2,}$/.test(all) && !/^d[a-zA-Z]$/.test(all) ? `\\mathrm{${all}}` : all.replace(/_(\w+)/, '_{$1}');
    case 'mtext': return `\\text{${plain(e.k.join('')).replace(/[\\{}$%#_^]/g, c => c === '\\' ? '' : '\\' + c)}}`;
    case 'mspace': return '\\,';
    case 'mfrac': return `\\frac{${t[0]}}{${t[1]}}`;
    case 'msup': return `{${t[0]}}^{${t[1]}}`;
    case 'msub': return `{${t[0]}}_{${t[1]}}`;
    case 'msubsup': return `{${t[0]}}_{${t[1]}}^{${t[2]}}`;
    case 'munder': return `${/^\\lim/.test(t[0]) ? t[0] : `{${t[0]}}`}_{${t[1]}}`;
    case 'munderover': return `${t[0]}_{${t[1]}}^{${t[2]}}`;
    case 'mover': return `\\overline{${t[0]}}`;
    case 'msqrt': return `\\sqrt{${all}}`;
    case 'mroot': return `\\sqrt[${t[1]}]{${t[0]}}`;
    case 'mtable': return `\\begin{matrix}${t.join('\\\\')}\\end{matrix}`;
    case 'mtr': return t.join('&');
    default: return all;
  }
}
/* Text that mixes words and <math> pieces -> Markdown with $...$ */
const md = s => {
  s = String(s ?? '').replace(/<\/math>\s*<math>/g, '').replace(/<br\s*\/?>/g, '\n').replace(/<\/?(small|b|i|sub|sup|span)[^>]*>/g, '');
  return s.replace(/<math[^>]*>([\s\S]*?)<\/math>/g, (_, m) => `$${tex(tree(m)).trim()}$`).replace(/<[^>]+>/g, '').split(/(\$[^$]*\$)/).map((p, i) => i % 2 ? p : plain(p)).join('').trim();
};

/* ---------- charts ---------- */
const COL = ['#1f5fbf', '#c8321f', '#12783f', '#e8751a', '#a87b00'];
function chart(p) {
  const S = (p.s || []).filter(q => q.p && q.p.length > 1).slice(0, 5); if (!S.length) return null;
  const W = 760, H = 400, L = 74, R = 18, Tp = 44, B = 52; let x0 = 1 / 0, x1 = -1 / 0, y0 = 1 / 0, y1 = -1 / 0;
  for (const s of S) for (const [x, y] of s.p) if (isFinite(x) && isFinite(y)) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  if (!(x1 > x0) || !isFinite(y0)) return null; if (y1 - y0 < 1e-12) { y0 -= 1; y1 += 1; } const pad = (y1 - y0) * .06; y0 -= pad; y1 += pad;
  const lg = !!p.log && x0 > 0, X = x => L + (lg ? Math.log(x / x0) / Math.log(x1 / x0) : (x - x0) / (x1 - x0)) * (W - L - R), Y = y => H - B - (y - y0) / (y1 - y0) * (H - Tp - B);
  const ticks = (a, b, n) => { const r = (b - a) / n, e = 10 ** Math.floor(Math.log10(r)), m = r / e, st = (m > 5 ? 10 : m > 2 ? 5 : m > 1 ? 2 : 1) * e, o = []; for (let v = Math.ceil(a / st) * st; v <= b + st * 1e-9; v += st) o.push(Math.abs(v) < st * 1e-9 ? 0 : v); return o; };
  const f = v => { const a = Math.abs(v); if (!a) return '0'; if (a >= 1e4 || a < 1e-2) { const e = Math.floor(Math.log10(a) / 3) * 3, u = { '-15': 'f', '-12': 'p', '-9': 'n', '-6': 'µ', '-3': 'm', 0: '', 3: 'k', 6: 'M', 9: 'G' }[e]; if (u !== undefined) return +(v / 10 ** e).toPrecision(3) + u; } return String(+v.toPrecision(3)); };
  const h = s => plain(String(s).replace(/<[^>]+>/g, '')).replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const tx = lg ? Array.from({ length: 12 }, (_, i) => 10 ** (Math.ceil(Math.log10(x0) - 1e-9) + i)).filter(v => v <= x1 * 1.001) : ticks(x0, x1, 6);
  let o = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" font-family="Segoe UI,Roboto,sans-serif" font-size="13"><rect width="${W}" height="${H}" fill="#fff"/><text x="${L}" y="24" font-size="16" font-weight="600" fill="#17251e">${h(p.title || '')}</text>`;
  for (const v of tx) o += `<path d="M${X(v).toFixed(1)} ${Tp}V${H - B}" stroke="#dbe3de"/><text x="${X(v).toFixed(1)}" y="${H - B + 19}" text-anchor="middle" fill="#5a6b62">${f(v)}</text>`;
  for (const v of ticks(y0, y1, 6)) o += `<path d="M${L} ${Y(v).toFixed(1)}H${W - R}" stroke="#dbe3de"/><text x="${L - 8}" y="${(Y(v) + 4).toFixed(1)}" text-anchor="end" fill="#5a6b62">${f(v)}</text>`;
  o += `<text x="${(W + L - R) / 2}" y="${H - 10}" text-anchor="middle" fill="#5a6b62">${h((p.x || '') + (p.u ? ` (${p.u})` : ''))}</text>`;
  let lx = W - R; if (S.length > 1 || S[0].n) for (let i = S.length - 1; i >= 0; i--) { const n = h(S[i].n || 'curve ' + (i + 1)); o += `<text x="${lx}" y="24" text-anchor="end" font-weight="600" fill="${COL[i]}">${n}</text>`; lx -= n.length * 8 + 16; }
  S.forEach((s, i) => { const k = Math.max(1, Math.floor(s.p.length / 900)); let d = '', pen = 'M'; s.p.forEach(([x, y], j) => { if (j % k && j !== s.p.length - 1) return; if (!isFinite(y)) { pen = 'M'; return; } d += pen + X(x).toFixed(1) + ' ' + Y(Math.max(y0, Math.min(y1, y))).toFixed(1); pen = 'L'; }); o += `<path d="${d}" fill="none" stroke="${COL[i]}" stroke-width="2.2" stroke-linejoin="round"/>`; });
  return o + '</svg>';
}

const tidy = (o, keep) => ({
  given: (o.given || []).map(md), find: md(o.find), steps: (o.steps || []).map(s => Array.isArray(s) ? s.map(md) : [md(s)]), answer: (o.answer || []).map(md),
  check: (o.check || []).map(c => `${md(c[0])}: ${c[1] === false ? 'FAILED' : c[1] === true ? 'yes' : 'not tested'}`),
  table: o.table ? { head: o.table.h.map(md), rows: o.table.r.slice(0, 40).map(r => r.map(md)) } : undefined, note: [o.note, o.tnote].filter(Boolean).map(md).join(' ') || undefined,
  charts: keep ? (o.plots || []).map(chart).filter(Boolean).slice(0, 2) : []
});

/* ---------- calculator ---------- */
const need = (q, ...ks) => { for (const k of ks) if (q[k] === undefined || q[k] === '') throw Error(`"${k}" is missing`); };
const listOf = v => Array.isArray(v) ? v.map(r => Array.isArray(r) ? r.join(' ') : r).join(v.some(Array.isArray) ? '\n' : ' ') : String(v ?? '');
const OPS = {
  evaluate(q) { need(q, 'expression'); const e = T.parse(q.expression), v = T.evalN(e); let exact = ''; try { exact = T.str(T.simp(e)); } catch { /* numbers only */ } const n = typeof v === 'object' ? (v.re !== undefined ? T.cstr(v, 12) : JSON.stringify(v)) : T.num(v, 12); return { given: [q.expression], find: 'The value', steps: [], answer: [exact && exact !== n ? `exact: ${exact}` : '', `value: ${n}`].filter(Boolean), check: [] }; },
  solve(q) { need(q, 'expression'); return T.solveEq(q.expression, q.variable || '', [+(q.lower ?? -50), +(q.upper ?? 50)]); },
  system(q) { need(q, 'expression'); return T.solveSys(q.expression.replace(/;/g, '\n')); },
  derivative(q) { need(q, 'expression'); return T.calcDiff(q.expression, q.variable || 'x', Math.max(1, Math.min(8, +(q.order || 1)))); },
  integral(q) { need(q, 'expression'); const a = q.lower ?? '', b = q.upper ?? ''; if ((a === '') !== (b === '')) throw Error('Give both limits, or neither'); return T.calcInt(q.expression, q.variable || 'x', String(a), String(b)); },
  limit(q) { need(q, 'expression'); return T.calcLim(q.expression, q.variable || 'x', String(q.at ?? '0')); },
  taylor(q) { need(q, 'expression'); return T.calcTaylor(q.expression, q.variable || 'x', String(q.at ?? '0'), Math.min(12, +(q.order || 5))); },
  laplace(q) { need(q, 'expression'); return T.laplace(q.expression, q.variable || 't'); },
  inverse_laplace(q) { need(q, 'expression'); return T.ilaplace(q.expression); },
  fourier(q) { need(q, 'expression'); return T.fourier(q.expression, String(q.upper ?? 'pi'), Math.min(20, +(q.order || 5))); },
  ode(q) { need(q, 'expression'); return T.solveODE(q.expression, String(q.at ?? '0'), String(q.initial ?? ''), String(q.upper ?? '5')); },
  pde(q) { const v = q.values || {}; need(v, 'kind'); return T.solvePDE({ f: '0', g: '0', c: '1', L: '1', T: '1', H: '1', D: '0.01', a0: '0', aL: '0', top: '0', bottom: '0', left: '0', right: '0', src: '0', A: '0', B: '0', C: '0', ...Object.fromEntries(Object.entries(v).map(([k, x]) => [k, String(x)])) }); },
  statistics(q) { const v = q.values || {}; need(v, 'test'); return T.statTool(v.test, { ...v, x: listOf(v.x), y: listOf(v.y), mu0: v.mu0 }); },
  distribution(q) { const v = q.values || {}, d = T.DIST[v.name]; if (!d) throw Error('name must be one of ' + Object.keys(T.DIST).join(', ')); const ps = d.p.map(([k, l]) => { if (v[k] === undefined) throw Error(`this distribution needs ${d.p.map(p => `${p[0]} (${p[1]})`).join(', ')}`); return +v[k]; }); return T.distTool(v.name, ps, v.find || 'le', +v.a, +(v.b ?? 0)); },
  logic(q) { need(q, 'expression'); return T.boolTool(q.expression); },
  base(q) { need(q, 'expression'); const from = +(q.values?.from || 10), z = T.toBase(q.expression, from); return { given: [`${q.expression} in base ${from}`], find: 'The same number in other bases', steps: [], answer: [[2, 'Binary'], [8, 'Octal'], [10, 'Decimal'], [16, 'Hexadecimal']].map(([b, n]) => `${n}: ${T.outBase(z, b)}`), check: [] }; },
  program(q) { need(q, 'expression'); const r = T.runProg(q.expression, q.values || {}); return { given: ['Program'], find: 'Output', steps: [], answer: r.out.map(x => typeof x === 'string' ? x : x.t ?? JSON.stringify(x).slice(0, 400)), check: [] }; },
  formula(q) {
    const words = String(q.expression || '').toLowerCase().split(/\W+/).filter(w => w.length > 1), score = f => { const s = (f.n + ' ' + f.c + ' ' + f.v.map(x => x.d).join(' ')).toLowerCase(); return words.reduce((a, w) => a + (f.n.toLowerCase().includes(w) ? 3 : s.includes(w) ? 1 : 0), 0); };
    const vals = q.values || {}, found = T.FORMS.map(f => [score(f), f]).filter(x => x[0] > 0).sort((a, b) => b[0] - a[0]).slice(0, 8).map(x => x[1]), show = f => `${f.n}: ${f.eq}  where ${f.v.map(v => `${v.k} = ${v.d}${v.u ? ` (${v.u})` : ''}`).join(', ')}`;
    if (!found.length) throw Error('No formula in the library matches. Describe it in other words');
    const f = found.find(f => q.variable && f.v.some(v => v.k === q.variable) && f.v.every(v => v.k === q.variable || vals[v.k] !== undefined));
    if (!f) return { given: [], find: 'Formulas that match. Call again with variable = the unknown and values = every other quantity in the units shown', steps: [], answer: found.map(show), check: [] };
    const v = Object.fromEntries(Object.entries(vals).map(([k, x]) => [k, typeof x === 'number' ? x : T.eng(x)])); const o = T.solveFormula(f, q.variable, v); o.note = show(f); return o;
  }
};
for (const op of ['factor', 'expand', 'simplify', 'apart']) OPS[op] = q => { need(q, 'expression'); return T.algebra(op, q.expression, q.variable || 'x'); };
for (const op of ['det', 'inv', 'eig', 'rref', 'mul', 'add', 'sub', 'tr', 'solve']) OPS['matrix_' + op] = q => { if (q.a === undefined) throw Error('"a" is missing'); return T.matrixTool(op, listOf(q.a), listOf(q.b)); };

/* ---------- circuits ---------- */
const NODE_ERR = Error('no drawing');
/** Lay a netlist out on the simulator's grid. Net labels join the pins, so any circuit can be drawn. */
function draw(net, title) {
  const { els, dir } = T.parseNet(net), out = [], n = v => +(+v).toPrecision(6);
  const part = e => {
    const N = e.nodes;
    if (e.k === 'R') return ['R', N, `r=${n(e.v)}`]; if (e.k === 'C') return ['C', N, `c=${n(e.v)}`]; if (e.k === 'L') return ['L', N, `l=${n(e.v)}`];
    if (e.k === 'S') return ['SW', N, `on=${e.v < 1 ? 1 : 0}`];
    if (e.k === 'V') { const { ty, a } = e.src; if (ty === 'DC') return a[0] < 0 ? ['V', [N[1], N[0]], `v=${n(-a[0])}`] : ['V', N, `v=${n(a[0])}`]; if (ty === 'STEP') return ['V', N, `v=${n(a[1])}`];
      if (ty === 'SIN') return ['VA', N, `w=sine a=${n(a[1])} f=${n(a[2])} o=${n(a[0])} ph=${n(a[3] || 0)}`]; const d = a[3] ? (a[3] > 1 ? a[3] : a[3] * 100) : 50; return ['VA', N, `w=${ty === 'TRI' ? 'triangle' : 'square'} a=${n((a[1] - a[0]) / 2)} o=${n((a[1] + a[0]) / 2)} f=${n(a[2])} d=${n(d)}`]; }
    if (e.k === 'I' && e.src.ty === 'DC') return ['I', [N[1], N[0]], `i=${n(e.src.a[0])}`];
    if (e.k === 'D') { const t = (e.p[0] || 'SI').toUpperCase(); return t === 'LED' ? ['LED', N, 'c=red'] : t === 'SCHOTTKY' || t === 'GE' ? ['SD', N, 'vf=.3'] : ['D', N, 'vf=.7']; } if (e.k === 'Z') return ['Z', N, `vz=${n(e.vz)}`];
    if (e.k === 'Q') return [e.s > 0 ? 'NPN' : 'PNP', [N[1], N[0], N[2]], `b=${n(e.b)}`]; if (e.k === 'M') return [e.s > 0 ? 'NMOS' : 'PMOS', [N[1], N[0], N[2]], `vt=${n(e.vt)} k=${n(e.K)}`];
    if (e.k === 'J' && e.s > 0) return ['NJF', [N[1], N[0], N[2]], `vt=${n(-e.vp)} k=${n(2 * e.idss / e.vp ** 2)}`];
    if (e.k === 'E') return ['VCVS', [N[2], N[3], N[0], N[1]], `k=${n(e.v)}`]; if (e.k === 'G') return ['VCCS', [N[2], N[3], N[1], N[0]], `k=${n(e.v)}`];
    if (e.k === 'T') return ['TR', N, `n=${n(1 / e.v)}`];
    if (e.k === 'U') { const g = { OPAMP: () => ['OA', [N[1], N[0], N[2]], `vh=${n(e.hi)} vl=${n(e.lo)}`], REG: () => ['REG', [N[0], N[2], N[1]], `v=${n(e.v)}`], 555: () => ['T555', [N[3], N[6], N[5], N[1], N[7], N[2], N[4], N[0]], ''], DFF: () => ['DFF', N, ''], NOT: () => ['NOT', N, ''] }[e.ic]; if (g) return g(); if (N.length === 3) return [e.ic, N, '']; }
    throw NODE_ERR;
  };
  const list = els.map(e => [e.name, ...part(e)]), cols = Math.max(3, Math.ceil(Math.sqrt(list.length * 1.4))), labels = new Set(), probes = (dir.probe || []).slice(0, 3), traces = [], wide = list.some(([, t]) => !/^(R|C|L|V|VA|I|D|SD|Z|LED|SW)$/.test(t)) ? 14 : 8; let idx = 0;
  const K = SIM().K, rot = (x, y, r) => { for (let i = 0; i < r; i++) [x, y] = [-y, x]; return [x, y]; };
  list.forEach(([name, t, nodes, p], i) => {
    const two = K[t].pins.length === 2 && t !== 'REG' && t !== 'NOT', r = two ? 1 : 0, x = (i % cols) * wide, y = Math.floor(i / cols) * (wide > 9 ? 12 : 10);
    out.push(`${t} ${x} ${y} ${r} nm=${encodeURIComponent(name)} ${p}`.trim()); idx++;
    K[t].pins.forEach(([a, b], j) => { const [px, py] = rot(a, b, r), node = nodes[j]; if (node === undefined) return; const X = x + px, Y = y + py;
      const vertical = two || (a === 0 && b !== 0) || (Math.abs(b) >= 2 && ['TR', 'VCVS', 'VCCS'].includes(t));
      if (node === '0') { const down = !vertical || py > 0; out.push(`G ${X} ${Y} ${down ? 0 : 2}`); idx++; return; }
      const d = vertical ? (py > 0 ? 1 : 3) : (px > 0 ? 0 : 2); out.push(`NL ${X} ${Y} ${d} nm=V(${encodeURIComponent(node)}) s=${encodeURIComponent(node)}`);
      if (probes.includes(node) && !labels.has(node)) traces.push(`S ${idx} n0`); labels.add(node); idx++; });
  });
  const span = dir.tran ? T.eng(dir.tran[0]) : 0, sine = els.find(e => e.src && ['SIN', 'SQUARE', 'TRI'].includes(e.src.ty)), win = span > 0 ? span : sine ? 4 / sine.src.a[2] : .05;
  return [`@ dt=${n(win / 2000)} speed=${n(win / 2)} win=${n(win)} op=${dir.tran && /^dc$/i.test(dir.tran[1] || '') ? 1 : 0}`, ...out, ...traces].join('\n');
}
let simBox = null;
/** The solver and parts of the circuit simulator page, without its screen. */
function SIM() {
  if (simBox) return simBox;
  const page = read('circuit/index.html'), a = page.indexOf('{ /* ============ numbers'), b = page.indexOf('const apply=d=>');
  if (a < 0 || b < 0) throw Error('The simulator page has changed: engine.js cannot find its solver');
  simBox = vm.runInThisContext(`(()=>${page.slice(a, b)};return {K,Sim,read,EX}})()`, { filename: 'circuit' }); return simBox;
}
function simDC(text) { const { Sim, read: rd } = SIM(), d = rd(text), s = new Sim(d.E, d.W, d.set), ok = s.op(), v = {}; for (const q of s.q) if (q.e.t === 'NL') v[q.e.p.s] = s.v[q.n[0]]; return { ok, v }; }

function circuit(q) {
  const net = String(q.netlist || '').replace(/\r/g, '').trim(); if (!net) throw Error('"netlist" is missing');
  const { dir, els } = T.parseNet(net), out = [], nodes = [...new Set(els.flatMap(e => e.nodes))].filter(n => n !== '0'), P = (dir.probe || []).filter(n => nodes.includes(n)), probes = P.length ? P : nodes.slice(0, 4);
  const go = (name, f) => { try { out.push({ analysis: name, ...tidy(f(), true) }); } catch (e) { out.push({ analysis: name, error: e.message }); } }, v = s => { const x = T.eng(s); if (isNaN(x)) throw Error(`I cannot read "${s}"`); return x; };
  go('DC', () => T.runDC(net)); const d = dir;
  if (d.tran) go('Transient', () => T.runTran(net, v(d.tran[0]), probes, /^dc$/i.test(d.tran[1] || '')));
  if (d.ac) go('AC sweep', () => T.runAC(net, v(d.ac[0]), v(d.ac[1]), probes));
  if (d.phasor) go('Phasor', () => T.runPhasor(net, v(d.phasor[0])));
  if (d.sweep) go('DC sweep', () => T.runSweep(net, d.sweep[0], v(d.sweep[1]), v(d.sweep[2]), probes));
  if (d.thevenin) go('Thevenin', () => T.runThev(net, d.thevenin[0], d.thevenin[1] || '0', d.thevenin[2] ? v(d.thevenin[2]) : 0));
  let drawing = null; try { drawing = draw(net); simDC(drawing); } catch (e) { if (process.env.ENGINE_DEBUG) console.error(e); drawing = null; }
  return { results: out, drawing };
}

/* ---------- one request ---------- */
if (require.main === module) {
  let ans; try {
    const q = JSON.parse(fs.readFileSync(0, 'utf8'));
    if (q.tool === 'circuit') ans = circuit(q);
    else { const f = Object.hasOwn(OPS, q.operation) && OPS[q.operation]; if (!f) throw Error('Unknown operation. Use one of: ' + Object.keys(OPS).join(', ')); ans = tidy(f(q), q.chart || ['ode', 'pde', 'fourier'].includes(q.operation)); }
  } catch (e) { ans = { error: e.message || String(e) }; }
  process.stdout.write(JSON.stringify(ans));
} else module.exports = { OPS, circuit, draw, simDC, SIM, tidy, T: globalThis.T };
