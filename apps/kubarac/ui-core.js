/* Kubara UI core (since v0.10): the pure logic the browser screens use.
   It is a CommonJS module *and* a browser global, so `tests/test_v10.py` executes this exact file in
   Node instead of trusting a text search of the screen. */
(function (root, factory) {
  const api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root) root.KubaraCore = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";
  const escapeText = (value) => String(value === null || value === undefined ? "" : value)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  const num = (value, digits) => (typeof value === "number" && isFinite(value))
    ? value.toFixed(digits === undefined ? 6 : digits) : String(value);

  /* --- project storage: saved designs live in the browser, keyed and versioned -------------- */
  const STORE_KEY = "kubara.projects.v1";
  function readStore(storage) {
    if (!storage) return {};
    let raw = null;
    try { raw = storage.getItem(STORE_KEY); } catch (err) { return { __error: String(err) }; }
    if (!raw) return {};
    let parsed;
    try { parsed = JSON.parse(raw); } catch (err) { return { __corrupt: raw }; }
    return (parsed && typeof parsed === "object" && !Array.isArray(parsed)) ? parsed : { __corrupt: raw };
  }
  function writeStore(storage, table) {
    if (!storage) return false;
    storage.setItem(STORE_KEY, JSON.stringify(table));
    return true;
  }
  function saveProject(storage, name, document) {
    const key = String(name || "").trim();
    if (!key) throw new Error("saveProject: a project needs a name");
    if (!document || typeof document !== "object" || !Array.isArray(document.parts))
      throw new Error("saveProject: the document has no parts array -- refusing to store junk");
    const table = readStore(storage);
    if (table.__corrupt) throw new Error("saveProject: stored data is not valid JSON; clear it first");
    const stamp = new Date().toISOString();
    table[key] = { name: key, savedAt: stamp, cells: (document.cells || []).length,
                   parts: document.parts.length, document: document };
    writeStore(storage, table);
    return { name: key, savedAt: stamp, count: Object.keys(table).length };
  }
  function listProjects(storage) {
    const table = readStore(storage);
    if (table.__corrupt) return [{ name: "(corrupt store)", cells: 0, parts: 0, savedAt: "" }];
    return Object.keys(table).sort().map(function (key) {
      const entry = table[key] || {};
      return { name: key, cells: entry.cells || 0, parts: entry.parts || 0, savedAt: entry.savedAt || "" };
    });
  }
  function loadProject(storage, name) {
    const table = readStore(storage);
    const entry = table[name];
    if (!entry || !entry.document) throw new Error("loadProject: '" + name + "' is not saved here");
    return entry.document;
  }
  function deleteProject(storage, name) {
    const table = readStore(storage);
    const existed = Object.prototype.hasOwnProperty.call(table, name);
    delete table[name];
    writeStore(storage, table);
    return existed;
  }
  function exportFilename(name, format) {
    const safe = String(name || "project").replace(/[^A-Za-z0-9._-]+/g, "_").slice(0, 64) || "project";
    const ext = { json: "json", "bom-csv": "csv", "nets-csv": "csv", netlist: "cir", svg: "svg", pdf: "pdf" };
    return safe + "." + (ext[format] || "txt");
  }

  /* --- rendering helpers shared by Project Lab and Automation Lab --------------------------- */
  function findingsRows(findings) {
    return (findings || []).map(function (f) {
      return { code: escapeText(f.code), severity: escapeText(f.severity),
               where: escapeText(f.where), message: escapeText(f.message),
               fix: escapeText(f.fix || ""), css: f.severity === "error" ? "bad" : "warn" };
    });
  }
  function treeItems(cells) {
    return (cells || []).map(function (cell) {
      const ports = (cell.ports || []).map(function (p) {
        return escapeText(p.name) + (p.kind === "bus" ? "[" + escapeText(p.width) + "]" : "")
          + ":" + escapeText(p.direction);
      }).join(" ") || "no ports";
      return { path: escapeText(cell.path), id: escapeText(cell.id), ports: ports,
               parts: escapeText(cell.parts) };
    });
  }
  function studySummary(study) {
    const band = (study.worst_case && study.worst_case.band) || {};
    const probe = Object.keys(band)[0];
    const mc = (study.monte_carlo && study.monte_carlo.statistics) || {};
    return {
      nominal: probe ? num(study.nominal[probe]) : "-",
      band: probe ? num(band[probe][0]) + " .. " + num(band[probe][1]) : "-",
      corners: study.worst_case ? escapeText(study.worst_case.corner_count) : "-",
      mcMean: probe && mc[probe] ? num(mc[probe].mean) : "-",
      mcStd: probe && mc[probe] ? num(mc[probe].std, 4) : "-",
      yieldPct: study.monte_carlo && study.monte_carlo.yield && study.monte_carlo.yield[probe]
        ? num(study.monte_carlo.yield[probe].yield_pct, 1) + " %" : "no spec given",
      faults: study.faults ? escapeText(study.faults.detected) + " detected / "
        + escapeText(study.faults.undetected) + " blind" : "-",
      dominant: (study.sensitivity && study.sensitivity.ranked && study.sensitivity.ranked[0]) || "-"
    };
  }
  function modelRows(models) {
    return (models || []).map(function (m) {
      return { id: escapeText(m.id), subsystem: escapeText(m.subsystem), kind: escapeText(m.kind),
               status: escapeText(m.status), approximation: escapeText((m.approximations || [])[0] || "") };
    });
  }
  return { escapeText: escapeText, readStore: readStore, saveProject: saveProject,
           listProjects: listProjects, loadProject: loadProject, deleteProject: deleteProject,
           exportFilename: exportFilename, findingsRows: findingsRows, treeItems: treeItems,
           studySummary: studySummary, modelRows: modelRows, STORE_KEY: STORE_KEY, num: num };
});
