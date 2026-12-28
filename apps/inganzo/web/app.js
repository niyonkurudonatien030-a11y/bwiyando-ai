/* app.js - Inganzo Studio screens: menus, ribbon, Writer, Paint, Score and piano.
   The Python server (server.py) does engraving, file formats, sound files and OMR. */
"use strict";
{
// ====================================================================== utilities
const $ = s => document.querySelector(s);
const el = (tag, attrs = {}, html = "") => { const e = document.createElement(tag); for (const k in attrs) e.setAttribute(k, attrs[k]); e.innerHTML = html; return e; };

async function api(path, body) {
  const r = await fetch(path, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body || {})});
  const j = await r.json();
  if (!r.ok || j.error) throw new Error(j.error || r.statusText);
  return j;
}
function download(b64, name, mime) {
  const bin = atob(b64), bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const url = URL.createObjectURL(new Blob([bytes], {type: mime}));
  const a = el("a", {href: url, download: name}); document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}
function downloadDataURL(url, name) { const a = el("a", {href: url, download: name}); document.body.append(a); a.click(); a.remove(); }
let toastTimer;
function toast(msg, ms = 2600) { const t = $("#toast"); t.textContent = msg; t.style.display = "block"; clearTimeout(toastTimer); toastTimer = setTimeout(() => t.style.display = "none", ms); }
async function guard(fn) { try { await fn(); } catch (e) { console.error(e); toast("Error: " + e.message, 5000); } }

/* a small form dialog: fields = [{id,label,type,value,options}] -> Promise of values or null */
function ask(title, fields, okText = "OK") {
  return new Promise(resolve => {
    const d = $("#dlg"); $("#dlg-title").textContent = title; const body = $("#dlg-body"); body.innerHTML = "";
    for (const f of fields) {
      if (f.type === "html") { body.append(el("div", {}, f.value)); continue; }
      const lab = el("label", {}, f.label);
      let inp;
      if (f.type === "select") { inp = el("select"); for (const [v, t] of f.options) { const o = el("option", {value: v}, t); if (String(v) === String(f.value)) o.selected = true; inp.append(o); } }
      else if (f.type === "textarea") { inp = el("textarea"); inp.value = f.value || ""; }
      else { inp = el("input", {type: f.type || "text"}); inp.value = f.value ?? ""; if (f.min !== undefined) inp.min = f.min; if (f.max !== undefined) inp.max = f.max; }
      inp.id = "f_" + f.id; lab.append(inp); body.append(lab);
    }
    $("#dlg-ok").textContent = okText;
    const done = ok => { d.close(); $("#dlg-ok").onclick = $("#dlg-cancel").onclick = null;
      if (!ok) return resolve(null); const out = {}; for (const f of fields) if (f.type !== "html") out[f.id] = $("#f_" + f.id).value; resolve(out); };
    $("#dlg-ok").onclick = () => done(true); $("#dlg-cancel").onclick = () => done(false);
    d.showModal();
  });
}
function pickFile(accept) {
  return new Promise(resolve => {
    const inp = $("#file-open"); inp.value = ""; inp.accept = accept || "";
    inp.onchange = () => { const f = inp.files[0]; if (!f) return resolve(null);
      const r = new FileReader(); r.onload = () => resolve({name: f.name, data: r.result.split(",")[1], url: r.result}); r.readAsDataURL(f); };
    inp.click();
  });
}

// ====================================================================== state
const S = {
  doc: "writer",
  title: "Untitled", author: "",
  zoom: {writer: 100, paint: 100, score: 100},
  dirty: false,
};
function setDirty(v = true) { S.dirty = v; $("#st-saved").textContent = v ? "Not saved" : "Saved"; autosave(); }
function autosave() {
  clearTimeout(autosave.t);
  autosave.t = setTimeout(() => { try { localStorage.setItem("inganzo.autosave", JSON.stringify({title: S.title, author: S.author, text: $("#page").innerHTML, score: Sc.score})); } catch (e) {} }, 800);
}

// ====================================================================== commands
const CMD = {};
function cmd(id, label, run, key) { CMD[id] = {id, label, run, key}; }
function run(id) { const c = CMD[id]; if (!c) return toast("Not available: " + id); guard(async () => { await c.run(); }); }

// ====================================================================== WRITER
const W = {
  exec(c, v = null) { $("#page").focus(); document.execCommand(c, false, v); setDirty(); W.count(); },
  count() { const t = $("#page").innerText.trim(); const words = t ? t.split(/\s+/).length : 0;
    if (S.doc === "writer") $("#st-info").textContent = `${words} words, ${t.length} characters, ${t ? t.split(/\n+/).length : 0} lines`; },
  insertHTML(h) { W.exec("insertHTML", h); },
};
cmd("w.bold", "Bold", () => W.exec("bold"), "Ctrl+B");
cmd("w.italic", "Italic", () => W.exec("italic"), "Ctrl+I");
cmd("w.underline", "Underline", () => W.exec("underline"), "Ctrl+U");
cmd("w.strike", "Strikethrough", () => W.exec("strikeThrough"));
cmd("w.sup", "Superscript", () => W.exec("superscript"));
cmd("w.sub", "Subscript", () => W.exec("subscript"));
cmd("w.left", "Align left", () => W.exec("justifyLeft"), "Ctrl+L");
cmd("w.center", "Centre", () => W.exec("justifyCenter"), "Ctrl+E");
cmd("w.right", "Align right", () => W.exec("justifyRight"), "Ctrl+R");
cmd("w.justify", "Justify", () => W.exec("justifyFull"), "Ctrl+J");
cmd("w.ul", "Bullets", () => W.exec("insertUnorderedList"));
cmd("w.ol", "Numbering", () => W.exec("insertOrderedList"));
cmd("w.indent", "Increase indent", () => W.exec("indent"));
cmd("w.outdent", "Decrease indent", () => W.exec("outdent"));
cmd("w.h1", "Title", () => W.exec("formatBlock", "h1"));
cmd("w.h2", "Heading", () => W.exec("formatBlock", "h2"));
cmd("w.h3", "Subheading", () => W.exec("formatBlock", "h3"));
cmd("w.p", "Normal text", () => W.exec("formatBlock", "p"));
cmd("w.quote", "Quote (verse block)", () => W.exec("formatBlock", "blockquote"));
cmd("w.clear", "Clear formatting", () => W.exec("removeFormat"));
cmd("w.cut", "Cut", () => W.exec("cut"), "Ctrl+X");
cmd("w.copy", "Copy", () => W.exec("copy"), "Ctrl+C");
cmd("w.paste", "Paste", async () => { try { const t = await navigator.clipboard.readText(); W.exec("insertText", t); } catch (e) { toast("Use Ctrl+V to paste"); } }, "Ctrl+V");
cmd("w.hr", "Horizontal line", () => W.exec("insertHorizontalRule"));
cmd("w.date", "Date and time", () => W.insertHTML(new Date().toLocaleString()));
cmd("w.table", "Table", async () => { const v = await ask("Insert table", [{id: "r", label: "Rows", type: "number", value: 3}, {id: "c", label: "Columns", type: "number", value: 3}]);
  if (!v) return; let h = "<table>"; for (let i = 0; i < +v.r; i++) { h += "<tr>"; for (let j = 0; j < +v.c; j++) h += "<td>&nbsp;</td>"; h += "</tr>"; } W.insertHTML(h + "</table><p><br></p>"); });
cmd("w.image", "Picture from file", async () => { const f = await pickFile("image/*"); if (f) W.insertHTML(`<img src="${f.url}" style="max-width:100%">`); });
cmd("w.paintimg", "Picture from Paint", () => W.insertHTML(`<img src="${P.merged("image/png")}" style="max-width:100%">`));
cmd("w.scoreimg", "Score from Score", async () => { const r = await api("api/engrave", {score: Sc.score}); W.insertHTML(`<div contenteditable="false">${r.svg}</div><p><br></p>`); });
cmd("w.chord", "Chord line (above lyrics)", async () => { const v = await ask("Chord line", [{id: "c", label: "Chords, spaced over the words (e.g.  C      G     Am   F)", value: "C       G       Am      F"}]);
  if (v) W.insertHTML(`<div class="chords">${v.c.replace(/</g, "&lt;")}</div>`); });
cmd("w.symbol", "Symbol", async () => { const v = await ask("Insert symbol", [{id: "s", label: "Symbol", type: "select", value: "\u266A", options: [["\u266A", "\u266A eighth note"], ["\u2669", "\u2669 quarter note"], ["\u266F", "\u266F sharp"], ["\u266D", "\u266D flat"], ["\u00A9", "\u00A9 copyright"], ["\u2014", "\u2014 dash"], ["\u2026", "\u2026 ellipsis"], ["\u00AB", "\u00AB quote"], ["\u00BB", "\u00BB quote"]]}]); if (v) W.exec("insertText", v.s); });
cmd("w.find", "Find and replace", async () => { const v = await ask("Find and replace", [{id: "f", label: "Find"}, {id: "r", label: "Replace with (leave empty to only count)"}]);
  if (!v || !v.f) return; const page = $("#page"); const n = page.innerText.split(v.f).length - 1;
  if (v.r !== "") { const walker = document.createTreeWalker(page, NodeFilter.SHOW_TEXT); let node; while ((node = walker.nextNode())) node.nodeValue = node.nodeValue.split(v.f).join(v.r); setDirty(); }
  toast(`${n} found${v.r !== "" ? ", replaced" : ""}`); });
cmd("w.count", "Word count", () => { W.count(); toast($("#st-info").textContent); });
cmd("w.font", "Font", () => {});
cmd("w.upper", "UPPERCASE", () => { const s = getSelection().toString(); if (s) W.exec("insertText", s.toUpperCase()); });
cmd("w.lower", "lowercase", () => { const s = getSelection().toString(); if (s) W.exec("insertText", s.toLowerCase()); });
cmd("w.speak", "Read aloud", () => { const t = getSelection().toString() || $("#page").innerText; speechSynthesis.cancel(); speechSynthesis.speak(new SpeechSynthesisUtterance(t)); });
cmd("w.stopspeak", "Stop reading", () => speechSynthesis.cancel());

// ====================================================================== PAINT
const P = {
  W: 1200, H: 800, layers: [], cur: 0, tool: "brush", color: "#1d1a17", size: 12, opacity: 100, fill: false,
  undo: [], redo: [], drawing: false, last: null, start: null,
  stroke: document.createElement("canvas"),
  init() {
    P.display = $("#display"); P.overlay = $("#overlay");
    P.stroke.width = P.W; P.stroke.height = P.H;
    P.addLayer("Background", true);
    const ov = P.overlay;
    ov.addEventListener("pointerdown", P.down); ov.addEventListener("pointermove", P.move);
    window.addEventListener("pointerup", P.up);
    P.render();
  },
  newCanvas() { const c = document.createElement("canvas"); c.width = P.W; c.height = P.H; return c; },
  addLayer(name, white = false) {
    const c = P.newCanvas(); if (white) { const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, P.W, P.H); }
    P.layers.splice(P.cur + (P.layers.length ? 1 : 0), 0, {name: name || "Layer " + (P.layers.length + 1), canvas: c, visible: true, opacity: 100});
    P.cur = Math.min(P.layers.length - 1, P.cur + (P.layers.length > 1 ? 1 : 0)); P.listLayers(); P.render();
  },
  ctx() { return P.layers[P.cur].canvas.getContext("2d"); },
  render() {
    const g = P.display.getContext("2d"); g.clearRect(0, 0, P.W, P.H);
    P.layers.forEach((L, i) => { if (!L.visible) return; g.globalAlpha = L.opacity / 100; g.drawImage(L.canvas, 0, 0);
      if (i === P.cur && P.drawing && P.strokeMode) { g.globalAlpha = (L.opacity / 100) * (P.opacity / 100); g.globalCompositeOperation = P.tool === "marker" ? "multiply" : "source-over"; g.drawImage(P.stroke, 0, 0); g.globalCompositeOperation = "source-over"; } });
    g.globalAlpha = 1;
  },
  merged(mime = "image/png") { P.render(); if (mime === "image/jpeg") { const c = P.newCanvas(), g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, P.W, P.H); g.drawImage(P.display, 0, 0); return c.toDataURL(mime, 0.92); } return P.display.toDataURL(mime); },
  listLayers() {
    const list = $("#layer-list"); list.innerHTML = "";
    [...P.layers].map((L, i) => [L, i]).reverse().forEach(([L, i]) => {
      const row = el("div", {class: "layer" + (i === P.cur ? " on" : "")});
      const vis = el("input", {type: "checkbox", title: "Show"}); vis.checked = L.visible; vis.onclick = e => { e.stopPropagation(); L.visible = vis.checked; P.render(); };
      const th = el("canvas", {width: 88, height: 60}); th.getContext("2d").drawImage(L.canvas, 0, 0, 88, 60);
      const nm = el("span", {}, L.name); nm.ondblclick = async () => { const v = await ask("Rename layer", [{id: "n", label: "Name", value: L.name}]); if (v) { L.name = v.n; P.listLayers(); } };
      const op = el("input", {type: "range", min: 0, max: 100, value: L.opacity, title: "Opacity"}); op.oninput = () => { L.opacity = +op.value; P.render(); }; op.onclick = e => e.stopPropagation();
      row.append(vis, th, nm, op); row.onclick = () => { P.cur = i; P.listLayers(); };
      list.append(row);
    });
  },
  pos(e) { const r = P.overlay.getBoundingClientRect(); return {x: (e.clientX - r.left) * P.W / r.width, y: (e.clientY - r.top) * P.H / r.height, p: e.pressure || 0.5}; },
  snapshot() { const L = P.layers[P.cur]; P.undo.push({i: P.cur, data: L.canvas.getContext("2d").getImageData(0, 0, P.W, P.H)}); if (P.undo.length > 30) P.undo.shift(); P.redo = []; },
  down(e) {
    const pt = P.pos(e); P.overlay.setPointerCapture(e.pointerId);
    if (!P.layers[P.cur].visible) return toast("This layer is hidden");
    if (P.tool === "picker") { const d = P.display.getContext("2d").getImageData(pt.x | 0, pt.y | 0, 1, 1).data; P.setColor("#" + [d[0], d[1], d[2]].map(v => v.toString(16).padStart(2, "0")).join("")); return; }
    P.snapshot();
    if (P.tool === "fill") { P.flood(pt.x | 0, pt.y | 0); P.render(); P.listLayers(); setDirty(); return; }
    if (P.tool === "text") { ask("Text", [{id: "t", label: "Text"}, {id: "s", label: "Size (px)", type: "number", value: Math.max(16, P.size * 3)}]).then(v => { if (!v) return; const g = P.ctx(); g.globalAlpha = P.opacity / 100; g.fillStyle = P.color; g.font = `${v.s}px Georgia, serif`; g.fillText(v.t, pt.x, pt.y); g.globalAlpha = 1; P.render(); setDirty(); }); return; }
    P.drawing = true; P.last = pt; P.start = pt;
    P.strokeMode = ["brush", "marker", "pencil", "airbrush"].includes(P.tool);
    if (P.strokeMode) { P.stroke.getContext("2d").clearRect(0, 0, P.W, P.H); P.dab(pt, pt); }
    else if (P.tool === "eraser" || P.tool === "chiffon") P.dab(pt, pt);
    P.render();
  },
  move(e) {
    if (!P.drawing) return; const pt = P.pos(e);
    if (["line", "rect", "ellipse"].includes(P.tool)) { P.shape(P.overlay.getContext("2d"), P.start, pt, true); return; }
    P.dab(P.last, pt); P.last = pt; P.render();
  },
  up(e) {
    if (!P.drawing) return; P.drawing = false;
    const pt = P.last ? (e && e.clientX !== undefined ? P.pos(e) : P.last) : P.start;
    if (["line", "rect", "ellipse"].includes(P.tool)) { P.overlay.getContext("2d").clearRect(0, 0, P.W, P.H); P.shape(P.ctx(), P.start, pt, false); }
    if (P.strokeMode) { const g = P.ctx(); g.globalAlpha = P.opacity / 100; g.globalCompositeOperation = P.tool === "marker" ? "multiply" : "source-over"; g.drawImage(P.stroke, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = "source-over"; }
    P.strokeMode = false; P.render(); P.listLayers(); setDirty();
  },
  /* draw from a to b with the current tool */
  dab(a, b) {
    const dist = Math.hypot(b.x - a.x, b.y - a.y), steps = Math.max(1, Math.ceil(dist / Math.max(1, P.size / 4)));
    const s = P.size;
    if (P.tool === "pencil") { const g = P.stroke.getContext("2d"); g.strokeStyle = P.color; g.lineWidth = Math.max(1, s / 4); g.lineCap = g.lineJoin = "round"; g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(b.x + 0.01, b.y); g.stroke(); return; }
    if (P.tool === "marker") { const g = P.stroke.getContext("2d"); g.strokeStyle = P.color; g.lineWidth = s * 1.6; g.lineCap = "square"; g.lineJoin = "bevel"; g.beginPath(); g.moveTo(a.x, a.y); g.lineTo(b.x + 0.01, b.y); g.stroke(); return; }
    for (let k = 0; k <= steps; k++) {
      const t = k / steps, x = a.x + (b.x - a.x) * t, y = a.y + (b.y - a.y) * t;
      if (P.tool === "brush") {                       // soft round brush, pressure changes size
        const g = P.stroke.getContext("2d"), r = s * (0.5 + b.p);
        const grad = g.createRadialGradient(x, y, 0, x, y, r); grad.addColorStop(0, P.color); grad.addColorStop(0.6, P.color + "cc"); grad.addColorStop(1, P.color + "00");
        g.fillStyle = grad; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill();
      } else if (P.tool === "airbrush") {
        const g = P.stroke.getContext("2d"); g.fillStyle = P.color;
        for (let n = 0; n < s; n++) { const ang = Math.random() * 6.283, rr = Math.random() * s * 1.5; g.fillRect(x + Math.cos(ang) * rr, y + Math.sin(ang) * rr, 1.2, 1.2); }
      } else if (P.tool === "eraser") {
        const g = P.ctx(); g.globalCompositeOperation = "destination-out"; g.beginPath(); g.arc(x, y, s, 0, 7); g.fill(); g.globalCompositeOperation = "source-over";
      } else if (P.tool === "chiffon") {            // smudge: drag the colours under the cloth
        const g = P.ctx(), r = Math.max(4, s) | 0;
        const src = g.getImageData((P.lastSm ? P.lastSm.x : x) - r | 0, (P.lastSm ? P.lastSm.y : y) - r | 0, 2 * r, 2 * r);
        const dst = g.getImageData(x - r | 0, y - r | 0, 2 * r, 2 * r);
        const k2 = P.opacity / 200;                  // strength
        for (let j = 0; j < 2 * r; j++) for (let i = 0; i < 2 * r; i++) {
          const d2 = ((i - r) ** 2 + (j - r) ** 2) / (r * r); if (d2 > 1) continue;
          const w = k2 * (1 - d2), o = 4 * (j * 2 * r + i);
          for (let c = 0; c < 4; c++) dst.data[o + c] = dst.data[o + c] * (1 - w) + src.data[o + c] * w;
        }
        g.putImageData(dst, x - r | 0, y - r | 0); P.lastSm = {x, y};
      }
    }
  },
  shape(g, a, b, preview) {
    if (preview) g.clearRect(0, 0, P.W, P.H);
    g.save(); g.globalAlpha = P.opacity / 100; g.strokeStyle = g.fillStyle = P.color; g.lineWidth = Math.max(1, P.size / 2); g.lineCap = "round";
    g.beginPath();
    if (P.tool === "line") { g.moveTo(a.x, a.y); g.lineTo(b.x, b.y); g.stroke(); }
    else if (P.tool === "rect") { g.rect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y)); P.fill ? g.fill() : g.stroke(); }
    else { g.ellipse((a.x + b.x) / 2, (a.y + b.y) / 2, Math.abs(b.x - a.x) / 2 + 0.1, Math.abs(b.y - a.y) / 2 + 0.1, 0, 0, 7); P.fill ? g.fill() : g.stroke(); }
    g.restore();
  },
  /* scanline flood fill with a colour tolerance */
  flood(x0, y0) {
    const g = P.ctx(), img = g.getImageData(0, 0, P.W, P.H), d = img.data, W = P.W, H = P.H;
    const at = (x, y) => 4 * (y * W + x), t = at(x0, y0), tgt = [d[t], d[t + 1], d[t + 2], d[t + 3]];
    const c = P.color, col = [parseInt(c.slice(1, 3), 16), parseInt(c.slice(3, 5), 16), parseInt(c.slice(5, 7), 16), 255];
    const same = o => Math.abs(d[o] - tgt[0]) + Math.abs(d[o + 1] - tgt[1]) + Math.abs(d[o + 2] - tgt[2]) + Math.abs(d[o + 3] - tgt[3]) <= 48;
    if (col.every((v, i) => v === tgt[i])) return;
    const seen = new Uint8Array(W * H), stack = [[x0, y0]];
    while (stack.length) {
      let [x, y] = stack.pop(); while (x > 0 && same(at(x - 1, y)) && !seen[y * W + x - 1]) x--;
      let up = false, dn = false;
      for (; x < W && same(at(x, y)) && !seen[y * W + x]; x++) {
        const o = at(x, y); seen[y * W + x] = 1; d[o] = col[0]; d[o + 1] = col[1]; d[o + 2] = col[2]; d[o + 3] = 255;
        if (y > 0) { const s1 = same(at(x, y - 1)) && !seen[(y - 1) * W + x]; if (s1 && !up) { stack.push([x, y - 1]); up = true; } else if (!s1) up = false; }
        if (y < H - 1) { const s2 = same(at(x, y + 1)) && !seen[(y + 1) * W + x]; if (s2 && !dn) { stack.push([x, y + 1]); dn = true; } else if (!s2) dn = false; }
      }
    }
    g.putImageData(img, 0, 0);
  },
  setColor(c) { P.color = c; const ci = $("#p-color"); if (ci) ci.value = c; },
  setTool(t) { P.tool = t; P.lastSm = null; document.querySelectorAll("[data-tool]").forEach(b => b.classList.toggle("on", b.dataset.tool === t)); $("#st-info").textContent = `Tool: ${t}, size ${P.size}, ${P.W} x ${P.H} px`; },
  resize(w, h) {
    P.layers.forEach(L => { const c = document.createElement("canvas"); c.width = w; c.height = h; c.getContext("2d").drawImage(L.canvas, 0, 0); L.canvas = c; });
    P.W = w; P.H = h; [P.display, P.overlay, P.stroke].forEach(c => { c.width = w; c.height = h; }); P.render(); P.listLayers(); applyZoom();
  },
  transform(kind) {
    P.snapshot(); const L = P.layers[P.cur], c = P.newCanvas(), g = c.getContext("2d");
    if (kind === "flipH") { g.translate(P.W, 0); g.scale(-1, 1); }
    if (kind === "flipV") { g.translate(0, P.H); g.scale(1, -1); }
    if (kind === "rot180") { g.translate(P.W, P.H); g.rotate(Math.PI); }
    g.drawImage(L.canvas, 0, 0); L.canvas = c; P.render(); P.listLayers(); setDirty();
  },
  loadImage(url, newLayer = true) {
    const img = new Image(); img.onload = () => { if (newLayer) P.addLayer("Picture"); P.snapshot(); const g = P.ctx();
      const k = Math.min(P.W / img.width, P.H / img.height, 1); g.drawImage(img, (P.W - img.width * k) / 2, (P.H - img.height * k) / 2, img.width * k, img.height * k); P.render(); P.listLayers(); setDirty(); };
    img.src = url;
  },
  toProject() { return {width: P.W, height: P.H, layers: P.layers.map(L => ({name: L.name, visible: L.visible, opacity: L.opacity, png: L.canvas.toDataURL("image/png")}))}; },
  fromProject(p) {
    if (!p || !p.layers || !p.layers.length) return; P.resize(p.width || 1200, p.height || 800); P.layers = []; P.cur = 0;
    p.layers.forEach((L, i) => { const c = P.newCanvas(); const img = new Image(); img.onload = () => { c.getContext("2d").drawImage(img, 0, 0); P.render(); P.listLayers(); }; img.src = L.png;
      P.layers.push({name: L.name || "Layer " + (i + 1), canvas: c, visible: L.visible !== false, opacity: L.opacity ?? 100}); });
    P.listLayers(); P.render();
  },
};
const TOOLS = [["pencil", "\u270E", "Pencil"], ["brush", "\uD83D\uDD8C", "Brush"], ["marker", "\u2590", "Marker"], ["airbrush", "\u2234", "Airbrush"],
  ["chiffon", "\u2248", "Chiffon (smudge)"], ["eraser", "\u232B", "Eraser"], ["fill", "\u25A7", "Fill"], ["picker", "\u25C9", "Colour picker"],
  ["line", "\u2571", "Line"], ["rect", "\u25AD", "Rectangle"], ["ellipse", "\u25EF", "Ellipse"], ["text", "T", "Text"]];
for (const [t, , name] of TOOLS) cmd("p.tool." + t, name, () => P.setTool(t));
cmd("p.undo", "Undo", () => { const u = P.undo.pop(); if (!u) return; const g = P.layers[u.i].canvas.getContext("2d"); P.redo.push({i: u.i, data: g.getImageData(0, 0, P.W, P.H)}); g.putImageData(u.data, 0, 0); P.render(); P.listLayers(); });
cmd("p.redo", "Redo", () => { const u = P.redo.pop(); if (!u) return; const g = P.layers[u.i].canvas.getContext("2d"); P.undo.push({i: u.i, data: g.getImageData(0, 0, P.W, P.H)}); g.putImageData(u.data, 0, 0); P.render(); P.listLayers(); });
cmd("p.clear", "Clear layer", () => { P.snapshot(); P.ctx().clearRect(0, 0, P.W, P.H); P.render(); P.listLayers(); setDirty(); });
cmd("p.size", "Canvas size", async () => { const v = await ask("Canvas size", [{id: "w", label: "Width (px)", type: "number", value: P.W}, {id: "h", label: "Height (px)", type: "number", value: P.H}]); if (v) P.resize(+v.w, +v.h); });
cmd("p.flipH", "Flip horizontal", () => P.transform("flipH"));
cmd("p.flipV", "Flip vertical", () => P.transform("flipV"));
cmd("p.rot180", "Rotate 180\u00B0", () => P.transform("rot180"));
cmd("p.import", "Import picture as layer", async () => { const f = await pickFile("image/*"); if (f) P.loadImage(f.url); });
cmd("p.png", "Save picture as PNG", () => downloadDataURL(P.merged("image/png"), S.title + ".png"));
cmd("p.jpg", "Save picture as JPEG", () => downloadDataURL(P.merged("image/jpeg"), S.title + ".jpg"));
cmd("p.fill", "Filled shapes", () => { P.fill = !P.fill; toast(P.fill ? "Shapes are filled" : "Shapes are outlines"); });
cmd("layer.add", "New layer", () => P.addLayer());
cmd("layer.delete", "Delete layer", () => { if (P.layers.length < 2) return toast("Keep at least one layer"); P.layers.splice(P.cur, 1); P.cur = Math.max(0, P.cur - 1); P.listLayers(); P.render(); });
cmd("layer.up", "Move layer up", () => { if (P.cur >= P.layers.length - 1) return; [P.layers[P.cur], P.layers[P.cur + 1]] = [P.layers[P.cur + 1], P.layers[P.cur]]; P.cur++; P.listLayers(); P.render(); });
cmd("layer.down", "Move layer down", () => { if (P.cur <= 0) return; [P.layers[P.cur], P.layers[P.cur - 1]] = [P.layers[P.cur - 1], P.layers[P.cur]]; P.cur--; P.listLayers(); P.render(); });
cmd("layer.merge", "Merge down", () => { if (P.cur <= 0) return; const a = P.layers[P.cur], b = P.layers[P.cur - 1]; const g = b.canvas.getContext("2d"); g.globalAlpha = a.opacity / 100; g.drawImage(a.canvas, 0, 0); g.globalAlpha = 1; P.layers.splice(P.cur, 1); P.cur--; P.listLayers(); P.render(); });

// ====================================================================== SCORE
const DUR = [[1, "Whole", "7"], [2, "Half", "6"], [4, "Quarter", "5"], [8, "Eighth", "4"], [16, "16th", "3"], [32, "32nd", "2"]];
const STEPS = "CDEFGAB", STEP_SEMI = [0, 2, 4, 5, 7, 9, 11];
const DIV = 480;
const Sc = {
  score: null, sel: null, cursor: [0, 0, 0], type: 4, dots: 0, rest: false, input: true, geometry: [], playing: null,
  ticks(e) { let b = DIV * 4 / e.type, t = b; for (let i = 0; i < e.dots; i++) { b /= 2; t += b; } return t; },
  mticks() { return Sc.score.beats * DIV * 4 / Sc.score.beat_type; },
  midi(p) { return 12 * (p.octave + 1) + STEP_SEMI[p.step] + p.alter; },
  fromMidi(m) { const tbl = [[0, 0], [0, 1], [1, 0], [1, 1], [2, 0], [3, 0], [3, 1], [4, 0], [4, 1], [5, 0], [5, 1], [6, 0]]; const [s, a] = tbl[m % 12]; return {step: s, octave: Math.floor(m / 12) - 1, alter: a}; },
  part() { return Sc.score.parts[Sc.cursor[0]]; },
  measure(i) { const p = Sc.part(); while (p.measures.length <= i) Sc.score.parts.forEach(pp => pp.measures.push({events: []})); return p.measures[i]; },
  async draw() {
    clearTimeout(Sc.drawT);
    return new Promise(res => { Sc.drawT = setTimeout(async () => {
      try {
        const r = await api("api/engrave", {score: Sc.score, selected: Sc.sel, cursor: Sc.input ? Sc.cursor : null, playing: Sc.playing});
        $("#score-paper").innerHTML = r.svg; Sc.geometry = r.geometry; Sc.status();
      } catch (e) { toast(e.message); }
      res(); }, 20); });
  },
  status() {
    if (S.doc !== "score") return; const s = Sc.score, nm = DUR.find(d => d[0] === Sc.type)[1];
    $("#st-info").textContent = `${s.parts.length} part(s), ${Math.max(...s.parts.map(p => p.measures.length))} measures, ${s.beats}/${s.beat_type}, \u2669 = ${s.tempo} | input: ${nm}${Sc.dots ? " dotted" : ""}${Sc.rest ? " rest" : ""} | bar ${Sc.cursor[1] + 1}`;
    document.querySelectorAll("[data-dur]").forEach(b => b.classList.toggle("on", +b.dataset.dur === Sc.type));
  },
  changed() { setDirty(); Sc.draw(); },
  /* insert a note (midi list) or a rest at the cursor; moves to the next bar when this one is full */
  insert(midis) {
    let [p, m, i] = Sc.cursor;
    const ev = {kind: midis ? "note" : "rest", type: Sc.type, dots: Sc.dots, pitches: midis ? midis.map(Sc.fromMidi) : [], tie: false, lyric: ""};
    let meas = Sc.measure(m);
    const used = meas.events.reduce((a, e) => a + Sc.ticks(e), 0);
    if (i >= meas.events.length && used + Sc.ticks(ev) > Sc.mticks()) { m++; i = 0; meas = Sc.measure(m); }
    meas.events.splice(i, 0, ev);
    Sc.cursor = [p, m, i + 1]; Sc.sel = null;
    if (midis) Audio.note(midis, 0.6);
    Sc.changed();
  },
  lastMidi() { const [p, m, i] = Sc.cursor; const evs = []; Sc.part().measures.forEach((mm, k) => mm.events.forEach((e, j) => { if (k < m || (k === m && j < i)) evs.push(e); })); for (let k = evs.length - 1; k >= 0; k--) if (evs[k].kind === "note" && evs[k].pitches.length) return Sc.midi(evs[k].pitches[0]); return Sc.part().clef === "bass" ? 48 : 67; },
  letter(L, chord = false) {
    const step = STEPS.indexOf(L), ref = Sc.lastMidi();
    const ka = keyAlters(Sc.score.key);
    let best = null;
    for (let oct = 1; oct <= 7; oct++) { const mm = 12 * (oct + 1) + STEP_SEMI[step] + (ka[step] || 0); if (best === null || Math.abs(mm - ref) < Math.abs(best - ref)) best = mm; }
    if (chord && Sc.sel) { const e = Sc.getSel(); if (e && e.kind === "note") { let mm = best; while (mm <= Sc.midi(e.pitches[e.pitches.length - 1])) mm += 12; e.pitches.push(Sc.fromMidi(mm)); Audio.note(e.pitches.map(Sc.midi), 0.6); return Sc.changed(); } }
    Sc.insert([best]); Sc.sel = [Sc.cursor[0], Sc.cursor[1], Sc.cursor[2] - 1];
  },
  getSel() { if (!Sc.sel) return null; const [p, m, i] = Sc.sel; return Sc.score.parts[p]?.measures[m]?.events[i] || null; },
  selectPrevOrSel() { if (!Sc.sel) { const [p, m, i] = Sc.cursor; if (i > 0) Sc.sel = [p, m, i - 1]; } return Sc.getSel(); },
  transpose(n) { const e = Sc.selectPrevOrSel(); if (!e || e.kind !== "note") return; e.pitches = e.pitches.map(p => Sc.fromMidi(Sc.midi(p) + n)); Audio.note(e.pitches.map(Sc.midi), 0.5); Sc.changed(); },
  del() { const target = Sc.sel || (Sc.cursor[2] > 0 ? [Sc.cursor[0], Sc.cursor[1], Sc.cursor[2] - 1] : null); if (!target) return; const [p, m, i] = target; Sc.score.parts[p].measures[m].events.splice(i, 1); Sc.cursor = [p, m, i]; Sc.sel = null; Sc.changed(); },
  move(d) {
    let [p, m, i] = Sc.cursor; const ms = Sc.part().measures;
    i += d; if (i < 0) { if (m > 0) { m--; i = ms[m].events.length; } else i = 0; } else if (i > (ms[m]?.events.length || 0)) { if (m + 1 < ms.length) { m++; i = 0; } else i--; }
    Sc.cursor = [p, m, i]; Sc.sel = i > 0 ? [p, m, i - 1] : null; Sc.draw();
  },
  click(ev) {
    const hit = ev.target.closest(".hit");
    if (hit) { const [p, m, i] = hit.dataset.key.split(":").map(Number); Sc.sel = [p, m, i]; Sc.cursor = [p, m, i + 1]; const e = Sc.getSel(); if (e && e.kind === "note") Audio.note(e.pitches.map(Sc.midi), 0.5); Sc.draw(); return; }
    // empty place on a staff: insert the pitch under the mouse
    const svg = $("#score-paper svg"); if (!svg) return; const r = svg.getBoundingClientRect(); const k = svg.viewBox.baseVal.width / r.width;
    const x = (ev.clientX - r.left) * k, y = (ev.clientY - r.top) * k;
    for (const sys of Sc.geometry) for (const st of sys.staves) {
      if (y < st.top - 3 * st.sp || y > st.top + 7 * st.sp) continue;
      const ms = sys.measures.find(mm => x >= mm.x0 && x <= mm.x1); if (!ms) continue;
      const pos = Math.round((st.top + 4 * st.sp - y) / (st.sp / 2));
      const dia = (st.clef === "treble" ? 30 : 18) + pos, step = ((dia % 7) + 7) % 7, oct = Math.floor(dia / 7);
      const ka = keyAlters(Sc.score.key), midi = 12 * (oct + 1) + STEP_SEMI[step] + (ka[step] || 0);
      const evs = Sc.score.parts[st.part].measures[ms.measure]?.events || [];
      let idx = evs.length, t = 0; for (let j = 0; j < evs.length; j++) { const col = ms.cols.find(c => c[0] === t); if (col && x < col[1]) { idx = j; break; } t += Sc.ticks(evs[j]); }
      Sc.cursor = [st.part, ms.measure, idx]; Sc.insert(Sc.rest ? null : [midi]); return;
    }
  },
};
function keyAlters(f) { const sharp = [3, 0, 4, 1, 5, 2, 6], flat = [6, 2, 5, 1, 4, 0, 3], a = {}; if (f > 0) sharp.slice(0, f).forEach(s => a[s] = 1); if (f < 0) flat.slice(0, -f).forEach(s => a[s] = -1); return a; }

/* in note-input mode a duration key chooses the length of the next note (as in MuseScore);
   with input off it changes the selected note */
for (const [t, name, key] of DUR) cmd("s.dur" + t, name + " note", () => { Sc.type = t; const e = !Sc.input && Sc.sel && Sc.getSel(); if (e) { e.type = t; Sc.changed(); } else Sc.status(); }, key);
cmd("s.dot", "Dot", () => { const e = !Sc.input && Sc.getSel(); if (e) { e.dots = (e.dots + 1) % 3; Sc.changed(); } else { Sc.dots = (Sc.dots + 1) % 2; Sc.status(); } }, ".");
cmd("s.rest", "Rest", () => { const e = Sc.getSel(); if (e) { e.kind = "rest"; e.pitches = []; Sc.changed(); } else Sc.insert(null); }, "0");
cmd("s.sharp", "Sharp", () => { const e = Sc.selectPrevOrSel(); if (e && e.kind === "note") { e.pitches.forEach(p => p.alter = Math.min(2, p.alter + 1)); Sc.changed(); } }, "+");
cmd("s.flat", "Flat", () => { const e = Sc.selectPrevOrSel(); if (e && e.kind === "note") { e.pitches.forEach(p => p.alter = Math.max(-2, p.alter - 1)); Sc.changed(); } }, "-");
cmd("s.natural", "Natural", () => { const e = Sc.selectPrevOrSel(); if (e && e.kind === "note") { e.pitches.forEach(p => p.alter = 0); Sc.changed(); } }, "=");
cmd("s.tie", "Tie", () => { const e = Sc.selectPrevOrSel(); if (e) { e.tie = !e.tie; Sc.changed(); } }, "T");
cmd("s.up", "Up a semitone", () => Sc.transpose(1), "\u2191");
cmd("s.down", "Down a semitone", () => Sc.transpose(-1), "\u2193");
cmd("s.octup", "Up an octave", () => Sc.transpose(12), "Ctrl+\u2191");
cmd("s.octdown", "Down an octave", () => Sc.transpose(-12), "Ctrl+\u2193");
cmd("s.delete", "Delete note", () => Sc.del(), "Del");
cmd("s.input", "Note input on/off", () => { Sc.input = !Sc.input; toast(Sc.input ? "Note input: on (type A-G or click the staff)" : "Note input: off"); Sc.draw(); }, "N");
cmd("s.addbar", "Add measure", () => { Sc.score.parts.forEach(p => p.measures.splice(Sc.cursor[1] + 1, 0, {events: []})); Sc.changed(); }, "Ctrl+B");
cmd("s.delbar", "Delete measure", () => { if (Sc.part().measures.length < 2) return; Sc.score.parts.forEach(p => p.measures.splice(Sc.cursor[1], 1)); Sc.cursor = [Sc.cursor[0], Math.max(0, Sc.cursor[1] - 1), 0]; Sc.changed(); });
cmd("s.fillrests", "Fill bars with rests", () => { const mt = Sc.mticks(); Sc.score.parts.forEach(p => p.measures.forEach(m => { let gap = mt - m.events.reduce((a, e) => a + Sc.ticks(e), 0); for (const t of [1, 2, 4, 8, 16, 32]) { const sz = DIV * 4 / t; while (gap >= sz) { m.events.push({kind: "rest", type: t, dots: 0, pitches: [], tie: false, lyric: ""}); gap -= sz; } } })); Sc.changed(); });
cmd("s.props", "Score properties", async () => { const s = Sc.score; const v = await ask("Score properties", [{id: "title", label: "Title", value: s.title}, {id: "composer", label: "Composer", value: s.composer}, {id: "lyricist", label: "Words by", value: s.lyricist},
  {id: "tempo", label: "Tempo (quarter notes per minute)", type: "number", value: s.tempo}, {id: "key", label: "Key", type: "select", value: s.key, options: [[-4, "A\u266D major / F minor"], [-3, "E\u266D major / C minor"], [-2, "B\u266D major / G minor"], [-1, "F major / D minor"], [0, "C major / A minor"], [1, "G major / E minor"], [2, "D major / B minor"], [3, "A major / F\u266F minor"], [4, "E major / C\u266F minor"]]},
  {id: "time", label: "Time signature (igipimo)", type: "select", value: s.beats + "/" + s.beat_type, options: [["2/4", "2/4"], ["3/4", "3/4"], ["4/4", "4/4"], ["6/8", "6/8"], ["3/8", "3/8"], ["12/8", "12/8"], ["2/2", "2/2"]]}]);
  if (!v) return; Object.assign(s, {title: v.title, composer: v.composer, lyricist: v.lyricist, tempo: +v.tempo || 96, key: +v.key}); [s.beats, s.beat_type] = v.time.split("/").map(Number); S.title = s.title; $("#proj-title").textContent = S.title; Sc.changed(); });
cmd("s.addpart", "Add part (staff)", async () => { const v = await ask("Add part", [{id: "n", label: "Name", value: "Piano"}, {id: "c", label: "Clef", type: "select", value: "bass", options: [["treble", "Treble (urufunguzo rwa Sol)"], ["bass", "Bass (urufunguzo rwa Fa)"]]},
  {id: "i", label: "Sound", type: "select", value: "grand", options: [["grand", "Grand piano"], ["bright", "Bright piano"], ["epiano", "Electric piano"], ["organ", "Organ"], ["strings", "Strings"], ["inanga", "Inanga"]]}]);
  if (!v) return; const n = Math.max(...Sc.score.parts.map(p => p.measures.length)); Sc.score.parts.push({name: v.n, clef: v.c, instrument: v.i, measures: Array.from({length: n}, () => ({events: []}))}); Sc.changed(); });
cmd("s.partprops", "Part properties", async () => { const p = Sc.part(); const v = await ask("Part: " + p.name, [{id: "n", label: "Name", value: p.name}, {id: "c", label: "Clef", type: "select", value: p.clef, options: [["treble", "Treble"], ["bass", "Bass"]]},
  {id: "i", label: "Sound", type: "select", value: p.instrument, options: [["grand", "Grand piano"], ["bright", "Bright piano"], ["epiano", "Electric piano"], ["organ", "Organ"], ["strings", "Strings"], ["inanga", "Inanga"]]}]); if (v) { Object.assign(p, {name: v.n, clef: v.c, instrument: v.i}); Sc.changed(); } });
cmd("s.delpart", "Delete part", () => { if (Sc.score.parts.length < 2) return toast("A score needs one part"); Sc.score.parts.splice(Sc.cursor[0], 1); Sc.cursor = [0, 0, 0]; Sc.changed(); });
cmd("s.lyric", "Lyric for this note", async () => { const e = Sc.selectPrevOrSel(); if (!e || e.kind !== "note") return toast("Select a note first"); const v = await ask("Lyric (end with - to join to the next syllable)", [{id: "l", label: "Syllable", value: e.lyric}]); if (v) { e.lyric = v.l; Sc.changed(); } }, "L");
cmd("s.lyricsFromWriter", "Lyrics from Writer text", async () => {
  const sel = getSelection().toString(); let text = sel || $("#page").innerText;
  const v = await ask("Lyrics from Writer", [{id: "t", label: "Verse (put hyphens between syllables: In-ga-nzo yanjye ndi-ri-mba)", type: "textarea", value: text.trim().split("\n").slice(0, 4).join(" ")}]);
  if (!v) return; const r = await api("api/syllables", {text: v.t}); let k = 0;
  const [p, m0, i0] = Sc.cursor;
  Sc.score.parts[p].measures.forEach((m, mi) => m.events.forEach((e, ei) => { if ((mi > m0 || (mi === m0 && ei >= Math.max(0, i0 - 1))) && e.kind === "note" && k < r.syllables.length) e.lyric = r.syllables[k++]; }));
  toast(`${k} syllables placed`); Sc.changed(); });
cmd("s.transposeAll", "Transpose score (iyimurangeno)", async () => { const v = await ask("Transpose the whole score", [{id: "n", label: "Semitones (+2 = up a tone)", type: "number", value: 2}]); if (!v) return; const n = +v.n;
  Sc.score.parts.forEach(p => p.measures.forEach(m => m.events.forEach(e => e.pitches = e.pitches.map(q => Sc.fromMidi(Sc.midi(q) + n))))); let f = Sc.score.key + 7 * n; f = ((f % 12) + 12) % 12; if (f > 6) f -= 12; Sc.score.key = f; Sc.changed(); });
cmd("s.new", "New score", async () => { Sc.score = {title: "Untitled song", composer: S.author, lyricist: S.author, tempo: 96, key: 0, beats: 4, beat_type: 4, parts: [{name: "Voice", clef: "treble", instrument: "grand", measures: Array.from({length: 8}, () => ({events: []}))}]}; Sc.cursor = [0, 0, 0]; Sc.sel = null; showDoc("score"); Sc.changed(); });
cmd("s.demo", "Example song", async () => { Sc.score = (await api("api/demo")).score; Sc.cursor = [0, 0, 0]; showDoc("score"); Sc.changed(); });
for (const [k, label] of [["musicxml", "MusicXML (.musicxml) for MuseScore"], ["mxl", "Compressed MusicXML (.mxl)"], ["midi", "MIDI (.mid)"], ["abc", "ABC notation (.abc)"], ["pdf", "PDF (print)"], ["svg", "SVG picture"], ["wav", "Audio (.wav)"]])
  cmd("s.export." + k, label, async () => { toast("Exporting\u2026"); const r = await api("api/export_score", {score: Sc.score, type: k}); download(r.file, r.name, r.mime); });

// ---------------------------------------------------------------- audio (Web Audio)
const Audio = {
  ctx: null, voices: [],
  ensure() { if (!Audio.ctx) { Audio.ctx = new (window.AudioContext || window.webkitAudioContext)(); Audio.master = Audio.ctx.createGain(); Audio.master.gain.value = 0.35; Audio.master.connect(Audio.ctx.destination); } if (Audio.ctx.state === "suspended") Audio.ctx.resume(); return Audio.ctx; },
  /* additive piano: partials n f sqrt(1+B n^2), each with its own exponential decay */
  voice(midi, when, dur, vel = 0.6, inst = "grand") {
    const c = Audio.ensure(), f0 = 440 * 2 ** ((midi - 69) / 12), out = c.createGain(); out.connect(Audio.master);
    const B = 3e-4 * 2 ** ((midi - 60) / 19), t2 = 8 * 2 ** (-(midi - 36) / 18);
    const parts = inst === "organ" ? [[0.5, .5], [1, 1], [2, .6], [3, .3], [4, .35]] : [[1, 1], [2, .55], [3, .32], [4, .22], [5, .12], [6, .09], [7, .05]];
    const end = when + dur + (inst === "organ" ? 0.05 : 0.25);
    for (const [n, a] of parts) {
      const fk = inst === "organ" ? n * f0 : n * f0 * Math.sqrt(1 + B * n * n); if (fk > 15000) continue;
      const o = c.createOscillator(); o.frequency.value = fk; o.type = "sine";
      const g = c.createGain(); g.gain.setValueAtTime(0, when); g.gain.linearRampToValueAtTime(a * vel * 0.25, when + 0.005);
      if (inst !== "organ") g.gain.setTargetAtTime(0, when + 0.005, t2 / (1 + 0.6 * (n - 1)) * 0.3);
      g.gain.setTargetAtTime(0, when + dur, 0.06);
      o.connect(g).connect(out); o.start(when); o.stop(end + 0.3);
    }
  },
  note(midis, dur = 0.5) { const c = Audio.ensure(); midis.forEach(m => Audio.voice(m, c.currentTime + 0.01, dur)); midis.forEach(m => Piano.flash(m, dur)); },
};
const Player = {
  timers: [], on: false,
  start(fromCursor = false) {
    Player.stop(); const c = Audio.ensure(), s = Sc.score, spt = 60 / s.tempo / DIV;
    let t0 = c.currentTime + 0.15, startTick = 0;
    if (fromCursor) { const ms = Sc.part().measures; for (let k = 0; k < Sc.cursor[1]; k++) startTick += Sc.mticks(); }
    let last = 0;
    s.parts.forEach((p, pi) => { let t = 0; const hold = {};
      p.measures.forEach((m, mi) => { if (m.events.length === 0) { t += Sc.mticks(); return; }
        m.events.forEach((e, ei) => { const d = Sc.ticks(e);
          if (t >= startTick) {
            const when = t0 + (t - startTick) * spt;
            if (e.kind === "note") e.pitches.forEach(q => { const k = Sc.midi(q); if (hold[k] !== undefined) { if (!e.tie) delete hold[k]; return; }
              let dd = d; if (e.tie) { hold[k] = 1; dd = d * 2; } Audio.voice(k, when, dd * spt, 0.62, p.instrument); });
            if (pi === 0) Player.timers.push(setTimeout(() => { Sc.playing = [pi, mi, ei]; Sc.draw(); $("#play-pos").textContent = `bar ${mi + 1}`; if (e.kind === "note") e.pitches.forEach(q => Piano.flash(Sc.midi(q), d * spt)); }, (when - c.currentTime) * 1000));
          }
          t += d; }); });
      last = Math.max(last, t); });
    Player.on = true;
    Player.timers.push(setTimeout(() => Player.stop(), ((last - startTick) * spt + 0.6) * 1000));
  },
  stop() { Player.timers.forEach(clearTimeout); Player.timers = []; Player.on = false; if (Audio.ctx) { Audio.master.disconnect(); Audio.master = Audio.ctx.createGain(); Audio.master.gain.value = 0.35; Audio.master.connect(Audio.ctx.destination); } if (Sc.playing) { Sc.playing = null; Sc.draw(); } $("#play-pos").textContent = ""; },
};
cmd("play.play", "Play", () => Player.on ? Player.stop() : Player.start(false), "Space");
cmd("play.cursor", "Play from cursor bar", () => Player.start(true));
cmd("play.stop", "Stop", () => Player.stop());
cmd("play.tempo", "Tempo", async () => { const v = await ask("Tempo", [{id: "t", label: "Quarter notes per minute", type: "number", value: Sc.score.tempo}]); if (v) { Sc.score.tempo = +v.t; Sc.changed(); } });

// ---------------------------------------------------------------- piano keyboard (C2..C7)
const Piano = {
  keys: {},
  build() {
    const box = $("#keys"); const whites = []; for (let m = 36; m <= 96; m++) if (![1, 3, 6, 8, 10].includes(m % 12)) whites.push(m);
    whites.forEach(m => { const w = el("div", {class: "w"}); if (m % 12 === 0) w.append(el("span", {}, "Do" + (Math.floor(m / 12) - 1))); w.onpointerdown = () => Piano.press(m); box.append(w); Piano.keys[m] = w; });
    let wi = 0; for (let m = 36; m <= 96; m++) { if (![1, 3, 6, 8, 10].includes(m % 12)) { wi++; continue; }
      const b = el("div", {class: "b"}); b.style.left = `${(wi - 0.31) / whites.length * 100}%`; b.style.width = `${0.62 / whites.length * 100}%`;
      b.onpointerdown = () => Piano.press(m); box.append(b); Piano.keys[m] = b; }
  },
  press(m) { if (S.doc === "score" && Sc.input) Sc.insert([m]); else Audio.note([m], 0.8); },
  flash(m, dur) { const k = Piano.keys[m]; if (!k) return; k.classList.add("down"); setTimeout(() => k.classList.remove("down"), Math.max(120, dur * 1000)); },
};

// ====================================================================== FILES
async function openAny() {
  const f = await pickFile(".inganzo,.musicxml,.xml,.mxl,.mid,.midi,.abc,.docx,.txt,.md,.html,.htm,.png,.jpg,.jpeg,.gif,.bmp,.webp,.pdf,.mscz");
  if (!f) return; toast("Opening " + f.name + "\u2026");
  const r = await api("api/open", {name: f.name, data: f.data});
  if (r.kind === "score") { Sc.score = r.score; Sc.cursor = [0, 0, 0]; Sc.sel = null; showDoc("score"); Sc.changed(); }
  else if (r.kind === "text") { $("#page").innerHTML = r.html; showDoc("writer"); setDirty(); }
  else if (r.kind === "image") { showDoc("paint"); P.loadImage(r.url); }
  else if (r.kind === "project") loadProject(r.project);
  else if (r.kind === "pdf") pdfChoice(f, r);
}
async function pdfChoice(f, r) {
  const thumbs = `<div class="pdfpages">${r.pages.map(u => `<img src="${u}">`).join("")}</div>`;
  const v = await ask(`PDF: ${r.name} (${r.pages.length} pages)`, [{id: "x", type: "html", value: thumbs},
    {id: "how", label: "What should Inganzo do with it?", type: "select", value: "omr", options: [["omr", "Read the music into a score (OMR)"], ["paint", "Open the first page in Paint"], ["allpaint", "Open every page as Paint layers"]]},
    {id: "grand", label: "Staves", type: "select", value: "auto", options: [["auto", "Find out (grand staff or single)"], ["true", "Piano: two staves joined"], ["false", "One staff per system"]]}], "Continue");
  if (!v) return;
  if (v.how === "omr") { toast("Reading the music\u2026", 8000); const res = await api("api/omr", {name: f.name, data: f.data, grand: v.grand === "auto" ? "auto" : v.grand === "true"});
    Sc.score = res.score; Sc.cursor = [0, 0, 0]; showDoc("score"); Sc.changed(); toast(`Found ${res.report.staves} staves and ${res.report.notes} notes. Check the result and correct it.`, 6000); }
  else { showDoc("paint"); (v.how === "paint" ? r.pages.slice(0, 1) : r.pages).forEach(u => P.loadImage(u)); }
}
function projectData() { return {title: S.title, author: S.author, text: $("#page").innerHTML, score: Sc.score, paint: P.toProject()}; }
function loadProject(p) { S.title = p.title || "Untitled"; S.author = p.author || ""; $("#proj-title").textContent = S.title; $("#page").innerHTML = p.text || ""; if (p.score) { Sc.score = p.score; Sc.cursor = [0, 0, 0]; } if (p.paint) P.fromProject(p.paint); Sc.draw(); setDirty(false); toast("Project opened"); }
cmd("f.open", "Open\u2026", openAny, "Ctrl+O");
cmd("f.save", "Save project (.inganzo)", async () => { const r = await api("api/save_project", {project: projectData()}); download(r.file, r.name, r.mime); setDirty(false); }, "Ctrl+S");
cmd("f.saveas", "Save as\u2026", async () => { const v = await ask("Save as", [{id: "t", label: "Title", value: S.title}, {id: "a", label: "Author", value: S.author}]); if (!v) return; S.title = v.t; S.author = v.a; $("#proj-title").textContent = S.title; run("f.save"); });
cmd("f.newproj", "New project", async () => { if (S.dirty && !confirm("Discard unsaved changes?")) return; $("#page").innerHTML = ""; P.layers = []; P.cur = 0; P.addLayer("Background", true); await run("s.new"); S.title = "Untitled"; $("#proj-title").textContent = S.title; showDoc("writer"); setDirty(false); });
cmd("f.newwriter", "New Writer document", () => { $("#page").innerHTML = ""; showDoc("writer"); });
cmd("f.newpaint", "New painting", () => { P.layers = []; P.cur = 0; P.addLayer("Background", true); showDoc("paint"); });
cmd("f.newscore", "New score", () => run("s.new"));
cmd("f.importpdf", "Import PDF (music or pictures)\u2026", async () => { const f = await pickFile(".pdf"); if (!f) return; const r = await api("api/open", {name: f.name, data: f.data}); pdfChoice(f, r); });
cmd("f.print", "Print", () => { if (S.doc === "score") run("s.export.pdf"); else window.print(); }, "Ctrl+P");
for (const [k, label] of [["docx", "Word document (.docx)"], ["pdf", "PDF"], ["txt", "Plain text (.txt)"], ["md", "Markdown (.md)"], ["html", "Web page (.html)"]])
  cmd("t.export." + k, label, async () => { const r = await api("api/export_text", {html: $("#page").innerHTML, type: k, title: S.title}); download(r.file, r.name, r.mime); });
cmd("f.share", "Share as one web page (text + picture + score + sound)", async () => { toast("Making the share page\u2026", 6000); const proj = projectData(); delete proj.paint;
  const r = await api("api/share", {project: proj, merged_png: P.layers.length ? P.merged("image/jpeg") : null}); download(r.file, r.name, r.mime);
  toast("Saved. Send this .html file by WhatsApp or e-mail; it opens in any browser.", 6000); });
cmd("f.props", "Project properties", async () => { const v = await ask("Project", [{id: "t", label: "Title", value: S.title}, {id: "a", label: "Author", value: S.author}]); if (v) { S.title = v.t; S.author = v.a; $("#proj-title").textContent = S.title; setDirty(); } });

// generic edit commands follow the open document
cmd("e.undo", "Undo", () => S.doc === "paint" ? run("p.undo") : S.doc === "writer" ? W.exec("undo") : Sc.undo(), "Ctrl+Z");
cmd("e.redo", "Redo", () => S.doc === "paint" ? run("p.redo") : S.doc === "writer" ? W.exec("redo") : Sc.redo(), "Ctrl+Y");
cmd("e.selectall", "Select all", () => W.exec("selectAll"), "Ctrl+A");
Sc.history = []; Sc.future = [];
Sc.snap = () => { Sc.history.push(JSON.stringify(Sc.score)); if (Sc.history.length > 100) Sc.history.shift(); Sc.future = []; };
Sc.undo = () => { if (!Sc.history.length) return; Sc.future.push(JSON.stringify(Sc.score)); Sc.score = JSON.parse(Sc.history.pop()); Sc.draw(); };
Sc.redo = () => { if (!Sc.future.length) return; Sc.history.push(JSON.stringify(Sc.score)); Sc.score = JSON.parse(Sc.future.pop()); Sc.draw(); };
const _changed = Sc.changed; Sc.changed = () => { const now = JSON.stringify(Sc.score); if (Sc.lastSaved !== undefined && Sc.lastSaved !== now) Sc.history.push(Sc.lastSaved); Sc.lastSaved = now; _changed(); };

cmd("v.zoomin", "Zoom in", () => { S.zoom[S.doc] = Math.min(200, S.zoom[S.doc] + 10); applyZoom(); }, "Ctrl++");
cmd("v.zoomout", "Zoom out", () => { S.zoom[S.doc] = Math.max(40, S.zoom[S.doc] - 10); applyZoom(); }, "Ctrl+-");
cmd("v.zoom100", "Actual size", () => { S.zoom[S.doc] = 100; applyZoom(); });
cmd("v.full", "Full screen", () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen());
cmd("v.writer", "Writer", () => showDoc("writer"));
cmd("v.paint", "Paint", () => showDoc("paint"));
cmd("v.score", "Score", () => showDoc("score"));
cmd("v.piano", "Show or hide the piano", () => { const p = $("#piano"); p.style.display = p.style.display === "none" ? "" : "none"; });
cmd("h.keys", "Keyboard shortcuts", () => ask("Keyboard shortcuts", [{id: "x", type: "html", value: `<table style="font-size:12px;line-height:1.7">
<tr><td><b>Score</b></td><td></td></tr><tr><td>A to G</td><td>write that note (nearest octave)</td></tr><tr><td>Shift + A..G</td><td>add the note to the selected chord</td></tr>
<tr><td>7 6 5 4 3 2</td><td>whole, half, quarter, eighth, 16th, 32nd</td></tr><tr><td>. (dot) / 0</td><td>dot / rest</td></tr><tr><td>&uarr; &darr; / Ctrl+&uarr;&darr;</td><td>semitone / octave</td></tr>
<tr><td>+ - =</td><td>sharp, flat, natural</td></tr><tr><td>T / L</td><td>tie / lyric</td></tr><tr><td>&larr; &rarr; / Del</td><td>move / delete</td></tr><tr><td>Space</td><td>play or stop</td></tr>
<tr><td><b>Writer</b></td><td>Ctrl+B I U, Ctrl+L E R J, Ctrl+Z Y</td></tr><tr><td><b>Paint</b></td><td>B brush, P pencil, M marker, E eraser, F fill, [ ] size</td></tr></table>`}]));
cmd("h.about", "About Inganzo Studio", () => ask("About", [{id: "x", type: "html", value: "<p><b>Inganzo Studio 1.0</b> &ndash; write, paint and compose in one place.</p><p>Python + HTML version. By Niyonkuru Donatien, Kigali, 2026.</p><p><i>Inganzo</i>: the source of an artist's inspiration.</p>"}]));
cmd("h.museScore", "Working with MuseScore", () => ask("MuseScore", [{id: "x", type: "html", value: "<p>To send a score to MuseScore: <b>Score &gt; Export &gt; MusicXML</b>, then open the file in MuseScore.</p><p>To bring a MuseScore file here: in MuseScore choose <b>File &gt; Export &gt; MusicXML (.mxl)</b>, then <b>File &gt; Open</b> it in Inganzo.</p><p>To read a printed PDF: <b>File &gt; Import PDF</b>. For large scores, use Audiveris (free) to make MusicXML first.</p>"}]));


// ---------------------------------------------------------------- icons (24 x 24, drawn with lines)
const SV = (d, fill = false) => `<svg viewBox="0 0 24 24" fill="${fill ? "currentColor" : "none"}" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${d}</svg>`;
const NOTEHEAD = (filled) => `<ellipse cx="9" cy="17" rx="4" ry="2.8" transform="rotate(-20 9 17)" fill="${filled ? "currentColor" : "none"}"/>`;
const ICON = {
  "p.tool.pencil": SV('<path d="M4 20l1-4L16 5l3 3L8 19z"/><path d="M14 7l3 3"/>'),
  "p.tool.brush": SV('<path d="M14 4l6 6-7 7-6-6z"/><path d="M7 11c-3 0-4 3-4 6 0 1 0 2-1 3 4 0 7-1 8-5"/>'),
  "p.tool.marker": SV('<path d="M15 3l6 6-9 9H6v-6z"/><path d="M3 21h8" stroke-width="3"/>'),
  "p.tool.airbrush": SV('<circle cx="6" cy="6" r="1"/><circle cx="10" cy="4" r="1"/><circle cx="8" cy="9" r="1"/><circle cx="4" cy="11" r="1"/><path d="M12 12l8 8M10 14l4-4 3 3-4 4z"/>'),
  "p.tool.chiffon": SV('<path d="M3 15c3-3 5 3 8 0s5 3 8 0"/><path d="M3 10c3-3 5 3 8 0s5 3 8 0" opacity=".5"/>'),
  "p.tool.eraser": SV('<path d="M7 20h12"/><path d="M4 15l9-9 6 6-7 7H8z"/><path d="M9 10l6 6"/>'),
  "p.tool.fill": SV('<path d="M5 12l7-7 7 7-7 7z"/><path d="M19 15c0 2 1 3 1 4a1 1 0 01-2 0c0-1 1-2 1-4z"/>'),
  "p.tool.picker": SV('<path d="M14 4l6 6-2 2-6-6z"/><path d="M13 9l-8 8v3h3l8-8"/>'),
  "p.tool.line": SV('<path d="M4 20L20 4"/>'),
  "p.tool.rect": SV('<rect x="4" y="6" width="16" height="12" rx="1"/>'),
  "p.tool.ellipse": SV('<ellipse cx="12" cy="12" rx="8" ry="6"/>'),
  "p.tool.text": SV('<path d="M5 6V4h14v2M12 4v16M9 20h6"/>'),
  "s.dur1": SV(NOTEHEAD(false)),
  "s.dur2": SV(NOTEHEAD(false) + '<path d="M13 16V3"/>'),
  "s.dur4": SV(NOTEHEAD(true) + '<path d="M13 16V3"/>'),
  "s.dur8": SV(NOTEHEAD(true) + '<path d="M13 16V3c1 3 6 4 4 9"/>'),
  "s.dur16": SV(NOTEHEAD(true) + '<path d="M13 16V3c1 3 6 4 4 8M13 7c1 3 6 4 4 8"/>'),
  "s.dur32": SV(NOTEHEAD(true) + '<path d="M13 16V3c1 2 5 3 4 6M13 6c1 2 5 3 4 6M13 9c1 2 5 3 4 6"/>'),
  "s.dot": SV('<circle cx="12" cy="12" r="2.5" fill="currentColor"/>'),
  "s.rest": SV('<path d="M10 3l4 5-4 4 4 5c-3-1-4 1-1 4"/>'),
  "s.tie": SV('<path d="M4 14c4 5 12 5 16 0"/>'),
  "play.play": SV('<path d="M7 4l13 8-13 8z" fill="currentColor"/>'),
  "play.stop": SV('<rect x="6" y="6" width="12" height="12" fill="currentColor"/>'),
  "play.cursor": SV('<path d="M5 4l10 8-10 8z" fill="currentColor"/><path d="M18 4v16"/>'),
  "f.save": SV('<path d="M5 3h11l3 3v15H5z"/><path d="M8 3v6h8V3M8 21v-7h8v7"/>'),
  "f.open": SV('<path d="M3 7h6l2 2h10v10H3z"/>'),
  "f.share": SV('<circle cx="18" cy="5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="19" r="2.5"/><path d="M8.2 11l7.6-4.5M8.2 13l7.6 4.5"/>'),
  "w.paste": SV('<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V2h6v2M9 10h6M9 14h6"/>'),
  "w.find": SV('<circle cx="10" cy="10" r="6"/><path d="M15 15l5 5"/>'),
};

// ====================================================================== MENUS & RIBBON
const MENUS = [
  ["File", ["f.newproj", "f.newwriter", "f.newpaint", "f.newscore", "-", "f.open", "f.importpdf", "-", "f.save", "f.saveas", "f.props", "-", "#Export text", "t.export.docx", "t.export.pdf", "t.export.txt", "t.export.md", "t.export.html", "#Export picture", "p.png", "p.jpg", "#Export score", "s.export.musicxml", "s.export.mxl", "s.export.midi", "s.export.abc", "s.export.pdf", "s.export.wav", "-", "f.share", "f.print"]],
  ["Edit", ["e.undo", "e.redo", "-", "w.cut", "w.copy", "w.paste", "e.selectall", "-", "w.find"]],
  ["View", ["v.writer", "v.paint", "v.score", "-", "v.zoomin", "v.zoomout", "v.zoom100", "v.full", "v.piano"]],
  ["Insert", ["w.image", "w.paintimg", "w.scoreimg", "w.table", "w.hr", "w.chord", "w.symbol", "w.date"]],
  ["Format", ["w.bold", "w.italic", "w.underline", "w.strike", "w.sup", "w.sub", "-", "w.h1", "w.h2", "w.h3", "w.p", "w.quote", "-", "w.left", "w.center", "w.right", "w.justify", "-", "w.ul", "w.ol", "w.indent", "w.outdent", "-", "w.upper", "w.lower", "w.clear"]],
  ["Draw", ["p.tool.pencil", "p.tool.brush", "p.tool.marker", "p.tool.airbrush", "p.tool.chiffon", "p.tool.eraser", "p.tool.fill", "p.tool.picker", "p.tool.line", "p.tool.rect", "p.tool.ellipse", "p.tool.text", "-", "p.fill", "p.size", "p.flipH", "p.flipV", "p.rot180", "p.clear", "p.import", "-", "layer.add", "layer.delete", "layer.merge"]],
  ["Music", ["s.new", "s.demo", "s.props", "-", "s.input", "s.dur1", "s.dur2", "s.dur4", "s.dur8", "s.dur16", "s.dot", "s.rest", "s.tie", "-", "s.sharp", "s.flat", "s.natural", "s.up", "s.down", "s.octup", "s.octdown", "s.delete", "-", "s.addbar", "s.delbar", "s.fillrests", "s.addpart", "s.partprops", "s.delpart", "-", "s.lyric", "s.lyricsFromWriter", "s.transposeAll"]],
  ["Play", ["play.play", "play.cursor", "play.stop", "play.tempo"]],
  ["Tools", ["w.count", "w.speak", "w.stopspeak", "h.museScore"]],
  ["Help", ["h.keys", "h.museScore", "h.about"]],
];
function buildMenus() {
  const bar = $("#menubar"); bar.innerHTML = "";
  for (const [name, items] of MENUS) {
    const m = el("div", {class: "menu"}); const b = el("button", {}, name); const dd = el("div", {class: "dropdown"});
    for (const id of items) {
      if (id === "-") { dd.append(el("hr")); continue; }
      if (id[0] === "#") { dd.append(el("div", {class: "sub"}, id.slice(1))); continue; }
      const c = CMD[id]; if (!c) continue; const it = el("button", {}, `<span>${c.label}</span>${c.key ? `<kbd>${c.key}</kbd>` : ""}`); it.onclick = () => { closeMenus(); run(id); }; dd.append(it);
    }
    b.onclick = e => { e.stopPropagation(); const was = m.classList.contains("open"); closeMenus(); if (!was) m.classList.add("open"); };
    b.onmouseenter = () => { if (document.querySelector(".menu.open") && !m.classList.contains("open")) { closeMenus(); m.classList.add("open"); } };
    m.append(b, dd); bar.append(m);
  }
}
function closeMenus() { document.querySelectorAll(".menu.open").forEach(m => m.classList.remove("open")); }
document.addEventListener("click", closeMenus);

const FONTS = ["Georgia", "Times New Roman", "Arial", "Segoe UI", "Verdana", "Courier New", "Comic Sans MS", "Garamond"];
const PALETTE = ["#1d1a17", "#5f6470", "#ffffff", "#c4153a", "#e63946", "#d9620b", "#f77f00", "#f5b800", "#fcbf49", "#14804a", "#2a9d8f", "#95d5b2", "#2338c9", "#3a86ff", "#8ecae6", "#6a4c93", "#b5838d", "#7f5539", "#ddb892", "#000000"];
const RIBBON = {
  writer: {Home: [["Clipboard", ["w.paste:big:\u2398", "w.cut", "w.copy"]], ["Font", ["@font", "@fsize", "w.bold:B", "w.italic:I", "w.underline:U", "w.strike:S", "w.sup:x\u00B2", "w.sub:x\u2082", "@fcolor", "@hcolor", "w.clear:\u2717"]],
      ["Paragraph", ["w.left:\u2261", "w.center:\u2263", "w.right:\u2262", "w.justify:\u2630", "w.ul:\u2022", "w.ol:1.", "w.outdent:\u21E4", "w.indent:\u21E5"]], ["Styles", ["w.h1:Title", "w.h2:Heading", "w.h3:Sub", "w.p:Normal", "w.quote:Verse"]], ["Editing", ["w.find:big:\u2315", "w.count:big:#"]]],
    Insert: [["Pictures", ["w.image:big:\u25A3", "w.paintimg:big:\u270E", "w.scoreimg:big:\u266B"]], ["Elements", ["w.table:big:\u25A6", "w.hr:big:\u2015", "w.chord:big:C G", "w.symbol:big:\u266A", "w.date:big:\u23F2"]]],
    Review: [["Proofing", ["w.count:big:#", "w.find:big:\u2315"]], ["Read aloud", ["w.speak:big:\u25B6", "w.stopspeak:big:\u25A0"]], ["Case", ["w.upper:AA", "w.lower:aa"]]],
    File: [["Save", ["f.save:big:\uD83D\uDCBE", "f.open:big:\uD83D\uDCC2"]], ["Export", ["t.export.docx:big:DOCX", "t.export.pdf:big:PDF", "t.export.txt:big:TXT", "t.export.md:big:MD"]], ["Share", ["f.share:big:\u21AA"]]]},
  paint: {Home: [["Tools", TOOLS.map(([t, ico]) => `p.tool.${t}:${ico}`)], ["Size", ["@psize"]], ["Opacity", ["@popacity"]], ["Colours", ["@pcolor", "@swatches"]], ["Shapes", ["p.fill:Filled"]], ["History", ["p.undo:\u21B6", "p.redo:\u21B7"]]],
    Layers: [["Layers", ["layer.add:big:+", "layer.delete:big:\u2212", "layer.up:big:\u2191", "layer.down:big:\u2193", "layer.merge:big:\u2913"]]],
    Image: [["Canvas", ["p.size:big:\u2922", "p.clear:big:\u2716"]], ["Transform", ["p.flipH:big:\u21C6", "p.flipV:big:\u21C5", "p.rot180:big:\u21BB"]], ["Pictures", ["p.import:big:\u25A3"]]],
    File: [["Save", ["f.save:big:\uD83D\uDCBE", "p.png:big:PNG", "p.jpg:big:JPG"]], ["Share", ["f.share:big:\u21AA"]]]},
  score: {Home: [["Input", ["s.input:big:N"]], ["Duration", DUR.map(([t, name]) => `s.dur${t}:${{1: "\uD834\uDD5D", 2: "\uD834\uDD5E", 4: "\u2669", 8: "\u266A", 16: "\u266C", 32: "32"}[t]}`).concat(["s.dot:\u2022", "s.rest:\uD834\uDD3D", "s.tie:\u2040"])],
      ["Pitch", ["s.sharp:\u266F", "s.flat:\u266D", "s.natural:\u266E", "s.up:\u2191", "s.down:\u2193", "s.octup:8va", "s.octdown:8vb", "s.delete:\u232B"]], ["Measures", ["s.addbar:+bar", "s.delbar:\u2212bar", "s.fillrests:rests"]], ["History", ["e.undo:\u21B6", "e.redo:\u21B7"]]],
    Score: [["Score", ["s.props:big:\u2699", "s.demo:big:\u2605", "s.new:big:+"]], ["Parts", ["s.addpart:big:+staff", "s.partprops:big:staff", "s.delpart:big:\u2212staff"]], ["Change", ["s.transposeAll:big:\u21C5"]]],
    Lyrics: [["Words", ["s.lyric:big:L", "s.lyricsFromWriter:big:\u270D"]]],
    Play: [["Playback", ["play.play:big:\u25B6", "play.cursor:big:\u23ED", "play.stop:big:\u25A0", "play.tempo:big:\u2669="]]],
    File: [["Open", ["f.open:big:\uD83D\uDCC2", "f.importpdf:big:PDF\u2192\u266B"]], ["Export", ["s.export.musicxml:big:XML", "s.export.mxl:big:MXL", "s.export.midi:big:MIDI", "s.export.pdf:big:PDF", "s.export.wav:big:WAV", "s.export.abc:big:ABC"]], ["Share", ["f.share:big:\u21AA"]]]},
};
let ribbonTab = {writer: "Home", paint: "Home", score: "Home"};
function buildRibbon() {
  const tabs = $("#ribbon-tabs"); tabs.innerHTML = ""; const R = RIBBON[S.doc];
  for (const t of Object.keys(R)) { const b = el("button", {class: t === ribbonTab[S.doc] ? "on" : ""}, t); b.onclick = () => { ribbonTab[S.doc] = t; buildRibbon(); }; tabs.append(b); }
  const rib = $("#ribbon"); rib.innerHTML = "";
  for (const [gname, items] of R[ribbonTab[S.doc]]) {
    const g = el("div", {class: "group"}), box = el("div", {class: "items"});
    for (const it of items) box.append(widget(it));
    g.append(box, el("div", {class: "gname"}, gname)); rib.append(g);
  }
  if (S.doc === "paint") P.setTool(P.tool);
  if (S.doc === "score") Sc.status();
}
function widget(spec) {
  if (spec === "@font") { const s = el("select", {class: "rsel", title: "Font"}); FONTS.forEach(f => s.append(el("option", {value: f}, f))); s.onchange = () => W.exec("fontName", s.value); return s; }
  if (spec === "@fsize") { const s = el("select", {class: "rsel", title: "Size"}); [[1, "8"], [2, "10"], [3, "12"], [4, "14"], [5, "18"], [6, "24"], [7, "36"]].forEach(([v, t]) => s.append(el("option", {value: v}, t))); s.value = 3; s.onchange = () => W.exec("fontSize", s.value); return s; }
  if (spec === "@fcolor") { const c = el("input", {type: "color", title: "Text colour", value: "#c4153a"}); c.oninput = () => W.exec("foreColor", c.value); return c; }
  if (spec === "@hcolor") { const c = el("input", {type: "color", title: "Highlight", value: "#fcbf49"}); c.oninput = () => W.exec("hiliteColor", c.value); return c; }
  if (spec === "@psize") { const r = el("input", {type: "range", min: 1, max: 80, value: P.size, title: "Brush size"}); r.oninput = () => { P.size = +r.value; P.setTool(P.tool); }; return r; }
  if (spec === "@popacity") { const r = el("input", {type: "range", min: 5, max: 100, value: P.opacity, title: "Opacity"}); r.oninput = () => P.opacity = +r.value; return r; }
  if (spec === "@pcolor") { const c = el("input", {type: "color", id: "p-color", value: P.color, title: "Colour"}); c.oninput = () => P.color = c.value; return c; }
  if (spec === "@swatches") { const d = el("div", {class: "swatches"}); PALETTE.forEach(col => { const i = el("i"); i.style.background = col; i.title = col; i.onclick = () => P.setColor(col); d.append(i); }); return d; }
  const [id, a, b] = spec.split(":"); const c = CMD[id]; const big = a === "big"; const label = big ? b : a;
  const btn = el("button", {class: "rb" + (big ? " big" : ""), title: c ? c.label + (c.key ? ` (${c.key})` : "") : id});
  if (id.startsWith("p.tool.")) btn.dataset.tool = id.slice(7);
  if (id.startsWith("s.dur")) btn.dataset.dur = id.slice(5);
  const ico = ICON[id];
  btn.innerHTML = big ? `<span class="ico">${ico || label || ""}</span>${c ? c.label.split(" (")[0] : id}` : (ico || label || (c ? c.label : id));
  btn.onclick = () => run(id);
  return btn;
}
function showDoc(doc) {
  S.doc = doc; document.querySelectorAll(".view").forEach(v => v.classList.toggle("on", v.id === doc + "-view"));
  document.querySelectorAll(".doctab").forEach(t => t.classList.toggle("on", t.dataset.doc === doc));
  document.documentElement.style.setProperty("--accent", {writer: "var(--blue)", paint: "var(--orange)", score: "var(--red)"}[doc]);
  $("#st-doc").textContent = {writer: "Writer", paint: "Paint", score: "Score"}[doc];
  buildRibbon(); applyZoom(); if (doc === "writer") W.count(); if (doc === "score") Sc.draw();
}
function applyZoom() {
  const z = S.zoom[S.doc]; $("#zoom").value = z; $("#zoom-val").textContent = z + "%";
  if (S.doc === "writer") $("#page").style.transform = `scale(${z / 100})`;
  if (S.doc === "paint") { const w = $("#canvas-wrap"); w.style.width = P.W * z / 100 + "px"; w.style.height = P.H * z / 100 + "px"; [P.display, P.overlay].forEach(c => { c.style.width = P.W * z / 100 + "px"; c.style.height = P.H * z / 100 + "px"; }); }
  if (S.doc === "score") $("#score-paper").style.zoom = z / 100;
}

// ====================================================================== keyboard
document.addEventListener("keydown", e => {
  const inDialog = $("#dlg").open; if (inDialog) return;
  const ctrl = e.ctrlKey || e.metaKey, k = e.key;
  if (ctrl && k.toLowerCase() === "s") { e.preventDefault(); return run("f.save"); }
  if (ctrl && k.toLowerCase() === "o") { e.preventDefault(); return run("f.open"); }
  if (ctrl && k.toLowerCase() === "p") { e.preventDefault(); return run("f.print"); }
  if (S.doc === "writer") { if (ctrl && "lerj".includes(k.toLowerCase())) { e.preventDefault(); run({l: "w.left", e: "w.center", r: "w.right", j: "w.justify"}[k.toLowerCase()]); } return; }
  if (S.doc === "paint") {
    if (ctrl && k.toLowerCase() === "z") { e.preventDefault(); return run("p.undo"); }
    if (ctrl && k.toLowerCase() === "y") { e.preventDefault(); return run("p.redo"); }
    const map = {b: "brush", p: "pencil", m: "marker", e: "eraser", f: "fill", i: "picker", a: "airbrush", s: "chiffon", l: "line", r: "rect", o: "ellipse", t: "text"};
    if (!ctrl && map[k.toLowerCase()]) P.setTool(map[k.toLowerCase()]);
    if (k === "[") { P.size = Math.max(1, P.size - 2); buildRibbon(); } if (k === "]") { P.size = Math.min(80, P.size + 2); buildRibbon(); }
    return;
  }
  if (S.doc === "score") {
    if (ctrl && k.toLowerCase() === "z") { e.preventDefault(); return Sc.undo(); }
    if (ctrl && k.toLowerCase() === "y") { e.preventDefault(); return Sc.redo(); }
    if (k === " ") { e.preventDefault(); return run("play.play"); }
    if (/^[a-gA-G]$/.test(k) && !ctrl) { e.preventDefault(); return Sc.letter(k.toUpperCase(), e.shiftKey); }
    const durKey = {"7": 1, "6": 2, "5": 4, "4": 8, "3": 16, "2": 32}[k]; if (durKey) return run("s.dur" + durKey);
    if (k === "ArrowUp") { e.preventDefault(); return Sc.transpose(ctrl ? 12 : 1); }
    if (k === "ArrowDown") { e.preventDefault(); return Sc.transpose(ctrl ? -12 : -1); }
    if (k === "ArrowLeft") { e.preventDefault(); return Sc.move(-1); }
    if (k === "ArrowRight") { e.preventDefault(); return Sc.move(1); }
    if (k === "Delete" || k === "Backspace") { e.preventDefault(); return Sc.del(); }
    const m = {".": "s.dot", "0": "s.rest", "+": "s.sharp", "-": "s.flat", "=": "s.natural", t: "s.tie", l: "s.lyric", n: "s.input"}[k.toLowerCase()]; if (m) { e.preventDefault(); run(m); }
  }
});

// ====================================================================== start
async function start() {
  buildMenus(); P.init(); Piano.build();
  document.querySelectorAll(".doctab").forEach(t => t.onclick = () => showDoc(t.dataset.doc));
  document.querySelectorAll("#layer-buttons [data-cmd]").forEach(b => b.onclick = () => run(b.dataset.cmd));
  $("#share-btn").onclick = () => run("f.share");
  $("#score-paper").addEventListener("click", Sc.click);
  $("#page").addEventListener("input", () => { setDirty(); W.count(); });
  $("#zoom").oninput = () => { S.zoom[S.doc] = +$("#zoom").value; applyZoom(); };
  let saved = null; try { saved = JSON.parse(localStorage.getItem("inganzo.autosave") || "null"); } catch (e) {}
  if (saved && saved.score) { S.title = saved.title || "Untitled"; S.author = saved.author || ""; $("#page").innerHTML = saved.text || ""; Sc.score = saved.score; }
  else { Sc.score = (await api("api/demo")).score; S.title = Sc.score.title; S.author = Sc.score.composer;
    $("#page").innerHTML = "<h1>Inganzo</h1><p><i>Inganzo yanjye, ndirimba mu manota yanjye.</i></p><p>Write your poem here, then use <b>Score &gt; Lyrics &gt; Lyrics from Writer</b> to put the words under the notes.</p>"; }
  $("#proj-title").textContent = S.title;
  const asked = new URLSearchParams(location.search);
  showDoc(asked.get("doc") || "writer");
  if (asked.get("file")) await guard(async () => {                          // a score or text made in the chat
    const f = await fetch("/api/files/" + encodeURIComponent(asked.get("file"))); if (!f.ok) throw new Error("this file no longer exists");
    const bytes = new Uint8Array(await f.arrayBuffer()); let bin = ""; for (const b of bytes) bin += String.fromCharCode(b);
    const r = await api("api/open", {name: asked.get("name") || "music.musicxml", data: btoa(bin)});
    if (r.kind === "score") { Sc.score = r.score; Sc.cursor = [0, 0, 0]; Sc.sel = null; S.title = r.score.title; $("#proj-title").textContent = S.title; showDoc("score"); Sc.changed(); }
    else if (r.kind === "text") { $("#page").innerHTML = r.html; showDoc("writer"); }
    else if (r.kind === "project") loadProject(r.project);
  });
  window.Inganzo = {S, W, P, Sc, Audio, Player, run, showDoc};   // for testing in the console
}
start();
}
