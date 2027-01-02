/* Kubara Project Lab (v0.9): the design tree, the rules, the exports.
   Every number on this screen comes from the Kubara API, which calls the same kubara.project module
   the CLI and the tests use -- the browser holds no second implementation of anything.
   v0.16: the screen's own api/esc pair is gone; ui-core.js exports one of each (timeout,
   AbortController, typed ApiError) and this file keeps a two-line wrapper so the route policy that
   made sense here -- a 400 from check/compile/export IS an answer, show its body -- stays visible. */
const K = (typeof KubaraCore !== "undefined") ? KubaraCore : require("./ui-core.js");
const $ = (id) => document.getElementById(id);
const esc = K.esc;
const api = (path, body) => body === undefined || body === null
  ? K.getJSON(path)
  : K.postJSON(path, body, { tolerate: [400] });
const state = {doc: null, cell: "root", name: ""};
const PANELS = ["verdict", "findings", "simsummary", "result", "netlist", "partition-report",
                "exportview", "library", "tree", "cellinfo"];
/* A 4xx body has none of the keys a 200 body has.  `$('findings').tBodies[0]` used to be written
   straight after such a call: on a refusal (or a table the shell moved into its scroller) that is a
   TypeError inside the handler that was supposed to report the refusal. */
function rows(table) {
  const el = $(table);
  if (!el) return null;
  if (el.tBodies && el.tBodies.length) return el.tBodies[0];
  return el.querySelector ? el.querySelector("tbody") : null;
}
function fail(panel, message) {
  const el = $(panel);
  if (el) el.innerHTML = '<span class="empty">unavailable: ' + esc(String(message).slice(0, 260)) + "</span>";
}

function settings() {
  const s = {};
  if ($("analysis").value === "tran") { s.tstop = $("tstop").value; s.tstep = $("tstep").value; }
  return s;
}

async function loadExamples() {
  const data = await api("api/project/examples");
  const select = $("example");
  select.innerHTML = "";
  for (const ex of (data.examples || [])) {
    const opt = document.createElement("option");
    opt.value = ex.name;
    opt.textContent = `${ex.name} — ${ex.cells} cells / ${ex.parts} parts`;
    select.appendChild(opt);
  }
  const rules = await api("api/project/rules");
  const health = await api("api/project/health");
  $("summary").innerHTML = kv([["rules enforced", (rules || {}).count],
                              ["export formats", ((health || {}).exports || []).join(" ")]])
                        + `<div class='kv'><span>analysis path</span><span>kubara.project → kubara.engine</span></div>`;
}

function kv(pairs) {
  return pairs.map(([k, v]) => `<div class="kv"><span>${esc(k)}</span><span>${esc(v)}</span></div>`).join("");
}

function refreshSaved() {
  if (!K) return;
  const rows = K.listProjects(window.localStorage);
  $("saved").innerHTML = rows.map(r => `<option value="${K.escapeText(r.name)}">${K.escapeText(r.name)} (${r.parts} parts)</option>`).join("")
    || "<option value=''>(nothing saved yet)</option>";
  $("savedlist").innerHTML = rows.length
    ? rows.map(r => `<div class="kv"><span>${K.escapeText(r.name)}</span><span>${r.parts} parts / ${r.cells} cells · ${K.escapeText(r.savedAt)}</span></div>`).join("")
    : "<div class='kv'><span>no saved projects in this browser</span><span>0</span></div>";
}

async function openLoaded() {
  await guarded("open saved project", async () => {
    if (!state.doc) { verdictWarn("nothing is selected to open — save or pick a project first"); return; }
    const info = await api("api/project/open", {document: state.doc});
    if (!info || !info.cells) throw new Error(String((info || {}).detail || "not a Kubara project"));
    renderTree(info);
    $("partition-report").innerHTML = `<div class="empty">no partition run yet — name refdes and press Partition</div>`;
    await run();
  });
}
function verdictWarn(message) {
  $("verdict").innerHTML = `<span class="warn">${esc(message)}</span>`;
}
async function guarded(what, work) {
  K.setBusy(PANELS, true);
  try { await work(); }
  catch (err) {
    const message = (err && err.message) ? err.message : String(err);
    $("verdict").innerHTML = `<span class="bad">${esc(what + " failed")}</span>`
      + `<span class="warn">${esc(message.slice(0, 260))}</span>`;
    console.error(what + " failed: " + message);      // once, with the panel that says it too
  } finally { K.setBusy(PANELS, false); }
}

async function openExample() {
  await guarded("open example", async () => {
    const data = await api(`api/project/examples/${encodeURIComponent($("example").value)}`);
    if (!data || !data.document) throw new Error(String((data || {}).detail || "the example route returned no document"));
    state.doc = data.document;
    state.name = data.name;
    const info = await api("api/project/open", {document: state.doc});
    if (!info || !info.cells) throw new Error(String((info || {}).detail || "the opened document has no design tree"));
    renderTree(info);
    $("partition-report").innerHTML = `<div class="empty">no partition run yet — name refdes and press Partition</div>`;
    $("netlist").textContent = "press Check + simulate";
    await run();
  });
}

function renderTree(info) {
  const tree = $("tree");
  tree.innerHTML = "";                                    // filled below, or the empty state is put back
  for (const cell of (info.cells || [])) {
    const li = document.createElement("li");
    li.dataset.cell = cell.id;
    const ports = (cell.ports || []).map(p => `${p.name}${p.kind === "bus" ? `[${p.width}]` : ""}:${p.direction}`).join(" ") || "no ports";
    li.innerHTML = `${esc(cell.path)} <span class="ports">· ${esc(cell.parts)} parts · ${esc(ports)}</span>`;
    li.onclick = () => {
      state.cell = cell.id;
      [...tree.children].forEach(n => n.classList.toggle("sel", n === li));
      $("cellinfo").innerHTML = kv([["cell", cell.name], ["id", cell.id], ["parent", cell.parent || "—"],
                                    ["ports", (cell.ports || []).length],
                                    ["params", Object.keys(cell.params || {}).length],
                                    ["children", cell.children]]);
    };
    tree.appendChild(li);
  }
  if (!tree.children.length) tree.innerHTML = '<li class="empty">this project has no cells</li>';
  else tree.firstChild.click();
  const counts = info.counts || {};
  $("cellinfo").innerHTML = kv([["cells", counts.cells], ["parts", counts.parts],
                                ["wires", counts.wires], ["labels", counts.labels],
                                ["symbols", counts.symbols], ["model cards", counts.models],
                                ["version", "kubara.project v" + info.version]]);
  for (const note of (info.migration_notes || [])) {
    $("cellinfo").innerHTML += `<div class="kv"><span>migration</span><span class="warn">${esc(note)}</span></div>`;
  }
}

async function openFile(file) {
  if (!file) return;
  await guarded("open file", async () => {
    let doc;
    try { doc = JSON.parse(await file.text()); }
    catch (err) { throw new Error("that file is not JSON: " + err.message); }
    const info = await api("api/project/open", {document: doc});
    if (!info || !info.cells) throw new Error(String((info || {}).detail || "not a Kubara project"));
    state.doc = doc;
    state.name = info.name;
    renderTree(info);
    $("partition-report").innerHTML = `<div class="empty">no partition run yet — name refdes and press Partition</div>`;
    await run();
  });
}

async function run() {
  if (!state.doc) { verdictWarn("no document open — nothing to check"); return; }
  await guarded("check + simulate", runCheck);
}

async function runCheck() {
  const body = {document: state.doc, analysis: $("analysis").value, settings: settings()};
  const check = await api("api/project/check", body);
  const tbody = rows("findings");
  if (!Array.isArray((check || {}).findings)) {              // a route error, not a clean design
    $("verdict").innerHTML = `<span class="bad">NO FINDINGS RETURNED</span>`;
    const detail = esc(JSON.stringify(check).slice(0, 300));
    if (tbody) tbody.innerHTML = `<tr><td colspan="5" class="bad">${detail}</td></tr>`;
    else fail("findings", JSON.stringify(check).slice(0, 260));
    return;
  }
  const found = check.findings.map(f =>
    `<tr><td class="code">${esc(f.code)}</td><td class="${esc(f.severity === 'error' ? 'bad' : 'warn')}">${esc(f.severity)}</td>
     <td>${esc(f.where)}</td><td>${esc(f.message)}</td><td>${esc(f.fix || "")}</td></tr>`).join("");
  if (tbody) tbody.innerHTML = found ||
    `<tr><td colspan="5" class="ok">no findings — every rule passed</td></tr>`;
  $("verdict").innerHTML = (check.ok
    ? `<span class="ok">CLEAN</span>`
    : `<span class="bad">REFUSED</span>`)
    + `<span>${esc(check.errors)} error(s), ${esc(check.warnings)} warning(s)</span>`;

  const compiled = await api("api/project/compile", body);
  if (compiled === null || compiled.netlist === undefined) {
    $("netlist").textContent = "compile refused: "
      + String((compiled || {}).detail || "no netlist was returned");
    return;
  }
  $("netlist").textContent = compiled.netlist + ((compiled.violations || []).length
    ? "\n* violations:\n" + compiled.violations.join("\n") : "")
    + ((compiled.warnings || []).length
      ? "\n* warnings (the circuit is legal, check that it is meant):\n"
      + compiled.warnings.join("\n") : "");
  const sim = await api("api/project/simulate", body);
  if (!sim || sim.ok === undefined) throw new Error(String((sim || {}).detail || "the simulate route returned no result"));
  const cells = (sim.compiled || {}).cells || {};
  $("simsummary").innerHTML = kv([["engine ok", String(sim.ok)], ["analysis", $("analysis").value],
                                  ["cells", cells.cells], ["instances", cells.instances],
                                  ["mapped parts", cells.mapped], ["runtime", sim.runtime_ms + " ms"]]);
  const shown = sim.data || {};
  $("result").textContent = sim.ok
    ? JSON.stringify({node_voltages: shown.node_voltages, probes: shown.probes,
                      samples: shown.series ? (shown.time || []).length : undefined,
                      verification: sim.verification}, null, 2)
    : JSON.stringify({errors: sim.errors, warnings: sim.warnings}, null, 2);
}

async function partition() {
  const refs = $("refs").value.split(/[,\s]+/).filter(Boolean);
  if (!refs.length) { $("partition-report").innerHTML = "<div class='warn'>enter refdes to move</div>"; return; }
  const data = await api("api/project/partition", {document: state.doc, refs,
                                                    name: $("cellname").value || "Block",
                                                    analysis: $("analysis").value, settings: settings()});
  if (!data.report) { $("partition-report").innerHTML = `<pre class='bad'>${esc(JSON.stringify(data, null, 1))}</pre>`; return; }
  state.doc = data.document;
  const info = await api("api/project/open", {document: state.doc});
  renderTree(info);
  const eq = data.equivalence;
  $("partition-report").innerHTML = `<div class="kv-list">` + kv([
      ["new cell", data.report.cell], ["block", data.report.block],
      ["ports invented", data.report.ports.map(p => `${p.port}(${p.direction})`).join(" ")],
      ["ground symbols", (data.report.ground_symbols_added || []).join(" ") || "—"],
      ["matched values", eq.compared_values], ["worst delta", eq.worst_delta.toExponential(2)],
      ["derived bound", eq.bound.toExponential(2)],
      ["verdict", eq.identical ? "PRESERVED" : "CHANGED"]]) + "</div>";
  await run();
}

async function exportAs(format) {
  await guarded("export " + format, async () => {
    if (!state.doc) { $("exportview").textContent = "nothing open to export"; return; }
    const res = await api("api/project/export", {document: state.doc, format, cell: state.cell,
                                                  analysis: $("analysis").value, settings: settings()});
    if (!res || res.data === undefined) {
      $("exportview").textContent = "export refused: "
        + String((res || {}).detail || "the export route returned no payload"); return; }
  if (format === "pdf") {
    const link = document.createElement("a");
    link.href = "data:application/pdf;base64," + res.data;
    link.download = (state.name || "project") + ".pdf";
    link.click();
    $("exportview").textContent = `PDF ${res.bytes} bytes: one page per cell, drawn from design `
      + `coordinates (vector text and lines, no dependency, no raster).`;
    $("svgview").innerHTML = "";
    return;
  }
  $("exportview").textContent = res.data;
  if (format === "svg") { $("svgview").innerHTML = res.data; }
  if (format !== "json") { $("exportview").scrollIntoView({block: "nearest"}); }
  });
}

async function loadLibrary() {
  K.setBusy("library", true);
  try {
    const data = await api("api/project/library", {document: state.doc || {}});
    $("library").textContent = JSON.stringify(data, null, 2);
  } catch (err) { $("library").textContent = "library refused: " + (err.message || err);
    if (err.status) console.error(err.message); }
  finally { K.setBusy("library", false); }
}

window.addEventListener("DOMContentLoaded", async () => {
  /* Every click below is async.  They used to be bare calls, so a refused request surfaced as an
     "Uncaught (in promise)" rejection while the panel kept its old numbers; each one now goes
     through guarded(), which writes the failure into the verdict and clears aria-busy. */
  $("reload").onclick = openExample;
  $("check").onclick = run;
  $("openfile").onchange = (e) => openFile(e.target && e.target.files && e.target.files[0]);
  $("partition").onclick = partition;
  $("analysis").onchange = run;
  document.querySelectorAll("[data-format]").forEach(b => b.onclick = () => exportAs(b.dataset.format));
  $("save").onclick = () => {
    if (!state.doc) { verdictWarn("nothing open to save"); return; }
    try {
      K.saveProject(window.localStorage, $("saveName").value || state.name || "untitled", state.doc);
    } catch (err) {
      $("verdict").innerHTML = `<span class="bad">save refused</span>`
        + `<span class="warn">${esc(err.message)}</span>`;
      console.error("save refused: " + err.message);      // once; the verdict says it too
    }
    refreshSaved();
  };
  $("openSaved").onclick = () => {
    try { state.doc = K.loadProject(window.localStorage, $("saved").value); }
    catch (err) {                                        // nothing selected: say it, never open undefined
      $("verdict").innerHTML = `<span class="warn">${esc(err.message)}</span>`;
      return;
    }
    openLoaded();
  };
  $("deleteSaved").onclick = () => {
    try { K.deleteProject(window.localStorage, $("saved").value); }
    catch (err) { $("verdict").innerHTML = `<span class="warn">${esc(err.message)}</span>`; }
    refreshSaved();
  };
  refreshSaved();
  try {
    await loadExamples();
    await openExample();
    await loadLibrary();
  } catch (err) {
    $("verdict").innerHTML = `<span class="bad">${esc(err.message)}</span>` +
      `<span class="warn">this screen needs the Kubara API (uvicorn backend.main:app).</span>`;
    console.error("Project Lab could not start: " + (err.message || err));
  }
});