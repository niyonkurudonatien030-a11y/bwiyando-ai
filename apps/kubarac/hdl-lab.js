/* Kubara HDL Lab (since v0.11). Presentation only: every result comes from /api/hdl/*, which
   calls kubara.hdl -- the same modules the CLI and the test-suite exercise. Escaping is
   done here so waveform names/values from untrusted sources cannot inject markup. */
/* Kubara HDL Lab (since v0.11). Presentation only: every result comes from /api/hdl/*, which
   calls kubara.hdl -- the same modules the CLI and the test-suite exercise. Escaping is
   done centrally (ui-core.js) so waveform names/values from untrusted sources cannot inject markup.
   v0.16: the screen's own esc/call/callGet copy is gone; ui-core.js exports one, with a timeout and
   a typed ApiError, and this file is a thin view over it. */
const K = (typeof KubaraCore !== "undefined") ? KubaraCore : require("./ui-core.js");

const esc = K.esc;
const call = (path, body) => K.postJSON(path, body);
const callGet = (path) => K.getJSON(path);
const $ = (id) => document.getElementById(id);
const PANELS = ["verdict", "log", "asserts", "timing", "wave", "vcd", "parse"];
function text(value, fallback) {
  return (value === undefined || value === null || value === "") ? fallback : String(value);
}

function request() {
  return { source: $("source").value, top: $("top").value.trim(),
           until: Number($("until").value) || 100000 };
}
function setVerdict(cls, message, extra) { return K.verdict("verdict", cls, message, extra); }

function showRun(data) {
  const run = data || {};
  const lines = (run.log || []).map(([t, txt]) => "t=" + t + "  " + txt);
  $("log").textContent = lines.join("\n") || "(no $display output)";
  const rows = (run.assertions || []).map(a =>
    "<tr><td>" + esc(text(a.t, "--")) + "</td><td class=\"" + (a.ok ? "ok" : "bad") + "\">"
    + (a.ok ? "pass" : "FAIL") + "</td><td>" + esc(a.severity) + "</td><td>"
    + esc(a.message || "") + "</td></tr>");
  $("asserts").querySelector("tbody").innerHTML = rows.join("")
    || '<tr><td colspan="4">no assertions executed</td></tr>';
  const timing = Object.entries(run.timing || {}).slice(0, 12);
  $("timing").innerHTML = timing.map(([name, t]) =>
    '<div class="kv"><span>' + esc(name) + "</span><span>"
    + t.transitions + " edges" + (t.period ? ", period " + Math.round(t.period.min)
      + "-" + Math.round(t.period.max) : "") + "</span></div>").join("")
    || '<div class="kv"><span>no toggling activity</span><span>-</span></div>';
  $("wave").innerHTML = run.waveform_svg
    || '<span class="empty">no waveform: the kernel recorded no transitions</span>';
  $("vcd").textContent = (run.vcd || "").split("\n").slice(0, 40).join("\n") || "(no VCD emitted)";
}

async function runSim() {
  K.setBusy(PANELS, true);
  setVerdict("", "simulating ...", "the kernel runs in-process; no external simulator");
  try {
    const data = await call("api/hdl/sim", request());
    if (data && data.detail !== undefined && data.passed === undefined) {
      setVerdict("bad", "refused", String(data.detail).slice(0, 240));
      $("log").textContent = "the kernel refused this source; nothing was simulated"; return;
    }
    showRun(data);
    setVerdict(data.passed ? "ok" : "bad", data.passed ? "simulation passed" : "FAILED",
              data.status);
  } catch (err) { setVerdict("bad", err.message || String(err)); if (err.status) console.error(err.message); }
  finally { K.setBusy(PANELS, false); }
}
async function parseOnly() {
  K.setBusy(["parse", "verdict"], true);
  try {
    const data = await call("api/hdl/parse", request());
    $("parse").textContent = "top: " + text(data.top, "(none)") + "\nmodules: "
      + (data.modules || []).join(", ")
      + "\ntimescale: " + (data.timescale || "(none declared)")
      + "\ninstances: " + text(data.instances, 0) + " (depths " + JSON.stringify(data.per_depth || {}) + ")"
      + "\nsignals: " + text(data.signals, 0)
      + "\nwarnings:\n  " + (data.warnings || []).join("\n  ");
    setVerdict("ok", "parsed and elaborated", (data.modules || []).length + " module(s)");
  } catch (err) {
    $("parse").textContent = "parse refused: " + (err.message || err);
    setVerdict("bad", "parse refused", "see the report panel");
    if (err.status) console.error(err.message);
  } finally { K.setBusy(["parse", "verdict"], false); }
}
async function loadExamples() {
  const data = await callGet("api/hdl/examples");
  const examples = (data && data.examples) || [];
  $("example").innerHTML = examples.map(e =>
    '<option value="' + esc(e.name) + '">' + esc(e.name) + " — " + esc(e.title) + "</option>")
    .join("") || '<option value="">(no examples reachable)</option>';
  setVerdict("", text(data.count, examples.length) + " examples loaded from the repository",
             "each is self-checking");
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
    navigator.clipboard?.writeText(data.vcd || "").catch(() => alert("Clipboard blocked: use the download button instead."));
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
