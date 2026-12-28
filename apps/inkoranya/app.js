"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter((k) => k != null && k !== "")); return e; };
const S = { part: "words", letter: "A", from: 0, turn: 0 };
async function get(what, q) {
  const r = await fetch(`api/${what}?` + new URLSearchParams(q)).catch(() => { throw new Error("No connection to the server. Check your internet."); });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || "The server did not answer properly. Try again.");
  return j;
}
const raw = (e) => { e.dataset.raw = ""; return e; };       // words of the dictionary, which the Kinyarwanda interface must not change
const nothing = (t) => el("p", { className: "empty", textContent: t });

function row(w) {
  const both = [w.rw.join(", "), w.rn.length ? "Kirundi: " + w.rn.join(", ") : ""].filter(Boolean).join(". ");
  const b = el("button", { type: "button", className: "word", onclick: () => card(w.id) }, el("div", {}, raw(el("b", { textContent: w.en })), el("small", { textContent: w.field })), raw(el("i", { textContent: w.ky })), raw(el("span", { textContent: both })));
  return b;
}
async function words(add) {
  const turn = ++S.turn, q = $("q").value.trim();
  if (!add) S.from = 0;
  if (!$("list").children.length) $("count").textContent = "Loading…";       // the first time, the server builds the dictionary
  try {
    const r = await get("search", { q, field: $("field").value, only: $("only").checked ? 1 : 0, letter: q ? "" : S.letter, from: S.from });
    if (turn !== S.turn) return;
    if (!add) $("list").replaceChildren();
    $("list").append(...r.rows.map(row));
    S.from += r.rows.length;
    $("count").textContent = r.total.toLocaleString("en") + (r.total === 1 ? " word" : " words");
    if (!r.total) { $("count").textContent = ""; $("list").append(nothing("This word is not in the dictionary. Try a shorter word, or another language.")); }
    $("more").hidden = S.from >= r.total;
  } catch (e) { if (turn === S.turn) { $("list").replaceChildren(nothing(e.message)); $("more").hidden = true; $("count").textContent = ""; } }
}
async function book() {
  const turn = ++S.turn, q = $("q").value.trim(), part = S.part;
  try {
    const rows = await get("book", { part, q });
    if (turn !== S.turn) return;
    $("more").hidden = true;
    $("count").textContent = part === "sentences" && !q ? "Write a word above to find sentences with it." : `${rows.length} ` + (part === "rules" ? "rules" : part === "proverbs" ? "proverbs" : "sentences");
    $("list").replaceChildren(...rows.map((r) => raw((() => {
      if (part === "rules") {
        const t = r.rows.length ? el("div", { className: "wide" }, el("table", {}, el("tr", {}, ...r.cols.map((c) => el("th", { textContent: c }))), ...r.rows.map((x) => el("tr", {}, ...x.map((c) => el("td", { textContent: c })))))) : null;
        return el("article", {}, el("h2", { textContent: `${r.code}. ${r.title}` }), el("p", { textContent: r.en }), r.rw ? el("p", { className: "rw", textContent: r.rw }) : null, t, ...r.notes.map((n) => el("p", { textContent: n })));
      }
      if (part === "proverbs") return el("article", {}, el("h2", { textContent: r.rw }), r.meaning ? el("p", { className: "rw", textContent: r.meaning }) : null, r.en ? el("p", { textContent: r.en }) : null);
      return el("article", {}, el("p", { textContent: r.en }), el("p", { className: "rw", textContent: r.ky }), r.rn && r.rn !== r.ky ? el("p", { textContent: "Kirundi: " + r.rn }) : null);
    })())));
    if (!rows.length) { $("list").append(nothing("Nothing has these words.")); $("count").textContent = ""; }
  } catch (e) { if (turn === S.turn) $("list").replaceChildren(nothing(e.message)); }
}
async function card(id) {
  let w; try { w = await get("word", { id }); } catch (e) { return void ($("count").textContent = e.message); }
  const line = (name, text, cls) => text ? [el("dt", { textContent: name }), raw(el("dd", { textContent: text, className: cls || "" }))] : [];
  const back = [...w.rw, ...w.rn][0];
  $("entry").replaceChildren(raw(el("h2", { textContent: w.en })), el("small", { textContent: w.field }), el("dl", {},
    ...line("Ikiyando, approved", w.ky, "ky"), ...line("Plural", w.ky && w.plural), ...line("Noun class", w.cls && `${w.cls}: ${w.class}`),
    ...line("Everyday Kinyarwanda", w.rw.join(", ")), ...line("Kirundi", w.rn.join(", ")),
    ...line("Proposed Ikiyando, not decided yet", w.proposed.map((p) => p.word + (p.def ? ` (${p.def})` : "")).join("; ")),
    ...(w.sentences.length ? [el("dt", { textContent: "Sentences" }), ...w.sentences.map((s) => el("dd", { textContent: `${s.en} ${s.ky}` }))] : [])),
    el("div", { className: "acts" }, el("button", { type: "button", className: "main", textContent: "Close", onclick: () => $("card").close() }),
      el("button", { type: "button", textContent: "Copy", onclick: (e) => { navigator.clipboard?.writeText([w.en, w.ky, w.rw.join(", "), w.rn.join(", ")].filter(Boolean).join(" = ")).then(() => { e.target.textContent = "Copied"; }, () => {}); } }),
      back ? el("button", { type: "button", textContent: "Find words with this meaning", onclick: () => { $("card").close(); $("q").value = w.ky || back; show("words"); } }) : null,
      parent !== window ? el("button", { type: "button", textContent: "Ask Bwiyando AI", onclick: () => { $("card").close(); parent.postMessage({ ask: `Explain the word “${w.en}”${w.ky ? ` (${w.ky})` : ""} and use it in three sentences, in English and Kinyarwanda.` }, location.origin); } }) : null));
  $("card").showModal();
}
const draw = () => S.part === "words" ? words() : book();
function show(part) {
  S.part = part;
  document.querySelectorAll("[data-part]").forEach((b) => b.setAttribute("aria-selected", b.dataset.part === part));
  $("tools").hidden = part !== "words"; $("list").replaceChildren(); $("count").textContent = "";
  draw();
}
let wait;
$("q").oninput = () => { clearTimeout(wait); wait = setTimeout(draw, 250); };
$("find").onsubmit = (e) => { e.preventDefault(); clearTimeout(wait); draw(); $("q").blur(); };
$("parts").onclick = (e) => { const p = e.target.dataset.part; if (p) show(p); };
$("field").onchange = $("only").onchange = () => words();
$("more").onclick = () => words(true);
$("card").onclick = (e) => { if (e.target === $("card")) $("card").close(); };
$("letters").append(..."ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("").map((l) => { const b = el("button", { type: "button", textContent: l, onclick: () => {
  S.letter = S.letter === l ? "" : l; $("q").value = ""; $("letters").querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x.textContent === S.letter)); words(); } }); b.setAttribute("aria-pressed", l === S.letter); return b; }));
get("about", {}).then((a) => $("field").append(...a.fields.map(([f, n]) => el("option", { value: f, textContent: `${f} (${n.toLocaleString("en")})` })))).catch(() => {});
const start = new URLSearchParams(location.search).get("q");
if (start) $("q").value = start;
if (!parent || parent === window) document.documentElement.dataset.theme = matchMedia("(prefers-color-scheme:dark)").matches ? "dark" : "";
draw();
