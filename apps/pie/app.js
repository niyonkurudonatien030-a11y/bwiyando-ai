"use strict";
// Everything from the server is inserted as text, never as HTML.
const API = new URL("api/v1/", location.href.replace(/[#?].*$/, "").replace(/\/?$/, "/"));
const $ = (s) => document.querySelector(s);
const el = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; };
const store = { get(k) { try { return localStorage.getItem(k); } catch { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch { /* private mode */ } } };
let learner = store.get("pie-learner");
if (!learner) { learner = [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, "0")).join(""); store.set("pie-learner", learner); }

async function api(path, body) {
  const r = await fetch(new URL(path, API), body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : undefined);
  const data = await r.json().catch(() => ({ error: "No answer from the server" }));
  if (!r.ok) throw new Error(data.error || `Request failed (${r.status})`);
  return data;
}

const WORDS = /\b(int|float|double|char|void|for|while|if|else|return|def|class|import|from|const|let|var|function|struct|public|private|SELECT|FROM|WHERE|CREATE|TABLE|INSERT|INTO|JOIN|ORDER|GROUP|BY)\b/;
const TOKEN = new RegExp(`("(?:\\\\.|[^"\\\\\\n])*"|'(?:\\\\.|[^'\\\\\\n])*')|(//.*|--.*|^\\s*#(?!include).*|/\\*[\\s\\S]*?\\*/)|${WORDS.source}`, "gm");
function codeBlock(code) {
  const box = el("div"), pre = el("pre"), copy = el("button", "Copy");
  let at = 0;
  for (const m of code.matchAll(TOKEN)) {
    pre.append(code.slice(at, m.index), el("span", m[0], m[1] ? "s" : m[2] ? "c" : "k"));
    at = m.index + m[0].length;
  }
  pre.append(code.slice(at));
  copy.onclick = async () => { try { await navigator.clipboard.writeText(code); copy.textContent = "Copied"; } catch { copy.textContent = "Select the text to copy"; } };
  box.append(pre, copy);
  return box;
}

async function download(project) {
  const r = await fetch(new URL("projects/download", API), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(project) });
  if (!r.ok) return;
  const a = el("a"); a.href = URL.createObjectURL(await r.blob()); a.download = `${project.kind}-project.zip`; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function show(a) {
  const out = el("div", undefined, "card");
  out.append(el("p", a.reply));
  if (a.note) out.append(el("p", a.note, "style"));
  if (a.code) out.append(codeBlock(a.code));
  if (a.files) {
    for (const [name, text] of Object.entries(a.files)) { const d = el("details"); d.append(el("summary", name), codeBlock(text)); out.append(d); }
    const b = el("button", "Download project (ZIP)", "primary"); b.onclick = () => download(a.project); out.append(b);
  }
  const labels = { generated: "Generated", parsed: "Parsed", syntax_validated: "Syntax checked", compiled: "Compiled", executed: "Executed", tests_passed: "Output matched" };
  const row = el("p");
  for (const [k, label] of Object.entries(labels)) {
    const v = a.status && a.status[k];
    if (v !== null && v !== undefined && !(k === "generated" && !v)) row.append(el("span", `${label}: ${v ? "yes" : "no"}`, `badge ${v ? "yes" : "no"}`));
  }
  out.append(row);
  if (a.output) out.append(el("strong", "Program output"), el("pre", a.output));
  if (a.stdin) out.append(el("strong", "Sample input"), el("pre", a.stdin));
  for (const f of a.findings || []) out.append(el("p", `${f.level}${f.line ? `, line ${f.line}` : ""}: ${f.message} ${f.hint || ""}`, f.level));
  if ((a.explanation || []).length) {
    const d = el("details"); d.open = a.intent === "explain"; d.append(el("summary", "Line by line"));
    for (const x of a.explanation) d.append(el("p", `${x.line}. ${x.code}: ${x.meaning}`));
    out.append(d);
  }
  if (a.tests && a.tests.code) { const d = el("details"); d.append(el("summary", "Test skeleton"), codeBlock(a.tests.code)); out.append(d); }
  for (const r of a.related || []) { const b = el("button", r.title); b.onclick = () => openExample(r.id, out); out.append(b); }
  return out;
}

async function openExample(id, where) {
  const e = await api(`examples/${id}`);
  where.append(el("h3", e.title), el("p", e.description), codeBlock(e.code));
}

$("#send").onclick = async () => {
  const message = $("#message").value.trim() || ($("#code").value.trim() ? "debug this" : "");
  if (!message) return;
  $("#send").disabled = true;
  try {
    $("#answer").replaceChildren(show(await api("chat", { message, code: $("#code").value, language: $("#language").value || null, run: $("#run").checked })));
  } catch (e) {
    $("#answer").replaceChildren(el("p", e.message, "error"));
  } finally {
    $("#send").disabled = false;
  }
};

let timer;
$("#q").oninput = () => { clearTimeout(timer); timer = setTimeout(search, 300); };
async function search() {
  const data = await api(`knowledge/search?q=${encodeURIComponent($("#q").value)}`);
  $("#results").replaceChildren(...data.results.map((r) => {
    const card = el("div", undefined, "card"), b = el("button", `${r.title} (${r.language}, ${r.difficulty})`);
    b.onclick = () => { b.disabled = true; openExample(r.id, card); };
    card.append(b); return card;
  }));
  if (!data.results.length) $("#results").append(el("p", "Nothing found. Try another word."));
}

async function academy() {
  const [{ courses }, { exercises }, progress] = await Promise.all([api("courses"), api("exercises"), api(`progress?learner=${learner}`)]);
  const box = $("#courses"); box.replaceChildren();
  for (const n of progress.recommended) box.append(el("p", `Next for you: ${n.title} (${n.course})`));
  for (const c of courses) {
    const d = el("details", undefined, "card"), done = progress.courses[c.id];
    d.append(el("summary", `${c.title}: ${done.completed}/${done.total}`));
    d.ontoggle = async () => {
      if (!d.open || d.dataset.loaded) return;
      d.dataset.loaded = "1";
      const course = await api(`courses/${c.id}`);
      for (const l of course.lessons) {
        const b = el("button", progress.completed_lessons.includes(l.id) ? "Done" : "Mark as done");
        b.onclick = async () => { await api("progress/lesson", { learner, lesson: l.id }); b.textContent = "Done"; };
        d.append(el("h3", l.title), el("p", l.summary), codeBlock(l.content), b);
      }
      for (const x of exercises.filter((x) => x.language === c.language)) {
        const area = el("textarea"), go = el("button", "Check my answer", "primary"), say = el("p");
        area.rows = 6; area.value = x.starter_code; area.setAttribute("aria-label", x.title); area.spellcheck = false;
        go.onclick = async () => {
          const r = await api(`exercises/${x.id}/submit`, { learner, code: area.value });
          say.textContent = `${r.graded ? `Score ${r.score}. ` : ""}${r.feedback.join(" ")}`;
        };
        d.append(el("h3", `Exercise: ${x.title}`), el("p", x.prompt), area, go, say);
      }
    };
    box.append(d);
  }
}

for (const b of document.querySelectorAll("nav button")) {
  b.onclick = () => {
    for (const other of document.querySelectorAll("nav button")) other.setAttribute("aria-pressed", String(other === b));
    for (const s of document.querySelectorAll("main > section")) s.hidden = s.id !== b.dataset.tab;
    if (b.dataset.tab === "learn") academy();
    if (b.dataset.tab === "search") search();
  };
}
