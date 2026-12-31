/* Kubara PCB Lab (since v0.12). Shows only what /api/pcb/* computed: the board SVG from the
   model, the DRC finding list from the geometry checker, and the fab-file audit that the
   exporter produced by re-parsing its own output. Nothing is simulated in the browser. */
const $ = (id) => document.getElementById(id);

function esc(text) {
  return String(text === undefined || text === null ? "" : text)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
async function call(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" },
                                body: JSON.stringify(body || {}) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(path + " -> HTTP " + r.status + ": "
                             + JSON.stringify(data.detail || data).slice(0, 300));
  return data;
}
function request() {
  return { netlist: $("netlist").value, width_mil: Number($("bw").value) || 2000,
           height_mil: Number($("bh").value) || 1400 };
}
function verdict(cls, text, extra) {
  $("verdict").innerHTML = '<span class="' + cls + '">' + esc(text) + "</span>"
    + (extra ? "<span>" + esc(extra) + "</span>" : "");
}

async function build() {
  verdict("", "building …", "model, place, route, DRC");
  try {
    const data = await call("api/pcb/layout", request());
    $("board").innerHTML = data.svg;
    const rows = (data.drc.findings || []).map(f =>
      "<tr><td>" + esc(f.rule) + "</td><td>" + esc(f.got_mil) + "</td><td>"
      + esc(f.want_mil) + "</td><td>" + esc(f.message) + "</td></tr>");
    $("drc").querySelector("tbody").innerHTML = rows.join("")
      || '<tr><td colspan="4" class="ok">no findings — board is clean</td></tr>';
    $("stats").innerHTML = ["placement", "routing"].map(k =>
      '<div class="kv"><span>' + k + "</span><span>"
      + esc(JSON.stringify(data[k])) + "</span></div>").join("");
    verdict(data.clean ? "ok" : "bad", data.clean ? "board clean" : "DRC findings",
            data.routing.routed + " nets routed, " + data.routing.traces + " traces, "
            + data.routing.vias + " vias");
  } catch (err) { verdict("bad", err.message); }
}

async function fabfiles() {
  verdict("", "generating fab files …", "Gerber X2 + Excellon, each re-parsed");
  try {
    const data = await call("api/pcb/fabfiles", request());
    if (window.__pcbBundle) window.__pcbBundle = data.files;
    const a = data.audit;
    $("audit").textContent = "audit ok: " + a.ok + "\nproblems: "
      + (a.problems.length ? a.problems.join("; ") : "none") + "\n"
      + JSON.stringify(a.artefacts, null, 1);
    verdict(a.ok && data.drc_errors === 0 ? "ok" : "warn",
            a.ok ? "fab files written and audited" : "audit found problems",
            Object.keys(data.files).length + " files");
  } catch (err) { verdict("bad", err.message); }
}

function downloadBundle() {
  if (!window.__pcbBundle) { verdict("warn", "press Get fab files first"); return; }
  const body = Object.entries(window.__pcbBundle).map(([name, f]) =>
    "=== " + name + " (sha " + f.sha256.slice(0, 12) + ") ===\n" + f.text).join("\n\n");
  const a = document.createElement("a");
  const url = URL.createObjectURL(new Blob([body], { type: "text/plain" }));
  a.href = url; a.download = "kubara-pcb-fabfiles.txt"; a.click();
  URL.revokeObjectURL(url);
}

async function solveZ() {
  try {
    const data = await call("api/pcb/impedance", { ohm: Number($("zohm").value) || 50 });
    $("zout").textContent = JSON.stringify(data, null, 1);
  } catch (err) { $("zout").textContent = String(err.message); }
}

if (typeof window !== "undefined" && window.addEventListener) {
  window.addEventListener("DOMContentLoaded", () => {
    $("build").onclick = build;
    $("fab").onclick = fabfiles;
    $("downloadset").onclick = downloadBundle;
    $("zbtn").onclick = solveZ;
  });
}
if (typeof module !== "undefined") module.exports = { build, fabfiles, esc };
