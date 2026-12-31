/* Kubara Physics Lab (since v0.13). Every number comes from /api/physics/* — which calls the
   same kubara.noise / kubara.heat / kubara.mech code the CLI and tests verify against
   hand arithmetic. The panel only displays what the engine produced, and it states the
   formula (mech answers embed it, noise embeds its constants). */
const $ = (id) => document.getElementById(id);
function esc(t) {
  return String(t == null ? "" : t).replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
async function post(path, body) {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" },
                                body: JSON.stringify(body || {}) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(path + " -> HTTP " + r.status + ": "
                             + JSON.stringify(d.detail || d).slice(0, 280));
  return d;
}
function verdict(el, cls, text, extra) {
  el.innerHTML = '<span class="' + cls + '">' + esc(text) + "</span>"
    + (extra ? " <span>" + esc(extra) + "</span>" : "");
}

async function noise() {
  const v = $("noiseVerdict");
  verdict(v, "", "integrating …");
  try {
    const d = await post("api/physics/noise", { netlist: $("noiseNet").value,
      probes: [$("noiseProbe").value], start: Number($("nStart").value),
      stop: Number($("nStop").value), points: 140 });
    const rms = Object.entries(d.total_integrated_v_rms).map(([p, x]) =>
      '<div class="kv"><span>' + esc(p) + "</span><span>"
      + (x * 1e9).toFixed(3) + " nV rms</span></div>").join("");
    $("noiseOut").textContent = JSON.stringify({ band: d.band_hz, sources: d.sources,
      totals: d.total_integrated_v_rms, constants: d.constants, not_modelled: d.not_modelled },
      null, 1);
    verdict(v, "ok", d.sources.length + " noisy parts priced",
            "kT/C anchor for 1 uF = 64.3 nV");
    $("noiseOut").insertAdjacentHTML("afterend", '<div class="row">' + rms + "</div>");
  } catch (e) { verdict(v, "bad", String(e.message)); }
}

async function heat() {
  const v = $("heatVerdict");
  verdict(v, "", "solving grid …");
  try {
    const n = Math.max(2, Math.min(48, Number($("heatN").value) || 8));
    const d = await post("api/physics/heat", { cols: n, rows: n,
      power_w: Number($("heatP").value), k: Number($("heatK").value), boundary_k: 300 });
    $("heatOut").innerHTML = d.svg;
    $("heatStats").innerHTML = '<div class="kv"><span>peak</span><span>'
      + (d.peak_k - 300).toFixed(3) + " K rise</span></div><div class=\"kv\"><span>power balance residual</span><span>"
      + d.balance_error.toExponential(2) + "</span></div>";
    verdict(v, "ok", "steady solved", "injected W == drained W checked by the solver");
  } catch (e) { verdict(v, "bad", String(e.message)); }
}

async function runMech() {
  const out = $("mechOut");
  try {
    const d = await post("api/physics/mech", { case: $("mechCase").value,
      load_n: Number($("mechLoad").value), length_m: Number($("mechL").value),
      b_m: 0.02, h_m: 0.002, material: $("mechMat").value, delta_t_k: 40 });
    out.textContent = JSON.stringify(d, null, 1);
  } catch (e) { out.textContent = String(e.message); }
}

if (typeof window !== "undefined" && window.addEventListener) {
  window.addEventListener("DOMContentLoaded", () => {
    $("noiseBtn").onclick = noise; $("heatBtn").onclick = heat; $("mechBtn").onclick = runMech;
  });
}
if (typeof module !== "undefined") module.exports = { noise, heat, runMech };
