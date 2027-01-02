/* Kubara Physics Lab (since v0.13). Every number comes from /api/physics/* — which calls the
   same kubara.noise / kubara.heat / kubara.mech code the CLI and tests verify against
   hand arithmetic. The panel only displays what the engine produced, and it states the
   formula (mech answers embed it, noise embeds its constants).
   v0.16: the page's own esc/post/verdict trio is gone -- ui-core.js exports one copy and this
   screen uses it.  `heat` now paints its result into `#heatOut` and the RMS row into its own
   `#noiseRms` element instead of insertAdjacentHTML, which used to add another copy of the row on
   every repeat run. */
const K = (typeof KubaraCore !== "undefined") ? KubaraCore : require("./ui-core.js");
const $ = (id) => document.getElementById(id);
const esc = K.esc;
const post = K.postJSON;
const verdict = (el, cls, text, extra) => K.verdict(el, cls, text, extra);

function number(id, label) {
  const el = $(id);
  const raw = el ? String(el.value).trim() : "";
  const value = Number(raw);
  if (!raw || !isFinite(value)) throw new Error(label + ' must be a number (got "' + raw + '")');
  return value;
}

async function noise() {
  const v = "noiseVerdict";
  K.setBusy([v, "noiseOut", "noiseRms"], true);
  verdict(v, "", "integrating …");
  try {
    const d = await post("api/physics/noise", { netlist: $("noiseNet").value,
      probes: [$("noiseProbe").value], start: number("nStart", "start Hz"),
      stop: number("nStop", "stop Hz"), points: 140 });
    const totals = (d.total_integrated_v_rms || {});
    const rms = Object.entries(totals).map(([p, x]) =>
      '<div class="kv"><span>' + esc(p) + "</span><span>"
      + (Number(x) * 1e9).toFixed(3) + " nV rms</span></div>").join("");
    $("noiseOut").textContent = JSON.stringify({ band: d.band_hz, sources: d.sources,
      totals: totals, constants: d.constants, not_modelled: d.not_modelled }, null, 1);
    verdict(v, "ok", (d.sources || []).length + " noisy parts priced",
            "kT/C anchor for 1 uF = 64.3 nV");
    if (d.detail) verdict(v, "bad", "noise refused", String(d.detail).slice(0, 200));
    $("noiseRms").innerHTML = rms || '<div class="empty">no probe landed inside the band</div>';
  } catch (e) {
    verdict(v, "bad", "noise failed", e.message || String(e));
    if (e.status) console.error(e.message);
  } finally {
    K.setBusy([v, "noiseOut", "noiseRms"], false);
  }
}

async function heat() {
  const v = "heatVerdict";
  K.setBusy([v, "heatOut", "heatStats"], true);
  verdict(v, "", "solving grid …");
  try {
    const n = Math.max(2, Math.min(48, Number($("heatN").value) || 8));
    const d = await post("api/physics/heat", { cols: n, rows: n,
      power_w: number("heatP", "heater W"), k: number("heatK", "conductivity k"),
      boundary_k: 300 });
    if (typeof d.svg !== "string") {
      $("heatOut").innerHTML = '<span class="empty">no grid drawn: ' + esc(d.detail || "no svg returned") + "</span>";
      verdict(v, "bad", "heat solve refused", String(d.detail || "").slice(0, 160)); return;
    }
    $("heatOut").innerHTML = d.svg;
    $("heatStats").innerHTML = '<div class="kv"><span>peak</span><span>'
      + (Number(d.peak_k) - 300).toFixed(3) + " K rise</span></div><div class=\"kv\"><span>power balance residual</span><span>"
      + Number(d.balance_error).toExponential(2) + "</span></div>";
    verdict(v, "ok", "steady solved", "injected W == drained W checked by the solver");
  } catch (e) {
    verdict(v, "bad", "heat solve failed", e.message || String(e));
    if (e.status) console.error(e.message);
  } finally {
    K.setBusy([v, "heatOut", "heatStats"], false);
  }
}

async function runMech() {
  K.setBusy("mechOut", true);
  try {
    const d = await post("api/physics/mech", { case: $("mechCase").value,
      load_n: number("mechLoad", "load N"), length_m: number("mechL", "length m"),
      b_m: 0.02, h_m: 0.002, material: $("mechMat").value, delta_t_k: 40 });
    $("mechOut").textContent = JSON.stringify(d, null, 1);
  } catch (e) {
    $("mechOut").textContent = "mechanics failed: " + (e.message || e);
    if (e.status) console.error(e.message);
  } finally { K.setBusy("mechOut", false); }
}

if (typeof window !== "undefined" && window.addEventListener) {
  window.addEventListener("DOMContentLoaded", () => {
    $("noiseBtn").onclick = noise; $("heatBtn").onclick = heat; $("mechBtn").onclick = runMech;
  });
}
if (typeof module !== "undefined") module.exports = { noise, heat, runMech };
