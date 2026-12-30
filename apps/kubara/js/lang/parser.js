// Lexer and parser for the MATLAB-style language. Produces a plain-data syntax tree.
class MError extends Error { constructor(msg, line, id) { super(msg); this.line = line; this.id = id || ''; } }

const KEYWORDS = new Set(['if','elseif','else','end','for','while','switch','case','otherwise','break','continue','return','function','try','catch','global','persistent','parfor']);
const COMMANDS = new Set(['hold','grid','close','clear','clc','format','axis','figure','warning','colormap','shading','who','whos','clearvars','box','pkg','colorbar','legend','disp','more','help','tic','toc','drawnow','clf','cla','title','xlabel','ylabel']);

function lex(src) {
  const toks = [], stack = [];
  let i = 0, line = 1, start = true;
  const n = src.length;
  const prev = () => toks[toks.length - 1];
  const push = (t, v, sp) => { toks.push({ t, v, sp, line }); start = false; };
  while (i < n) {
    let c = src[i], sp = false;
    while (c === ' ' || c === '\t' || c === '\r') { sp = true; c = src[++i]; }
    if (i >= n) break;
    const inMat = stack.length && stack[stack.length - 1] !== '(';
    // block comment
    if (c === '%' && src[i + 1] === '{' && /^[ \t]*$/.test(src.slice(src.lastIndexOf('\n', i - 1) + 1, i)) && /^%\{[ \t\r]*(\n|$)/.test(src.slice(i, i + 80))) {
      let depth = 0;
      while (i < n) {
        let e = src.indexOf('\n', i); if (e < 0) e = n;
        const L = src.slice(i, e).trim();
        if (L === '%{') depth++; else if (L === '%}') depth--;
        i = Math.min(e + 1, n); line++;
        if (!depth) break;
      }
      start = true; continue;
    }
    if (c === '%' || (c === '#' && start)) { while (i < n && src[i] !== '\n') i++; continue; }
    if (c === '.' && src.startsWith('...', i)) { while (i < n && src[i] !== '\n') i++; i++; line++; if (toks.length) prev().cont = true; continue; }
    if (c === '\n') {
      i++;
      if (inMat) { if (prev() && prev().v !== ';' && prev().v !== '[' && prev().v !== '{') push('op', ';', sp); }
      else if (!stack.length) { push('nl', '\n', sp); start = true; }
      line++; continue;
    }
    if (prev() && prev().cont) { sp = true; prev().cont = false; }
    if (/[0-9]/.test(c) || (c === '.' && /[0-9]/.test(src[i + 1] || ''))) {
      const m = /^(0[xX][0-9a-fA-F]+|0[bB][01]+|(\d+\.?\d*|\.\d+)([eEdD][+-]?\d+)?)/.exec(src.slice(i, i + 400));
      let s = m[0];
      if (/\d\.$/.test(s) && /[*\/\\^']/.test(src[i + s.length] || '')) s = s.slice(0, -1); // 2.*x
      i += s.length;
      let im = false;
      if (/[ij]/.test(src[i] || '') && !/[A-Za-z0-9_]/.test(src[i + 1] || '')) { im = true; i++; }
      push(im ? 'imag' : 'num', Number(s.replace(/[dD](?=[+-]?\d)/, m => /^0x/i.test(s) ? m : 'e')), sp); continue;
    }
    if (/[A-Za-z_]/.test(c)) {
      const m = /^[A-Za-z_]\w*/.exec(src.slice(i, i + 200))[0];
      const wasStart = start;
      const afterDot = prev() && prev().v === '.' && !sp;
      if (wasStart && !stack.length && COMMANDS.has(m)) {
        const rest = /^(?:'[^'\n]*'|[^\n;,%'])*/.exec(src.slice(i + m.length))[0];
        if (/^[ \t]+('|[A-Za-z-][^=(]*$)/.test(rest) && !/^[ \t]+[-][ \t]/.test(rest)) {
          i += m.length + rest.length;
          push('cmd', { name: m, args: (rest.match(/'[^']*'|[^\s']+/g) || []).map(s => s.replace(/^'|'$/g, '')) }, sp); continue;
        }
      }
      i += m.length;
      if (KEYWORDS.has(m) && !afterDot && !(m === 'end' && stack.length)) { push('kw', m, sp); start = ['else','try','otherwise'].includes(m); }
      else push('id', m, sp);
      continue;
    }
    if (c === "'" || c === '"') {
      const p = prev();
      const val = p && (p.t === 'num' || p.t === 'imag' || p.t === 'id' || p.t === 'str' || p.v === ')' || p.v === ']' || p.v === '}' || p.v === "'" || p.v === ".'" || (p.t === 'kw' && p.v === 'end' && stack.length));
      if (c === "'" && val && !start && !(sp && inMat)) { i++; push('op', "'", sp); continue; }
      let j = i + 1, s = '';
      for (;;) {
        if (j >= n || src[j] === '\n') throw new MError('Text is not terminated: a closing ' + c + ' is missing.', line);
        if (src[j] === c) { if (src[j + 1] === c) { s += c; j += 2; continue; } break; }
        if (c === '"' && src[j] === '\\' && false) { }
        s += src[j++];
      }
      i = j + 1; push('str', s, sp); prev().dq = c === '"'; continue;
    }
    const three = src.substr(i, 2);
    if (!stack.length && (/^[-+*\/]=$/.test(three) && src[i + 2] !== '=' || /^(\+\+|--)\s*(;|,|\n|$)/.test(src.slice(i, i + 9)))) throw new MError(`"${three}" is not part of this language. Write it in full, like: x = x ${three[0]} ${three[1] === '=' ? 'value' : '1'}`, line);
    if (["==","~=","!=","<=",">=","&&","||",".*","./",".\\",".^",".'"].includes(three)) {
      i += 2; push('op', three === '!=' ? '~=' : three, sp); prev().sa = /\s/.test(src[i] || ' '); continue;
    }
    if ('+-*/\\^<>=&|~!()[]{},;:@.'.includes(c)) {
      i++;
      if (c === '(' || c === '[' || c === '{') stack.push(c);
      else if (c === ')' || c === ']' || c === '}') {
        const o = stack.pop();
        if (!o || '([{'.indexOf(o) !== ')]}'.indexOf(c)) throw new MError(o ? `Brackets do not match: found "${c}" while "${o}" was open.` : `Unexpected "${c}": no bracket is open.`, line);
        if (c !== ')' && prev() && prev().v === ';' ) toks.pop();
      }
      push('op', c === '!' ? '~' : c, sp); prev().sa = /\s/.test(src[i] || ' ');
      if (!stack.length && (c === ';' || c === ',')) start = true;
      continue;
    }
    throw new MError(`Invalid character "${c}".`, line);
  }
  if (stack.length) throw new MError(`A "${stack[stack.length - 1]}" was opened but never closed.`, line);
  push('nl', '\n'); push('eof', null);
  return toks;
}

function parse(src) {
  const T = lex(src); let p = 0;
  const funcs = {}, inMat = [false];
  const pk = () => T[p], nx = () => T[p++];
  const is = v => T[p].v === v && (T[p].t === 'op' || T[p].t === 'kw');
  const fail = (m, t = pk()) => { throw new MError(m, t.line); };
  const show = t => t.t === 'eof' ? 'end of the code' : t.t === 'nl' ? 'end of line' : `"${t.t === 'cmd' ? t.v.name : t.v}"`;
  const need = v => { if (!is(v)) fail(`Expected "${v}" but found ${show(pk())}.`); return nx(); };
  const skipNl = () => { while (pk().t === 'nl' || is(';') || is(',')) p++; };
  const endStmt = () => {
    if (is(';')) { p++; if (pk().t === 'nl') p++; return true; }
    if (is(',') || pk().t === 'nl') { p++; return false; }
    if (pk().t === 'eof') return false;
    if (pk().t === 'kw' && ['end','else','elseif','case','otherwise','catch'].includes(pk().v)) return false;
    fail(`Unexpected ${show(pk())}. Check for a missing operator, comma or bracket.`);
  };
  function block(stops) {
    const b = [];
    for (;;) {
      skipNl();
      const t = pk();
      if (t.t === 'eof') { if (stops.includes('eof')) return b; fail('A block (if, for, while, switch, try or function) is missing its "end".'); }
      if (t.t === 'kw' && stops.includes(t.v)) return b;
      b.push(stmt());
    }
  }
  function lhsList() { // after '['
    const L = [];
    while (!is(']')) {
      if (is(',')) { p++; continue; }
      if (is('~')) { p++; L.push(null); continue; }
      inMat.push(false); L.push(postfix()); inMat.pop();
    }
    p++; return L;
  }
  function isMultiAssign() {
    let d = 0, q = p;
    for (; T[q].t !== 'eof' && T[q].t !== 'nl'; q++) {
      if (T[q].t !== 'op') continue;
      if ('[({'.includes(T[q].v)) d++; else if ('])}'.includes(T[q].v) && !--d) break;
    }
    return T[q + 1] && T[q + 1].t === 'op' && T[q + 1].v === '=';
  }
  function checkL(e, t) { let b = e; while (b.k === 'idx') b = b.base; if (b.k !== 'id') fail('The left side of "=" must be a variable.', t); }
  function stmt() {
    const t = pk(), line = t.line;
    if (t.t === 'cmd') { p++; const s = { k: 'cmd', name: t.v.name, args: t.v.args, line }; endStmt(); return s; }
    if (t.t === 'kw') switch (t.v) {
      case 'if': {
        p++; const arms = []; let els = null;
        let c = expr(); endCond(); arms.push([c, block(['elseif','else','end'])]);
        for (;;) {
          if (is('elseif')) { p++; c = expr(); endCond(); arms.push([c, block(['elseif','else','end'])]); }
          else if (is('else')) { p++; els = block(['end']); }
          else { need('end'); break; }
        }
        endStmt(); return { k: 'if', arms, els, line };
      }
      case 'while': { p++; const c = expr(); endCond(); const b = block(['end']); p++; endStmt(); return { k: 'while', c, b, line }; }
      case 'for': case 'parfor': {
        p++; const par = is('(') && (() => { let d = 0, q = p; for (; T[q].t !== 'nl' && T[q].t !== 'eof'; q++) { if (T[q].v === '(') d++; else if (T[q].v === ')' && !--d) break; } return T[q + 1].t === 'nl' || [',',';'].includes(T[q + 1].v); })();
        if (par) p++;
        const v = nx(); if (v.t !== 'id') fail('A for loop needs a variable name, like: for k = 1:10', v);
        need('='); const e = expr(); if (par) { if (is(',')) { p++; expr(); } need(')'); }
        endCond(); const b = block(['end']); p++; endStmt(); return { k: 'for', v: v.v, e, b, line };
      }
      case 'switch': {
        p++; const e = expr(); skipNl(); const cs = []; let d = null;
        for (;;) {
          skipNl();
          if (is('case')) { p++; const c = expr(); endCond(); cs.push([c, block(['case','otherwise','end'])]); }
          else if (is('otherwise')) { p++; d = block(['case','otherwise','end']); }
          else { need('end'); break; }
        }
        endStmt(); return { k: 'switch', e, cs, d, line };
      }
      case 'try': {
        p++; const b = block(['catch','end']); let id = null, c = [];
        if (is('catch')) { const l = nx().line; if (pk().t === 'id' && pk().line === l && (T[p + 1].t === 'nl' || (T[p + 1].t === 'op' && [',',';'].includes(T[p + 1].v)))) id = nx().v; c = block(['end']); }
        need('end'); endStmt(); return { k: 'try', b, id, c, line };
      }
      case 'break': case 'continue': case 'return': p++; endStmt(); return { k: t.v, line };
      case 'global': case 'persistent': { p++; const names = []; while (pk().t === 'id') names.push(nx().v); let init = null; if (is('=')) { p++; init = expr(); } endStmt(); return { k: t.v, names, init, line }; }
      case 'function': func(); return { k: 'nop', line };
      default: fail(`"${t.v}" is not expected here.`);
    }
    if (is('[') && isMultiAssign()) {
      p++; const lhs = lhsList(); need('='); const rhs = expr();
      lhs.forEach(l => l && checkL(l, t));
      const semi = endStmt(); return { k: 'as', lhs, rhs, semi, line };
    }
    const e = expr();
    if (is('=')) {
      p++; checkL(e, t); let rhs = expr(); const lhs = [e];
      const semi = endStmt(); return { k: 'as', lhs, rhs, semi, line };
    }
    const semi = endStmt();
    return { k: 'ex', e, semi, line };
  }
  function endCond() { if (is(',') || is(';')) p++; }
  function func() {
    const line = nx().line; let outs = [];
    if (is('[')) { p++; while (!is(']')) { if (is(',')) { p++; continue; } outs.push(nx().v); } p++; need('='); }
    else if (T[p + 1].v === '=') { outs = [nx().v]; p++; }
    let name = nx(); if (name.t !== 'id') fail('A function needs a name.', name); name = name.v;
    const params = [];
    if (is('(')) { p++; while (!is(')')) { if (is(',')) { p++; continue; } if (is('~')) { p++; params.push('~'); continue; } if (pk().t !== 'id') fail('Function inputs must be names.'); params.push(nx().v); } p++; }
    const b = block(['end', 'function', 'eof']);
    if (is('end')) { p++; }
    funcs[name] = { name, params, outs, b, line };
  }
  // expressions, lowest precedence first
  const binL = (next, ops) => () => {
    let a = next();
    while (pk().t === 'op' && ops.includes(pk().v) && !matSplit()) { const o = nx(); a = { k: 'bin', op: o.v, a, b: next(), line: o.line }; }
    return a;
  };
  // inside [ ], "a -b" is two elements while "a - b" is one
  function matSplit() { const t = pk(); return inMat[inMat.length - 1] && t.sp && !t.sa && (t.v === '+' || t.v === '-'); }
  const oror = binL(() => andand(), ['||']), andand = binL(() => or1(), ['&&']), or1 = binL(() => and1(), ['|']), and1 = binL(() => cmp(), ['&']);
  const cmp = binL(() => range(), ['==','~=','<','>','<=','>=']);
  function range() {
    const a = add();
    if (is(':') && !(T[p + 1].v === ')' || T[p + 1].v === ',')) {
      p++; const b = add();
      if (is(':')) { p++; return { k: 'range', a, s: b, b: add() }; }
      return { k: 'range', a, s: null, b };
    }
    return a;
  }
  const add = binL(() => mul(), ['+','-']), mul = binL(() => unary(), ['*','/','\\','.*','./','.\\']);
  function unary() {
    if (pk().t === 'op' && ['-','+','~'].includes(pk().v)) { const o = nx(); return { k: 'un', op: o.v, a: unary(), line: o.line }; }
    return power();
  }
  function power() {
    let a = postfix();
    while (pk().t === 'op' && (pk().v === '^' || pk().v === '.^')) {
      const o = nx(); let b;
      if (['-','+','~'].includes(pk().v) && pk().t === 'op') { const u = nx(); b = { k: 'un', op: u.v, a: powArg() }; } else b = postfix();
      a = { k: 'bin', op: o.v, a, b, line: o.line };
    }
    return a;
  }
  function powArg() { if (['-','+','~'].includes(pk().v) && pk().t === 'op') { const u = nx(); return { k: 'un', op: u.v, a: powArg() }; } return postfix(); }
  function args(close) {
    const a = []; inMat.push(false);
    while (!is(close)) {
      if (is(',')) { p++; continue; }
      if (is(':') && (T[p + 1].v === ',' || T[p + 1].v === close)) { p++; a.push({ k: 'colon' }); }
      else if (pk().t === 'id' && T[p + 1].v === '=' && T[p + 1].t === 'op') { const nm = nx().v; p++; a.push({ k: 'str', v: nm }, expr()); }
      else a.push(expr());
      if (!is(close) && !is(',')) fail(`Expected "," or "${close}" but found ${show(pk())}.`);
    }
    p++; inMat.pop(); return a;
  }
  function postfix() {
    let e = atom();
    for (;;) {
      const t = pk(), m = inMat[inMat.length - 1];
      if (t.t !== 'op') return e;
      if (m && t.sp && t.v !== "'" ) { if (['(','{','.'].includes(t.v)) return e; }
      if (t.v === '(' && e.k !== 'num' && e.k !== 'str') { p++; e = { k: 'idx', ty: '(', base: e, args: args(')'), line: t.line }; }
      else if (t.v === '{' && (e.k === 'id' || e.k === 'idx')) { p++; e = { k: 'idx', ty: '{', base: e, args: args('}'), line: t.line }; }
      else if (t.v === '.' && (T[p + 1].t === 'id' || T[p + 1].t === 'kw')) { p++; e = { k: 'idx', ty: '.', base: e, name: nx().v, line: t.line }; }
      else if (t.v === '.' && T[p + 1].v === '(') { p += 2; inMat.push(false); const d = expr(); inMat.pop(); need(')'); e = { k: 'idx', ty: '.', base: e, dyn: d, line: t.line }; }
      else if (t.v === "'" || t.v === ".'") { p++; e = { k: 'post', op: t.v, a: e }; }
      else return e;
    }
  }
  function rows(close) {
    const R = []; let r = []; inMat.push(true);
    for (;;) {
      if (is(close)) { p++; if (r.length) R.push(r); break; }
      if (is(';')) { p++; if (r.length) R.push(r); r = []; continue; }
      if (is(',')) { p++; continue; }
      r.push(expr());
    }
    inMat.pop(); return R;
  }
  function atom() {
    const t = nx();
    switch (t.t) {
      case 'num': return { k: 'num', v: t.v };
      case 'imag': return { k: 'imag', v: t.v };
      case 'str': return { k: 'str', v: t.v, dq: t.dq };
      case 'id': return t.v === 'end' ? { k: 'end', line: t.line } : { k: 'id', n: t.v, line: t.line };
      case 'op':
        if (t.v === '(') { inMat.push(false); const e = expr(); inMat.pop(); need(')'); return { k: 'par', e }; }
        if (t.v === '[') return { k: 'mat', rows: rows(']'), line: t.line };
        if (t.v === '{') return { k: 'cell', rows: rows('}'), line: t.line };
        if (t.v === ':') return { k: 'colon' };
        if (t.v === '@') {
          if (is('(')) {
            p++; const ps = []; while (!is(')')) { if (is(',')) { p++; continue; } ps.push(nx().v); } p++;
            const s = p; inMat.push(false); const e = expr(); inMat.pop();
            let txt = ''; for (let q = s; q < p; q++) { const u = T[q]; const w = u.t === 'str' ? (u.dq ? `"${u.v}"` : `'${u.v}'`) : u.t === 'imag' ? u.v + 'i' : String(u.v); txt += (u.v === ',' ? ',' : w); }
            return { k: 'fh', params: ps, e, txt: `@(${ps.join(',')})${txt}` };
          }
          const nm = nx(); if (nm.t !== 'id') fail('A function handle needs a name after "@".', nm); return { k: 'fn', n: nm.v };
        }
    }
    if (t.t === 'op' && t.v === '=') fail('"=" assigns a value. To compare two values, use "==".', t);
    fail(`Unexpected ${show(t)}.`, t);
  }
  function expr() { return oror(); }
  const body = block(['eof']);
  return { body, funcs };
}
if (typeof module !== 'undefined') Object.assign(globalThis, { MError, lex, parse });
