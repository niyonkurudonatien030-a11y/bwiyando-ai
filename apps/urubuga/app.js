/* Urubuga inside Bwiyando AI: search the web and read pages as plain text.
   The desktop version (Python and Qt) is the full browser. */
"use strict";
const $ = (id) => document.getElementById(id), page = $("page");
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const keep = { get(k) { try { return JSON.parse(localStorage.getItem("urubuga:" + k)) || []; } catch { return []; } }, set(k, v) { try { localStorage.setItem("urubuga:" + k, JSON.stringify(v)); } catch {} } };
const COLOURS = ["blue", "green", "red", "orange", "gold"];
const START = [["https://en.wikipedia.org/wiki/Rwanda", "Wikipedia: Rwanda"], ["https://en.wikipedia.org/wiki/Burundi", "Wikipedia: Burundi"], ["https://developer.mozilla.org/en-US/docs/Web/HTML", "MDN: HTML"], ["https://www.ur.ac.rw", "University of Rwanda"]];
const past = []; let now = null, turn = 0;

/** The rule of the desktop browser: is it an address, or words to search for? */
function isAddress(t) {
  if (/^https?:\/\//i.test(t)) return true;
  if (/\s/.test(t)) return false;
  const host = t.split(/[/:?#]/)[0];
  return !host.includes("@") && !host.includes("..") && /\.(\p{L}{2,}|xn--[a-z0-9-]+)$/iu.test(host);
}
async function post(what, body) {
  let r; try { r = await fetch("api/" + what, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); }
  catch { throw new Error("No connection to the server. Check your internet."); }
  const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || "The server did not answer properly. Try again."); return j;
}
function tiles(list) { return el("div", { className: "tiles" }, ...list.map(([url, title], i) => { const b = el("button", { type: "button", textContent: title, title: url, onclick: () => go(url) }); b.style.setProperty("--c", `var(--${COLOURS[i % 5]})`); return b; })); }
function home() {
  $("address").value = "";
  const marks = keep.get("marks"), old = keep.get("history").slice(0, 8);
  page.replaceChildren(el("h1", { textContent: "Urubuga" }), tiles([...marks, ...START].slice(0, 12)));
  if (old.length) page.append(el("h2", { textContent: "Read before" }), tiles(old), el("p"), el("div", { className: "acts" }, el("button", { type: "button", textContent: "Clear history", onclick: () => { keep.set("history", []); home(); } })));
  page.append(el("h2", { textContent: "On a computer" }), el("p", { className: "soft" }, "Urubuga is also a full desktop browser with tabs, videos and sign-in. It needs Python and PyQt6. ", el("a", { href: "desktop", textContent: "Download browser.py" })));
}
function results(q, list) {
  $("address").value = q;
  page.replaceChildren(el("h1", { textContent: q }), ...list.map((x) => el("div", { className: "hit" }, el("button", { type: "button", textContent: x.title, onclick: () => go(x.url) }), el("small", { textContent: x.url.replace(/^https?:\/\//, "").slice(0, 90) }), el("p", { textContent: x.text }))));
}
function article(p) {
  $("address").value = p.url;
  const marks = keep.get("marks"), saved = marks.some((m) => m[0] === p.url), ask = (t) => parent.postMessage({ ask: t }, location.origin);
  const acts = el("div", { className: "acts" }, el("a", { href: /^https?:/i.test(p.url) ? p.url : "#", target: "_blank", rel: "noopener noreferrer", textContent: "Open the original" }),
    el("button", { type: "button", textContent: saved ? "Remove bookmark" : "Bookmark", onclick: () => { keep.set("marks", saved ? marks.filter((m) => m[0] !== p.url) : [[p.url, p.title], ...marks].slice(0, 40)); article(p); } }));
  if (parent !== window) acts.append(el("button", { type: "button", textContent: "Ask Bwiyando AI about it", onclick: () => ask(`Read this page and explain the main points simply: ${p.url}`) }));
  const body = []; let list = null;
  for (const line of p.text.split("\n")) {
    if (line.startsWith("- ")) { if (!list) body.push(list = el("ul")); list.append(el("li", { textContent: line.slice(2) })); continue; }
    list = null; if (!line.trim()) continue;
    if (line.startsWith("## ")) { if (line.slice(3) !== p.title) body.push(el("h2", { textContent: line.slice(3) })); } else body.push(el("p", { textContent: line }));
  }
  page.replaceChildren(el("h1", { textContent: p.title }), acts, ...body);
  keep.set("history", [[p.url, p.title], ...keep.get("history").filter((h) => h[0] !== p.url)].slice(0, 60));
}
async function go(text, back) {
  text = text.trim(); const mine = ++turn;
  if (!back && now !== null) past.push(now);
  now = text; $("back").disabled = !past.length; scrollTo(0, 0);
  if (!text) return home();
  $("address").value = text; page.replaceChildren(el("p", { className: "soft", textContent: "Opening…" }));
  try {
    const url = isAddress(text), r = await post(url ? "read" : "search", url ? { url: text } : { q: text });
    if (mine === turn) url ? article(r) : results(text, r);
  } catch (e) {
    if (mine !== turn) return;
    page.replaceChildren(el("h1", { textContent: "This did not open" }), el("p", { textContent: e.message }));
    if (isAddress(text)) page.append(el("div", { className: "acts" }, el("a", { href: /^https?:/i.test(text) ? text : "https://" + text, target: "_blank", rel: "noopener noreferrer", textContent: "Open the original" })));
  }
}
$("bar").onsubmit = (e) => { e.preventDefault(); $("address").blur(); if ($("address").value.trim()) go($("address").value); };
$("home").onclick = () => go("");
$("back").onclick = () => { if (past.length) go(past.pop(), true); };
go("");
