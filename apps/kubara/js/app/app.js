{
const $ = i => document.getElementById(i), esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const load = (k, d) => { try { return JSON.parse(localStorage.getItem('kubara.' + k)) ?? d; } catch (e) { return d; } }, save = (k, v) => { try { localStorage.setItem('kubara.' + k, JSON.stringify(v)); } catch (e) { } };
const phone = () => innerWidth < 900;
let files, cur, hist = load('hist', []), hp = hist.length, errLine = 0;
let W, ready = false, busy = false, ask = null, last = null, runNode = null, HELPD = [], state = {}, figs = { cur: 0, f: {} }, shown = 0, views = {}, quiet = false, queue = [], dl = null;
const toast = s => { $('toast').textContent = s; $('toast').hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => $('toast').hidden = true, 2600); };

// ---- panels ----
const tab = p => { for (const s of document.querySelectorAll('main>section')) s.classList.toggle('on', s.id === 'p-' + p); for (const b of document.querySelectorAll('nav button')) b.setAttribute('aria-selected', b.dataset.p === p); if (p === 'fig') draw(); if (p === 'edit') sync(); };
document.querySelector('nav').onclick = e => { const b = e.target.closest('button'); if (b) tab(b.dataset.p); };
for (const d of document.querySelectorAll('dialog')) d.addEventListener('click', e => { if (e.target === d || e.target.closest('[data-x]')) d.close(); });

// ---- editor ----
const KW = /^(if|elseif|else|end|for|while|switch|case|otherwise|break|continue|return|function|try|catch|global|persistent)$/;
function paint(s) {
  return s.split('\n').map(l => {
    if (/^\s*%[{}]?\s*$/.test(l) || /^\s*%/.test(l)) return `<span class="c">${esc(l)}</span>`;
    let o = '', i = 0, prev = '';
    while (i < l.length) {
      const r = l.slice(i); let m;
      if (r[0] === '%') { o += `<span class="c">${esc(r)}</span>`; break; }
      if ((r[0] === "'" && !/[\w)\]}'.]/.test(prev)) || r[0] === '"') { m = r[0] === '"' ? /^"(?:[^"]|"")*"?/.exec(r) : /^'(?:[^']|'')*'?/.exec(r); o += `<span class="s">${esc(m[0])}</span>`; prev = ')'; }
      else if (m = /^[A-Za-z_]\w*/.exec(r)) { o += KW.test(m[0]) ? `<span class="k">${m[0]}</span>` : m[0]; prev = 'a'; }
      else if (m = /^(\d+\.?\d*|\.\d+)(e[+-]?\d+)?/i.exec(r)) { o += `<span class="n">${m[0]}</span>`; prev = '1'; }
      else { m = [r[0]]; o += esc(r[0]); prev = r[0]; }
      i += m[0].length;
    }
    return o;
  }).join('\n');
}
const src = $('src');
function sync() { const s = src.value, n = s.split('\n').length; $('hl').innerHTML = paint(s) + '\n\n'; let t = ''; for (let k = 1; k <= n; k++) t += (k === errLine ? `<b>${k}</b>` : k) + '\n'; $('nums').innerHTML = t; scr(); }
function scr() { $('hl').scrollTop = src.scrollTop; $('hl').scrollLeft = src.scrollLeft; $('nums').scrollTop = src.scrollTop; }
src.addEventListener('scroll', scr);
const keep = () => { files[cur] = src.value; save('files', files); save('cur', cur); };
src.addEventListener('input', () => { errLine = 0; keep(); sync(); });
const ins = (t, back = 0) => { src.focus(); if (!document.execCommand('insertText', false, t)) { src.setRangeText(t, src.selectionStart, src.selectionEnd, 'end'); src.dispatchEvent(new Event('input')); } if (back) src.selectionStart = src.selectionEnd = src.selectionEnd - back; };
src.addEventListener('keydown', e => {
  if ((e.ctrlKey || e.metaKey) && e.key === 'Enter' || e.key === 'F5') { e.preventDefault(); runFile(); return; }
  if ((e.ctrlKey || e.metaKey) && e.key === '/') { e.preventDefault(); const v = src.value, a = v.lastIndexOf('\n', src.selectionStart - 1) + 1; let b = v.indexOf('\n', src.selectionEnd); if (b < 0) b = v.length; const L = v.slice(a, b).split('\n'), off = L.every(l => /^\s*%/.test(l) || !l.trim()); src.setSelectionRange(a, b); ins(L.map(l => off ? l.replace(/^(\s*)% ?/, '$1') : l.trim() ? '% ' + l : l).join('\n')); return; }
  if (e.key === 'Tab' && !e.shiftKey) { e.preventDefault(); ins('    '); }
  if (e.key === 'Escape') src.blur();
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { const v = src.value, a = v.lastIndexOf('\n', src.selectionStart - 1) + 1, l = v.slice(a, src.selectionStart), ind = /^\s*/.exec(l)[0]; const more = /^\s*(if|for|while|switch|function|try|else|elseif|case|otherwise)\b/.test(l) && !/\bend\s*;?\s*$/.test(l); if (ind || more) { e.preventDefault(); ins('\n' + ind + (more ? '    ' : '')); } }
});
$('keys').innerHTML = [...'()[]=;:,\'.*/^+-@%{}<>~&|'].map(c => `<button type="button" data-c="${esc(c)}">${esc(c)}</button>`).join('');
$('keys').addEventListener('pointerdown', e => { if (e.pointerType === 'mouse') e.preventDefault(); });
$('keys').onclick = e => { const b = e.target.closest('button'); if (b) ins(b.dataset.c); };
function list() { $('file').innerHTML = Object.keys(files).map(f => `<option${f === cur ? ' selected' : ''}>${esc(f)}</option>`).join(''); $('file').value = cur; }
function open(f) { cur = f; errLine = 0; src.value = files[f]; src.scrollTop = src.scrollLeft = 0; list(); sync(); save('cur', cur); }
$('file').onchange = e => open(e.target.value);
let nameCb = null;
const askName = (t, ok, v, cb) => { $('nt').textContent = t; $('nok').textContent = ok; $('nm').value = v; $('ne').textContent = ''; nameCb = cb; $('dName').showModal(); $('nm').focus(); $('nm').setSelectionRange(0, v.replace(/\.m$/, '').length); };
$('fName').onsubmit = e => { e.preventDefault(); let n = $('nm').value.trim(); if (n && !/\.\w+$/.test(n)) n += '.m'; if (!/^[A-Za-z]\w*\.(m|csv|txt)$/.test(n)) { $('ne').textContent = 'Start with a letter and use only letters, digits and _.'; return; } const m = nameCb(n); if (m) { $('ne').textContent = m; return; } $('dName').close(); };
const freeName = b => { let k = 1, n = b + '.m'; while (files[n] !== undefined) n = b + ++k + '.m'; return n; };
$('bNew').onclick = () => askName('New file', 'Create', freeName('untitled'), n => { if (files[n] !== undefined) return 'A file with this name exists already.'; files[n] = ''; open(n); keep(); src.focus(); });
$('bRen').onclick = () => askName('Rename file', 'Rename', cur, n => { if (n === cur) return; if (files[n] !== undefined) return 'A file with this name exists already.'; const o = {}; for (const f in files) o[f === cur ? n : f] = files[f]; files = o; open(n); keep(); });
let gone = null;
$('bDel').onclick = () => { if ($('bDel').dataset.u) { files[gone[0]] = gone[1]; open(gone[0]); keep(); delete $('bDel').dataset.u; $('bDel').textContent = 'Delete'; return; } gone = [cur, files[cur]]; delete files[cur]; if (!Object.keys(files).length) files['untitled.m'] = ''; open(Object.keys(files)[0]); keep(); $('bDel').dataset.u = 1; $('bDel').textContent = 'Undo delete'; clearTimeout(gone.t); gone.t = setTimeout(() => { delete $('bDel').dataset.u; $('bDel').textContent = 'Delete'; }, 8000); };
$('bOpen').onclick = () => $('pick').click();
$('pick').onchange = async e => { let f1; for (const f of e.target.files) { const n = f.name.replace(/[^\w.]/g, '_'); if (f.size > 3e6) { toast(f.name + ' is too large (over 3 MB).'); continue; } files[n] = (await f.text()).replace(/\r\n?/g, '\n'); f1 = n; } e.target.value = ''; if (f1) { open(f1); keep(); } };
const copy = async (s, m) => { try { await navigator.clipboard.writeText(s); toast(m); } catch (e) { toast('Copying is blocked here. Select the text and copy it.'); } };
const give = async (name, data, alt) => { if (!self.claude) { const a = document.createElement('a'); a.href = URL.createObjectURL(data); a.download = name; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); toast('Saved ' + name); return; } if (dl) { try { await dl.save({ filename: name, data }); return; } catch (e) { if (/declin|cancel|abort|denied/i.test((e.code || '') + e.message)) return; } } alt(); };
$('bSave').onclick = () => { keep(); give(cur, new Blob([files[cur]], { type: 'text/plain' }), () => copy(files[cur], 'Saved in this browser, and copied.')); };
if (self.claude?.use) claude.use('downloads').then(d => { dl = d; }).catch(() => { });

// ---- command window ----
const out = $('out'); let tail = null;
const node = (c, t) => { const p = document.createElement('pre'); if (c) p.className = c; p.textContent = t; out.append(p); tail = null; return p; };
const down = () => { out.scrollTop = out.scrollHeight; };
const print = s => { if (!tail) { tail = document.createElement('pre'); out.append(tail); } tail.append(s); while (out.childNodes.length > 600) out.firstChild.remove(); down(); };
const clc = () => { out.textContent = ''; tail = null; };
$('bClc').onclick = clc; $('bCopy').onclick = () => copy(out.innerText, 'Copied.');
function setBusy(b) { busy = b; $('run').textContent = b ? 'Stop' : 'Run'; $('run').classList.toggle('stop', b); }
function send(m) { if (ready) W.postMessage(m); else queue.push(m); }
function start(m, echo) {
  if (busy) { toast('A script is running. Press Stop first.'); return; }
  audio(); errLine = 0; sync(); keep(); runNode = echo ? node('in', '>> ' + echo) : node('', ''); down(); last = { k: 'run', ...m, files: { ...files } }; setBusy(true); send(last);
}
const runFile = () => { if (/\.(csv|txt)$/.test(cur)) { toast(`Read this data in a script: A = readmatrix('${cur}')`); return; } start({ src: src.value, file: cur }, cur.replace(/\.m$/, '')); };
$('run').onclick = () => { if (busy) stop(); else runFile(); };
function stop() { W.terminate(); boot(); if (ask) endAsk(); node('note', 'Stopped. Variables are as they were before this run.'); down(); setBusy(false); }
$('line').onsubmit = e => {
  e.preventDefault(); const s = $('cmd').value; $('cmd').value = '';
  if (ask) { last = { ...last, answers: [...(last.answers || []), s] }; endAsk(); while (runNode.nextSibling) runNode.nextSibling.remove(); tail = null; setBusy(true); quiet = true; send(last); return; }
  if (!s.trim()) return; if (busy) { $('cmd').value = s; toast('A script is running. Press Stop first.'); return; }
  if (hist[hist.length - 1] !== s) hist.push(s); hist = hist.slice(-200); hp = hist.length; save('hist', hist); start({ src: s }, s);
};
const older = d => { hp = Math.max(0, Math.min(hist.length, hp + d)); $('cmd').value = hist[hp] || ''; $('cmd').focus(); };
$('cmd').onkeydown = e => { if (ask) return; if (e.key === 'ArrowUp') { e.preventDefault(); older(-1); } if (e.key === 'ArrowDown') { e.preventDefault(); older(1); } };
$('bUp').onclick = () => older(-1);
function endAsk() { ask = null; $('pr').textContent = '>>'; $('cmd').placeholder = 'Type a command, like 2+3'; }
function goLine(n, f) { if (f && files[f] !== undefined && f !== cur) open(f); tab('edit'); errLine = n; sync(); const L = src.value.split('\n'), a = L.slice(0, n - 1).join('\n').length + (n > 1 ? 1 : 0); src.focus(); src.setSelectionRange(a, a + (L[n - 1] || '').length); src.scrollTop = Math.max(0, (n - 4) * 24); scr(); }

// ---- engine ----
function boot(blob) {
  ready = false; const mine = W = new Worker(blob || 'js/app/worker.js');
  W.onmessage = e => { if (W === mine) got(e.data); };
  W.onerror = async e => { if (W !== mine) return; if (!ready && !blob) { try { const t = await Promise.all(['js/lang/parser.js', 'js/lang/engine.js', 'js/lang/library.js', 'js/lang/toolboxes.js', 'js/num/kernel.js', 'js/num/api.js', 'js/circuit/devices.js', 'js/circuit/mna.js', 'js/circuit/netlist.js', 'js/circuit/api.js', 'js/signal/api.js', 'js/control/api.js', 'js/digital/api.js', 'js/physics/api.js', 'js/phone/api.js', 'js/app/worker.js'].map(f => fetch(f).then(r => r.text()))); if (W === mine) boot(URL.createObjectURL(new Blob(t, { type: 'text/javascript' }))); } catch (x) { fail(); } } else if (!ready) fail(); };
}
const fail = () => { setBusy(false); node('warn', 'The calculation engine could not start in this browser. Reload the page, or open it in another browser.'); };
let got = m => {
  switch (m.k) {
    case 'ready': ready = true; if (state.ws) W.postMessage({ k: 'restore', state: state.v, figs, seed: state.seed, funcs: state.funcs }); for (const q of queue.splice(0)) W.postMessage(q); W.postMessage({ k: 'help' }); break;
    case 'out': print(m.s); break; case 'warn': node('warn', m.s); down(); break; case 'clc': clc(); runNode = node('', ''); break;
    case 'figs': figs = m.f; shown = figs.cur; figbar(); if (phone() && !$('p-fig').classList.contains('on')) tab('fig'); draw(); break;
    case 'sound': play(m); break;
    case 'file': files[m.name] = m.text; if (m.name === cur) { src.value = m.text; sync(); } list(); save('files', files); break;
    case 'image': exportFig(m); break;
    case 'view': $('vt').textContent = m.n; $('vw').textContent = m.s.trim(); $('dView').showModal(); break; case 'ws': vars(m.ws); state = { ws: true, v: new Map() }; break;
    case 'ask': setBusy(false); ask = true; $('pr').textContent = m.prompt.trim() || 'Input:'; $('cmd').placeholder = 'Your answer'; tab('cmd'); $('cmd').focus(); break;
    case 'done': {
      setBusy(false); quiet = false; figs = m.figs; if (m.newfig || !figs.f[shown]) shown = figs.cur; if (m.newfig) views = m.newfig && !m.ok ? views : {}; figbar(); vars(m.ws); state = { ws: true, v: m.state || new Map(), seed: m.seed, funcs: m.funcs };
      if (!m.ok) { const f = last.file, fn = m.fn && files[m.fn + '.m'] !== undefined && !new RegExp('function[^\\n]*\\b' + m.fn + '\\b').test(last.src) ? m.fn + '.m' : f, d = document.createElement('div'); d.className = 'err'; d.textContent = (fn && m.line ? `Line ${m.line}: ` : '') + m.err; if (fn && m.line) { const b = document.createElement('button'); b.textContent = `Go to line ${m.line}`; b.onclick = () => goLine(m.line, fn); d.append(b); if (fn === cur) { errLine = m.line; sync(); } } out.append(d); tail = null; }
      down(); if (!last.first && phone()) tab(m.ok && m.newfig && figs.cur ? 'fig' : last.file || !m.ok ? 'cmd' : 'cmd'); draw();
    }
  }
};

// ---- variables ----
function vars(w) { $('wsb').innerHTML = w.length ? w.map(v => `<button class="v" data-n="${esc(v.n)}"><b>${esc(v.n)}</b><i>${esc(v.val)}</i><small>${esc(v.size)} ${esc(v.cls)}</small></button>`).join('') : '<p>No variables yet. They appear here after a script or command creates them.</p>'; }
$('wsb').onclick = e => { const b = e.target.closest('.v'); if (b) { if (busy) toast('Wait until the script ends.'); else send({ k: 'view', n: b.dataset.n }); } };
$('bClr').onclick = () => { if (!busy) send({ k: 'clear' }); };

// ---- sound ----
let AC = null, playing = null;
const audio = () => { try { AC = AC || new (self.AudioContext || self.webkitAudioContext)(); if (AC.state === 'suspended') AC.resume(); } catch (e) { } };
function play(m) { const go = () => { audio(); if (!AC || !m.y.length) return; try { playing?.stop(); } catch (e) { } const r = Math.max(8000, Math.min(96000, m.fs)), b = AC.createBuffer(1, m.y.length, r); b.copyToChannel(m.y, 0); playing = AC.createBufferSource(); playing.buffer = b; playing.playbackRate.value = m.fs / r; playing.connect(AC.destination); playing.start(); }; const b = document.createElement('button'); b.className = 'snd'; b.textContent = `Play sound (${(m.y.length / m.fs).toFixed(1)} s)`; b.onclick = go; out.append(b); tail = null; if (!last.first) go(); }

// ---- figure ----
const cv = $('cv'), vs = () => views[shown] || (views[shown] = { rot: {}, zoom: {}, hits: [] });
function css() { const s = getComputedStyle(document.documentElement), t = document.createElement('i'); document.body.append(t); const v = n => { t.style.color = `var(--${n})`; return getComputedStyle(t).color; }, dark = v('bg').match(/\d+/g)[0] < 100, o = { ink: v('ink'), soft: v('soft'), paper: v('bg'), rule: v('rule'), grid: v('rule'), red: v('red'), green: v('green'), blue: v('blue'), gold: v('gold'), orange: v('orange'), cyan: dark ? '#4fd0e6' : '#0f93ab', magenta: dark ? '#f08be0' : '#b52a9c', gray: '#8a93a6', font: s.getPropertyValue('--sans') }; t.remove(); o.series = [o.blue, o.red, o.gold, o.green, o.orange, o.cyan, o.magenta]; return o; }
function draw() {
  const f = figs.f[shown], has = !!(f && f.ax.length); $('none').hidden = has; cv.style.visibility = has ? '' : 'hidden'; hideTip(); if (!has) return;
  const rows = Math.max(1, ...f.ax.map(a => a.m)); cv.style.minHeight = rows > 1 ? rows * 170 + 'px' : ''; cv.classList.toggle('three', f.ax.some(a => a.three)); cv.setAttribute('aria-label', 'Figure ' + shown + ': ' + f.ax.map(a => a.title || 'plot').join(', ')); drawFigure(cv, f, vs(), css());
}
function figbar() { const k = Object.keys(figs.f); $('figs').innerHTML = k.length > 1 ? k.map(i => `<button data-f="${i}" aria-pressed="${+i === shown}">Fig ${i}</button>`).join('') : '<h2>Figure</h2>'; }
$('figs').onclick = e => { const b = e.target.closest('button'); if (b) { shown = +b.dataset.f; figbar(); draw(); } };
const zoom = (k, h, px, py) => { const v = vs(); for (const q of h ? [h] : v.hits) { if (q.three) continue; const R = q.R, x = px ?? R.x + R.w / 2, y = py ?? R.y + R.h / 2, a = q.inv(x + (R.x - x) * k, y + (R.y + R.h - y) * k), b = q.inv(x + (R.x + R.w - x) * k, y + (R.y - y) * k); v.zoom[q.key] = { X: [a[0], b[0]], Y: q.ij ? [b[1], a[1]] : [a[1], b[1]] }; } draw(); };
$('bIn').onclick = () => zoom(.6); $('bOut').onclick = () => zoom(1 / .6); $('bFit').onclick = () => { delete views[shown]; draw(); };
$('bX').onclick = () => { if (!figs.f[shown]) return; send({ k: 'nofig', id: shown }); delete figs.f[shown]; delete views[shown]; shown = Math.max(0, ...Object.keys(figs.f).map(Number)); figs.cur = shown; figbar(); draw(); };
$('bPng').onclick = () => { if (!figs.f[shown]) { toast('There is no figure to save yet.'); return; } draw(); cv.toBlob(b => give(`figure${shown}.png`, b, () => toast('Saving is not available here. Take a screenshot instead.'))); };
const hideTip = () => { $('tip').hidden = $('dot').hidden = true; };
const at = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }, inB = (x, y) => vs().hits.find(h => x >= h.B.x && x < h.B.x + h.B.w && y >= h.B.y && y < h.B.y + h.B.h);
let drag = null;
const f5 = v => String(+(+v).toPrecision(5));
function tip(x, y) {
  const h = inB(x, y); if (!h || h.three || x < h.R.x || x > h.R.x + h.R.w || y < h.R.y || y > h.R.y + h.R.h) return hideTip();
  let b = null, bd = 900; for (const q of h.hits) { if (q.img) { const s = q.s, [u, v] = h.inv(x, y), j = Math.floor((u - s.x0) / (s.x1 - s.x0) * s.c), i = Math.floor((v - s.y0) / (s.y1 - s.y0) * s.r); if (!b && !s.bands && i >= 0 && j >= 0 && i < s.r && j < s.c) b = { p: x, q: y, t: `row ${i + 1}, column ${j + 1}: ${f5(s.z[i + j * s.r])}` }; continue; } for (let j = 0; j < q.x.length; j++) { const p = h.px(q.x[j]), r = h.py(q.y[j]), d = (p - x) ** 2 + (r - y) ** 2; if (d < bd) { bd = d; b = { p, q: r, t: `x = ${f5((q.lx || q.x)[j])}, y = ${f5(q.y[j])}` }; } } }
  if (!b) return hideTip(); const T = $('tip'); T.textContent = b.t; T.hidden = $('dot').hidden = false; $('dot').style.left = b.p + 'px'; $('dot').style.top = b.q + 'px'; const w = T.offsetWidth; T.style.left = Math.max(4, Math.min(cv.clientWidth - w - 4, b.p - w / 2)) + 'px'; T.style.top = (b.q > 42 ? b.q - 38 : b.q + 14) + 'px';
}
cv.addEventListener('pointerdown', e => { const [x, y] = at(e), h = inB(x, y); if (h && h.three) { drag = { h, x, y, r: vs().rot[h.key].slice() }; cv.setPointerCapture(e.pointerId); } else tip(x, y); });
cv.addEventListener('pointermove', e => { const [x, y] = at(e); if (drag) { vs().rot[drag.h.key] = [drag.r[0] - (x - drag.x) * .5, Math.max(-90, Math.min(90, drag.r[1] + (y - drag.y) * .5))]; if (!drag.raf) drag.raf = requestAnimationFrame(() => { if (drag) drag.raf = 0; draw(); }); } else tip(x, y); });
for (const n of ['pointerup', 'pointercancel']) cv.addEventListener(n, () => { drag = null; }); cv.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') hideTip(); });
cv.addEventListener('wheel', e => { if (!e.ctrlKey && !e.metaKey) return; const [x, y] = at(e), h = inB(x, y); if (h && !h.three) { e.preventDefault(); zoom(e.deltaY > 0 ? 1.15 : 1 / 1.15, h, x, y); } }, { passive: false });
const ro = new ResizeObserver(() => { if ($('stage').clientWidth) draw(); }); ro.observe($('stage'));
const mo = new MutationObserver(draw); mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] }); matchMedia('(prefers-color-scheme:dark)').addEventListener('change', draw);

function exportFig(m) {
  const c = document.createElement('canvas'); c.style.cssText = 'position:fixed;left:-9999px;width:800px;height:600px'; document.body.append(c);
  drawFigure(c, m.f, { rot: {}, zoom: {}, hits: [] }, css());
  c.toBlob(b => { c.remove(); const go = () => give(m.name, b, () => toast('Saving is not available here.')), x = document.createElement('button'); x.className = 'snd'; x.textContent = 'Download ' + m.name; x.onclick = go; out.append(x); tail = null; down(); });
}

// ---- examples and help ----
$('exl').innerHTML = EXAMPLES.map((x, k) => `<button data-k="${k}"><b>${esc(x[1])}</b><span>${esc(x[2])}</span></button>`).join('');
$('bEx').onclick = () => $('dEx').showModal();
$('bTools').onclick = () => $('dTools').showModal();
$('toolbox-cards').onclick = e => { const b=e.target.closest('[data-tool-example]'); if(!b) return; const x=EXAMPLES.find(v=>v[0]===b.dataset.toolExample); if(!x) return; $('dTools').close(); if(files[x[0]]===undefined) files[x[0]]=x[3]; open(x[0]); keep(); if(!busy) runFile(); }; 
$('exl').onclick = e => { const b = e.target.closest('button'); if (!b) return; const x = EXAMPLES[b.dataset.k]; let n = x[0]; if (files[n] !== undefined && files[n] !== x[3]) n = freeName(n.slice(0, -2)); files[n] = x[3]; $('dEx').close(); open(n); keep(); if (!busy) { runFile(); if (phone()) tab('edit'); } };
function helpList() { const q = $('q').value.trim().toLowerCase(); $('hl2').innerHTML = HELPD.map(([g, L]) => { const R = L.filter(p => !q || p.join(' ').toLowerCase().includes(q) || g.toLowerCase().includes(q)); return R.length ? `<h3>${esc(g)}</h3>` + R.map(p => `<button data-u="${esc(p[1])}"><code>${esc(p[1])}</code><span>${esc(p[2])}</span></button>`).join('') : ''; }).join('') || '<p>Nothing found. Try a shorter word.</p>'; }
$('q').oninput = helpList; $('bHelp').onclick = () => { helpList(); $('dHelp').showModal(); };
$('hl2').onclick = e => { const b = e.target.closest('button'); if (b) { $('dHelp').close(); tab('cmd'); $('cmd').value = b.dataset.u; $('cmd').focus(); } };

// ---- start ----
const _got = got; got = m => { if (m.k === 'help') HELPD = m.h; else _got(m); };
function begin(d) {
  files = d && d.files || load('files', null); if (!files || !Object.keys(files).length) files = { 'start.m': EXAMPLES[0][3] };
  cur = d && d.cur || load('cur', ''); if (files[cur] === undefined) cur = Object.keys(files)[0];
  open(cur); vars([]); tab('edit'); boot(); node('note', 'Ready. Press Run, or type a command below.');
  if (cur === 'start.m' && files[cur] === EXAMPLES[0][3]) { start({ src: src.value, file: cur, first: true }, 'start'); }
}
const hot = self.claude?.hot; hot?.snapshot?.(() => ({ files, cur })); if (hot?.ready) hot.ready(begin); else begin(hot?.data);
if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => { });
// A .m file opened from the Bwiyando AI chat: it becomes a file of the lab, without replacing one of the same name.
{
  const q = new URLSearchParams(location.search), id = q.get('file');
  if (id) fetch('/api/files/' + encodeURIComponent(id)).then(r => { if (!r.ok) throw Error(); return r.text(); }).then(t => {
    const text = t.replace(/\r\n?/g, '\n');
    let base = (q.get('name') || 'from_chat.m').replace(/\.\w+$/, '').replace(/\W/g, '_'); if (!/^[A-Za-z]/.test(base)) base = 'm_' + base;
    let name = base + '.m', k = 1; while (files[name] !== undefined && files[name] !== text) name = base + ++k + '.m';
    files[name] = text; open(name); keep(); tab('edit');
  }).catch(() => toast('The file from the chat could not be opened.'));
}
}
/* --- bridge used by the Circuit workspace (js/app/circuit-ui.js) --- */
window.sendToEditor = code => {
  const name = 'circuit_workspace.m';
  if (files[name] === undefined) files[name] = code; else files[name] = code;
  open(name); keep(); tab('edit'); toast('Netlist script ready — press Run');
};
window.runFromExternal = code => { start({ src: code, file: 'circuit_workspace_run.m' }, 'Circuit workspace'); };
if (!document.getElementById('bCircuit')) {
  const b = document.createElement('button'); b.id = 'bCircuit'; b.textContent = 'Circuit';
  b.onclick = () => { audio(); if (window.openCircuitUI) window.openCircuitUI(); };
  const at = document.getElementById('bTools'); if (at && at.parentNode) at.parentNode.insertBefore(b, document.getElementById('run'));
}
