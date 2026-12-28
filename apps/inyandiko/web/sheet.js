/* Excel and CSV: the formulas, how numbers look, and the table on the screen. */
"use strict";
/* ---------- formulas ---------- */
const Calc = (() => {
  class Err { constructor(t) { this.t = t; } toString() { return this.t; } }
  const E = (t) => new Err(t), bad = (v) => v instanceof Err, letters = (n) => { let s = ""; while (n) { s = String.fromCharCode(65 + (n - 1) % 26) + s; n = Math.floor((n - 1) / 26); } return s; }, col = (s) => [...s].reduce((a, c) => a * 26 + c.charCodeAt(0) - 64, 0);
  const spot = (r) => { const m = /^\$?([A-Z]{1,3})\$?(\d+)$/.exec(r); return m && [+m[2], col(m[1])]; };
  const TOK = /\s+|(\$?[A-Za-z]{1,3}:\$?[A-Za-z]{1,3}(?![\w(.]))|("(?:[^"]|"")*")|((?:'(?:[^']|'')+'|[A-Za-z_À-ÿ][\w.À-ÿ]*)!)|(\$?[A-Za-z]{1,3}\$?\d+(?![\w(.]))|(#(?:N\/A|DIV\/0!|VALUE!|REF!|NAME\?|NUM!|NULL!))|(\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|([A-Za-z_À-ÿ][\w.À-ÿ]*)|(<>|<=|>=|[-+*\/^&=<>%(),:;{}])/gy;
  function lex(s) { const out = []; TOK.lastIndex = 0; while (TOK.lastIndex < s.length) { const m = TOK.exec(s); if (!m) throw E("#NAME?"); const i = m.slice(1).findIndex((x) => x !== undefined); if (i >= 0) out.push({ k: "cols str sheet ref err num name op".split(" ")[i], v: m[0] }); } return out; }
  function parse(s) {
    const t = lex(s); let i = 0; const is = (v) => t[i] && t[i].k === "op" && t[i].v === v, need = (v) => { if (!is(v)) throw E("#NAME?"); i++; };
    const level = [["=", "<>", "<", ">", "<=", ">="], ["&"], ["+", "-"], ["*", "/"], ["^"]];
    function bin(n) { if (n === level.length) return unary(); let a = bin(n + 1); while (t[i] && t[i].k === "op" && level[n].includes(t[i].v)) { const o = t[i++].v; a = ["bin", o, a, bin(n + 1)]; } return a; }
    function unary() { if (is("-")) { i++; return ["neg", unary()]; } if (is("+")) { i++; return unary(); } let a = atom(); while (is("%")) { i++; a = ["bin", "/", a, ["v", 100]]; } return a; }
    function ref(sheet) { const a = t[i++]; if (a && a.k === "cols") { const [p, q] = a.v.toUpperCase().replace(/\$/g, "").split(":").map(col); return ["rng", sheet, 1, Math.min(p, q), 1048576, Math.max(p, q)]; } if (!a || a.k !== "ref") throw E("#REF!"); const p = spot(a.v.toUpperCase()); if (is(":")) { i++; const b = t[i++]; if (!b || b.k !== "ref") throw E("#REF!"); const q = spot(b.v.toUpperCase()); return ["rng", sheet, Math.min(p[0], q[0]), Math.min(p[1], q[1]), Math.max(p[0], q[0]), Math.max(p[1], q[1])]; } return ["ref", sheet, ...p]; }
    function atom() {
      const a = t[i]; if (!a) throw E("#NAME?");
      if (a.k === "num") { i++; return ["v", +a.v]; } if (a.k === "str") { i++; return ["v", a.v.slice(1, -1).replace(/""/g, '"')]; } if (a.k === "err") { i++; return ["v", E(a.v)]; }
      if (a.k === "sheet") { i++; return ref(a.v.slice(0, -1).replace(/^'|'$/g, "").replace(/''/g, "'")); } if (a.k === "ref" || a.k === "cols") return ref(null);
      if (a.k === "name") { i++; const n = a.v.toUpperCase().replace(/^_XLFN\./, ""); if (n === "TRUE" || n === "FALSE") { if (is("(")) { i++; need(")"); } return ["v", n === "TRUE"]; } if (!is("(")) throw E("#NAME?"); i++; const args = []; if (!is(")")) for (;;) { args.push(is(",") || is(";") || is(")") ? ["v", null] : bin(0)); if (is(",") || is(";")) { i++; continue; } break; } need(")"); if (!FN[n]) throw E("#NAME?"); return ["fn", n, args]; }
      if (is("(")) { i++; const x = bin(0); need(")"); return x; } throw E("#NAME?");
    }
    const r = bin(0); if (i < t.length) throw E("#NAME?"); return r;
  }
  const num = (v) => { if (bad(v)) throw v; if (Array.isArray(v)) v = v[0]?.[0]; if (v == null || v === "") return 0; if (typeof v === "boolean") return +v; if (typeof v === "number") return v; const n = +String(v).replace(/,/g, ""); if (isNaN(n)) throw E("#VALUE!"); return n; };
  const str = (v) => { if (bad(v)) throw v; if (Array.isArray(v)) v = v[0]?.[0]; return v == null ? "" : typeof v === "boolean" ? String(v).toUpperCase() : typeof v === "number" ? String(+v.toPrecision(15)) : String(v); };
  const yes = (v) => { if (typeof v === "string") { if (/^true$/i.test(v)) return true; if (/^false$/i.test(v)) return false; throw E("#VALUE!"); } return !!num(v); };
  const flat = (a) => a.flatMap((v) => Array.isArray(v) ? v.flat() : [v]);
  /** Numbers of a list: in a range only real numbers count, as in Excel. */
  const nums = (a) => a.flatMap((v) => { if (Array.isArray(v)) { const f = v.flat(); const e = f.find(bad); if (e) throw e; return f.filter((x) => typeof x === "number"); } return v == null ? [] : [num(v)]; });
  const cmp = (a, b) => { const k = (v) => typeof v === "number" ? 0 : typeof v === "string" ? 1 : 2; if (a == null) a = typeof b === "string" ? "" : typeof b === "boolean" ? false : 0; if (b == null) b = typeof a === "string" ? "" : typeof a === "boolean" ? false : 0; if (k(a) !== k(b)) return k(a) - k(b); if (typeof a === "string") { a = a.toLowerCase(); b = b.toLowerCase(); } return a < b ? -1 : a > b ? 1 : 0; };
  function test(c) { if (Array.isArray(c)) c = c[0]?.[0]; if (typeof c !== "string") return (v) => v === c || c == null && v === 0; const m = /^(<>|<=|>=|=|<|>)?(.*)$/s.exec(c), o = m[1] || "=", n = m[2] !== "" && !isNaN(+m[2]) ? +m[2] : null; if (n !== null) return (v) => typeof v === "number" ? { "=": v === n, "<>": v !== n, "<": v < n, ">": v > n, "<=": v <= n, ">=": v >= n }[o] : o === "<>"; const re = new RegExp("^" + m[2].replace(/[.+^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*").replace(/\?/g, ".") + "$", "is"); return (v) => { const h = re.test(v == null ? "" : String(v)); return o === "<>" ? !h : o === "=" ? h : typeof v === "string" && (o[0] === "<" ? cmp(v, m[2]) < 0 : cmp(v, m[2]) > 0) || o.length > 1 && h; }; }
  const DAY = 864e5, zero = Date.UTC(1899, 11, 30), toDate = (n) => new Date(zero + Math.round(num(n) * DAY)), serial = (y, m, d) => (Date.UTC(y, m - 1, d) - zero) / DAY, now = () => { const d = new Date(); return (d.getTime() - d.getTimezoneOffset() * 6e4 - zero) / DAY; };
  const round = (x, n, f) => { const k = 10 ** Math.trunc(n), y = Math.abs(x) * k; return Math.sign(x) * f(+y.toPrecision(15)) / k; };
  const need = (a) => { if (!a.length) throw E("#DIV/0!"); return a; }, mean = (a) => need(a).reduce((x, y) => x + y, 0) / a.length, dev = (a, p) => { if (a.length <= p) throw E("#DIV/0!"); const m = mean(a); return a.reduce((x, y) => x + (y - m) ** 2, 0) / (a.length - p); };
  const ok = (x) => { if (!isFinite(x)) throw E("#NUM!"); return x; }, m1 = (f) => (a) => ok(f(num(a))), sorted = (v) => nums([v]).sort((a, b) => a - b);
  const pick = (r, c, s) => { const k = flat([c]), t = flat([s ?? c]), f = test(r); return t.filter((v, i) => i < k.length && f(k[i]) && typeof v === "number"); };
  const many = (s, a) => flat([s]).filter((v, i) => { for (let j = 0; j < a.length; j += 2) if (!test(a[j + 1])(flat([a[j]])[i])) return false; return typeof v === "number"; });
  const find = (v, list, near) => { if (Array.isArray(v)) v = v[0]?.[0]; if (!near) { const f = typeof v === "string" ? test(v.replace(/^(?=[<>=])/, "=")) : (x) => cmp(x, v) === 0 && x != null; const i = list.findIndex(f); if (i < 0) throw E("#N/A"); return i; } let at = -1; list.forEach((x, i) => { if (x != null && typeof x === typeof v && (near > 0 ? cmp(x, v) <= 0 : cmp(x, v) >= 0)) at = i; }); if (at < 0) throw E("#N/A"); return at; };
  const sum = (a) => a.reduce((x, y) => x + y, 0);
  const FN = {
    SUM: (...a) => sum(nums(a)), PRODUCT: (...a) => nums(a).reduce((x, y) => x * y, 1), AVERAGE: (...a) => mean(nums(a)), MIN: (...a) => nums(a).reduce((x, y) => Math.min(x, y), Infinity) % Infinity || 0, MAX: (...a) => nums(a).reduce((x, y) => Math.max(x, y), -Infinity) % Infinity || 0,
    COUNT: (...a) => flat(a).filter((v) => typeof v === "number").length, COUNTA: (...a) => flat(a).filter((v) => v != null && v !== "").length, COUNTBLANK: (r) => flat([r]).filter((v) => v == null || v === "").length,
    COUNTIF: (r, c) => flat([r]).filter(test(c)).length, SUMIF: (r, c, s) => sum(pick(c, r, s)), AVERAGEIF: (r, c, s) => mean(pick(c, r, s)), SUMIFS: (s, ...a) => sum(many(s, a)), AVERAGEIFS: (s, ...a) => mean(many(s, a)), COUNTIFS: (...a) => flat([a[0]]).filter((_, i) => { for (let j = 0; j < a.length; j += 2) if (!test(a[j + 1])(flat([a[j]])[i])) return false; return true; }).length,
    AND: (...a) => flat(a).filter((v) => v != null).every(yes), OR: (...a) => flat(a).filter((v) => v != null).some(yes), NOT: (a) => !yes(a), XOR: (...a) => flat(a).filter(yes).length % 2 === 1,
    ROUND: (x, n = 0) => round(num(x), num(n), Math.round), ROUNDUP: (x, n = 0) => round(num(x), num(n), Math.ceil), ROUNDDOWN: (x, n = 0) => round(num(x), num(n), Math.floor), TRUNC: (x, n = 0) => round(num(x), num(n), Math.floor), INT: m1(Math.floor), ABS: m1(Math.abs), SIGN: m1(Math.sign), SQRT: m1(Math.sqrt), EXP: m1(Math.exp), LN: m1(Math.log), LOG10: m1(Math.log10), LOG: (x, b = 10) => ok(Math.log(num(x)) / Math.log(num(b))),
    POWER: (a, b) => ok(num(a) ** num(b)), MOD: (a, b) => { const n = num(b); if (!n) throw E("#DIV/0!"); return num(a) - n * Math.floor(num(a) / n); }, QUOTIENT: (a, b) => { if (!num(b)) throw E("#DIV/0!"); return Math.trunc(num(a) / num(b)); }, CEILING: (x, s = 1) => num(s) ? Math.ceil(num(x) / num(s)) * num(s) : 0, FLOOR: (x, s = 1) => { if (!num(s)) throw E("#DIV/0!"); return Math.floor(num(x) / num(s)) * num(s); },
    SIN: m1(Math.sin), COS: m1(Math.cos), TAN: m1(Math.tan), ASIN: m1(Math.asin), ACOS: m1(Math.acos), ATAN: m1(Math.atan), ATAN2: (x, y) => Math.atan2(num(y), num(x)), SINH: m1(Math.sinh), COSH: m1(Math.cosh), TANH: m1(Math.tanh), PI: () => Math.PI, RADIANS: m1((x) => x * Math.PI / 180), DEGREES: m1((x) => x * 180 / Math.PI), FACT: m1((x) => { let r = 1; for (let i = 2; i <= Math.min(x, 171); i++) r *= i; return x < 0 ? NaN : r; }), RAND: () => Math.random(), RANDBETWEEN: (a, b) => Math.floor(Math.random() * (num(b) - num(a) + 1)) + num(a),
    MEDIAN: (...a) => { const s = need(nums(a)).sort((x, y) => x - y), h = s.length >> 1; return s.length % 2 ? s[h] : (s[h - 1] + s[h]) / 2; }, STDEV: (...a) => Math.sqrt(dev(nums(a), 1)), STDEVP: (...a) => Math.sqrt(dev(nums(a), 0)), VAR: (...a) => dev(nums(a), 1), VARP: (...a) => dev(nums(a), 0), MODE: (...a) => { const c = new Map(); let b = null; for (const v of nums(a)) { c.set(v, (c.get(v) || 0) + 1); if (c.get(v) > 1 && (b === null || c.get(v) > c.get(b))) b = v; } if (b === null) throw E("#N/A"); return b; },
    LARGE: (r, k) => { const s = sorted(r); if (!(num(k) >= 1 && num(k) <= s.length)) throw E("#NUM!"); return s[s.length - num(k)]; }, SMALL: (r, k) => { const s = sorted(r); if (!(num(k) >= 1 && num(k) <= s.length)) throw E("#NUM!"); return s[num(k) - 1]; }, RANK: (v, r, o = 0) => { const n = num(v), s = nums([r]); if (!s.includes(n)) throw E("#N/A"); return s.filter((x) => yes(o) ? x < n : x > n).length + 1; },
    SUMPRODUCT: (...a) => { const f = a.map((x) => flat([x])); if (f.some((x) => x.length !== f[0].length)) throw E("#VALUE!"); return sum(f[0].map((_, i) => f.reduce((p, x) => { if (bad(x[i])) throw x[i]; return p * (typeof x[i] === "number" ? x[i] : 0); }, 1))); }, SUMSQ: (...a) => sum(nums(a).map((x) => x * x)),
    CONCATENATE: (...a) => a.map(str).join(""), CONCAT: (...a) => flat(a).map(str).join(""), TEXTJOIN: (d, skip, ...a) => flat(a).map(str).filter((x) => x || !yes(skip)).join(str(d)), LEFT: (s, n = 1) => str(s).slice(0, num(n)), RIGHT: (s, n = 1) => num(n) ? str(s).slice(-num(n)) : "", MID: (s, a, n) => str(s).substr(num(a) - 1, num(n)), LEN: (s) => str(s).length, UPPER: (s) => str(s).toUpperCase(), LOWER: (s) => str(s).toLowerCase(), PROPER: (s) => str(s).toLowerCase().replace(/(^|[^\p{L}])(\p{L})/gu, (_, a, b) => a + b.toUpperCase()), TRIM: (s) => str(s).trim().replace(/ +/g, " "), REPT: (s, n) => str(s).repeat(Math.min(1000, num(n))), SUBSTITUTE: (s, a, b) => str(a) ? str(s).split(str(a)).join(str(b)) : str(s), FIND: (a, s, n = 1) => { const i = str(s).indexOf(str(a), num(n) - 1); if (i < 0) throw E("#VALUE!"); return i + 1; }, SEARCH: (a, s, n = 1) => { const i = str(s).toLowerCase().indexOf(str(a).toLowerCase(), num(n) - 1); if (i < 0) throw E("#VALUE!"); return i + 1; }, VALUE: (s) => num(s), TEXT: (v, f) => look(num(v), str(f)), EXACT: (a, b) => str(a) === str(b),
    TODAY: () => Math.floor(now()), NOW: now, DATE: (y, m, d) => serial(num(y), num(m), num(d)), YEAR: (d) => toDate(d).getUTCFullYear(), MONTH: (d) => toDate(d).getUTCMonth() + 1, DAY: (d) => toDate(d).getUTCDate(), HOUR: (d) => toDate(d).getUTCHours(), MINUTE: (d) => toDate(d).getUTCMinutes(), WEEKDAY: (d, t = 1) => { const w = toDate(d).getUTCDay(); return num(t) === 2 ? (w + 6) % 7 + 1 : num(t) === 3 ? (w + 6) % 7 : w + 1; }, DAYS: (a, b) => num(a) - num(b),
    VLOOKUP: (v, r, c, near = true) => { const i = find(v, r.map((x) => x[0]), yes(near) ? 1 : 0); if (num(c) > r[0].length) throw E("#REF!"); return r[i][num(c) - 1] ?? 0; }, HLOOKUP: (v, r, c, near = true) => { const i = find(v, r[0], yes(near) ? 1 : 0); if (num(c) > r.length) throw E("#REF!"); return r[num(c) - 1][i] ?? 0; }, MATCH: (v, r, t = 1) => find(v, flat([r]), num(t)) + 1, INDEX: (r, a, b) => { if (!Array.isArray(r)) r = [[r]]; let y = num(a ?? 1), x = num(b ?? 1); if (r.length === 1 && b === undefined) { x = y; y = 1; } const v = r[y - 1]?.[x - 1]; if (v === undefined) throw E("#REF!"); return v ?? 0; }, XLOOKUP: (v, k, r, none) => { try { return flat([r])[find(v, flat([k]), 0)] ?? 0; } catch (e) { if (none !== undefined) return none; throw e; } },
    ROWS: (r) => Array.isArray(r) ? r.length : 1, COLUMNS: (r) => Array.isArray(r) ? r[0].length : 1, PMT: (r, n, p, f = 0) => { r = num(r); n = num(n); if (!r) return -(num(p) + num(f)) / n; const k = (1 + r) ** n; return -(num(p) * k + num(f)) * r / (k - 1); }, FV: (r, n, p, v = 0) => { r = num(r); n = num(n); if (!r) return -(num(v) + num(p) * n); const k = (1 + r) ** n; return -(num(v) * k + num(p) * (k - 1) / r); }, NPV: (r, ...a) => sum(nums(a).map((v, i) => v / (1 + num(r)) ** (i + 1))),
    ISBLANK: (v) => v == null, ISNUMBER: (v) => typeof v === "number", ISTEXT: (v) => typeof v === "string", NA: () => { throw E("#N/A"); }
  };
  for (const [a, b] of [["STDEV.S", "STDEV"], ["STDEV.P", "STDEVP"], ["VAR.S", "VAR"], ["VAR.P", "VARP"], ["RANK.EQ", "RANK"], ["MODE.SNGL", "MODE"], ["CEILING.MATH", "CEILING"], ["FLOOR.MATH", "FLOOR"]]) FN[a] = FN[b];
  const LAZY = { IF: 1, IFERROR: 1, IFNA: 1, IFS: 1, ISERROR: 1, CHOOSE: 1, SWITCH: 1, ROW: 1, COLUMN: 1 }; for (const k in LAZY) FN[k] ??= LAZY;
  /** One book. get(sheet, row, col) gives {v} of a cell. It remembers results until reset(). */
  class Book {
    constructor(get) { this.get = get; this.memo = new Map(); this.trees = new Map(); this.busy = new Set(); }
    reset() { this.memo.clear(); }
    cell(sheet, y, x) {
      const c = this.get(sheet, y, x); if (!c) return null; const v = c.v; if (typeof v !== "string" || v[0] !== "=" || v.length < 2 || c.t) return v;
      const k = sheet + "!" + y + "," + x; if (this.memo.has(k)) return this.memo.get(k); if (this.busy.has(k)) return E("#LOOP!");
      let r; if (c.lock) r = c.c ?? null; else { this.busy.add(k); try { let t = this.trees.get(v); if (!t) this.trees.set(v, t = parse(v.slice(1))); r = this.run(t, { sheet, y, x }); if (Array.isArray(r)) r = r[0]?.[0]; r ??= 0; if (typeof r === "number" && !isFinite(r)) r = E("#NUM!"); } catch (e) { r = bad(e) ? e : e instanceof RangeError ? E("#LOOP!") : E("#VALUE!"); } this.busy.delete(k); if (bad(r) && r.t === "#NAME?" && c.c !== undefined && c.c !== null && !c.new) r = c.c; }
      this.memo.set(k, r); return r;
    }
    run(t, at) {
      switch (t[0]) {
        case "v": return t[1];
        case "neg": return -num(this.run(t[1], at));
        case "ref": { const v = this.cell(t[1] ?? at.sheet, t[2], t[3]); return v; }
        case "rng": { const s = t[1] ?? at.sheet, [h, w] = this.get.size(s), out = []; for (let y = t[2]; y <= Math.min(t[4], Math.max(h, t[2])); y++) { const r = []; for (let x = t[3]; x <= Math.min(t[5], Math.max(w, t[5] - t[3] < 60 ? t[5] : w)); x++) r.push(this.cell(s, y, x)); out.push(r); } return out; }
        case "bin": { const o = t[1], a = this.run(t[2], at), b = this.run(t[3], at); if (bad(a)) return a; if (bad(b)) return b; if (o === "&") return str(a) + str(b); if ("+-*/^".includes(o)) { const p = num(a), q = num(b); if (o === "/" && !q) return E("#DIV/0!"); return o === "+" ? clean(p + q, p, q) : o === "-" ? clean(p - q, p, q) : o === "*" ? p * q : o === "/" ? p / q : p ** q; } const c = cmp(Array.isArray(a) ? a[0][0] : a, Array.isArray(b) ? b[0][0] : b); return { "=": c === 0, "<>": c !== 0, "<": c < 0, ">": c > 0, "<=": c <= 0, ">=": c >= 0 }[o]; }
        default: { const n = t[1], a = t[2], go = (i) => this.run(a[i], at), safe = (i) => { try { return go(i); } catch (e) { return bad(e) ? e : E("#VALUE!"); } };
          if (n === "IF") { const c = go(0); if (bad(c)) return c; return yes(c) ? a[1] ? go(1) : true : a[2] ? go(2) : false; } if (n === "IFERROR") { const v = safe(0); return bad(v) ? go(1) : v; } if (n === "IFNA") { const v = safe(0); return bad(v) && v.t === "#N/A" ? go(1) : v; } if (n === "ISERROR") return bad(safe(0)); if (n === "IFS") { for (let i = 0; i < a.length; i += 2) if (yes(go(i))) return go(i + 1); return E("#N/A"); } if (n === "CHOOSE") return a[num(go(0))] ? go(num(go(0))) : E("#VALUE!"); if (n === "SWITCH") { const v = go(0); let i = 1; for (; i + 1 < a.length; i += 2) if (cmp(v, go(i)) === 0) return go(i + 1); return i < a.length ? go(i) : E("#N/A"); }
          if (n === "ROW" || n === "COLUMN") return a.length ? a[0][n === "ROW" ? 2 : 3] : n === "ROW" ? at.y : at.x;
          const v = a.map((_, i) => go(i)), e = v.find(bad); return e && !/^IS|^COUNT/.test(n) ? e : FN[n](...v.map((x) => x === null && !/^(COUNT|IS|AND|OR|AVERAGE|MIN|MAX|TEXTJOIN|XLOOKUP|INDEX)/.test(n) ? undefined ?? 0 : x)); }
      }
    }
  }
  /** 0.1 + 0.2 - 0.3 is zero in a table. */
  const clean = (r, a, b) => Math.abs(r) < 1e-15 * Math.max(Math.abs(a), Math.abs(b)) * 8 ? 0 : r;
  /** The formula as it reads after it moves dy rows and dx columns. */
  const move = (f, dy, dx) => f.replace(/"(?:[^"]|"")*"|'(?:[^']|'')+'!|(\$?)([A-Za-z]{1,3})(\$?)(\d+)(?![\w(.])/g, (m, a, c, b, r) => { if (!c) return m; const x = a ? col(c.toUpperCase()) : col(c.toUpperCase()) + dx, y = b ? +r : +r + dy; return x < 1 || y < 1 ? "#REF!" : a + letters(x) + b + y; });

  /* ---------- how a number looks ---------- */
  const MON = "January February March April May June July August September October November December".split(" "), WD = "Sunday Monday Tuesday Wednesday Thursday Friday Saturday".split(" ");
  const general = (v) => { if (Number.isInteger(v) && Math.abs(v) < 1e15) return String(v); const a = Math.abs(v); return a && (a >= 1e15 || a < 1e-9) ? v.toExponential(5).replace(/\.?0+e/, "E") : String(+v.toPrecision(10)); };
  function look(v, f) {
    if (!f || f === "General" || f === "@") return general(v);
    const part = f.split(";"), use = v < 0 && part[1] !== undefined ? part[1] : v === 0 && part[2] !== undefined ? part[2] : part[0], minus = v < 0 && part[1] === undefined;
    const p = use.replace(/\[\$([^\]-]*)[^\]]*\]/g, '"$1"').replace(/\[[^\]]*\]/g, "").replace(/_./g, " ").replace(/\*./g, "");
    if (/[ymdhs]/i.test(p.replace(/"[^"]*"|\\./g, "")) && !/[0#]/.test(p.replace(/"[^"]*"|\\./g, "").replace(/s\.0+/, "s"))) {
      const d = new Date(zero + Math.round(v * DAY)), two = (n) => String(n).padStart(2, "0"), h12 = /am\/pm|a\/p/i.test(p); let hour = false;
      return p.replace(/"([^"]*)"|\\(.)|(am\/pm|a\/p)|(y+|m+|d+|h+|s+(?:\.0+)?)/gi, (m, q, x, ap, k) => { if (q !== undefined) return q; if (x) return x; if (ap) return d.getUTCHours() < 12 ? "AM" : "PM"; const c = k[0].toLowerCase(), n = k.length; if (c === "y") return n > 2 ? d.getUTCFullYear() : two(d.getUTCFullYear() % 100); if (c === "d") return n === 1 ? d.getUTCDate() : n === 2 ? two(d.getUTCDate()) : WD[d.getUTCDay()].slice(0, n === 3 ? 3 : 20); if (c === "h") { hour = true; const h = h12 ? d.getUTCHours() % 12 || 12 : d.getUTCHours(); return n > 1 ? two(h) : h; } if (c === "s") return n > 1 ? two(d.getUTCSeconds()) : d.getUTCSeconds(); if (hour) { hour = false; return n > 1 ? two(d.getUTCMinutes()) : d.getUTCMinutes(); } const mo = d.getUTCMonth(); return n === 1 ? mo + 1 : n === 2 ? two(mo + 1) : n === 3 ? MON[mo].slice(0, 3) : MON[mo]; });
    }
    const m = /[#0?][#0?,]*(?:\.[#0?]*)?(?:E[+-]0+)?/i.exec(p.replace(/"[^"]*"|\\./g, (x) => "\u0001".repeat(x.length))), lit = (s) => s.replace(/"([^"]*)"|\\(.)/g, "$1$2"); if (!m) return lit(p);
    let n = Math.abs(v), core = m[0]; if (/%/.test(p)) n *= 100; const sci = /E/i.test(core), [i, d = ""] = core.replace(/E.*/i, "").split("."); const thin = /,+$/.exec(i); if (thin) n /= 1000 ** thin[0].length;
    const most = d.length, least = (d.match(/0/g) || []).length; let s = sci ? n.toExponential(most).replace(/e([+-])(\d)$/, "E$10$2").replace("e", "E") : round(n, most, Math.round).toFixed(most);
    if (!sci) { let [a, b = ""] = s.split("."); while (b.length > least && b.endsWith("0")) b = b.slice(0, -1); a = a.padStart((i.match(/0/g) || []).length, "0"); if (a === "0" && !i.includes("0")) a = ""; if (/[#0?],[#0?]/.test(i)) a = a.replace(/\B(?=(\d{3})+$)/g, ","); s = b ? a + "." + b : a; }
    return (minus && +s.replace(/,/g, "") !== 0 ? "-" : "") + lit(p.slice(0, m.index)) + s + lit(p.slice(m.index + core.length));
  }
  return { Book, letters, col, spot, move, look, bad };
})();

/* ---------- the table ---------- */
function openSheet(j) {
  clear();
  const { letters, spot } = Calc, sheets = j.sheets.map((s) => ({ ...s, edits: new Set(), rows: 0, cols: 0, shown: 150 })), looks = j.looks; let S = sheets[0];
  for (const s of sheets) { for (const r in s.cells) { const [y, x] = spot(r); s.rows = Math.max(s.rows, y); s.cols = Math.max(s.cols, x); } s.hide = new Set(); s.join = {}; for (const m of s.merged) { const [a, b] = m.split(":").map(spot); if (!b || b[1] > 702) continue; s.join[letters(a[1]) + a[0]] = [Math.min(b[0], 2000) - a[0] + 1, b[1] - a[1] + 1]; for (let y = a[0]; y <= Math.min(b[0], 2000); y++) for (let x = a[1]; x <= b[1]; x++) if (y !== a[0] || x !== a[1]) s.hide.add(letters(x) + y); } }
  const byName = new Map(sheets.map((s) => [s.name.toLowerCase(), s])), get = (n, y, x) => { const s = byName.get(String(n).toLowerCase()); return s ? s.cells[letters(x) + y] : { v: "=#REF!" }; }; get.size = (n) => { const s = byName.get(String(n).toLowerCase()); return s ? [s.rows, s.cols] : [0, 0]; };
  const book = new Calc.Book(get), value = (s, r) => { const [y, x] = spot(r); return book.cell(s.name, y, x); };
  const raw = (c) => c ? c.t ? "'" + c.v : c.v === true ? "TRUE" : c.v === false ? "FALSE" : c.v ?? "" : "";
  function text(c, v) { if (v == null) return ""; if (Calc.bad(v)) return v.t; if (typeof v === "boolean") return String(v).toUpperCase(); if (typeof v === "string") return v; return Calc.look(v, c && looks[c.s]?.n); }

  const at = { y: 1, x: 1, y2: 1, x2: 1 }, ref = () => letters(at.x) + at.y;
  const where = el("b", { textContent: "A1" }), fx = el("input", { "aria-label": "Content of the cell", autocomplete: "off", spellcheck: false, enterKeyHint: "done", autocapitalize: "off" });
  const grid = el("div", { id: "grid", tabIndex: 0, role: "application", "aria-label": "Table. Use the arrow keys, and type to change a cell." }), tabs = el("div", { id: "tabs", role: "tablist" }), sumr = el("span", { id: "sum" });
  page.append(el("div", { id: "sheet" }, el("div", { id: "fx" }, where, fx), grid, tabs));
  let tds = new Map(), heads = [], sides = [];
  const wide = (s, x) => { const w = s.widths[letters(x)]; return w ? Math.round(Math.min(w, 80) * 7.4 + 10) : 96; };

  function paint(td, r) {
    const c = S.cells[r], v = c ? value(S, r) : null, k = c && looks[c.s] || {}, st = td.style; td.textContent = text(c, v);
    td.className = (typeof v === "number" ? "num" : "") + (k.w ? " wrap" : "") + (Calc.bad(v) ? " bad" : ""); st.cssText = ""; if (k.b) st.fontWeight = 700; if (k.i) st.fontStyle = "italic"; if (k.u) st.textDecoration = "underline";
    if (k.f) { st.background = "#" + k.f; st.color = "#" + (k.c || "17251E"); } else if (k.c && !/^0+$/.test(k.c)) st.color = "#" + k.c; if (k.a === "center" || k.a === "right" || k.a === "left") st.textAlign = k.a;
  }
  function draw() {
    const R = Math.max(30, Math.min(S.rows + 12, S.shown)), C = Math.max(12, Math.min(S.cols + 3, 200)); tds = new Map(); heads = []; sides = [];
    const cg = el("colgroup", {}, el("col", { style: "width:46px" }), ...Array.from({ length: C }, (_, i) => el("col", { style: `width:${wide(S, i + 1)}px` })));
    const body = el("tbody"), hr = el("tr", {}, el("th"), ...Array.from({ length: C }, (_, i) => heads[i + 1] = el("th", { textContent: letters(i + 1), data: { x: i + 1 } })));
    for (let y = 1; y <= R; y++) { const tr = el("tr", {}, sides[y] = el("th", { textContent: y, data: { y } })); for (let x = 1; x <= C; x++) { const r = letters(x) + y; if (S.hide.has(r)) continue; const td = document.createElement("td"); td.dataset.y = y; td.dataset.x = x; const q = S.join[r]; if (q) { td.rowSpan = q[0]; td.colSpan = q[1]; } if (S.cells[r]) paint(td, r); tds.set(r, td); tr.append(td); } body.append(tr); }
    grid.replaceChildren(el("table", {}, cg, el("thead", {}, hr), body)); S.R = R; S.C = C;
    if (S.rows + 12 > S.shown) grid.append(el("button", { type: "button", id: "more", textContent: "Show more rows", onclick: () => { S.shown += 400; draw(); mark(); } }));
    if (S.cut) grid.append(el("p", { className: "note", textContent: "This table is very long. Only the first part is shown, and the rest stays in the file." }));
  }
  const again = () => { book.reset(); for (const [r, td] of tds) if (S.cells[r] || td.textContent) paint(td, r); };
  const area = () => [Math.min(at.y, at.y2), Math.min(at.x, at.x2), Math.max(at.y, at.y2), Math.max(at.x, at.x2)];
  let lit = [];
  function mark(scroll) {
    for (const x of lit) x.classList.remove("at", "in", "on"); lit = []; const [a, b, c, d] = area(), put = (n, k) => { if (n) { n.classList.add(k); lit.push(n); } };
    if (a !== c || b !== d) for (let y = a; y <= c; y++) for (let x = b; x <= d; x++) put(tds.get(letters(x) + y), "in"); put(tds.get(ref()), "at"); for (let x = b; x <= d; x++) put(heads[x], "on"); for (let y = a; y <= c; y++) put(sides[y], "on");
    where.textContent = ref(); const cell = S.cells[ref()]; if (document.activeElement !== fx) fx.value = raw(cell); fx.readOnly = !!cell?.lock;
    const n = []; if (a !== c || b !== d) for (let y = a; y <= c; y++) for (let x = b; x <= d; x++) { const r = letters(x) + y; if (S.cells[r]) { const v = value(S, r); if (typeof v === "number") n.push(v); } } const t = n.reduce((p, q) => p + q, 0); sumr.textContent = n.length > 1 ? `Sum ${Calc.look(t, "#,##0.##").replace(/\.$/, "")}   Average ${Calc.look(t / n.length, "#,##0.##").replace(/\.$/, "")}   Count ${n.length}` : "";
    if (scroll) { const td = tds.get(`${letters(at.x2)}${at.y2}`); if (td) { const g = grid.getBoundingClientRect(), q = td.getBoundingClientRect(); if (q.left < g.left + 46) grid.scrollLeft -= g.left + 46 - q.left; else if (q.right > g.right - 14) grid.scrollLeft += q.right - g.right + 14; if (q.top < g.top + 28) grid.scrollTop -= g.top + 28 - q.top; else if (q.bottom > g.bottom - 14) grid.scrollTop += q.bottom - g.bottom + 14; } }
  }
  const goto = (y, x, more) => { y = Math.max(1, Math.min(S.R, y)); x = Math.max(1, Math.min(S.C, x)); if (more) Object.assign(at, { y2: y, x2: x }); else Object.assign(at, { y, x, y2: y, x2: x }); mark(true); };

  /* changes, with undo */
  const done = [], undone = [];
  function parse(t) { const s = String(t); if (s === "") return null; if (s[0] === "'") return { v: s.slice(1), t: 1 }; if (s[0] === "=" && s.length > 1) return { v: s }; if (/^-?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s.trim()) && !/^-?0\d/.test(s.trim())) return { v: +s }; const m = /^(-?\d+(?:\.\d+)?)%$/.exec(s.trim()); if (m) return { v: +(m[1] / 100).toPrecision(15) }; if (/^-?\d{1,3}(,\d{3})+(\.\d+)?$/.test(s.trim())) return { v: +s.replace(/,/g, "") }; if (/^(true|false)$/i.test(s)) return { v: /^t/i.test(s) }; return { v: s }; }
  /** list: [[ref, new cell or null]] */
  function change(list, sheet = S, log = done) {
    const old = []; let locked = false;
    for (const [r, c] of list) { const was = sheet.cells[r]; if (was?.lock) { locked = true; continue; } old.push([r, was]); const [y, x] = spot(r); if (c) { sheet.cells[r] = { ...c, s: c.s ?? was?.s, new: 1 }; sheet.rows = Math.max(sheet.rows, y); sheet.cols = Math.max(sheet.cols, x); } else if (was?.s !== undefined) sheet.cells[r] = { v: null, s: was.s }; else delete sheet.cells[r]; sheet.edits.add(r); }
    if (locked) toast("A formula that fills several cells cannot be changed here."); if (!old.length) return;
    log.push([sheet, old]); if (log === done && !change.back) undone.length = 0; touch(); if (sheet !== S) tab(sheet); if (S.rows + 12 > S.R && S.R < S.shown || S.cols + 3 > S.C && S.C < 200) { book.reset(); draw(); } else again(); mark();
  }
  const back = (from, to) => { const x = from.pop(); if (!x) return; change.back = true; change(x[1].map(([r, c]) => [r, c && c.v != null ? c : null]), x[0], to); change.back = false; for (const [r, c] of x[1]) if (c && !c.new) { x[0].cells[r] = c; } again(); mark(); };

  /* writing in a cell */
  let ed = null;
  function edit(start) {
    const td = tds.get(ref()); if (!td || S.cells[ref()]?.lock) return; const g = grid.getBoundingClientRect(), q = td.getBoundingClientRect();
    ed = el("input", { id: "cell", value: start ?? raw(S.cells[ref()]), spellcheck: false, autocomplete: "off", autocapitalize: "off", "aria-label": "Cell " + ref() }); Object.assign(ed.style, { left: q.left - g.left + grid.scrollLeft + "px", top: q.top - g.top + grid.scrollTop + "px", width: Math.max(q.width, 120) + "px", height: q.height + "px" });
    grid.style.position = "relative"; grid.append(ed); ed.focus({ preventScroll: true }); if (start === undefined) ed.setSelectionRange(ed.value.length, ed.value.length); const me = ed, r = ref(); ed.oninput = () => fx.value = me.value;
    ed.onblur = () => end(true, r); ed.onkeydown = (e) => { if (e.key === "Enter" || e.key === "Tab") { e.preventDefault(); e.stopPropagation(); end(true, r); e.key === "Enter" ? goto(at.y + (e.shiftKey ? -1 : 1), at.x) : goto(at.y, at.x + (e.shiftKey ? -1 : 1)); grid.focus({ preventScroll: true }); } else if (e.key === "Escape") { e.stopPropagation(); end(false, r); grid.focus({ preventScroll: true }); } else e.stopPropagation(); };
  }
  function end(keep, r) { if (!ed) return; const v = ed.value, x = ed; ed = null; x.onblur = null; x.remove(); if (keep && v !== String(raw(S.cells[r]))) change([[r, parse(v)]]); else mark(); }
  fx.onkeydown = (e) => { if (e.key === "Enter" || e.key === "Tab") { e.preventDefault(); const r = ref(); fx.blur(); goto(spot(r)[0] + 1, spot(r)[1]); grid.focus({ preventScroll: true }); } if (e.key === "Escape") { fx.value = raw(S.cells[ref()]); grid.focus(); } };
  let fxAt = "A1", fxSheet = S; fx.onfocus = () => { fxAt = ref(); fxSheet = S; }; fx.onblur = () => { if (fx.value !== String(raw(fxSheet.cells[fxAt])) && !fx.readOnly) change([[fxAt, parse(fx.value)]], fxSheet); };

  /* pointer and keys */
  let drag = false; const hit = (e) => { const t = document.elementFromPoint(e.clientX, e.clientY)?.closest?.("#grid td"); return t && [+t.dataset.y, +t.dataset.x]; };
  grid.addEventListener("pointerdown", (e) => { if (e.target.id === "cell" || e.target.closest("button")) return; const th = e.target.closest("th"), p = hit(e), touchy = e.pointerType === "touch"; if (ed) end(true, ref()); else if (document.activeElement === fx) fx.blur();
    if (th?.dataset.x) { Object.assign(at, { y: 1, x: +th.dataset.x, y2: Math.max(1, S.rows), x2: +th.dataset.x }); return mark(); } if (th?.dataset.y) { Object.assign(at, { y: +th.dataset.y, x: 1, y2: +th.dataset.y, x2: Math.max(1, S.cols) }); return mark(); }
    if (!p || touchy) return; if (e.shiftKey) goto(...p, true); else { goto(...p); drag = true; } grid.focus({ preventScroll: true }); e.preventDefault(); });
  grid.addEventListener("pointermove", (e) => { if (drag && e.buttons) { const p = hit(e); if (p && (p[0] !== at.y2 || p[1] !== at.x2)) goto(...p, true); } }); addEventListener("pointerup", () => drag = false);
  grid.addEventListener("click", (e) => { if (e.pointerType !== "touch") return; const p = hit(e); if (!p) return; const same = p[0] === at.y && p[1] === at.x; goto(...p); if (same) edit(); });
  grid.addEventListener("dblclick", (e) => { if (hit(e) && !ed) edit(); });
  grid.addEventListener("keydown", (e) => {
    const c = e.ctrlKey || e.metaKey, k = e.key, a = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[k], stop = () => e.preventDefault();
    if (a) { stop(); const [y, x] = e.shiftKey ? [at.y2, at.x2] : [at.y, at.x]; if (c) { let Y = y, X = x; const f = (q, w) => { const s = S.cells[letters(w) + q]; return s && s.v != null; }, start = f(Y + a[0], X + a[1]); while (Y + a[0] >= 1 && X + a[1] >= 1 && Y + a[0] <= S.R && X + a[1] <= S.C && (Y += a[0], X += a[1], f(Y + a[0], X + a[1]) === start && (start || Y <= S.rows && X <= S.cols))); return goto(Y, X, e.shiftKey); } return goto(y + a[0], x + a[1], e.shiftKey); }
    if (c && k.toLowerCase() === "z") { stop(); return e.shiftKey ? back(undone, done) : back(done, undone); } if (c && k.toLowerCase() === "y") { stop(); return back(undone, done); } if (c && k.toLowerCase() === "a") { stop(); Object.assign(at, { y: 1, x: 1, y2: Math.max(1, S.rows), x2: Math.max(1, S.cols) }); return mark(); } if (c && k.toLowerCase() === "d") { stop(); return fillDown(); } if (c || e.altKey) return;
    if (k === "Enter") { stop(); return goto(at.y + (e.shiftKey ? -1 : 1), at.x); } if (k === "Tab") { stop(); return goto(at.y, at.x + (e.shiftKey ? -1 : 1)); } if (k === "F2") { stop(); return edit(); } if (k === "Delete" || k === "Backspace") { stop(); return wipe(); } if (k === "PageDown" || k === "PageUp") { stop(); return goto(at.y + (k === "PageDown" ? 20 : -20), at.x); } if (k === "Home") { stop(); return goto(at.y, 1); } if (k.length === 1) { stop(); edit(k); }
  });
  const every = (f) => { const [a, b, c, d] = area(), out = []; for (let y = a; y <= c; y++) for (let x = b; x <= d; x++) out.push(f(letters(x) + y, y, x)); return out.filter(Boolean); };
  const wipe = () => change(every((r) => S.cells[r]?.v != null && [r, null]));
  function fillDown() { const [a] = area(); if (at.y === at.y2) return toast("Select the cell to copy and the cells below it."); change(every((r, y, x) => { if (y === a) return null; const c = S.cells[letters(x) + a]; return [r, c && c.v != null ? { ...c, v: typeof c.v === "string" && c.v[0] === "=" && !c.t ? Calc.move(c.v, y - a, 0) : c.v } : null]; })); }
  let clip = null;
  const copy = (e, cut) => { if (document.activeElement !== grid) return; e.preventDefault(); const [a, b, c, d] = area(), out = [], cells = []; for (let y = a; y <= c; y++) { out.push([]); cells.push([]); for (let x = b; x <= d; x++) { const r = letters(x) + y, q = S.cells[r]; const t = text(q, q ? value(S, r) : null); out.at(-1).push(/[\t\n"]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t); cells.at(-1).push(q && q.v != null ? { ...q } : null); } } const t = out.map((r) => r.join("\t")).join("\n"); clip = { t, cells, y: a, x: b }; e.clipboardData.setData("text/plain", t); if (cut) wipe(); };
  const tsv = (t) => { const rows = [[""]]; let q = false; for (let i = 0; i < t.length; i++) { const c = t[i], r = rows.at(-1); if (q) { if (c === '"') { if (t[i + 1] === '"') { r[r.length - 1] += '"'; i++; } else q = false; } else r[r.length - 1] += c; } else if (c === '"' && r.at(-1) === "") q = true; else if (c === "\t") r.push(""); else if (c === "\n") rows.push([""]); else if (c !== "\r") r[r.length - 1] += c; } if (rows.length > 1 && rows.at(-1).join("") === "") rows.pop(); return rows; };
  const paste = (e) => { if (document.activeElement !== grid || F.ed !== me) return; e.preventDefault(); const t = e.clipboardData.getData("text/plain"), [a, b] = area(), list = [];
    if (clip && clip.t === t.replace(/\r/g, "")) { const [, , c, d] = area(), h = clip.cells.length, w = clip.cells[0].length, one = h === 1 && w === 1; for (let y = 0; y < (one ? c - a + 1 : h); y++) for (let x = 0; x < (one ? d - b + 1 : w); x++) { const q = clip.cells[one ? 0 : y][one ? 0 : x]; list.push([letters(b + x) + (a + y), q && { ...q, v: typeof q.v === "string" && q.v[0] === "=" && !q.t ? Calc.move(q.v, a + y - clip.y - (one ? 0 : y), b + x - clip.x - (one ? 0 : x)) : q.v }]); } }
    else tsv(t).forEach((r, y) => r.forEach((v, x) => list.push([letters(b + x) + (a + y), parse(v)]))); if (list.length > 40000) return toast("This is too much to paste at once."); change(list); };
  page.oncopy = (e) => copy(e); page.oncut = (e) => copy(e, true); page.onpaste = paste;

  function tab(s) { S = s; Object.assign(at, { y: 1, x: 1, y2: 1, x2: 1 }); draw(); tabs.querySelectorAll("button").forEach((b, i) => b.setAttribute("aria-selected", String(sheets[i] === s))); mark(); grid.scrollTop = grid.scrollLeft = 0; }
  tabs.append(...sheets.map((s) => el("button", { type: "button", role: "tab", textContent: s.name, onclick: () => { if (ed) end(true, ref()); tab(s); } })), sumr);
  const total = () => { const [a, b, c, d] = area(); if (a === c && b === d) { let y = at.y; while (y > 1 && typeof value2(y - 1, at.x) === "number") y--; if (y === at.y) return toast("Select the numbers to add, or tap the empty cell below them."); return change([[ref(), { v: `=SUM(${letters(at.x)}${y}:${letters(at.x)}${at.y - 1})` }]]); } const list = []; for (let x = b; x <= d; x++) list.push([letters(x) + (c + 1), { v: `=SUM(${letters(x)}${a}:${letters(x)}${c})` }]); change(list); }, value2 = (y, x) => S.cells[letters(x) + y] ? value(S, letters(x) + y) : null;
  bar.append(btn("↶", "Undo", () => back(done, undone)), btn("↷", "Redo", () => back(undone, done)), sep(), btn("Edit cell", "Write in this cell", () => edit()), btn("Clear", "Empty the selected cells", wipe), btn("Σ Sum", "Add the numbers", total), btn("Fill down", "Copy the first cell into the cells below it", fillDown));

  /** For an Excel file only the changes travel, with the results of all formulas. A CSV or a new table goes whole. */
  function data(ext) {
    if (ed) end(true, ref());
    const out = (v) => Calc.bad(v) ? v.t : v;
    if (ext === "xlsx" && F.ext === "xlsx" && F.src) return { kind: "sheet", sheets: sheets.map((s) => ({ name: s.name, edits: Object.fromEntries([...s.edits].map((r) => { const c = s.cells[r]; return [r, !c || c.v == null ? null : c.t || typeof c.v === "string" && c.v === "=" ? { text: c.v } : c.v]; })), calc: s.edits.size || sheets.some((q) => q.edits.size) ? Object.fromEntries(Object.keys(s.cells).filter((r) => { const c = s.cells[r]; return typeof c.v === "string" && c.v[0] === "=" && !c.t && !c.lock; }).map((r) => [r, out(value(s, r))])) : {} })) };
    const rows = []; let h = 0, w = 0; for (const r in S.cells) if (S.cells[r].v != null) { const [y, x] = spot(r); h = Math.max(h, y); w = Math.max(w, x); } for (let y = 1; y <= h; y++) rows.push(Array.from({ length: w }, (_, i) => { const r = letters(i + 1) + y, c = S.cells[r]; return !c ? null : ext === "xlsx" ? c.v : out(value(S, r)); })); return { kind: "sheet", rows, mark: j.mark };
  }
  const me = { title: "New table", data, kinds: j.ext === "xlsx" ? ["xlsx", "csv"] : [j.ext, "xlsx"], hint: sheets.length > 1 ? "CSV holds only the table that is open now." : "" };
  tab(S); setTimeout(() => grid.focus({ preventScroll: true })); return me;
}
