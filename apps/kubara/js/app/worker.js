// Runs scripts away from the page, so a long loop never freezes it and Stop always works.
if (typeof importScripts === 'function' && typeof Interp === 'undefined') importScripts('../lang/parser.js', '../lang/engine.js', '../lang/library.js', '../lang/toolboxes.js', '../num/kernel.js', '../num/api.js', '../circuit/devices.js', '../circuit/mna.js', '../circuit/netlist.js', '../circuit/api.js', '../signal/api.js', '../control/api.js', '../digital/api.js', '../physics/api.js', '../phone/api.js');
{
  let buf = '', last = 0, total = 0;
  const LIMIT = 400000;
  const send = m => postMessage(m);
  const flush = () => { if (buf) send({ k: 'out', s: buf }); buf = ''; last = performance.now(); };
  const host = {
    out(s) { total += s.length; if (total > LIMIT) { if (total - s.length <= LIMIT) buf += '\n... the output is too long, so the rest is not shown.\n'; return; } buf += s; if (buf.length > 20000 || performance.now() - last > 60) flush(); },
    clc() { buf = ''; total = 0; send({ k: 'clc' }); },
    draw(I) { flush(); if (I.figs.dirty) { I.figs.dirty = false; send({ k: 'figs', f: I.figs, live: true }); } },
    image(f, name) { flush(); send({ k: 'image', f, name }); },
    file(name, text) { flush(); send({ k: 'file', name, text }); },
    sound(y, fs) { flush(); send({ k: 'sound', y: Float32Array.from(y, x => Math.max(-1, Math.min(1, x))), fs }); }
  };
  const I = new Interp(host);
  I.figs = { cur: 0, f: {} }; I.seed = 0x9E3779B9; I.spare = null;
  I.warn = s => { if (!I.nowarn) { flush(); send({ k: 'warn', s: 'Warning: ' + s }); } };
  RL.warn = I.warn;
  let snap = null; // state before the current run, so a script that asks for input can be replayed
  const keep = () => ({ v: new Map(I.base.v), g: new Map(I.globals), figs: structuredClone(I.figs), seed: I.seed, spare: I.spare, p: I.persist, long: LONG });
  const back = s => { I.base.v = new Map(s.v); for (const v of s.v.values()) I.share(v); I.globals = new Map(s.g); I.figs = structuredClone(s.figs); I.seed = s.seed; I.spare = s.spare; I.persist = {}; LONG = s.long; };
  const summary = () => [...I.base.v].map(([n, v]) => ({ n, size: dims(v).join('\u00d7'), cls: cls(v), val: brief(v) })).sort((a, b) => a.n.toLowerCase() < b.n.toLowerCase() ? -1 : 1);
  function run(m) {
    buf = ''; total = 0; last = performance.now(); const t0 = last;
    I.answers = (m.answers || []).slice();
    if (!m.answers) { for (const v of I.base.v.values()) I.share(v); snap = keep(); } else back(snap);
    let done = { k: 'done', ok: true };
    I.fresh = !!m.file; I.open = {};
    try { I.line = 0; I.loadFiles(m.files || {}); I.run(m.src); } catch (e) {
      if (e instanceof NeedInput) { flush(); if (I.figs.dirty) send({ k: 'figs', f: I.figs, live: true }); send({ k: 'ask', prompt: e.prompt }); return; }
      const inFn = I.stack[I.stack.length - 1];
      done = { k: 'done', ok: false, err: e instanceof MError ? e.message : e instanceof RangeError ? 'Out of memory, or too many nested calls.' : 'Something went wrong inside the program: ' + e.message, line: e.line || I.line, fn: inFn };
    }
    flush();
    I.f = I.base; I.depth = 0;
    I.fresh = false; done.ms = performance.now() - t0; done.figs = I.figs; done.newfig = !!I.figs.dirty; I.figs.dirty = false; done.ws = summary();
    try { let n = 0; for (const v of I.base.v.values()) n += numel(v); done.state = n < 3e5 ? new Map(I.base.v) : null; } catch (e) { done.state = null; }
    done.seed = I.seed; done.funcs = I.funcs;
    try { send(done); } catch (e) { done.state = null; done.funcs = {}; send(done); }
  }
  onmessage = ev => {
    const m = ev.data;
    if (m.k === 'run') run(m);
    else if (m.k === 'restore') { I.base.v = m.state || new Map(); I.figs = m.figs || I.figs; I.funcs = m.funcs || {}; if (m.seed) I.seed = m.seed; }
    else if (m.k === 'help') send({ k: 'help', h: HELPG });
    else if (m.k === 'view') { const v = I.base.v.get(m.n); send({ k: 'view', n: m.n, s: v === undefined ? 'This variable no longer exists.' : display(m.n, v).join('\n') }); }
    else if (m.k === 'clear') { I.base.v.clear(); send({ k: 'ws', ws: [] }); }
    else if (m.k === 'nofig') { delete I.figs.f[m.id]; I.figs.cur = Math.max(0, ...Object.keys(I.figs.f).map(Number)); }
  };
  send({ k: 'ready' });
}
