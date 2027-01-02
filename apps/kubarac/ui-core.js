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

  /* --- v0.16: the shared screen plumbing -------------------------------------------------------
     Five lab screens each carried their own copy of `esc` + a POST helper + a verdict writer, and
     five slightly different ideas about what a failed request means.  One copy lives here now; the
     pages import it through the KubaraCore global (they are classic scripts, so no import graph
     exists to get the order wrong).

     Rules this version keeps from the best of the five:
       * the body is ALWAYS escaped before it reaches innerHTML (`esc`),
       * a non-2xx answer throws a typed ApiError whose message is readable in a verdict box,
         including the FastAPI `detail` (which is a list for a 422),
       * a request that cannot be made (offline, aborted) fails as a value, never as an
         unhandled rejection,
       * a slow endpoint is abandoned after a timeout instead of hanging the panel forever.
     The AbortController / setTimeout probes are here because tests/test_v10_fixes.py and
     tests/test_v11.py execute these exact screens inside a Node `vm` that has neither.           */

  var DEFAULT_TIMEOUT_MS = 30000;

  function ApiError(message, status, detail) {
    var base = Error.call(this, message);
    this.name = "ApiError";
    this.message = message;
    this.status = status || 0;                    /* 0 == the request never completed */
    this.detail = detail === undefined ? "" : detail;
    this.stack = base.stack;
  }
  ApiError.prototype = Object.create(Error.prototype);
  ApiError.prototype.constructor = ApiError;

  function readableDetail(status, raw) {
    var text = String(raw === undefined || raw === null ? "" : raw).trim();
    if (text) {
      try {
        var parsed = JSON.parse(text);
        var detail = parsed && parsed.detail !== undefined ? parsed.detail : parsed;
        if (Array.isArray(detail)) {                       /* FastAPI 422: a list of field errors */
          detail = detail.map(function (item) {
            if (item && typeof item === "object") {
              var where = Array.isArray(item.loc) ? item.loc.join(".") : "";
              return (where ? where + ": " : "") + String(item.msg || item.type || JSON.stringify(item));
            }
            return String(item);
          }).join("; ");
        } else if (detail && typeof detail === "object") {
          detail = JSON.stringify(detail);
        }
        text = String(detail);
      } catch (err) { /* an HTML error page: show its first characters instead of nothing */ }
    }
    if (!text) text = status === 404 ? "no such endpoint" : status === 0 ? "no answer"
      : status === 500 ? "the API raised an exception" : "no explanation returned";
    return text.slice(0, 240);
  }

  /* api(path) issues a GET; api(path, {body:{...}}) issues a POST with a JSON body.
     options: {body, method, headers, timeout (ms, 0 = never), tolerate: [400] -- statuses whose
     JSON body is returned as a result rather than thrown, because the payload IS the answer.}     */
  function api(path, options) {
    var opts = options || {};
    var method = opts.method || (opts.body === undefined ? "GET" : "POST");
    var timeout = opts.timeout === undefined ? DEFAULT_TIMEOUT_MS : opts.timeout;
    var init = { method: method };
    if (opts.body !== undefined) {
      init.headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
      init.body = typeof opts.body === "string" ? opts.body : JSON.stringify(opts.body);
    } else if (opts.headers) {
      init.headers = Object.assign({}, opts.headers);
    }
    var timer = null;
    if (typeof AbortController !== "undefined" && timeout > 0 && typeof setTimeout === "function") {
      var controller = new AbortController();
      init.signal = controller.signal;
      timer = setTimeout(function () { controller.abort(); }, timeout);
    }
    var stop = function () { if (timer !== null && typeof clearTimeout === "function") clearTimeout(timer); };
    return globalFetch(path, init).then(function (res) {
      stop();
      var ok = res && (res.ok === true || res.status === 200);
      var tolerated = (opts.tolerate || []).indexOf(res.status) !== -1;
      if (!ok && !tolerated) {
        return res.text().then(function (raw) {
          throw new ApiError(path + " -> HTTP " + res.status + ": " + readableDetail(res.status, raw),
                             res.status, raw);
        }, function () {
          throw new ApiError(path + " -> HTTP " + res.status, res.status, "");
        });
      }
      return res.json().catch(function () { return {}; });
    }, function (err) {
      stop();
      var why = err && err.name === "AbortError" ? "timed out after " + timeout + " ms"
        : "could not reach the API (" + String((err && err.message) || err || "unknown") + ")";
      throw new ApiError(path + " " + why, 0, String((err && err.name) || ""));
    });
  }
  function globalFetch(path, init) {
    if (typeof fetch === "function") return fetch(path, init);
    return Promise.reject(new ApiError(path + ": this screen has no fetch() -- open it through the API", 0));
  }
  function getJSON(path, options) { return api(path, Object.assign({}, options)); }
  function postJSON(path, body, options) {
    return api(path, Object.assign({}, options, { body: body === undefined ? {} : body, method: "POST" }));
  }

  /* The one verdict writer: text is escaped, colour never carries the meaning alone (the word is
     written too), and it works on an element, an id, or a list of both. */
  function verdict(target, cls, text, extra) {
    var html = '<span class="' + esc(cls || "") + '">' + esc(text) + "</span>"
      + (extra ? " <span>" + esc(extra) + "</span>" : "");
    elements(target).forEach(function (el) { el.innerHTML = html; });
    return html;
  }
  function esc(value) { return escapeText(value); }
  function elements(target) {
    if (!target) return [];
    var many;
    if (typeof target === "string" || target.documentElement || target.nodeType) many = [target];
    else if (Array.isArray(target)) many = target;
    else if (typeof target.length === "number") many = Array.prototype.slice.call(target);
    else many = [target];
    return many.map(function (item) {                       /* ids resolve to elements */
      if (!item) return null;
      if (typeof item === "string") return document.getElementById(item);
      if (item.documentElement) return document.body;
      return item;
    }).filter(Boolean);
  }

  /* aria-busy while a request runs.  Feature-detected: the Node screen harnesses hand out element
     stubs that have an innerHTML but no setAttribute, and a shell that throws there would turn a
     passing screen test into an unrelated crash. */
  function setBusy(targets, busy) {
    elements(targets).forEach(function (el) {
      if (!el || typeof el.setAttribute !== "function") return;
      if (busy) el.setAttribute("aria-busy", "true");
      else el.removeAttribute("aria-busy");
    });
    return !!busy;
  }

  /* Moving the caret to a target that a click just produced.  Strings (element ids) and live
     regions are accepted, because pages hand this either a container id or document.body;
     `focus()` on a plain <div> does nothing in Chromium unless it is focusable, so the shell marks
     it focusable for the duration and unmarks it -- see also the skip-link target on every page. */
  function focus(target) {
    elements(target).forEach(function (el) {
      if (!el || typeof el.focus !== "function") return;
      if (typeof el.setAttribute === "function" && el.tagName !== "BUTTON"
          && el.tagName !== "A" && el.tagName !== "INPUT" && el.tagName !== "SELECT"
          && el.tagName !== "TEXTAREA" && !el.hasAttribute("tabindex")) {
        el.setAttribute("tabindex", "-1");
        if (typeof el.addEventListener === "function") {
          el.addEventListener("blur", function () { el.removeAttribute("tabindex"); }, { once: true });
        }
      }
      try { el.focus({ preventScroll: false }); }
      catch (err) { try { el.focus(); } catch (again) { /* a stub DOM: nothing to focus */ } }
    });
  }

  /* A busy stretch: mark the panel, run the work, report any failure in the panel instead of
     leaving an unhandled rejection, and always clear the flag. */
  function busyRun(targets, action, report) {
    setBusy(targets, true);
    return Promise.resolve().then(action).then(function (done) {
      setBusy(targets, false);
      return done;
    }, function (err) {
      setBusy(targets, false);
      var message = (err && err.message) ? String(err.message) : String(err);
      if (typeof report === "function") report(message, err);          // the panel says it
      /* One console.error, and only when no reporter was given: a page that writes the failure into
         a live region has already said it, and a second copy in the console reads like a crash. */
      else if (typeof console !== "undefined" && console.error) console.error(message);
      return null;                                                      // never an unhandled rejection
    });
  }

  /* tokens({--name: fallback, ...}) reads the design system for anything painted by script -- a
     canvas in Engine Lab, an SVG plot in EM Lab.  A computed style is the ONLY correct source:
     a literal here is a colour that no theme can change.  app.js renderScope() does the same read;
     every name keeps a fallback so a page without the sheet still draws something legible.        */
  function tokens(map) {
    var out = {};
    var css = (typeof getComputedStyle === "function" && typeof document !== "undefined"
               && document.documentElement)
      ? getComputedStyle(document.documentElement) : null;
    Object.keys(map).forEach(function (key) {
      var read = css && typeof css.getPropertyValue === "function"
        ? String(css.getPropertyValue(key) || "").trim() : "";
      /* --screen-bg becomes screenBg, so a caller writes ink.screenBg and not ink["screen-bg"] */
      var name = key.replace(/^-+/, "").replace(/-([a-z0-9])/g, function (m, c) { return c.toUpperCase(); });
      out[name] = read || map[key];
    });
    return out;
  }

  return { escapeText: escapeText, readStore: readStore, saveProject: saveProject,
           listProjects: listProjects, loadProject: loadProject, deleteProject: deleteProject,
           exportFilename: exportFilename, findingsRows: findingsRows, treeItems: treeItems,
           studySummary: studySummary, modelRows: modelRows, STORE_KEY: STORE_KEY, num: num,
           esc: esc, api: api, getJSON: getJSON, postJSON: postJSON, ApiError: ApiError,
           verdict: verdict, setBusy: setBusy, busyRun: busyRun, elements: elements,
           focus: focus,
           readableDetail: readableDetail, tokens: tokens };
});
