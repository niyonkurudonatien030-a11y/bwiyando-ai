/* PowerPoint, PDF and plain text. */
"use strict";
function openSlides(j) {
  clear();
  const edits = new Map(), cq = (z) => (z / j.points * 100).toFixed(3) + "cqw";
  /** A text box. Its paragraphs are <div>s; only a changed box goes to the server. */
  function words(node, ps, key, label) {
    const lock = ps.some((p) => p.lock); node.replaceChildren(...ps.map((p) => el("div", { style: `font-size:${cq(p.z)};color:${p.c ? "#" + p.c : "inherit"};font-weight:${p.b ? 700 : 400};font-style:${p.i ? "italic" : "normal"};text-align:${p.a || "left"}` }, ...(p.r.length ? p.r.map((r) => el("span", { textContent: r.t, style: `font-weight:${r.b ? 700 : 400};font-style:${r.i ? "italic" : "normal"}${r.c ? ";color:#" + r.c : ""}` })) : [p.t]))));
    if (lock) { node.title = "This text has special parts and cannot be changed here."; return node; }
    node.contentEditable = "plaintext-only"; if (node.contentEditable !== "plaintext-only") node.contentEditable = "true"; node.setAttribute("role", "textbox"); node.setAttribute("aria-label", label);
    const lines = () => { const out = [""]; (function go(n) { for (const x of n.childNodes) { if (x.nodeType === 3) x.data.split("\n").forEach((t, i) => { if (i) out.push(""); out[out.length - 1] += t; }); else if (x.tagName === "BR") { if (x.nextSibling) out.push(""); } else if (x.tagName === "SPAN" || x.tagName === "FONT" || x.tagName === "B" || x.tagName === "I") go(x); else { if (x.previousSibling) out.push(""); go(x); } } })(node); return out; };
    const was = lines().join("\n");
    node.addEventListener("paste", (e) => { e.preventDefault(); document.execCommand("insertText", false, e.clipboardData.getData("text/plain").replace(/\r/g, "")); });
    node.addEventListener("input", () => { if (!node.firstElementChild && ps.length) { const t = node.textContent; node.replaceChildren(el("div", { textContent: t, style: `font-size:${cq(ps[0].z)};color:${ps[0].c ? "#" + ps[0].c : "inherit"};font-weight:${ps[0].b ? 700 : 400};text-align:${ps[0].a || "left"}` })); const s = getSelection(); s.selectAllChildren(node.firstChild); s.collapseToEnd(); } const l = lines(), id = JSON.stringify(key); if (l.join("\n") === was) edits.delete(id); else edits.set(id, { ...key, lines: l }); touch(); });
    return node;
  }
  j.slides.forEach((s, n) => {
    const box = el("section", { className: "slide", style: `aspect-ratio:${j.ratio};background:${s.bg ? "#" + s.bg : "#fff"}`, "aria-label": "Slide " + (n + 1) });
    for (const h of s.shapes) {
      const st = `left:${h.x}%;top:${h.y}%;width:${h.w}%;` + (h.kind === "table" ? "" : `min-height:${h.h}%;`), key = { slide: n, id: h.id };
      if (h.kind === "text") box.append(words(el("div", { className: "box", style: st + (h.f ? `background:#${h.f}` : "") }), h.p, key, "Text on slide " + (n + 1)));
      else if (h.kind === "table") box.append(el("table", { style: st }, el("tbody", {}, ...h.rows.map((r, y) => el("tr", {}, ...r.map((c, x) => words(el("td", { style: c.f ? `background:#${c.f}` : "" }), c.p, { ...key, row: y, col: x }, `Cell ${y + 1}, ${x + 1}`)))))));
      else if (h.kind === "picture") box.append(el("img", { src: h.src, alt: "", style: st + `height:${h.h}%` }));
      else box.append(el("div", { className: "other", style: st, textContent: h.name }));
    }
    const t = el("textarea", { rows: Math.min(6, Math.max(1, s.notes.split("\n").length)), value: s.notes }); t.oninput = () => { edits.set("n" + n, { slide: n, notes: t.value }); touch(); };
    page.append(box, el("div", { className: "notes" }, el("label", {}, `Slide ${n + 1} of ${j.slides.length}. Notes for the speaker`, t)));
  });
  return { title: "Slides", kinds: ["pptx"], hint: "This screen is a simple view. Colours, pictures and animations stay in the file.", data: () => ({ kind: "slides", edits: [...edits.values()] }) };
}

function openText(j) {
  clear(); const t = el("textarea", { className: "raw", value: j.text, spellcheck: false, "aria-label": "Text", oninput: touch }); page.append(t);
  t.onkeydown = (e) => { if (e.key === "Tab" && !e.shiftKey && !e.ctrlKey) { e.preventDefault(); document.execCommand("insertText", false, "\t"); } };
  return { title: "New text", kinds: [j.ext], blob: async () => new Blob([t.value], { type: "text/plain" }), data: () => ({}) };
}

/* ---------- PDF: the pages are drawn on this device by pdf.js of Mozilla ---------- */
let lib = null;
async function openPdf(src) {
  const bytes = src.id ? await (await call("/api/files/" + encodeURIComponent(src.id))).arrayBuffer() : await src.arrayBuffer(), file = new Blob([bytes], { type: "application/pdf" });
  try { lib ??= await import("./pdf/pdf.js"); } catch { throw new Error("The PDF reader could not start. Update your browser, or download the file."); }
  lib.GlobalWorkerOptions.workerSrc = new URL("pdf/worker.js", location.href).href;
  let doc; const task = lib.getDocument({ data: new Uint8Array(bytes), standardFontDataUrl: new URL("pdf/fonts/", location.href).href, isEvalSupported: false, enableXfa: false, useWasm: false });
  task.onPassword = (again) => { const p = prompt("This PDF is locked. Password:"); if (p) again(p); else task.destroy(); };
  try { doc = await task.promise; } catch { throw new Error("This PDF could not be opened. It may be damaged or locked."); }
  clear();
  const box = el("div", { id: "pages" }), first = (await doc.getPage(1)).getViewport({ scale: 1 }), list = []; let zoom = 1, turn = 0;
  const fit = () => Math.min(1.9, (page.clientWidth - 18) / first.width);
  for (let n = 1; n <= doc.numPages; n++) { const d = el("div", { className: "pdf", "aria-label": "Page " + n }); d.size = [first.width, first.height]; list.push(d); box.append(d); }
  page.append(box);
  const lay = () => { const k = fit() * zoom; for (const d of list) { d.style.width = d.size[0] * k + "px"; d.style.height = d.size[1] * k + "px"; } };
  /** Only the pages near the screen are drawn, and far pages are emptied, so a long book fits in a phone. */
  async function draw() {
    const mine = ++turn, h = page.clientHeight, y = page.scrollTop, k = fit() * zoom, near = list.map((d, i) => [i, d.offsetTop + d.offsetHeight < y - h ? 1 : d.offsetTop > y + 2 * h ? 1 : 0]);
    const now = list.findIndex((d) => d.offsetTop + d.offsetHeight > y + h / 3); place.textContent = `${now < 0 ? list.length : now + 1} of ${list.length}`;
    for (const [i, far] of near) {
      const d = list[i]; if (far) { if (d.firstChild) { d.replaceChildren(); d.at = 0; } continue; } if (d.at === k) continue;
      const pg = await doc.getPage(i + 1); if (mine !== turn) return; const v0 = pg.getViewport({ scale: 1 }); if (Math.abs(v0.width - d.size[0]) > 1 || Math.abs(v0.height - d.size[1]) > 1) { d.size = [v0.width, v0.height]; lay(); }
      const v = pg.getViewport({ scale: k * Math.min(devicePixelRatio || 1, 2, 2600 / Math.max(v0.width * k, v0.height * k)) }), c = el("canvas", { width: Math.round(v.width), height: Math.round(v.height) });
      try { await pg.render({ canvasContext: c.getContext("2d"), canvas: c, viewport: v }).promise; } catch { continue; } if (mine !== turn && zoom && d.at === k) return; d.replaceChildren(c); d.at = k;
    }
  }
  const place = el("span", { className: "soft", style: "padding:0 10px" }), go = (n) => { const i = Math.max(1, Math.min(list.length, n)) - 1; page.scrollTop = list[i].offsetTop - 10; }, scale = (z) => { const at = page.scrollTop / Math.max(1, page.scrollHeight); zoom = Math.max(.4, Math.min(5, z)); lay(); page.scrollTop = at * page.scrollHeight; draw(); };
  bar.append(btn("−", "Smaller", () => scale(zoom / 1.25)), btn("Fit", "Fit the width", () => scale(1)), btn("+", "Larger", () => scale(zoom * 1.25)), sep(), place, btn("Go to page", "Go to a page", () => { const n = parseInt(prompt("Page number")); if (n) go(n); }), sep(), btn("Edit the text", "Copy the words into a new document", guard(async () => {
    const j = await wait("Reading the words", async () => { const [d, q] = pack(src); return (await call("api/open?" + q, { method: "POST", body: d })).json(); }); const name = src.name.replace(/\.pdf$/i, ""); show(null, "docx", openDoc(j)); $("name").value = name; page.prepend(el("p", { className: "note", textContent: "These are the words of the PDF. Its pictures and its exact layout are not copied." })); })));
  let t; page.onscroll = () => { clearTimeout(t); t = setTimeout(draw, 60); }; new ResizeObserver(() => { if (F.ed === me) { lay(); clearTimeout(t); t = setTimeout(draw, 120); } }).observe(page);
  lay(); setTimeout(draw); const me = { title: "PDF", kinds: ["pdf"], blob: async () => file, data: () => ({}), hint: "To change the words, use “Edit the text”." }; return me;
}
