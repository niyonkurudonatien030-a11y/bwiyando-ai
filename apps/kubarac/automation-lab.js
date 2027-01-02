/* Kubara Automation Lab (since v0.10).  Presentation only: every number is computed by kubara.automation
   through /api/automation/*, and the display helpers come from ui-core.js (which the test-suite
   executes in Node, so the same code path is verified outside the browser).
   v0.16: the screen's private esc/call trio is gone -- ui-core.js exports the one copy (timeout,
   AbortController, typed ApiError with a readable message for a 422 list or a 400 string). */
const K = (typeof KubaraCore !== "undefined") ? KubaraCore : require("./ui-core.js");
const esc = K.esc;
const call = (path, body) => K.postJSON(path, body);
const callGet = (path) => K.getJSON(path);
const PANELS = ["verdict", "summary", "report", "plots", "models", "model detail"];
/* A 4xx body is not a study: `data.candidates[0].text` used to throw a TypeError inside the
   catch that was meant to report it.  Read the shape, or say what was missing. */
function shape(data, panel, what) {
  if (!data || typeof data !== "object") { showFail(panel, what + ": no answer from the API"); return null; }
  if (data.detail !== undefined && data.ok === undefined) { showFail(panel, what + ": " + JSON.stringify(data.detail).slice(0, 240)); return null; }
  return data;
}
function showFail(panel, message) {
  const el = document.getElementById(panel);
  if (el) el.innerHTML = panel === "verdict"
    ? '<span class="bad">' + esc(String(message).slice(0, 300)) + "</span>"
    : '<span class="empty">' + esc(String(message).slice(0, 300)) + "</span>";
}
const list = (text) => text.split(",").map((s) => s.trim()).filter(Boolean);
const settings = () => {
  const out = {};
  if (document.getElementById("analysis").value === "tran") {
    out.tstop = document.getElementById("tstop").value;
    out.tstep = document.getElementById("tstep").value;
  }
  return out;
};
function request() {
  const body = { netlist: document.getElementById("netlist").value,
                 parameters: list(document.getElementById("params").value).map((spec) => {
                   const [ref, rest] = spec.split("=");
                   const [nominal, tol] = (rest || "").split("@");
                   return { ref, nominal, tolerance_pct: tol ? Number(tol) : 10 };
                 }),
                 probes: list(document.getElementById("probes").value),
                 analysis: document.getElementById("analysis").value,
                 settings: settings(),
                 samples: Number(document.getElementById("samples").value || 200),
                 /* "V(out)=3.0,3.7": a range CONTAINS a comma, so splitting the field on commas first
                    (what v0.10..v0.15 did) made every spec look absent -- the study then reported
                    "yield vs spec: no spec given" while the box was full. Match whole pairs instead. */
                 spec: (() => {
                   const out = {};
                   const pairs = String(document.getElementById("spec").value || "").matchAll(
                     /([A-Za-z_][\w.()\[\]-]*)\s*=\s*([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)/g);
                   for (const m of pairs) out[m[1]] = [Number(m[2]), Number(m[3])];
                   return out;
                 })(),
                 targets: (() => {
                   const out = {};
                   for (const entry of list(document.getElementById("targets").value)) {
                     const [probe, value] = entry.split("=");
                     if (probe && value !== undefined && isFinite(Number(value))) out[probe] = Number(value);
                   }
                   return out;
                 })() };
  return body;
}
async function runSelect() {
  K.setBusy(PANELS, true);
  K.verdict("verdict", "", "searching E24 ...");
  try {
    const data = shape(await call("api/automation/select", { mode: "value",
      target: document.getElementById("pick").value, series: "E24", count: 3 }),
      "verdict", "E24 selection");
    if (!data) return;
    document.getElementById("report").textContent = JSON.stringify(data, null, 2);
    const best = (data.candidates || [])[0];
    K.verdict("verdict", best ? "ok" : "warn",
      best ? "best " + best.text : "no series value found",
      best ? K.num(data.best_error_pct, 3) + "% off" : String(data.detail || "the search returned no candidate"));
  } catch (err) {
    K.verdict("verdict", "bad", "E24 selection failed", err.message || String(err));
    if (err.status) console.error(err.message);
  } finally { K.setBusy(PANELS, false); }
}
function showSummary(study) {
  const rows = K.studySummary(study || {});
  document.getElementById("summary").innerHTML = [
    ["nominal", rows.nominal], ["corner band", rows.band], ["corner runs", rows.corners],
    ["MC mean", rows.mcMean], ["MC sigma", rows.mcStd], ["yield vs spec", rows.yieldPct],
    ["faults", rows.faults], ["dominant parameter", rows.dominant],
    ["stress unknowns", (study.stress ? study.stress.unknown_count : "-")],
    ["reliability (educational)", study.reliability
      ? K.num(study.reliability.failures_per_million_hours, 4) + " /1e6 h, MTBF "
        + research(study.reliability.mtbf_hours) : "-"]
  ].map(([k, v]) => '<div class="kv"><span>' + esc(k) + "</span><span>"
      + esc(v) + "</span></div>").join("");
}
function research(value) {
  const number = Number(value);
  if (!isFinite(number)) return esc(value);
  const units = [[1e9, "Gh"], [1e6, "Mh"], [1e3, "kh"], [1, "h"]];
  for (const [factor, suffix] of units) {
    if (number >= factor) return (number / factor).toFixed(3) + " " + suffix;
  }
  return number.toFixed(3) + " h";
}
async function runStudy() {
  K.setBusy(PANELS, true);
  K.verdict("verdict", "", "running " + (request().samples || 200) + " samples ...");
  try {
    const study = shape(await call("api/automation/study", request()), "summary", "study");
    if (!study) { K.verdict("verdict", "bad", "study refused", "see the Study result panel"); return; }
    showSummary(study);
    document.getElementById("report").textContent = study.report_markdown
      || "(the study returned no markdown report)";
    const plots = Object.values(study.plots || {}).join("");
    document.getElementById("plots").innerHTML = plots;
    if (!plots) showFail("plots", "this study drew no plots (no sweep was run)");
    K.verdict("verdict", "ok", "study complete",
      study.worst_case ? String(study.worst_case.grid) : "");
  } catch (err) {
    K.verdict("verdict", "bad", "study failed", err.message || String(err));
    if (err.status) console.error(err.message);
  } finally { K.setBusy(PANELS, false); }
}
async function runOnly(command) {
  K.setBusy(PANELS, true);
  try {
    const data = await call("api/automation/" + command, request());
    document.getElementById("report").textContent = JSON.stringify(data, null, 2);
    K.verdict("verdict", data && data.detail ? "warn" : "ok",
              command + (data && data.detail ? " refused" : " complete"),
              data && data.detail ? JSON.stringify(data.detail).slice(0, 240) : "");
  } catch (err) {
    K.verdict("verdict", "bad", command + " failed", err.message || String(err));
    if (err.status) console.error(err.message);
  } finally { K.setBusy(PANELS, false); }
}
async function loadModels() {
  K.setBusy(["models", "model detail"], true);
  try {
    const data = shape(await callGet("api/automation/models"), "models", "model library");
    if (!data) return;
    const rows = K.modelRows(data.models);
    const body = document.querySelector("#models tbody");
    body.innerHTML = rows.map((row) =>
      '<tr tabindex="0"><td class="code">' + row.id + "</td><td>" + row.subsystem + "</td><td>" + row.kind +
      "</td><td>" + row.status + "</td><td>" + row.approximation + "</td></tr>").join("")
      || '<tr><td colspan="5">no models returned by /api/automation/models</td></tr>';
    document.querySelectorAll("#models tbody tr").forEach((tr) => {
      const show = async () => {
        const id = tr.children[0].textContent;
        K.setBusy("model detail", true);
        try {
          const detail = await callGet("api/automation/models");
          const model = ((detail && detail.models) || []).find((m) => m.id === id);
          document.getElementById("model detail").textContent = model
            ? JSON.stringify(model, null, 2) : id + " is not in the library answer";
        } catch (err) {
          document.getElementById("model detail").textContent = "model detail failed: " + (err.message || err);
          if (err.status) console.error(err.message);
        } finally { K.setBusy("model detail", false); }
      };
      tr.onclick = show;
      tr.onkeydown = (event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); show(); } };
    });
  } catch (err) {
    showFail("models", "model library failed: " + (err.message || err));
    if (err.status) console.error(err.message);
  } finally { K.setBusy(["models", "model detail"], false); }
}
window.addEventListener("DOMContentLoaded", () => {
  document.getElementById("run").onclick = runStudy;
  document.getElementById("selectbtn").onclick = runSelect;
  document.querySelectorAll("[data-cmd]").forEach((b) => (b.onclick = () => runOnly(b.dataset.cmd)));
  document.getElementById("downloadreport").onclick = () => {
    const blob = document.getElementById("report").textContent;
    const a = document.createElement("a");
    a.href = "data:text/markdown;charset=utf-8," + encodeURIComponent(blob);
    a.download = "kubara-study.md";
    a.click();
  };
  loadModels();          // reports its own failure into #verdict; no rejection escapes this handler
});
