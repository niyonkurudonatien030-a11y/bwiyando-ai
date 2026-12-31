/* Kubara Automation Lab (since v0.10).  Presentation only: every number is computed by kubara.automation
   through /api/automation/*, and the display helpers come from ui-core.js (which the test-suite
   executes in Node, so the same code path is verified outside the browser). */
const K = (typeof KubaraCore !== "undefined") ? KubaraCore : require("./ui-core.js");

async function call(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" },
                                body: JSON.stringify(body || {}) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(path + " -> HTTP " + r.status + ": " + JSON.stringify(data.detail || data).slice(0, 300));
  return data;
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
                 spec: (() => {
                   const out = {};
                   for (const entry of list(document.getElementById("spec").value)) {
                     const [probe, range] = entry.split("=");
                     const [lo, hi] = (range || "").split(",");
                     if (probe && lo && hi) out[probe] = [Number(lo), Number(hi)];
                   }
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
  const verdict = document.getElementById("verdict");
  verdict.innerHTML = "<span>searching E24 ...</span>";
  try {
    const data = await call("api/automation/select", { mode: "value",
      target: document.getElementById("pick").value, series: "E24", count: 3 });
    document.getElementById("report").textContent = JSON.stringify(data, null, 2);
    verdict.innerHTML = '<span class="ok">best ' + K.escapeText(data.candidates[0].text)
      + " (" + K.num(data.best_error_pct, 3) + "% off)</span>";
  } catch (err) {
    verdict.innerHTML = '<span class="bad">' + K.escapeText(err.message) + "</span>";
  }
}
function showSummary(study) {
  const rows = K.studySummary(study);
  document.getElementById("summary").innerHTML = [
    ["nominal", rows.nominal], ["corner band", rows.band], ["corner runs", rows.corners],
    ["MC mean", rows.mcMean], ["MC sigma", rows.mcStd], ["yield vs spec", rows.yieldPct],
    ["faults", rows.faults], ["dominant parameter", rows.dominant],
    ["stress unknowns", (study.stress ? study.stress.unknown_count : "-")],
    ["reliability (educational)", study.reliability
      ? K.num(study.reliability.failures_per_million_hours, 4) + " /1e6 h, MTBF "
        + research(study.reliability.mtbf_hours) : "-"]
  ].map(([k, v]) => '<div class="kv"><span>' + K.escapeText(k) + "</span><span>"
      + K.escapeText(v) + "</span></div>").join("");
}
function research(value) {
  const number = Number(value);
  if (!isFinite(number)) return K.escapeText(value);
  const units = [[1e9, "Gh"], [1e6, "Mh"], [1e3, "kh"], [1, "h"]];
  for (const [factor, suffix] of units) {
    if (number >= factor) return (number / factor).toFixed(3) + " " + suffix;
  }
  return number.toFixed(3) + " h";
}
async function runStudy() {
  const verdict = document.getElementById("verdict");
  verdict.innerHTML = "<span>running " + (request().samples || 200) + " samples ...</span>";
  try {
    const study = await call("api/automation/study", request());
    showSummary(study);
    document.getElementById("report").textContent = study.report_markdown || "";
    document.getElementById("plots").innerHTML = Object.values(study.plots || {}).join("");
    verdict.innerHTML = '<span class="ok">study complete</span><span>'
      + K.escapeText(study.worst_case ? study.worst_case.grid : "") + "</span>";
  } catch (err) {
    verdict.innerHTML = '<span class="bad">' + K.escapeText(err.message) + "</span>";
  }
}
async function runOnly(command) {
  try {
    const data = await call("api/automation/" + command, request());
    document.getElementById("report").textContent = JSON.stringify(data, null, 2);
    document.getElementById("verdict").innerHTML = '<span class="ok">' + command + " complete</span>";
  } catch (err) {
    document.getElementById("verdict").innerHTML = '<span class="bad">' + K.escapeText(err.message) + "</span>";
  }
}
async function loadModels() {
  const data = await callGet("api/automation/models");
  document.querySelector("#models tbody").innerHTML = K.modelRows(data.models).map((row) =>
    '<tr><td class="code">' + row.id + "</td><td>" + row.subsystem + "</td><td>" + row.kind +
    "</td><td>" + row.status + "</td><td>" + row.approximation + "</td></tr>").join("");
  document.querySelectorAll("#models tbody tr").forEach((tr) => {
    tr.onclick = async () => {
      const id = tr.children[0].textContent;
      const detail = await callGet("api/automation/models");
      const model = detail.models.find((m) => m.id === id);
      document.getElementById("model detail").textContent = JSON.stringify(model, null, 2);
    };
  });
}
async function callGet(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error(path + " -> HTTP " + r.status);
  return r.json();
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
  loadModels().catch((err) => { document.getElementById("verdict").innerHTML =
    '<span class="bad">' + K.escapeText(err.message) + "</span><span>this screen needs the Kubara API</span>"; });
});
