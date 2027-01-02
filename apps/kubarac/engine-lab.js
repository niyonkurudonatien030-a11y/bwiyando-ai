/* Kubara Engine Lab front end.
 * Talks only to /api/engine/*, i.e. the native engines in the kubara package.
 * Kept dependency-free like the rest of the studio so the whole project is one static site.
 */
/* ui-core.js is loaded before this file (plain <script>, so KubaraCore is a global by the time
   any of this runs).  The shared helpers replace what used to be a fifth private copy. */
const K = (typeof KubaraCore !== "undefined") ? KubaraCore : require("./ui-core.js");
const $ = (id) => document.getElementById(id);

/* Every colour this file paints is read from the design system, the way app.js renderScope() does
   it -- a literal here would be a colour no theme can change.  The second argument of tokens() is
   the fallback, so the canvas still draws if the sheet is missing. */
function paint() {
  return K.tokens({
    "--screen-bg": "#0a1420", "--screen-grid": "#29425b", "--screen-ink": "#c5d6e6",
    "--plot-1": "#2ec9e8", "--plot-2": "#5fb3ef", "--plot-3": "#d8cf4f", "--plot-4": "#6fd05a",
    "--plot-5": "#b18af5", "--plot-6": "#f27ac0",
    "--accent": "#22c7a5", "--line": "#2a4059", "--panel": "#142235"
  });
}
function seriesPalette() { const t = paint(); return [t.plot1, t.plot2, t.plot3, t.plot4, t.plot5, t.plot6]; }

const PANELS = ["nodes", "verify", "hier", "charges", "thermal", "log"];

const API = { health: "api/engine/health", analyze: "api/engine/analyze",
  examples: "api/engine/examples", thermal: "api/engine/thermal", sweep: "api/engine/temperature-sweep",
  specs: "api/engine/model-specs", verification: "api/engine/verification" };
const FALLBACK = [
  { name: "rc-lowpass", netlist: "* RC low-pass, fc = 1.59 kHz\nV1 IN 0 DC 0 AC 1\nR1 IN OUT 10k\nC1 OUT 0 10n\n.end\n" },
  { name: "diode-clipper", netlist: "* Diode clipper (hand-checkable load line)\nV1 IN 0 DC 10 AC 1\nR1 IN NODE 1k\nD1 NODE OUT KUBARA_D\nR2 OUT 0 2k\n.model KUBARA_D D(IS=2.52n RS=0.568 N=1.906)\n.end\n" },
  { name: "rlc-ringing", netlist: "* Underdamped series RLC step\nV1 IN 0 PULSE(0 5 0 1n 1n 20m 40m)\nR1 IN A 1\nL1 A B 1m\nC1 B 0 100n\n.end\n" },
  { name: "diode-reverse-recovery", netlist: "* M2: stored charge must be removed before the diode blocks\nV1 IN 0 PULSE(-5 5 0 1n 1n 200n 400n)\nR1 IN A 50\nD1 A 0 DM\nR2 A 0 1k\n.model DM D(IS=1e-15 N=1.0 TT=100n CJO=20p VJ=0.75 M=0.33 FC=0.5)\n.end\n" },
  { name: "mosfet-switching", netlist: "* M2: charge-conserved MOSFET switching\nVDD DD 0 DC 5\nM1 OUT IN 0 0 NM\nRL DD OUT 1k\nCLOAD OUT 0 20p\nV1 IN 0 PULSE(0 5 0 1n 1n 200n 400n)\n.model NM NMOS(LEVEL=1 VTO=0.8 KP=1.2e-4 LAMBDA=0.02 UO=600 L=1e-6 W=2e-5 CGSO=1e-9 CGDO=1e-9 CBD=1e-14 CBS=1e-14 PHI=0.35 GAMMA=0.6)\n.end\n" },
  { name: "bjt-freewheeling", netlist: "* M2: BJT storage time from stored base charge\nVCC VCC 0 DC 10\nRC VCC C 1k\nQ1 C B 0 QM\nRB B IN 10k\nV1 IN 0 PULSE(0 3 0 1n 1n 2u 4u)\n.model QM NPN(IS=1e-16 BF=200 VAF=80 CJE=22p CJC=7p TF=411p TR=46.9n)\n.end\n" },
  { name: "thermal-feedback", netlist: "* M3+ M2: self-heating Zener reference drift\nV1 IN 0 DC 20\nR1 IN A 1k\nD1 A 0 ZM THJA=180 CTH=0.008\nR2 A 0 3k\n.model ZM D(IS=1e-15 N=1.0 BV=5.6 IBV=1m TBV=0.4m CJO=8p)\n.end\n" },
  { name: "current-mirror", netlist: "* 1:1 NPN current mirror\nVCC VCC 0 DC 5\nRREF VCC NREF 4.3k\nQ1 NREF NREF 0 MIRROR_Q\nQ2 OUT NREF 0 MIRROR_Q\nRL VCC OUT 1k\n.model MIRROR_Q NPN(IS=1e-16 BF=200)\n.end\n" },
];
const state = { result: null, show: new Set(), sweep: null };

function analyseUrl(path) {
  const base = document.baseURI || location.href;
  if (base.startsWith("file:")) return path;               // static mode: same folder, no API
  return new URL(path, base).href;
}

function fmt(value, digits = 6) {
  if (value === null || value === undefined) return "—";
  if (typeof value === "string") return value;
  if (!isFinite(value)) return String(value);
  if (value !== 0 && (Math.abs(value) < 1e-3 || Math.abs(value) >= 1e5)) return value.toExponential(3);
  return Number(value.toFixed(digits)).toString();
}

function row(label, value, cls) {
  const el = document.createElement("div");
  el.className = "kv";
  const a = document.createElement("span"); a.textContent = label;
  const b = document.createElement("span"); b.textContent = value; if (cls) b.className = cls;
  el.append(a, b); return el;
}

function renderNodes(nodes) {
  const box = $("nodes"); box.replaceChildren();
  Object.entries(nodes || {}).forEach(([net, v]) => box.append(row("V(" + net + ")", fmt(v) + " V")));
  if (!Object.keys(nodes || {}).length) box.append(row("—", "no nodes"));
}

function renderVerification(v, analysis) {
  const box = $("verify"); box.replaceChildren();
  // The fields a run can honestly report depend on the analysis. Showing "converged: NO" for an AC
  // sweep -- whose verification block reports bias_converged, failed_points and the exact
  // magnitude/phase residuals instead -- made the panel contradict the result banner underneath it.
  const fields = [];
  const converged = analysis === "ac" ? v.bias_converged
    : (analysis === "dc" || analysis === "tran") ? (v.converged !== undefined ? v.converged : v.bias_converged)
      : v.converged;
  if (analysis === "tran") {
    fields.push(["converged", converged ? "yes" : "NO", converged ? "ok" : "bad"],
      ["integration", v.method || "trap"],
      ["steps accepted", v.accepted_steps ?? "—"], ["steps rejected", v.rejected_steps ?? "—",
      (v.rejected_steps || 0) > 40 ? "warn" : "ok"],
      ["newton iterations", v.newton_iterations ?? "—"],
      ["min / max step", fmt(v.min_step) + " / " + fmt(v.max_step)],
      ["worst local error", fmt(v.error_per_step_max), (v.error_per_step_max ?? 0) < 1 ? "ok" : "warn"],
      ["charge drift (max)", fmt(v.charge_conservation_max),
        Math.abs(v.charge_conservation_max || 0) < 1e-9 ? "ok" : "warn"],
      ["matrix size", v.matrix_size || v.size || "—"],
      ["dense fallbacks", v.dense_fallbacks ?? "—", (v.dense_fallbacks ?? 0) ? "warn" : "ok"]);
  } else if (analysis === "ac") {
    fields.push(["bias point converged", v.bias_converged ? "yes" : "NO", v.bias_converged ? "ok" : "bad"],
      ["bias newton iterations", v.bias_iterations ?? "—"],
      ["bias KCL imbalance", fmt(v.bias_kcl_residual_amperes) + " A",
        (v.bias_kcl_residual_amperes || 0) < 1e-9 ? "ok" : "warn"],
      ["small-signal points", v.points ?? "—"],
      ["failed points", (v.failed_points || []).length, (v.failed_points || []).length ? "bad" : "ok"],
      ["sweep", v.sweep_type || "—"],
      ["charge models", v.charge_models_active ? "on" : "off", v.charge_models_active ? "ok" : "warn"],
      ["dc gain cross-check", !v.dc_gain_check ? "—" : v.dc_gain_check.checked
        ? (v.dc_gain_check.consistent ? "checked, worst rel err " + fmt(v.dc_gain_check.worst_rel_err)
           : "MISMATCH worst rel err " + fmt(v.dc_gain_check.worst_rel_err))
        : "not checked: " + (v.dc_gain_check.reason || "no reason given"),
        !v.dc_gain_check ? "warn" : v.dc_gain_check.checked
          ? (v.dc_gain_check.consistent ? "ok" : "bad") : "warn"]);
  } else {
    fields.push(["converged", v.converged ? "yes" : "NO", v.converged ? "ok" : "bad"],
      ["newton iterations", v.iterations ?? "—"], ["strategy", v.strategy || "—"],
      ["residual (relative)", fmt(v.linear_residual_relative),
        (v.linear_residual_relative || 0) < 1e-8 ? "ok" : "warn"],
      ["KCL imbalance", (v.kcl_residual_amperes !== undefined ? fmt(v.kcl_residual_amperes) + " A"
        : (v.final_kcl_residual_amperes !== undefined ? fmt(v.final_kcl_residual_amperes) + " A" : "—")),
        Math.max(v.kcl_residual_amperes ?? 0, v.final_kcl_residual_amperes ?? 0) < 1e-9 ? "ok" : "warn"],
      ["power balance", v.power_relative_imbalance !== undefined ? fmt(v.power_relative_imbalance) : "—",
        (v.power_relative_imbalance ?? 0) < 1e-9 ? "ok" : "warn"],
      ["matrix size", v.matrix_size || (v.size ?? "—")],
      ["dense fallbacks", v.dense_fallbacks ?? "—", (v.dense_fallbacks ?? 0) ? "warn" : "ok"]);
  }
  if (v.points && analysis !== "ac") fields.push(["sweep points", v.points],
    ["failed points", (v.failed_points || []).length]);
  const trunc = v.diagnostics && v.diagnostics.truncated_before_stop;
  if (trunc) {
    fields.push(["reached tstop", "NO — stopped at " + fmt(trunc.reached_t_s) + " of "
      + fmt(trunc.requested_tstop_s) + " s", "bad"]);
  } else if (analysis === "tran" && v.diagnostics && v.diagnostics.reached_tstop) {
    fields.push(["reached tstop", "yes", "ok"]);
  }
  fields.forEach(([k, val, cls]) => box.append(row(k, String(val), cls)));
}

function renderHierarchy(result) {
  const box = $("hier"); if (!box) return;
  box.replaceChildren();
  const h = ((result.circuit || {}).hierarchy) || null;
  const instances = h && h.instances ? h.instances : [];
  if (!instances.length) { box.append(row("—", "flat netlist (no .subckt instances)")); return; }
  instances.forEach((i) => box.append(row(i.path + "  [" + i.cell + "]",
    i.bound_nets.join(" "), "ok")));
}

function renderCharges(result) {
  const table = $("charges"); if (!table) return; table.replaceChildren();
  const devices = ((result.data || {}).charges || {}).devices || {};
  const names = Object.keys(devices);
  const head = document.createElement("tr");
  ["device", "stored charge (C)", "capacitance (F)", "T (K)"].forEach((h) =>
    head.append(Object.assign(document.createElement("th"), { textContent: h })));
  const body = document.createElement("tbody"); body.append(head);
  names.forEach((name) => {
    const c = devices[name];
    const charges = [c.q_total, c.q_j, c.q_d, c.q_gate, c.q_channel, c.q_base, c.q_transit_forward]
      .filter((v) => typeof v === "number" && v !== 0).map((v) => fmt(v)).join(" / ");
    const caps = [c.c_total, c.c_junction, c.cgg, c.c_be, c.cgs, c.c_depletion].filter((v) =>
      typeof v === "number" && Math.abs(v) > 0).map((v) => fmt(v)).join(" / ");
    const tr = document.createElement("tr");
    [name + " (" + (c.type || "") + ")", charges || "—", caps || "—", fmt(c.temperature_k, 2)]
      .forEach((cell) => tr.append(Object.assign(document.createElement("td"), { textContent: cell })));
    body.append(tr);
  });
  table.append(body);
  if (!names.length) {
    const note = document.createElement("div");
    note.className = "kv"; note.innerHTML = "<span>no charge-bearing device in this netlist</span><span>—</span>";
    table.append(note);
  }
}

function renderThermal(result) {
  const box = $("thermal"); if (!box) return; box.replaceChildren();
  const thermal = (result.data || {}).thermal || {};
  const mode = thermal.mode || (result.verification || {}).temperature_mode || "fixed";
  box.append(row("thermal mode", mode, mode === "coupled" ? "ok" : ""));
  if (mode === "sweep") {
    const points = ((state.sweep || {}).data || {}).points || [];
    box.append(row("sweep points", String(points.length)));
    points.slice(0, 12).forEach((p) => box.append(row(
      fmt(p.temperature_c, 1) + " °C", "ΣP=" + fmt((p.dissipation || {}).__total__ ?? p.power, 4) + " W")));
    return;
  }
  const devices = thermal.devices || {};
  Object.keys(devices).forEach((name) => {
    const d = devices[name];
    box.append(row(name + " junction", fmt(d.temperature_k, 2) + " K (" + fmt(d.temperature_c, 2) + " °C)"));
    box.append(row(name + " rise", "+" + fmt(d.rise_k, 3) + " K", d.rise_k > 40 ? "warn" : "ok"));
    box.append(row(name + " dissipation", fmt(d.dissipated_w, 5) + " W"));
    if (d.time_constant_s) box.append(row(name + " τ_th", fmt(d.time_constant_s, 3) + " s"));
  });
  const steady = thermal.temperature_k || {};
  Object.keys(steady).forEach((name) => {
    box.append(row(name + " steady Tj", fmt(steady[name], 2) + " K"));
    box.append(row(name + " P (coupled)", fmt((thermal.power_w || {})[name], 5) + " W"));
  });
  const gain = thermal.loop_gain || {};
  Object.keys(gain).forEach((name) => box.append(row(name + " |Rth·dP/dT|",
    fmt(Math.abs(gain[name]), 4), Math.abs(gain[name]) > 0.7 ? "warn" : "ok")));
  if (thermal.iterations !== undefined) box.append(row("coupling passes", String(thermal.iterations)));
  if (thermal.passes) box.append(row("thermal passes (transient)", String(thermal.passes)));
  const diss = (thermal.dissipation_w || {});
  Object.keys(diss).forEach((name) => box.append(row(name + " dissipated",
    fmt(diss[name].watts, 5) + " W (rise " + fmt(diss[name].junction_rise_k, 3) + " K)")));
  if (!Object.keys(devices).length && !Object.keys(steady).length && !Object.keys(diss).length)
    box.append(row("—", "no THJA=/CTH= path in this netlist"));
}

function renderElements(list) {
  const table = $("elements"); table.replaceChildren();
  const head = document.createElement("tr");
  ["device", "type", "v", "i", "p"].forEach((h) => head.append(Object.assign(document.createElement("th"), { textContent: h })));
  const body = document.createElement("tbody"); body.append(head);
  (list || []).slice(0, 40).forEach((item) => {
    const tr = document.createElement("tr");
    [item.name, item.type, fmt(item.v), fmt(item.i), fmt(item.p)].forEach((cell) =>
      tr.append(Object.assign(document.createElement("td"), { textContent: cell })));
    body.append(tr);
  });
  table.append(body);
}

let PALETTE = seriesPalette();                                 // tokens, not literals
function drawSweep() {
  const canvas = $("scope2"); if (!canvas) return;
  const ctx = canvas.getContext("2d"); const ink = paint();
  PALETTE = seriesPalette();
  ctx.fillStyle = ink.screenBg; ctx.fillRect(0, 0, canvas.width, canvas.height);
  const sweep = (state.sweep || {}).data;
  if (!sweep || !(sweep.points || []).length) {
    ctx.fillStyle = ink.screenInk; ctx.font = "12px ui-monospace,monospace";
    ctx.fillText("temperature sweep: run the Temperature sweep analysis (or coupled thermal) to fill this plot", 18, 30);
    canvasState("scope2", "no data yet — run a temperature sweep");
    return;
  }
  const xs = sweep.temperatures_c;
  const series = [];
  const keys = sweep.points[0].elements ? sweep.points[0].elements.map((e) => e.name) : [];
  const wanted = keys.length ? keys.slice(0, 4) : Object.keys(sweep.points[0].node_voltages || {}).slice(0, 4);
  wanted.forEach((key) => {
    const values = sweep.points.map((p) => {
      if (p.elements) { const hit = p.elements.find((e) => e.name === key) || {}; return hit.v ?? hit.id ?? hit.p ?? NaN; }
      return (p.node_voltages || {})[key];
    });
    if (values.every((v) => isFinite(v))) series.push({ name: key, values });
  });
  const w = canvas.width - 66, h = canvas.height - 44;
  let lo = Infinity, hi = -Infinity;
  series.forEach((s) => s.values.forEach((v) => { lo = Math.min(lo, v); hi = Math.max(hi, v); }));
  if (!series.length || lo === hi) { hi = lo + 1; }
  const xlo = Math.min(...xs), xhi = Math.max(...xs);
  ctx.strokeStyle = ink.screenGrid; ctx.fillStyle = ink.screenInk; ctx.font = "11px ui-monospace,monospace";
  for (let g = 0; g <= 4; g++) {
    const yy = 16 + (h * g) / 4, value = hi - ((hi - lo) * g) / 4;
    ctx.beginPath(); ctx.moveTo(52, yy); ctx.lineTo(52 + w, yy); ctx.stroke();
    ctx.fillText(fmt(value, 4), 4, yy + 4);
  }
  series.forEach((s, index) => {
    ctx.strokeStyle = PALETTE[index % PALETTE.length]; ctx.lineWidth = 1.8; ctx.beginPath();
    s.values.forEach((v, i) => {
      const px = 52 + (w * ((xs[i] - xlo) / ((xhi - xlo) || 1)));
      const py = 16 + h - (h * (v - lo) / (hi - lo));
      i ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
    });
    ctx.stroke();
  });
  ctx.fillStyle = ink.screenInk;
  ctx.fillText("temperature (degC)", 52 + w - 150, canvas.height - 6);
  const box = $("verify");
  if (box) box.append(row("sweep traces", series.map((t) => t.name).join(", ") || "none"));
}

function drawWaves() {
  const canvas = $("scope"), ctx = canvas.getContext("2d"); const ink = paint();
  PALETTE = seriesPalette();
  ctx.fillStyle = ink.screenBg; ctx.fillRect(0, 0, canvas.width, canvas.height);
  const result = state.result;
  if (!result) return;
  const data = result.data || {};
  const x = data.time || data.frequencies || [];
  const series = data.series || data.magnitudes || {};
  const names = [...state.show].filter((n) => series[n] && series[n].length);
  canvasState("scope", names.length ? "traces shown: " + names.join(", ")
    : (Object.keys(series).length ? "series are available but none is selected — pick one below the plot"
      : (result ? "no waveform: a " + result.analysis + " analysis returns no series"
        : "no data yet — press Run analysis")));
  const w = canvas.width - 66, h = canvas.height - 40;
  ctx.strokeStyle = ink.screenGrid; ctx.fillStyle = ink.screenInk; ctx.font = "11px ui-monospace,monospace";
  let lo = Infinity, hi = -Infinity;
  names.forEach((n) => series[n].forEach((v) => { if (isFinite(v)) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }));
  if (!names.length || lo === Infinity) { ctx.fillText("no series selected — pick a trace below the plot", 20, 30); return; }
  if (hi - lo < 1e-12) { hi = lo + 1; }
  const logx = !!data.frequencies;
  const xlo = logx ? Math.log10(Math.max(x[0], 1e-12)) : x[0];
  const xhi = logx ? Math.log10(Math.max(x[x.length - 1], xlo + 1)) : x[x.length - 1];
  for (let g = 0; g <= 4; g++) {
    const yy = 20 + (h * g) / 4, value = hi - ((hi - lo) * g) / 4;
    ctx.beginPath(); ctx.moveTo(52, yy); ctx.lineTo(52 + w, yy); ctx.stroke();
    ctx.fillText(fmt(value, 4), 4, yy + 4);
  }
  names.forEach((n, index) => {
    ctx.strokeStyle = PALETTE[index % PALETTE.length]; ctx.lineWidth = 1.8; ctx.beginPath();
    x.forEach((t, i) => {
      const v = series[n][i]; if (!isFinite(v)) return;
      const tx = logx ? Math.log10(Math.max(t, 1e-12)) : t;
      const px = 52 + (w * (tx - xlo)) / (xhi - xlo || 1);
      const py = 20 + h - (h * (v - lo)) / (hi - lo);
      i ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
    });
    ctx.stroke();
  });
  ctx.fillStyle = ink.screenInk;
  ctx.fillText(logx ? "frequency (Hz)" : "time (s)", 52 + w - 90, canvas.height - 6);
}

function renderLegend() {
  const box = $("legend"); box.replaceChildren();
  const data = (state.result && state.result.data) || {};
  const series = data.series || data.magnitudes || {};
  const names = Object.keys(series);
  if (!names.length) {
    const note = document.createElement("span");
    note.className = "empty";
    note.textContent = state.result ? "this analysis returns no plot series"
      : "no traces yet — run an analysis";
    box.append(note);
    return;
  }
  names.forEach((name) => {
    const on = state.show.has(name);
    const chip = document.createElement("button");
    chip.className = "chip"; chip.type = "button"; chip.textContent = name;
    chip.setAttribute("aria-pressed", String(on));      // the .chip[aria-pressed] rule paints it
    chip.onclick = () => { on ? state.show.delete(name) : state.show.add(name);
      renderLegend(); drawWaves(); };
    box.append(chip);
  });
}

const CANVAS_LABEL = { scope: "Waveform plot", scope2: "Temperature sweep plot" };
/* A <canvas> has no text a screen reader can reach, so what it currently shows -- data, or the
   reason there is none -- is written into its accessible name every time it is (re)drawn. */
function canvasState(id, text) {
  const el = $(id);
  if (el) el.setAttribute("aria-label", CANVAS_LABEL[id] + ": " + text);
}

function showEmpty() {
  const note = (id, text) => { const box = $(id); if (box) box.innerHTML = '<div class="empty">'
    + K.esc(text) + "</div>"; };
  $("meta").textContent = "no result";
  const table = $("elements"); if (table) table.replaceChildren();
  note("nodes", "no node voltages: the analysis returned none");
  note("verify", "no verification evidence");
  note("hier", "no hierarchy data");
  note("thermal", "no thermal path in this netlist");
  renderLegend(); drawWaves(); drawSweep();
}

function render() {
  const result = state.result; if (!result) return;
  $("meta").textContent = `${result.engine} ${result.version} · ${result.analysis} · ${fmt(result.runtime_ms, 1)} ms`;
  const data = result.data || {};
  if (result.analysis === "dc") { renderNodes(data.node_voltages); renderElements(data.elements); }
  else if (result.analysis === "ac") { renderNodes({}); renderElements([]); }
  else { renderNodes({}); renderElements(data.final_elements || []); }
  renderCharges(result); renderThermal(result); renderHierarchy(result);
  renderVerification(result.verification || {}, result.analysis);
  state.show = new Set(Object.keys(data.series || data.magnitudes || {}).slice(0, 3));
  renderLegend(); drawWaves(); drawSweep();
  const lines = [];
  if (result.errors && result.errors.length) lines.push("ERRORS: " + result.errors.join("\n"));
  if (result.warnings && result.warnings.length) lines.push("WARNINGS: " + result.warnings.join("\n"));
  const trace = (result.verification || {}).trace;
  if (Array.isArray(trace) && trace.length) lines.push("Newton trace:\n" + trace.map((t) =>
    `  ${t.index}  step=${fmt(t.max_step)}  residual=${fmt(t.residual_relative)}${t.damped ? "  (damped)" : ""}`).join("\n"));
  $("log").textContent = lines.join("\n\n") || "Clean run: converged, KCL satisfied, power balanced.";
  $("log").className = result.ok ? "ok" : "bad";
}

function physicsSettings() {
  /* M2 controls: temperature, charge models and the thermal path are real engine inputs. */
  const settings = {};
  const temperature = parseFloat($("temp").value);
  if (isFinite(temperature) && temperature > 0) settings.temperature = temperature;
  if ($("chargeModel").value === "off") settings.charges = false;
  return settings;
}

async function runSweep(innerAnalysis) {
  const body = {
    netlist: $("netlist").value, analysis: innerAnalysis === "tran" ? "tran" : "dc",
    start: parseFloat($("tsweepStart").value) || 250, stop: parseFloat($("tsweepStop").value) || 400,
    points: parseInt($("tsweepPoints").value, 10) || 7,
    tstop: parseFloat($("p1").value) || undefined, tstep: parseFloat($("p2").value) || undefined,
  };
  const payload = await K.postJSON(analyseUrl(API.sweep), body);   // typed ApiError on a 4xx
  state.sweep = payload;
  return payload;
}

async function run() {
  const analysis = $("analysis").value;
  const settings = physicsSettings();
  const p1 = $("p1").value.trim(), p2 = $("p2").value.trim();
  if (analysis === "tran") { settings.tstop = p1; settings.tstep = p2; settings.method = $("method").value; }
  if (analysis === "ac") { settings.start = p1; settings.stop = p2; settings.points = 40; settings.sweep = "dec"; }
  if (analysis === "dc-sweep") { settings.start = p1; settings.stop = p2; settings.points = 25; settings.source = ($("sweepSource") || {}).value || undefined; }
  if ($("thermalMode").value === "coupled") {
    settings.self_heating = true;
    const ambient = parseFloat($("ambient").value);
    if (isFinite(ambient) && ambient > 0) settings.ambient_temperature = ambient;
    settings.thermal_tolerance = 1e-4; settings.thermal_passes = 60;
  }
  $("run").disabled = true; K.setBusy(PANELS, true);
  $("log").textContent = "Solving with the native engine…"; $("log").className = "";
  state.sweep = null;
  try {
    if (analysis === "temp-sweep") { await runSweep("dc"); }
    const endpoint = ($("thermalMode").value === "coupled" && analysis !== "temp-sweep")
      ? API.thermal : API.analyze;
    const request = endpoint === API.thermal
      ? { netlist: $("netlist").value, analysis: analysis === "temp-sweep" ? "dc" : analysis,
          ambient_temperature: parseFloat($("ambient").value) || parseFloat($("temp").value) || 300,
          thermal_tolerance: 1e-4, thermal_passes: 60,
          rth_k_per_w: parseFloat($("rth").value) || null,
          cth_j_per_k: parseFloat($("cth").value) || null,
          settings: (() => { delete settings.self_heating; return settings; })() }
      : { netlist: $("netlist").value, analysis: analysis === "temp-sweep" ? "dc" : analysis, settings };
    // A 400 is a real answer here (a bad netlist is the user's bug, not a broken page): the
    // engine's refusal text is shown, the panels go to their stated empty state, and nothing in
    // this file later assumes a result object exists.
    const payload = await K.postJSON(analyseUrl(endpoint), request, { tolerate: [400] });
    if (payload && payload.detail !== undefined && payload.data === undefined) {
      $("log").textContent = "Engine refused: " + payload.detail
        + "\nNo result is shown: a refused run produces numbers nobody can check.";
      $("log").className = "bad"; state.result = null; showEmpty(); return;
    }
    state.result = payload; render();
  } catch (error) {
    $("log").textContent = "Native engine endpoint unavailable (" + error.message + ").\n" +
      "Open this page through the API (python -m http.server works for the editor; the engine needs\n" +
      "  uvicorn backend.main:app --port 10000  or  docker compose up).\n" +
      "Use scripts/run_engine.py to run the same analyses on the command line.";
    $("log").className = "warn";
  } finally { $("run").disabled = false; K.setBusy(PANELS, false); }
}

async function boot() {
  $("netlist").value = FALLBACK[0].netlist;
  try {
    const data = await K.getJSON(analyseUrl(API.examples), { tolerate: [400, 404] });
    if (data && data.examples && data.examples.length) {
      $("examples").replaceChildren();
      data.examples.forEach((example) => {
        const chip = document.createElement("button");
        chip.className = "chip"; chip.type = "button"; chip.textContent = example.name;
        chip.onclick = () => { $("netlist").value = example.netlist; run(); };
        $("examples").append(chip);
      });
      $("netlist").value = data.examples[0].netlist;
    }
  } catch (err) { console.error(err.message); /* offline: the fallbacks above still work */ }
  try {
    const health = await K.getJSON(analyseUrl(API.health));
    $("engineBadge").textContent = `engine: ${health.native_engine} ${health.version || ""} · native`;
    $("engineBadge").title = "Runs without ngspice: " + JSON.stringify(health.capabilities || {});
  } catch (err) { $("engineBadge").textContent = "engine: static preview (API offline)";
    $("engineBadge").title = err.message; }        // expected offline path: not a console error
    /* kubara-ui.js fires this after it switches the theme; the canvases were painted with the
     colours read at the time, so they are repainted from the tokens of the new theme. */
  window.addEventListener("kubara:theme", () => { drawWaves(); drawSweep(); });
  $("analysis").onchange = () => {
    const a = $("analysis").value;
    $("p1w").querySelector(".u").textContent = (a === "ac" || a === "dc-sweep" || a === "temp-sweep") ? "start" : "stop";
    $("p2w").querySelector(".u").textContent = (a === "ac" || a === "dc-sweep" || a === "temp-sweep") ? "stop" : "step";
    $("p1").value = a === "tran" ? "5e-4" : "10";
    $("p2").value = a === "tran" ? "2e-6" : (a === "ac" ? "1e6" : "10");
    if (a === "dc") { $("p1").value = $("p2").value = ""; }
    run();
  };
  ["temp", "thermalMode", "rth", "cth", "ambient", "chargeModel", "tsweepStart", "tsweepStop",
   "tsweepPoints"].forEach((id) => { const el = $(id); if (el) el.onchange = run; });
  $("run").onclick = run;
  $("clear").onclick = () => {
    state.result = null; $("meta").textContent = ""; $("log").textContent = "Cleared.";
    $("elements").replaceChildren(); renderCharges({ data: {} });
    state.sweep = null; showEmpty();
  };
  $("file").onchange = (event) => {
    const file = event.target && event.target.files && event.target.files[0]; if (!file) return;
    compileFile(file);
  };
  run();
}

async function compileFile(file) {
  K.setBusy(["log", "nodes", "verify"], true);
  try {
    const text = await file.text();
    const payload = await K.api(analyseUrl("api/engine/netlist"),
                                { body: text, tolerate: [400] });
    if (payload && payload.detail && payload.netlist === undefined) {
      $("log").textContent = "Compile refused: " + payload.detail; $("log").className = "bad"; return;
    }
    if (payload && payload.netlist !== undefined) {
      $("netlist").value = payload.netlist;
      $("log").textContent = "Compiled from schematic. Nets: " + Object.keys(payload.nets || {}).length +
        ". Design-rule violations: " + (payload.violations || []).length +
        (payload.violations && payload.violations.length ? "\n" + payload.violations.join("\n") : "");
      $("log").className = (payload.violations || []).length ? "warn" : "ok";
      run();
    }
  } catch (error) {
    $("log").textContent = "Compile endpoint unavailable: " + error.message;
    $("log").className = "warn";
    console.error(error.message);
  } finally { K.setBusy(["log", "nodes", "verify"], false); }
}
boot();
