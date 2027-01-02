/* Kubara EM Lab (since v0.14). Pure client of /api/em/* — which wraps the same kubara.rf code
   tests verify against hand arithmetic. The bounce plot is drawn here from the API's
   sample lists; numbers, not vibes.
   v0.16: `esc` / the POST helper used to be private copies of what five screens each had; they come
   from ui-core.js now (loaded before this file).  The SVG paints read the design system the same way
   app.js renderScope() reads it for the canvas, with a fallback per token, so the plots follow the
   theme instead of being frozen to one dark palette. */
const K = (typeof KubaraCore !== "undefined") ? KubaraCore : require("./ui-core.js");
const $ = (id) => document.getElementById(id);
const esc = K.esc;                       // ui-core's escape; also the one used by verdict()
const post = K.postJSON;                 // timeout + AbortController + typed ApiError
/* Panels that fill asynchronously: they get aria-busy while a request runs, and each one that can
   end up with nothing to show has a stated empty state in the markup. */
const PANELS = ["lout", "sout", "bplot", "bstats", "xstats", "aplot", "astats"];

/* These plots are inline SVG in the document, so they can name the tokens instead of a value --
   exactly how index.html paints its canvas (`fill="var(--pcb-board)"`).  A var() with a fallback is
   a sane read: the sheet always loads (tests/test_v15_ui.py insists), and the fallback is what a
   sheetless preview would draw. */
const INK = { bg: "var(--screen-bg, #0a1420)", grid: "var(--screen-grid, #29425b)",
              label: "var(--screen-ink, #c5d6e6)", dim: "var(--muted, #91a6bc)",
              trace: "var(--plot-4, #6fd05a)", fill: "var(--plot-fill, rgba(111,208,90,0.30))" };
/* A number a control must supply: an empty box or a typo is reported in the panel it belongs to,
   never sent as null to an endpoint that answers 422 (which is what an open-circuit bounce used to
   do here: Number("open") is NaN, JSON turns that into null, and the plot stayed blank). */
function number(id, label) {
  const el = $(id);
  const raw = el ? String(el.value).trim() : "";
  const value = Number(raw);
  if (!raw || !isFinite(value)) { const err = new Error(label + " must be a number (got " + JSON.stringify(raw) + ")"); err.inPanel = id; throw err; }
  return value;
}
function report(ids, err) {
  const message = (err && err.message) ? String(err.message) : String(err);
  const target = Array.isArray(ids) ? ids[0] : ids;
  const el = $(target);
  if (el) el.innerHTML = '<span class="bad">' + esc(message) + "</span>";
  console.error(message);                 // once, here -- the panel already says it
}
function linePlot(ts, vs, w=560, h=200) {
  if (!ts || !ts.length) return "";
  const c = INK;
  const ymax = Math.max(...vs.map(Math.abs)) * 1.2 || 1;
  const xs = t => 40 + (w-52) * t / ts[ts.length-1];
  const ys = v => h/2 - (h/2-14) * v / ymax;
  let p = [`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" font-family="monospace" font-size="10" role="img" aria-label="bounced load voltage against time">`,
           `<rect width="${w}" height="${h}" fill="${c.bg}"/>`,
           `<line x1="40" y1="${ys(0)}" x2="${w-12}" y2="${ys(0)}" stroke="${c.grid}"/>`];
  let d = "";
  for (let i=0;i<ts.length;i++) d += (i?"L":"M") + xs(ts[i]).toFixed(1) + "," + ys(vs[i]).toFixed(1) + " ";
  p.push(`<path d="${d}" fill="none" stroke="${c.trace}" stroke-width="1.8"/>`);
  p.push(`<text x="44" y="14" fill="${c.label}">V(+)</text><text x="${w-14}" y="${ys(ymax*0.7).toFixed(0)}" fill="${c.dim}" opacity=".8">${ymax.toFixed(2)}</text>`);
  p.push("</svg>");
  return p.join("");
}
async function loop() {
  K.setBusy("lout", true);
  try {
    const j = await post("api/em/loop", { radius_m: number("lr", "loop radius (m)"),
      wire_radius_m: number("lw", "wire radius (m)"), current_a: 1 });
    $("lout").textContent = JSON.stringify(j, null, 1);
  } catch (e) { $("lout").textContent = "loop: " + (e.message || e); if (e.status) console.error(e.message); }
  finally { K.setBusy("lout", false); }
}
async function sweep() {
  K.setBusy("sout", true);
  try {
    const j = await post("api/em/line-s1p", { z0: number("lz0", "Z0"), zload: number("ll", "load"),
      length_m: number("llx", "length (m)"), vp: number("lvp", "velocity factor (m/s)"),
      start_hz: 1e8, stop_hz: 4e9, points: 32 });
    if (typeof j.gamma !== "number" || typeof j.touchstone !== "string") {
      $("sout").textContent = "unexpected answer from /api/em/line-s1p: "
        + JSON.stringify(j).slice(0, 240); return;
    }
    $("sout").textContent = "gamma " + j.gamma.toFixed(4) + " | read-back equality: "
      + j.readback_matches + "\n" + j.touchstone.split("\n").slice(0,14).join("\n");
  } catch (e) { $("sout").textContent = "S1P sweep: " + (e.message || e); if (e.status) console.error(e.message); }
  finally { K.setBusy("sout", false); }
}
async function bounce() {
  K.setBusy(["bplot", "bstats"], true);
  try {
    const l = $("bload").value, open = l === "open";
    const td = number("btd", "one-way delay (s)");
    const body = { vs: 1, source_z: number("brs", "source Z"), line_z0: number("bz0", "line Z0"),
                   load_open: open, t_delay_s: td, t_end_s: 8 * td };
    /* load_z must be absent (open) or a positive number: the page used to send Number("open") for
       every setting, which arrived as null and was refused with 422 while the plot stayed blank. */
    if (!open) {
      const zl = number("bload", "load Z");
      if (zl <= 0) {
        $("bplot").innerHTML = '<span class="empty">no plot: this load is not modelled</span>';
        $("bstats").innerHTML = '<span class="warn">the bounce endpoint models an open circuit or a '
          + "load above 0 ohm; a short is refused rather than approximated</span>";
        return;
      }
      body.load_z = zl;
    }
    const j = await post("api/em/bounce", body);
    if (!Array.isArray(j.samples_t_s) || !Array.isArray(j.v_load)) {
      $("bplot").innerHTML = '<span class="empty">refused: '
        + esc(j.detail || "the reply carried no sample list") + "</span>";
      $("bstats").innerHTML = '<span class="bad">no bounce data</span>'; return;
    }
    $("bplot").innerHTML = linePlot(j.samples_t_s, j.v_load)
      || '<span class="empty">the line produced no samples before t_end</span>';
    $("bstats").innerHTML = '<div class="kv"><span>rho at ends</span><span>'
      + esc(Number(j.rho_source).toFixed(4)) + " / " + esc(Number(j.rho_load).toFixed(3)) + "</span></div>"
      + '<div class="kv"><span>steady vs theory</span><span>' + esc(j.steady_v ?? "n/a")
      + " vs " + esc(j.theory_v ?? "n/a") + "</span></div>";
  } catch (e) { report("bstats", e); $("bplot").innerHTML = '<span class="empty">no plot: the run failed</span>'; }
  finally { K.setBusy(["bplot", "bstats"], false); }
}
async function xmodes() {
  K.setBusy("xstats", true);
  try {
    const j = await post("api/em/coupled-modes", { l0: number("xl0", "L0 (nH/m)") * 1e-9,
      l_m: number("xlm", "Lm (nH/m)") * 1e-9, c0: number("xc0", "C0 (pF/m)") * 1e-12,
      c_m: number("xcm", "Cm (pF/m)") * 1e-12, length_m: number("xl", "length (m)") });
    if (typeof j.ze !== "number" || typeof j.zo !== "number") {
      $("xstats").innerHTML = '<span class="bad">' + esc(j.detail || "modal solve returned no Ze/Zo")
        + "</span>"; return;
    }
    $("xstats").innerHTML = [["Ze", j.ze.toFixed(3)+" ohm"],["Zo", j.zo.toFixed(3)+" ohm"],
      ["kL", Number(j.k_l).toFixed(3)],["kC", Number(j.k_c).toFixed(3)],
      ["TEM (Ze=Zo)", String(j.tem_homogeneous)],
      ["far-end walk-off", (Number(j.far_end_walkoff_s)*1e12).toFixed(2)+" ps"]]
      .map(([a,b])=>'<div class="kv"><span>'+esc(a)+"</span><span>"+esc(b)+"</span></div>").join("");
  } catch (e) { report("xstats", e); }
  finally { K.setBusy("xstats", false); }
}
async function ant() {
  K.setBusy(["aplot", "astats"], true);
  try {
    const c = INK;
    const j = await post("api/em/antenna", { freq_hz: number("af", "frequency (Hz)") });
    if (!Array.isArray(j.pattern) || !j.pattern.length) {
      $("astats").innerHTML = '<span class="bad">' + esc(j.detail || "no pattern returned") + "</span>";
      $("aplot").innerHTML = '<span class="empty">no pattern to draw</span>'; return;
    }
    const pts = j.pattern.map(([th, e]) => {
      const r = 70 * e, rad = Math.PI * th / 180;
      return (110 + r * Math.cos(rad)).toFixed(1) + "," + (110 - r * Math.sin(rad)).toFixed(1);
    }).join(" ");
    $("aplot").innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" width="220" height="220" viewBox="0 0 220 220" role="img"'
      + ' aria-label="Normalised half-wave dipole field pattern">'
      + '<rect width="220" height="220" fill="' + c.bg + '"/>'
      + '<circle cx="110" cy="110" r="70" fill="none" stroke="' + c.grid + '"/>'
      + '<polyline points="' + pts + " " + pts.split(" ")[0]
      + '" fill="' + c.fill + '" stroke="' + c.trace + '"/></svg>';
    $("astats").innerHTML = [["dipole length", (Number(j.length_m)*1000).toFixed(1)+" mm"],
      ["wavelength", (Number(j.wavelength_m)*1000).toFixed(1)+" mm"],
      ["HPBW", Number(j.beamwidth_deg).toFixed(1)+" deg"],
      ["FSPL @1m", Number(j.fspl_1m_db).toFixed(2)+" dB"]]
      .map(([a,b])=>'<div class="kv"><span>'+esc(a)+"</span><span>"+esc(b)+"</span></div>").join("");
  } catch (e) { report("astats", e); $("aplot").innerHTML = '<span class="empty">no pattern: the run failed</span>'; }
  finally { K.setBusy(["aplot", "astats"], false); }
}
if (typeof window !== "undefined" && window.addEventListener) {
  window.addEventListener("DOMContentLoaded", () => {
    $("lbtn").onclick = loop; $("sbtn").onclick = sweep; $("bbtn").onclick = bounce;
    $("xbtn").onclick = xmodes; $("abtn").onclick = ant;
    // the plots were painted with the colours read at the time; the theme switch repaints them
    window.addEventListener("kubara:theme", () => {
      const plot = $("bplot"), pattern = $("aplot");
      if (plot && plot.querySelector("svg")) bounce();
      if (pattern && pattern.querySelector("svg")) ant();
    });
  });
}
if (typeof module !== "undefined") module.exports = { loop, sweep, bounce, xmodes, ant, linePlot };
