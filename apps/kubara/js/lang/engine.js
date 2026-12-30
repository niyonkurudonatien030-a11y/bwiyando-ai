// Values, operators, display and the interpreter.
// A value is a JS number (real scalar), a boolean (logical scalar), or an object:
// {t:'m',r,c,d,i,k,q} matrix, {t:'cell',r,c,d}, {t:'struct',r,c,d:[Map],f:[names]}, {t:'fn',...}
const INT = { int8: [-128, 127], uint8: [0, 255], int16: [-32768, 32767], uint16: [0, 65535], int32: [-2147483648, 2147483647], uint32: [0, 4294967295], int64: [-9223372036854775808, 9223372036854775807], uint64: [0, 18446744073709551615] };
const err = (m, id) => { throw new MError(m, undefined, id); };
const mat = (r, c, d, i, k) => ({ t: 'm', r, c, d, i: i || null, k: k || 'double' });
const row = (d, i) => mat(1, d.length, d, i), col = (d, i) => mat(d.length, 1, d, i);
const zeros = n => new Array(n).fill(0);
const str = (s, dq) => { const m = mat(s.length ? 1 : 0, s.length, Array.from({ length: s.length }, (_, j) => s.charCodeAt(j)), null, 'char'); if (dq) m.q = true; return m; };
const cellv = (r, c, d) => ({ t: 'cell', r, c, d });
const strCell = (a, r, c) => { const x = cellv(r || 1, c || a.length, a.map(s => str(s, true))); x.str = true; return x; };
const struct = o => ({ t: 'struct', r: 1, c: 1, d: [new Map(Object.entries(o))] });
const M = v => typeof v === 'number' ? mat(1, 1, [v]) : typeof v === 'boolean' ? mat(1, 1, [v ? 1 : 0], null, 'logical') : v.t === 'm' ? v : err(`This needs numbers, but it was given a ${cls(v)}.`);
const cls = v => typeof v === 'number' ? 'double' : typeof v === 'boolean' ? 'logical' : v.t === 'm' ? (v.q ? 'string' : v.k) : v.t === 'fn' ? 'function_handle' : v.str ? 'string' : v.t;
const isStr = v => v && v.t === 'm' && v.k === 'char';
const S = v => isStr(v) ? rowsOf(v)[0] || '' : v && v.t === 'cell' && v.d.length === 1 ? S(v.d[0]) : err('This needs text in quotes.');
const rowsOf = m => { const o = []; for (let a = 0; a < m.r; a++) { let s = ''; for (let b = 0; b < m.c; b++) s += String.fromCharCode(m.d[a + b * m.r]); o.push(s); } return o; };
const dims = v => typeof v === 'object' && v.t !== 'fn' ? [v.r, v.c] : [1, 1];
const numel = v => { const [r, c] = dims(v); return r * c; };
const N = v => { if (typeof v === 'number') return v; if (typeof v === 'boolean') return v ? 1 : 0; const m = M(v); if (!m.d.length) err('A number is needed here, but the value is empty.'); return m.d[0]; };
// collapse 1x1 numeric values to plain numbers, drop zero imaginary parts
const simp = m => {
  if (m.i) { let z = true; for (let j = 0; j < m.i.length; j++) if (m.i[j] !== 0) { z = false; break; } if (z) m.i = null; }
  if (m.r === 1 && m.c === 1 && !m.i) { if (m.k === 'double') return m.d[0]; if (m.k === 'logical') return m.d[0] !== 0; }
  return m;
};
const fitInt = (x, k) => { const [a, b] = INT[k]; if (x !== x) return 0; x = Math.sign(x) * Math.round(Math.abs(x)); return x < a ? a : x > b ? b : x; };
const cast = (v, k) => { const m = M(v); return simp(mat(m.r, m.c, INT[k] ? m.d.map(x => fitInt(x, k)) : m.d.slice(), INT[k] ? null : m.i, k)); };
const dbl = v => { if (typeof v === 'number') return v; const m = M(v); return m.k === 'double' ? m : mat(m.r, m.c, m.d, m.i); };
const truthy = v => { if (typeof v === 'boolean') return v; if (typeof v === 'number') return v !== 0; if (v.t !== 'm') err(`A ${cls(v)} cannot be used as a true/false condition.`); if (!v.d.length) return false; for (let j = 0; j < v.d.length; j++) if (v.d[j] === 0 && !(v.i && v.i[j])) return false; return true; };
const eqStr = (a, b) => isStr(a) && isStr(b) && a.d.length === b.d.length && (a.r === b.r || !a.d.length) && a.d.every((x, j) => x === b.d[j]);

// complex scalar helpers, [re, im]
const C = {
  mul: (a, b, c, d) => [a * c - b * d, a * d + b * c],
  div: (a, b, c, d) => { if (d === 0) return [a / c, b / c]; if (Math.abs(c) >= Math.abs(d)) { const r = d / c, n = c + d * r; return [(a + b * r) / n, (b - a * r) / n]; } const r = c / d, n = c * r + d; return [(a * r + b) / n, (b * r - a) / n]; },
  exp: (a, b) => { const e = Math.exp(a); return b === 0 ? [e, 0] : [e * Math.cos(b), e * Math.sin(b)]; },
  log: (a, b) => [Math.log(Math.hypot(a, b)), Math.atan2(b, a)],
  sqrt: (a, b) => { if (b === 0) return a >= 0 ? [Math.sqrt(a), 0] : [0, Math.sqrt(-a)]; const r = Math.hypot(a, b), x = Math.sqrt((r + Math.abs(a)) / 2), y = Math.abs(b) / (2 * x); return a >= 0 ? [x, b < 0 ? -y : y] : [y, b < 0 ? -x : x]; },
  pow: (a, b, c, d) => {
    if (d === 0 && b === 0 && (a >= 0 || Number.isInteger(c))) return [Math.pow(a, c), 0];
    if (a === 0 && b === 0) return c === 0 && d === 0 ? [1, 0] : [0, 0];
    if (d === 0 && Number.isInteger(c) && Math.abs(c) <= 64) { let r = [1, 0], x = a, y = b, n = Math.abs(c); while (n) { if (n & 1) r = C.mul(r[0], r[1], x, y); [x, y] = C.mul(x, y, x, y); n >>= 1; } return c < 0 ? C.div(1, 0, r[0], r[1]) : r; }
    const L = C.log(a, b), e = C.mul(L[0], L[1], c, d); return C.exp(e[0], e[1]);
  }
};
const OPN = { '+': 'plus', '-': 'minus', '.*': 'times', './': 'rdivide', '*': 'mtimes', '/': 'mrdivide' };
const RF = {
  '+': (a, b) => a + b, '-': (a, b) => a - b, '.*': (a, b) => a * b, './': (a, b) => a / b, '.\\': (a, b) => b / a, '.^': Math.pow,
  '==': (a, b) => a === b ? 1 : 0, '~=': (a, b) => a !== b ? 1 : 0, '<': (a, b) => a < b ? 1 : 0, '>': (a, b) => a > b ? 1 : 0, '<=': (a, b) => a <= b ? 1 : 0, '>=': (a, b) => a >= b ? 1 : 0,
  '&': (a, b) => a && b ? 1 : 0, '|': (a, b) => a || b ? 1 : 0
};
const CF = {
  '+': (a, b, c, d) => [a + c, b + d], '-': (a, b, c, d) => [a - c, b - d], '.*': C.mul, './': C.div, '.\\': (a, b, c, d) => C.div(c, d, a, b), '.^': C.pow,
  '==': (a, b, c, d) => [a === c && b === d ? 1 : 0, 0], '~=': (a, b, c, d) => [a !== c || b !== d ? 1 : 0, 0], '<': (a, b, c) => [a < c ? 1 : 0, 0], '>': (a, b, c) => [a > c ? 1 : 0, 0], '<=': (a, b, c) => [a <= c ? 1 : 0, 0], '>=': (a, b, c) => [a >= c ? 1 : 0, 0],
  '&': (a, b, c, d) => [(a || b) && (c || d) ? 1 : 0, 0], '|': (a, b, c, d) => [a || b || c || d ? 1 : 0, 0]
};
const LOGI = new Set(['==','~=','<','>','<=','>=','&','|']);
// broadcast a real function over two matrices
function bcast(a, b, f, op) {
  a = M(a); b = M(b);
  if ((a.r !== b.r && a.r !== 1 && b.r !== 1) || (a.c !== b.c && a.c !== 1 && b.c !== 1)) err(`Sizes do not match for "${op}": ${a.r}x${a.c} and ${b.r}x${b.c}.` + (op === '.*' || op === './' || op === '+' || op === '-' ? ' Both must be the same size, or one must be a scalar, row or column that can expand.' : ''), 'MATLAB:sizeDimensionsMustMatch');
  const r = a.r === 1 ? b.r : a.r, c = a.c === 1 ? b.c : a.c, d = new Array(r * c);
  const ar = a.r === 1 ? 0 : 1, br = b.r === 1 ? 0 : 1, ac = a.c === 1 ? 0 : a.r, bc = b.c === 1 ? 0 : b.r;
  let q = 0;
  for (let y = 0; y < c; y++) for (let x = 0; x < r; x++) d[q++] = f(x * ar + y * ac, x * br + y * bc, a, b);
  return mat(r, c, d);
}
function elem(op, a, b) {
  if (typeof a === 'number' && typeof b === 'number') {
    if (LOGI.has(op)) return RF[op](a, b) === 1;
    if (op !== '.^' || a >= 0 || Number.isInteger(b)) return RF[op](a, b);
  }
  if (a && b && (a.str || b.str || a.t === 'cell' || b.t === 'cell')) {
    if ((op === '==' || op === '~=') && (a.str || b.str)) { const [l, x] = a.str ? [a, b] : [b, a]; return simp(mat(l.r, l.c, l.d.map((s, j) => (eqStr(s, x.str ? x.d[j] : x) === (op === '==')) ? 1 : 0), null, 'logical')); }
    if (op === '+' && (a.str || b.str)) { const l = a.str ? a : b; return strCell(l.d.map((s, j) => txt(a.str ? a.d[j] : a) + txt(b.str ? b.d[j] : b)), l.r, l.c); }
  }
  if (a && b && (a.q || b.q)) {
    if (op === '+') return str(txt(a) + txt(b), true);
    if (op === '==' || op === '~=') return eqStr(a, b) === (op === '==');
  }
  for (const v of [a, b]) if (typeof v === 'object' && v.t !== 'm') err(`The operator "${op}" does not work with a ${cls(v)}.`);
  const A = M(a), B = M(b), log = LOGI.has(op);
  const ka = A.k, kb = B.k, ik = INT[ka] ? ka : INT[kb] ? kb : null;
  let out;
  let cx = A.i || B.i;
  if (!cx && op === '.^' && A.d.some(x => x < 0) && B.d.some(x => !Number.isInteger(x))) cx = true;
  if (cx) {
    const f = CF[op], im = [];
    out = bcast(A, B, (x, y) => { const z = f(A.d[x], A.i ? A.i[x] : 0, B.d[y], B.i ? B.i[y] : 0); im.push(z[1]); return z[0]; }, op);
    if (!log) out.i = im;
  } else { const f = RF[op], ad = A.d, bd = B.d; out = bcast(A, B, (x, y) => f(ad[x], bd[y]), op); }
  if (log) out.k = 'logical';
  else if (ik) { out.k = ik; out.d = out.d.map(x => fitInt(x, ik)); }
  return simp(out);
}
function mtimes(a, b) {
  if (typeof a === 'number' && typeof b === 'number') return a * b;
  if (numel(a) === 1 || numel(b) === 1) return elem('.*', a, b);
  const A = M(a), B = M(b);
  if (A.c !== B.r) err(`Matrix sizes do not fit for "*": ${A.r}x${A.c} times ${B.r}x${B.c}. The columns of the first must equal the rows of the second. For element-by-element multiplication, use ".*".`, 'MATLAB:innerdim');
  const r = A.r, c = B.c, n = A.c;
  const mm = (X, Y) => { const d = zeros(r * c); for (let j = 0; j < c; j++) for (let k = 0; k < n; k++) { const y = Y[k + j * n]; if (y === 0) { for (let i = 0; i < r; i++) if (!isFinite(X[i + k * r])) d[i + j * r] = NaN; continue; } const o = k * r, q = j * r; for (let i = 0; i < r; i++) d[q + i] += X[o + i] * y; } return d; };
  const re = mm(A.d, B.d); let im = null;
  if (A.i || B.i) {
    im = zeros(r * c);
    if (A.i && B.i) mm(A.i, B.i).forEach((x, j) => re[j] -= x);
    if (B.i) mm(A.d, B.i).forEach((x, j) => im[j] += x);
    if (A.i) mm(A.i, B.d).forEach((x, j) => im[j] += x);
  }
  return simp(mat(r, c, re, im));
}
function transp(v, conj) {
  if (typeof v !== 'object') return v;
  if (v.t !== 'm' && v.t !== 'cell') { if (v.t === 'struct') return { ...v, r: v.c, c: v.r }; err(`A ${cls(v)} cannot be transposed.`); }
  const { r, c } = v, tr = x => { if (r === 1 || c === 1) return x.slice(); const d = new Array(r * c); for (let i = 0; i < r; i++) for (let j = 0; j < c; j++) d[j + i * c] = x[i + j * r]; return d; };
  const o = { ...v, r: c, c: r, d: tr(v.d) }; delete o.sh;
  if (v.i) { o.i = tr(v.i); if (conj) o.i = o.i.map(x => -x); }
  return o;
}
const RL = { warn: () => {} };
function solve(a, b) { // a \ b
  const A = M(a), B = M(b);
  if (A.r === 1 && A.c === 1) return elem('./', b, a);
  if (A.r !== B.r) err(`Matrix sizes do not fit for "\\": the left side has ${A.r} rows and the right side has ${B.r}.`);
  if (A.i || B.i) {
    const n = A.r, m = A.c, big = mat(2 * n, 2 * m, zeros(4 * n * m)), rb = mat(2 * n, B.c, zeros(2 * n * B.c)), ai = A.i || zeros(n * m), bi = B.i || zeros(n * B.c);
    for (let i = 0; i < n; i++) for (let j = 0; j < m; j++) { const x = A.d[i + j * n], y = ai[i + j * n]; big.d[i + j * 2 * n] = x; big.d[i + n + (j + m) * 2 * n] = x; big.d[i + n + j * 2 * n] = y; big.d[i + (j + m) * 2 * n] = -y; }
    for (let j = 0; j < B.c; j++) for (let i = 0; i < n; i++) { rb.d[i + j * 2 * n] = B.d[i + j * n]; rb.d[i + n + j * 2 * n] = bi[i + j * n]; }
    const x = M(solve(big, rb)), re = [], im = [];
    for (let j = 0; j < B.c; j++) for (let i = 0; i < m; i++) { re.push(x.d[i + j * 2 * m]); im.push(x.d[i + m + j * 2 * m]); }
    return simp(mat(m, B.c, re, im));
  }
  if (A.r !== A.c) return lsq(A, B);
  const { lu, p, sing } = LU(A), n = A.r, X = [];
  let mx = 0, mn = Infinity; for (let i = 0; i < n; i++) { const d = Math.abs(lu[i + i * n]); mx = Math.max(mx, d); mn = Math.min(mn, d); }
  if (sing) RL.warn('Matrix is singular to working precision.'); else if (mn / mx < 1e-16) RL.warn('Matrix is close to singular or badly scaled. Results may be inaccurate.');
  for (let j = 0; j < B.c; j++) {
    const y = p.map(q => B.d[q + j * n]);
    for (let k = 0; k < n; k++) for (let i = k + 1; i < n; i++) y[i] -= lu[i + k * n] * y[k];
    for (let k = n - 1; k >= 0; k--) { y[k] /= lu[k + k * n]; for (let i = 0; i < k; i++) y[i] -= lu[i + k * n] * y[k]; }
    X.push(...y);
  }
  return simp(mat(n, B.c, X));
}
function LU(A) {
  const n = A.r, lu = A.d.slice(), p = Array.from({ length: n }, (_, i) => i); let sign = 1, sing = false;
  for (let k = 0; k < n; k++) {
    let m = k; for (let i = k + 1; i < n; i++) if (Math.abs(lu[i + k * n]) > Math.abs(lu[m + k * n])) m = i;
    if (m !== k) { sign = -sign; [p[k], p[m]] = [p[m], p[k]]; for (let j = 0; j < n; j++) [lu[k + j * n], lu[m + j * n]] = [lu[m + j * n], lu[k + j * n]]; }
    const d = lu[k + k * n]; if (d === 0) { sing = true; continue; }
    for (let i = k + 1; i < n; i++) lu[i + k * n] /= d;
    for (let j = k + 1; j < n; j++) { const f = lu[k + j * n]; if (f) for (let i = k + 1; i < n; i++) lu[i + j * n] -= lu[i + k * n] * f; }
  }
  return { lu, p, sign, sing };
}
function QR(A) { // Householder, full Q
  const m = A.r, n = A.c, R = A.d.slice(), Q = zeros(m * m); for (let i = 0; i < m; i++) Q[i + i * m] = 1;
  for (let k = 0; k < Math.min(m - 1, n); k++) {
    let s = 0; for (let i = k; i < m; i++) s = Math.hypot(s, R[i + k * m]);
    if (s === 0) continue;
    const v = zeros(m); for (let i = k; i < m; i++) v[i] = R[i + k * m]; v[k] += R[k + k * m] >= 0 ? s : -s;
    let vv = 0; for (let i = k; i < m; i++) vv += v[i] * v[i];
    for (let j = 0; j < n; j++) { let t = 0; for (let i = k; i < m; i++) t += v[i] * R[i + j * m]; t *= 2 / vv; for (let i = k; i < m; i++) R[i + j * m] -= t * v[i]; }
    for (let j = 0; j < m; j++) { let t = 0; for (let i = k; i < m; i++) t += v[i] * Q[j + i * m]; t *= 2 / vv; for (let i = k; i < m; i++) Q[j + i * m] -= t * v[i]; }
    for (let i = k + 1; i < m; i++) R[i + k * m] = 0;
  }
  return { Q: mat(m, m, Q), R: mat(m, n, R) };
}
function lsq(A, B) {
  if (A.r < A.c) { const At = transp(A); return mtimes(At, solve(mtimes(A, At), B)); }
  const { Q, R } = QR(A), y = M(mtimes(transp(Q), B)), n = A.c, m = A.r, X = [];
  for (let j = 0; j < B.c; j++) { const x = zeros(n); for (let k = n - 1; k >= 0; k--) { let s = y.d[k + j * m]; for (let i = k + 1; i < n; i++) s -= R.d[k + i * m] * x[i]; const d = R.d[k + k * m]; if (Math.abs(d) < 1e-13 * Math.abs(R.d[0])) { RL.warn('Rank deficient matrix.'); x[k] = 0; } else x[k] = s / d; } X.push(...x); }
  return simp(mat(n, B.c, X));
}
const eye = n => { const d = zeros(n * n); for (let i = 0; i < n; i++) d[i + i * n] = 1; return mat(n, n, d); };
function mpower(a, b) {
  if (numel(a) === 1 && numel(b) === 1) return elem('.^', a, b);
  const A = M(a), p = N(b);
  if (A.r !== A.c || numel(b) !== 1) err('"^" needs a square matrix and a scalar power. To raise each element to a power, use ".^".', 'MATLAB:square');
  if (!Number.isInteger(p)) { const [V, D] = eig(A, true); return mdiv(mtimes(V, diagm(elem('.^', diagv(D), b))), V); }
  let n = Math.abs(p), base = p < 0 ? solve(A, eye(A.r)) : A, r = eye(A.r);
  while (n) { if (n & 1) r = mtimes(r, base); n = Math.floor(n / 2); if (n) base = mtimes(base, base); }
  return r;
}
const mdiv = (a, b) => { if (numel(b) === 1) return elem('./', a, b); const [A, B] = [M(a), M(b)]; if (A.c !== B.c) err(`Matrix sizes do not fit for "/": ${A.r}x${A.c} and ${B.r}x${B.c}. For element-by-element division, use "./".`); return transp(solve(transp(B), transp(A))); };
const diagv = m => { m = M(m); const n = Math.min(m.r, m.c), d = [], i = m.i ? [] : null; for (let k = 0; k < n; k++) { d.push(m.d[k + k * m.r]); if (i) i.push(m.i[k + k * m.r]); } return col(d, i); };
const diagm = v => { v = M(v); const n = v.d.length, o = mat(n, n, zeros(n * n), v.i ? zeros(n * n) : null); for (let k = 0; k < n; k++) { o.d[k + k * n] = v.d[k]; if (v.i) o.i[k + k * n] = v.i[k]; } return o; };
// eigenvalues: Jacobi for symmetric, shifted complex QR otherwise
function eig(A, vec) {
  A = M(A); const n = A.r; if (n !== A.c) err('eig needs a square matrix.');
  if (A.d.some(x => !isFinite(x))) err('eig needs finite values: the matrix contains NaN or Inf.');
  let sym = !A.i; for (let i = 0; sym && i < n; i++) for (let j = 0; j < i; j++) if (Math.abs(A.d[i + j * n] - A.d[j + i * n]) > 1e-14 * (Math.abs(A.d[i + j * n]) + 1e-300)) { sym = false; break; }
  if (sym) {
    const a = A.d.slice(), v = eye(n).d;
    for (let sweep = 0; sweep < 60; sweep++) {
      let off = 0, tot = 0; for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { const x = a[i + j * n] ** 2; tot += x; if (i !== j) off += x; }
      if (off <= 1e-32 * tot) break;
      for (let p = 0; p < n; p++) for (let q = p + 1; q < n; q++) {
        const g = a[p + q * n]; if (g === 0) continue;
        const th = (a[q + q * n] - a[p + p * n]) / (2 * g), t = (th >= 0 ? 1 : -1) / (Math.abs(th) + Math.sqrt(th * th + 1)), c = 1 / Math.sqrt(t * t + 1), s = t * c;
        for (let k = 0; k < n; k++) { const x = a[k + p * n], y = a[k + q * n]; a[k + p * n] = c * x - s * y; a[k + q * n] = s * x + c * y; }
        for (let k = 0; k < n; k++) { const x = a[p + k * n], y = a[q + k * n]; a[p + k * n] = c * x - s * y; a[q + k * n] = s * x + c * y; }
        for (let k = 0; k < n; k++) { const x = v[k + p * n], y = v[k + q * n]; v[k + p * n] = c * x - s * y; v[k + q * n] = s * x + c * y; }
      }
    }
    const ix = Array.from({ length: n }, (_, i) => i).sort((x, y) => a[x + x * n] - a[y + y * n]), w = col(ix.map(k => a[k + k * n]));
    if (!vec) return simp(w);
    const V = []; ix.forEach(k => { let c = v.slice(k * n, k * n + n), m = 0; c.forEach(x => { if (Math.abs(x) > Math.abs(m) + 1e-12) m = x; }); if (c[n - 1] < 0) c = c.map(x => -x); V.push(...c); });
    return [simp(mat(n, n, V)), simp(diagm(w))];
  }
  // complex Schur by Givens QR with Wilkinson shifts
  const H = [], Z = []; for (let i = 0; i < n; i++) { H.push([]); Z.push([]); for (let j = 0; j < n; j++) { H[i].push([A.d[i + j * n], A.i ? A.i[i + j * n] : 0]); Z[i].push([i === j ? 1 : 0, 0]); } }
  const mul = (x, y) => C.mul(x[0], x[1], y[0], y[1]), add = (x, y) => [x[0] + y[0], x[1] + y[1]], sub = (x, y) => [x[0] - y[0], x[1] - y[1]], cj = x => [x[0], -x[1]], ab = x => Math.hypot(x[0], x[1]);
  const rot = (p, q, x, y) => { const r = Math.hypot(ab(x), ab(y)); return r === 0 ? null : [[x[0] / r, x[1] / r], [y[0] / r, y[1] / r]]; };
  const left = (p, q, g, from) => { for (let j = from; j < n; j++) { const x = H[p][j], y = H[q][j]; H[p][j] = add(mul(cj(g[0]), x), mul(cj(g[1]), y)); H[q][j] = sub(mul(g[0], y), mul(g[1], x)); } };
  const right = (p, q, g, to, X) => { for (let i = 0; i < to; i++) { const x = X[i][p], y = X[i][q]; X[i][p] = add(mul(x, g[0]), mul(y, g[1])); X[i][q] = sub(mul(y, cj(g[0])), mul(x, cj(g[1]))); } };
  for (let k = 0; k < n - 2; k++) for (let i = n - 1; i > k + 1; i--) { if (ab(H[i][k]) === 0) continue; const g = rot(i - 1, i, H[i - 1][k], H[i][k]); left(i - 1, i, g, 0); right(i - 1, i, g, n, H); right(i - 1, i, g, n, Z); H[i][k] = [0, 0]; }
  let hi = n - 1, it = 0;
  while (hi > 0) {
    let l = hi; while (l > 0) { const s = ab(H[l - 1][l - 1]) + ab(H[l][l]); if (ab(H[l][l - 1]) <= 2.3e-16 * (s || 1)) { H[l][l - 1] = [0, 0]; break; } l--; }
    if (l === hi) { hi--; it = 0; continue; }
    if (++it > 300) err('eig did not converge.');
    const a = H[hi - 1][hi - 1], b = H[hi - 1][hi], c = H[hi][hi - 1], d = H[hi][hi];
    let mu;
    if (it % 11 === 10) mu = [ab(c) + d[0], d[1]];
    else { const tr = [(a[0] + d[0]) / 2, (a[1] + d[1]) / 2], df = [(a[0] - d[0]) / 2, (a[1] - d[1]) / 2], q = add(mul(df, df), mul(b, c)), s = C.sqrt(q[0], q[1]), e1 = add(tr, s), e2 = sub(tr, s); mu = ab(sub(e1, d)) < ab(sub(e2, d)) ? e1 : e2; }
    for (let i = 0; i < n; i++) H[i][i] = sub(H[i][i], mu);
    const G = []; for (let k = l; k < hi; k++) { const g = rot(k, k + 1, H[k][k], H[k + 1][k]); G.push(g); if (g) left(k, k + 1, g, k); }
    for (let k = l; k < hi; k++) { const g = G[k - l]; if (g) { right(k, k + 1, g, Math.min(k + 2, hi + 1), H); right(k, k + 1, g, n, Z); } }
    for (let i = 0; i < n; i++) H[i][i] = add(H[i][i], mu);
  }
  const real = !A.i, sc = Math.max(...H.map((_, i) => ab(H[i][i])), 1e-300);
  const w = H.map((_, i) => { const z = H[i][i].slice(); if (real && Math.abs(z[1]) < 1e-12 * sc) z[1] = 0; if (Math.abs(z[0]) < 1e-15 * sc) z[0] = 0; return z; });
  const ix = w.map((_, i) => i);
  if (real) ix.sort((x, y) => Math.abs(w[x][0] - w[y][0]) > 1e-9 * sc ? w[x][0] - w[y][0] : w[y][1] - w[x][1]);
  const W = col(ix.map(k => w[k][0]), ix.map(k => w[k][1]));
  if (!vec) return simp(W);
  const Vr = [], Vi = [];
  for (const k of ix) {
    const y = Array.from({ length: n }, () => [0, 0]); y[k] = [1, 0];
    for (let i = k - 1; i >= 0; i--) { let s = [0, 0]; for (let j = i + 1; j <= k; j++) s = add(s, mul(H[i][j], y[j])); let dd = sub(H[k][k], H[i][i]); if (ab(dd) < 1e-15 * sc) dd = [1e-15 * sc, 0]; y[i] = C.div(s[0], s[1], dd[0], dd[1]); }
    let v = Z.map(rw => { let s = [0, 0]; for (let j = 0; j <= k; j++) s = add(s, mul(rw[j], y[j])); return s; });
    const nr = Math.hypot(...v.map(ab)); let big = v.reduce((a, b) => ab(b) > ab(a) + 1e-12 ? b : a); const ph = [big[0] / ab(big) / nr, -big[1] / ab(big) / nr];
    v = v.map(z => mul(z, ph)); v.forEach(z => { Vr.push(Math.abs(z[0]) < 1e-16 ? 0 : z[0]); Vi.push(Math.abs(z[1]) < 1e-14 ? 0 : z[1]); });
  }
  return [simp(mat(n, n, Vr, Vi)), simp(diagm(W))];
}
function svd(A) { // one-sided Jacobi: A = U*S*V'
  A = M(A); if (A.i) { const e = M(eig(mtimes(transp(A, true), A))).d; return { U: A, V: A, s: e.map(x => Math.sqrt(Math.max(0, x))).sort((x, y) => y - x) }; }
  if (A.r < A.c) { const s = svd(transp(A)); return { U: s.V, s: s.s, V: s.U }; }
  const m = A.r, n = A.c, u = A.d.slice(), v = eye(n).d;
  for (let sw = 0; sw < 60; sw++) {
    let ch = false;
    for (let p = 0; p < n; p++) for (let q = p + 1; q < n; q++) {
      let a = 0, b = 0, g = 0; for (let i = 0; i < m; i++) { const x = u[i + p * m], y = u[i + q * m]; a += x * x; b += y * y; g += x * y; }
      if (Math.abs(g) <= 1e-15 * Math.sqrt(a * b) || g === 0) continue; ch = true;
      const z = (b - a) / (2 * g), t = (z >= 0 ? 1 : -1) / (Math.abs(z) + Math.sqrt(1 + z * z)), c = 1 / Math.sqrt(1 + t * t), s = c * t;
      for (let i = 0; i < m; i++) { const x = u[i + p * m], y = u[i + q * m]; u[i + p * m] = c * x - s * y; u[i + q * m] = s * x + c * y; }
      for (let i = 0; i < n; i++) { const x = v[i + p * n], y = v[i + q * n]; v[i + p * n] = c * x - s * y; v[i + q * n] = s * x + c * y; }
    }
    if (!ch) break;
  }
  const s = []; for (let j = 0; j < n; j++) s.push(Math.hypot(...u.slice(j * m, j * m + m)));
  const ix = s.map((_, i) => i).sort((a, b) => s[b] - s[a]), U = [], V = [];
  for (const k of ix) { for (let i = 0; i < m; i++) U.push(s[k] > 1e-300 ? u[i + k * m] / s[k] : 0); V.push(...v.slice(k * n, k * n + n)); }
  return { U: mat(m, n, U), s: ix.map(k => s[k]), V: mat(n, n, V) };
}
function binop(op, a, b) {
  switch (op) {
    case '*': return mtimes(a, b);
    case '/': return mdiv(a, b);
    case '\\': return solve(a, b);
    case '^': return mpower(a, b);
  }
  return elem(op, a, b);
}

// ---------- text and display ----------
let LONG = false;
const trimE = s => s.replace(/e([+-])(\d)$/, 'e$10$2');
function gfmt(x, p = 5, alt) { // like %g
  if (!isFinite(x)) return x !== x ? 'NaN' : x > 0 ? 'Inf' : '-Inf';
  if (x === 0) return '0'; if (p === 0) p = 1;
  const e = Math.floor(Math.log10(Math.abs(Number(x.toExponential(Math.min(p - 1, 100))))));
  let s = e < -5 + 1 || e >= p ? x.toExponential(Math.min(p - 1, 100)) : x.toFixed(Math.min(100, Math.max(0, p - 1 - e)));
  if (!alt && /\./.test(s)) s = s.replace(/\.?0+(?=e|$)/, '');
  return trimE(s);
}
const cplx = (a, b, f) => f(a) + (b < 0 || Object.is(b, -0) ? ' - ' : ' + ') + f(Math.abs(b)) + 'i';
function num2str(v, f) {
  if (isStr(v)) return S(v);
  const m = M(v);
  if (m.d.length === 1) {
    const g = x => Number.isInteger(x) ? (Math.abs(x) < 1e15 ? String(x) : gfmt(x, 17)) : gfmt(x, f || Math.max(isFinite(x) && x ? Math.floor(Math.log10(Math.abs(x))) + 5 : 5, 5));
    return m.i ? g(m.d[0]) + (m.i[0] < 0 ? '-' : '+') + g(Math.abs(m.i[0])) + 'i' : g(m.d[0]);
  }
  const int = m.d.every(x => Number.isInteger(x) || !isFinite(x)), mx = Math.max(...m.d.filter(isFinite).map(Math.abs), 1);
  const ds = Math.floor(Math.log10(mx)) + 5, s = m.d.map((x, j) => { const g = int ? (isFinite(x) ? String(x) : gfmt(x)) : gfmt(x, f || ds); return m.i ? g + (m.i[j] < 0 ? '-' : '+') + gfmt(Math.abs(m.i[j]), ds) + 'i' : g; });
  const w = Math.max(...s.map(x => x.length)) + 2, o = [];
  for (let a = 0; a < m.r; a++) { let l = ''; for (let b = 0; b < m.c; b++) l += s[a + b * m.r].padStart(w); o.push(l); }
  const cut = Math.min(...o.map(l => /^ */.exec(l)[0].length)); return o.map(l => l.slice(cut));
}
const txt = v => { if (isStr(v)) return S(v); if (v && v.t === 'cell' && v.d.length === 1) return txt(v.d[0]); if (v === true) return 'true'; if (v === false) return 'false'; const s = num2str(v); return Array.isArray(s) ? s.join('\n') : s; };
const charMat = L => { const w = Math.max(0, ...L.map(s => s.length)), d = new Array(L.length * w); L.forEach((s, a) => { for (let b = 0; b < w; b++) d[a + b * L.length] = b < s.length ? s.charCodeAt(b) : 32; }); return mat(L.length, w, d, null, 'char'); };
function fmtScalar(x) {
  if (Number.isInteger(x) && Math.abs(x) < 1e10) return String(x);
  if (!isFinite(x)) return gfmt(x);
  const a = Math.abs(x);
  if (LONG) return a >= 1e5 || a < 1e-3 ? trimE(x.toExponential(15)) : x.toFixed(15 - Math.max(0, Math.floor(Math.log10(a))));
  return a >= 1e5 || a < 1e-3 ? trimE(x.toExponential(4)) : a >= 1000 ? trimE(x.toExponential(4)) : x.toFixed(4);
}
function gridText(m) {
  const lines = [], CAP = 400;
  if (m.k === 'char') return rowsOf(m).map(s => '    ' + s);
  const all = m.i ? m.d.concat(m.i) : m.d, fin = all.filter(isFinite), mx = fin.reduce((a, x) => Math.max(a, Math.abs(x)), 0);
  const int = all.every(x => Number.isInteger(x) || !isFinite(x)) && mx < 1e9;
  let scale = 1, f, dp = LONG ? 15 : 4;
  if (int || m.k !== 'double') f = x => isFinite(x) ? String(x) : gfmt(x);
  else {
    if (mx >= 1000 || (mx < 0.001 && mx > 0)) { const e = Math.floor(Math.log10(mx)); scale = 10 ** e; lines.push(`   1.0e${e < 0 ? '-' : '+'}${String(Math.abs(e)).padStart(2, '0')} *`, ''); }
    f = x => x === 0 && !m.i ? '0' : isFinite(x) ? (x / scale).toFixed(dp) : gfmt(x);
  }
  const s = m.d.slice(0, 40000).map((x, j) => m.i ? cplx(x, m.i[j], f) : f(x));
  let w = 0; for (const x of s) if (x.length > w) w = x.length; w += 3;
  const per = Math.max(1, Math.floor(76 / w)), cs = Math.min(m.c, 400), rs = Math.min(m.r, CAP);
  for (let a = 0; a < cs; a += per) {
    const b = Math.min(cs, a + per);
    if (m.c > per) { if (a) lines.push(''); lines.push(`  Columns ${a + 1} through ${b}`, ''); }
    for (let i = 0; i < rs; i++) { let l = ''; for (let j = a; j < b; j++) l += (s[i + j * m.r] || '').padStart(w); lines.push(l); }
  }
  if (rs < m.r || cs < m.c) lines.push(`  ... ${m.r}x${m.c} in total, the rest is not shown`);
  return lines;
}
const brief = v => {
  if (typeof v === 'number') return fmtScalar(v); if (typeof v === 'boolean') return v ? '1' : '0';
  if (isStr(v)) return v.r > 1 ? `[${v.r}x${v.c} char]` : v.q ? `"${S(v)}"` : `'${S(v)}'`;
  if (v.t === 'fn') return fnTxt(v);
  if (v.t === 'm') return v.d.length === 1 ? cplx(v.d[0], v.i ? v.i[0] : 0, fmtScalar).replace(/ \+ 0i$/, '') : v.r === 1 && v.c <= 6 && v.c > 0 && !v.i ? '[' + v.d.map(fmtScalar).join(' ') + ']' : `[${v.r}x${v.c} ${cls(v)}]`;
  return v.t === 'cell' ? `{${v.r}x${v.c} cell}` : `[${v.r}x${v.c} struct]`;
};
const fnTxt = f => f.n ? '@' + f.n : f.txt;
function polyTxt(d, x = 's') { const o = []; d.forEach((c, j) => { const p = d.length - 1 - j; if (c === 0) return; const a = Math.abs(c), n = a === 1 && p ? '' : gfmt(a, 4) + (p ? ' ' : ''); o.push((o.length ? (c < 0 ? ' - ' : ' + ') : c < 0 ? '-' : '') + n + (p ? x + (p > 1 ? '^' + p : '') : '')); }); return o.join('') || '0'; }
function display(name, v, L = []) {
  if (typeof v !== 'object') { L.push(`${name} =`, '', '     ' + (typeof v === 'boolean' ? '  ' + (v ? 1 : 0) : fmtScalar(v)), ''); return L; }
  if (v.t === 'fn') { L.push(`${name} =`, '', '    ' + fnTxt(v), ''); return L; }
  if (isStr(v) && v.r <= 1) { L.push(`${name} =`, '', '    ' + brief(v), ''); return L; }
  if (v.t === 'm') {
    if (!v.d.length) { L.push(`${name} =`, '', v.r || v.c ? `  ${v.r}x${v.c} empty ${cls(v)} matrix` : '     []', ''); return L; }
    if (v.d.length === 1) { L.push(`${name} =`, '', '   ' + (v.i ? cplx(v.d[0], v.i[0], fmtScalar) : v.d[0]), ''); return L; }
    L.push(`${name} =`, '', ...(v.k !== 'double' && v.k !== 'char' ? [`  ${v.r}x${v.c} ${v.k} array`, ''] : []), ...gridText(v), ''); return L;
  }
  if (v.t === 'cell') {
    L.push(`${name} =`, '', `  ${v.r}x${v.c} ${cls(v)} array`, '');
    if (!v.d.length) return L;
    const s = v.d.map(x => v.str ? `"${S(x)}"` : x && x.t === 'cell' ? brief(x) : `{${brief(x)}}`), w = []; for (let j = 0; j < v.c; j++) w.push(Math.max(...s.slice(j * v.r, (j + 1) * v.r).map(x => x.length)));
    for (let i = 0; i < Math.min(v.r, 200); i++) { let l = '    '; for (let j = 0; j < v.c; j++) l += s[i + j * v.r].padEnd(w[j] + 4); L.push(l.trimEnd()); }
    L.push(''); return L;
  }
  if (v.d.length === 1) {
    const o = v.d[0];
    if (o.has('tf_')) { const a = polyTxt(M(o.get('num')).d), b = polyTxt(M(o.get('den')).d), w = Math.max(a.length, b.length); L.push(`${name} =`, '', '  ' + ' '.repeat((w - a.length) >> 1) + a, '  ' + '-'.repeat(w), '  ' + ' '.repeat((w - b.length) >> 1) + b, '', 'Continuous-time transfer function.', ''); return L; }
    L.push(`${name} =`, '', '  struct with fields:', '');
    const w = Math.max(0, ...[...o.keys()].map(k => k.length)); for (const [k, x] of o) L.push('    ' + k.padStart(w) + ': ' + brief(x)); L.push(''); return L;
  }
  L.push(`${name} =`, '', `  ${v.r}x${v.c} struct array with fields:`, '', ...[...(v.d[0] ? v.d[0].keys() : [])].map(k => '    ' + k), ''); return L;
}
const unesc = s => s.replace(/\\(n|t|r|a|b|f|v|\\|"|'|x[0-9a-fA-F]{1,2}|[0-7]{1,3})/g, (_, c) => ({ n: '\n', t: '\t', r: '\r', a: '', b: '\b', f: '\f', v: '\v', '\\': '\\', '"': '"', "'": "'" })[c] ?? String.fromCharCode(c[0] === 'x' ? parseInt(c.slice(1), 16) : parseInt(c, 8)));
function sprintf(f, args) {
  f = unesc(f);
  const items = [];
  const flat = v => { if (typeof v !== 'object') items.push(Number(v)); else if (v.t === 'cell') v.d.forEach(flat); else if (isStr(v)) items.push(S(v)); else if (v.t === 'm') v.d.forEach(x => items.push(x)); else if (v.t === 'fn') items.push(fnTxt(v)); else err('sprintf and fprintf cannot print a struct. Print its fields one by one.'); };
  args.forEach(flat);
  const parts = f.split(/(%[-+ 0#]*(?:\d+|\*)?(?:\.(?:\d+|\*)?)?l?[diufFeEgGxXoscbB%])/), nspec = parts.filter((p, i) => i % 2 && !p.endsWith('%')).length;
  let k = 0, out = '';
  do {
    for (let q = 0; q < parts.length; q++) {
      const p = parts[q];
      if (!(q % 2)) { out += p; continue; }
      if (p === '%%') { out += '%'; continue; }
      const m = /^%([-+ 0#]*)(\d+|\*)?(?:\.(\d+|\*)?)?l?(.)$/.exec(p); let fl = m[1], w = m[2] === '*' ? items[k++] : m[2] ? +m[2] : 0, pr = m[3] === '*' ? items[k++] : m[3] != null ? +m[3] : p.includes('.') ? 0 : null, t = m[4];
      if (w < 0) { fl += '-'; w = -w; }
      if (k >= items.length && args.length) { if (k > 0 || items.length === 0) { if (items.length === 0 && nspec) { out += ''.padEnd(w); continue; } return out; } }
      let s;
      if (k >= items.length) s = '';
      else {
        let x = items[k++];
        if (typeof x === 'string' && t !== 's' && t !== 'c') { if (x.length === 1) x = x.charCodeAt(0); else { t = 's'; pr = null; } }
        else if (typeof x === 'string' && t === 'c' && x.length > 1) { items.splice(k, 0, ...x.slice(1)); x = x[0]; }
        if (typeof x === 'string') { s = pr != null ? x.slice(0, pr) : x; }
        else if (t === 's') s = Number.isInteger(x) ? String(x) : gfmt(x, pr ?? 5);
        else if (t === 'c') s = String.fromCharCode(x);
        else if (!isFinite(x)) { s = gfmt(x); fl = fl.replace('0', ''); }
        else {
          if ('diuxXobB'.includes(t) && !Number.isInteger(x)) { t = 'e'; s = trimE(x.toExponential(pr ?? 6)); }
          else if ('diu'.includes(t)) s = Math.abs(x) < 1e21 ? (Object.is(x, -0) ? '0' : String(x)) : BigInt(x).toString();
          else if (t === 'f' || t === 'F') s = Math.abs(x) < 1e21 ? x.toFixed(pr ?? 6) : BigInt(Math.round(x)).toString() + '.' + '0'.repeat(pr ?? 6);
          else if (t === 'e' || t === 'E') { s = trimE(x.toExponential(pr ?? 6)); }
          else if (t === 'g' || t === 'G') s = gfmt(x, pr ?? 6);
          else if (t === 'x' || t === 'X') s = x.toString(16); else if (t === 'o') s = x.toString(8); else s = x.toString(2);
          if ('EGX'.includes(t)) s = s.toUpperCase();
          if (fl.includes('+') && x >= 0) s = '+' + s; else if (fl.includes(' ') && x >= 0) s = ' ' + s;
          if (fl.includes('0') && !fl.includes('-')) { const sg = /^[+\- ]/.test(s) ? s[0] : ''; s = sg + s.slice(sg.length).padStart(w - sg.length, '0'); }
        }
      }
      out += fl.includes('-') ? s.padEnd(w) : s.padStart(w);
    }
  } while (k < items.length && nspec);
  return out;
}

// ---------- indexing ----------
const COLON = { colon: true };
function idxList(ix, n, what, grow) { // -> array of 0-based positions
  if (ix === COLON) return Array.from({ length: n }, (_, j) => j);
  if (typeof ix === 'number') { chk(ix, n, what, grow); return [ix - 1]; }
  if (typeof ix === 'boolean') return ix ? [0] : [];
  if (isStr(ix) && ix.d.length === 1 && ix.d[0] === 58) return idxList(COLON, n);
  if (ix.t !== 'm') err(`An index must be a number, not a ${cls(ix)}.`);
  if (ix.k === 'logical') { const o = []; for (let j = 0; j < ix.d.length; j++) if (ix.d[j]) { if (j >= n && !grow) chk(j + 1, n, what); o.push(j); } return o; }
  const o = new Array(ix.d.length); for (let j = 0; j < o.length; j++) { chk(ix.d[j], n, what, grow); o[j] = ix.d[j] - 1; } return o;
}
function chk(x, n, what, grow) {
  if (x >= 1 && x <= n && Number.isInteger(x)) return;
  if (!Number.isInteger(x) || x < 1) err(x === 0 ? 'Index is 0, but the first element is number 1.' : `Index ${gfmt(x)} is not valid: indices must be whole numbers from 1 up.`, 'MATLAB:badsubscript');
  if (!grow) err(`Index ${x} is out of range: ${what || 'the array'} has only ${n} element${n === 1 ? '' : 's'}.`, 'MATLAB:badsubscript');
}
function pick(v, r, c, pos) {
  const o = { ...v, r, c, d: pos.map(p => v.d[p]) }; delete o.sh; if (v.i) o.i = pos.map(p => v.i[p]);
  return v.t === 'm' ? simp(o) : o;
}
function getParen(v, a, name) {
  if (typeof v === 'number' || typeof v === 'boolean') { if (a.every(x => x === 1)) return v; v = M(v); }
  if (v.t === 'fn') err('A function handle cannot be indexed.');
  if (!a.length) return v;
  if (v.str && a.length === 1 && a[0] !== COLON && numel(a[0]) === 1 && typeof a[0] === 'number') { chk(a[0], v.d.length, name); return v.d[a[0] - 1]; }
  while (a.length > 2) { const x = a[a.length - 1]; if (x !== COLON && !(numel(x) === 1 && N(x) === 1)) err('Arrays with 3 or more dimensions are not supported here.'); a = a.slice(0, -1); }
  if (a.length === 1) {
    const ix = a[0], n = v.r * v.c;
    if (typeof ix === 'number' && v.t === 'm' && !v.i && v.k === 'double') { chk(ix, n, name); return v.d[ix - 1]; }
    const p = idxList(ix, n, name); let r, c;
    if (ix === COLON) { r = n; c = 1; }
    else { let [ir, ic] = dims(ix); if (ix.k === 'logical' || typeof ix === 'boolean') { if (ic === 1 && ir !== 1) { ir = p.length; ic = 1; } else if (ir === 1) { ir = 1; ic = p.length; } else { ir = p.length; ic = 1; } }
      if (ir === 1 || ic === 1) { if (v.r === 1 && v.c !== 1) { r = 1; c = p.length; } else if (v.c === 1 && v.r !== 1) { r = p.length; c = 1; } else { r = ir; c = ic; } } else { r = ir; c = ic; } }
    return pick(v, r, c, p);
  }
  const nm = name ? `"${name}"` : 'the array';
  if (typeof a[0] === 'number' && typeof a[1] === 'number') { chk(a[0], v.r, `dimension 1 (rows) of ${nm}`); chk(a[1], v.c, `dimension 2 (columns) of ${nm}`); return pick(v, 1, 1, [a[0] - 1 + (a[1] - 1) * v.r]); }
  const R = idxList(a[0], v.r, `dimension 1 (rows) of ${nm}`), Cc = idxList(a[1], v.c, `dimension 2 (columns) of ${nm}`), p = [];
  for (const y of Cc) for (const x of R) p.push(x + y * v.r);
  return pick(v, R.length, Cc.length, p);
}
const own = v => { if (typeof v !== 'object') return M(v); if (v.sh || v.r * v.c === 0) { const o = { ...v, d: v.d.slice() }; if (v.i) o.i = v.i.slice(); delete o.sh; return o; } return v; };
function resize(v, r, c, fill) {
  if (r === v.r && c === v.c) return;
  if (r === v.r || !v.d.length) { const n = r * c; for (let j = v.d.length; j < n; j++) { v.d.push(fill()); if (v.i) v.i.push(0); } }
  else { const d = new Array(r * c), i = v.i ? new Array(r * c) : null; for (let y = 0; y < c; y++) for (let x = 0; x < r; x++) { const inb = x < v.r && y < v.c; d[x + y * r] = inb ? v.d[x + y * v.r] : fill(); if (i) i[x + y * r] = inb ? v.i[x + y * v.r] : 0; } v.d = d; v.i = i; }
  v.r = r; v.c = c;
}
function setParen(v, a, rhs) {
  if (v === undefined) v = rhs && rhs.t === 'cell' ? cellv(0, 0, []) : rhs && rhs.t === 'struct' ? { t: 'struct', r: 0, c: 0, d: [] } : mat(0, 0, [], null, rhs && rhs.t === 'm' ? rhs.k : typeof rhs === 'boolean' ? 'logical' : 'double');
  if (v.t === 'fn') err('A function handle cannot be changed by index.');
  v = own(v);
  if (v.t === 'm' && rhs && rhs.t === 'cell' && !v.d.length) v = cellv(0, 0, []);
  if (v.t === 'm' && rhs && rhs.t === 'struct' && !v.d.length) v = { t: 'struct', r: 0, c: 0, d: [] };
  let src, si = null, sr = 1, sc = 1;
  if (v.t === 'cell') { if (rhs && rhs.t === 'cell') { src = rhs.d; [sr, sc] = dims(rhs); } else src = [rhs]; }
  else if (v.t === 'struct') { if (rhs.t !== 'struct') err('Only a struct can be stored in a struct array.'); src = rhs.d; [sr, sc] = dims(rhs); }
  else {
    if (typeof rhs === 'object' && rhs.t !== 'm') err(`A ${cls(rhs)} cannot be stored in one element of a numeric array. Use a cell array with { } instead.`);
    const m = M(rhs); src = m.d; si = m.i; sr = m.r; sc = m.c;
    if (v.k !== m.k) { if (INT[v.k]) src = src.map(x => fitInt(x, v.k)); else if (INT[m.k]) { v.k = m.k; v.d = v.d.map(x => fitInt(x, m.k)); } else if (v.k !== 'double' && !(v.k === 'char' && m.k === 'logical')) v.k = v.k === 'logical' || m.k === 'double' ? m.k : v.k; }
  }
  const fill = v.t === 'cell' ? () => mat(0, 0, []) : v.t === 'struct' ? () => new Map(v.d[0] ? [...v.d[0].keys()].map(k => [k, mat(0, 0, [])]) : src[0] ? [...src[0].keys()].map(k => [k, mat(0, 0, [])]) : []) : () => 0;
  while (a.length > 2) { const x = a[a.length - 1]; if (x !== COLON && !(numel(x) === 1 && N(x) === 1)) err('Arrays with 3 or more dimensions are not supported here.'); a = a.slice(0, -1); }
  let pos;
  if (a.length === 1) {
    const n = v.r * v.c;
    pos = idxList(a[0], n, null, true);
    let mx = 0; for (const p of pos) if (p >= mx) mx = p + 1;
    if (mx > n) { if (n === 0) resize(v, v.c === 1 && v.r === 0 && false ? mx : 1, mx, fill); else if (v.r === 1) resize(v, 1, mx, fill); else if (v.c === 1) resize(v, mx, 1, fill); else err(`Index ${mx} is out of range for a ${v.r}x${v.c} matrix. Use (row, column) to grow a matrix.`); }
    if (src.length !== 1 && src.length !== pos.length) err(`Cannot store ${src.length} values in ${pos.length} place${pos.length === 1 ? '' : 's'}: the left and right sides have different sizes.`, 'MATLAB:matrix:singleSubscriptNumelMismatch');
  } else {
    const R = a[0] === COLON && !v.d.length ? idxList(COLON, sr === 1 && numel(a[1] === COLON ? 1 : a[1]) !== 1 ? 1 : a[1] === COLON ? sr : src.length / Math.max(1, idxList(a[1], 1e9, null, true).length)) : idxList(a[0], v.r, null, true);
    const Cc = a[1] === COLON && !v.d.length ? idxList(COLON, src.length / Math.max(1, R.length)) : idxList(a[1], v.c, null, true);
    const mr = R.reduce((m, x) => Math.max(m, x + 1), v.r), mc = Cc.reduce((m, x) => Math.max(m, x + 1), v.c);
    if (src.length !== 1 && (src.length !== R.length * Cc.length || !(sr === R.length && sc === Cc.length || (R.length === 1 || Cc.length === 1) && (sr === 1 || sc === 1)))) err(`Sizes do not match: the left side is ${R.length}x${Cc.length} and the right side is ${sr}x${sc}.`, 'MATLAB:subsassigndimmismatch');
    resize(v, mr, mc, fill);
    pos = []; for (const y of Cc) for (const x of R) pos.push(x + y * v.r);
  }
  if (si && !v.i) v.i = zeros(v.d.length);
  const one = src.length === 1;
  for (let j = 0; j < pos.length; j++) { v.d[pos[j]] = one ? src[0] : src[j]; if (v.i) v.i[pos[j]] = si ? si[one ? 0 : j] : 0; }
  if (v.t === 'struct') v.d = v.d.map(m => new Map(m));
  return v.t === 'm' && v.d.length === 1 ? simp(v) : v;
}
function delParen(v, a) {
  v = own(v);
  if (a.length === 1) { const x = new Set(idxList(a[0], v.r * v.c)), keep = []; for (let j = 0; j < v.r * v.c; j++) if (!x.has(j)) keep.push(j); return a[0] === COLON ? pick(v, 0, 0, []) : v.c === 1 && v.r !== 1 ? pick(v, keep.length, 1, keep) : pick(v, 1, keep.length, keep); }
  const all = (x, n) => x === COLON || new Set(idxList(x, n)).size === n;
  const rows = all(a[1], v.c), cols = all(a[0], v.r);
  if (!rows && !cols) err('Only whole rows or whole columns can be deleted from a matrix.');
  const x = new Set(rows ? idxList(a[0], v.r) : idxList(a[1], v.c)), p = []; let nr = v.r, nc = v.c;
  if (rows) nr -= x.size; else nc -= x.size;
  for (let j = 0; j < v.c; j++) for (let i = 0; i < v.r; i++) if (!x.has(rows ? i : j)) p.push(i + j * v.r);
  return pick(v, nr, nc, p);
}
function concat(rows) { // rows: array of arrays of values
  const flat = rows.flat();
  if (flat.length === 1) { const v = flat[0]; return v; }
  if (flat.some(v => v && (v.q || v.str))) {
    const R = rows.map(r => r.flatMap(v => v.str || v.t === 'cell' ? v.d.map(txt) : [txt(v)])), c = R[0].length; if (R.some(r => r.length !== c)) err('Rows of a string array must have the same length.');
    const d = []; for (let j = 0; j < c; j++) for (let i = 0; i < R.length; i++) d.push(R[i][j]); return strCell(d, R.length, c);
  }
  if (flat.some(v => v && v.t === 'fn')) err('Function handles cannot be joined with [ ]. Use a cell array: {f1, f2}.');
  const anyC = flat.some(v => v && v.t === 'cell'), anyS = flat.some(v => v && v.t === 'struct');
  if (anyC) rows = rows.map(r => r.map(v => v && v.t === 'cell' ? v : numel(v) === 0 ? cellv(0, 0, []) : cellv(1, 1, [v])));
  const t = anyC ? 'cell' : anyS ? 'struct' : 'm';
  if (t === 'm') rows = rows.map(r => r.map(M));
  const ks = t === 'm' ? rows.flat().map(m => m.k) : [], k = ks.find(x => INT[x]) || (ks.includes('char') ? 'char' : ks.length && ks.every(x => x === 'logical') ? 'logical' : 'double');
  const cx = t === 'm' && rows.flat().some(m => m.i);
  const hs = rows.map(r => {
    const ne = r.filter(m => m.r * m.c || (m.r && r.length === 1)); if (!ne.length) return { r: 0, c: r.reduce((s, m) => s + m.c, 0), d: [], i: [] };
    const h = ne[0].r, d = [], i = []; let c = 0;
    for (const m of ne) { if (m.r !== h) err(`Cannot join side by side: one part has ${h} row${h === 1 ? '' : 's'} and another has ${m.r}.`, 'MATLAB:catenate:dimensionMismatch'); for (const x of m.d) d.push(x); if (cx) for (let j = 0; j < m.d.length; j++) i.push(m.i ? m.i[j] : 0); c += m.c; }
    return { r: h, c, d, i };
  }).filter((x, _, a) => x.d.length || a.length === 1);
  if (!hs.length) return t === 'cell' ? cellv(0, 0, []) : mat(0, 0, [], null, k);
  let out;
  if (hs.length === 1) out = hs[0];
  else {
    const c = hs[0].c, r = hs.reduce((s, h) => s + h.r, 0), d = new Array(r * c), i = cx ? new Array(r * c) : null; let o = 0;
    for (const h of hs) { if (h.c !== c) err(`Cannot stack rows of different lengths: one row has ${c} column${c === 1 ? '' : 's'} and another has ${h.c}.`, 'MATLAB:catenate:dimensionMismatch'); for (let y = 0; y < c; y++) for (let x = 0; x < h.r; x++) { d[o + x + y * r] = h.d[x + y * h.r]; if (cx) i[o + x + y * r] = h.i[x + y * h.r]; } o += h.r; }
    out = { r, c, d, i };
  }
  if (t !== 'm') return { t, r: out.r, c: out.c, d: out.d };
  return simp(mat(out.r, out.c, INT[k] ? out.d.map(x => fitInt(x, k)) : out.d, cx ? out.i : null, k));
}
function range(a, s, b) {
  if (s === 0 || (s > 0 && a > b) || (s < 0 && a < b) || a !== a || b !== b || s !== s) return mat(1, 0, []);
  const n = Math.floor((b - a) / s * (1 + 1e-15) + 1e-10) + 1; if (n > 2e7) err('This range has too many elements (over 20 million).');
  const d = new Array(n); for (let k = 0; k < n; k++) d[k] = a + k * s; return n === 1 ? a : row(d);
}
function isequal(a, b) {
  if (typeof a !== 'object') a = M(a); if (typeof b !== 'object') b = M(b);
  if (a.t !== b.t) return false; if (a.t === 'fn') return fnTxt(a) === fnTxt(b);
  if (a.r !== b.r || a.c !== b.c) return false;
  if (a.t === 'm') return a.d.every((x, j) => x === b.d[j] && (a.i ? a.i[j] : 0) === (b.i ? b.i[j] : 0));
  if (a.t === 'cell') return a.d.every((x, j) => isequal(x, b.d[j]));
  return a.d.every((m, j) => m.size === b.d[j].size && [...m].every(([k, v]) => b.d[j].has(k) && isequal(v, b.d[j].get(k))));
}

// ---------- interpreter ----------
const B = {}; // built-in functions, filled in by library.js: name -> (args, nargout, interp) => value or [values]
class Flow { constructor(k) { this.k = k; } }
const BRK = new Flow('break'), CNT = new Flow('continue'), RET = new Flow('return');
class NeedInput { constructor(prompt) { this.prompt = prompt; } }

class Interp {
  constructor(host) { this.host = host; this.base = { v: new Map() }; this.f = this.base; this.funcs = {}; this.files = {}; this.globals = new Map(); this.line = 0; this.depth = 0; this.ends = []; this.answers = []; this.persist = {}; this.stack = []; }
  out(s) { this.host.out(s); }
  loadFiles(files) { this.files = files; this.fileFns = {}; this.plain = {}; for (const [fn, src] of Object.entries(files)) { if (!/\.m$/.test(fn)) continue; try { const t = parse(src), nm = fn.slice(0, -2), first = Object.keys(t.funcs)[0]; if (!t.body.some(s => s.k !== 'nop') && first) { this.fileFns[nm] = { ...t.funcs[first], sib: t.funcs }; } else this.plain[nm] = t; } catch (e) { this.fileFns[nm(fn)] = { bad: e }; } } function nm(f) { return f.slice(0, -2); } }
  run(src) {
    const t = parse(src);
    Object.assign(this.funcs, t.funcs);
    this.f = this.base; this.depth = 0; this.ends = []; this.stack = [];
    this.block(t.body);
  }
  block(b) { for (let j = 0; j < b.length; j++) { const r = this.stmt(b[j]); if (r) return r; } }
  stmt(s) {
    this.line = s.line;
    switch (s.k) {
      case 'nop': return;
      case 'ex': {
        const e = s.e;
        if (e.k === 'id' && !this.f.v.has(e.n) && this.plain && this.plain[e.n] && !this.lookup(e.n) && !B[e.n]) { const p = this.plain[e.n]; Object.assign(this.funcs, p.funcs); this.block(p.body); return; }
        const vals = this.multi(e, 0);
        if (!vals.length) return;
        const isVar = e.k === 'id' && this.f.v.has(e.n);
        for (const v of vals) { if (!isVar) { this.share(v); this.f.v.set('ans', v); } if (!s.semi) this.out(display(isVar ? e.n : e.k === 'idx' && e.ty !== '(' ? 'ans' : 'ans', v).join('\n') + '\n'); }
        return;
      }
      case 'as': {
        if (s.lhs.length === 1) {
          const l = s.lhs[0];
          if (l.k === 'idx' && l.ty === '(' && s.rhs.k === 'mat' && !s.rhs.rows.length) this.assign(l, null, true);
          else if (l.k === 'id') { const v = this.ev(s.rhs); this.setVar(l.n, v); }
          else this.assign(l, this.ev(s.rhs));
        } else {
          const vals = this.multi(s.rhs, s.lhs.length);
          const need = s.lhs.reduce((m, l, j) => l ? j + 1 : m, 0);
          if (vals.length < need) err(vals.length ? `Only ${vals.length} output${vals.length > 1 ? 's are' : ' is'} available, but ${s.lhs.length} were asked for.` : 'This function returned no value.', 'MATLAB:maxlhs');
          s.lhs.forEach((l, j) => { if (l) { this.share(vals[j]); this.assign(l, vals[j]); } });
        }
        if (!s.semi) for (const l of s.lhs) if (l) { let b = l; while (b.k === 'idx') b = b.base; this.out(display(b.n, this.f.v.get(b.n)).join('\n') + '\n'); }
        return;
      }
      case 'if': for (const [c, b] of s.arms) if (truthy(this.ev(c))) return this.block(b); return s.els ? this.block(s.els) : undefined;
      case 'while': for (;;) { this.line = s.line; if (!truthy(this.ev(s.c))) return; const r = this.block(s.b); if (r === BRK) return; if (r === RET) return r; }
      case 'for': {
        const e = s.e;
        if (e.k === 'range') {
          const a = N(this.ev(e.a)), st = e.s ? N(this.ev(e.s)) : 1, b = N(this.ev(e.b)), n = st === 0 || a !== a || b !== b ? 0 : Math.floor((b - a) / st * (1 + 1e-15) + 1e-10) + 1;
          for (let k = 0; k < n; k++) { this.f.v.set(s.v, a + k * st); const r = this.block(s.b); if (r === BRK) break; if (r === RET) return r; }
          return;
        }
        const v = this.ev(e); if (typeof v !== 'object') { this.setVar(s.v, v); const r = this.block(s.b); return r === RET ? r : undefined; }
        const n = v.r === 0 ? 0 : v.c;
        for (let k = 0; k < n; k++) { this.setVar(s.v, v.str ? v.d[k] : getParen(v, [COLON, k + 1])); const r = this.block(s.b); if (r === BRK) break; if (r === RET) return r; }
        return;
      }
      case 'switch': {
        const v = this.ev(s.e), same = c => isStr(v) || isStr(c) ? eqStr(v, c) : numel(c) && numel(v) ? N(c) === N(v) : false;
        for (const [c, b] of s.cs) { const x = this.ev(c); if (x && x.t === 'cell' ? x.d.some(same) : same(x)) return this.block(b); }
        return s.d ? this.block(s.d) : undefined;
      }
      case 'try': {
        const f = this.f, d = this.depth, en = this.ends, st = this.stack.length;
        try { return this.block(s.b); } catch (e) {
          if (e instanceof NeedInput) throw e; if (e instanceof RangeError) e = new MError('Out of memory, or too many nested calls.');
          if (!(e instanceof MError)) throw e;
          this.f = f; this.depth = d; this.ends = en; this.stack.length = st; this.lasterr = e;
          if (s.id) this.f.v.set(s.id, struct({ message: str(e.message), identifier: str(e.id || '') })); return this.block(s.c);
        }
      }
      case 'break': return BRK; case 'continue': return CNT; case 'return': return RET;
      case 'global': (this.f.g = this.f.g || new Set()); for (const n of s.names) { this.f.g.add(n); if (!this.globals.has(n)) this.globals.set(n, mat(0, 0, [])); this.f.v.set(n, this.globals.get(n)); this.share(this.globals.get(n)); } return;
      case 'persistent': { const p = this.persist[this.f.name] = this.persist[this.f.name] || new Map(); this.f.p = p; for (const n of s.names) { if (!p.has(n)) p.set(n, s.init ? this.ev(s.init) : mat(0, 0, [])); this.share(p.get(n)); this.f.v.set(n, p.get(n)); } return; }
      case 'cmd': { const f = B[s.name]; if (!f) err(`Unrecognized command "${s.name}".`); f(s.args.map(a => str(a)), 0, this); return; }
    }
    err('Unknown statement.');
  }
  share(v) { if (typeof v === 'object' && v.t !== 'fn') v.sh = true; }
  setVar(n, v) { this.f.v.set(n, v); if (this.f.g && this.f.g.has(n)) { this.share(v); this.globals.set(n, v); } if (this.f.p && this.f.p.has(n)) { this.share(v); this.f.p.set(n, v); } }
  assign(l, rhs, del) {
    if (l.k === 'id') return this.setVar(l.n, rhs);
    const chain = []; let b = l; while (b.k === 'idx') { chain.unshift(b); b = b.base; }
    if (typeof rhs === 'object' && rhs) this.share(rhs);
    this.setVar(b.n, this.into(this.f.v.get(b.n), chain, 0, rhs, del));
  }
  into(v, ch, j, rhs, del) {
    if (j === ch.length) return rhs;
    const e = ch[j], last = j === ch.length - 1;
    if (e.ty === '.') {
      const n = e.dyn ? S(this.ev(e.dyn)) : e.name;
      if (v !== undefined && !(v.t === 'struct') && numel(v)) err(`This is a ${cls(v)}, not a struct, so it has no field "${n}".`);
      const o = v && v.t === 'struct' && v.d.length ? { ...v, d: v.d.map(m => new Map(m)) } : struct({}); delete o.sh;
      if (o.d.length > 1) err('Choose one element of the struct array first, like s(2).' + n);
      const old = o.d[0].get(n); if (old) this.share(old); o.d[0].set(n, this.into(old, ch, j + 1, rhs, del)); return o;
    }
    const a = this.args(e.args, v === undefined ? mat(0, 0, []) : v);
    if (e.ty === '{') {
      if (v === undefined || (v.t !== 'cell' && !numel(v))) v = cellv(0, 0, []);
      if (v.t !== 'cell') err(`"{ }" works only on a cell array, and this is a ${cls(v)}.`);
      let nv = rhs;
      if (!last) { let sub; try { sub = getParen(v, a); sub = sub.t === 'cell' ? sub.d[0] : sub; } catch (x) { sub = undefined; } if (sub) this.share(sub); nv = this.into(sub, ch, j + 1, rhs, del); }
      return setParen(v, a, cellv(1, 1, [nv]));
    }
    if (last) return del ? delParen(v === undefined ? err('This variable does not exist yet.') : v, a) : setParen(v, a, rhs);
    let sub; if (v !== undefined) { try { sub = getParen(v, a); } catch (x) { sub = undefined; } }
    let nv = this.into(sub, ch, j + 1, rhs, del);
    if (v && v.t === 'struct' && nv.t === 'struct' && v.d.length) { v = { ...v, d: v.d.map(m => new Map(m)) }; delete v.sh; for (const k of nv.d[0].keys()) for (const m of v.d) if (!m.has(k)) m.set(k, mat(0, 0, [])); const m = new Map(); for (const k of v.d[0].keys()) m.set(k, nv.d[0].get(k) ?? mat(0, 0, [])); nv = { ...nv, d: [m] }; }
    return setParen(v, a, nv);
  }
  args(list, base) {
    const o = [];
    for (let j = 0; j < list.length; j++) {
      const e = list[j];
      if (e.k === 'num') { o.push(e.v); continue; }
      if (e.k === 'colon') { o.push(base === undefined ? str(':') : COLON); continue; }
      if (base !== undefined) this.ends.push([base, j, list.length]);
      if (e.k === 'idx' && e.ty !== '(' ) o.push(...this.multi(e, 1)); else o.push(this.ev(e));
      if (base !== undefined) this.ends.pop();
    }
    return o;
  }
  ev(e) {
    switch (e.k) {
      case 'num': return e.v;
      case 'imag': return mat(1, 1, [0], [e.v]);
      case 'str': return str(e.v, e.dq);
      case 'par': return this.ev(e.e);
      case 'id': { const v = this.f.v.get(e.n); if (v !== undefined) { if (typeof v === 'object') v.sh = true; return v; } break; }
      case 'bin': {
        const op = e.op;
        if (op === '&&') { if (e.line) this.line = e.line; return truthy(this.ev(e.a)) && truthy(this.ev(e.b)); }
        if (op === '||') return truthy(this.ev(e.a)) || truthy(this.ev(e.b));
        const a = this.ev(e.a), b = this.ev(e.b);
        if (typeof a === 'number' && typeof b === 'number') switch (op) { case '+': return a + b; case '-': return a - b; case '*': case '.*': return a * b; case '/': case './': return a / b; case '<': return a < b; case '>': return a > b; case '==': return a === b; case '<=': return a <= b; case '>=': return a >= b; }
        if ((a && a.t === 'struct' && a.d[0].has('tf_')) || (b && b.t === 'struct' && b.d[0].has('tf_'))) return B.tfop([str(op), a, b], 1, this);
        return binop(op, a, b);
      }
      case 'un': {
        const v = this.ev(e.a);
        if (e.op === '-') { if (typeof v === 'number') return -v; if (v && v.t === 'struct') return this.call('tfop', [str('*'), -1, v], 1)[0]; const m = M(v); return simp(mat(m.r, m.c, m.d.map(x => -x), m.i && m.i.map(x => -x), INT[m.k] ? m.k : 'double')); }
        if (e.op === '+') return typeof v === 'number' ? v : dbl(v);
        if (typeof v === 'boolean') return !v; const m = M(v); return simp(mat(m.r, m.c, m.d.map(x => x ? 0 : 1), null, 'logical'));
      }
      case 'post': return transp(this.ev(e.a), e.op === "'");
      case 'range': { const a = this.ev(e.a), s = e.s ? N(this.ev(e.s)) : 1, b = this.ev(e.b); if (!numel(a) || !numel(b)) return mat(1, 0, []); return range(N(a), s, N(b)); }
      case 'mat': {
        const R = e.rows.map(r => { const o = []; for (const x of r) { if (x.k === 'idx') o.push(...this.multi(x, 1)); else o.push(this.ev(x)); } return o; });
        if (e.line) this.line = e.line; if (!R.length) return mat(0, 0, []); return concat(R);
      }
      case 'cell': {
        if (!e.rows.length) return cellv(0, 0, []);
        const R = e.rows.map(r => r.flatMap(x => (x.k === 'idx' ? this.multi(x, 1) : [this.ev(x)])).map(v => { this.share(v); return v; })), c = R[0].length;
        if (R.some(r => r.length !== c)) err('Every row of a cell array needs the same number of items.');
        const d = []; for (let j = 0; j < c; j++) for (let i = 0; i < R.length; i++) d.push(R[i][j]); return cellv(R.length, c, d);
      }
      case 'end': { const t = this.ends[this.ends.length - 1]; if (!t) err('"end" can be used only inside an index, like x(end).'); const [r, c] = dims(t[0]); return t[2] === 1 ? r * c : t[1] === 0 ? r : t[1] === 1 ? c : 1; }
      case 'fn': return { t: 'fn', n: e.n };
      case 'fh': { const cap = {}; const walk = x => { if (!x || typeof x !== 'object') return; if (Array.isArray(x)) { x.forEach(walk); return; } if (x.k === 'id' && !e.params.includes(x.n)) { const v = this.f.v.get(x.n); if (v !== undefined) { this.share(v); cap[x.n] = v; } } for (const q in x) if (typeof x[q] === 'object') walk(x[q]); }; walk(e.e); return { t: 'fn', params: e.params, e: e.e, cap, txt: e.txt }; }
      case 'colon': return str(':');
    }
    const v = this.multi(e, 1);
    if (!v.length) err(e.k === 'id' || (e.k === 'idx' && e.base.k === 'id') ? `"${e.k === 'id' ? e.n : e.base.n}" does not return a value here.` : 'This expression has no value.', 'MATLAB:minlhs');
    return v[0];
  }
  multi(e, nout) { // -> array of values
    if (e.k === 'id') {
      const v = this.f.v.get(e.n); if (v !== undefined) { if (typeof v === 'object') v.sh = true; return [v]; }
      this.line = e.line || this.line; return this.call(e.n, [], nout);
    }
    if (e.k !== 'idx') return [this.ev(e)];
    if (e.ty === '(' && e.base.k === 'id') {
      const n = e.base.n, v = this.f.v.get(n);
      if (v === undefined) { const a = this.args(e.args); this.line = e.line || this.line; return this.call(n, a, nout); }
      if (v.t === 'fn') { const a = this.args(e.args); return this.callFn(v, a, nout); }
      if (e.args.length === 1 && v.t === 'm') { const x = e.args[0]; if (x.k === 'id' || x.k === 'num') { const q = x.k === 'num' ? x.v : this.f.v.get(x.n); if (typeof q === 'number' && !v.i && v.k === 'double' && q >= 1 && q <= v.d.length && Number.isInteger(q)) return [v.d[q - 1]]; } }
      const a = this.args(e.args, v); this.line = e.line || this.line; return [getParen(v, a, n)];
    }
    const bs = e.base.k === 'idx' || e.base.k === 'id' ? this.multi(e.base, 1) : [this.ev(e.base)];
    if (bs.length !== 1) err('Expected one value here, but the expression gives ' + bs.length + '.');
    const b = bs[0];
    if (e.ty === '(') { if (b.t === 'fn') return this.callFn(b, this.args(e.args), nout); return [getParen(b, this.args(e.args, b))]; }
    if (e.ty === '{') {
      if (b.t !== 'cell') err(`"{ }" works only on a cell array, and this is a ${cls(b)}.`);
      const a = this.args(e.args, b); let r; if (b.str && typeof a[0] === 'number' && a.length === 1) return [getParen(b, a)]; r = getParen(b, a, e.base.n); r.d.forEach(x => this.share(x)); return r.d;
    }
    const n = e.dyn ? S(this.ev(e.dyn)) : e.name;
    if (!b || b.t !== 'struct') err(`This is a ${cls(b)}, not a struct, so it has no field "${n}".`);
    return b.d.map(m => { if (!m.has(n)) err(`The struct has no field "${n}". Its fields are: ${[...m.keys()].filter(k => k !== 'tf_').join(', ')}.`, 'MATLAB:nonExistentField'); const v = m.get(n); this.share(v); return v; });
  }
  lookup(n) { const l = this.f.sib && this.f.sib[n]; if (l) return l; if (this.funcs[n]) return this.funcs[n]; const f = this.fileFns && this.fileFns[n]; if (f && f.bad) { err(`${n}.m has an error on line ${f.bad.line}: ${f.bad.message}`); } return f; }
  has(n) { return !!(this.lookup(n) || B[n]); }
  call(n, a, nout) {
    const u = this.lookup(n); if (u) return this.user(u, a, nout);
    const f = Object.prototype.hasOwnProperty.call(B, n) ? B[n] : null;
    if (!f) { const near = suggest(n, [...this.f.v.keys(), ...Object.keys(this.funcs), ...Object.keys(this.fileFns || {}), ...Object.keys(B)]); err(`Unrecognized function or variable "${n}".` + (near ? ` Did you mean "${near}"?` : ''), 'MATLAB:UndefinedFunction'); }
    let r;
    try { r = f(a, nout, this); } catch (e) { if (e instanceof MError || e instanceof NeedInput || e instanceof Flow) throw e; if (e instanceof RangeError) throw new MError(/call stack/i.test(e.message) ? 'Too many nested calls (infinite recursion?).' : 'Out of memory: the array is too large.'); if (typeof console !== 'undefined' && console.log && globalThis.__KDBG) console.log('RAWBUILTINERR', n, e && e.stack && e.stack.split('\n').slice(0,5).join(' << '));
    if (a.length === 0 || a.some(x => x === undefined) || /undefined/.test(e.message)) err(`"${n}" was called with missing or wrong inputs.` + (typeof HELP !== 'undefined' && HELP[n] ? ` Use it like: ${HELP[n][0]}` : '')); throw e; }
    return r === undefined ? [] : Array.isArray(r) ? r.slice(0, Math.max(1, nout)) : [r];
  }
  callFn(f, a, nout = 1) {
    if (isStr(f)) return this.call(S(f), a, nout);
    if (!f || f.t !== 'fn') err('A function handle is needed here, like @sin or @(x) x.^2.');
    if (f.n) return this.call(f.n, a, nout);
    if (a.length > f.params.length && f.params[f.params.length - 1] !== 'varargin') err(`${f.txt} takes ${f.params.length} input${f.params.length === 1 ? '' : 's'}, but ${a.length} were given.`, 'MATLAB:TooManyInputs');
    const fr = { v: new Map(Object.entries(f.cap)), sib: this.f.sib }; f.params.forEach((p, j) => { if (p === 'varargin' && j === f.params.length - 1) fr.v.set(p, cellv(1, Math.max(0, a.length - j), a.slice(j))); else if (a[j] !== undefined) fr.v.set(p, a[j]); });
    return this.enter(fr, () => { if (f.e.k === 'id' || f.e.k === 'idx') return this.multi(f.e, nout); return [this.ev(f.e)]; });
  }
  fn1(f) { return (...x) => this.callFn(f, x, 1)[0]; }
  enter(fr, g) {
    if (++this.depth > 400) { this.depth = 0; err('Too many nested calls (more than 400). Check that the recursion stops.', 'MATLAB:recursionLimit'); }
    const pf = this.f, pe = this.ends; this.f = fr; this.ends = [];
    const r = g(); this.f = pf; this.ends = pe; this.depth--; return r;
  }
  user(u, a, nout) {
    const vin = u.params[u.params.length - 1] === 'varargin', vout = u.outs[u.outs.length - 1] === 'varargout';
    if (a.length > u.params.length && !vin) err(`Too many inputs: "${u.name}" takes ${u.params.length}, but ${a.length} were given.`, 'MATLAB:TooManyInputs');
    if (nout > u.outs.length && !vout) err(`Too many outputs: "${u.name}" returns ${u.outs.length}, but ${nout} were asked for.`, 'MATLAB:TooManyOutputs');
    const fr = { v: new Map(), sib: u.sib, name: u.name, nin: a.length, nout };
    u.params.forEach((p, j) => { if (vin && j === u.params.length - 1) fr.v.set(p, cellv(a.length > j ? 1 : 0, Math.max(0, a.length - j), a.slice(j))); else if (j < a.length && p !== '~') { this.share(a[j]); fr.v.set(p, a[j]); } });
    const ln = this.line; this.stack.push(u.name);
    const r = this.enter(fr, () => {
      this.block(u.b); const o = [];
      for (let j = 0; j < Math.max(1, nout) && j < u.outs.length + (vout ? 1e9 : 0); j++) {
        if (vout && j >= u.outs.length - 1) { const c = fr.v.get('varargout'), q = j - u.outs.length + 1; if (!c || q >= c.d.length) break; o.push(c.d[q]); continue; }
        const v = fr.v.get(u.outs[j]); if (v === undefined) { if (j < nout) err(`The output "${u.outs[j]}" of "${u.name}" was never given a value.`, 'MATLAB:unassignedOutputs'); break; } o.push(v);
      }
      return o;
    });
    this.stack.pop(); this.line = ln; return r;
  }
}
function suggest(n, all) {
  let best = null, bd = n.length < 4 ? 1.5 : 2.5; const l = n.toLowerCase();
  for (const w of all) { if (Math.abs(w.length - n.length) > 2) continue; const x = w.toLowerCase(); if (x === l) return w; let p = Array.from({ length: x.length + 1 }, (_, j) => j); for (let i = 1; i <= l.length; i++) { const q = [i]; for (let j = 1; j <= x.length; j++) q[j] = Math.min(q[j - 1] + 1, p[j] + 1, p[j - 1] + (l[i - 1] !== x[j - 1])); p = q; } const d = p[x.length] + (x[0] !== l[0] ? 0.6 : 0); if (d < bd) { bd = d; best = w; } }
  return best;
}
