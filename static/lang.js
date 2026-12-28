/* Kinyarwanda for Bwiyando AI and its tools. The words are in rw.json: "English": "Kinyarwanda".
   Correct or add a line there and it changes everywhere. # in a line stands for any number, * for any words.
   Only the buttons and texts of the app are changed. Chats, documents, code and names stay as people wrote them. */
(() => {
  "use strict";
  const LEAVE = "script,style,pre,code,textarea,.md,.say,.code,[contenteditable=true],[data-raw],.paper,#grid,.chat>button:first-child,#bwihelp,.katex,.peek";
  const WHERE = ["placeholder", "title", "aria-label"], NUMBER = /\d[\d,.:/-]*\d|\d/g;
  let on = false, words = null, forms = [], eye = null;
  const before = new Map();       // what we changed, to bring the English back
  const stored = () => { try { return localStorage.getItem("lang") === "rw"; } catch { return false; } };
  const quote = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  function find(t) {
    if (words[t]) return words[t];
    const n = t.match(NUMBER);
    if (n) { const s = words[t.replace(NUMBER, "#")]; if (s) { let i = 0; return s.replace(/#/g, () => n[i++] ?? ""); } }
    for (const [re, en, rw] of forms) {
      const m = re.exec(t); if (!m) continue;
      const marks = en.match(/[*#]/g), texts = [], digits = [];
      marks.forEach((k, i) => (k === "*" ? texts : digits).push(m[i + 1]));
      return rw.replace(/[*#]/g, (k) => (k === "*" ? texts : digits).shift() ?? "");
    }
    return null;
  }
  function text(node) {
    const raw = node.data, t = raw.trim().replace(/\s+/g, " ");
    if (t.length < 2 || t.length > 900 || !/[A-Za-z]/.test(t) || node.parentElement?.closest(LEAVE)) return;
    const r = find(t); if (!r || r === t) return;
    before.set(node, [raw, null]); node.data = raw.replace(raw.trim(), () => r);
  }
  function marks(e) {
    if (e.closest(".md,[data-raw],#bwihelp")) return;
    for (const a of WHERE) { const v = e.getAttribute(a), r = v && find(v.trim()); if (r && r !== v) { const old = before.get(e) || [null, {}]; if (!(a in old[1])) old[1][a] = v; before.set(e, old); e.setAttribute(a, r); } }
  }
  function walk(root) {
    if (root.nodeType === 3) return text(root);
    if (root.nodeType !== 1 || root.matches("script,style")) return;
    marks(root); root.querySelectorAll("[placeholder],[title],[aria-label]").forEach(marks);
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); const all = []; while (w.nextNode()) all.push(w.currentNode); all.forEach(text);
  }
  async function start() {
    if (!words) { try { words = await (await fetch("/static/rw.json")).json(); } catch { return; }
      forms = Object.entries(words).filter(([en]) => en.includes("*")).map(([en, rw]) => [new RegExp("^" + quote(en).replace(/\\\*/g, "(.+?)").replace(/#/g, "(\\d[\\d,.:/-]*\\d|\\d)") + "$"), en, rw]); }
    on = true; document.documentElement.lang = "rw"; walk(document.body); dispatchEvent(new Event("bwilang"));
    eye = new MutationObserver((list) => { eye.takeRecords(); eye.disconnect(); for (const m of list) { if (m.type === "childList") m.addedNodes.forEach((n) => n.isConnected && walk(n)); else if (m.type === "characterData") text(m.target); else marks(m.target); } watch(); });
    watch();
  }
  const watch = () => eye.observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: WHERE });
  function stop() {
    on = false; eye?.disconnect(); document.documentElement.lang = "en";
    for (const [n, [raw, at]] of before) { if (raw !== null) n.data = raw; else for (const a in at) n.setAttribute(a, at[a]); }
    before.clear(); dispatchEvent(new Event("bwilang"));
  }
  const t = (s) => (on && words && find(String(s))) || s;
  for (const k of ["confirm", "alert", "prompt"]) { const f = window[k].bind(window); window[k] = (m, ...x) => f(t(m), ...x); }
  window.BwiLang = { t, rw: () => on, set(l) { try { localStorage.setItem("lang", l); } catch { /* private window */ } if ((l === "rw") !== on) l === "rw" ? start() : stop(); } };
  addEventListener("storage", (e) => { if (e.key === "lang" && stored() !== on) stored() ? start() : stop(); });
  const go = () => { if (stored()) start(); };
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", go) : go();
})();
