/* studio-studies.js -- noise and Monte Carlo tolerance analysis for the circuit on the canvas.
 * Both run on Kubara's own engine; this file only builds the request and plots the answer. */

const $ = (id) => document.getElementById(id);
const NS = 'http://www.w3.org/2000/svg';

async function post(path, body) {
  const r = await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : d.detail ? JSON.stringify(d.detail) : `HTTP ${r.status}`);
  return d;
}
const eng = (v) => {
  if (!Number.isFinite(v)) return '—';
  if (v === 0) return '0';
  for (const [f, s] of [[1e6, 'M'], [1e3, 'k'], [1, ''], [1e-3, 'm'], [1e-6, 'µ'], [1e-9, 'n'], [1e-12, 'p']]) {
    if (Math.abs(v) >= f) return `${+(v / f).toPrecision(4)} ${s}`;
  }
  return v.toExponential(3);
};
/** R, C and L lines of the netlist: the values a tolerance applies to */
export function toleranceParts(netlist) {
  return netlist.split('\n').map((l) => l.trim().split(/\s+/))
    .filter((t) => t.length === 4 && /^[RCL]/i.test(t[0]) && /^[-+\d.]/.test(t[3]))
    .map((t) => ({ ref: t[0], nominal: t[3], tolerance_pct: /^R/i.test(t[0]) ? 5 : 10 }));
}

let dialog;

function plot(host, xs, ys, { bars = false, xLabel = '', label = '' }) {
  const W = 600, H = 220, L = 8, B = 30;
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`); svg.setAttribute('role', 'img'); svg.setAttribute('aria-label', label);
  const add = (tag, attrs, text) => {
    const n = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
    if (text !== undefined) n.textContent = text;
    svg.append(n);
  };
  const top = Math.max(...ys) || 1;
  const py = (v) => H - B - (v / top) * (H - B - 20);
  if (bars) {
    const w = (W - 2 * L) / ys.length;
    ys.forEach((v, i) => add('rect', { x: L + i * w + 1, y: py(v), width: Math.max(1, w - 2), height: H - B - py(v), class: 'st-bar' }));
  } else {
    const x0 = Math.log10(xs[0]), x1 = Math.log10(xs[xs.length - 1]);
    add('polyline', { class: 'st-line', points: xs.map((x, i) => `${L + ((Math.log10(x) - x0) / (x1 - x0)) * (W - 2 * L)},${py(ys[i])}`).join(' ') });
  }
  add('line', { x1: L, y1: H - B, x2: W - L, y2: H - B, class: 'st-axis' });
  add('text', { x: L, y: H - 10 }, eng(xs[0]));
  add('text', { x: W - L, y: H - 10, 'text-anchor': 'end' }, eng(xs[xs.length - 1]));
  add('text', { x: W / 2, y: H - 10, 'text-anchor': 'middle' }, xLabel);
  add('text', { x: L, y: 14 }, `peak ${eng(top)}${bars ? ' samples' : 'V/√Hz'}`);
  host.append(svg);
}

const out = () => dialog.querySelector('.st-out');
function fail(msg) { out().textContent = msg; out().dataset.state = 'bad'; }
function line(text) { const p = document.createElement('p'); p.textContent = text; out().append(p); }

async function prepare() {
  const netlist = window.kubara.netlist();
  const blocked = netlist.split('\n').find((l) => l.startsWith('* BLOCKED'));
  if (blocked) throw new Error(blocked.replace('* BLOCKED: ', 'Fix the circuit first: '));
  const d = await post('api/engine/analyze', { netlist, analysis: 'dc', settings: {} });
  const nodes = Object.keys(d.data?.node_voltages || {}).filter((n) => n !== '0' && !n.includes('.'));
  return { netlist, nodes, volts: d.data?.node_voltages || {} };
}

async function refresh() {
  out().textContent = 'Solving the circuit’s operating point…'; out().dataset.state = '';
  try {
    const { netlist, nodes, volts } = await prepare();
    const sel = $('stProbe'), had = sel.value;
    const live = nodes.filter((n) => Math.abs(volts[n]) > 1e-9);
    sel.replaceChildren(...nodes.map((n) => new Option(n, n)));
    if (nodes.includes(had)) sel.value = had;
    else if (nodes.length) sel.value = (live.length ? live : nodes).at(-1);
    const table = $('stParts');
    table.replaceChildren();
    for (const p of toleranceParts(netlist)) {
      const row = document.createElement('label');
      row.textContent = `${p.ref} = ${p.nominal}  ± % `;
      const input = document.createElement('input');
      Object.assign(input, { type: 'number', min: 0, max: 100, step: 1, value: p.tolerance_pct });
      input.dataset.ref = p.ref; input.dataset.nominal = p.nominal;
      row.append(input); table.append(row);
    }
    out().textContent = nodes.length ? 'Choose a node and run a study.' : 'The circuit has no node to measure.';
  } catch (e) { $('stProbe').replaceChildren(); $('stParts').replaceChildren(); fail(e.message); }
}

async function runNoise() {
  const probe = `V(${$('stProbe').value})`;
  const netlist = window.kubara.netlist();
  const d = await post('api/physics/noise', { netlist, probes: [probe],
    start: Number($('stF0').value), stop: Number($('stF1').value), points: 160 });
  out().replaceChildren();
  line(`Total noise at ${probe}: ${eng(d.total_integrated_v_rms[probe])}V rms over ${eng(d.band_hz[0])}Hz – ${eng(d.band_hz[1])}Hz, at ${d.temperature_k} K.`);
  const n = d.density_v_per_root_hz[probe];
  const f0 = Math.log10(d.band_hz[0]), f1 = Math.log10(d.band_hz[1]);
  plot(out(), n.map((_, i) => 10 ** (f0 + ((f1 - f0) * i) / (n.length - 1))), n, { xLabel: 'frequency, Hz', label: 'Noise spectral density' });
  line(`Counted sources: ${d.sources.map((s) => `${s.element} ${s.kind}`).join(', ') || 'none'}.`);
  line(`Not modelled: ${d.not_modelled.join('; ')}. Circuits with transistors or ICs will read low.`);
}

async function runMonte() {
  const parameters = [...$('stParts').querySelectorAll('input')]
    .map((i) => ({ ref: i.dataset.ref, nominal: i.dataset.nominal, tolerance_pct: Number(i.value) }));
  if (!parameters.length) throw new Error('This study needs at least one resistor, capacitor or inductor.');
  const lo = $('stMin').value, hi = $('stMax').value;
  const probe = `V(${$('stProbe').value})`;
  const d = await post('api/studies/monte-carlo', { netlist: window.kubara.netlist(), parameters, probe,
    samples: Number($('stSamples').value), distribution: $('stDist').value,
    spec: lo !== '' && hi !== '' ? [Number(lo), Number(hi)] : null });
  const s = d.statistics;
  out().replaceChildren();
  line(`DC ${probe} over ${d.samples} samples: mean ${eng(s.mean)}V, std dev ${eng(s.std)}V, range ${eng(s.min)}V to ${eng(s.max)}V.`);
  if (d.yield) line(`Inside your limits: ${d.yield.inside} of ${d.yield.samples} (${d.yield.yield_pct.toFixed(1)} %).`);
  const bins = new Array(24).fill(0), span = s.max - s.min || 1;
  for (const v of d.values) bins[Math.min(23, Math.floor(((v - s.min) / span) * 24))] += 1;
  plot(out(), [s.min, s.max], bins, { bars: true, xLabel: `${probe}, volts`, label: 'Histogram of sampled voltages' });
  line(`Seed ${d.seed} (${d.distribution}): the same inputs reproduce this result.`);
}

function build() {
  dialog = document.createElement('dialog');
  dialog.className = 'st-dialog';
  dialog.setAttribute('aria-labelledby', 'stTitle');
  dialog.innerHTML = `
    <div class="st-head"><b id="stTitle">Noise &amp; tolerance studies</b><button type="button" id="stClose">Close</button></div>
    <div class="st-body">
      <label>Measure node <select id="stProbe"></select></label>
      <fieldset><legend>Noise spectrum</legend>
        <label>From Hz <input id="stF0" type="number" value="1" min="0.001" step="any"></label>
        <label>To Hz <input id="stF1" type="number" value="1000000" min="1" step="any"></label>
        <button type="button" id="stNoise" class="primary">Run noise</button></fieldset>
      <fieldset><legend>Monte Carlo (DC operating point)</legend>
        <div id="stParts" class="st-parts"></div>
        <label>Samples <input id="stSamples" type="number" value="200" min="8" max="500"></label>
        <label>Spread <select id="stDist"><option value="uniform">Uniform</option><option value="gaussian">Gaussian (±3σ)</option></select></label>
        <label>Pass from V <input id="stMin" type="number" step="any"></label>
        <label>to V <input id="stMax" type="number" step="any"></label>
        <button type="button" id="stMonte" class="primary">Run Monte Carlo</button></fieldset>
      <div class="st-out" role="status" aria-live="polite"></div>
    </div>`;
  document.body.append(dialog);
  $('stClose').onclick = () => dialog.close();
  for (const [id, fn] of [['stNoise', runNoise], ['stMonte', runMonte]]) {
    $(id).onclick = async () => {
      $(id).disabled = true; out().dataset.state = ''; out().textContent = 'Running…';
      try { await fn(); } catch (e) { fail(e.message); } finally { $(id).disabled = false; }
    };
  }
}

function boot() {
  if (!window.kubara || !$('analyzeBtn')) return setTimeout(boot, 150);
  if ($('studiesBtn')) return;
  const b = document.createElement('button');
  b.type = 'button'; b.id = 'studiesBtn'; b.textContent = 'Studies';
  b.title = 'Noise and Monte Carlo tolerance analysis';
  $('analyzeBtn').after(b);
  b.onclick = () => { if (!dialog) build(); dialog.showModal(); refresh(); };
}
if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(boot, 100));
  else setTimeout(boot, 100);
}
