/* app.js: the document (layers, masks, selection, history) and what the tools do to it. ui.js draws the screen around it. */
'use strict';
const $ = (i) => document.getElementById(i), PHONE = matchMedia('(pointer:coarse)').matches;
const MAXPIX = PHONE ? 6e6 : 16e6, KEEP = (PHONE ? 220 : 700) * 1e6;      // largest picture, memory for undo
const mk = (w, h) => { const c = document.createElement('canvas'); c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h)); return c; };
const cx2 = (c) => c.getContext('2d'), cp = (c) => { const o = mk(c.width, c.height); cx2(o).drawImage(c, 0, 0); return o; };
const pix = (c) => cx2(c).getImageData(0, 0, c.width, c.height), unpix = (d, w, h) => { const c = mk(w, h); cx2(c).putImageData(new ImageData(new Uint8ClampedArray(d), w, h), 0, 0); return c; };
const { clamp } = FX;
let nid = 1;
/** The open picture. layers[0] is at the bottom. Canvases are never changed once they are in the history: each edit makes a new one. */
let D = null;
const layer = (o) => ({ id: nid++, type: 'pixels', name: 'Layer', c: null, x: 0, y: 0, sx: 1, sy: 1, rot: 0, op: 1, blend: 'source-over', vis: true, mask: null, fx: null, ...o });
const act = () => D.layers.find((l) => l.id === D.active) || D.layers[D.layers.length - 1];
const BLENDS = [['source-over', 'Normal'], ['multiply', 'Multiply'], ['darken', 'Darken'], ['color-burn', 'Colour burn'], ['screen', 'Screen'], ['lighten', 'Lighten'], ['color-dodge', 'Colour dodge'], ['lighter', 'Add'], ['overlay', 'Overlay'], ['soft-light', 'Soft light'], ['hard-light', 'Hard light'], ['difference', 'Difference'], ['exclusion', 'Exclusion'], ['hue', 'Hue'], ['saturation', 'Saturation'], ['color', 'Colour'], ['luminosity', 'Brightness']];

/* ---------- history ---------- */
const H = { list: [], at: -1 };
const snap = () => ({ w: D.w, h: D.h, active: D.active, sel: D.sel, layers: D.layers.map((l) => ({ ...l })) });
function commit(name) {
  H.list.length = H.at + 1; H.list.push({ name, s: snap() }); H.at++;
  const size = () => { const s = new Set(); for (const h of H.list) { for (const l of h.s.layers) { if (l.c) s.add(l.c); if (l.mask) s.add(l.mask); } if (h.s.sel) s.add(h.s.sel); } let b = 0; for (const c of s) b += c.width * c.height * 4; return b; };
  while (H.list.length > 2 && (H.list.length > 60 || size() > KEEP)) { H.list.shift(); H.at--; }
  D.dirty = true; touch(); ui();
}
function travel(i) { if (i < 0 || i >= H.list.length || ST) return; H.at = i; const s = H.list[i].s, fit = s.w !== D.w || s.h !== D.h; Object.assign(D, { w: s.w, h: s.h, active: s.active, sel: s.sel, layers: s.layers.map((l) => ({ ...l })) }); CROP = null; D.dirty = true; antsOld = true; touch(); if (fit) fitView(); ui(); }
function open(w, h, layers, name) { D = { w: Math.round(w), h: Math.round(h), layers, active: layers[layers.length - 1].id, sel: null, name: name || 'Picture', dirty: false }; H.list = []; H.at = -1; CROP = null; antsOld = true; commit('Open'); D.dirty = false; fitView(); }

/* ---------- drawing the layers ---------- */
let comp = mk(1, 1), old = true, rect = null;           // comp: the finished picture; rect: only this part is out of date
function touch(r) { if (!r || old && !rect) { old = true; rect = null; } else { rect = rect ? join(rect, r) : r; old = true; } frame(); }
const join = (a, b) => { const x = Math.min(a[0], b[0]), y = Math.min(a[1], b[1]); return [x, y, Math.max(a[0] + a[2], b[0] + b[2]) - x, Math.max(a[1] + a[3], b[1] + b[3]) - y]; };
function place(g, l) { const w = l.c.width / 2, h = l.c.height / 2; g.translate(l.x + w, l.y + h); g.rotate(l.rot); g.scale(l.sx, l.sy); g.translate(-w, -h); }
function masked(l) { if (!l.mask || l.maskOff) return l.c; const o = mk(l.c.width, l.c.height), g = cx2(o); g.drawImage(l.c, 0, 0); g.globalCompositeOperation = 'destination-in'; g.drawImage(l.mask, 0, 0); return o; }
const seen = new WeakMap();
function shown(l) { if (!l.mask || l.maskOff) return l.c; if (ST && ST.l === l) return masked(l); let m = seen.get(l.c); if (!m) seen.set(l.c, m = new WeakMap()); let o = m.get(l.mask); if (!o) m.set(l.mask, o = masked(l)); return o; }
function applyAdj(d, a) { if (a.k === 'look') FX.look(d, FX.LOOKS[a.p.i]); else FX.ADJ[a.k].fn(d, a.p); }
function compose(g, w, h, layers, r) {
  const [X, Y, W, Q] = r || [0, 0, w, h]; g.save(); g.beginPath(); g.rect(X, Y, W, Q); g.clip(); g.clearRect(X, Y, W, Q); g.imageSmoothingQuality = 'high';
  for (const l of layers) {
    if (!l.vis || !l.op) continue;
    if (l.type === 'adjust') { const im = g.getImageData(X, Y, W, Q); applyAdj(im.data, l.adj); const t = mk(W, Q), k = cx2(t); k.putImageData(im, 0, 0); if (l.mask && !l.maskOff) { k.globalCompositeOperation = 'destination-in'; k.drawImage(l.mask, -X, -Y); } g.save(); g.globalAlpha = l.op; g.globalCompositeOperation = l.blend === 'source-over' ? 'source-atop' : l.blend; g.drawImage(t, X, Y); g.restore(); continue; }
    g.save(); g.globalAlpha = l.op; g.globalCompositeOperation = l.blend; if (l.fx && l.fx.shadow) { g.shadowColor = l.fx.color; g.shadowBlur = l.fx.shadow; g.shadowOffsetX = g.shadowOffsetY = l.fx.shadow * .45; } place(g, l); g.drawImage(shown(l), 0, 0); g.restore();
  } g.restore();
}
function refresh() { if (!old) return; if (comp.width !== D.w || comp.height !== D.h) { comp = mk(D.w, D.h); rect = null; } let r = rect; if (r) { const x = Math.max(0, Math.floor(r[0]) - 2), y = Math.max(0, Math.floor(r[1]) - 2); r = [x, y, Math.min(D.w, Math.ceil(r[0] + r[2]) + 2) - x, Math.min(D.h, Math.ceil(r[1] + r[3]) + 2) - y]; } if (!r || r[2] > 0 && r[3] > 0) compose(cx2(comp), D.w, D.h, D.layers, r); old = false; rect = null; }
const flat = () => { refresh(); return cp(comp); };

/* ---------- making a layer ready for painting ---------- */
function corners(l) { const w = l.c.width / 2, h = l.c.height / 2, c = Math.cos(l.rot), s = Math.sin(l.rot); return [[-w, -h], [w, -h], [w, h], [-w, h]].map(([a, b]) => { a *= l.sx; b *= l.sy; return [l.x + w + a * c - b * s, l.y + h + a * s + b * c]; }); }
/** Turn text, shapes and moved layers into plain pixels that cover the whole picture. */
function plain(l) {
  if (l.type === 'adjust') return l;
  if (l.type === 'pixels' && !l.rot && l.sx === 1 && l.sy === 1 && Number.isInteger(l.x) && Number.isInteger(l.y) && l.x <= 0 && l.y <= 0 && l.x + l.c.width >= D.w && l.y + l.c.height >= D.h) return l;
  const k = corners(l), x0 = Math.max(-D.w, Math.min(0, Math.floor(Math.min(...k.map((p) => p[0]))))), y0 = Math.max(-D.h, Math.min(0, Math.floor(Math.min(...k.map((p) => p[1]))))), x1 = Math.min(2 * D.w, Math.max(D.w, Math.ceil(Math.max(...k.map((p) => p[0]))))), y1 = Math.min(2 * D.h, Math.max(D.h, Math.ceil(Math.max(...k.map((p) => p[1])))));
  const put = (src) => { const o = mk(x1 - x0, y1 - y0), g = cx2(o); g.imageSmoothingQuality = 'high'; g.translate(-x0, -y0); place(g, l); g.drawImage(src, 0, 0); return o; }, c = put(l.c), m = l.mask && put(l.mask);
  Object.assign(l, { type: 'pixels', c, mask: m || null, x: x0, y: y0, sx: 1, sy: 1, rot: 0, text: null, shape: null }); return l;
}
/** The active layer if it holds pixels; otherwise a new empty one above it. */
function target() { let l = act(); if (l.type === 'adjust' && !l.edit) { l = insert(layer({ name: 'Paint', c: mk(D.w, D.h) })); } if (!l.vis) { toast('This layer is hidden. Show it first.'); return null; } return l.type === 'adjust' ? l : plain(l); }
function insert(l, at) { const i = at ?? D.layers.findIndex((q) => q.id === D.active) + 1; D.layers.splice(i, 0, l); D.active = l.id; return l; }
const selFor = (l) => { if (!D.sel) return null; const c = mk(l.c ? l.c.width : D.w, l.c ? l.c.height : D.h); cx2(c).drawImage(D.sel, l.c ? -l.x : 0, l.c ? -l.y : 0); return c; };

/* ---------- strokes: brush, eraser, clone, retouch ----------
   Stamps collect in buf. Each frame, the touched part is made again: old pixels + (stamps x selection x colour). */
let ST = null;
function tip(size, hard) { const n = Math.max(1, Math.ceil(size)) + 2, c = mk(n, n), g = cx2(c), r = size / 2, m = n / 2; if (hard >= .99) { g.beginPath(); g.arc(m, m, r, 0, 7); g.fill(); } else { const s = g.createRadialGradient(m, m, r * hard * .9, m, m, r); for (let i = 0; i <= 8; i++) { const t = i / 8; s.addColorStop(t, `rgba(0,0,0,${(1 - t * t * (3 - 2 * t))})`); } g.fillStyle = s; g.fillRect(0, 0, n, n); } return c; }
function strokeStart(p, o) {
  const l = o.l || target(); if (!l) return; const key = l.edit && l.mask ? 'mask' : 'c', base = l[key]; if (!base) return;
  const c = cp(base); l[key] = c; ST = { ...o, l, key, base, out: c, buf: mk(c.width, c.height), tmp: mk(c.width, c.height), sel: selFor(l), tip: tip(o.size, o.hard), ox: key === 'mask' && !l.c ? 0 : l.x, oy: key === 'mask' && !l.c ? 0 : l.y, last: null, left: 0, box: null, all: null };
  if (o.src) ST.src = o.src(ST); if (key === 'mask') { ST.color = '#000'; ST.src = null; } strokeTo(p);
}
function stamp(x, y, pr) { const s = ST.size * pr, a = x - ST.ox, b = y - ST.oy, g = cx2(ST.buf), k = ST.tip.width * pr; for (const q of ST.mirror ? [a, D.w - x - ST.ox] : [a]) { g.drawImage(ST.tip, q - k / 2, b - k / 2, k, k); const r = [q - s / 2 - 2, b - s / 2 - 2, s + 4, s + 4]; ST.box = ST.box ? join(ST.box, r) : r; } }
function strokeTo(p) {
  if (!ST) return; const pr = p.pr ?? 1, L = ST.last; if (!L) stamp(p.x, p.y, pr); else { const d = Math.hypot(p.x - L.x, p.y - L.y), step = Math.max(.7, ST.size * (ST.hard > .8 ? .08 : .13)); let t = step - ST.left; while (t <= d) { const u = t / d; stamp(L.x + (p.x - L.x) * u, L.y + (p.y - L.y) * u, (L.pr ?? 1) + (pr - (L.pr ?? 1)) * u); t += step; } ST.left = d - (t - step); } ST.last = p; frame();
}
function strokePaint() {
  if (!ST || !ST.box || ST.mode === 'mark') return; const { out, base, buf, tmp } = ST; let [x, y, w, h] = ST.box; x = Math.max(0, Math.floor(x)); y = Math.max(0, Math.floor(y)); w = Math.min(out.width, Math.ceil(ST.box[0] + ST.box[2])) - x; h = Math.min(out.height, Math.ceil(ST.box[1] + ST.box[3])) - y; ST.all = ST.all ? join(ST.all, ST.box) : ST.box; ST.box = null; if (w <= 0 || h <= 0) return;
  const t = cx2(tmp); t.globalCompositeOperation = 'copy'; t.save(); t.beginPath(); t.rect(x, y, w, h); t.clip(); t.drawImage(buf, x, y, w, h, x, y, w, h); if (ST.sel) { t.globalCompositeOperation = 'destination-in'; t.drawImage(ST.sel, x, y, w, h, x, y, w, h); } if (ST.mode !== 'erase') { t.globalCompositeOperation = 'source-in'; if (ST.src) t.drawImage(ST.src, x, y, w, h, x, y, w, h); else { t.fillStyle = ST.color; t.fillRect(x, y, w, h); } } t.restore();
  const g = cx2(out); g.save(); g.clearRect(x, y, w, h); g.drawImage(base, x, y, w, h, x, y, w, h); g.globalAlpha = ST.op; g.globalCompositeOperation = ST.mode === 'erase' ? 'destination-out' : ST.atop ? 'source-atop' : 'source-over'; g.drawImage(tmp, x, y, w, h, x, y, w, h); g.restore(); touch([x + ST.ox, y + ST.oy, w, h]);
}
function strokeEnd(name) { if (!ST) return; strokePaint(); const s = ST; ST = null; if (!s.all) { s.l[s.key] = s.base; touch(); return; } commit(name); return s; }
function strokeCancel() { if (!ST) return; ST.l[ST.key] = ST.base; ST = null; touch(); }

/* ---------- colour into an area ---------- */
/** Paint a canvas of the size of the picture into the active layer, inside the selection. */
function pour(src, name, op = 1, mode = 'source-over') { const l = target(); if (!l) return; if (l.edit && l.mask) { const c = cp(l.mask), t = mk(c.width, c.height), g = cx2(t); g.drawImage(src, l.c ? -l.x : 0, l.c ? -l.y : 0); const s = selFor(l); if (s) { g.globalCompositeOperation = 'destination-in'; g.drawImage(s, 0, 0); } cx2(c).globalCompositeOperation = mode; cx2(c).drawImage(t, 0, 0); l.mask = c; return commit(name); } const c = cp(l.c), t = mk(D.w, D.h), g = cx2(t); g.drawImage(src, 0, 0); if (D.sel) { g.globalCompositeOperation = 'destination-in'; g.drawImage(D.sel, 0, 0); } const k = cx2(c); k.globalAlpha = op; k.globalCompositeOperation = mode; k.drawImage(t, -l.x, -l.y); l.c = c; commit(name); }
function solid(color) { const c = mk(D.w, D.h), g = cx2(c); g.fillStyle = color; g.fillRect(0, 0, D.w, D.h); return c; }
function maskCanvas(m, w, h) { const im = new ImageData(w, h); for (let i = 0; i < m.length; i++) im.data[i * 4 + 3] = m[i]; const c = mk(w, h); cx2(c).putImageData(im, 0, 0); return c; }
function maskBytes(c) { const d = pix(c).data, m = new Uint8Array(d.length / 4); for (let i = 0; i < m.length; i++) m[i] = d[i * 4 + 3]; return m; }

/* ---------- selection ---------- */
function setSel(c, how = 'new', name = 'Select') { if (c && how !== 'new' && D.sel) { const o = cp(D.sel), g = cx2(o); g.globalCompositeOperation = how === 'add' ? 'source-over' : how === 'cut' ? 'destination-out' : 'destination-in'; g.drawImage(c, 0, 0); c = o; } else if (how === 'cut' || how === 'and') c = null; if (c && !maskBox(c)) c = null; D.sel = c; antsOld = true; commit(name); }
function maskBox(c) { const d = pix(c).data, w = c.width; let a = w, b = c.height, e = -1, f = -1; for (let i = 3, n = 0; i < d.length; i += 4, n++) if (d[i] > 127) { const x = n % w, y = n / w | 0; if (x < a) a = x; if (x > e) e = x; if (y < b) b = y; if (y > f) f = y; } return e < 0 ? null : [a, b, e - a + 1, f - b + 1]; }
function selAll() { setSel(solid('#000'), 'new', 'Select all'); }
function selNone() { if (D.sel) setSel(null, 'new', 'Deselect'); }
function selInvert() { const c = solid('#000'); if (D.sel) { const g = cx2(c); g.globalCompositeOperation = 'destination-out'; g.drawImage(D.sel, 0, 0); } setSel(c, 'new', 'Invert selection'); }
function selEdit(kind, r) { if (!D.sel) return toast('Select something first.'); const m = maskBytes(D.sel); setSel(maskCanvas(kind === 'feather' ? FX.feather(m, D.w, D.h, r) : FX.grow(m, D.w, D.h, r), D.w, D.h), 'new', kind === 'feather' ? 'Soften edge' : r > 0 ? 'Grow' : 'Shrink'); }

/* ---------- layers ---------- */
function duplicate() { const l = act(), i = D.layers.indexOf(l); if (D.sel && l.type !== 'adjust') { const o = mk(D.w, D.h), g = cx2(o); g.save(); place(g, l); g.drawImage(shown(l), 0, 0); g.restore(); g.globalCompositeOperation = 'destination-in'; g.drawImage(D.sel, 0, 0); insert(layer({ name: l.name + ' part', c: o })); return commit('Copy to a layer'); } insert({ ...l, id: nid++, name: l.name + ' copy', edit: false }, i + 1); commit('Duplicate'); }
function removeLayer() { if (D.layers.length < 2) return toast('A picture needs at least one layer.'); const i = D.layers.indexOf(act()); D.layers.splice(i, 1); D.active = D.layers[Math.max(0, i - 1)].id; commit('Delete layer'); }
function shift(n) { const i = D.layers.indexOf(act()), j = i + n; if (j < 0 || j >= D.layers.length) return; [D.layers[i], D.layers[j]] = [D.layers[j], D.layers[i]]; commit(n > 0 ? 'Move up' : 'Move down'); }
function mergeDown() { const i = D.layers.indexOf(act()); if (i < 1) return toast('There is no layer below this one.'); const a = D.layers[i - 1], b = D.layers[i]; if (a.type === 'adjust') return toast('Move this layer above a picture first.'); const c = mk(D.w, D.h); compose(cx2(c), D.w, D.h, [{ ...a, op: 1, vis: true, blend: 'source-over' }, { ...b, vis: true }]); D.layers.splice(i - 1, 2, layer({ name: a.name, c, op: a.op, blend: a.blend, vis: a.vis })); D.active = D.layers[i - 1].id; commit('Merge down'); }
function flatten() { const c = flat(); D.layers = [layer({ name: 'Picture', c })]; D.active = D.layers[0].id; commit('Flatten'); }
function addMask() { const l = act(); if (l.mask) { l.mask = null; l.edit = false; return commit('Delete mask'); } if (l.type !== 'adjust') plain(l); l.mask = selFor(l) || (() => { const c = mk(l.c ? l.c.width : D.w, l.c ? l.c.height : D.h), g = cx2(c); g.fillRect(0, 0, c.width, c.height); return c; })(); l.edit = true; D.sel = null; antsOld = true; commit('Add mask'); }
function addAdjust(k, p, name) { const l = act(), o = layer({ type: 'adjust', name: name || (k === 'look' ? FX.LOOKS[p.i].name : FX.ADJ[k].name), adj: { k, p: p || FX.startOf(k) } }); if (D.sel) { o.mask = cp(D.sel); D.sel = null; antsOld = true; } insert(o, D.layers.indexOf(l) + 1); commit(o.name); return o; }
function clearSel() { const l = act(); if (l.type === 'adjust') return; if (!D.sel) return removeLayer(); pour(solid('#000'), 'Clear', 1, 'destination-out'); }

/* ---------- size of the picture ---------- */
function cropTo(x, y, w, h, name = 'Crop') { x = Math.round(x); y = Math.round(y); w = Math.max(1, Math.round(w)); h = Math.max(1, Math.round(h)); for (const l of D.layers) { if (l.type === 'adjust') { if (l.mask) { const m = mk(w, h); if (name !== 'Crop') { cx2(m).fillRect(0, 0, w, h); cx2(m).clearRect(-x, -y, D.w, D.h); } cx2(m).drawImage(l.mask, -x, -y); l.mask = m; } } else { l.x -= x; l.y -= y; } } if (D.sel) { const s = mk(w, h); cx2(s).drawImage(D.sel, -x, -y); D.sel = s; } D.w = w; D.h = h; antsOld = true; commit(name); fitView(); }
function redo_(w, h, f, name) { const go = (c) => { const o = mk(w, h), g = cx2(o); g.imageSmoothingQuality = 'high'; f(g); g.drawImage(c, 0, 0); return o; }; for (const l of D.layers) { if (l.type !== 'adjust') { plain(l); if (l.c.width !== D.w || l.c.height !== D.h) { const cut = (c) => { const o = mk(D.w, D.h); cx2(o).drawImage(c, l.x, l.y); return o; }; l.c = cut(l.c); if (l.mask) l.mask = cut(l.mask); l.x = l.y = 0; } l.c = go(l.c); } if (l.mask) l.mask = go(l.mask); } if (D.sel) D.sel = go(D.sel); D.w = w; D.h = h; antsOld = true; commit(name); fitView(); }
const resize = (w, h) => { const W = D.w, Q = D.h; redo_(Math.round(w), Math.round(h), (g) => g.scale(w / W, h / Q), 'Picture size'); };
const turn = (d) => { const W = D.w, Q = D.h; redo_(Q, W, (g) => { if (d > 0) { g.translate(Q, 0); g.rotate(Math.PI / 2); } else { g.translate(0, W); g.rotate(-Math.PI / 2); } }, 'Turn'); };
const flip = (v) => { const W = D.w, Q = D.h; redo_(W, Q, (g) => v ? (g.translate(0, Q), g.scale(1, -1)) : (g.translate(W, 0), g.scale(-1, 1)), 'Flip'); };

/* ---------- text and shapes: kept as settings, drawn again when they change ---------- */
const FONTS = ['Arial', 'Georgia', 'Times New Roman', 'Courier New', 'Verdana', 'Trebuchet MS', 'Impact', 'Oswald', 'Playfair Display', 'Pacifico', 'Caveat', 'Bebas Neue', 'Montserrat', 'Lora', 'Abril Fatface'], WEBF = FONTS.slice(7);
async function font(name) { if (!WEBF.includes(name)) return; const id = 'f-' + name.replace(/ /g, ''); if (!$(id)) { const l = document.createElement('link'); l.id = id; l.rel = 'stylesheet'; l.href = `https://fonts.googleapis.com/css2?family=${name.replace(/ /g, '+')}&display=swap`; document.head.append(l); await new Promise((ok) => { l.onload = l.onerror = ok; setTimeout(ok, 4000); }); } try { await document.fonts.load(`40px "${name}"`); } catch { /* the plain font is used */ } }
function drawText(t) { const g0 = cx2(mk(1, 1)), f = `${t.italic ? 'italic ' : ''}${t.bold ? '700 ' : '400 '}${t.size}px "${t.font}", Arial, sans-serif`; g0.font = f; const L = (t.text || ' ').split('\n'), wd = L.map((s) => g0.measureText(s).width), lh = t.size * t.line, pad = Math.ceil(t.size * .3 + t.sw), W = Math.max(...wd) + pad * 2, c = mk(W, lh * L.length + pad * 2 + t.size * .15), g = cx2(c); g.font = f; g.textBaseline = 'alphabetic'; g.lineJoin = 'round'; L.forEach((s, i) => { const x = pad + (t.align === 'center' ? (W - pad * 2 - wd[i]) / 2 : t.align === 'right' ? W - pad * 2 - wd[i] : 0), y = pad + lh * i + t.size * .95; if (t.sw) { g.strokeStyle = t.sc; g.lineWidth = t.sw * 2; g.strokeText(s, x, y); } g.fillStyle = t.color; g.fillText(s, x, y); }); return c; }
function drawShape(s, w, h) { const p = s.sw + 1, c = mk(Math.abs(w) + p * 2, Math.abs(h) + p * 2), g = cx2(c), W = Math.abs(w), Q = Math.abs(h), cxx = p + W / 2, cyy = p + Q / 2; g.beginPath(); if (s.kind === 'rect') g.roundRect(p, p, W, Q, Math.min(s.r, W / 2, Q / 2)); else if (s.kind === 'ellipse') g.ellipse(cxx, cyy, W / 2, Q / 2, 0, 0, 7); else if (s.kind === 'triangle') { g.moveTo(cxx, p); g.lineTo(p + W, p + Q); g.lineTo(p, p + Q); g.closePath(); } else if (s.kind === 'star') { for (let i = 0; i < 10; i++) { const r = i % 2 ? .42 : 1, a = -Math.PI / 2 + i * Math.PI / 5; g.lineTo(cxx + Math.cos(a) * W / 2 * r, cyy + Math.sin(a) * Q / 2 * r); } g.closePath(); } else if (s.kind === 'heart') { g.moveTo(cxx, p + Q); g.bezierCurveTo(p - W * .25, p + Q * .5, p + W * .12, p - Q * .18, cxx, p + Q * .27); g.bezierCurveTo(p + W * .88, p - Q * .18, p + W * 1.25, p + Q * .5, cxx, p + Q); } else { const x0 = w < 0 ? p + W : p, y0 = h < 0 ? p + Q : p, x1 = w < 0 ? p : p + W, y1 = h < 0 ? p : p + Q; g.moveTo(x0, y0); g.lineTo(x1, y1); g.lineCap = 'round'; g.strokeStyle = s.fill; g.lineWidth = Math.max(1, s.sw); if (s.kind === 'arrow') { const a = Math.atan2(y1 - y0, x1 - x0), n = Math.max(8, s.sw * 3.2); g.stroke(); g.beginPath(); for (const q of [2.6, -2.6]) { g.moveTo(x1, y1); g.lineTo(x1 + Math.cos(a + q) * n, y1 + Math.sin(a + q) * n); } } g.stroke(); return c; } g.fillStyle = s.fill; if (s.solid) g.fill(); if (s.sw) { g.strokeStyle = s.stroke; g.lineWidth = s.sw; g.stroke(); } return c; }

/* ---------- slow jobs in the worker ---------- */
let wk = null, wn = 0; const wait = new Map();
function job(name, im, a, m, tell) { if (!wk) { wk = new Worker('worker.js'); wk.onmessage = ({ data }) => { const w = wait.get(data.id); if (!w) return; if (data.t !== undefined) return w.tell && w.tell(data.t); wait.delete(data.id); data.error ? w.no(Error(data.error)) : w.ok(data.d); }; wk.onerror = (e) => { for (const w of wait.values()) w.no(Error(e.message || 'The work stopped.')); wait.clear(); wk = null; }; } const id = ++wn, d = im.data.buffer; return new Promise((ok, no) => { wait.set(id, { ok, no, tell }); wk.postMessage({ id, job: name, d, w: im.width, h: im.height, a, m: m && m.buffer }, m ? [d, m.buffer] : [d]); }); }
function jobStop() { if (wk) wk.terminate(); wk = null; for (const w of wait.values()) w.no(Error('stopped')); wait.clear(); }
/** Take something out: fill the mask (a canvas of the size of the picture) with what is around it. */
async function removeArea(mask, name) {
  let l = act(); if (l.type !== 'pixels') { const c = flat(); l = insert(layer({ name: 'Cleaned', c }), D.layers.length); } plain(l); const s = mk(l.c.width, l.c.height); cx2(s).drawImage(mask, -l.x, -l.y); const m = FX.grow(maskBytes(s).map((v) => v > 40 ? 255 : 0), s.width, s.height, Math.max(2, Math.round(Math.max(D.w, D.h) / 500)));
  const src = l.c, w = src.width, h = src.height, soft = maskCanvas(FX.feather(m, w, h, 1), w, h);
  await busy(name, async (tell) => { const f = unpix(await job('fill', pix(src), null, m, tell), w, h), t = cx2(f); t.globalCompositeOperation = 'destination-in'; t.drawImage(soft, 0, 0); const o = cp(src); cx2(o).drawImage(f, 0, 0); l.c = o; D.sel = null; antsOld = true; commit(name); });
}
async function selectSubject() { const im = pix(flat()), b = D.sel ? maskBox(D.sel) : null; await busy('Finding the subject', async () => { const d = await job('subject', im, { box: b && [b[0], b[1], b[0] + b[2], b[1] + b[3]] }); const c = maskCanvas(new Uint8Array(d), D.w, D.h); if (!maskBox(c)) return toast('No clear subject was found. Draw a box around it with Select, then try again.'); setSel(c, 'new', 'Select subject'); }); }
