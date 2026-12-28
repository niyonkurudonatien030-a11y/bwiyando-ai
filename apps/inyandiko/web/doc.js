/* Word and Markdown. Every paragraph is one block in the page. A block from the file has data-k, its number there; blocks that
   were not changed go back by number only, so nothing in them can get lost. */
"use strict";
function openDoc(j) {
  clear();
  const paper = el("div", { className: "paper", contentEditable: "true", spellcheck: true, "aria-label": "Document", role: "textbox", "aria-multiline": "true" });
  paper.innerHTML = j.html;
  if (paper.querySelector(".keep,td[contenteditable=false]")) page.append(el("p", { className: "note", textContent: "Grey parts, such as fields and drawings, cannot be changed here. They stay in the file as they are." }));
  page.append(paper);
  try { document.execCommand("defaultParagraphSeparator", false, "p"); document.execCommand("styleWithCSS", false, true); } catch { /* old browser */ }
  const blocks = () => [...paper.children];
  const sign = (b) => [b.tagName, b.dataset.list || "", b.dataset.list ? b.dataset.depth || 0 : "", b.style.textAlign, b.innerHTML].join("|");
  const num = (v) => v === undefined ? undefined : +v;

  /** Numbers and bullets in front of list lines. */
  function count() {
    let c = {};
    for (const b of paper.children) {
      const kind = b.dataset.list; if (!kind) { c = {}; continue; }
      const d = +(b.dataset.depth || 0); for (const x in c) if (x > d) delete c[x];
      if (kind === "ol") c[d] = c[d] === undefined ? +(b.dataset.start || 1) : c[d] + 1; else delete c[d];
      const n = kind === "ol" ? c[d] + "." : ["•", "◦", "▪", "•"][d]; if (b.dataset.n !== n) b.dataset.n = n;
    }
  }
  /** The browser sometimes leaves loose text or a <div>. Make each of them a paragraph. */
  function tidy() {
    for (const n of [...paper.childNodes]) {
      if (n.nodeType === 3 && !n.data.trim()) { n.remove(); continue; }
      if (n.nodeType === 3 || !/^(P|H[1-6]|BLOCKQUOTE|TABLE|DIV)$/.test(n.tagName)) { const p = el("p"); n.replaceWith(p); p.append(n); }
      else if (n.tagName === "DIV" && !n.classList.contains("keep")) { const p = el("p"); p.append(...n.childNodes); n.replaceWith(p); }
    }
    if (!paper.firstElementChild) paper.append(el("p", {}, el("br")));
    count();
  }
  tidy();
  const was = new Map(), cells = new Map();
  for (const b of blocks()) if (b.dataset.k) { was.set(b.dataset.k, sign(b)); if (b.tagName === "TABLE") for (const r of b.rows) for (const c of r.cells) cells.set([b.dataset.k, r.dataset.r, c.dataset.c].join(), c.innerHTML); }

  /* undo: whole pages, because the browser's own undo forgets lists and tables */
  let past = [paper.innerHTML], at = 0, timer;
  const keep = () => { clearTimeout(timer); const h = paper.innerHTML; if (h === past[at]) return; past.length = at + 1; past.push(h); at++; const most = h.length > 2e6 ? 6 : 80; while (past.length > most) { past.shift(); at--; } };
  const changed = (now) => { tidy(); touch(); clearTimeout(timer); now ? keep() : timer = setTimeout(keep, 400); state(); };
  const go = (n) => { keep(); if (at + n < 0 || at + n >= past.length) return; at += n; paper.innerHTML = past[at]; count(); touch(); state(); };

  const sel = () => getSelection();
  const top = (n) => { while (n && n.parentNode !== paper) n = n.parentNode; return n && n.nodeType === 1 ? n : null; };
  const chosen = () => { const s = sel(); if (!s.rangeCount || !paper.contains(s.anchorNode)) return []; const r = s.getRangeAt(0); return blocks().filter((b) => r.intersectsNode(b) && !b.classList.contains("keep")); };
  const cmd = (c, v) => { paper.focus(); document.execCommand(c, false, v); changed(true); };
  function swap(b, tag) {
    if (b.tagName === tag.toUpperCase() || b.tagName === "TABLE") return b;
    const n = el(tag); for (const a of b.attributes) n.setAttribute(a.name, a.value); n.append(...b.childNodes); b.replaceWith(n); return n;
  }
  /** Change the chosen paragraphs and keep the same text selected. */
  function each(f) {
    const s = sel(), list = chosen(); if (!list.length) return toast("Tap in the text first.");
    const [a, ao, b, bo] = [s.anchorNode, s.anchorOffset, s.focusNode, s.focusOffset]; const made = list.map(f);
    try { a.isConnected && b.isConnected ? s.setBaseAndExtent(a, ao, b, bo) : s.collapse(made[0], 0); } catch { /* the place is gone */ }
    changed(true);
  }
  const unlist = (b) => { delete b.dataset.list; delete b.dataset.depth; delete b.dataset.start; delete b.dataset.n; };
  const setKind = (v) => each((b) => { if (b.tagName === "TABLE") return b; if (v !== "p") unlist(b); return swap(b, v); });
  const setList = (k) => { const all = chosen().every((b) => b.dataset.list === k); each((b) => { if (b.tagName === "TABLE") return b; if (all) { unlist(b); return b; } b = swap(b, "p"); b.dataset.list = k; b.dataset.depth ??= 0; delete b.dataset.start; return b; }); };
  const indent = (n) => each((b) => { if (b.dataset.list) b.dataset.depth = Math.max(0, Math.min(3, +(b.dataset.depth || 0) + n)); return b; });
  const align = (a) => { const s = sel(), c = s.anchorNode && (s.anchorNode.nodeType === 1 ? s.anchorNode : s.anchorNode.parentElement), td = c && paper.contains(c) && c.closest("td");
    if (td) { for (const p of td.children) p.style.textAlign = a; return changed(true); } each((b) => { if (b.tagName !== "TABLE") b.style.textAlign = a; return b; }); };

  /* tables */
  const cellAt = () => { const n = sel().anchorNode, c = n && (n.nodeType === 1 ? n : n.parentElement)?.closest("td"); return c && paper.contains(c) ? c : null; };
  const blank = (from) => { const c = el("td", {}, el("p", {}, el("br"))); if (from && from.dataset.c) c.dataset.c = from.dataset.c; return c; };
  function addTable() {
    const t = el("table", {}, el("tbody", {}, ...[0, 1, 2].map(() => el("tr", {}, blank(), blank(), blank())))), b = top(sel().anchorNode) || paper.lastElementChild;
    b.after(t); if (!t.nextElementSibling) t.after(el("p", {}, el("br"))); sel().collapse(t.rows[0].cells[0].firstChild, 0); changed(true);
  }
  function tableDo(what) {
    const c = cellAt(); if (!c) return toast("Tap in a cell of a table first.");
    const r = c.parentNode, t = r.closest("table"), i = c.cellIndex;
    if (what === "row") { const n = el("tr", {}, ...[...r.cells].map((x) => { const y = blank(x); y.colSpan = x.colSpan; y.style.cssText = x.style.cssText; return y; })); if (r.dataset.r) n.dataset.r = r.dataset.r; r.after(n); }
    else if (what === "-row") { if (t.rows.length > 1) r.remove(); else t.remove(); }
    else if ([...t.querySelectorAll("td")].some((x) => x.colSpan > 1)) return toast("This table has joined cells, so its columns cannot be changed here.");
    else if (what === "col") for (const x of t.rows) x.cells[Math.min(i, x.cells.length - 1)].after(blank(x.cells[i])); else if (t.rows[0].cells.length > 1) for (const x of t.rows) x.cells[i]?.remove(); else t.remove();
    changed(true);
  }

  /* pictures */
  async function addPicture(file) {
    if (!/^image\/(png|jpeg|gif|webp)$/.test(file.type)) return toast("Use a PNG or JPEG picture.");
    const b = await createImageBitmap(file, { imageOrientation: "from-image" }), k = Math.min(1, 1600 / Math.max(b.width, b.height)), c = el("canvas", { width: b.width * k, height: b.height * k }), g = c.getContext("2d"), png = file.type !== "image/jpeg";
    g.drawImage(b, 0, 0, c.width, c.height);
    const im = el("img", { alt: "", src: c.toDataURL(png ? "image/png" : "image/jpeg", .88) }); im.setAttribute("width", Math.round(Math.min(c.width, 480)));
    const p = el("p", {}, im), at = top(sel().anchorNode); at ? at.after(p) : paper.append(p); changed(true);
  }
  $("pic").onchange = guard(async (e) => { const f = e.target.files[0]; e.target.value = ""; if (f) await addPicture(f); });
  paper.addEventListener("click", (e) => { paper.querySelectorAll("img.on").forEach((x) => x.classList.remove("on")); if (e.target.tagName === "IMG") e.target.classList.add("on"); if (e.target.closest("a") && (e.ctrlKey || e.metaKey)) open(e.target.closest("a").href, "_blank", "noopener"); state(); });
  const size = (k) => { const im = paper.querySelector("img.on"); if (!im) return toast("Tap a picture first."); im.setAttribute("width", Math.round(Math.max(30, Math.min(620, (im.width || 200) * k)))); changed(true); };

  /* pasting: words and simple looks only */
  function clean(html) {
    const d = new DOMParser().parseFromString(html, "text/html"), out = [], ok = { B: "b", STRONG: "b", I: "i", EM: "i", U: "u", S: "s", SUB: "sub", SUP: "sup" };
    let cur = null; const put = (n) => { if (!cur) out.push(cur = el("p")); cur.append(n); }, end = () => { cur = null; };
    (function walk(n, wrap, list, depth) {
      for (const x of n.childNodes) {
        if (x.nodeType === 3) { const t = x.data.replace(/\s+/g, " "); if (t.trim() || cur) { let y = document.createTextNode(t); for (const w of wrap) { const z = el(w.tag); if (w.href) z.href = w.href; z.append(y); y = z; } if (list && !cur) { out.push(cur = el("p")); cur.dataset.list = list; cur.dataset.depth = Math.min(3, depth); } put(y); } continue; }
        if (x.nodeType !== 1 || /^(SCRIPT|STYLE|META|TITLE)$/.test(x.tagName)) continue;
        const t = x.tagName;
        if (t === "BR") { if (cur) put(el("br")); continue; }
        if (t === "TABLE") { end(); const w = Math.max(...[...x.rows].map((r) => r.cells.length), 1); if (x.rows.length) out.push(el("table", {}, el("tbody", {}, ...[...x.rows].map((r) => el("tr", {}, ...Array.from({ length: w }, (_, i) => el("td", {}, el("p", {}, r.cells[i]?.textContent.trim().replace(/\s+/g, " ") || el("br"))))))))); continue; }
        if (/^H[1-6]$/.test(t)) { end(); out.push(cur = el("h" + Math.min(4, +t[1]))); walk(x, wrap, "", 0); end(); continue; }
        if (t === "UL" || t === "OL") { end(); walk(x, wrap, t.toLowerCase(), list ? depth + 1 : 0); end(); continue; }
        if (/^(P|DIV|LI|SECTION|ARTICLE|BLOCKQUOTE|TR|HEADER|FOOTER|MAIN|PRE)$/.test(t)) { if (!(t === "P" && list)) end(); walk(x, wrap, list, depth); end(); continue; }
        const w = ok[t] ? [{ tag: ok[t] }] : t === "A" && /^(https?|mailto):/i.test(x.href) ? [{ tag: "a", href: x.href }] : t === "SPAN" && /bold|[67]00/.test(x.style.fontWeight) ? [{ tag: "b" }] : [];
        walk(x, [...wrap, ...w], list, depth);
      }
    })(d.body, [], "", 0);
    return out.filter((b) => b.textContent.trim() || b.tagName === "TABLE");
  }
  paper.addEventListener("paste", guard(async (e) => {
    const c = e.clipboardData, f = [...c.files].find((x) => x.type.startsWith("image/")), h = c.getData("text/html"), t = c.getData("text/plain"); e.preventDefault();
    if (f && !h) return addPicture(f);
    const got = h ? clean(h) : t.split(/\r?\n/).map((x) => el("p", {}, x || el("br")));
    if (got.length <= 1 && got[0]?.tagName !== "TABLE" || cellAt()) return cmd("insertHTML", got.length === 1 ? got[0].innerHTML : t.split(/\r?\n/).map((x) => el("i", { textContent: x }).innerHTML).join("<br>"));
    if (!sel().isCollapsed) document.execCommand("delete"); const b = top(sel().anchorNode); if (b) b.after(...got); else paper.append(...got); if (b && !b.textContent && !b.querySelector("img")) b.remove(); sel().collapse(got.at(-1), got.at(-1).childNodes.length); changed(true);
  }));
  paper.addEventListener("drop", (e) => { const f = e.dataTransfer.files[0]; if (f) { e.preventDefault(); e.stopPropagation(); guard(addPicture)(f); } });
  paper.addEventListener("input", () => changed());
  paper.addEventListener("keydown", (e) => {
    const c = e.ctrlKey || e.metaKey, k = e.key.toLowerCase(), b = top(sel().anchorNode);
    if (c && k === "z") { e.preventDefault(); return go(e.shiftKey ? 1 : -1); }
    if (c && k === "y") { e.preventDefault(); return go(1); }
    if (e.key === "Tab") { e.preventDefault(); const td = cellAt(); if (td) { const all = [...td.closest("table").querySelectorAll("td")], n = all[all.indexOf(td) + (e.shiftKey ? -1 : 1)]; if (n) sel().collapse(n.firstChild || n, 0); return; } if (b?.dataset.list) return indent(e.shiftKey ? -1 : 1); return cmd("insertText", "\t"); }
    if (b?.dataset.list && sel().isCollapsed) {
      const r = sel().getRangeAt(0).cloneRange(); r.setStart(b, 0);
      if (e.key === "Enter" && !e.shiftKey && !b.textContent.trim() || e.key === "Backspace" && !r.toString()) { e.preventDefault(); +b.dataset.depth ? b.dataset.depth-- : unlist(b); changed(true); }
    }
  });

  /* the bar */
  const kind = el("select", { title: "Kind of paragraph", "aria-label": "Kind of paragraph", onchange: () => { restore(); setKind(kind.value); } }, ...[["p", "Text"], ["h1", "Title"], ["h2", "Heading"], ["h3", "Small heading"], ["blockquote", "Quote"]].map(([v, t]) => el("option", { value: v, textContent: t })));
  const pt = el("select", { title: "Letter size", "aria-label": "Letter size", onchange: () => { restore(); fontSize(pt.value); } }, el("option", { value: "", textContent: "Size" }), ...[8, 9, 10, 11, 12, 14, 16, 18, 22, 28, 36, 48].map((v) => el("option", { value: v, textContent: v })));
  const ink = el("input", { type: "color", value: "#c8321f", "aria-label": "Letter colour", oninput: () => { restore(); cmd("foreColor", ink.value); last = sel().getRangeAt(0).cloneRange(); } });
  let last = null; const restore = () => { paper.focus(); if (last) { sel().removeAllRanges(); sel().addRange(last); } };
  document.onselectionchange = () => { const s = sel(); if (F.ed === me && s.rangeCount && paper.contains(s.anchorNode)) { last = s.getRangeAt(0).cloneRange(); state(); } };
  function fontSize(v) { if (!v || sel().isCollapsed) return toast("Select the words first."); document.execCommand("styleWithCSS", false, false); document.execCommand("fontSize", false, "7"); document.execCommand("styleWithCSS", false, true); paper.querySelectorAll('font[size="7"]').forEach((f) => { const s = el("span"); s.style.fontSize = v + "pt"; s.append(...f.childNodes); if (f.color) s.style.color = f.color; f.replaceWith(s); }); pt.value = ""; changed(true); }
  const on = {}, tog = (c, t, title, st) => on[c] = btn(t, title, () => cmd(c), { style: st || "" });
  const inTable = [btn("+ Row", "Add a row below", () => tableDo("row")), btn("− Row", "Delete this row", () => tableDo("-row")), btn("+ Column", "Add a column", () => tableDo("col")), btn("− Column", "Delete this column", () => tableDo("-col"))];
  const onPic = [btn("Smaller", "Make the picture smaller", () => size(.8)), btn("Larger", "Make the picture larger", () => size(1.25))];
  const link = () => { if (sel().isCollapsed) return toast("Select the words for the link first."); const u = prompt("Web address"); if (!u) return; restore(); cmd("createLink", /^(https?:|mailto:)/i.test(u) ? u : "https://" + u); };
  bar.append(btn("↶", "Undo", () => go(-1)), btn("↷", "Redo", () => go(1)), sep(), kind, pt, tog("bold", "B", "Bold", "font-weight:700"), tog("italic", "I", "Italic", "font-style:italic"), tog("underline", "U", "Underline", "text-decoration:underline"), tog("strikeThrough", "S", "Strike through", "text-decoration:line-through"), el("label", { className: "col", title: "Colour of the selected words" }, "Colour", ink), sep(),
    btn("• List", "List with points", () => setList("ul")), btn("1. List", "Numbered list", () => setList("ol")), btn("⇤", "Move the list line out", () => indent(-1)), btn("⇥", "Move the list line in", () => indent(1)), sep(), btn("Left", "Align left", () => align("")), btn("Centre", "Align in the centre", () => align("center")), btn("Right", "Align right", () => align("right")), sep(),
    btn("Link", "Make a link", link), btn("Table", "Add a table", addTable), btn("Picture", "Add a picture", () => $("pic").click()), ...inTable, ...onPic);
  function state() {
    for (const c in on) { let v = false; try { v = document.queryCommandState(c); } catch { /* not known */ } on[c].setAttribute("aria-pressed", String(v)); }
    const b = top(sel().anchorNode); if (b) kind.value = { H1: "h1", H2: "h2", H3: "h3", H4: "h3", BLOCKQUOTE: "blockquote" }[b.tagName] || "p";
    const t = !!cellAt(), p = !!paper.querySelector("img.on"); inTable.forEach((x) => x.hidden = !t); onPic.forEach((x) => x.hidden = !p);
  }

  /** What the server needs. Pictures of the original file go by number; the pixels stay home. */
  function data() {
    tidy(); paper.querySelectorAll("img.on").forEach((x) => { x.classList.remove("on"); if (!x.className) x.removeAttribute("class"); });
    const inner = (x, full) => { if (!x.querySelector("img[data-d]") || full) return x.innerHTML; const c = x.cloneNode(true); c.querySelectorAll("img[data-d]").forEach((i) => i.removeAttribute("src")); return c.innerHTML; };
    return { kind: "doc", blocks: blocks().map((b) => {
      const k = num(b.dataset.k), same = k !== undefined && was.get(b.dataset.k) === sign(b), o = { k, same };
      if (b.classList.contains("keep")) return { k, same: true, type: "keep", html: b.innerHTML };
      if (b.tagName === "TABLE") return { ...o, type: "table", rows: [...b.rows].map((r) => ({ r: num(r.dataset.r), cells: [...r.cells].map((c) => ({ c: num(c.dataset.c), same: cells.get([b.dataset.k, r.dataset.r, c.dataset.c].join()) === c.innerHTML, span: c.colSpan, bg: c.style.background, html: inner(c) })) })) };
      return { ...o, tag: b.tagName.toLowerCase(), list: b.dataset.list || "", depth: +(b.dataset.depth || 0), start: num(b.dataset.start), align: b.style.textAlign, html: inner(b) };
    }) };
  }
  const me = { title: "New document", data, kinds: j.ext === "md" ? ["md", "docx", "pdf"] : ["docx", "pdf", "md"] };
  state(); return me;
}
