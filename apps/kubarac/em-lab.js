/* Kubara EM Lab (since v0.14). Pure client of /api/em/* — which wraps the same kubara.rf code
   tests verify against hand arithmetic. The bounce plot is drawn here from the API's
   sample lists; numbers, not vibes. */
const $ = (id) => document.getElementById(id);
function esc(t){ return String(t==null?"":t).replace(/&/g,"&amp;").replace(/</g,"&lt;")
  .replace(/>/g,"&gt;").replace(/"/g,"&quot;"); }
async function post(path, body) {
  const r = await fetch(path, { method:"POST", headers:{"Content-Type":"application/json"},
                                body: JSON.stringify(body||{}) });
  const d = await r.json().catch(()=>({}));
  if (!r.ok) throw new Error(path+" -> HTTP "+r.status+": "+JSON.stringify(d.detail||d).slice(0,240));
  return d;
}
function linePlot(ts, vs, w=560, h=200) {
  if (!ts.length) return "";
  const ymax = Math.max(...vs.map(Math.abs)) * 1.2 || 1;
  const xs = t => 40 + (w-52) * t / ts[ts.length-1];
  const ys = v => h/2 - (h/2-14) * v / ymax;
  let p = [`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" font-family="monospace" font-size="10">`,
           `<rect width="${w}" height="${h}" fill="#0d1520"/>`,
           `<line x1="40" y1="${ys(0)}" x2="${w-12}" y2="${ys(0)}" stroke="#25344a"/>`];
  let d = "";
  for (let i=0;i<ts.length;i++) d += (i?"L":"M") + xs(ts[i]).toFixed(1) + "," + ys(vs[i]).toFixed(1) + " ";
  p.push(`<path d="${d}" fill="none" stroke="#4dd08a" stroke-width="1.8"/>`);
  p.push(`<text x="44" y="14" fill="#91a6bc">V(+)</text><text x="${w-14}" y="${ys(ymax*0.7).toFixed(0)}" fill="#5d7387">${ymax.toFixed(2)}</text>`);
  p.push("</svg>");
  return p.join("");
}
async function loop() {
  try {
    const j = await post("api/em/loop", { radius_m: Number($("lr").value),
      wire_radius_m: Number($("lw").value), current_a: 1 });
    $("lout").textContent = JSON.stringify(j, null, 1);
  } catch (e) { $("lout").textContent = String(e.message); }
}
async function sweep() {
  try {
    const j = await post("api/em/line-s1p", { z0:Number($("lz0").value), zload:Number($("ll").value),
      length_m:Number($("llx").value), vp:Number($("lvp").value),
      start_hz:1e8, stop_hz:4e9, points:32 });
    $("sout").textContent = "gamma " + j.gamma.toFixed(4) + " | read-back equality: "
      + j.readback_matches + "\n" + j.touchstone.split("\n").slice(0,14).join("\n");
  } catch (e) { $("sout").textContent = String(e.message); }
}
async function bounce() {
  try {
    const l = $("bload").value;
    const j = await post("api/em/bounce", { vs:1, source_z:Number($("brs").value),
      line_z0:Number($("bz0").value), load_open: l==="open", load_z:Number(l),
      t_delay_s:Number($("btd").value), t_end_s:8*Number($("btd").value) });
    $("bplot").innerHTML = linePlot(j.samples_t_s, j.v_load);
    $("bstats").innerHTML = '<div class="kv"><span>rho at ends</span><span>'
      + j.rho_source.toFixed(4) + " / " + j.rho_load.toFixed(3) + "</span></div>"
      + '<div class="kv"><span>steady vs theory</span><span>' + (j.steady_v ?? "n/a")
      + " vs " + (j.theory_v ?? "n/a") + "</span></div>";
  } catch (e) { $("bstats").innerHTML = '<span class="bad">'+esc(e.message)+"</span>"; }
}
async function xmodes() {
  try {
    const j = await post("api/em/coupled-modes", { l0:Number($("xl0").value)*1e-9,
      l_m:Number($("xlm").value)*1e-9, c0:Number($("xc0").value)*1e-12,
      c_m:Number($("xcm").value)*1e-12, length_m:Number($("xl").value) });
    $("xstats").innerHTML = [["Ze", j.ze.toFixed(3)+" ohm"],["Zo", j.zo.toFixed(3)+" ohm"],
      ["kL", j.k_l.toFixed(3)],["kC", j.k_c.toFixed(3)],["TEM (Ze=Zo)", String(j.tem_homogeneous)],
      ["far-end walk-off", (j.far_end_walkoff_s*1e12).toFixed(2)+" ps"]]
      .map(([a,b])=>'<div class="kv"><span>'+a+"</span><span>"+b+"</span></div>").join("");
  } catch (e) { $("xstats").innerHTML = '<span class="bad">'+esc(e.message)+"</span>"; }
}
async function ant() {
  try {
    const j = await post("api/em/antenna", { freq_hz: Number($("af").value) });
    const pts = j.pattern.map(([th, e]) => {
      const r = 70 * e, rad = Math.PI * th / 180;
      return (110 + r * Math.cos(rad)).toFixed(1) + "," + (110 - r * Math.sin(rad)).toFixed(1);
    }).join(" ");
    $("aplot").innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" width="220" height="220">'
      + '<rect width="220" height="220" fill="#0d1520"/><circle cx="110" cy="110" r="70" fill="none" stroke="#25344a"/>'
      + '<polyline points="' + pts + " " + pts.split(" ")[0]
      + '" fill="rgba(77,208,138,0.35)" stroke="#4dd08a"/></svg>';
    $("astats").innerHTML = [["dipole length", (j.length_m*1000).toFixed(1)+" mm"],
      ["wavelength", (j.wavelength_m*1000).toFixed(1)+" mm"],
      ["HPBW", j.beamwidth_deg.toFixed(1)+" deg"],
      ["FSPL @1m", j.fspl_1m_db.toFixed(2)+" dB"]]
      .map(([a,b])=>'<div class="kv"><span>'+a+"</span><span>"+b+"</span></div>").join("");
  } catch (e) { $("astats").innerHTML = '<span class="bad">'+esc(e.message)+"</span>"; }
}
if (typeof window !== "undefined" && window.addEventListener) {
  window.addEventListener("DOMContentLoaded", () => {
    $("lbtn").onclick=loop; $("sbtn").onclick=sweep; $("bbtn").onclick=bounce;
    $("xbtn").onclick=xmodes; $("abtn").onclick=ant;
  });
}
if (typeof module !== "undefined") module.exports = { loop, sweep, bounce, xmodes, ant, linePlot };
