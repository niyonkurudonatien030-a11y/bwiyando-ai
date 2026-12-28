/* Inyandiko: opens, edits and saves documents. app.js holds what all kinds of files share.
   doc.js: Word and Markdown. sheet.js: Excel and CSV. slides.js: PowerPoint, PDF and plain text. */
"use strict";
const $ = (id) => document.getElementById(id), page = $("page"), bar = $("bar");
const el = (tag, props = {}, ...kids) => { const e = document.createElement(tag); for (const [k, v] of Object.entries(props)) if (k === "data") Object.assign(e.dataset, v); else if (k in e) e[k] = v; else e.setAttribute(k, v); e.append(...kids.flat().filter((x) => x != null && x !== false)); return e; };
/** The open file. ed: {data(ending) -> what the server needs, kinds: endings it can be saved as}. src: the original, by number or as a File. */
const F = { name: "", ext: "", src: null, ed: null, dirty: false };
let tt; const toast = (t) => { $("toast").textContent = t; $("toast").className = "on"; clearTimeout(tt); tt = setTimeout(() => $("toast").className = "", 4200); };
const guard = (f) => async (...a) => { try { return await f(...a); } catch (e) { console.error(e); toast(e.message || "This did not work."); } };
const touch = () => { F.dirty = true; };
const endOf = (n) => n.includes(".") ? n.split(".").pop().toLowerCase() : "";
const stem = () => ($("name").value.trim() || "Document").replace(/[\\/:*?"<>|]+/g, "-");
const NAMES = { docx: "Word", xlsx: "Excel", pptx: "PowerPoint", pdf: "PDF", csv: "CSV", tsv: "TSV", md: "Markdown", txt: "text" };

async function wait(text, work) { $("wait").firstElementChild.textContent = text; $("wait").hidden = false; try { return await work(); } finally { $("wait").hidden = true; } }
async function call(url, options) {
  let r; try { r = await fetch(url, options); } catch { throw new Error("No connection to the server. Check your internet."); }
  if (!r.ok) { const j = await r.json().catch(() => ({})); throw new Error(j.error || "The server did not answer properly. Try again."); }
  return r;
}
/** The original goes along by its number when it came from the chat, which saves data. */
function pack(src) { const d = new FormData(), q = new URLSearchParams(); if (src && src.id) q.set("id", src.id); else if (src) d.append("file", src, src.name); return [d, q]; }

/* ---------- opening ---------- */
const safe = () => !F.dirty || confirm("Changes that you have not saved will be lost. Continue?");
async function openFile(src) {
  const e = endOf(src.name);
  await wait("Opening " + src.name, async () => {
    if (e === "pdf") return show(src, "pdf", await openPdf(src));
    const [d, q] = pack(src); if (!src.id && !d.has("file")) return;
    const j = await (await call("api/open?" + q, { method: "POST", body: d })).json();
    show(src, j.ext, j.kind === "doc" ? openDoc(j) : j.kind === "sheet" ? openSheet(j) : j.kind === "slides" ? openSlides(j) : openText(j));
  });
}
function show(src, ext, ed) {
  Object.assign(F, { src, ext, ed, dirty: false, name: src ? src.name : "" });
  $("name").hidden = $("save").hidden = false;
  $("name").value = src ? src.name.replace(/\.[^.]*$/, "") : ed.title;
  document.title = $("name").value + " - Inyandiko";
  bar.hidden = !bar.childElementCount; page.scrollTop = 0;
}
function clear() { bar.replaceChildren(); page.replaceChildren(); page.onscroll = null; }

/* ---------- saving ---------- */
async function make(ext, chat) {
  const [d, q] = pack(F.src), name = stem() + "." + ext; if (chat) q.set("chat", "1");
  d.append("data", new Blob([JSON.stringify({ name, from: F.src ? F.src.name : "", ...F.ed.data(ext) })], { type: "application/json" }), "data.json");
  return call("api/save?" + q, { method: "POST", body: d });
}
const blob = async (ext) => F.ed.blob ? F.ed.blob(ext) : (await make(ext)).blob();
async function download(ext) {
  await wait("Saving", async () => {
    const u = URL.createObjectURL(await blob(ext)), a = el("a", { href: u, download: stem() + "." + ext });
    document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 60000);
  });
  if (ext === F.ext || F.ed.kinds[0] === ext) F.dirty = false;
}
async function toChat(ext) {
  const j = await wait("Sending to the chat", async () => {
    if (!F.ed.blob) return (await make(ext, true)).json();
    const d = new FormData(); d.append("file", await blob(ext), stem() + "." + ext); return (await call("/api/files", { method: "POST", body: d })).json();
  });
  F.dirty = false; parent.postMessage({ file: j }, location.origin);
}
const menu = (on) => { $("menu").hidden = !on; $("save").setAttribute("aria-expanded", String(on)); };
$("save").onclick = () => {
  if (!$("menu").hidden) return menu(false);
  const item = (t, f) => el("button", { type: "button", role: "menuitem", textContent: t, onclick: guard(async () => { menu(false); await f(); }) }), k = F.ed.kinds;
  $("menu").replaceChildren(...k.map((e) => item(`Download as ${NAMES[e] || e.toUpperCase()} (.${e})`, () => download(e))), ...(parent !== window ? [item("Send to the chat", () => toChat(k[0]))] : []), ...(F.ed.more || []).map(([t, f]) => item(t, f)), ...(F.ed.hint ? [el("p", { textContent: F.ed.hint })] : []));
  menu(true); $("menu").querySelector("button").focus();
};
addEventListener("pointerdown", (e) => { if (!$("menu").contains(e.target) && e.target !== $("save")) menu(false); });
addEventListener("keydown", (e) => {
  if (e.key === "Escape") menu(false);
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s" && F.ed) { e.preventDefault(); guard(download)(F.ed.kinds[0]); }
});
addEventListener("beforeunload", (e) => { if (F.dirty) e.preventDefault(); });

/* ---------- small helpers for the bar ---------- */
const btn = (text, title, onclick, props = {}) => el("button", { type: "button", textContent: text, title, "aria-label": title, onpointerdown: (e) => e.preventDefault(), onclick, ...props });
const sep = () => el("span", { className: "sep" });
