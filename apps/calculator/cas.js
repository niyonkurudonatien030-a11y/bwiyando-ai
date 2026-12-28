/* cas.js: parser, exact algebra, derivatives, integrals (ILATE), number evaluation.
   Tree nodes: {t:'n',p,q} number p/q · {t:'s',n} symbol · {t:'+',a} · {t:'*',a} · {t:'^',a:[base,exp]}
   {t:'f',n,a} function · {t:'/',a} raw fraction · {t:'l',a} list · {t:'ix',a} index */
'use strict';
const gcd = (a, b) => { a = Math.abs(a); b = Math.abs(b); while (b) [a, b] = [b, a % b]; return a || 1; };
const N = (p, q = 1) => {
  if (!Number.isInteger(p) || !Number.isInteger(q) || Math.abs(p) > 9e15 || Math.abs(q) > 9e15) return { t: 'n', p: p / q, q: 1 };
  if (q < 0) { p = -p; q = -q; }
  const g = gcd(p, q); return { t: 'n', p: p / g + 0, q: q / g };
};
const S = n => ({ t: 's', n }), A = (...a) => ({ t: '+', a }), M = (...a) => ({ t: '*', a }), P = (b, e) => ({ t: '^', a: [b, e] });
const F = (n, ...a) => ({ t: 'f', n, a }), D = (a, b) => M(a, P(b, N(-1))), NEG = a => M(N(-1), a);
const E = S('e'), PI = S('pi'), HALF = N(1, 2), isN = e => e.t === 'n', val = e => e.p / e.q, is = (e, v) => isN(e) && val(e) === v;
const isInt = e => isN(e) && e.q === 1 && Number.isInteger(e.p);
/* turn a decimal into a tidy fraction when it clearly is one */
function nice(v, tol = 1e-9, maxq = 2000) {
  if (!isFinite(v)) return N(v); if (Math.abs(v) < 1e-13) return N(0);
  let h0 = 1, k0 = 0, h1 = Math.floor(v), k1 = 1, x = v - h1;
  for (let i = 0; i < 24; i++) {
    if (Math.abs(h1 / k1 - v) <= tol * Math.max(1e-3, Math.abs(v))) return N(h1, k1);
    if (x === 0) break; const f = 1 / x, a = Math.floor(f); x = f - a;
    [h0, h1] = [h1, a * h1 + h0]; [k0, k1] = [k1, a * k1 + k0]; if (k1 > maxq) break;
  }
  return { t: 'n', p: v, q: 1 };
}
const FN1 = ['sin','cos','tan','sec','csc','cot','asin','acos','atan','asec','acsc','acot','sinh','cosh','tanh','sech','csch','coth','asinh','acosh','atanh','ln','log','log2','sqrt','cbrt','exp','abs','sign','floor','ceil','round','fact','gamma','re','im','arg','conj','erf','u'];
const FNX = ['nCr','nPr','gcd','lcm','mod','min','max','par','root','hypot','sum','prod','int','diff','det','inv','transpose','linsolve','len','mean','median','stdev','var','normpdf','normcdf','norminv','binompdf','binomcdf','poissonpdf','poissoncdf','tcdf','tinv','chi2cdf','fcdf','expcdf','rand','range','lt','gt','le','ge','eq','ne','and','or','not','deg','rad','pol','dB'];
const FNS = new Set([...FN1, ...FNX]);
const ALIAS = { arcsin: 'asin', arccos: 'acos', arctan: 'atan', arcsinh: 'asinh', arccosh: 'acosh', arctanh: 'atanh', cosec: 'csc', log10: 'log', sgn: 'sign', ncr: 'nCr', npr: 'nPr', lim: 'lim', PI: 'pi', Pi: 'pi', infinity: 'inf', oo: 'inf', sen: 'sin', tg: 'tan', step: 'u' };

function tokens(s) {
  s = String(s).replace(/[−–—]/g, '-').replace(/[×·⋅]/g, '*').replace(/÷/g, '/').replace(/π/g, ' pi ').replace(/∞/g, ' inf ').replace(/√/g, ' sqrt ').replace(/²/g, '^2').replace(/³/g, '^3').replace(/≤/g, '<=').replace(/≥/g, '>=').replace(/≠/g, '!=').replace(/[‘’′]/g, "'").replace(/\*\*/g, '^');
  const out = [], re = /\s*(?:(\d+(?:\.\d*)?(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|([A-Za-z_\u0370-\u03ff][\w\u0370-\u03ff]*)|(<=|>=|==|!=|[-+*/^(),\[\]|!<>=%]))/y;
  let i = 0; s = s.replace(/\s+$/, '');
  while (i < s.length) {
    re.lastIndex = i; const m = re.exec(s); if (!m) throw Error('I cannot read "' + s.slice(i, i + 8).trim() + '"');
    i = re.lastIndex;
    if (m[1] !== undefined) out.push({ k: 'n', v: m[1] });
    else if (m[2] !== undefined) {
      let id = ALIAS[m[2]] || m[2], w;
      if (!FNS.has(id) && !tokens.keep?.has(id)) {
        if (/^[xyzt]{2,4}$/.test(id)) { for (const c of id) out.push({ k: 'i', v: c }); continue; }
        if ((w = /^(arcsin|arccos|arctan|asin|acos|atan|sinh|cosh|tanh|sin|cos|tan|sec|csc|cot|ln|log|sqrt|exp)([xytzu])$/.exec(id))) { out.push({ k: 'i', v: ALIAS[w[1]] || w[1] }, { k: 'i', v: w[2] }); continue; }
      }
      out.push({ k: 'i', v: id });
    } else out.push({ k: 'o', v: m[3] });
  }
  return out;
}
function decimal(s) {
  const m = /^(\d*)\.?(\d*)(?:[eE]([+-]?\d+))?$/.exec(s), d = m[2] || '', x = +(m[3] || 0) - d.length, v = +(m[1] + d);
  if (Math.abs(x) > 15 || v > 9e15) return { t: 'n', p: +s, q: 1 };
  return x < 0 ? N(v, 10 ** -x) : N(v * 10 ** x);
}
const INVF = { sin: 'asin', cos: 'acos', tan: 'atan', sinh: 'asinh', cosh: 'acosh', tanh: 'atanh', sec: 'asec', csc: 'acsc', cot: 'acot' };
function parse(src, userFns) {
  const T = tokens(src); let i = 0;
  const pk = v => T[i] && T[i].k === 'o' && T[i].v === v, eat = v => pk(v) && ++i;
  const need = v => { if (!eat(v)) throw Error(T[i] ? `Expected "${v}" before "${T[i].v}"` : `Missing "${v}" at the end`); };
  const isF = n => FNS.has(n) || (userFns && userFns.has(n));
  const orE = () => { let a = andE(); while (T[i]?.v === 'or') { i++; a = F('or', a, andE()); } return a; };
  const andE = () => { let a = cmp(); while (T[i]?.v === 'and') { i++; a = F('and', a, cmp()); } return a; };
  const cmp = () => {
    if (T[i]?.v === 'not' && T[i + 1]?.v !== '(') { i++; return F('not', cmp()); }
    const a = sum(), o = { '<': 'lt', '>': 'gt', '<=': 'le', '>=': 'ge', '==': 'eq', '!=': 'ne' }[T[i]?.k === 'o' ? T[i].v : ''];
    if (o) { i++; return F(o, a, sum()); } return a;
  };
  const sum = () => { const r = [term()]; while (pk('+') || pk('-')) { const neg = T[i++].v === '-', b = term(); r.push(neg ? NEG(b) : b); } return r.length > 1 ? A(...r) : r[0]; };
  const starts = () => T[i] && (T[i].k === 'n' || (T[i].k === 'i' && !['and', 'or', 'to', 'mod', 'step'].includes(T[i].v)) || pk('('));
  const mulJoin = (a, b) => a.t === '*' && !a.par ? M(...a.a, b) : M(a, b);
  const term = () => {
    let a = unary();
    for (;;) {
      if (eat('*')) a = mulJoin(a, unary());
      else if (eat('/')) a = { t: '/', a: [a, unary()] };
      else if (eat('%')) a = starts() ? F('mod', a, unary()) : { t: '/', a: [a, N(100)] };
      else if (starts()) a = mulJoin(a, power());
      else return a;
    }
  };
  const unary = () => eat('-') ? NEG(unary()) : eat('+') ? unary() : power();
  const power = () => { const b = post(); return eat('^') ? P(b, unary()) : b; };
  const post = () => {
    let a = prim();
    for (;;) {
      if (pk('!') ) { i++; a = F('fact', a); }
      else if (pk('[') && (a.t === 's' || a.t === 'ix' || a.t === 'l')) { i++; const x = sum(); need(']'); a = { t: 'ix', a: [a, x] }; }
      else return a;
    }
  };
  const args = () => { const r = []; if (eat(')')) return r; do r.push(orE()); while (eat(',')); need(')'); return r; };
  const prim = () => {
    const k = T[i++]; if (!k) throw Error('The expression stops too early');
    if (k.k === 'n') return decimal(k.v);
    if (k.k === 'i') {
      if (!isF(k.v) || (k.v === 'u' && !pk('('))) return S(k.v);
      let ex = null; if (FN1.includes(k.v) && eat('^')) ex = eat('(') ? (() => { const r = sum(); need(')'); return r; })() : unary0();
      let nm = k.v; if (ex && ex.t === '*' && ex.a.length === 2 && is(ex.a[0], -1) && is(ex.a[1], 1) && INVF[nm]) { nm = INVF[nm]; ex = null; }
      let ar;
      if (eat('(')) ar = args();
      else { let a = power(); while (T[i] && (T[i].k === 'n' || (T[i].k === 'i' && !isF(T[i].v) && !['and', 'or', 'to', 'step'].includes(T[i].v)))) a = mulJoin(a, power()); ar = [a]; }
      const f = F(nm, ...ar); return ex ? P(f, ex) : f;
    }
    if (k.v === '(') { const e = orE(); need(')'); return e.t === '*' ? { ...e, par: 1 } : e; }
    if (k.v === '|') { const e = sum(); need('|'); return F('abs', e); }
    if (k.v === '[') { const r = []; if (!eat(']')) { do r.push(orE()); while (eat(',')); need(']'); } return { t: 'l', a: r }; }
    throw Error(`"${k.v}" is in a place I did not expect`);
  };
  const unary0 = () => eat('-') ? NEG(prim()) : prim();
  if (!T.length) throw Error('Type an expression first');
  const e = orE(); if (i < T.length) throw Error(T[i].v === '=' ? 'Only one "=" is allowed here' : `"${T[i].v}" is in a place I did not expect`);
  return e;
}
function parseEq(s) { const k = String(s).replace(/==/g, '=').split('='); if (k.length > 2) throw Error('Use one "=" per equation'); return [parse(k[0]), k.length > 1 ? parse(k[1]) : N(0)]; }

/* ---------- queries ---------- */
const kids = e => e.a || [];
function has(e, x) { return e.t === 's' ? e.n === x : kids(e).some(k => has(k, x)); }
function syms(e, out = new Set()) { if (e.t === 's') { if (!['e', 'pi', 'i', 'inf'].includes(e.n)) out.add(e.n); } else kids(e).forEach(k => syms(k, out)); return out; }
const size = e => 1 + kids(e).reduce((s, k) => s + size(k), 0);
const count = (e, x) => e.t === 's' ? +(e.n === x) : kids(e).reduce((s, k) => s + count(k, x), 0);
const key = e => e._k || (e._k = str(e));
const same = (a, b) => key(a) === key(b);
function sub(e, x, r) { return e.t === 's' ? (e.n === x ? r : e) : e.a ? { ...e, _k: undefined, _s: 0, a: e.a.map(k => sub(k, x, r)) } : e; }

/* ---------- text and MathML output ---------- */
function num(v, d = 10) {
  if (typeof v === 'object' && v) return Array.isArray(v) ? '[' + v.map(k => num(k, d)).join(', ') + ']' : cstr(v, d);
  if (typeof v === 'string') return v;
  if (typeof v === 'boolean') return v ? '1' : '0'; if (Number.isNaN(v)) return 'undefined'; if (!isFinite(v)) return v > 0 ? '∞' : '-∞';
  if (v === 0) return '0'; const a = Math.abs(v);
  if (Number.isInteger(v) && a < 1e15) return String(v);
  if (a >= 1e12 || a < 1e-6) return v.toExponential(Math.min(d, 8) - 1).replace(/\.?0+e/, 'e').replace('e+', 'e');
  return String(+v.toPrecision(d));
}
function cstr(z, d = 8) { const c = Math.hypot(z.re, z.im) * 1e-12, r = Math.abs(z.re) < c ? 0 : z.re, m = Math.abs(z.im) < c ? 0 : z.im; if (!m) return num(r, d); const im = (Math.abs(m) === 1 ? '' : num(Math.abs(m), d)) + 'i'; return r ? `${num(r, d)} ${m < 0 ? '-' : '+'} ${im}` : (m < 0 ? '-' : '') + im; }
/* split a product into sign, numerator factors and denominator factors */
function frac(e) {
  const nu = [], de = []; let p = 1, q = 1, fl = null;
  for (const f of e.t === '*' ? e.a : [e]) {
    if (isN(f)) { if (Number.isInteger(f.p)) { p *= f.p; q *= f.q; } else fl = (fl ?? 1) * f.p; }
    else if (f.t === '^' && isN(f.a[1]) && val(f.a[1]) < 0) de.push(is(f.a[1], -1) ? f.a[0] : P(f.a[0], N(-f.a[1].p, f.a[1].q)));
    else if (f.t === '/') { nu.push(f.a[0]); de.push(f.a[1]); }
    else nu.push(f);
  }
  if (fl !== null) { p *= fl; }
  const g = p < 0; p = Math.abs(p); return { g, p, q, nu, de };
}
function str(e, lv = 0) {
  const w = (s, l) => lv > l ? '(' + s + ')' : s;
  switch (e.t) {
    case 'n': return e.q === 1 ? (e.p < 0 ? w(num(e.p), 1) : num(e.p)) : w((e.p) + '/' + e.q, e.p < 0 ? 1 : 2);
    case 's': return e.n;
    case 'l': return '[' + e.a.map(k => str(k)).join(', ') + ']';
    case 'ix': return str(e.a[0]) + '[' + str(e.a[1]) + ']';
    case 'f': return e.n + '(' + e.a.map(k => str(k)).join(', ') + ')';
    case '+': return w(e.a.map((k, i) => { const s = str(k, 1); return i ? (s[0] === '-' ? ' - ' + s.slice(1) : ' + ' + s) : s; }).join(''), 1);
    case '^': return is(e.a[1], .5) ? 'sqrt(' + str(e.a[0]) + ')' : isN(e.a[1]) && val(e.a[1]) < 0 ? str(M(e), lv) : w(str(e.a[0], 4) + '^' + str(e.a[1], 4), 3);
    case '/': return w(str(e.a[0], 2) + '/' + str(e.a[1], 3), 2);
  }
  const { g, p, q, nu, de } = frac(e), n = nu.map(k => str(k, 2)), d = de.map(k => str(k, 3));
  if (p !== 1 || !n.length) n.unshift(num(p)); if (q !== 1) d.unshift(num(q));
  const s = n.join('*') + (d.length ? '/' + (d.length > 1 ? '(' + d.join('*') + ')' : d[0]) : '');
  return g ? w('-' + s, 1) : w(s, 2);
}
const esc = s => String(s).replace(/[&<>"']/g, c => '&#' + c.charCodeAt() + ';');
const GREEK = { pi: 'π', alpha: 'α', beta: 'β', gamma: 'γ', delta: 'δ', epsilon: 'ε', eps: 'ε', eta: 'η', theta: 'θ', lambda: 'λ', mu: 'μ', rho: 'ρ', sigma: 'σ', tau: 'τ', phi: 'φ', omega: 'ω', inf: '∞', Omega: 'Ω', Delta: 'Δ', Phi: 'Φ', zeta: 'ζ', psi: 'ψ', nu: 'ν', dQ: 'ΔQ', Y1: 'y′', Y2: 'y″', Y3: 'y‴', Y4: 'y⁗' };
const mi = s => { const m = /^([A-Za-z]+?)_?(\d+|[a-z]{1,4})?$/.exec(s); if (GREEK[s]) return `<mi>${GREEK[s]}</mi>`; if (m && m[2] && !(s.length > 3 && /^[a-z]+$/.test(s)) && (m[1].length === 1 || GREEK[m[1]]) && !/^d[a-z]$/.test(s)) return `<msub><mi>${GREEK[m[1]] || m[1]}</mi><mi>${m[2]}</mi></msub>`; const g = /^([a-z]+)(_?)(\w+)$/i.exec(s); if (g && g[2] && GREEK[g[1]]) return `<msub><mi>${GREEK[g[1]]}</mi><mi>${esc(g[3])}</mi></msub>`; return `<mi>${esc(s)}</mi>`; };
const mo = s => `<mo>${s}</mo>`, row = s => `<mrow>${s}</mrow>`, paren = s => row(`<mo>(</mo>${s}<mo>)</mo>`);
const mn = v => { const s = num(v, 7), m = /^(-?)([\d.]+)e(-?\d+)$/.exec(s); return m ? (m[1] ? mo('−') : '') + `<mn>${m[2]}</mn>${mo('×')}<msup><mn>10</mn><mn>${m[3].replace('-', '−')}</mn></msup>` : v < 0 ? mo('−') + `<mn>${s.slice(1)}</mn>` : `<mn>${s}</mn>`; };
function mml(e, lv = 0) {
  const w = (s, l) => lv > l ? paren(s) : s;
  switch (e.t) {
    case 'n': return e.q === 1 ? w(mn(e.p), e.p < 0 ? 1 : 5) : w((e.p < 0 ? mo('−') : '') + `<mfrac>${row(mn(Math.abs(e.p)))}${row(mn(e.q))}</mfrac>`, e.p < 0 ? 1 : 3);
    case 's': return mi(e.n);
    case 'l': return mo('[') + e.a.map(k => mml(k)).join(mo(',')) + mo(']');
    case 'ix': return `<msub>${row(mml(e.a[0]))}${row(mml(e.a[1]))}</msub>`;
    case 'f': {
      if (e.n === 'abs') return row(mo('|') + mml(e.a[0]) + mo('|')); if (e.n === 'sqrt') return `<msqrt>${mml(e.a[0])}</msqrt>`; if (e.n === 'fact') return mml(e.a[0], 4) + mo('!');
      if (e.n === 'exp') return `<msup><mi>e</mi>${row(mml(e.a[0]))}</msup>`;
      const op = { lt: '&lt;', gt: '&gt;', le: '≤', ge: '≥', eq: '=', ne: '≠', and: 'and', or: 'or' }[e.n]; if (op) return mml(e.a[0], 1) + mo(op) + mml(e.a[1], 1);
      const inv = /^a(sin|cos|tan|sec|csc|cot)(h?)$/.exec(e.n), nm = inv ? `<msup><mi>${inv[1] + inv[2]}</mi>${row(mo('−') + '<mn>1</mn>')}</msup>` : e.n === 'log' ? '<msub><mi>log</mi><mn>10</mn></msub>' : `<mi>${esc(e.n)}</mi>`;
      return row(nm + mo('&#x2061;') + paren(e.a.map(k => mml(k)).join(mo(','))));
    }
    case '+': return w(e.a.map((k, i) => { const neg = k.t === 'n' ? k.p < 0 : k.t === '*' && frac(k).g; return (neg ? mo('−') : i ? mo('+') : '') + mml(neg ? negated(k) : k, 1); }).join(''), 1);
    case '^': {
      const [b, x] = e.a; if (isN(x)) { if (val(x) < 0) return mml(M(e), lv); if (x.q > 1 && x.p === 1 && x.q < 6) return x.q === 2 ? `<msqrt>${mml(b)}</msqrt>` : `<mroot>${row(mml(b))}<mn>${x.q}</mn></mroot>`; }
      if (b.t === 'f' && isInt(x) && FN1.indexOf(b.n) < 18 && b.n[0] !== 'a' && FN1.includes(b.n)) return row(`<msup><mi>${b.n}</mi>${row(mml(x))}</msup>` + mo('&#x2061;') + paren(mml(b.a[0])));
      return `<msup>${row(mml(b, 4))}${row(mml(x))}</msup>`;
    }
    case '/': return `<mfrac>${row(mml(e.a[0]))}${row(mml(e.a[1]))}</mfrac>`;
  }
  const { g, p, q, nu, de } = frac(e), jn = l => l.map((k, i) => (i && (isN(k) || (isN(l[i - 1]))) && k.t !== 's' && k.t !== 'f' ? (isN(k) ? mo('×') : '') : '') + mml(k, l.length > 1 || de.length === 0 ? 2 : 0)).join('<mspace width="0.14em"/>');
  const nn = [...(p !== 1 || !nu.length ? [{ t: 'n', p, q: 1 }] : []), ...nu], dd = [...(q !== 1 ? [N(q)] : []), ...de];
  const lone = l => l.length === 1 ? mml(l[0]) : jn(l);
  const s = dd.length ? `<mfrac>${row(lone(nn))}${row(lone(dd))}</mfrac>` : jn(nn);
  return w((g ? mo('−') : '') + s, g ? 1 : 2);
}
const negated = k => k.t === 'n' ? { t: 'n', p: -k.p, q: k.q } : (() => { const i = k.a.findIndex(f => isN(f) && f.p < 0); if (i < 0) return M(N(-1), k); const f = { t: 'n', p: -k.a[i].p, q: k.a[i].q }, r = k.a.filter((_, j) => j !== i); return is(f, 1) && r.length ? (r.length === 1 ? r[0] : { ...k, _k: undefined, a: r }) : { ...k, _k: undefined, a: [f, ...r] }; })();
/* A formula line. Long sums are cut into several <math> pieces before = + − so that they wrap on a phone. */
const math = (...p) => {
  const T = p.filter(k => k !== '').flatMap(k => typeof k === 'string' ? [k] : k.t === '+' && k.a.length > 1 ? k.a.flatMap((q, i) => { const neg = q.t === 'n' ? q.p < 0 : q.t === '*' && frac(q).g; return [...(neg ? ['−'] : i ? ['+'] : []), mml(neg ? negated(q) : q, 1)]; }) : [mml(k)]), seg = [[]];
  T.forEach((k, i) => { const op = k === '=' || k === '+' || k === '−' || k === '≈'; if (op && i && !(T[i - 1].length === 1 && '=+−≈('.includes(T[i - 1]))) seg.push([]); seg[seg.length - 1].push(k[0] === '<' ? k : op && i && !(T[i - 1].length === 1 && '=≈('.includes(T[i - 1])) ? `<mo form="infix">${k}</mo>` : mo(k)); });
  return seg.map(q => '<math>' + q.join('') + '</math>').join(' ');
};
const mt = s => `<mtext>${esc(s)}</mtext>`, INT = (f, x, a, b) => (a ? `<munderover>${mo('∫')}${row(mml(a))}${row(mml(b))}</munderover>` : mo('∫')) + mml(f, 1) + `<mspace width="0.2em"/><mi>d${esc(x)}</mi>`;
const DD = (x, f) => `<mfrac><mi>d</mi><mi>d${esc(x)}</mi></mfrac>` + (f ? row(mo('[') + mml(f) + mo(']')) : '');

/* ---------- simplify ---------- */
const degOf = e => e.t === 's' ? 1 : e.t === '^' && e.a[0].t === 's' && isN(e.a[1]) ? val(e.a[1]) : e.t === '*' ? e.a.reduce((s, k) => s + degOf(k), 0) : e.t === '^' && isN(e.a[1]) ? val(e.a[1]) * degOf(e.a[0]) : e.t === '+' ? Math.max(...e.a.map(degOf)) : 0;
const rank = e => isN(e) ? 0 : e.t === 's' ? (['pi', 'e', 'i'].includes(e.n) ? 1 : 2) : e.t === '^' && isN(e.a[0]) ? 1 : e.t === '^' ? (e.a[0].t === 's' && e.a[0].n !== 'e' ? 2 : e.a[0].n === 'e' ? 3 : 4) : e.t === '+' ? 6 : 5;
const nadd = (a, b) => N(a.p * b.q + b.p * a.q, a.q * b.q), nmul = (a, b) => N(a.p * b.p, a.q * b.q);
const add = l => {
  let c = N(0); const m = new Map();
  const put = e => {
    if (isN(e)) c = nadd(c, e); else if (e.t === '+') e.a.forEach(put);
    else { let k = N(1), r = e; if (e.t === '*' && isN(e.a[0])) { k = e.a[0]; r = e.a.length === 2 ? e.a[1] : { t: '*', a: e.a.slice(1) }; } const s = key(r), o = m.get(s); m.set(s, { k: o ? nadd(o.k, k) : k, r }); }
  };
  l.forEach(put); const out = [];
  for (const { k, r } of m.values()) if (val(k) !== 0 && Math.abs(val(k)) > 1e-14) out.push(is(k, 1) ? r : { t: '*', a: [k, ...(r.t === '*' ? r.a : [r])] });
  out.sort((a, b) => degOf(b) - degOf(a) || (key(a) < key(b) ? -1 : 1)); if (val(c) !== 0) out.push(c);
  return out.length ? out.length === 1 ? out[0] : { t: '+', a: out } : N(0);
};
const mul = l => {
  let c = N(1); const m = new Map();
  const put = e => {
    if (isN(e)) c = nmul(c, e); else if (e.t === '*') e.a.forEach(put);
    else { const [b, x] = e.t === '^' ? e.a : [e, N(1)], s = key(b), o = m.get(s); m.set(s, { b, x: o ? add([o.x, x]) : x }); }
  };
  l.forEach(put); if (val(c) === 0) return N(0); let out = [], again = false;
  for (const { b, x } of m.values()) { const r = pow(b, x); if (isN(r)) c = nmul(c, r); else if (r.t === '*') { again = true; out.push(...r.a); } else out.push(r); }
  if (again) { const s = new Set(out.map(k => key(k.t === '^' ? k.a[0] : k))); if (s.size < out.length || out.some(isN)) return mul([c, ...out]); }
  if (!out.length) return c;
  if (out.length === 1 && out[0].t === '+' && !is(c, 1)) return add(out[0].a.map(k => mul([c, k])));
  out.sort((a, b) => rank(a) - rank(b) || (key(a) < key(b) ? -1 : 1)); if (!is(c, 1)) out.unshift(c);
  return out.length === 1 ? out[0] : { t: '*', a: out };
};
function rootOut(n, r) { let o = 1; for (let k = 2; k ** r <= n && k < 2000; k++) while (n % k ** r === 0) { n /= k ** r; o *= k; } return [o, n]; }
const pow = (b, x) => {
  if (isN(x)) {
    if (is(x, 0)) return N(1); if (is(x, 1)) return b;
    if (isN(b)) {
      const v = val(b); if (v === 0) return val(x) > 0 ? b : N(Infinity); if (v === 1) return b;
      if (isInt(x)) { const k = Math.abs(x.p); if (k < 400) { const r = N(b.p ** k, b.q ** k); return x.p < 0 ? N(r.q, 1).p !== undefined && Number.isInteger(r.p) ? N(r.q, r.p) : N(1 / r.p) : r; } }
      if (!Number.isInteger(b.p) || !Number.isInteger(x.p)) return v > 0 ? N(v ** val(x)) : { t: '^', a: [b, x] };
      if (v < 0) return x.q === 2 ? mul([pow(N(-b.p, b.q), x), pow(S('i'), N(x.p))]) : { t: '^', a: [b, x] };
      if (b.q > 1) return mul([pow(N(b.p), x), pow(N(b.q), N(-x.p, x.q))]);
      const w = Math.floor(val(x)), fr = N(x.p - w * x.q, x.q), [o, rest] = rootOut(b.p ** fr.p, x.q), k = N(o * (w >= 0 ? b.p ** w : 1), w < 0 ? b.p ** -w : 1);
      return rest === 1 ? k : is(k, 1) ? { t: '^', a: [N(rest), N(1, x.q)] } : { t: '*', a: [k, { t: '^', a: [N(rest), N(1, x.q)] }] };
    }
    if (b.t === 's' && b.n === 'i' && isInt(x)) return [N(1), S('i'), N(-1), mul([N(-1), S('i')])][((x.p % 4) + 4) % 4];
    if (b.t === '^' && (isInt(x) || (b.a[0].t === 's' && b.a[0].n === 'e') || (isN(b.a[1]) && b.a[1].q > 1))) return pow(b.a[0], mul([b.a[1], x]));
    if (b.t === '*') { if (isInt(x)) return mul(b.a.map(k => pow(k, x))); if (isN(b.a[0]) && val(b.a[0]) > 0) return mul([pow(b.a[0], x), pow(mul(b.a.slice(1)), x)]); }
  }
  if (is(b, 1)) return b;
  if (b.t === 's' && b.n === 'e') {
    if (x.t === 'f' && x.n === 'ln') return x.a[0];
    if (x.t === '*') { const i = x.a.findIndex(k => k.t === 'f' && k.n === 'ln'); if (i >= 0) { const r = mul(x.a.filter((_, j) => j !== i)); if (isN(r)) return pow(x.a[i].a[0], r); } }
    if (x.t === '+') { const l = x.a.filter(k => k.t === 'f' && k.n === 'ln' || (k.t === '*' && k.a.length === 2 && isN(k.a[0]) && k.a[1].t === 'f' && k.a[1].n === 'ln')); if (l.length) return mul([...l.map(k => pow(E, k)), pow(E, add(x.a.filter(k => !l.includes(k))))]); }
  }
  return { t: '^', a: [b, x] };
};
const ODD = new Set(['sin', 'tan', 'csc', 'cot', 'asin', 'atan', 'sinh', 'tanh', 'asinh', 'atanh', 'csch', 'coth', 'erf', 'sign']), EVEN = new Set(['cos', 'sec', 'cosh', 'sech', 'abs']);
const SIN12 = { 0: N(0), 2: HALF, 3: M(HALF, P(N(2), HALF)), 4: M(HALF, P(N(3), HALF)), 6: N(1) };
const sin12 = k => { k = ((k % 24) + 24) % 24; const s = k >= 12 ? -1 : 1; k %= 12; if (k > 6) k = 12 - k; const r = SIN12[k]; return r && (s < 0 ? simp(NEG(r)) : r.t === 'n' ? r : simp(r)); };
function func(n, a) {
  const x = a[0];
  if (n === 'sqrt') return pow(x, HALF); if (n === 'cbrt') return pow(x, N(1, 3)); if (n === 'exp') return pow(E, x); if (n === 'root') return pow(a[1], pow(x, N(-1)));
  if (n === 'log' && a.length === 2) return mul([func('ln', [x]), pow(func('ln', [a[1]]), N(-1))]);
  if (n === 'par') return pow(add(a.map(k => pow(k, N(-1)))), N(-1));
  if (a.length === 1) {
    const neg = isN(x) ? val(x) < 0 : x.t === '*' ? isN(x.a[0]) && val(x.a[0]) < 0 : x.t === '+' && x.a.every(k => isN(k) ? val(k) < 0 : k.t === '*' && isN(k.a[0]) && val(k.a[0]) < 0);
    if (neg && ODD.has(n)) return mul([N(-1), func(n, [mul([N(-1), x])])]); if (neg && EVEN.has(n)) return func(n, [mul([N(-1), x])]);
    if (is(x, 0)) { if (['sin', 'tan', 'asin', 'atan', 'sinh', 'tanh', 'asinh', 'atanh', 'erf', 'abs'].includes(n)) return N(0); if (['cos', 'sec', 'cosh', 'sech', 'fact'].includes(n)) return N(1); if (n === 'acos') return M(HALF, PI); }
    if (['sin', 'cos', 'tan', 'sec', 'csc', 'cot'].includes(n)) {
      const c = x.t === 's' && x.n === 'pi' ? N(1) : x.t === '*' && x.a.length === 2 && isN(x.a[0]) && x.a[1].n === 'pi' ? x.a[0] : null;
      if (c && Number.isInteger(12 * val(c))) { const k = 12 * val(c), s = sin12(k), o = sin12(k + 6); if (s && o) { const z = v => is(v, 0); if (n === 'sin') return s; if (n === 'cos') return o; if (n === 'tan' && !z(o)) return mul([s, pow(o, N(-1))]); if (n === 'cot' && !z(s)) return mul([o, pow(s, N(-1))]); if (n === 'sec' && !z(o)) return pow(o, N(-1)); if (n === 'csc' && !z(s)) return pow(s, N(-1)); } }
      if (x.t === 'f' && x.n === 'a' + n) return x.a[0];
    }
    if (is(x, 1)) { if (n === 'atan') return simp(M(N(1, 4), PI)); if (n === 'asin') return M(HALF, PI); if (n === 'acos') return N(0); }
    if (n === 'ln') { if (is(x, 1)) return N(0); if (x.t === 's' && x.n === 'e') return N(1); if (x.t === '^' && x.a[0].n === 'e') return x.a[1]; if (isN(x) && x.p === 1 && x.q > 1) return mul([N(-1), func('ln', [N(x.q)])]); }
    if (n === 'abs') { if (isN(x)) return N(Math.abs(x.p), x.q); if (x.t === 'f' && ['abs', 'cosh'].includes(x.n)) return x; if (x.t === '^' && ((x.a[0].n === 'e') || (isInt(x.a[1]) && x.a[1].p % 2 === 0))) return x; if (x.t === '+' && x.a.every(k => isN(k) ? val(k) > 0 : (t => t.t === '^' && (t.a[0].n === 'e' || isInt(t.a[1]) && t.a[1].p % 2 === 0))(k.t === '*' && k.a.length === 2 && isN(k.a[0]) && val(k.a[0]) > 0 ? k.a[1] : k))) return x; if (x.t === '*' && isN(x.a[0])) return mul([N(Math.abs(x.a[0].p), x.a[0].q), func('abs', [mul(x.a.slice(1))])]); }
    if (isN(x) && ['log', 'log2', 'fact', 'sign', 'floor', 'ceil', 'round', 'gamma'].includes(n)) { const v = evalN(F(n, x), {}); if (typeof v === 'number' && Number.isInteger(+v.toPrecision(14))) return N(+v.toPrecision(14)); }
  } else if (a.every(isInt) && ['nCr', 'nPr', 'gcd', 'lcm', 'mod', 'min', 'max'].includes(n)) { const v = evalN(F(n, ...a), {}); if (Number.isInteger(v)) return N(v); }
  return { t: 'f', n, a };
}
function simp(e) {
  if (e._s) return e; let r;
  switch (e.t) {
    case 'n': r = e; break; case 's': r = { t: 's', n: e.n }; break;
    case '+': r = add(e.a.map(simp)); break; case '*': r = mul(e.a.map(simp)); break;
    case '/': r = mul([simp(e.a[0]), pow(simp(e.a[1]), N(-1))]); break;
    case '^': r = pow(simp(e.a[0]), simp(e.a[1])); break;
    case 'f': r = func(e.n, e.a.map(simp)); break;
    default: r = { ...e, _k: undefined, _s: 0, a: e.a.map(simp) };
  }
  if (r.t !== 'n') r._s = 1; return r;
}
function expand(e) {
  e = simp(e); if (!e.a) return e;
  if (e.t === '+') return add(e.a.map(expand));
  if (e.t === '^') { const b = expand(e.a[0]), x = expand(e.a[1]); if (b.t === '+' && isInt(x) && x.p > 1 && x.p <= 12) { let r = b; for (let i = 1; i < x.p; i++) r = cross(r, b); return r; } return simp(P(b, x)); }
  if (e.t === '*') { let r = N(1); for (const k of e.a) r = cross(r, expand(k)); return r; }
  return simp({ ...e, _k: undefined, _s: 0, a: e.a.map(expand) });
}
const cross = (a, b) => a.t === '+' || b.t === '+' ? add((a.t === '+' ? a.a : [a]).flatMap(i => (b.t === '+' ? b.a : [b]).map(j => mul([i, j])))) : mul([a, b]);

/* ---------- number evaluation (real, complex, lists, matrices) ---------- */
const cx = (re, im) => im === 0 ? re : { re, im }, Re = z => typeof z === 'number' ? z : z.re, Im = z => typeof z === 'number' ? 0 : z.im;
const isR = z => typeof z === 'number';
const C = {
  add: (a, b) => isR(a) && isR(b) ? a + b : cx(Re(a) + Re(b), Im(a) + Im(b)), sub: (a, b) => isR(a) && isR(b) ? a - b : cx(Re(a) - Re(b), Im(a) - Im(b)),
  mul: (a, b) => isR(a) && isR(b) ? a * b : cx(Re(a) * Re(b) - Im(a) * Im(b), Re(a) * Im(b) + Im(a) * Re(b)),
  div: (a, b) => { if (isR(a) && isR(b)) return a / b; const d = Re(b) ** 2 + Im(b) ** 2; return cx((Re(a) * Re(b) + Im(a) * Im(b)) / d, (Im(a) * Re(b) - Re(a) * Im(b)) / d); },
  abs: z => isR(z) ? Math.abs(z) : Math.hypot(z.re, z.im), arg: z => Math.atan2(Im(z), Re(z)),
  exp: z => isR(z) ? Math.exp(z) : cx(Math.exp(z.re) * Math.cos(z.im), Math.exp(z.re) * Math.sin(z.im)),
  ln: z => isR(z) && z >= 0 ? Math.log(z) : cx(Math.log(C.abs(z)), C.arg(z)),
  pow: (a, b) => { if (isR(a) && isR(b)) { if (a >= 0 || Number.isInteger(b)) return a ** b; } if (C.abs(a) === 0) return 0; if (isR(b) && Number.isInteger(b) && Math.abs(b) < 64) { let r = 1; for (let i = 0; i < Math.abs(b); i++) r = C.mul(r, a); return b < 0 ? C.div(1, r) : r; } const r = C.exp(C.mul(b, C.ln(a))); return !isR(r) && Math.abs(r.im) < 1e-15 * Math.abs(r.re) ? r.re : !isR(r) && Math.abs(r.re) < 1e-15 * Math.abs(r.im) ? cx(0, r.im) : r; }
};
const I1 = { re: 0, im: 1 };
function lgamma(x) { const g = [676.5203681218851, -1259.1392167224028, 771.32342877765313, -176.61502916214059, 12.507343278686905, -.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7]; if (x < .5) return Math.log(Math.PI / Math.abs(Math.sin(Math.PI * x))) - lgamma(1 - x); x--; let a = .99999999999980993; const t = x + 7.5; g.forEach((c, i) => a += c / (x + i + 1)); return .5 * Math.log(2 * Math.PI) + (x + .5) * Math.log(t) - t + Math.log(a); }
const gammaf = x => { if (Number.isInteger(x)) { if (x <= 0) return NaN; if (x < 171) { let r = 1; for (let i = 2; i < x; i++) r *= i; return r; } return Infinity; } const s = x > 0 ? 1 : Math.floor(x) % 2 ? -1 : 1; return s * Math.exp(lgamma(x)); };
const R = {
  sin: Math.sin, cos: Math.cos, tan: x => Math.abs(Math.cos(x)) < 1e-15 ? Infinity : Math.tan(x), sec: x => 1 / Math.cos(x), csc: x => 1 / Math.sin(x), cot: x => 1 / Math.tan(x), asin: Math.asin, acos: Math.acos, atan: Math.atan,
  asec: x => Math.acos(1 / x), acsc: x => Math.asin(1 / x), acot: x => Math.PI / 2 - Math.atan(x), sinh: Math.sinh, cosh: Math.cosh, tanh: Math.tanh, sech: x => 1 / Math.cosh(x), csch: x => 1 / Math.sinh(x), coth: x => 1 / Math.tanh(x),
  asinh: Math.asinh, acosh: Math.acosh, atanh: Math.atanh, ln: Math.log, log: (x, b) => b === undefined ? Math.log10(x) : Math.log(x) / Math.log(b), log2: Math.log2, sqrt: Math.sqrt, cbrt: Math.cbrt, exp: Math.exp, abs: Math.abs, sign: Math.sign, floor: Math.floor, ceil: Math.ceil, round: (x, d = 0) => Math.round(x * 10 ** d) / 10 ** d,
  fact: x => gammaf(x + 1), gamma: gammaf, re: x => x, im: () => 0, arg: x => x < 0 ? Math.PI : 0, conj: x => x, u: x => x >= 0 ? 1 : 0,
  erf: x => { if (Math.abs(x) > 6) return Math.sign(x); if (Math.abs(x) < 2.5) { let s = x, t = x; for (let k = 1; k < 80; k++) { t *= -x * x / k; s += t / (2 * k + 1); } return 2 / Math.sqrt(Math.PI) * s; } const a = Math.abs(x); let f = 0; for (let k = 60; k > 0; k--) f = k / 2 / (a + f); return Math.sign(x) * (1 - Math.exp(-a * a) / Math.sqrt(Math.PI) / (a + f)); },
  nCr: (n, r) => { if (r < 0 || r > n) return 0; r = Math.min(r, n - r); let v = 1; for (let k = 1; k <= r; k++) v = v * (n - r + k) / k; return Math.round(v) || v; }, nPr: (n, r) => { let v = 1; for (let k = 0; k < r; k++) v *= n - k; return v; },
  gcd: (a, b) => gcd(a, b), lcm: (a, b) => Math.abs(a * b) / gcd(a, b), mod: (a, b) => ((a % b) + b) % b, root: (n, x) => x < 0 && n % 2 ? -((-x) ** (1 / n)) : x ** (1 / n), hypot: Math.hypot, par: (...a) => 1 / a.reduce((s, k) => s + 1 / k, 0),
  lt: (a, b) => +(a < b), gt: (a, b) => +(a > b), le: (a, b) => +(a <= b), ge: (a, b) => +(a >= b), eq: (a, b) => +(Math.abs(a - b) < 1e-12), ne: (a, b) => +(Math.abs(a - b) >= 1e-12), and: (a, b) => +(!!a && !!b), or: (a, b) => +(!!a || !!b), not: a => +!a,
  deg: x => x * 180 / Math.PI, rad: x => x * Math.PI / 180, dB: x => 20 * Math.log10(Math.abs(x)), rand: () => Math.random()
};
const Cf = { exp: C.exp, ln: C.ln, sqrt: z => C.pow(z, .5), log: z => C.div(C.ln(z), Math.LN10), log2: z => C.div(C.ln(z), Math.LN2), abs: C.abs, arg: C.arg, re: Re, im: Im, conj: z => cx(Re(z), -Im(z)), cbrt: z => C.pow(z, 1 / 3) };
const eiz = z => [C.exp(C.mul(I1, z)), C.exp(C.mul({ re: 0, im: -1 }, z))];
Cf.sin = z => { const [p, m] = eiz(z); return C.div(C.sub(p, m), { re: 0, im: 2 }); }; Cf.cos = z => { const [p, m] = eiz(z); return C.div(C.add(p, m), 2); }; Cf.tan = z => C.div(Cf.sin(z), Cf.cos(z));
Cf.sinh = z => C.div(C.sub(C.exp(z), C.exp(C.mul(-1, z))), 2); Cf.cosh = z => C.div(C.add(C.exp(z), C.exp(C.mul(-1, z))), 2); Cf.tanh = z => C.div(Cf.sinh(z), Cf.cosh(z));
Cf.asin = z => C.mul({ re: 0, im: -1 }, C.ln(C.add(C.mul(I1, z), C.pow(C.sub(1, C.mul(z, z)), .5)))); Cf.acos = z => C.sub(Math.PI / 2, Cf.asin(z)); Cf.atan = z => C.mul({ re: 0, im: .5 }, C.sub(C.ln(C.sub(1, C.mul(I1, z))), C.ln(C.add(1, C.mul(I1, z)))));
Cf.acosh = z => C.ln(C.add(z, C.mul(C.pow(C.add(z, 1), .5), C.pow(C.sub(z, 1), .5)))); Cf.asinh = z => C.ln(C.add(z, C.pow(C.add(C.mul(z, z), 1), .5))); Cf.atanh = z => C.mul(.5, C.ln(C.div(C.add(1, z), C.sub(1, z))));
for (const [r, f] of [['sec', 'cos'], ['csc', 'sin'], ['cot', 'tan'], ['sech', 'cosh'], ['csch', 'sinh'], ['coth', 'tanh']]) Cf[r] = z => C.div(1, Cf[f](z));
const CONST = { pi: Math.PI, e: Math.E, inf: Infinity }, TRIG = new Set(['sin', 'cos', 'tan', 'sec', 'csc', 'cot']), ATRIG = new Set(['asin', 'acos', 'atan', 'asec', 'acsc', 'acot', 'arg']);
const ANG = { deg: false };
const LISTF = {}; /* list functions are registered by numeric.js */
const lift = (f, a, b) => Array.isArray(a) ? a.map((k, i) => lift(f, k, Array.isArray(b) ? b[i] : b)) : Array.isArray(b) ? b.map(k => lift(f, a, k)) : f(a, b);
function times(a, b) {
  if (Array.isArray(a) && Array.isArray(b)) {
    if (Array.isArray(a[0])) { const v = !Array.isArray(b[0]), B = v ? b.map(k => [k]) : b; if (a[0].length !== B.length) throw Error(`Matrix sizes do not match: ${a.length}×${a[0].length} times ${B.length}×${B[0].length}`); const r = a.map(w => B[0].map((_, j) => w.reduce((s, k, i) => C.add(s, C.mul(k, B[i][j])), 0))); return v ? r.map(k => k[0]) : r; }
  }
  return lift(C.mul, a, b);
}
function evalN(e, env = {}) {
  const ev = k => evalN(k, env);
  switch (e.t) {
    case 'n': return e.p / e.q;
    case 's': if (Object.hasOwn(env, e.n)) return env[e.n]; if (e.n === 'i' || e.n === 'j') return I1; if (e.n in CONST) return CONST[e.n]; throw Error(`"${e.n}" has no value yet`);
    case '+': return e.a.map(ev).reduce((a, b) => lift(C.add, a, b)); case '*': return e.a.map(ev).reduce(times);
    case '/': return lift(C.div, ev(e.a[0]), ev(e.a[1]));
    case '^': { const b = ev(e.a[0]), x = ev(e.a[1]); if (Array.isArray(b) && Array.isArray(b[0]) && Number.isInteger(x)) { let r = b; if (x < 0) return times(LISTF.inv(b), evalN(P(S('_m'), N(-x - 1)), { _m: b })); if (x === 0) return b.map((_, i) => b.map((_, j) => +(i === j))); for (let k = 1; k < x; k++) r = times(r, b); return r; } return lift(C.pow, b, x); }
    case 'l': return e.a.map(ev);
    case 'ix': { const l = ev(e.a[0]), k = ev(e.a[1]); if (!Array.isArray(l) || l[k - 1] === undefined) throw Error(`There is no item ${num(k)} in that list (counting starts at 1)`); return l[k - 1]; }
  }
  const n = e.n;
  if (env.$fn && env.$fn[n]) return env.$fn[n](...e.a.map(ev));
  if (n === 'and') return +(!!ev(e.a[0]) && !!ev(e.a[1])); if (n === 'or') return +(!!ev(e.a[0]) || !!ev(e.a[1]));
  if (['sum', 'prod', 'int'].includes(n) && e.a.length === 4) {
    const x = e.a[1].n, a = ev(e.a[2]), b = ev(e.a[3]), g = v => evalN(e.a[0], { ...env, [x]: v });
    if (n === 'int') return quad(v => { const r = g(v); return isR(r) ? r : r.re; }, a, b);
    if (!(b - a < 1e6)) throw Error('That sum has too many terms'); let r = n === 'sum' ? 0 : 1; for (let k = a; k <= b + 1e-9; k++) r = n === 'sum' ? C.add(r, g(k)) : C.mul(r, g(k)); return r;
  }
  if (n === 'diff' && e.a.length === 3) return evalN(diff(e.a[0], e.a[1].n), { ...env, [e.a[1].n]: ev(e.a[2]) });
  const a = e.a.map(ev);
  if (LISTF[n] && (Array.isArray(a[0]) || !R[n])) return LISTF[n](...a);
  if (n === 'min' || n === 'max') return Math[n](...a.flat(9).map(Re));
  const one = (...z) => {
    if (ANG.deg && TRIG.has(n)) z[0] = C.mul(z[0], Math.PI / 180); let r;
    if (z.every(isR) && (r = R[n](...z), !Number.isNaN(r) || !Cf[n])) { if (TRIG.has(n) && Math.abs(r) < 1.3e-16) r = 0; }
    else if (Cf[n]) r = Cf[n](...z); else throw Error(`${n} works with real numbers only`);
    return ANG.deg && ATRIG.has(n) ? C.mul(r, 180 / Math.PI) : r;
  };
  if (!R[n] && !Cf[n]) throw Error(`I do not know the function "${n}"`); if (!a.length && n !== 'rand') throw Error(`${n} needs a value in brackets`);
  return a.some(Array.isArray) && a.length === 1 ? (function g(v) { return Array.isArray(v) ? v.map(g) : one(v); })(a[0]) : one(...a);
}
/* fast real-number function: comp(tree,['x','y'])(1,2) */
function comp(e, vars, k = {}) {
  const g = e => {
    switch (e.t) {
      case 'n': { const v = e.p / e.q; return () => v; }
      case 's': { const i = vars.indexOf(e.n); if (i >= 0) return a => a[i]; const v = e.n in k ? k[e.n] : CONST[e.n]; if (v === undefined) throw Error(`"${e.n}" has no value yet`); return () => v; }
      case '+': { const f = e.a.map(g); return f.length === 2 ? a => f[0](a) + f[1](a) : a => { let s = 0; for (const h of f) s += h(a); return s; }; }
      case '*': { const f = e.a.map(g); return f.length === 2 ? a => f[0](a) * f[1](a) : a => { let s = 1; for (const h of f) s *= h(a); return s; }; }
      case '/': { const [p, q] = e.a.map(g); return a => p(a) / q(a); }
      case '^': { const [b, x] = e.a.map(g), r = isN(e.a[1]) && e.a[1].q % 2 === 1 && e.a[1].q > 1 ? e.a[1] : null; return r ? a => { const v = b(a); return v < 0 ? (r.p % 2 ? -1 : 1) * (-v) ** (r.p / r.q) : v ** (r.p / r.q); } : a => b(a) ** x(a); }
      case 'f': { if (!R[e.n] && e.n !== 'min' && e.n !== 'max') { return a => { const o = { ...k }; vars.forEach((v, i) => o[v] = a[i]); return Re(evalN(e, o)); }; } const h = R[e.n] || Math[e.n], f = e.a.map(g); return f.length === 1 ? (([p]) => a => h(p(a)))(f) : a => h(...f.map(q => q(a))); }
    } throw Error('Use a single expression here');
  }; const f = g(e); return (...a) => f(a);
}
function quad(f, a, b, tol = 1e-10) {
  if (a === b) return 0; if (a > b) return -quad(f, b, a, tol);
  if (!isFinite(a) || !isFinite(b)) { if (!isFinite(a) && !isFinite(b)) return quad(f, a, 0, tol) + quad(f, 0, b, tol); if (isFinite(a)) return quad(t => { const r = f(a + t / (1 - t)) / (1 - t) ** 2; return isFinite(r) ? r : 0; }, 0, 1, tol); return quad(t => f(-t), -b, Infinity, tol); }
  /* tanh-sinh: copes with end-point singularities */
  const c = (a + b) / 2, d = (b - a) / 2; let h = 1, last = NaN, s = 0;
  const ev = t => { const u = Math.PI / 2 * Math.sinh(t), x = Math.tanh(u), w = Math.PI / 2 * Math.cosh(t) / Math.cosh(u) ** 2; if (w < 1e-300) return 0; const gap = d / (Math.exp(Math.abs(u)) * Math.cosh(u)); const X = t > 0 ? b - gap : a + gap; if (X <= a || X >= b) return 0; const v = f(Math.abs(x) < .5 ? c + d * x : X); return isFinite(v) ? v * w : 0; };
  s = ev(0); for (let k = 1; k <= 4; k++) s += ev(k) + ev(-k);
  for (let l = 0; l < 10; l++) { h /= 2; for (let k = h; k <= 4.2; k += 2 * h) s += ev(k) + ev(-k); const v = s * h * d; if (l > 2 && Math.abs(v - last) <= tol * Math.max(1e-6, Math.abs(v))) return Math.abs(v) < 1e-14 ? 0 : v; last = v; } return last;
}

/* ---------- derivatives with steps ---------- */
const DF = { sin: x => F('cos', x), cos: x => NEG(F('sin', x)), tan: x => P(F('sec', x), N(2)), sec: x => M(F('sec', x), F('tan', x)), csc: x => NEG(M(F('csc', x), F('cot', x))), cot: x => NEG(P(F('csc', x), N(2))), asin: x => P(A(N(1), NEG(P(x, N(2)))), N(-1, 2)), acos: x => NEG(P(A(N(1), NEG(P(x, N(2)))), N(-1, 2))), atan: x => P(A(N(1), P(x, N(2))), N(-1)), acot: x => NEG(P(A(N(1), P(x, N(2))), N(-1))), asec: x => P(M(F('abs', x), P(A(P(x, N(2)), N(-1)), HALF)), N(-1)), acsc: x => NEG(P(M(F('abs', x), P(A(P(x, N(2)), N(-1)), HALF)), N(-1))), sinh: x => F('cosh', x), cosh: x => F('sinh', x), tanh: x => P(F('sech', x), N(2)), sech: x => NEG(M(F('sech', x), F('tanh', x))), csch: x => NEG(M(F('csch', x), F('coth', x))), coth: x => NEG(P(F('csch', x), N(2))), asinh: x => P(A(P(x, N(2)), N(1)), N(-1, 2)), acosh: x => P(A(P(x, N(2)), N(-1)), N(-1, 2)), atanh: x => P(A(N(1), NEG(P(x, N(2)))), N(-1)), ln: x => P(x, N(-1)), log: x => P(M(x, F('ln', N(10))), N(-1)), log2: x => P(M(x, F('ln', N(2))), N(-1)), abs: x => F('sign', x), erf: x => M(N(2), P(PI, N(-1, 2)), P(E, NEG(P(x, N(2))))), sign: () => N(0), u: () => N(0), floor: () => N(0), ceil: () => N(0) };
function diff(e, x, L) {
  e = simp(e); if (!has(e, x)) return N(0); if (e.t === 's') return N(1);
  const say = (why, r, ...mid) => { r = simp(r); L && L.push([why, math(DD(x, e), ...mid.flatMap(m => ['=', m]), '=', r)]); return r; };
  if (e.t === '+') { const r = e.a.map(k => diff(k, x, L)); return say('Sum rule: differentiate each term, then add', A(...r)); }
  if (e.t === '*') {
    const c = e.a.filter(k => !has(k, x)), v = e.a.filter(k => has(k, x));
    if (v.length === 1) { const d = diff(v[0], x, L); return say('Constant multiple rule: the constant stays, times the derivative', M(...c, d)); }
    const u = v[0], w = simp(M(...v.slice(1))), du = diff(u, x, L), dw = diff(w, x, L);
    return say("Product rule: (u·v)′ = u′·v + u·v′", M(...c, A(M(du, w), M(u, dw))), row(mt('with u = ') + mml(u) + mt(', v = ') + mml(w)));
  }
  if (e.t === '^') {
    const [b, n] = e.a;
    if (!has(n, x)) { if (b.t === 's') return say(is(n, .5) ? 'Power rule with n = 1/2 (a square root)' : 'Power rule: bring the power down, then subtract 1 from it', M(n, P(b, A(n, N(-1))))); const d = diff(b, x, L); return say('Chain rule with the power rule: n·uⁿ⁻¹·u′', M(n, P(b, A(n, N(-1))), d)); }
    if (!has(b, x)) { const d = diff(n, x, L); return say(b.n === 'e' ? 'Exponential rule: (eᵘ)′ = eᵘ·u′' : 'Exponential rule: (aᵘ)′ = aᵘ·ln a·u′', M(e, F('ln', b), d)); }
    const g = simp(M(n, F('ln', b))), d = diff(g, x, L); return say('Logarithmic differentiation: write uᵛ as e^(v ln u)', M(e, d));
  }
  if (e.t === 'f') {
    const a = e.a[0]; if (e.n === 'ln' && a.t === 'f' && a.n === 'abs') { const d = diff(a.a[0], x, L); return say('Logarithm rule: (ln|u|)′ = u′ / u', D(d, a.a[0])); }
    if (!DF[e.n]) throw Error(`I cannot differentiate ${e.n}`); const o = DF[e.n](a); if (a.t === 's') return say('Standard derivative', o);
    const d = diff(a, x, L); return say('Chain rule: derivative of the outside, times derivative of the inside', M(o, d));
  }
  throw Error('I cannot differentiate that');
}

/* ---------- polynomials with exact number coefficients (index = power) ---------- */
const Q = { z: N(0), o: N(1), add: nadd, mul: nmul, neg: a => N(-a.p, a.q), div: (a, b) => Number.isInteger(b.p) ? N(a.p * b.q, a.q * b.p) : N(val(a) / val(b)) };
const zer = a => Math.abs(val(a)) < 1e-12;
const poly = {
  trim: a => { a = a.slice(); while (a.length > 1 && zer(a[a.length - 1])) a.pop(); return a; },
  add: (a, b) => poly.trim(Array.from({ length: Math.max(a.length, b.length) }, (_, i) => nadd(a[i] || Q.z, b[i] || Q.z))),
  mul: (a, b) => { const r = Array(a.length + b.length - 1).fill(Q.z); a.forEach((p, i) => b.forEach((q, j) => r[i + j] = nadd(r[i + j], nmul(p, q)))); return poly.trim(r); },
  scale: (a, k) => a.map(c => nmul(c, k)),
  div: (a, b) => { a = poly.trim(a); b = poly.trim(b); const q = Array(Math.max(1, a.length - b.length + 1)).fill(Q.z); while (a.length >= b.length && !(a.length === 1 && zer(a[0]))) { const k = Q.div(a[a.length - 1], b[b.length - 1]), s = a.length - b.length; q[s] = k; a = a.map((c, i) => i >= s ? nadd(c, Q.neg(nmul(k, b[i - s]))) : c); a.pop(); if (!a.length) a = [Q.z]; a = poly.trim(a); if (b.length === 1 && a.length === 1 && zer(a[0])) break; } return [poly.trim(q), a]; },
  gcd: (a, b) => { while (!(b.length === 1 && zer(b[0]))) [a, b] = [b, poly.div(a, b)[1]]; return poly.scale(a, Q.div(Q.o, a[a.length - 1])); },
  ast: (a, x) => simp(A(...a.map((c, i) => M(c, P(S(x), N(i)))))), at: (a, r) => a.reduceRight((s, c) => nadd(nmul(s, r), c), Q.z)
};
function toRat(e, x) { /* [numerator, denominator] or null */
  if (isN(e)) return [[e], [Q.o]]; if (e.t === 's') return e.n === x ? [[Q.z, Q.o], [Q.o]] : null;
  if (e.t === '+') { let n = [Q.z], d = [Q.o]; for (const k of e.a) { const r = toRat(k, x); if (!r) return null; if (JSON.stringify(r[1]) === JSON.stringify(d)) n = poly.add(n, r[0]); else { n = poly.add(poly.mul(n, r[1]), poly.mul(r[0], d)); d = poly.mul(d, r[1]); } } if (d.length > 24) return null; return [n, d]; }
  if (e.t === '*') { let n = [Q.o], d = [Q.o]; for (const k of e.a) { const r = toRat(k, x); if (!r) return null; n = poly.mul(n, r[0]); d = poly.mul(d, r[1]); } return n.length + d.length > 40 ? null : [n, d]; }
  if (e.t === '^' && isInt(e.a[1]) && Math.abs(e.a[1].p) < 16) { const r = toRat(e.a[0], x); if (!r) return null; let n = [Q.o], d = [Q.o]; for (let i = 0; i < Math.abs(e.a[1].p); i++) { n = poly.mul(n, r[0]); d = poly.mul(d, r[1]); } return e.a[1].p < 0 ? [d, n] : [n, d]; }
  return null;
}
const lowest = r => { const g = poly.gcd(r[0], r[1]); if (g.length > 1) r = [poly.div(r[0], g)[0], poly.div(r[1], g)[0]]; const k = Q.div(Q.o, r[1][r[1].length - 1]); return [poly.scale(r[0], k), poly.scale(r[1], k)]; };
/* symbolic coefficients of a polynomial in x, or null */
function coeffs(e, x) {
  e = expand(e); const c = []; for (const t of e.t === '+' ? e.a : [e]) { let d = 0; const r = []; for (const f of t.t === '*' ? t.a : [t]) { if (!has(f, x)) r.push(f); else if (f.t === 's') d += 1; else if (f.t === '^' && f.a[0].t === 's' && isInt(f.a[1]) && f.a[1].p > 0) d += f.a[1].p; else return null; } if (d > 60) return null; (c[d] = c[d] || []).push(M(...r)); }
  return Array.from(c, k => k ? simp(A(...k)) : N(0));
}
/* all complex roots of numeric polynomial (Durand–Kerner + polish) */
function roots(c) {
  c = c.slice(); while (c.length && Math.abs(c[c.length - 1]) === 0) c.pop(); const n = c.length - 1; if (n < 1) return []; const out = []; let k0 = 0; while (c[k0] === 0) { out.push(0); k0++; } const a = c.slice(k0).map(k => k / c[n]), m = a.length - 1; if (!m) return out;
  if (m === 1) return [...out, -a[0]];
  if (m === 2) { const d = a[1] ** 2 - 4 * a[0]; if (d >= 0) { const q = -.5 * (a[1] + (a[1] < 0 ? -1 : 1) * Math.sqrt(d)); return [...out, q, q ? a[0] / q : 0].sort((x, y) => x - y); } return [...out, cx(-a[1] / 2, Math.sqrt(-d) / 2), cx(-a[1] / 2, -Math.sqrt(-d) / 2)]; }
  const rad = 1 + Math.max(...a.slice(0, m).map(Math.abs)), sc = Math.min(rad, Math.pow(Math.abs(a[0]), 1 / m) * 1.5 || 1); let z = Array.from({ length: m }, (_, i) => ({ re: sc * Math.cos(2 * Math.PI * i / m + .4), im: sc * Math.sin(2 * Math.PI * i / m + .4) }));
  const f = z => a.reduceRight((s, k) => C.add(C.mul(s, z), k), 0);
  for (let it = 0; it < 800; it++) { let mx = 0; z = z.map((p, i) => { let d = 1; z.forEach((q, j) => { if (i !== j) d = C.mul(d, C.sub(p, q)); }); const s = C.div(f(p), d); if (!isFinite(C.abs(s))) return C.add(p, { re: 1e-4, im: 1e-4 }); mx = Math.max(mx, C.abs(s) / (1 + C.abs(p))); return C.sub(p, s); }); if (mx < 1e-15) break; }
  const t = 1e-7; return [...out, ...z.map(p => { const s = 1 + C.abs(p); let r = Re(p), i = Im(p); if (Math.abs(i) < t * s) { const g = f(r); if (Math.abs(Re(g)) < 1e-6 * s ** m) i = 0; } if (Math.abs(r) < 1e-12 * s) r = 0; if (i === 0 && Math.abs(Re(f(Math.round(r)))) < 1e-9 && Math.abs(r - Math.round(r)) < 1e-4) r = Math.round(r); return cx(r, i); })].sort((p, q) => Re(p) - Re(q) || Im(q) - Im(p));
}
/* factor over the reals: [{c:[...],m}] with c linear or quadratic, monic */
function factorReal(p) {
  p = poly.scale(p, Q.div(Q.o, p[p.length - 1])); const out = []; const push = c => { const s = JSON.stringify(c), o = out.find(k => k.s === s); o ? o.m++ : out.push({ c, m: 1, s }); };
  let guard = 0; while (p.length > 1 && guard++ < 30) {
    if (p.length === 2) { push(p); break; } let hit = false;
    for (const r of roots(p.map(val))) if (isR(r)) { const q = nice(r, 1e-5, 400); if (Number.isInteger(q.p) && zer(poly.at(p, q)) && Math.abs(val(poly.at(p, q))) < 1e-14) { const f = [Q.neg(q), Q.o]; push(f); p = poly.div(p, f)[0]; hit = true; break; } }
    if (hit) continue; if (p.length === 3) { push(p); break; }
    const rs = roots(p.map(val)).filter(r => !isR(r) && r.im > 0); for (const r of rs) { const f = [nice(r.re ** 2 + r.im ** 2, 1e-5, 400), nice(-2 * r.re, 1e-5, 400), Q.o], [q, rem] = poly.div(p, f); if (f.every(k => Number.isInteger(k.p)) && rem.every(k => val(k) === 0)) { push(f); p = q; hit = true; break; } }
    if (hit) continue; const all = roots(p.map(val)); /* no exact factor: use decimals */
    for (const r of all) if (isR(r)) push([N(-r), Q.o]); else if (r.im > 0) push([N(r.re ** 2 + r.im ** 2), N(-2 * r.re), Q.o]); p = [Q.o];
  } return out;
}
function solveLin(Am, b) { /* exact Gaussian elimination */
  const n = Am.length, m = Am.map((r, i) => [...r, b[i]]); for (let c = 0; c < n; c++) { let p = c; for (let r = c; r < n; r++) if (Math.abs(val(m[r][c])) > Math.abs(val(m[p][c]))) p = r; if (zer(m[p][c])) return null;[m[c], m[p]] = [m[p], m[c]]; const k = m[c][c]; m[c] = m[c].map(v => Q.div(v, k)); for (let r = 0; r < n; r++) if (r !== c && !zer(m[r][c])) { const f = m[r][c]; m[r] = m[r].map((v, j) => nadd(v, Q.neg(nmul(f, m[c][j])))); } } return m.map(r => r[n]);
}
/* partial fractions: {q: polynomial part, parts:[{c,k,A:[coeffs]}]} */
function apart(n, d) {
  [n, d] = lowest([n, d]); const [q, r] = poly.div(n, d); if (d.length === 1) return { q, parts: [], n, d }; const fs = factorReal(d), un = []; fs.forEach(f => { for (let k = 1; k <= f.m; k++) for (let j = 0; j < f.c.length - 1; j++) un.push({ f, k, j }); });
  const deg = d.length - 1, cols = un.map(({ f, k, j }) => { let p = [Q.o]; fs.forEach(g => { const m = g === f ? g.m - k : g.m; for (let i = 0; i < m; i++) p = poly.mul(p, g.c); }); return poly.mul(p, j ? [Q.z, Q.o] : [Q.o]); });
  const sol = solveLin(Array.from({ length: deg }, (_, i) => cols.map(c => c[i] || Q.z)), Array.from({ length: deg }, (_, i) => r[i] || Q.z)); if (!sol) return null; const parts = []; un.forEach(({ f, k, j }, i) => { let o = parts.find(p => p.f === f && p.k === k); if (!o) parts.push(o = { f, c: f.c, k, A: [] }); o.A[j] = sol[i]; }); return { q, parts, n, d };
}
const partAst = (p, x) => simp(M(poly.ast(p.A, x), P(poly.ast(p.c, x), N(-p.k))));

/* ---------- integration ---------- */
const linear = (e, x) => { const c = coeffs(e, x); return c && c.length === 2 ? { a: c[1], b: c[0] } : null; };
const quadr = (e, x) => { const c = coeffs(e, x); return c && c.length === 3 ? c : null; };
const signOf = e => { const o = {}; syms(e).forEach((s, i) => o[s] = 1.37 + s.charCodeAt(0) % 7 * .21); try { const v = evalN(e, o); return isR(v) ? Math.abs(v) < 1e-12 ? 0 : Math.sign(v) : NaN; } catch { return NaN; } };
const lnabs = u => F('ln', u.t === '^' && u.a[0].n === 'e' ? u : F('abs', u));
const CLS = { I: 'Inverse trig', L: 'Logarithm', A: 'Algebraic', T: 'Trigonometric', E: 'Exponential' };
function ilate(f, x) { if (f.t === '^') { if (!has(f.a[0], x)) return 'E'; if (has(f.a[1], x)) return 'E'; const c = ilate(f.a[0], x); return c; } if (f.t === 'f') { if (/^a(sin|cos|tan|sec|csc|cot)/.test(f.n)) return 'I'; if (['ln', 'log', 'log2'].includes(f.n)) return 'L'; if (/^(sin|cos|tan|sec|csc|cot)/.test(f.n) || ['sech', 'csch'].includes(f.n)) return 'T'; return 'X'; } return f.t === 's' ? 'A' : f.a.some(k => has(k, x) && ilate(k, x) !== 'A') && f.t === '+' ? 'X' : 'A'; }
function tableInt(f, x) {
  const [b, n] = f.t === '^' ? f.a : [f, N(1)]; let l, c;
  if (!has(n, x)) {
    if (f.t === 's') return ['Power rule: add 1 to the power, divide by the new power', M(HALF, P(f, N(2)))];
    if ((l = linear(b, x)) && b.t !== 'f') return is(n, -1) ? [b.t === 's' ? 'Standard integral: ∫ 1/x dx = ln|x|' : 'Standard integral: ∫ 1/(ax+b) dx = (1/a) ln|ax+b|', M(P(l.a, N(-1)), lnabs(b))] : [b.t === 's' ? 'Power rule: add 1 to the power, divide by the new power' : 'Power rule for (ax+b)ⁿ: add 1, divide by the new power and by a', M(P(M(l.a, A(n, N(1))), N(-1)), P(b, A(n, N(1))))];
    if (b.t === 'f' && b.a.length === 1 && (l = linear(b.a[0], x)) && isN(n)) {
      const u = b.a[0], k = P(l.a, N(-1)), nm = b.n + (is(n, 1) ? '' : '^' + num(val(n))), g = (r) => ['Standard integral of ' + b.n + (is(n, 1) ? '' : ' to the power ' + num(val(n))), M(k, r)];
      const T = { sin: () => NEG(F('cos', u)), cos: () => F('sin', u), tan: () => NEG(lnabs(F('cos', u))), cot: () => lnabs(F('sin', u)), sec: () => lnabs(A(F('sec', u), F('tan', u))), csc: () => NEG(lnabs(A(F('csc', u), F('cot', u)))), sinh: () => F('cosh', u), cosh: () => F('sinh', u), tanh: () => F('ln', F('cosh', u)), coth: () => lnabs(F('sinh', u)), 'sec^2': () => F('tan', u), 'csc^2': () => NEG(F('cot', u)), 'sech^2': () => F('tanh', u), 'csch^2': () => NEG(F('coth', u)), 'cos^-2': () => F('tan', u), 'sin^-2': () => NEG(F('cot', u)), 'cosh^-2': () => F('tanh', u), 'cos^-1': () => lnabs(A(F('sec', u), F('tan', u))), 'sin^-1': () => NEG(lnabs(A(F('csc', u), F('cot', u)))), 'tan^2': () => A(F('tan', u), NEG(u)), 'cot^2': () => A(NEG(F('cot', u)), NEG(u)), 'tan^-1': () => lnabs(F('sin', u)), sech: () => F('atan', F('sinh', u)), 'cosh^-1': () => F('atan', F('sinh', u)) };
      if (T[nm]) return g(T[nm]());
    }
    if (isN(n) && (c = quadr(b, x))) {
      const [c0, b1, a] = c, disc = simp(expand(A(M(N(4), a, c0), NEG(P(b1, N(2)))))), sg = signOf(disc), t = A(M(N(2), a, S(x)), b1), sa = signOf(a), rd = simp(P(disc, HALF)), rn = simp(P(NEG(disc), HALF)), ir = P(b, HALF);
      if (is(n, -1)) { if (sg > 0) return ['Standard integral giving tan⁻¹ (complete the square)', M(N(2), P(rd, N(-1)), F('atan', D(t, rd)))]; if (sg < 0) return ['Standard integral giving a logarithm (difference of squares)', M(P(rn, N(-1)), lnabs(D(A(t, NEG(rn)), A(t, rn))))]; if (sg === 0) return ['Perfect square: use the power rule', M(N(-2), P(t, N(-1)))]; }
      const root1 = () => sa < 0 ? M(P(simp(P(NEG(a), HALF)), N(-1)), F('asin', D(NEG(t), rn))) : M(P(a, N(-1, 2)), lnabs(A(M(N(2), P(a, HALF), ir), t)));
      if (is(n, -.5) && sg !== 0) return [sa < 0 ? 'Standard integral giving sin⁻¹' : 'Standard integral ∫ 1/√(ax²+bx+c) dx', root1()];
      if (is(n, .5) && sg !== 0) return ['Standard integral ∫ √(ax²+bx+c) dx', A(M(t, ir, P(M(N(4), a), N(-1))), M(disc, P(M(N(8), a), N(-1)), root1()))];
      if (is(n, -1.5) && sg !== 0) return ['Standard integral ∫ (ax²+bx+c)^(−3/2) dx', M(N(2), t, P(M(disc, ir), N(-1)))];
    }
  } else if (!has(b, x)) {
    if ((l = linear(n, x))) return [b.n === 'e' ? 'Exponential rule: ∫ e^(ax+b) dx = (1/a) e^(ax+b)' : 'Exponential rule: ∫ aˣ dx = aˣ / ln a', M(f, P(M(l.a, F('ln', b)), N(-1)))];
    if (b.n === 'e' && (c = quadr(n, x)) && signOf(c[2]) < 0) { const a = simp(NEG(c[2])), s = simp(P(a, HALF)); return ['Gaussian integral: the answer uses the error function erf', M(HALF, P(PI, HALF), P(s, N(-1)), P(E, A(c[0], D(P(c[1], N(2)), M(N(4), a)))), F('erf', A(M(s, S(x)), NEG(D(c[1], M(N(2), s))))))]; }
  } return null;
}
/* replace g by symbol u inside e, also powers of g */
function swap(e, g, u) {
  if (same(e, g)) return S(u); if (!e.a) return e;
  if (e.t === '^') {
    if (g.t === '^' && same(e.a[0], g.a[0])) { const r = simp(expand(D(e.a[1], g.a[1]))); if (isInt(r)) return P(S(u), r); if (e.a[1].t === '+' && g.a[0].n === 'e') { const hit = e.a[1].a.map(k => simp(D(k, g.a[1]))); if (hit.some(isInt)) return M(...e.a[1].a.map((k, i) => isInt(hit[i]) ? P(S(u), hit[i]) : P(E, k))); } }
    if (g.t !== '^' && same(e.a[0], g)) return P(S(u), swap(e.a[1], g, u));
  }
  if (g.t === '+' && e.t === '+') { const d = simp(A(e, NEG(g))); if (size(d) < size(e)) return A(S(u), swap(d, g, u)); }
  return { ...e, _k: undefined, _s: 0, a: e.a.map(k => swap(k, g, u)) };
}
const Unames = ['u', 'v', 'w', 'p', 'q', 'r', 's1', 's2', 's3'];
function subexprs(e, x, out = []) { if (e.a && has(e, x)) { e.a.forEach(k => subexprs(k, x, out)); if (e.t === '^' || e.t === 'f' || e.t === '+') { if (!out.some(k => same(k, e))) out.push(e); } if (e.t === '^' && e.a[1].t === '*' && !out.some(k => same(k, e.a[1]))) out.push(e.a[1]); if (e.t === 'f' && e.a[0].t === '*' && !out.some(k => same(k, e.a[0]))) out.push(e.a[0]); } return out; }
function toSC(e, x) { if (!e.a) return e; const a = e.a.map(k => toSC(k, x)); if (e.t === 'f' && has(e, x)) { const s = F('sin', a[0]), c = F('cos', a[0]); const r = { tan: D(s, c), cot: D(c, s), sec: P(c, N(-1)), csc: P(s, N(-1)) }[e.n]; if (r) return r; } return { ...e, _k: undefined, _s: 0, a }; }
function integrate(f, x, L = [], ctx = { d: 0, stk: [], u: 0, t: Date.now() }) {
  f = simp(f); if (Date.now() - ctx.t > 2500 || ctx.d > 14 || size(f) > 220) return null; const mark = L.length, nx = { ...ctx, d: ctx.d + 1 };
  const say = (why, ...m) => L.push([why, math(...m)]), sx = S(x);
  const done = (r) => { r = simp(r); return r; };
  if (!has(f, x)) { say('Constant rule: ∫ k dx = k·x', INT(f, x), '=', simp(M(f, sx))); return simp(M(f, sx)); }
  if (f.t === '+') {
    say('Split the sum into separate integrals', INT(f, x), '=', ...f.a.flatMap((k, i) => { const neg = k.t === '*' && frac(k).g || (isN(k) && k.p < 0); return [...(i || neg ? [neg ? '−' : '+'] : []), INT(neg ? negated(k) : k, x)]; }));
    const r = []; for (const k of f.a) { const g = integrate(k, x, L, nx); if (!g) { L.length = mark; break; } r.push(g); } if (r.length === f.a.length) return done(A(...r));
  }
  if (f.t === '*') {
    const c = f.a.filter(k => !has(k, x)), v = simp(M(...f.a.filter(k => has(k, x))));
    if (c.length) { const k = simp(M(...c)); if (!is(k, -1)) say('Take the constant outside', INT(f, x), '=', mml(k, 2), INT(v, x)); const r = integrate(v, x, L, nx); return r && done(M(k, r)); }
  }
  for (let j = ctx.stk.length - 1; j >= 0; j--) { const s = ctx.stk[j]; if (s.x !== x) continue; const r = simp(D(f, s.f)); if (!has(r, x)) { say('This is the integral we started with again, so call it I', INT(f, x), '=', mml(r, 2), mi('I')); s.hit = true; return simp(M(r, S('I__' + s.id))); } }
  const tb = tableInt(f, x); if (tb) { const r = simp(tb[1]); say(tb[0], INT(f, x), '=', r); return r; }
  const attempt = fn => { const m = L.length; const r = fn(); if (!r) L.length = m; return r; };
  /* 1. substitution */
  const un = Unames[ctx.u] || 'u' + ctx.u, un2 = { ...nx, u: ctx.u + 1 };
  const cand = subexprs(f, x).filter(g => !same(g, f) || g.t === 'f').sort((a, b) => size(a) - size(b)); let r;
  const usub = (g, q, du) => attempt(() => {
    q = simp(q); if (has(q, x)) return null; say(`Substitution: choose ${un} so that its derivative also appears`, mi(un), '=', g, mt(',  '), mi('d' + un), '=', mml(du, 2), mi('d' + x)); say('The integral becomes', INT(f, x), '=', INT(q, un)); const h = integrate(q, un, L, { ...un2, stk: ctx.stk }); if (!h) return null; const b = simp(sub(h, un, g)); say('Put the original variable back', '=', b); return b;
  });
  for (const g of cand) { if (linear(g, x)) continue; let dg; try { dg = diff(g, x); } catch { continue; } const q = simp(D(f, dg)); let s = simp(swap(q, g, un)); if (has(s, x)) s = simp(swap(simp(expand(q)), g, un)); if (!has(s, x) && size(s) <= size(f) + 14 && (r = usub(g, s, dg))) return r; }
  /* 2. rational functions */
  const rt = toRat(f, x);
  if (rt && (rt[1].length > 1)) if ((r = attempt(() => ratInt(rt, x, L, say, f)))) return r;
  /* 3. powers and products of sine and cosine */
  if ((r = attempt(() => trigInt(f, x, L, say, un, un2, nx, ctx)))) return r;
  /* 4. polynomial with a square root of a quadratic */
  if ((r = attempt(() => { const l = f.t === '*' ? f.a : [f], i = l.findIndex(k => k.t === '^' && isN(k.a[1]) && k.a[1].q === 2 && k.a[1].p >= -1 && quadr(k.a[0], x)); if (i < 0) return null; const q = l[i].a[0], qc = coeffs(q, x), pw = (l[i].a[1].p + 1) / 2, pc = coeffs(M(...l.filter((_, j) => j !== i), P(q, N(pw))), x); if (!pc || ![...pc, ...qc].every(isN)) return null; const n = pc.length; if (n < 2) return null; /* ∫P/√q = Q√q + λ∫1/√q */ const m = Array.from({ length: n }, () => Array(n).fill(Q.z)); for (let k = 0; k < n - 1; k++) { if (k > 0) for (let j = 0; j < 3; j++) if (k - 1 + j < n) m[k - 1 + j][k] = nadd(m[k - 1 + j][k], nmul(N(k), qc[j])); for (let j = 1; j < 3; j++) if (k + j - 1 < n) m[k + j - 1][k] = nadd(m[k + j - 1][k], nmul(N(j, 2), qc[j])); } m[0][n - 1] = Q.o; const s = solveLin(m, pc); if (!s) return null; const base = tableInt(simp(P(q, N(-1, 2))), x); if (!base) return null; const o = simp(A(M(poly.ast(s.slice(0, -1), x), P(q, HALF)), M(s[n - 1], base[1]))); say('Try the form Q(x)·√q + λ∫1/√q dx, differentiate it, and match the coefficients', INT(f, x), '=', o); return o; }))) return r;
  /* 5. integration by parts, ILATE */
  if (ctx.stk.length < 9 && (r = attempt(() => {
    const l = f.t === '*' ? f.a : [f], g = {}; l.forEach(k => (g[ilate(k, x)] = g[ilate(k, x)] || []).push(k)); if (g.X) return null; let c = ['I', 'L', 'A', 'T', 'E'].find(k => g[k]); const n = Object.keys(g).length;
    if (n === 1 && !['I', 'L'].includes(c) && !(c === 'T' && l.length === 1 && f.t === 'f' && f.a[0].t === 'f' && f.a[0].n === 'ln')) return null;
    if (c === 'A') { const p = coeffs(M(...g.A), x); if (!p) return null; }
    const u = simp(M(...g[c])), dv = simp(M(...l.filter(k => !g[c].includes(k)))), sub = []; const v = integrate(dv, x, sub, { ...nx, stk: [] }); if (!v || size(v) > 40) return null; let du; du = diff(u, x);
    const me = { f, x, id: ctx.stk.length }, rest = simp(M(v, du)), dvS = is(dv, 1) ? mi('d' + x) : mml(dv, 2) + `<mspace width="0.15em"/>` + mi('d' + x);
    say(`By parts. ILATE order: Inverse, Log, Algebraic, Trig, Exponential. The first type present is ${CLS[c]}, so that is u`, mi('u'), '=', u, mt(',   '), mi('dv'), '=', dvS); say('Differentiate u and integrate dv', mi('du'), '=', mml(du, 2), mi('d' + x), mt(',   '), mi('v'), '=', v); say('Use ∫ u dv = u·v − ∫ v du', INT(f, x), '=', simp(M(u, v)), '−', INT(rest, x));
    const w = integrate(rest, x, L, { ...nx, stk: [...ctx.stk, me] }); if (!w) return null; let o = simp(expand(A(M(u, v), NEG(w)))); const id = 'I__' + me.id;
    if (has(o, id)) { const k = coeffs(o, id); if (!k || k.length !== 2 || is(simp(k[1]), 1)) return null; o = simp(expand(D(k[0], A(N(1), NEG(k[1]))))); say('Collect I on the left side and divide', mi('I'), '=', k[0], '+', mml(k[1], 2), mi('I'), mt('   so   '), mi('I'), '=', o); } else { o = simp(A(M(u, v), NEG(w))); say('Put the pieces together', '=', o); }
    return o;
  }))) return r;
  /* 6. root substitution u = (ax+b)^(1/q) */
  { const g = subexprs(f, x).find(k => k.t === '^' && isN(k.a[1]) && k.a[1].q > 1 && linear(k.a[0], x)) || subexprs(f, x).find(k => k.t === '^' && isInt(k.a[1]) && k.a[0].t === '+' && linear(k.a[0], x)); if (g && (r = attempt(() => { const { a, b } = linear(g.a[0], x), q = g.a[1].q, U = S(un), gg = simp(P(g.a[0], N(1, q))), X = simp(D(A(P(U, N(q)), NEG(b)), a)); let s = (function sw(e) { if (e.t === '^' && same(e.a[0], g.a[0]) && isN(e.a[1])) return P(U, N(e.a[1].p * q, e.a[1].q)); if (!e.a) return e.t === 's' && e.n === x ? X : e; return { ...e, _k: undefined, _s: 0, a: e.a.map(sw) }; })(f); s = simp(M(s, N(q), P(U, N(q - 1)), P(a, N(-1)))); const ex = simp(expand(s)); if (size(ex) < size(s) * 1.7) s = ex; if (has(s, x)) return null; say('Substitution to remove the root or power', mi(un), '=', gg, mt(',   '), mi(x), '=', X); say('The integral becomes', INT(f, x), '=', INT(s, un)); const h = integrate(s, un, L, un2); if (!h) return null; const o = simp(sub(h, un, gg)); say('Put the original variable back', '=', o); return o; }))) return r; }
  /* 7. expand and try again */
  const ex = expand(f); if (!same(ex, f) && !ctx.ex) if ((r = attempt(() => { say('Expand the brackets', INT(f, x), '=', INT(ex, x)); return integrate(ex, x, L, { ...nx, ex: 1 }); }))) return r;
  { let hit = false; const args = []; (function v(e) { if (e.t === 'f' && ['sin', 'cos'].includes(e.n)) args.push(e.a[0]); e.a && e.a.forEach(v); })(f); const db = e => { if (e.t === 'f' && ['sin', 'cos'].includes(e.n)) { const h = simp(M(HALF, e.a[0])); if (args.some(k => same(k, h))) { hit = true; return e.n === 'sin' ? M(N(2), F('sin', h), F('cos', h)) : A(N(1), M(N(-2), P(F('sin', h), N(2)))); } } return e.a ? { ...e, _k: undefined, _s: 0, a: e.a.map(db) } : e; }; const g = simp(db(f)); if (hit && (r = attempt(() => { say('Double-angle identity', INT(f, x), '=', INT(g, x)); return integrate(g, x, L, nx); }))) return r; }
  L.length = mark; return null;
}
/* treat other letters as positive constants, so √(a²) becomes a */
const posify = (e, x) => simp((function g(e) { if (e.t === '^' && isN(e.a[1]) && e.a[0].t === '^' && !has(e.a[0], x) && isN(e.a[0].a[1])) return P(g(e.a[0].a[0]), M(e.a[0].a[1], e.a[1])); return e.a ? { ...e, _k: undefined, _s: 0, a: e.a.map(g) } : e; })(e));
function ratInt(rt, x, L, say, f) {
  const o = apart(...rt); if (!o || !o.parts.length && o.d.length > 1) return null; const terms = [...(o.q.length > 1 || !zer(o.q[0]) ? [poly.ast(o.q, x)] : []), ...o.parts.filter(p => !p.A.every(zer)).map(p => partAst(p, x))]; const out = [];
  if (terms.length > 1 || o.parts.length > 1) { say('Factor the denominator', mml(poly.ast(o.d, x)), '=', simpF(o, x)); say('Partial fractions', f, '=', ...terms.flatMap((k, i) => i ? ['+', mml(k, 1)] : [k])); }
  if (o.q.length > 1 || !zer(o.q[0])) out.push(...o.q.map((c, i) => M(c, N(1, i + 1), P(S(x), N(i + 1)))));
  for (const p of o.parts) {
    if (p.A.every(zer)) continue; const c = poly.ast(p.c, x); let r;
    if (p.c.length === 2) r = p.k === 1 ? M(p.A[0], lnabs(c)) : M(p.A[0], N(1, 1 - p.k), P(c, N(1 - p.k)));
    else { const [c0, b] = p.c, B = p.A[1] || Q.z, C0 = nadd(p.A[0], Q.neg(nmul(B, nmul(b, HALF)))), Ds = nadd(nmul(N(4), c0), Q.neg(nmul(b, b))), one = k => k === 1 ? tableInt(simp(P(c, N(-1))), x)[1] : A(M(A(M(N(2), S(x)), b), P(M(N(k - 1), Ds, P(c, N(k - 1))), N(-1))), M(Q.div(N(2 * (2 * k - 3)), nmul(N(k - 1), Ds)), one(k - 1))); r = A(M(B, HALF, p.k === 1 ? F('ln', signOf(Ds) > 0 ? c : F('abs', c)) : M(N(1, 1 - p.k), P(c, N(1 - p.k)))), M(C0, one(p.k))); }
    r = simp(r); say(p.c.length === 2 ? (p.k === 1 ? 'Logarithm rule' : 'Power rule') : 'Quadratic denominator: split into a logarithm part and a tan⁻¹ part', INT(partAst(p, x), x), '=', r); out.push(r);
  } return simp(A(...out));
}
const simpF = (o, x) => { const m = new Map(); o.parts.forEach(p => m.set(p.f, Math.max(m.get(p.f) || 0, p.k))); return { t: '*', a: [...m].map(([f, k]) => k > 1 ? P(poly.ast(f.c, x), N(k)) : poly.ast(f.c, x)) }; };
function trigInt(f, x, L, say, un, un2, nx, ctx) {
  let g = simp(toSC(f, x)); const l = g.t === '*' ? g.a : [g]; let arg = null, m = 0, n = 0, pure = true;
  for (const k of l) { const [b, e] = k.t === '^' ? k.a : [k, N(1)]; if (b.t === 'f' && (b.n === 'sin' || b.n === 'cos') && isInt(e) && linear(b.a[0], x) && (!arg || same(arg, b.a[0]))) { arg = b.a[0]; b.n === 'sin' ? m += e.p : n += e.p; } else pure = false; }
  const U = S(un), sq = k => P(A(N(1), NEG(P(U, N(2)))), N(k));
  if (pure && arg) {
    const a = linear(arg, x).a, s = F('sin', arg), c = F('cos', arg); let q, g1, why;
    if (m % 2 && m > 0) { q = M(N(-1), P(a, N(-1)), sq((m - 1) / 2), P(U, N(n))); g1 = c; why = 'Odd power of sine: keep one sin for du and use sin² = 1 − cos²'; }
    else if (n % 2 && n > 0) { q = M(P(a, N(-1)), sq((n - 1) / 2), P(U, N(m))); g1 = s; why = 'Odd power of cosine: keep one cos for du and use cos² = 1 − sin²'; }
    else if ((m + n) % 2 === 0 && m + n < 0) { q = M(P(a, N(-1)), P(U, N(m)), P(A(N(1), P(U, N(2))), N(-(m + n) / 2 - 1))); g1 = F('tan', arg); why = 'Use u = tan, with sec² = 1 + tan²'; }
    else if (m >= 0 && n >= 0 && m + n > 1) { const c2 = F('cos', M(N(2), arg)), h = expand(M(P(M(HALF, A(N(1), NEG(c2))), N(m / 2)), P(M(HALF, A(N(1), c2)), N(n / 2)))); say('Even powers: use sin² = (1 − cos 2θ)/2 and cos² = (1 + cos 2θ)/2', INT(f, x), '=', INT(h, x)); return integrate(h, x, L, nx); }
    else if (m <= 0 && n <= 0 && (m === 0 || n === 0) && m + n < -1) { const k = -(m + n), t = n ? 'sec' : 'csc', w = n ? 'tan' : 'cot'; const r = integrate(P(F(t, arg), N(k - 2)), x, L, nx); if (!r) return null; const o = simp(A(M(N(n ? 1 : -1, k - 1), P(a, N(-1)), P(F(t, arg), N(k - 2)), F(w, arg)), M(N(k - 2, k - 1), r))); say(`Reduction formula for ${t} to the power ${k}`, INT(f, x), '=', o); return o; }
    else if (m < 0 || n < 0) { q = m % 2 ? M(N(-1), P(a, N(-1)), sq((m - 1) / 2), P(U, N(n))) : M(P(a, N(-1)), sq((n - 1) / 2), P(U, N(m))); g1 = m % 2 ? c : s; why = 'Substitute u and use sin² + cos² = 1'; }
    if (q) { q = simp(q); const qe = simp(expand(q)); if (toRat(qe, un)?.[1].length === 1) q = qe; say(why, mi(un), '=', g1); say('The integral becomes', INT(f, x), '=', INT(q, un)); const r = integrate(q, un, L, un2); if (!r) return null; const o = simp(sub(r, un, g1)); say('Put the original variable back', '=', o); return o; }
  }
  const tr = l.filter(k => k.t === 'f' && (k.n === 'sin' || k.n === 'cos') && linear(k.a[0], x));
  if (tr.length >= 2) { const [p, q] = tr, a = p.a[0], b = q.a[0], pl = A(a, b), mn = A(a, NEG(b)); const h = p.n === 'sin' && q.n === 'sin' ? A(F('cos', mn), NEG(F('cos', pl))) : p.n === 'cos' && q.n === 'cos' ? A(F('cos', mn), F('cos', pl)) : p.n === 'sin' ? A(F('sin', pl), F('sin', mn)) : A(F('sin', pl), NEG(F('sin', mn))); const o = simp(expand(M(HALF, h, ...l.filter(k => k !== p && k !== q)))); say('Product-to-sum identity', INT(f, x), '=', INT(o, x)); return integrate(o, x, L, nx); }
  /* rational in sin and cos: t = tan(x/2) */
  let A0 = null, ok = true; (function v(e) { if (e.t === 'f' && has(e, x)) { if ((e.n === 'sin' || e.n === 'cos') && linear(e.a[0], x) && (!A0 || same(A0, e.a[0]))) A0 = e.a[0]; else ok = false; } else if (e.a) e.a.forEach(v); })(g);
  if (ok && A0 && !ctx.wst) { const s = F('sin', A0), c = F('cos', A0), den = P(A(N(1), P(U, N(2))), N(-1)), a = linear(A0, x).a; let h = (function w(e) { return same(e, simp(s)) ? M(N(2), U, den) : same(e, simp(c)) ? M(A(N(1), NEG(P(U, N(2)))), den) : e.a ? { ...e, _k: undefined, _s: 0, a: e.a.map(w) } : e; })(g); h = simp(M(h, N(2), P(a, N(-1)), den)); const r0 = !has(h, x) && toRat(h, un); if (r0) { const [p, q] = lowest(r0), hh = simp(M(poly.ast(p, un), P(poly.ast(q, un), N(-1)))), T = simp(F('tan', M(HALF, A0))); say('Half-angle substitution: sin = 2t/(1+t²), cos = (1−t²)/(1+t²)', mi(un), '=', T); say('The integral becomes', INT(f, x), '=', INT(hh, un)); const r = integrate(hh, un, L, { ...un2, wst: 1 }); if (!r) return null; const o = simp(sub(r, un, T)); say('Put the original variable back', '=', o); return o; } }
  return null;
}
/* compare two expressions at sample points; true, false or null (could not tell) */
function agree(a, b, x) {
  const vs = [...new Set([...syms(a), ...syms(b)])]; let ok = 0;
  for (const s of [.37, .71, 1.29, 1.83, 2.6, -.43, -1.7, .12]) { const o = {}; vs.forEach((v, i) => o[v] = v === x ? s : 1.37 + (v.charCodeAt(0) % 7) * .21); let p, q; try { p = evalN(a, o); q = evalN(b, o); } catch { continue; } const d = C.abs(C.sub(p, q)), z = Math.max(C.abs(p), C.abs(q)); if (!isFinite(d)) continue; if (Math.abs(Im(p)) > 1e-9 || Math.abs(Im(q)) > 1e-9) continue; if (d > 1e-6 * Math.max(1, z)) return false; ok++; }
  return ok >= 2 ? true : null;
}
