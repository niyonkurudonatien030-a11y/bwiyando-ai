/* Kubara PCB Lab (since v0.12). Shows only what /api/pcb/* computed: the board SVG from the
   model, the DRC finding list from the geometry checker, and the fab-file audit that the
   exporter produced by re-parsing its own output. Nothing is simulated in the browser.

   v0.16: the page's private esc/call/verdict trio is gone -- ui-core.js exports one copy of each.
   Requests go through K.busyRun, which owns the aria-busy flag and turns a failure (typed ApiError,
   4xx body, offline, timeout) into a sentence in the verdict instead of an unguarded TypeError:
   `data.drc.findings` and `data.routing.routed` used to be read without checking they existed. */
const K = (typeof KubaraCore !== "undefined") ? KubaraCore : require("./ui-core.js");
const $ = (id) => document.getElementById(id);

const esc = K.esc;
const call = (path, body) => K.postJSON(path, body);
const PANELS = ["verdict", "board", "drc", "audit", "stats", "zout"];
function dict(value) { return (value && typeof value === "object") ? value : {}; }
function list(value) { return Array.isArray(value) ? value : []; }
function value(obj, key, fallback) {
  const v = dict(obj)[key];
  return (v === undefined || v === null) ? fallback : v;
}
function request() {
  return { netlist: $("netlist").value, width_mil: Number($("bw").value) || 2000,
           height_mil: Number($("bh").value) || 1400 };
}
function verdict(cls, text, extra) { return K.verdict("verdict", cls, text, extra); }

async function doBuild() {
  const data = await call("api/pcb/layout", request());
  if (typeof data.svg !== "string" || !data.svg.trim()) {
    $("board").innerHTML = '<span class="empty">no board: nothing was placed</span>';
    throw new Error("layout returned no board drawing" + (data.detail ? ": " + data.detail : ""));
  }
  $("board").innerHTML = data.svg;
  const drc = dict(data.drc);
  const rows = list(drc.findings).map(f => {
    const finding = dict(f);
    return "<tr><td>" + esc(finding.rule) + "</td><td>" + esc(finding.got_mil) + "</td><td>"
      + esc(finding.want_mil) + "</td><td>" + esc(finding.message) + "</td></tr>";
  });
  const body = $("drc").querySelector("tbody");
  if (body) body.innerHTML = rows.join("")
    || '<tr><td colspan="4" class="ok">no findings — board is clean</td></tr>';
  $("stats").innerHTML = ["placement", "routing"].map(k =>
    '<div class="kv"><span>' + esc(k) + "</span><span>"
    + esc(JSON.stringify(data[k])) + "</span></div>").join("");
  const routing = dict(data.routing);
  verdict(data.clean ? "ok" : "bad", data.clean ? "board clean" : "DRC findings",
    value(routing, "routed", "?") + " nets routed, " + value(routing, "traces", "?") + " traces, "
    + value(routing, "vias", "?") + " vias"
    + (drc.error ? " — drc said: " + drc.error : ""));
}

async function doFabfiles() {
  const data = await call("api/pcb/fabfiles", request());
  const files = dict(data.files);
  if (!Object.keys(files).length) {
    $("audit").textContent = "no fab files returned: "
      + (data.detail || JSON.stringify(data).slice(0, 240));
    throw new Error("the export route produced nothing to audit");
  }
  window.__pcbBundle = files;
  const a = dict(data.audit);
  const problems = list(a.problems);
  const artefacts = dict(a.artefacts);
  $("audit").textContent = "audit ok: " + value(a, "ok", "not reported") + "\nproblems: "
    + (problems.length ? problems.join("; ") : "none") + "\n"
    + JSON.stringify(artefacts, null, 1);
  verdict(a.ok && data.drc_errors === 0 ? "ok" : "warn",
          a.ok ? "fab files written and audited" : "audit found problems",
          Object.keys(files).length + " files");
}

function build() {
  verdict("", "building …", "model, place, route, DRC");
  return K.busyRun(PANELS, doBuild, (message) => {
    verdict("bad", message);
    $("board").innerHTML = '<span class="empty">no board: the build did not complete</span>';
  });
}

function fabfiles() {
  verdict("", "generating fab files …", "Gerber X2 + Excellon, each re-parsed");
  return K.busyRun(["audit", "verdict", "stats"], doFabfiles,
                   (message) => verdict("bad", message));
}

function downloadBundle() {
  if (!window.__pcbBundle) { verdict("warn", "press Get fab files first"); return; }
  const body = Object.entries(window.__pcbBundle).map(([name, f]) =>
    "=== " + name + " (sha " + dict(f).sha256.slice(0, 12) + ") ===\n" + dict(f).text).join("\n\n");
  const a = document.createElement("a");
  const url = URL.createObjectURL(new Blob([body], { type: "text/plain" }));
  a.href = url; a.download = "kubara-pcb-fabfiles.txt"; a.click();
  URL.revokeObjectURL(url);
}

async function solveZ() {
  return K.busyRun("zout", async () => {
    const data = await call("api/pcb/impedance", { ohm: Number($("zohm").value) || 50 });
    $("zout").textContent = JSON.stringify(data, null, 1);
  }, (message) => { $("zout").textContent = "impedance solve failed: " + message; });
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
