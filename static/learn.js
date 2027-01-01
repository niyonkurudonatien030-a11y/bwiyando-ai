"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter((k) => k != null)); return e; };
const store = { get: (k) => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch {} } };
let S;

async function api(path, json) {
  const r = await fetch("/api/learn" + path, json ? { method: "POST", headers: { "Content-Type": "application/json", "X-Requested-With": "fetch" }, body: JSON.stringify(json) } : {});
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(r.status === 403 ? "Sign in as the owner on the chat page first (Owner sign-in)." : j.error || "The server did not answer. Try again.");
  return j;
}
const say = (t) => { $("msg").textContent = t; };
const run = async (fn) => { try { await fn(); } catch (e) { say(e.message); alert(e.message); } };

function card(r) {
  const answer = el("textarea", { rows: 4, value: r.answer || r.suggestion || "" });
  answer.setAttribute("aria-label", "Answer");
  const btn = (text, fn, main) => el("button", { type: "button", className: main ? "btn main" : "btn", textContent: text, onclick: () => run(fn) });
  return el("div", { className: "card" }, el("b", { textContent: r.question }),
    el("div", {}, el("small", { textContent: `${r.origin === "model" ? "Model draft. Check it." : r.bad ? "Rated wrong." : "Rated good."}${r.alike > 1 ? ` Asked ${r.alike} ways.` : ""}${r.suggestion && !r.answer ? " Suggested from a similar answer." : ""}` })),
    r.bad ? el("details", {}, el("summary", { textContent: "The answer they disliked" }), el("p", { textContent: r.bad })) : null,
    answer,
    el("div", { className: "bar" },
      btn("Approve", async () => { await api("/" + r.id, { action: "approve", answer: answer.value }); await load(); }, true),
      btn("Reject", async () => { await api("/" + r.id, { action: "reject" }); await load(); }),
      S.model ? btn("Draft with Gemini", async () => { say("Asking the model…"); answer.value = (await api(`/${r.id}/draft`, {})).answer; say(""); }) : null));
}

async function load() {
  S = await api("");
  $("page").hidden = false; say("");
  const c = S.counts;
  $("counts").textContent = `${c.waiting} waiting · ${c.approved} learned (${c.by_you} written by you)`;
  for (const kind of ["day", "week", "month"]) {
    $(kind).replaceChildren(...S.plan[kind].map((t) => el("label", { className: "task" },
      el("input", { type: "checkbox", checked: t.done, onchange: (e) => run(async () => { await api("/plan", { kind, task: t.id, done: e.target.checked }); t.done = e.target.checked; }) }),
      el("span", { textContent: t.text }))));
  }
  $("waiting").replaceChildren(...(S.waiting.length ? S.waiting.map(card) : [el("p", { textContent: "Nothing is waiting." })]));
  $("approved").replaceChildren(...S.approved.map((r) => el("details", { className: "card" }, el("summary", { textContent: `${r.question} (👍 ${r.up} 👎 ${r.down})` }),
    el("p", { textContent: r.answer }), el("button", { type: "button", className: "btn", textContent: "Stop using this", onclick: () => run(async () => { await api("/" + r.id, { action: "reject" }); await load(); }) }))));
}

$("teach").onclick = () => run(async () => { await api("/teach", { question: $("q").value, answer: $("a").value }); $("q").value = $("a").value = ""; await load(); });
$("teachmany").onclick = () => run(async () => { const r = await api("/teach", { many: $("many").value }); $("many").value = ""; await load(); say(`${r.added} saved`); });

// reminders
const at = () => $("at").value || "19:00";
$("at").value = store.get("learnAt") || "19:00";
const link = () => { $("ics").href = "/api/learn/reminders.ics?at=" + at(); };
$("at").onchange = () => { store.set("learnAt", at()); link(); };
link();
async function notify(text) {
  const reg = "serviceWorker" in navigator && await navigator.serviceWorker.getRegistration("/");
  if (reg) return reg.showNotification("Bwiyando AI", { body: text, icon: "/static/icon-192.png", tag: "learning", data: "/static/learn.html" });
  new Notification("Bwiyando AI", { body: text });
}
$("notify").onclick = () => run(async () => {
  if (!("Notification" in window)) throw new Error("This browser has no notifications. Use the calendar button.");
  if (await Notification.requestPermission() !== "granted") throw new Error("Notifications are blocked for this site.");
  store.set("learnNotify", "1");
  if ("serviceWorker" in navigator) await navigator.serviceWorker.register("/sw.js");
  await notify("Notifications are on. Keep this page open.");
});
setInterval(() => {
  const now = new Date(), day = now.toDateString(), hm = now.toTimeString().slice(0, 5);
  if (store.get("learnNotify") !== "1" || window.Notification?.permission !== "granted" || hm < at() || store.get("learnLast") === day || !S) return;
  const left = S.plan.day.filter((t) => !t.done).length;
  store.set("learnLast", day);
  if (left) notify(`${left} tasks left today, ${S.counts.waiting} answers waiting.`).catch(() => {});
}, 30000);

run(load);
