/* npm test: checks the maths against known answers. No packages needed. */
const fs = require('fs'), vm = require('vm'), path = require('path');
const code = ['cas.js', 'numeric.js', 'circuit.js', 'formulas.js'].map(f => fs.readFileSync(path.join(__dirname, '../apps/calculator', f), 'utf8')).join('\n');
vm.runInThisContext(code + '\n;globalThis.T = { parse, simp, integrate, diff, agree, evalN, solveEq, solveSys, solveODE, solvePDE, matrixTool, distTool, statTool, laplace, Circuit, runDC, runTran, runAC, eng, PRESETS, FORMS, PROGS, solveFormula, runProg, boolTool };');
let ok = 0, bad = 0; const test = (n, f) => { try { if (f() === false) throw Error('wrong answer'); ok++; } catch (e) { bad++; console.log('FAIL', n, '-', e.message); } }, near = (a, b, t = 1e-6) => Math.abs(a - b) <= t * (1 + Math.abs(b)), good = o => o.check.every(c => c[1] !== false);
for (const s of ['x*e^x', 'x^2 sin(x)', 'ln(x)', 'e^x sin x', 'x atan(x)', 'asin(x)', 'x^2 e^(-x)', '1/(x^3+1)', 'sin(x)^4', 'sec(x)^3', 'sqrt(4-x^2)', 'x*sqrt(x+1)', '1/(1+e^x)', 'cos(ln x)', '1/(2+sin x)', 'ln(x)/x^2', '(2x+3)/(x^2+3x+2)', '1/(x^2+1)^2', 'e^sqrt(x)', 'sin(2x)/(1+sin(x)^2)'])
  test('integral of ' + s, () => { const f = T.simp(T.parse(s)), r = T.integrate(f, 'x'); return !!r && T.agree(T.diff(r, 'x'), f, 'x') === true; });
for (const s of ['x^2-5x+6=0', 'cos(x)=x', 'e^(2x)-3e^x+2=0', 'x^4+x+1=0', 'sqrt(x+3)=x-3']) test(s, () => good(T.solveEq(s, 'x')));
test('linear system', () => good(T.solveSys('2x+y-z=8\n-3x-y+2z=-11\n-2x+y+2z=-3')));
for (const [e, y, x1] of [["y''+3y'+2y=e^(-x)", '1,0', '8'], ["y''+4y=sin(2x)", '0,0', '10'], ["y'+2y=x", '1', '4'], ["y'=y(1-y)", '0.1', '10'], ["y'=x*y", '1', '2']]) test(e, () => good(T.solveODE(e, '0', y, x1)));
test('heat equation', () => good(T.solvePDE({ kind: 'heat', c: '0.1', L: '1', T: '1', f: 'sin(pi*x)', a0: '0', aL: '0' })));
test('wave equation', () => good(T.solvePDE({ kind: 'wave', c: '1', L: '1', T: '2', f: 'x*(1-x)', g: '0' })));
test('eigenvalues', () => good(T.matrixTool('eig', '2 1;1 2'))); test('Laplace', () => good(T.laplace('t^2 e^(-3t)')));
test('normal distribution', () => near(T.evalN(T.parse('normcdf(1.96)')), 0.9750021049)); test('logic', () => good(T.boolTool("A'B'C+A'BC+AB'C+ABC'+ABC")));
test('voltage divider', () => { const o = T.runDC('V1 in 0 12\nR1 in out 1k\nR2 out 0 2k'); return near(o.x[o.c.ix.out], 8); });
test('555 frequency', () => { const p = T.PRESETS.find(q => /555/.test(q[1])), hz = T.eng(T.runTran(p[2], 0.008, ['out']).table.r[0][4].replace(/\s/g, '')); return near(hz, 686, 0.05); });
for (const p of T.PRESETS) test('circuit: ' + p[1], () => good(T.runDC(p[2])));
for (const f of T.FORMS) test('formula: ' + f.n, () => { const v = Object.fromEntries(f.v.map(q => [q.k, +q.v])); v[f.v[0].k] = T.solveFormula(f, f.v[0].k, v).val; return f.v.every(q => T.solveFormula(f, q.k, v).val !== undefined); });
for (const p of T.PROGS) test('program: ' + p[0], () => T.runProg(p[1]).out.length > 0);
console.log(`${ok} passed, ${bad} failed`); process.exit(bad ? 1 : 0);
