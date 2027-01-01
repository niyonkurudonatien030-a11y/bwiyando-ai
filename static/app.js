"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids.filter((k) => k != null));
  return e;
};
const icon = (n) => { const t = document.createElement("template"); t.innerHTML = `<svg aria-hidden="true"><use href="#i-${n}"/></svg>`; return t.content.firstChild; };
const iconBtn = (n, label, fn) => { const b = el("button", { type: "button", className: "ic", title: label, onclick: fn }, icon(n)); b.setAttribute("aria-label", label); return b; };
const store = { get: (k) => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch {} } };
const phone = () => matchMedia("(max-width:820px)").matches;
const S = { me: {}, chat: null, pend: [], busy: null, stick: true };
const SHARED = (location.pathname.match(/^\/s\/([\w-]+)/) || [])[1];   // the page of a shared, read-only copy

let toastT;
function toast(t) { $("toast").textContent = t; $("toast").classList.add("on"); clearTimeout(toastT); toastT = setTimeout(() => $("toast").classList.remove("on"), 3200); }

async function api(path, opt = {}) {
  if (opt.json) opt = { ...opt, method: opt.method || "POST", body: JSON.stringify(opt.json), headers: { "Content-Type": "application/json" } };
  let r;
  try { r = await fetch("/api" + path, opt); } catch { throw new Error("No connection to the server. Check your internet."); }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) { if (r.status === 401) askLogin(true); throw new Error(j.error || "The server did not answer properly. Try again."); }
  return j;
}

/* ---------- Markdown ---------- */
const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
marked.use({ gfm: true, breaks: true, renderer: { html: (t) => esc(t.text) } });
const MATH = /(```[\s\S]*?(?:```|$)|`[^`\n]*`)|\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)|\$(?![\s\d.,]+\s)([^$\n]*[^$\s])\$(?!\d)/g;
function md(text) {
  const maths = [];
  text = text.replace(/\]\(\s*id:\s*([0-9a-f]{32})\s*\)/g, "](/api/files/$1)").replace(/[\uE000\uE001]/g, "").replace(MATH, (all, code, a, b, c, d) => {
    if (code) return code;
    maths.push([a ?? b ?? c ?? d, a != null || b != null]);
    return `\uE000${maths.length - 1}\uE001`;
  });
  const box = el("div", { className: "md" });
  box.innerHTML = DOMPurify.sanitize(marked.parse(text), { FORBID_TAGS: ["style", "form", "input", "iframe", "svg"], FORBID_ATTR: ["style", "id"] })
    .replace(/\uE000(\d+)\uE001/g, (_, n) => { const [t, big] = maths[n]; return katex.renderToString(t, { displayMode: big, throwOnError: false }); });
  box.querySelectorAll("a").forEach((a) => { a.target = "_blank"; a.rel = "noopener noreferrer"; });
  box.querySelectorAll("img").forEach((i) => i.replaceWith(el("a", { href: i.src, target: "_blank", rel: "noopener noreferrer", textContent: i.alt || "Picture" })));
  box.querySelectorAll("table").forEach((t) => { const w = el("div", { className: "scrollx" }); t.replaceWith(w); w.append(t); });
  box.querySelectorAll("pre").forEach((p) => {
    const lang = (p.firstElementChild?.className.match(/language-(\S+)/) || [])[1] || "text";
    const w = el("div", { className: "code" });
    p.replaceWith(w);
    const acts = el("span", {}, el("button", { type: "button", textContent: "Copy", onclick: () => copy(p.innerText) }));
    if (!SHARED && (lang === "python" || lang === "py")) acts.prepend(el("button", { type: "button", textContent: "Run", onclick: () => BwiLab.manual(p.innerText, w) }));
    w.append(el("div", {}, el("span", { textContent: lang }), acts), p);
  });
  return box;
}
async function copy(t) {
  try { await navigator.clipboard.writeText(t); }
  catch { const x = el("textarea", { value: t }); document.body.append(x); x.select(); document.execCommand("copy"); x.remove(); }
  toast("Copied");
}

/* ---------- Files ---------- */
const size = (n) => n > 1048576 ? (n / 1048576).toFixed(1) + " MB" : n > 1023 ? Math.round(n / 1024) + " KB" : (n || 0) + " B";
const ext = (n) => n.includes(".") ? n.split(".").pop().toLowerCase() : "";
const isPic = (f) => f.mime.startsWith("image/");
const NOVIEW = ["zip", "mid", "wav", "mp3"];

// The button that opens a file in the tool it belongs to, as songs and circuits do.
function openIn(f) {
  const t = !SHARED && toolFor(f);
  return t && el("button", { type: "button", className: "openin", textContent: "Open in " + t.name.split(" ")[0], onclick: () => openTool(t.id, f) });
}
function fileCard(f) {
  const url = `/api/files/${f.id}`;
  if (isPic(f)) {
    const b = el("button", { type: "button", className: "pic" + (ext(f.name) === "svg" ? " svg" : ""), onclick: () => view(f) }, el("img", { src: url + "?view=1", alt: f.name, onload: stick }));
    b.setAttribute("aria-label", "Open " + f.name);
    return el("div", { className: "picbox" }, b, openIn(f));
  }
  const what = [icon("file"), el("span", {}, el("b", { textContent: f.name, title: f.name }), el("small", { textContent: `${ext(f.name).toUpperCase() || "File"}, ${size(f.size)}` }))];
  const down = el("a", { className: "ic", href: url, download: f.name, title: "Download" }, icon("down"));
  down.setAttribute("aria-label", "Download " + f.name);
  const card = el("div", { className: "file" }, NOVIEW.includes(ext(f.name)) ? el("div", { className: "what" }, ...what) : el("button", { type: "button", onclick: () => view(f) }, ...what),
    openIn(f), down);
  if (f.mime.startsWith("video/")) return el("div", { style: "width:100%" }, card, el("video", { controls: true, preload: "metadata", playsInline: true, src: url + "?view=1", className: "clip" }));
  if (!f.mime.startsWith("audio/") || ext(f.name) === "mid") return card;
  const box = el("div", { style: "width:100%" }, card);
  box.append(el("audio", { controls: true, preload: "none", src: url + "?view=1", style: "margin-top:8px" }));
  return box;
}

async function view(f) {
  const url = `/api/files/${f.id}`, body = $("vbody");
  $("vname").textContent = f.name;
  $("vdown").href = url; $("vdown").download = f.name;
  $("vopen").replaceChildren(...[openIn(f)].filter(Boolean)); $("view").hidden = false;
  body.replaceChildren();
  if (isPic(f)) return body.append(el("img", { className: ext(f.name), src: url + "?view=1", alt: f.name }));
  if (f.mime.startsWith("video/")) return body.append(el("video", { controls: true, className: "clip", src: url + "?view=1" }));
  if (f.mime === "text/html") { const i = el("iframe", { title: f.name }); i.setAttribute("sandbox", "allow-scripts allow-forms allow-modals"); i.src = url + "/preview"; return body.append(i); }
  try {
    const { text } = await api(`/files/${f.id}/text`);
    if (!text) body.append(el("pre", { textContent: "There is no text to preview. Download the file to open it." }));
    else body.append(["md", "docx", "pdf", "pptx"].includes(ext(f.name)) ? md(text) : el("pre", { textContent: text }));
  } catch (e) { toast(e.message); }
}
$("vclose").onclick = () => { $("view").hidden = true; $("vbody").replaceChildren(); };

async function shrink(file) {
  // Photos from a phone are several MB; 1600 px is enough for the model and saves data.
  if (!/^image\/(jpeg|png|webp)$/.test(file.type) || file.size < 400000) return file;
  try {
    const b = await createImageBitmap(file, { imageOrientation: "from-image" }), k = Math.min(1, 1600 / Math.max(b.width, b.height));
    const c = el("canvas", { width: b.width * k, height: b.height * k }), g = c.getContext("2d");
    g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(b, 0, 0, c.width, c.height);
    const blob = await new Promise((ok) => c.toBlob(ok, "image/jpeg", 0.85));
    return new File([blob], file.name.replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" });
  } catch { return file; }
}
async function addFiles(list) {
  const ready_ = [];
  for (const one of list) {
    if (/^(audio|video)\//.test(one.type)) { toast("Reading " + one.name + "…"); ready_.push(...await BwiLab.prepare(one)); }
    else ready_.push(one);
  }
  for (const raw of ready_) {
    if (S.pend.length >= 8) { toast("Up to 8 files per message."); break; }
    const item = { name: raw.name }; S.pend.push(item); drawPend();
    (async () => {
      try {
        const d = new FormData(); d.append("file", await shrink(raw));
        Object.assign(item, await api("/files", { method: "POST", body: d }));
      } catch (e) { S.pend = S.pend.filter((x) => x !== item); toast(e.message); }
      drawPend();
    })();
  }
}
function drawPend() {
  $("pend").replaceChildren(...S.pend.map((f) => el("div", { className: "file" + (f.id ? "" : " busy") },
    el("div", { className: "what" }, icon("file"), el("span", {}, el("b", { textContent: f.name }), el("small", { textContent: f.id ? size(f.size) : "Uploading" }))),
    iconBtn("x", "Remove " + f.name, () => { S.pend = S.pend.filter((x) => x !== f); drawPend(); }))));
  ready();
}

/* ---------- Messages ---------- */
const scr = $("scroll");
scr.addEventListener("scroll", () => { S.stick = scr.scrollHeight - scr.scrollTop - scr.clientHeight < 90; });
function stick() { if (S.stick) scr.scrollTop = scr.scrollHeight; }

function mine(m) {
  const box = el("div", { className: "me" });
  const files = m.meta.files || [];
  if (files.length) box.append(el("div", { className: "files" }, ...files.map(fileCard)));
  if (m.content) box.append(el("div", { className: "say", textContent: m.content }));
  box.append(el("div", { className: "tools" }, iconBtn("copy", "Copy", () => copy(m.content)), SHARED ? null : iconBtn("edit", "Edit and ask again", () => {
    if (S.busy) return;
    S.redo = m.id; $("text").value = m.content; S.pend = [...files]; drawPend(); grow(); $("text").focus();
    toast("Change your message and send it. The answers after it are replaced when the new answer is ready.");
  })));
  box.dataset.id = m.id;
  return box;
}
// While it works the person can correct it: the note is read before its next step.
function noteBox(running) {
  const input = el("input", { maxLength: 600, placeholder: "Correct or add something while it works" });
  const said = el("small");
  const form = el("form", { className: "note" }, input, el("button", { className: "btn", textContent: "Send" }), said);
  form.onsubmit = async (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    try { await api("/chat/note", { json: { turn: running.turn, text } }); input.value = ""; said.textContent = "Sent. It will read it before its next step."; }
    catch (x) { said.textContent = x.message; }
  };
  return form;
}

function ai() {
  const n = { box: el("div", { className: "ai" }), steps: el("ul", { className: "steps", hidden: true }), wait: el("div", { className: "wait" }, ...Array.from({ length: 5 }, () => el("i"))), body: el("div"), files: el("div", { className: "files", hidden: true }), end: el("div") };
  n.wait.setAttribute("aria-label", "Thinking");
  n.apps = el("div", { className: "files", hidden: true });
  n.box.append(n.steps, n.body, n.wait, n.files, n.apps, n.end);
  n.runs = el("div"); n.body.before(n.runs);
  n.run = (r) => { const c = BwiLab.card(r); n.runs.append(c); return c; };
  n.app = (id) => { const t = tool(id); if (!t) return; n.apps.hidden = false; n.apps.append(toolCard(t)); };
  n.step = (t) => { n.steps.hidden = false; n.steps.append(el("li", { textContent: t })); };
  n.file = (f) => { n.files.hidden = false; n.files.append(fileCard(f)); };
  // The plan it follows, and the work behind it: every tool it used, with what went in and what came out.
  n.planBox = el("div", { className: "plan", hidden: true });
  n.log = el("details", { className: "worklog", hidden: true }, el("summary", { textContent: "Show the work" }));
  n.runs.before(n.planBox, n.log);
  n.plan = (p) => {
    n.planBox.hidden = false;
    const marks = { todo: "○", doing: "◐", done: "✓", failed: "✗" };
    n.planBox.replaceChildren(el("p", { textContent: p.understanding }), el("ol", {}, ...p.steps.map((s) => el("li", { className: s.state }, el("b", { textContent: marks[s.state] + " " }), s.text))));
    n.planBox.dataset.raw = "";
  };
  n.work = (w) => {
    n.log.hidden = false;
    n.log.append(el("details", {}, el("summary", { textContent: w.tool.replace(/_/g, " ") }), el("pre", { textContent: w.input }), el("pre", { textContent: w.output })));
  };
  n.text = (t) => n.body.replaceChildren(md(t));
  n.finish = (m) => {
    n.wait.remove();
    n.note?.remove();
    const x = m.meta || {};
    if (x.taught?.length) n.end.append(el("div", { className: "srcs" }, icon("teach"), "From my training: " + x.taught.join(", ")));
    if (x.sources?.length) n.end.append(el("div", { className: "srcs" }, icon("globe"), ...x.sources.filter((s) => /^https?:/.test(s.url)).slice(0, 6).map((s) => el("a", { href: s.url, target: "_blank", rel: "noopener noreferrer", textContent: s.title || s.url }))));
    if (x.error) n.end.append(el("p", { className: "err", textContent: x.error }));
    const t = el("div", { className: "tools" });
    if (m.content) t.append(iconBtn("copy", "Copy", () => copy(m.content)));
    if (m.content && "speechSynthesis" in window) t.append(iconBtn("sound", "Read aloud", () => speak(n.body.innerText)));
    if (m.content && m.id && !SHARED) for (const [sign, good, label] of [["👍", true, "Good answer"], ["👎", false, "Wrong answer"]]) {
      const b = el("button", { type: "button", className: "ic", textContent: sign, title: label + ": sends this question and answer to the owner", onclick: async () => {
        if (!confirm("Send your question and this answer to the owner of Bwiyando AI, to help it learn?")) return;
        try { const r = await api("/learn/rate", { json: { message: m.id, good } }); toast({ sent: "Sent to the owner to help Bwiyando learn", already: "You already rated this", private: "Not sent: it may hold private details", full: "The owner's list is full" }[r.done]); } catch (e) { toast(e.message); }
      } });
      b.setAttribute("aria-label", b.title);
      t.append(b);
    }
    if (!SHARED) t.append(iconBtn("redo", "Answer again", () => { const q = askedBefore(n.box); if (q && !S.busy) ask({ redo: q }); }));
    if (S.me.admin && m.content && !SHARED) t.append(iconBtn("teach", "Teach a better answer", () => {
      $("tq").value = S.msgs.find((y) => y.id === askedBefore(n.box))?.content || ""; $("ta").value = m.content; $("terr").textContent = ""; $("teach").showModal();
    }));
    n.end.append(t);
  };
  return n;
}
const askedBefore = (box) => { let p = box.previousElementSibling; while (p && !p.classList.contains("me")) p = p.previousElementSibling; return p?.dataset.id; };
function speak(t) { if (speechSynthesis.speaking) return speechSynthesis.cancel(); speechSynthesis.speak(new SpeechSynthesisUtterance(t)); }

function draw() {
  shareable();
  document.body.classList.toggle("empty", !S.msgs.length);
  $("msgs").replaceChildren(...S.msgs.map((m) => {
    if (m.role === "user") return mine(m);
    const n = ai(); (m.meta.steps || []).forEach(n.step); (m.meta.runs || []).forEach(n.run); if (m.meta.plan) n.plan(m.meta.plan); (m.meta.work || []).forEach(n.work); if (m.content) n.text(m.content); (m.meta.files || []).forEach(n.file); (m.meta.apps || []).forEach(n.app); n.finish(m);
    return n.box;
  }));
}

async function ask({ text = "", files = null, redo = null }) {
  const chat = S.chat, stop = new AbortController(), before = S.msgs.slice(), edited = files !== null;
  if (redo) { const i = S.msgs.findIndex((m) => m.id === redo); if (i < 0) return; const old = S.msgs[i]; text = text || (files ? "" : old.content); files ??= old.meta.files || []; S.msgs.length = i; draw(); }
  files ??= [];
  const m = { id: "", role: "user", content: text, meta: { files } }, out = { id: "", role: "assistant", content: "", meta: {} };
  let made = false, kept = false;
  stop.turn = Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join(""); stop.seen = () => !!out.content || made;
  S.busy = stop; S.stick = true; S.msgs.push(m); const msgs = S.msgs; shareable();
  document.body.classList.remove("empty");
  const q = mine(m), n = ai(); $("msgs").append(q, n.box); ready(); stick();
  let timer = null, done = false;
  const paint = () => { timer = null; n.text(out.content); stick(); };
  try {
    let r;
    try { r = await fetch("/api/chat", { method: "POST", signal: stop.signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ lab: true, chat_id: chat, text, files: files.map((f) => f.id), web: $("web").ariaPressed === "true", redo_from: redo, turn: stop.turn }) }); }
    catch (e) { if (e.name === "AbortError") throw e; throw new Error("No connection to the server. Check your internet."); }
    if (!r.ok) { if (r.status === 401) askLogin(true); throw new Error((await r.json().catch(() => ({}))).error || "The server did not answer properly. Try again."); }
    const rd = r.body.getReader(), dec = new TextDecoder(); let buf = "";
    for (;;) {
      const { value, done: end } = await rd.read();
      if (end) break;
      buf += dec.decode(value, { stream: true });
      const parts = buf.split("\n\n"); buf = parts.pop();
      if (stop.halted) continue;     // stopped: only wait for the server to know it
      for (const p of parts) {
        const e = JSON.parse(p.slice(6));
        if (e.t === "start") { m.id = q.dataset.id = e.user_id; if (!chat && S.msgs === msgs) { S.chat = e.chat_id; history.replaceState(null, "", "#" + e.chat_id); loadList(); } }
        else if (e.t === "text") { out.content += e.v; timer ??= setTimeout(paint, 70); }
        else if (e.t === "step") { n.step(e.v); if (!n.note) n.end.before(n.note = noteBox(stop)); stick(); }
        else if (e.t === "plan") { n.plan(e.v); if (!n.note) n.end.before(n.note = noteBox(stop)); stick(); }
        else if (e.t === "work") { n.work(e.v); stick(); }
        else if (e.t === "file") { made = true; n.file(e.v); stick(); }
        else if (e.t === "run") { made = true; const card = n.run({ ...e, status: "Starting…" }); stick(); BwiLab.job(e, card, () => !!stop.halted); }
        else if (e.t === "app") { made = true; n.app(e.v); stick(); }
        else if (e.t === "open") { if (S.msgs === msgs && !stop.halted) openTool(e.v); }
        else if (e.t === "done") { out.id = e.id; out.meta = e.meta; kept = e.kept; done = true; }
      }
    }
    if (!done) out.meta = stop.halted ? {} : { error: "The connection broke before the answer was complete." };
  } catch (e) { out.meta = { error: e.name === "AbortError" ? "" : e.message }; }
  clearTimeout(timer);
  if (S.busy === stop) S.busy = null;
  if (redo && (kept || (!done && !stop.seen()))) { putBack(msgs, before, out.meta.error, edited && { text, files, redo }); return void loadList(); }
  if (out.content) n.text(out.content);
  n.finish(out); msgs.push(out); shareable();
  ready(); stick(); loadList();
}

// No new answer came: show the old messages again. A changed question goes back into the box, so nothing is lost.
function putBack(msgs, before, error, edit) {
  if (S.msgs !== msgs) return;      // another chat is open now
  S.msgs = before; draw(); ready();
  if (edit && !box.value && !S.pend.length) { box.value = edit.text; S.pend = [...edit.files]; S.redo = edit.redo; drawPend(); grow(); }
  if (error) $("msgs").append(el("p", { className: "err", textContent: error.replace(/[^.!?)]$/, "$&.") + " Your old answer is still here." + (edit ? " Your changed message is in the box." : "") }));
  stick();
}
// Tell the server first, so that it keeps exactly what the person has seen, and then close the connection.
function halt() {
  const b = S.busy; if (!b || b.halted) return;
  b.halted = true;
  BwiLab.stop();
  const late = setTimeout(() => b.abort(), 2500);
  api("/chat/stop", { json: { turn: b.turn, keep: b.seen() } }).catch(() => {}).finally(() => { clearTimeout(late); b.abort(); });
}

/* ---------- Composer ---------- */
const box = $("text");
function grow() { box.style.height = "auto"; box.style.height = Math.min(box.scrollHeight, 210) + "px"; ready(); }
function ready() {
  const b = $("send"), busy = !!S.busy;
  b.disabled = !busy && ((!box.value.trim() && !S.pend.length) || S.pend.some((f) => !f.id));
  b.replaceChildren(icon(busy ? "stop" : "send")); b.setAttribute("aria-label", busy ? "Stop" : "Send");
}
box.oninput = grow;
box.onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !phone()) { e.preventDefault(); if (!S.busy) $("box").requestSubmit(); } };
$("box").onsubmit = (e) => {
  e.preventDefault();
  if (S.busy) return halt();
  if ($("send").disabled) return;
  const a = { text: box.value.trim(), files: S.pend, redo: S.redo };
  S.redo = null; S.pend = []; box.value = ""; drawPend(); grow(); ask(a);
};
$("attach").onclick = () => $("pick").click();
$("pick").onchange = (e) => { addFiles([...e.target.files]); e.target.value = ""; };
box.onpaste = (e) => { const f = [...e.clipboardData.files]; if (f.length) { e.preventDefault(); addFiles(f); } };
addEventListener("dragover", (e) => { e.preventDefault(); $("box").classList.add("drop"); });
addEventListener("dragleave", (e) => { if (!e.relatedTarget) $("box").classList.remove("drop"); });
addEventListener("drop", (e) => { e.preventDefault(); $("box").classList.remove("drop"); if (!document.querySelector("dialog[open]")) addFiles([...e.dataTransfer.files]); });
function setWeb(on) { $("web").ariaPressed = String(on); $("web").title = on ? "The web is on" : "The web is off"; store.set("web", on ? "1" : "0"); }
$("web").onclick = () => setWeb($("web").ariaPressed !== "true");
setWeb(store.get("web") !== "0");

const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
if (Speech) {
  let rec = null; $("mic").hidden = false;
  $("mic").onclick = () => {
    if (rec) return rec.stop();
    rec = new Speech(); rec.lang = navigator.language; rec.interimResults = true;
    const before = box.value ? box.value + " " : "";
    rec.onresult = (e) => { box.value = before + [...e.results].map((r) => r[0].transcript).join(""); grow(); };
    rec.onerror = (e) => { if (e.error === "not-allowed") toast("Allow the microphone in your browser to speak."); };
    rec.onend = () => { rec = null; $("mic").classList.remove("on"); };
    rec.start(); $("mic").classList.add("on");
  };
}

/* ---------- Chat list ---------- */
async function loadList() {
  let rows; const q = $("find").value.trim();
  try { rows = await api("/chats?q=" + encodeURIComponent(q)); } catch { return; }
  const list = $("list"), day = new Date().setHours(0, 0, 0, 0) / 1000; let last = "";
  list.replaceChildren();
  for (const c of rows) {
    const g = c.updated >= day ? "Today" : c.updated >= day - 6 * 86400 ? "This week" : new Date(c.updated * 1000).toLocaleDateString("en", { month: "long", year: "numeric" });
    if (g !== last) list.append(el("h3", { textContent: last = g }));
    const r = el("div", { className: "chat" + (c.id === S.chat ? " on" : "") },
      el("button", { type: "button", textContent: c.title, title: c.title, onclick: () => open(c.id) }),
      iconBtn("edit", "Rename", async () => { const t = prompt("New name for this chat", c.title); if (t) { await api("/chats/" + c.id, { method: "PATCH", json: { title: t } }).catch((e) => toast(e.message)); loadList(); if (c.id === S.chat) $("title").textContent = t; } }),
      iconBtn("bin", "Delete", async () => { if (!confirm(`Delete “${c.title}”, its files and its shared links?`)) return; try { await api("/chats/" + c.id, { method: "DELETE" }); if (c.id === S.chat) fresh(); loadList(); } catch (e) { toast(e.message); } }));
    list.append(r);
    if (c.id === S.chat) $("title").textContent = c.title;
  }
  if (!rows.length) list.append(el("p", { textContent: q ? "No chat has these words." : "Your chats will be listed here." }));
}
function leave() { hideTool(); halt(); S.busy = null; S.redo = null; $("vclose").onclick(); if ("speechSynthesis" in window) speechSynthesis.cancel(); if (phone()) side(false); }
function fresh() { leave(); S.chat = null; S.msgs = []; history.replaceState(null, "", location.pathname); $("title").textContent = S.me.name || "Bwiyando AI"; draw(); ready(); document.querySelectorAll(".chat.on").forEach((x) => x.classList.remove("on")); if (!phone()) box.focus(); }
async function open(id) {
  leave();
  try { const c = await api("/chats/" + id); S.chat = id; S.msgs = c.messages; $("title").textContent = c.title; history.replaceState(null, "", "#" + id); draw(); S.stick = true; stick(); ready(); loadList(); }
  catch (e) { toast(e.message); fresh(); }
}
let findT; $("find").oninput = () => { clearTimeout(findT); findT = setTimeout(loadList, 250); };
$("new").onclick = $("new2").onclick = fresh;
function side(on) { document.body.classList.toggle("closed", !on); if (!phone()) store.set("side", on ? "1" : "0"); }
$("show").onclick = () => side(true); $("hide").onclick = $("shade").onclick = () => side(false);

/* ---------- Sharing ---------- */
function shareable() { $("share").hidden = !!SHARED || !S.chat || !S.msgs.some((m) => m.content); }
async function drawShares(id) {
  const list = await api(`/chats/${id}/shares`);
  $("slist").replaceChildren(...list.map((s) => {
    const link = `${location.origin}/s/${s.id}`;
    return el("div", { className: "src" }, el("button", { type: "button", title: "Copy the link", onclick: () => copy(link) }, el("b", { textContent: link }), el("small", { textContent: "Made " + new Date(s.created * 1000).toLocaleString("en", { dateStyle: "medium", timeStyle: "short" }) })),
      iconBtn("copy", "Copy the link", () => copy(link)),
      iconBtn("bin", "Remove the link", async () => { if (!confirm("Remove this link? People who have it can no longer open the copy.")) return; try { await api("/shares/" + s.id, { method: "DELETE" }); await drawShares(id); toast("Link removed"); } catch (e) { $("serr").textContent = e.message; } }));
  }));
}
$("share").onclick = async () => {
  const id = S.chat; if (S.busy) return toast("Wait until the answer is complete.");
  $("serr").textContent = ""; $("slist").replaceChildren(); $("swho").textContent = S.me.code ? "Anyone who has the link and the access code can read it." : "Anyone who has the link can read it, without signing in.";
  $("sgo").onclick = async () => { $("sgo").disabled = true; $("serr").textContent = ""; try { await api(`/chats/${id}/shares`, { json: {} }); await drawShares(id); } catch (e) { $("serr").textContent = e.message; } $("sgo").disabled = false; };
  $("sharing").showModal();
  try { await drawShares(id); } catch (e) { $("serr").textContent = e.message; }
};
async function openShared() {
  try {
    const c = await api("/shares/" + SHARED);
    $("title").textContent = c.title; document.title = `${c.title} - ${S.me.name}`; $("shnote").hidden = false;
    $("shwhen").textContent = new Date(c.created * 1000).toLocaleDateString("en", { dateStyle: "long" });
    S.msgs = c.messages.map((m) => ({ ...m, meta: {} })); draw();
  } catch (e) { $("title").textContent = S.me.name; $("shnote").hidden = true; document.body.classList.remove("empty"); $("msgs").replaceChildren(el("p", { textContent: e.message })); }
}

/* ---------- Tools ---------- */
const tool = (id) => (S.tools || []).find((t) => t.id === id);
const toolFor = (f) => (S.tools || []).find((t) => t.opens.includes(ext(f.name)));
const frames = {};
let shown = null;
const about = (t) => BwiLang.rw() && t.about_rw || t.about;
function toolCard(t) {
  const words = [icon("t-" + t.id), el("span", {}, el("b", { textContent: t.name }), el("small", { textContent: about(t) }))];
  // A sister app is a website with its own accounts, so it opens in a new tab.
  const b = t.url ? el("a", { className: "tool", href: t.url, target: "_blank", rel: "noopener" }, ...words, icon("out")) : el("button", { type: "button", className: "tool", onclick: () => openTool(t.id) }, ...words);
  b.style.setProperty("--c", `var(--${t.color})`);
  return b;
}
function openTool(id, file) {
  const t = tool(id); if (!t) return;
  if (t.site) return t.url ? void window.open(t.url, "_blank", "noopener") : BwiHelp.open("", id);
  if (file && frames[id]) {
    if (!confirm(`Open ${file.name} in ${t.name}? Work there that you have not saved will be lost.`)) return;
    frames[id].remove(); delete frames[id];
  }
  const address = `/apps/${id}/` + (id === "kiyando" && BwiLang.rw() && !file ? "lang/rw" : "") + (file ? `?file=${encodeURIComponent(file.id)}&name=${encodeURIComponent(file.name)}` : "");
  if (!frames[id]) {
    const f = frames[id] = el("iframe", { title: t.name, src: address });
    f.allow = "microphone; autoplay; clipboard-write; fullscreen; midi";
    f.onload = () => dress(f);
    $("aframes").append(f);
  }
  for (const k in frames) frames[k].hidden = k !== id;
  $("aname").textContent = t.name; $("anew").href = `/apps/${id}/`;
  $("tools").close(); $("appview").hidden = false; if (phone()) side(false);
  if (shown !== id) { shown = id; history.pushState({ tool: id }, "", location.href); }
  frames[id].focus();
}
// The same light or dark look as the chat, for the tools that have both.
function dress(f) { try { f.contentDocument.documentElement.dataset.theme = document.documentElement.dataset.theme; } catch {} }
function hideTool() { shown = null; $("appview").hidden = true; }
$("aback").onclick = hideTool;
$("aclose").onclick = () => { const id = shown; if (!confirm("Close this tool? Work that you have not saved will be lost.")) return; hideTool(); frames[id]?.remove(); delete frames[id]; };
addEventListener("popstate", hideTool);
$("opentools").onclick = $("pilltools").onclick = () => { if (phone()) side(false); $("tools").showModal(); };
$("ahelp").onclick = () => BwiHelp.open("", shown);
$("help").onclick = () => { if (phone()) side(false); BwiHelp.open(); };
// The help and the tools hand a question to the chat; the person still presses Send.
window.BwiAsk = (q) => { hideTool(); if ($("tools").open) $("tools").close(); box.value = String(q).slice(0, 20000); grow(); box.focus(); };
async function setAddress(t) {
  const url = prompt(`The full address of ${t.name}, such as https://name.onrender.com`, t.url || "https://"); if (url === null) return;
  try { await api(`/apps/${t.id}/url`, { json: { url: url.trim() === "https://" ? "" : url } }); S.tools = await api("/apps"); drawTools(); toast("Address saved"); } catch (e) { toast(e.message); }
}
function drawTools() {
  const groups = [...new Set(S.tools.map((t) => t.group))];
  $("toolgrid").replaceChildren(...groups.flatMap((g) => [el("h3", { textContent: g }), el("div", { className: "toolrow" }, ...S.tools.filter((t) => t.group === g).map((t) => {
    if (!t.site) return toolCard(t);
    const under = el("div", { className: "under" }, el("button", { type: "button", textContent: "Help", onclick: () => { $("tools").close(); BwiHelp.open("", t.id); } }));
    if (S.me.admin) under.append(el("button", { type: "button", textContent: t.url ? "Change the address" : "Add the address", onclick: () => setAddress(t) }));
    else if (!t.url) under.append(el("small", { textContent: "Its website address is not added yet." }));
    return el("div", { className: "site" }, toolCard(t), under);
  }))]));
}
// A tool can send text to the chat, such as "explain this page", or a file that it saved. The person still presses Send.
addEventListener("message", (e) => {
  if (e.origin !== location.origin || !Object.values(frames).some((f) => f.contentWindow === e.source)) return;
  const f = e.data?.file;
  if (f && /^[0-9a-f]{32}$/.test(f.id)) {
    if (S.pend.length >= 8) return toast("Up to 8 files per message.");
    hideTool(); S.pend.push({ id: f.id, name: String(f.name), mime: String(f.mime), size: +f.size || 0 }); drawPend(); box.focus();
    return toast("The file is in the box. Write what you want, then send.");
  }
  if (typeof e.data?.ask !== "string") return;
  window.BwiAsk(e.data.ask);
});

/* ---------- Language ---------- */
function tongue() { $("tongue").lastElementChild.textContent = BwiLang.rw() ? "English" : "Ikinyarwanda"; $("tongue").lastElementChild.lang = BwiLang.rw() ? "en" : "rw"; if (S.tools) drawTools(); drawIdeas(); }
$("tongue").onclick = () => BwiLang.set(BwiLang.rw() ? "en" : "rw");

/* ---------- Account ---------- */
BwiLab.wire();

/* ---------- Theme and sign-in ---------- */
function theme(t) { document.documentElement.dataset.theme = t; document.querySelector("meta[name=theme-color]").content = t === "dark" ? "#1a211d" : "#ffffff"; $("theme").lastElementChild.textContent = t === "dark" ? "Light mode" : "Dark mode"; }
// Hidden inside the installed app, and on iPhones, where an APK cannot be installed.
$("android").hidden = matchMedia("(display-mode: standalone)").matches || document.referrer.startsWith("android-app://") || /iPhone|iPad|iPod/.test(navigator.userAgent);
$("android").onclick = () => { if (phone()) side(false); $("getapp").showModal(); };
$("theme").onclick = () => { const t = document.documentElement.dataset.theme === "dark" ? "light" : "dark"; theme(t); store.set("theme", t); Object.values(frames).forEach(dress); };
theme(document.documentElement.dataset.theme);

document.querySelectorAll("[data-close]").forEach((b) => { b.onclick = () => b.closest("dialog").close(); });
function askLogin(code) { $("lwhy").textContent = code ? "Enter the access code you were given." : "The owner signs in here to train the assistant."; $("lerr").textContent = ""; $("pass").value = ""; if (!$("login").open) $("login").showModal(); }
$("sign").onclick = async () => { if (!S.me.admin) return askLogin(false); await api("/logout", { json: {} }); start(); toast("Signed out"); };
$("lgo").onclick = async (e) => { e.preventDefault(); try { await api("/login", { json: { password: $("pass").value } }); $("login").close(); await start(); toast("Signed in"); } catch (x) { $("lerr").textContent = x.message; } };
$("tgo").onclick = async (e) => { e.preventDefault(); try { await api("/train/lesson", { json: { question: $("tq").value, answer: $("ta").value } }); $("teach").close(); toast("Lesson saved"); } catch (x) { $("terr").textContent = x.message; } };

/* ---------- Training ---------- */
const tabs = [...document.querySelectorAll("[data-tab]")];
tabs.forEach((b) => { b.onclick = () => { tabs.forEach((x) => { x.ariaSelected = String(x === b); $("tab-" + x.dataset.tab).hidden = x !== b; }); if (b.dataset.tab === "model") loadModels(); if (b.dataset.tab === "known") loadTrain(); }; });
const KIND = { lesson: "Lesson", glossary: "Word list", document: "Document", page: "Web page" };
let pollT;
async function loadTrain(first) {
  let t; try { t = await api("/train"); } catch (e) { return toast(e.message); }
  if (first) { $("ptext").value = t.instructions; $("mname").value = t.model; $("temp").hidden = !t.temporary; }
  $("klist").replaceChildren(...t.sources.map((s) => {
    const info = s.status === "reading" ? "Reading…" : s.status === "failed" ? "Failed: " + s.detail : s.kind === "lesson" ? "" : s.kind === "glossary" ? `, ${s.n} words` : `, ${s.n} passages`;
    const wrap = el("div"), peek = el("div", { className: "peek", hidden: true });
    wrap.append(el("div", { className: "src" },
      el("button", { type: "button", onclick: async () => { if (!peek.hidden) return void (peek.hidden = true); try { peek.textContent = (await api("/train/source/" + s.id)).map((c) => c.body).join("\n\n") || "Empty"; peek.hidden = false; } catch (e) { toast(e.message); } } },
        el("b", { textContent: s.title }), el("small", { textContent: s.status === "ready" ? KIND[s.kind] + info : info })),
      iconBtn("bin", "Delete " + s.title, async () => { if (confirm(`Delete “${s.title}” from the training?`)) { await api("/train/source/" + s.id, { method: "DELETE" }).catch((e) => toast(e.message)); loadTrain(); } })), peek);
    return wrap;
  }));
  if (!t.sources.length) $("klist").append(el("p", { textContent: "Nothing taught yet. Start with a lesson or a document under Teach." }));
  clearTimeout(pollT);
  if ($("tpanel").open && t.sources.some((s) => s.status === "reading")) pollT = setTimeout(loadTrain, 2500);
}
$("train").onclick = () => { if (phone()) side(false); $("tpanel").showModal(); loadTrain(true); };
const act = (id, fn) => { $(id).onclick = async () => { $(id).disabled = true; try { await fn(); loadTrain(); } catch (e) { toast(e.message); } $(id).disabled = false; }; };
act("lsave", async () => { await api("/train/lesson", { json: { question: $("lq").value, answer: $("la").value } }); $("lq").value = $("la").value = ""; toast("Lesson saved"); });
act("wsave", async () => { const r = await api("/train/words", { json: { title: $("wname").value, text: $("wtext").value } }); $("wname").value = $("wtext").value = ""; toast(`${r.added} words saved`); });
act("uadd", async () => { await api("/train/url", { json: { url: $("uurl").value } }); $("uurl").value = ""; tabs[1].click(); });
act("psave", async () => { await api("/train/instructions", { json: { text: $("ptext").value } }); toast("Personality saved"); });
act("msave", async () => { const r = await api("/train/model", { json: { model: $("mname").value } }); $("mname").value = r.model; toast("Model saved"); });
$("dadd").onclick = () => $("dpick").click();
$("dpick").onchange = async (e) => { const fs = [...e.target.files]; e.target.value = ""; tabs[1].click(); for (const f of fs) { const d = new FormData(); d.append("file", f); try { await api("/train/file", { method: "POST", body: d }); } catch (x) { toast(x.message); } loadTrain(); } };
$("rgo").onclick = () => $("rpick").click();
$("rpick").onchange = async (e) => { const d = new FormData(); d.append("file", e.target.files[0]); e.target.value = ""; try { const r = await api("/train/restore", { method: "POST", body: d }); toast(`Restored ${r.added} items`); loadTrain(true); } catch (x) { toast(x.message); } };
let testT; $("ktest").oninput = (e) => { clearTimeout(testT); testT = setTimeout(async () => { const q = e.target.value.trim(); const r = q ? await api("/train/search?q=" + encodeURIComponent(q)).catch(() => []) : []; $("kres").replaceChildren(...r.map((x) => el("div", { className: "peek", textContent: x.title + "\n" + x.body })), ...(q && !r.length ? [el("p", { textContent: "Nothing found for this." })] : [])); }, 300); };
let got = false;
async function loadModels() { if (got) return; try { const m = await api("/train/models"); got = true; $("mlist").replaceChildren(...m.map((x) => el("option", { value: x }))); $("mnote").textContent = `Your key can use ${m.length} models. Clear the box to see them all.`; } catch (e) { $("mnote").textContent = e.message; } }

/* ---------- Start ---------- */
const IDEAS = [     // title and message, in English and in Kinyarwanda
  ["Which apps do you have?", "Which apps do you have, and what is each one for?", "Ufite izihe porogaramu?", "Ufite izihe porogaramu, kandi buri imwe imara iki?"],
  ["Solve a circuit", "A 12 V battery feeds a red LED through a 470 Ω resistor. Solve the circuit step by step and let me open it in the simulator.",
    "Kemura circuit", "Bateri ya 12 V icanira LED itukura inyuze muri resistor ya 470 Ω. Kemura iyi circuit intambwe ku yindi, unyereke uko nayifungura muri simulator."],
  ["Integrate x² sin x, with every step", "Integrate x^2 * sin(x) and show every step.", "Kora intégrale ya x² sin x, intambwe zose", "Integrate x^2 * sin(x) and show every step."],
  ["Translate science into Ikiyando", "What are the Ikiyando words for voltage, mineral and matrix? Use each one in a short sentence.",
    "Hindura ubumenyi mu Kiyando", "Amagambo y'Ikiyando ya voltage, mineral na matrix ni ayahe? Koresha buri rimwe mu nteruro ngufi."],
  ["Make a beat", "Make a 4-bar beat at 100 BPM with drums, a bass line, chords on the inanga and a melody.", "Kora beat", "Kora beat ya bar 4 kuri BPM 100 irimo ingoma, bass, chords z'inanga n'injyana."],
  ["Make a business plan in Word", "Make a Word document: a two-page business plan for a small bakery in Musanze. Ask me nothing, use sensible examples and mark them as examples.",
    "Kora umushinga w'ubucuruzi muri Word", "Kora dosiye ya Word: umushinga w'ubucuruzi wa paji ebyiri w'iduka rito rikora imigati i Musanze. Ntumbaze ikintu, koresha ingero zumvikana kandi uzigaragaze nk'ingero."],
  ["Find today’s news from Rwanda", "Search the web for today’s most important news from Rwanda and summarise it with links.", "Shaka amakuru y'u Rwanda y'uyu munsi", "Shaka kuri interineti amakuru akomeye y'u Rwanda y'uyu munsi uyavuge mu ncamake, ushyireho n'imiyoboro."],
];
function drawIdeas() { const k = BwiLang.rw() ? 2 : 0; $("ideas").replaceChildren(...IDEAS.map((x) => el("button", { type: "button", textContent: x[k], onclick: () => { box.value = x[k + 1]; grow(); box.focus(); } }))); }
drawIdeas();
async function start() {
  const asked = new URLSearchParams(location.search);     // from the help of another app: /?ask=... or /?tool=calculator
  try { S.me = await api("/me"); } catch (e) { return toast(e.message); }
  document.title = S.me.name; document.querySelector("[data-name]").textContent = S.me.name;
  BwiLab.account(S.me.user); $("account").hidden = !!SHARED || !!S.me.locked;
  $("train").hidden = $("learn").hidden = !S.me.admin; $("sign").lastElementChild.textContent = S.me.admin ? "Sign out" : "Owner sign-in";
  $("forgets").hidden = !S.me.temporary || !!SHARED;
  if (S.me.locked) { if (!SHARED) fresh(); return askLogin(true); }
  if (SHARED) return openShared();
  try { S.tools = await api("/apps"); drawTools(); } catch (e) { toast(e.message); }
  loadList();
  const id = location.hash.slice(1);
  if (id) open(id); else fresh();
  if (asked.has("ask")) { box.value = asked.get("ask").slice(0, 2000); grow(); box.focus(); }
  if (tool(asked.get("tool"))) openTool(asked.get("tool"));
}
S.msgs = [];
addEventListener("bwilang", tongue);
document.body.classList.add("empty");
document.body.classList.toggle("shared", !!SHARED);
if (SHARED) document.body.classList.add("closed"); else side(!phone() && store.get("side") !== "0");
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
start();
