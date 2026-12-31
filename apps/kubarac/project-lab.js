/* Kubara Project Lab (v0.9): the design tree, the rules, the exports.
   Every number on this screen comes from the Kubara API, which calls the same kubara.project module
   the CLI and the tests use -- the browser holds no second implementation of anything. */
const $ = (id) => document.getElementById(id);

async function api(path, body) {
  if (!body) {
    const r = await fetch(path);
    if (!r.ok) throw new Error(`${path} -> HTTP ${r.status}`);
    return r.json();
  }
  const r = await fetch(path, {method: "POST", headers: {"Content-Type": "application/json"},
                              body: JSON.stringify(body)});
  const data = await r.json().catch(() => ({}));
  if (!r.ok && r.status !== 400) throw new Error(`${path} -> HTTP ${r.status}: ${JSON.stringify(data).slice(0,200)}`);
  return data;
}

const K = (typeof KubaraCore !== "undefined") ? KubaraCore : null;
const state = {doc: null, cell: "root", name: ""};

function settings() {
  const s = {};
  if ($("analysis").value === "tran") { s.tstop = $("tstop").value; s.tstep = $("tstep").value; }
  return s;
}

async function loadExamples() {
  const data = await api("api/project/examples");
  const select = $("example");
  select.innerHTML = "";
  for (const ex of data.examples) {
    const opt = document.createElement("option");
    opt.value = ex.name;
    opt.textContent = `${ex.name} — ${ex.cells} cells / ${ex.parts} parts`;
    select.appendChild(opt);
  }
  const rules = await api("api/project/rules");
  $("summary").innerHTML = kv([["rules enforced", rules.count],
                              ["export formats", (await api("api/project/health")).exports.join(" ")]])
                        + `<div class='kv'><span>analysis path</span><span>kubara.project → kubara.engine</span></div>`;
}

const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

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
  const info = await api("api/project/open", {document: state.doc});
  renderTree(info);
  $("partition-report").innerHTML = "";
  await run();
}

async function openExample() {
  const data = await api(`api/project/examples/${encodeURIComponent($("example").value)}`);
  state.doc = data.document;
  state.name = data.name;
  const info = await api("api/project/open", {document: state.doc});
  renderTree(info);
  $("partition-report").innerHTML = "";
  $("netlist").textContent = "press Check + simulate";
  await run();
}

function renderTree(info) {
  const tree = $("tree");
  tree.innerHTML = "";
  for (const cell of info.cells) {
    const li = document.createElement("li");
    li.dataset.cell = cell.id;
    const ports = cell.ports.map(p => `${p.name}${p.kind === "bus" ? `[${p.width}]` : ""}:${p.direction}`).join(" ") || "no ports";
    li.innerHTML = `${esc(cell.path)} <span class="ports">· ${esc(cell.parts)} parts · ${esc(ports)}</span>`;
    li.onclick = () => {
      state.cell = cell.id;
      [...tree.children].forEach(n => n.classList.toggle("sel", n === li));
      $("cellinfo").innerHTML = kv([["cell", cell.name], ["id", cell.id], ["parent", cell.parent || "—"],
                                    ["ports", cell.ports.length], ["params", Object.keys(cell.params).length],
                                    ["children", cell.children]]);
    };
    tree.appendChild(li);
  }
  if (tree.firstChild) tree.firstChild.click();
  $("cellinfo").innerHTML = kv([["cells", info.counts.cells], ["parts", info.counts.parts],
                                ["wires", info.counts.wires], ["labels", info.counts.labels],
                                ["symbols", info.counts.symbols], ["model cards", info.counts.models],
                                ["version", "kubara.project v" + info.version]]);
  for (const note of info.migration_notes) {
    $("cellinfo").innerHTML += `<div class="kv"><span>migration</span><span class="warn">${esc(note)}</span></div>`;
  }
}

async function openFile(file) {
  if (!file) return;
  try {
    const doc = JSON.parse(await file.text());
    const info = await api("api/project/open", {document: doc});
    if (!info.cells) throw new Error(String(info.detail || "not a Kubara project"));
    state.doc = doc;
    state.name = info.name;
    renderTree(info);
    $("partition-report").innerHTML = "";
    await run();
  } catch (err) { $("verdict").innerHTML = `<span class="bad">${esc(err.message)}</span>`; }
}

async function run() {
  if (!state.doc) return;
  const body = {document: state.doc, analysis: $("analysis").value, settings: settings()};
  const check = await api("api/project/check", body);
  if (!Array.isArray(check.findings)) {                      // a route error, not a clean design
    $("verdict").innerHTML = `<span class="bad">NO FINDINGS RETURNED</span>`;
    $("findings").tBodies[0].innerHTML =
      `<tr><td colspan="5" class="bad">${esc(JSON.stringify(check).slice(0, 300))}</td></tr>`;
    return;
  }
  const rows = check.findings.map(f =>
    `<tr><td class="code">${f.code}</td><td class="${f.severity === 'error' ? 'bad' : 'warn'}">${f.severity}</td>
     <td>${esc(f.where)}</td><td>${esc(f.message)}</td><td>${esc(f.fix || "")}</td></tr>`).join("");
  $("findings").tBodies[0].innerHTML = rows ||
    `<tr><td colspan="5" class="ok">no findings — every rule passed</td></tr>`;
  $("verdict").innerHTML = check.ok
    ? `<span class="ok">CLEAN</span><span>${check.errors} error(s), ${check.warnings} warning(s)</span>`
    : `<span class="bad">REFUSED</span><span>${check.errors} error(s), ${check.warnings} warning(s)</span>`;

  const compiled = await api("api/project/compile", body);
  if (compiled.netlist === undefined) { $("netlist").textContent = String(compiled.detail); return; }
  $("netlist").textContent = compiled.netlist + (compiled.violations.length
    ? "\n* violations:\n" + compiled.violations.join("\n") : "")
    + ((compiled.warnings || []).length
      ? "\n* warnings (the circuit is legal, check that it is meant):\n"
      + compiled.warnings.join("\n") : "");
  const sim = await api("api/project/simulate", body);
  $("simsummary").innerHTML = kv([["engine ok", String(sim.ok)], ["analysis", $("analysis").value],
                                  ["cells", sim.compiled.cells.cells], ["instances", sim.compiled.cells.instances],
                                  ["mapped parts", sim.compiled.cells.mapped], ["runtime", sim.runtime_ms + " ms"]]);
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
  const res = await api("api/project/export", {document: state.doc, format, cell: state.cell,
                                                analysis: $("analysis").value, settings: settings()});
  if (res.data === undefined) { $("exportview").textContent = String(res.detail); return; }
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
}

async function loadLibrary() {
  try {
    const data = await api("api/project/library", {document: state.doc || {}});
    $("library").textContent = JSON.stringify(data, null, 2);
  } catch (err) { $("library").textContent = String(err); }
}

window.addEventListener("DOMContentLoaded", async () => {
  try {
    await loadExamples();
    await openExample();
    $("reload").onclick = openExample;
    $("check").onclick = run;
    $("openfile").onchange = (e) => openFile(e.target.files[0]);
    $("partition").onclick = partition;
    document.querySelectorAll("[data-format]").forEach(b => b.onclick = () => exportAs(b.dataset.format));
    $("analysis").onchange = run;
    $("save").onclick = () => {
      if (!K || !state.doc) return;
      K.saveProject(window.localStorage, $("saveName").value || state.name || "untitled", state.doc);
      refreshSaved();
    };
    $("openSaved").onclick = () => {
      if (!K) return;
      state.doc = K.loadProject(window.localStorage, $("saved").value);
      openLoaded();
    };
    $("deleteSaved").onclick = () => { if (K) { K.deleteProject(window.localStorage, $("saved").value); refreshSaved(); } };
    refreshSaved();
    await loadLibrary();
  } catch (err) {
    $("verdict").innerHTML = `<span class="bad">${err.message}</span>` +
      `<span class="warn">this screen needs the Kubara API (uvicorn backend.main:app).</span>`;
  }
});
