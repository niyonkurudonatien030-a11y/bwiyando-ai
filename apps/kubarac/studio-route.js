/* studio-route.js -- hand routing on the PCB tab.
 *
 * The server owns the board: footprints, placement, nets and the design-rule check all come from
 * /api/pcb/layout.  This file only draws that geometry, collects the copper the user taps in, and
 * sends it back to be checked.  Coordinates are mils, the same numbers that reach the Gerber files.
 */
import { netlistOf, boardSize, call, status } from './studio-pcb.js';

const NS = 'http://www.w3.org/2000/svg';
const SNAP = 10;
const S = { on: false, board: null, netlist: '', strokes: [], draft: null, layer: 'top',
  erase: false, drc: null, open: [], zoom: 1, ticket: 0 };
let host, bar, svg, info;

const el = (tag, attrs, parent) => {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs || {})) n.setAttribute(k, v);
  if (parent) parent.append(n);
  return n;
};
const copper = () => ({ traces: S.strokes.flatMap((s) => s.traces), vias: S.strokes.flatMap((s) => s.vias) });
const say = (msg) => { info.textContent = msg; };

/* ---------------------------------------------------------------- geometry -- */
function padAt(x, y, layer) {
  let best = null, dist = 1e9;
  for (const p of S.board.pads) {
    if (Math.abs(x - p.x) > Math.max(p.w / 2, 40) || Math.abs(y - p.y) > Math.max(p.h / 2, 40)) continue;
    const d = Math.hypot(x - p.x, y - p.y) + (layer && !p.layers.includes(layer) ? 20 : 0);
    if (d < dist) { best = p; dist = d; }
  }
  return best;
}
/** an L-shaped (horizontal/vertical) run from a to b, longer leg first */
function leg(a, b, net, layer) {
  const across = Math.abs(b.x - a.x) >= Math.abs(b.y - a.y);
  const corner = across ? { x: b.x, y: a.y } : { x: a.x, y: b.y };
  return [[a, corner], [corner, b]]
    .filter(([p, q]) => p.x !== q.x || p.y !== q.y)
    .map(([p, q]) => [net, layer, p.x, p.y, q.x, q.y]);
}
function distanceToSegment(x, y, [, , x0, y0, x1, y1]) {
  const dx = x1 - x0, dy = y1 - y0;
  const t = dx || dy ? Math.max(0, Math.min(1, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy))) : 0;
  return Math.hypot(x - x0 - t * dx, y - y0 - t * dy);
}

/* ------------------------------------------------------------------ editing -- */
function tap(x, y) {
  if (!S.board) return;
  if (S.erase) return erase(x, y);
  const pad = padAt(x, y, S.layer);
  const d = S.draft;
  if (!d) {
    if (!pad || !pad.net) return say('Start a track on a pad that belongs to a net.');
    if (!pad.layers.includes(S.layer)) S.layer = pad.layers[0];
    S.draft = { net: pad.net, from: pad, at: { x: pad.x, y: pad.y }, traces: [], vias: [] };
    say(`Net ${pad.net}: tap to add corners, then tap another highlighted pad to finish.`);
    return draw();
  }
  if (pad && pad !== d.from) {
    if (pad.net !== d.net) return say(`${pad.ref} pin ${pad.pin} is on ${pad.net || 'no net'}, not ${d.net}. A track there would short them.`);
    if (!pad.layers.includes(S.layer)) return say(`${pad.ref} pin ${pad.pin} is surface-mount on the ${pad.layers[0]} layer. Add a via first.`);
    d.traces.push(...leg(d.at, { x: pad.x, y: pad.y }, d.net, S.layer));
    S.strokes.push({ traces: d.traces, vias: d.vias });
    S.draft = null;
    say(`Connected ${d.from.ref} pin ${d.from.pin} to ${pad.ref} pin ${pad.pin}.`);
    return changed();
  }
  const to = { x: Math.round(x / SNAP) * SNAP, y: Math.round(y / SNAP) * SNAP };
  d.traces.push(...leg(d.at, to, d.net, S.layer));
  d.at = to;
  draw();
}
function via() {
  const d = S.draft;
  if (d) d.vias.push([d.net, d.at.x, d.at.y]);
  S.layer = S.layer === 'top' ? 'bottom' : 'top';
  say(d ? `Via placed. Now routing on the ${S.layer} layer.` : `Routing layer: ${S.layer}.`);
  draw();
}
function erase(x, y) {
  let hit = -1, best = 30;
  S.strokes.forEach((s, i) => s.traces.forEach((t) => {
    const d = distanceToSegment(x, y, t);
    if (d < best) { best = d; hit = i; }
  }));
  if (hit < 0) return say('Tap directly on a track to delete that connection.');
  S.strokes.splice(hit, 1);
  say('Connection deleted.');
  changed();
}
function undo() {
  if (S.draft) { S.draft = null; say('Unfinished track discarded.'); return draw(); }
  if (S.strokes.pop()) { say('Last connection removed.'); changed(); }
}

/* ------------------------------------------------------------------- server -- */
async function check(extra) {
  const ticket = ++S.ticket;
  const d = await call('api/pcb/layout', { netlist: S.netlist, ...boardSize(), ...(extra || copper()) });
  if (ticket !== S.ticket) return null;          // a newer edit is already on its way
  return d;
}
async function changed() {
  draw();
  try {
    const d = await check();
    if (!d) return;
    S.board = d.board; S.drc = d.drc; S.open = d.board.open_nets;
    const errors = d.drc.findings.filter((f) => f.rule !== 'connectivity');
    const done = S.board.nets.length - S.open.length;
    status(`Hand routing: ${done}/${S.board.nets.length} nets connected · ${errors.length} clearance error(s)`,
      errors.length ? 'bad' : S.open.length ? 'warn' : 'ok');
    if (errors.length) say(errors[0].message);
    draw();
  } catch (e) { status(`Check refused: ${e.message}`, 'bad'); say(e.message); }
}
async function autoRoute() {
  say('Auto-routing…');
  try {
    const d = await call('api/pcb/layout', { netlist: S.netlist, ...boardSize() });
    const by = new Map();
    const group = (net) => by.get(net) || by.set(net, { traces: [], vias: [] }).get(net);
    for (const t of d.board.traces) group(t[0]).traces.push(t);
    for (const v of d.board.vias) group(v[0]).vias.push(v);
    S.strokes = [...by.values()]; S.draft = null;
    say('Auto-routed copper loaded. Delete and redraw any net you want to change.');
    await changed();
  } catch (e) { say(e.message); }
}
async function open() {
  const netlist = netlistOf();
  const stale = S.netlist && netlist !== S.netlist && S.strokes.length;
  if (netlist !== S.netlist) { S.strokes = []; S.netlist = netlist; }
  S.draft = null;
  const d = await check();
  if (!d) return;
  S.board = d.board; S.open = d.board.open_nets; S.drc = d.drc;
  show(true);
  say(stale ? 'The schematic changed, so the old hand-routed copper was cleared.'
    : d.unverified_pinout?.length ? `Check the datasheet pinout of ${d.unverified_pinout.join(', ')}: unknown part number, pads follow netlist order.`
      : 'Tap a pad to start a track.');
  status(`Hand routing: ${S.board.nets.length - S.open.length}/${S.board.nets.length} nets connected`, 'warn');
  draw();
}
function show(on) {
  S.on = on;
  host.hidden = !on;
  document.querySelector('#pcbView .pcb-wrap').hidden = on;
  const b = document.getElementById('handRoute');
  b.setAttribute('aria-pressed', String(on));
  b.textContent = on ? 'Leave hand routing' : 'Route by hand';
}

/* ------------------------------------------------------------------ drawing -- */
function draw() {
  if (!S.on || !S.board) return;
  const b = S.board, d = S.draft;
  svg.replaceChildren();
  // frame the parts rather than the whole blank panel, so pads are big enough to tap
  const xs = b.pads.map((p) => p.x), ys = b.pads.map((p) => p.y);
  const vx = Math.max(0, Math.min(...xs) - 150), vy = Math.max(0, Math.min(...ys) - 150);
  const vw = Math.min(b.width - vx, Math.max(700, Math.max(...xs) + 150 - vx));
  const vh = Math.min(b.height - vy, Math.max(450, Math.max(...ys) + 250 - vy));
  svg.setAttribute('viewBox', `${vx} ${vy} ${vw} ${vh}`);
  svg.style.width = `${S.zoom * 100}%`;
  el('rect', { width: b.width, height: b.height, class: 'rt-board' }, svg);
  const all = copper(), live = d ? d.traces : [];
  for (const layer of ['bottom', 'top']) {
    for (const t of all.traces.concat(live)) {
      if (t[1] !== layer) continue;
      el('line', { x1: t[2], y1: t[3], x2: t[4], y2: t[5], 'stroke-width': b.trace_width,
        class: `rt-track rt-${layer}` }, svg);
    }
  }
  for (const [, x, y] of all.vias.concat(d ? d.vias : [])) el('circle', { cx: x, cy: y, r: b.via_copper / 2, class: 'rt-via' }, svg);
  for (const net of S.open) {                      // ratsnest: what still needs copper
    const pins = b.pads.filter((p) => p.net === net);
    for (let i = 1; i < pins.length; i++) {
      el('line', { x1: pins[i - 1].x, y1: pins[i - 1].y, x2: pins[i].x, y2: pins[i].y, class: 'rt-rats' }, svg);
    }
  }
  const names = new Map();
  for (const p of b.pads) {
    const cls = `rt-pad${d && p.net === d.net ? ' rt-target' : ''}`;
    const node = p.round ? el('circle', { cx: p.x, cy: p.y, r: p.w / 2, class: cls }, svg)
      : el('rect', { x: p.x - p.w / 2, y: p.y - p.h / 2, width: p.w, height: p.h, class: cls }, svg);
    el('title', {}, node).textContent = `${p.ref} pin ${p.pin}${p.net ? ` — net ${p.net}` : ' — not connected'}`;
    if (p.drill) el('circle', { cx: p.x, cy: p.y, r: p.drill / 2, class: 'rt-hole' }, svg);
    const seen = names.get(p.ref);
    names.set(p.ref, seen ? { x: Math.min(seen.x, p.x), y: Math.min(seen.y, p.y - p.h / 2) } : { x: p.x, y: p.y - p.h / 2 });
  }
  for (const [ref, at] of names) el('text', { x: at.x, y: at.y - 14, class: 'rt-ref' }, svg).textContent = ref;
  for (const f of (S.drc && S.drc.findings) || []) {
    if (f.rule !== 'connectivity') el('circle', { cx: f.where[0], cy: f.where[1], r: 30, class: 'rt-error' }, svg);
  }
  if (d) el('circle', { cx: d.at.x, cy: d.at.y, r: 14, class: 'rt-cursor' }, svg);
  bar.querySelector('[data-rt="layer"]').textContent = `Layer: ${S.layer}`;
  bar.querySelector('[data-rt="erase"]').setAttribute('aria-pressed', String(S.erase));
}

/* --------------------------------------------------------------------- boot -- */
function boot() {
  if (!window.kubara) return setTimeout(boot, 150);
  const toolbar = document.querySelector('.pcb-toolbar');
  const wrap = document.querySelector('#pcbView .pcb-wrap');
  if (!toolbar || !wrap || document.getElementById('handRoute')) return;
  const toggle = document.createElement('button');
  toggle.type = 'button'; toggle.id = 'handRoute'; toggle.textContent = 'Route by hand';
  toggle.setAttribute('aria-pressed', 'false');
  toolbar.prepend(toggle);
  host = document.createElement('div');
  host.className = 'rt-host'; host.hidden = true;
  host.innerHTML = '<div class="rt-bar" role="toolbar" aria-label="Hand routing tools">'
    + '<button type="button" data-rt="layer">Layer: top</button>'
    + '<button type="button" data-rt="via">Add via</button>'
    + '<button type="button" data-rt="undo">Undo</button>'
    + '<button type="button" data-rt="erase" aria-pressed="false">Delete track</button>'
    + '<button type="button" data-rt="auto">Load auto-route</button>'
    + '<button type="button" data-rt="clear">Clear copper</button>'
    + '<button type="button" data-rt="out" aria-label="Zoom out">−</button>'
    + '<button type="button" data-rt="in" aria-label="Zoom in">+</button></div>'
    + '<div class="rt-info" role="status" aria-live="polite"></div>'
    + '<div class="rt-scroll"></div>';
  wrap.after(host);
  bar = host.querySelector('.rt-bar');
  info = host.querySelector('.rt-info');
  svg = el('svg', { class: 'rt-svg', role: 'application', 'aria-label': 'Hand routing board: tap pads to draw tracks' },
    host.querySelector('.rt-scroll'));
  const actions = {
    layer: () => { if (S.draft) return say('Use “Add via” to change layer in the middle of a track.'); S.layer = S.layer === 'top' ? 'bottom' : 'top'; draw(); },
    via, undo, auto: autoRoute,
    erase: () => { S.erase = !S.erase; S.draft = null; say(S.erase ? 'Tap a track to delete it.' : 'Tap a pad to start a track.'); draw(); },
    clear: () => { S.strokes = []; S.draft = null; say('All copper removed.'); changed(); },
    in: () => { S.zoom = Math.min(4, S.zoom * 1.4); draw(); },
    out: () => { S.zoom = Math.max(1, S.zoom / 1.4); draw(); },
  };
  bar.addEventListener('click', (e) => { const a = actions[e.target.dataset.rt]; if (a) a(); });
  svg.addEventListener('click', (e) => {
    const at = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse());
    tap(at.x, at.y);
  });
  host.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && S.draft) { S.draft = null; say('Unfinished track discarded.'); draw(); e.stopPropagation(); }
  });
  toggle.onclick = async () => {
    if (S.on) return show(false);
    toggle.disabled = true;
    try { await open(); } catch (e) { status(`Board refused: ${e.message}`, 'bad'); } finally { toggle.disabled = false; }
  };
}

window.kubaraRoute = {
  /** only while the copper still belongs to the current schematic */
  copper: () => (S.netlist && S.netlist === netlistOf() && (S.strokes.length || S.on) ? copper() : {}),
  state: S,
};
if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(boot, 90));
  else setTimeout(boot, 90);
}
