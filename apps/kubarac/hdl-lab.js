/* Kubara HDL Lab (since v0.11). Presentation only: every result comes from /api/hdl/*, which
   calls kubara.hdl -- the same modules the CLI and the test-suite exercise. Escaping is
   done here so waveform names/values from untrusted sources cannot inject markup. */
const K = (typeof KubaraCore !== "undefined") ? KubaraCore : require("./ui-core.js");

function esc(text) {
  return String(text === undefined || text === null ? "" : text)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
const $ = (id) => document.getElementById(id);

async function call(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" },
                                body: JSON.stringify(body || {}) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(path + " -> HTTP " + r.status + ": "
                             + JSON.stringify(data.detail || data).slice(0, 300));
  return data;
}
async function callGet(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error(path + " -> HTTP " + r.status);
  return r.json();
}
function request() {
  return { source: $("source").value, top: $("top").value.trim(),
           until: Number($("until").value) || 100000 };
}
function setVerdict(cls, text, extra) {
  $("verdict").innerHTML = '<span class="' + cls + '">' + esc(text) + "</span>"
    + (extra ? '<span>' + esc(extra) + "</span>" : "");
}

function showRun(data) {
  const lines = (data.log || []).map(([t, txt]) => "t=" + t + "  " + txt);
  $("log").textContent = lines.join("\n") || "(no $display output)";
  const rows = (data.assertions || []).map(a =>
    "<tr><td>" + a.t + "</td><td class=\"" + (a.ok ? "ok" : "bad") + "\">"
    + (a.ok ? "pass" : "FAIL") + "</td><td>" + esc(a.severity) + "</td><td>"
    + esc(a.message || "") + "</td></tr>");
  $("asserts").querySelector("tbody").innerHTML = rows.join("")
    || '<tr><td colspan="4">no assertions executed</td></tr>';
  const timing = Object.entries(data.timing || {}).slice(0, 12);
  $("timing").innerHTML = timing.map(([name, t]) =>
    '<div class="kv"><span>' + esc(name) + "</span><span>"
    + t.transitions + " edges" + (t.period ? ", period " + Math.round(t.period.min)
      + "-" + Math.round(t.period.max) : "") + "</span></div>").join("")
    || '<div class="kv"><span>no toggling activity</span><span>-</span></div>';
  $("wave").innerHTML = data.waveform_svg || "";
  $("vcd").textContent = (data.vcd || "").split("\n").slice(0, 40).join("\n");
}

async function runSim() {
  setVerdict("", "simulating ...", "the kernel runs in-process; no external simulator");
  try {
    const data = await call("api/hdl/sim", request());
    showRun(data);
    setVerdict(data.passed ? "ok" : "bad", data.passed ? "simulation passed" : "FAILED",
              data.status);
  } catch (err) { setVerdict("bad", err.message); }
}
async function parseOnly() {
  try {
    const data = await call("api/hdl/parse", request());
    $("parse").textContent = "top: " + data.top + "\nmodules: " + data.modules.join(", ")
      + "\ntimescale: " + (data.timescale || "(none declared)")
      + "\ninstances: " + data.instances + " (depths " + JSON.stringify(data.per_depth) + ")"
      + "\nsignals: " + data.signals
      + "\nwarnings:\n  " + (data.warnings.join("\n  ") || "none");
    setVerdict("ok", "parsed and elaborated", data.modules.length + " module(s)");
  } catch (err) {
    $("parse").textContent = String(err.message);
    setVerdict("bad", "parse refused", "see the report panel");
  }
}
async function loadExamples() {
  const data = await callGet("api/hdl/examples");
  $("example").innerHTML = (data.examples || []).map(e =>
    '<option value="' + esc(e.name) + '">' + esc(e.name) + " — " + esc(e.title) + "</option>")
    .join("");
  setVerdict("", data.count + " examples loaded from the repository", "each is self-checking");
}
async function loadSelected() {
  try {
    const data = await callGet("api/hdl/examples/" + encodeURIComponent($("example").value));
    $("source").value = data.source;
    setVerdict("ok", "loaded " + data.name, data.companion_cir ? "mixed-signal: has .cir template" : "");
  } catch (err) { setVerdict("bad", err.message); }
}
async function downloadVcd() {
  /* Re-run through /api/hdl/sim to fetch the *whole* VCD (the panel shows 40 header rows
     only); the download always comes from the same kernel call the run used. */
  try {
    const data = await call("api/hdl/sim", request());
    const a = document.createElement("a");
    const url = URL.createObjectURL(new Blob([data.vcd || ""], { type: "text/plain" }));
    a.href = url; a.download = "kubara-hdl.vcd"; a.click(); URL.revokeObjectURL(url);
    setVerdict("ok", "vcd downloaded", (data.vcd || "").length + " bytes");
  } catch (err) { setVerdict("bad", err.message); }
}
async function copyVcd() {
  try {
    const data = await call("api/hdl/sim", request());
    navigator.clipboard.writeText(data.vcd || "");
    setVerdict("ok", "vcd copied to clipboard", "");
  } catch (err) { setVerdict("bad", "clipboard refused: " + err.message); }
}

if (typeof window !== "undefined" && window.addEventListener) {
  window.addEventListener("DOMContentLoaded", () => {
    $("run").onclick = runSim;
    $("parsebtn").onclick = parseOnly;
    $("load").onclick = loadSelected;
    $("downloadvcd").onclick = downloadVcd;
    $("copyvcd").onclick = copyVcd;
    loadExamples().catch(err => setVerdict("bad", err.message));
  });
}
if (typeof module !== "undefined") module.exports = { runSim, parseOnly, loadExamples, esc };
