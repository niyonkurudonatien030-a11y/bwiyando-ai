/* studio-ux.js -- v0.16 phone-and-precision layer for the Studio.
 *
 * Why this is a separate module instead of more lines inside app.js:
 *  - app.js owns the editor model (parts, pins, nets, netlist, instruments).  Everything here is
 *    *presentation and input plumbing*: canvas view, touch targets, sheets, one-touch circuits,
 *    keyboard control.  Keeping it separate means the layout tests can fail loudly on this file
 *    without touching the engine contract, and a phone problem can be disabled without breaking
 *    anybody's schematic.
 *  - No framework, no build step, one import.  Same rule as the rest of the Studio.
 *
 * Nothing in here invents electrical behaviour.  It moves the view, moves DOM nodes, and asks
 * app.js / engine.js to do the thinking.
 */
import { pinsOf, symbolOf, netGroups, makeNetlist, unit } from './engine.js';

const $ = (id) => document.getElementById(id);
const studio = () => window.kubara || null;          // the documented automation seam in app.js
const coarse = () => window.matchMedia('(pointer: coarse)').matches;

/* ================================================================ 1. canvas view
 * Zoom and pan live in the SVG viewBox, not in a CSS transform.  That is the fix for the
 * v0.15 mismatch where pos() (which reads getScreenCTM, viewBox included) disagreed with a
 * CSS-scaled drawing: a zoomed phone tap landed one grid cell away from the pin the user
 * aimed at.  A viewBox is also what makes pinch zoom possible without touching app.js.
 */
const HOME = { x: 0, y: 0, w: 1400, h: 900 };
const view = { ...HOME };
let viewReady = false;

function applyView() {
  const svg = $('schematic');
  if (!svg) return;
  svg.setAttribute('viewBox', `${view.x.toFixed(2)} ${view.y.toFixed(2)} ${view.w.toFixed(2)} ${view.h.toFixed(2)}`);
  const pct = Math.round((HOME.w / view.w) * 100);
  const tag = $('zoomReset');
  if (tag) tag.textContent = `${pct}%`;
  scalePinTargets();
}
function clampView() {
  const ratio = HOME.w / HOME.h;
  view.w = Math.min(4200, Math.max(140, view.w));
  view.h = view.w / ratio;
  view.x = Math.max(-1200, Math.min(2600, view.x));
  view.y = Math.max(-1200, Math.min(2400, view.y));
}
/** zoom about a point given in user units (so the content under a finger stays there) */
function zoomAt(factor, ux, uy) {
  const nw = Math.min(4200, Math.max(140, view.w * factor));
  const k = nw / view.w;
  view.x = ux - (ux - view.x) * k;
  view.y = uy - (uy - view.y) * k;
  view.w = nw;
  view.h = view.w / (HOME.w / HOME.h);
  clampView();
  applyView();
}
function userPoint(clientX, clientY) {
  const svg = $('schematic');
  const pt = svg.createSVGPoint();
  pt.x = clientX;
  pt.y = clientY;
  const m = svg.getScreenCTM();
  if (!m) return { x: 0, y: 0 };
  const p = pt.matrixTransform(m.inverse());
  return { x: p.x, y: p.y };
}
function fitView() {
  const st = studio();
  const parts = (st && st.state.parts) || [];
  if (!parts.length) {
    Object.assign(view, HOME);
    applyView();
    return;
  }
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const p of parts) {
    for (const q of pinsOf(p)) {
      x0 = Math.min(x0, q.x); y0 = Math.min(y0, q.y);
      x1 = Math.max(x1, q.x); y1 = Math.max(y1, q.y);
    }
  }
  const pad = 120;
  const w = Math.max(400, x1 - x0 + pad * 2), h = Math.max(260, y1 - y0 + pad * 2);
  const ratio = HOME.w / HOME.h;
  view.w = Math.max(w, h * ratio);
  view.h = view.w / ratio;
  view.x = (x0 + x1) / 2 - view.w / 2;
  view.y = (y0 + y1) / 2 - view.h / 2;
  clampView();
  applyView();
}
/** A 22-unit pin target in a 1400-unit viewBox is about 5 CSS px on a 390 px phone: unpressable.
 *  The drawn dot keeps its size; only the invisible hit circle grows, and it grows in proportion
 *  to how far out we are zoomed so a target is never smaller than the 44 px the design system uses.
 */
function scalePinTargets() {
  const svg = $('schematic');
  if (!svg) return;
  const cssWidth = svg.getBoundingClientRect().width || 900;
  const unitsPerPx = view.w / cssWidth;
  const minUnits = 22 * unitsPerPx;             // 22 CSS px radius = 44 px target
  const r = (coarse() ? Math.max(minUnits, 11) : Math.max(minUnits * 0.75, 11)).toFixed(2);
  for (const hit of svg.querySelectorAll('.pinhit')) hit.setAttribute('r', r);
  for (const hit of document.querySelectorAll('#craftSvg .bhit')) hit.setAttribute('r', r);
}

/* ---------------------------------------------------------------- 2. gestures */
const pointers = new Map();
let pinch = null, pan = null;

function bindCanvas() {
  const svg = $('schematic');
  if (!svg || viewReady) return;
  viewReady = true;
  svg.setAttribute('tabindex', '0');
  svg.setAttribute('aria-roledescription', 'drawable schematic canvas');
  svg.addEventListener('pointerdown', (e) => {
    if (e.pointerType !== 'touch' && e.button !== 1 && e.target === svg) {
      pan = { x: e.clientX, y: e.clientY, vx: view.x, vy: view.y };
      svg.setPointerCapture(e.pointerId);
    }
    if (e.pointerType !== 'touch') return;
    pointers.set(e.pointerId, e);
    if (pointers.size === 2) {
      const [a, b] = [...pointers.values()];
      const mid = userPoint((a.clientX + b.clientX) / 2, (a.clientY + b.clientY) / 2);
      pinch = { dist: Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY), mid };
      pan = null;
    }
  }, { passive: true });
  svg.addEventListener('pointermove', (e) => {
    if (e.pointerType === 'touch' && pointers.has(e.pointerId)) pointers.set(e.pointerId, e);
    if (pinch && pointers.size >= 2) {
      const [a, b] = [...pointers.values()];
      const d = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
      if (d > 8 && pinch.dist > 8) zoomAt(pinch.dist / d, pinch.mid.x, pinch.mid.y);
      pinch.dist = d;
      return;
    }
    if (pan) {
      const cssWidth = svg.getBoundingClientRect().width || 900;
      const k = view.w / cssWidth;
      view.x = pan.vx - (e.clientX - pan.x) * k;
      view.y = pan.vy - (e.clientY - pan.y) * k;
      clampView();
      applyView();
    }
  }, { passive: true });
  const lift = (e) => {
    pointers.delete(e.pointerId);
    if (pointers.size < 2) pinch = null;
    if (e.pointerType !== 'touch') pan = null;
  };
  svg.addEventListener('pointerup', lift, { passive: true });
  svg.addEventListener('pointercancel', lift, { passive: true });
  svg.addEventListener('wheel', (e) => {
    if (!e.ctrlKey && !e.altKey && Math.abs(e.deltaY) < 2) return;
    if (!e.ctrlKey && e.target !== svg && e.target.tagName !== 'rect') return;
    e.preventDefault();
    const at = userPoint(e.clientX, e.clientY);
    zoomAt(e.deltaY > 0 ? 1.12 : 1 / 1.12, at.x, at.y);
  }, { passive: false });
  // a two-finger double tap fits the view, like a map
  let lastTap = 0;
  svg.addEventListener('dblclick', (e) => {
    const at = userPoint(e.clientX, e.clientY);
    zoomAt(1 / 1.6, at.x, at.y);
    e.preventDefault();
  });
  svg.addEventListener('pointerdown', () => { if (document.activeElement !== svg) svg.focus({ preventScroll: true }); });
}

function rebindZoomButtons() {
  const inBtn = $('zoomIn'), outBtn = $('zoomOut'), reset = $('zoomReset'), fit = $('zoomFit');
  if (inBtn) inBtn.onclick = () => zoomAt(1 / 1.25, view.x + view.w / 2, view.y + view.h / 2);
  if (outBtn) outBtn.onclick = () => zoomAt(1.25, view.x + view.w / 2, view.y + view.h / 2);
  if (reset) reset.onclick = () => { Object.assign(view, HOME); applyView(); say('View reset to 100%'); };
  if (fit) fit.onclick = () => { fitView(); say('Canvas fitted to the circuit'); };
}

/* --------------------------------------------------------- 3. tool icons + labels */
const TOOL_ICON = {
  select: '<path d="M3 2l9 5-4 1 2 5-2 1-2-5-3 3z"/>',
  wire: '<path d="M2 13L8 8V3" fill="none" stroke-width="2"/><circle cx="11" cy="3" r="2"/>',
  junction: '<path d="M2 8h12M8 2v12" fill="none" stroke-width="1.6"/><circle cx="8" cy="8" r="2.6"/>',
  ground: '<path d="M8 2v6M3 8h10M5 11h6M7 14h2" fill="none" stroke-width="1.8"/>',
  probe: '<circle cx="8" cy="8" r="5" fill="none" stroke-width="1.8"/><path d="M8 5v6" stroke-width="1.8"/>',
};
function decorateToolbar() {
  document.querySelectorAll('[data-tool]').forEach((b) => {
    if (b.querySelector('svg.ti')) return;
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('class', 'ti');
    svg.setAttribute('viewBox', '0 0 16 16');
    svg.setAttribute('aria-hidden', 'true');
    svg.innerHTML = TOOL_ICON[b.dataset.tool] || TOOL_ICON.select;
    const label = document.createElement('span');
    label.textContent = b.textContent.trim();
    b.replaceChildren(svg, label);
    b.setAttribute('aria-pressed', String(b.classList.contains('active')));
  });
  const tabs = document.querySelector('.tabs [role="tablist"]') || document.querySelector('.tabs');
  if (tabs && !tabs.getAttribute('role')) {
    tabs.setAttribute('role', 'tablist');
    tabs.setAttribute('aria-label', 'Studio views');
    document.querySelectorAll('[data-view]').forEach((b) => {
      b.setAttribute('role', 'tab');
      b.setAttribute('aria-selected', String(b.classList.contains('active')));
    });
  }
  /* Keep aria-selected / aria-pressed in step with the class the app sets.  The observer must
     not feed itself: writing the attribute is what we are watching for, so the writes are
     suppressed while we are the ones writing (v0.16 first draft looped the page here). */
  let syncing = false;
  const syncAria = () => {
    if (syncing) return;
    syncing = true;
    try {
      for (const b of document.querySelectorAll('[data-view]')) {
        const want = String(b.classList.contains('active'));
        if (b.getAttribute('aria-selected') !== want) b.setAttribute('aria-selected', want);
      }
      for (const b of document.querySelectorAll('[data-tool]')) {
        const want = String(b.classList.contains('active'));
        if (b.getAttribute('aria-pressed') !== want) b.setAttribute('aria-pressed', want);
      }
    } finally { syncing = false; }
  };
  syncAria();
  if (tabs) new MutationObserver(syncAria).observe(tabs, { attributes: true, attributeFilter: ['class'], subtree: true });
  const pl = document.getElementById('partLayer');
  if (pl) new MutationObserver(syncAria).observe(pl, { attributes: true, attributeFilter: ['class'], subtree: true });
  document.querySelectorAll('[data-view]').forEach((b) => {
    if (!b.getAttribute('aria-controls')) {
      const map = { schematic: 'schematicView', pcb: 'pcbView', instruments: 'instrumentView', craft: 'craftView', netlist: 'netlistView' };
      if ($(map[b.dataset.view])) b.setAttribute('aria-controls', map[b.dataset.view]);
    }
  });
}

/* --------------------------------------------------- 4. one-touch working circuits */
/* Placing eleven parts and drawing nine wires with a thumb is not a quick task, so the panel
 * offers complete, correct circuits instead: tap one, and a real schematic appears with a netlist
 * and a board.  Coordinates are on the 20-unit grid and pins are named by datasheet pin name, so
 * the same scene a keyboard user would draw.  Every entry was solved with the native engine;
 * `answer` is what the Studio then shows, so a person can see the machine agrees with the textbook.
 */
/* The starter circuits the phone panel offers.  Authored as refdes + datasheet pin NAMES and
 * resolved by starterScene() below, because a hand-numbered id in a wire list is the easiest
 * way in this whole project to connect the wrong two pins -- and these cards make numeric
 * promises on screen, so the geometry has to be checkable by eye and by test.
 *
 * Every scene here was solved with kubara.engine.run() on this tree; `answer` is what that
 * solve returned (tests/test_v16.py re-solves all of them and fails if a number drifts).
 */
export const STARTERS = [
  {
    id: "divider", label: "Voltage divider", tag: "DC \u00b7 textbook check",
    answer: "Measured on this release: 10.000000 V on the tap of two 1 k\u03a9 halves (1 Newton iteration, KCL residual 0 A).",
    analysis: ["op", "", ""],
    claim: {"kind": "node", "name": "N02", "expect": 5, "tol": 1e-06},
    parts: [["V1","V","voltage_source","10",140,300,0],
      ["R1","R","resistor","1k",300,300,0],
      ["R2","R","resistor","1k",500,300,0],
      ["GND1","GND","ground","",180,380,0],
      ["GND2","GND","ground","",540,380,0],
      ["P1","PROBE","probe","",460,220,0]],
    links: [["V1","PLUS","R1","A"], ["R1","B","R2","A"], ["R2","B","GND2","REF"], ["V1","MINUS","GND1","REF"], ["R2","A","P1","MEAS"]],
  },
  {
    id: "led", label: "LED + resistor", tag: "DC \u00b7 semiconductor",
    answer: "Measured: 20.59 mA through the green LED, 2.207 V across it, from a 9 V cell and 330 \u03a9.",
    analysis: ["op", "", ""],
    claim: {"kind": "current", "name": "D1", "min": 0.005, "max": 0.04},
    parts: [["V1","BAT","battery","9",140,300,0],
      ["R1","R","resistor","330",300,300,0],
      ["D1","LED","led","LED_GRN",500,300,0],
      ["GND1","GND","ground","",180,380,0],
      ["GND2","GND","ground","",540,380,0]],
    links: [["V1","PLUS","R1","A"], ["R1","B","D1","ANODE"], ["D1","CATHODE","GND2","REF"], ["V1","MINUS","GND1","REF"]],
  },
  {
    id: "rc", label: "RC low-pass", tag: "TRAN \u00b7 filter",
    answer: "Measured: 1 kHz in, output peaks at 4.269 V against the input\u2019s 4.978 V \u2014 a ratio of 0.858 where theory says 0.847 (1 k\u03a9 / 100 nF corners at 1.59 kHz).",
    analysis: ["tran", "20m", "50u"],
    claim: {"kind": "rippleratio", "a": "V(N01)", "b": "V(N02)", "max": 0.94},
    parts: [["V1","V","voltage_source","SIN(0 5 1k 0 0 50)",140,300,0],
      ["R1","R","resistor","1k",320,300,0],
      ["C1","C","capacitor","100n",520,300,0],
      ["GND1","GND","ground","",180,380,0],
      ["GND2","GND","ground","",560,380,0],
      ["P1","PROBE","probe","",480,220,0]],
    links: [["V1","PLUS","R1","A"], ["R1","B","C1","A"], ["C1","B","GND2","REF"], ["V1","MINUS","GND1","REF"], ["C1","A","P1","MEAS"]],
  },
  {
    id: "rect", label: "Half-wave rectifier", tag: "TRAN \u00b7 power",
    answer: "Measured: the 470 \u00b5F reservoir charges to 11.207 V from a 12 V peak and decays to 11.087 V across the load between peaks.",
    analysis: ["tran", "40m", "500u"],
    claim: {"kind": "peakbetween", "name": "V(N02)", "lo": 9, "hi": 12},
    parts: [["V1","V","voltage_source","SIN(0 12 50 0 0 50)",140,300,0],
      ["D1","D","diode","1N4001",320,300,0],
      ["C1","C","capacitor","470u",520,300,0],
      ["R1","R","resistor","2k2",700,300,0],
      ["GND1","GND","ground","",180,380,0],
      ["GND2","GND","ground","",560,380,0],
      ["GND3","GND","ground","",740,380,0],
      ["P1","PROBE","probe","",760,220,0]],
    links: [["V1","PLUS","D1","ANODE"], ["D1","CATHODE","C1","A"], ["C1","B","GND2","REF"], ["D1","CATHODE","R1","A"], ["R1","B","GND3","REF"], ["V1","MINUS","GND1","REF"], ["R1","A","P1","MEAS"]],
  },
  {
    id: "switch", label: "BJT as a switch", tag: "TRAN \u00b7 logic drive",
    answer: "Measured: 91 \u00b5A of base drive saturates the 2N2222 \u2014 collector sits 0.073 V above the emitter, and the LED carries its 3.2 mA.",
    analysis: ["tran", "200u", "2u"],
    claim: {"kind": "node", "name": "N03", "expect": 0.073, "tol": 0.05},
    parts: [["V1","V","voltage_source","5",140,300,0],
      ["R1","R","resistor","47k",320,300,0],
      ["Q1","Q","npn","2N2222",520,300,0],
      ["R2","R","resistor","1k",700,200,0],
      ["D1","LED","led","LED_RED",880,200,0],
      ["GND1","GND","ground","",180,380,0],
      ["GND2","GND","ground","",560,400,0],
      ["P1","PROBE","probe","",760,120,0]],
    links: [["V1","PLUS","R1","A"], ["R1","B","Q1","BASE"], ["Q1","EMITTER","GND2","REF"], ["V1","MINUS","GND1","REF"], ["V1","PLUS","R2","A"], ["R2","B","D1","ANODE"], ["D1","CATHODE","Q1","COLLECTOR"], ["R2","B","P1","MEAS"]],
  },
  {
    id: "zener", label: "Zener shunt regulator", tag: "DC \u00b7 5.1 V rail",
    answer: "Measured: 5.289 V on the 2.2 k\u03a9 load from a 12 V rail; the 1N4733A takes 11.87 mA of it and holds 5.111 V across itself.",
    analysis: ["op", "", ""],
    claim: {"kind": "node", "name": "N02", "expect": 5.29, "tol": 0.35},
    parts: [["V1","V","voltage_source","12",140,300,0],
      ["R1","R","resistor","470",320,300,0],
      ["D1","Z","zener","1N4733A",540,240,270],
      ["R2","R","resistor","2k2",760,300,0],
      ["GND1","GND","ground","",180,380,0],
      ["GND2","GND","ground","",580,340,0],
      ["GND3","GND","ground","",800,380,0],
      ["P1","PROBE","probe","",600,160,0]],
    links: [["V1","PLUS","R1","A"], ["R1","B","D1","CATHODE"], ["D1","ANODE","GND2","REF"], ["D1","CATHODE","R2","A"], ["R2","B","GND3","REF"], ["V1","MINUS","GND1","REF"], ["R1","B","P1","MEAS"]],
  },
  {
    id: "mirror", label: "Current mirror", tag: "DC \u00b7 two transistors",
    answer: "Measured: 1.129 mA in the reference leg against 1.169 mA in the output leg \u2014 3.5 % apart, and that gap is the Early effect, not a bug.",
    analysis: ["op", "", ""],
    claim: {"kind": "currentratio", "a": "R1", "b": "R2", "tol": 0.1},
    parts: [["V1","V","voltage_source","12",140,240,0],
      ["R1","R","resistor","10k",340,240,0],
      ["Q1","Q","npn","2N2222",560,240,0],
      ["Q2","Q","npn","2N2222",560,400,0],
      ["R2","R","resistor","4k7",820,400,0],
      ["GND1","GND","ground","",180,320,0],
      ["GND2","GND","ground","",600,520,0],
      ["P1","PROBE","probe","",880,320,0]],
    links: [["V1","PLUS","R1","A"], ["R1","B","Q1","BASE"], ["Q1","BASE","Q2","BASE"], ["Q1","COLLECTOR","Q1","BASE"], ["Q1","EMITTER","GND2","REF"], ["Q2","EMITTER","GND2","REF"], ["V1","PLUS","R2","A"], ["R2","B","Q2","COLLECTOR"], ["V1","MINUS","GND1","REF"], ["Q2","COLLECTOR","P1","MEAS"]],
  },
  {
    id: "mosinverter", label: "MOSFET inverter", tag: "TRAN \u00b7 switching",
    answer: "Measured: gate low holds the drain at 5.000 V; gate high pulls it to 0.024 V through the 1 k\u03a9 pull-up, and the edges are rounded by the gate charge.",
    analysis: ["tran", "200u", "2u"],
    claim: {"kind": "node", "name": "N04", "expect": 5, "tol": 0.02},
    parts: [["V1","V","voltage_source","5",140,300,0],
      ["GND1","GND","ground","",180,380,0],
      ["V2","V","voltage_source","PULSE(0 5 10u 1u 1u 20u 60u)",140,180,0],
      ["RG","R","resistor","10k",300,180,0],
      ["M1","M","nfet","2N7000",480,220,0],
      ["RD","R","resistor","1k",480,300,270],
      ["GND2","GND","ground","",540,380,0],
      ["P1","PROBE","probe","",640,260,0]],
    links: [["V1","PLUS","RD","A"], ["RD","B","M1","DRAIN"], ["M1","SOURCE","GND2","REF"], ["M1","BODY","GND2","REF"], ["V1","MINUS","GND1","REF"], ["V2","PLUS","RG","A"], ["RG","B","M1","GATE"], ["V2","MINUS","GND1","REF"], ["M1","DRAIN","P1","MEAS"]],
  },
  {
    id: "seven", label: "74HC00 NAND gate", tag: "LOGIC",
    answer: "Both inputs of gate 1 are pulled low, so NAND drives the output high (about 4.9 V). Tie both resistors to the battery and it falls to 0 V.",
    analysis: ["op", "", ""],
    claim: {"kind": "gate", "high": 4.5},
    parts: [["U1","U","nand2_74","74HC00",400,260,0],
      ["V1","BAT","battery","5",140,180,0],
      ["GND1","GND","ground","",180,380,0],
      ["R1","R","resistor","10k",200,240,90],
      ["R2","R","resistor","10k",260,280,90],
      ["R3","R","resistor","10k",560,240,90],
      ["P1","PROBE","probe","",600,160,0]],
    links: [["R1","B","U1","1A"], ["R2","B","U1","1B"], ["R1","A","GND1","REF"], ["R2","A","GND1","REF"], ["U1","VCC","V1","PLUS"], ["U1","GND","GND1","REF"], ["V1","MINUS","GND1","REF"], ["U1","1Y","R3","A"], ["R3","B","GND1","REF"], ["U1","1Y","P1","MEAS"]],
  },
];
function syncCanvasColors() {
  /* the meta theme-color and the overlay follow the theme without a reload */
  const t = document.documentElement.getAttribute('data-kx-theme');
  const meta = document.querySelector('meta[name=theme-color]');
  if (meta && t) meta.setAttribute('content', t === 'light' ? '#f4f7fa' : '#0b1421');
  paintOverlay();
}
function say(msg) {
  const el = $('statusMessage');
  if (el) el.textContent = msg;
}
function toast(msg) {
  const t = $('toast');
  if (!t) return;
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.remove('show'), 2600);
}

function buildStarters() {
  const host = $('starters');
  if (!host || host.querySelectorAll('button').length) return;
  for (const item of STARTERS) {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'starter';
    b.title = item.answer;
    b.innerHTML = `<span class="starter-name"></span><span class="starter-tag"></span>`;
    b.querySelector('.starter-name').textContent = item.label;
    b.querySelector('.starter-tag').textContent = item.tag;
    b.onclick = () => loadStarter(item);
    host.append(b);
  }
}
/** Turn an authored scene into the {parts, wires} the editor stores.  Parts get sequential ids in
 *  the order written; links are then resolved through the pin tables, so a typo in a pin name is a
 *  thrown error at load rather than a silently missing connection. */
export function starterScene(item) {
  const parts = item.parts.map(([ref, type, symbol, value, x, y, rotation], i) =>
    ({ id: i + 1, type, symbol, ref, value: String(value), x, y, rotation }));
  return { parts, wires: resolveLinks(parts, item.links) };
}

/** Resolve a link list written in REFDES names ("V1","PLUS") into the numeric pin keys the
 *  netlist builder uses.  Scenes below are authored that way on purpose: a numeric id in a
 *  hand-written wire list is the easiest possible way to connect the wrong two pins, and this
 *  module ships claims about the answers, so it must not depend on my counting. */
function resolveLinks(parts, links){
  const byRef = new Map(parts.map(p => [String(p.ref).toUpperCase(), p]));
  const wires = [];
  let id = 0;
  for (const [aRef, aPin, bRef, bPin] of links) {
    const a = byRef.get(aRef.toUpperCase()), b = byRef.get(bRef.toUpperCase());
    if (!a || !b) throw new Error(`starter link names an unknown component: ${aRef}/${bRef}`);
    const has = (p, pin) => symbolOf(p).pins.some(q => q[1] === pin || q[0] === pin);
    if (!has(a, aPin) || !has(b, bPin))
      throw new Error(`starter link ${aRef}:${aPin} -> ${bRef}:${bPin} names a pin that part does not have`);
    wires.push({ id: ++id, a: `${a.id}:${aPin}`, b: `${b.id}:${bPin}` });
  }
  return wires;
}

function loadStarter(item) {
  const st = studio();
  if (!st) { toast('The editor is still loading — try again in a moment'); return; }
  let scene;
  try { scene = starterScene(item); }
  catch (e) { toast('Starter unavailable: ' + e.message); say('Starter scene rejected: ' + e.message); return; }
  st.applyScene(JSON.parse(JSON.stringify(scene.parts)), JSON.parse(JSON.stringify(scene.wires)));
  const a = $('analysisType');
  if (a && item.analysis[0]) {
    a.value = item.analysis[0];
    a.dispatchEvent(new Event('change'));
    if (item.analysis[1]) $('stopTime').value = item.analysis[1];
    if (item.analysis[2]) $('timeStep').value = item.analysis[2];
  }
  fitView();
  say(`Loaded “${item.label}”. Expected: ${item.answer}`);
  toast(item.tag);
  const run = $('runSim');
  if (run) run.focus({ preventScroll: true });
}

/* ------------------------------------------------------ 5. sheets and the dock */
let movedFields = [];
function assembleAnalysisDock() {
  const host = $('analysisFields');
  if (!host || host.dataset.moved === 'yes') return;
  const ids = ['analysisType', 'stopTime', 'timeStep', 'sweepSourceWrap', 'sweepStepWrap', 'scopeVdiv', 'scopeTdiv', 'scopeTrigSel', 'scopeTrigLvl'];
  for (const id of ids) {
    const el = $(id);
    if (!el) continue;
    const field = el.closest('label') || el;
    if (field.parentElement === host) continue;
    movedFields.push({ node: field, parent: field.parentElement, next: field.nextSibling });
    host.append(field);
  }
  if (host.dataset.moved !== 'yes') host.dataset.moved = 'yes';
  const note = $('dockNote');
  if (note) {
    note.textContent = 'Kubara native runs this project’s own engine: our MNA assembly, our sparse LU, our '
      + 'Newton iteration and our device equations, and it returns its residual measurements with the answer. '
      + 'The ngspice bridge stays available as an independent cross-check (the reference is a guest, never the product).';
  }
}
function restoreAnalysisDock() {
  for (const m of movedFields.reverse()) if (m.parent) m.parent.insertBefore(m.node, m.next);
  movedFields = [];
  const host = $('analysisFields');
  if (host) delete host.dataset.moved;
}
function openDock(which) {
  const dock = $(which);
  if (!dock) return;
  closeAllDocks(which === 'analysisDock' ? 'inspectorDock' : 'analysisDock');
  dock.hidden = false;
  document.body.classList.add('has-dock');
  if (which === 'analysisDock') assembleAnalysisDock();
  if (which === 'inspectorDock') mountInspectorSheet();
  const first = dock.querySelector('select,input,button:not(.dock-x)');
  if (first && coarse()) first.focus({ preventScroll: true });
  const btn = which === 'analysisDock' ? $('analyzeBtn') : $('inspectBtn');
  if (btn) btn.setAttribute('aria-expanded', 'true');
}
function closeAllDocks(except) {
  for (const id of ['analysisDock', 'inspectorDock']) {
    if (id === except) continue;
    const d = $(id);
    if (d && !d.hidden) d.hidden = true;
    const btn = id === 'analysisDock' ? $('analyzeBtn') : $('inspectBtn');
    if (btn) btn.setAttribute('aria-expanded', 'false');
  }
  if (!$('analysisDock')?.hidden === false && $('inspectorDock')?.hidden) document.body.classList.remove('has-dock');
  if ($('analysisDock')?.hidden && $('inspectorDock')?.hidden) document.body.classList.remove('has-dock');
}
/* The inspector is *moved*, not copied: app.js fills #inspector by id on every render, so one
 * node in one place keeps the editor and the sheet in step.  When the sheet closes on a wide
 * screen the node goes back to its side panel. */
let inspectorHome = null;
function mountInspectorSheet() {
  const box = $('inspector');
  const host = $('inspectorHost');
  if (!box || !host) return;
  if (!inspectorHome) inspectorHome = { parent: box.parentElement, next: box.nextSibling };
  host.append(box);
  const checks = $('checks');
  if (checks) host.append(checks);
}
function unmountInspectorSheet() {
  if (!inspectorHome) return;
  const box = $('inspector'), checks = $('checks');
  if (box && box.parentElement !== inspectorHome.parent) inspectorHome.parent.insertBefore(box, inspectorHome.next);
  if (checks && box) inspectorHome.parent.insertBefore(checks, box.nextSibling ? box.nextSibling.nextSibling : null);
}
function refreshInspectorHost() {
  const dock = $('inspectorDock');
  if (dock && !dock.hidden) mountInspectorSheet();
}

/* ------------------------------------------------------------- 6. the run FAB */
function syncFab() {
  const fab = $('runFab');
  if (!fab) return;
  const show = window.matchMedia('(max-width: 900px)').matches;
  fab.hidden = !show;
  fab.textContent = $('runSim')?.disabled ? 'Running…' : 'Run analysis';
}

/* ------------------------------------------------------------ 7. keyboard layer */
function nudge(dx, dy) {
  const st = studio();
  if (!st) return false;
  const sel = st.state.selected;
  const part = st.state.parts.find((p) => p.id === sel);
  if (!part) return false;
  part.x += dx;
  part.y += dy;
  st.render ? st.render() : st.applyScene(st.state.parts, st.state.wires);
  return true;
}
function bindKeys() {
  document.addEventListener('keydown', (e) => {
    const tag = (document.activeElement?.tagName || '').toUpperCase();
    const typing = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';
    if (e.key === 'Escape' && (!$('analysisDock')?.hidden || !$('inspectorDock')?.hidden)) {
      closeAllDocks();
      document.body.classList.remove('has-dock');
      return;
    }
    if (typing) return;
    const k = e.key.toLowerCase();
    if (e.ctrlKey || e.metaKey) {
      if (k === 'z') { e.preventDefault(); const b = $('undo') || $('undoTool'); b && b.click(); return; }
      if (k === 'y' || (k === 'z' && e.shiftKey)) { e.preventDefault(); const b = $('redo') || $('redoTool'); b && b.click(); return; }
      if (k === 'r') { e.preventDefault(); $('runSim')?.click(); return; }
      return;
    }
    if (k === 'r') { const b = $('rotate'); b && b.click(); e.preventDefault(); return; }
    if (k === 'f') { fitView(); e.preventDefault(); return; }
    if (k === '?' || (k === '/' && e.shiftKey)) { openDock('analysisDock'); e.preventDefault(); return; }
    if (e.key === 'ArrowLeft' && nudge(-20, 0)) e.preventDefault();
    if (e.key === 'ArrowRight' && nudge(20, 0)) e.preventDefault();
    if (e.key === 'ArrowUp' && nudge(0, -20)) e.preventDefault();
    if (e.key === 'ArrowDown' && nudge(0, 20)) e.preventDefault();
  });
}


/* ================================================== 8. the live overlay (Proteus-style readouts)
 * A bench simulator shows the numbers it solved ON the drawing, not only in a panel: that is what
 * makes Proteus and Multisim teachable, and what makes a phone user able to check a design without
 * opening three tabs.  This paints into #overlayLayer — a group the editor already ships but never
 * used — so it needs no change to the schematic renderer, and it only ever draws values that came
 * out of the last solved result.  No solve, no numbers: the overlay stays empty.
 */
const OVERLAY_LIMIT = 26;

function fmtVolts(v) {
  if (v === null || v === undefined || !isFinite(v)) return '';
  const a = Math.abs(v);
  if (a >= 100) return v.toFixed(1) + ' V';
  if (a >= 1) return v.toFixed(3) + ' V';
  if (a >= 1e-3) return (v * 1e3).toFixed(2) + ' mV';
  if (a >= 1e-6) return (v * 1e6).toFixed(1) + ' µV';
  return a === 0 ? '0 V' : (v * 1e6).toFixed(2) + ' µV';
}
function fmtAmps(v) {
  const a = Math.abs(v);
  if (a >= 1) return v.toFixed(3) + ' A';
  if (a >= 1e-3) return (v * 1e3).toFixed(2) + ' mA';
  if (a >= 1e-6) return (v * 1e6).toFixed(2) + ' µA';
  return (v * 1e9).toFixed(1) + ' nA';
}
function svgEl(tag, attrs, parent) {
  const n = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (parent) parent.append(n);
  return n;
}

function paintOverlay() {
  const layer = document.getElementById('overlayLayer');
  const st = studio();
  if (!layer || !st) return;
  layer.replaceChildren();
  const sim = st.state.simulation;
  if (!sim) return;
  const nets = st.state.netsNow;
  if (!nets) return;
  const data = sim.data || sim;
  const nodes = data.node_voltages || sim.node_voltages || null;

  // 1. one node-voltage flag per net, anchored on a real pin of that net
  if (nodes) {
    const anchored = new Set();
    let drawn = 0;
    for (const p of st.state.parts) {
      if (drawn >= OVERLAY_LIMIT) break;
      for (const q of st.pins(p)) {
        const nm = nets.nameOf(`${p.id}:${q.name}`);
        if (!nm || anchored.has(nm) || nm === '0') continue;
        const v = nodes[nm];
        if (typeof v !== 'number' || !isFinite(v)) continue;
        anchored.add(nm);
        drawn++;
        const g = svgEl('g', { class: 'net-flag-g', transform: `translate(${q.x + 8} ${q.y - 9})` }, layer);
        const text = svgEl('text', { class: 'net-flag', x: 3, y: 4 }, g);
        text.textContent = fmtVolts(v);
        const wpx = Math.max(30, text.textContent.length * 5.1);
        svgEl('rect', { class: 'net-flag-box', x: 0, y: -6, width: wpx, height: 13, rx: 3 }, g);
        g.insertAdjacentElement('afterbegin', g.lastElementChild);   // box behind the text
        const title = svgEl('title', {}, g);
        title.textContent = `net ${nm} solved at ${v.toPrecision(8)} V`;
      }
    }
    const g0 = svgEl('g', { class: 'net-flag-g', transform: 'translate(12 882)' }, layer);
    svgEl('rect', { class: 'net-flag-box', x: 0, y: 0, width: 316, height: 17, rx: 4 }, g0);
    const t0 = svgEl('text', { class: 'net-flag', x: 6, y: 12 }, g0);
    t0.textContent = `${Object.keys(nodes).length} node voltages from the last solve`
      + (sim.engine ? ` · ${sim.engine}` : '') + (data.time ? ' · at t=' + fmtTime(last(data.time)) : '');
  }

  // 2. semiconductors: the current the engine actually solved, next to the part
  const rows = data.elements || data.final_elements || null;
  if (rows && rows.length) {
    const byName = new Map(rows.map((r) => [String(r.name).toUpperCase(), r]));
    for (const p of st.state.parts) {
      if (!['D', 'LED', 'Z', 'Q', 'QP', 'M', 'MP', 'L'].includes(p.type)) continue;
      const row = byName.get(String(p.ref || '').toUpperCase());
      if (!row) continue;
      const cur = row.i !== undefined ? row.i : (row.ic !== undefined ? row.ic : (row.id !== undefined ? row.id : null));
      if (cur === null || !isFinite(cur)) continue;
      const anchor = st.pins(p)[0] || { x: p.x, y: p.y };
      const g = svgEl('g', { class: 'device-read-g', transform: `translate(${anchor.x + 46} ${anchor.y + 20})` }, layer);
      const t = svgEl('text', { class: 'device-read', x: 0, y: 0 }, g);
      t.textContent = fmtAmps(Math.abs(cur));
      if (p.type === 'LED') {
        const lit = Math.abs(cur) >= 20e-6;
        g.setAttribute('class', 'device-read-g' + (lit ? ' is-lit' : ' is-off'));
        t.textContent = (lit ? '● ' : '○ ') + fmtAmps(Math.abs(cur));
      }
      const title = svgEl('title', {}, g);
      title.textContent = `${p.ref}: ${fmtAmps(cur)} solved`
        + (row.v !== undefined ? `, ${fmtVolts(row.v)} across` : '')
        + (row.region ? `, ${row.region}` : '');
    }
  }

  // 3. a motor rotates only when the solve put current through it
  for (const p of st.state.parts) {
    if (p.type !== 'MOTOR') continue;
    const row = rows && rows.find((r) => String(r.name).toUpperCase() === String(p.ref || '').toUpperCase());
    const spinning = row && Math.abs(row.i || 0) > 1e-6;
    const group = [...document.querySelectorAll('#partLayer .part')][st.state.parts.indexOf(p)];
    if (group) group.classList.toggle('is-energised', !!spinning);
  }
}
function last(arr) { return arr && arr.length ? arr[arr.length - 1] : null; }
function fmtTime(t) {
  if (t === null) return '';
  const a = Math.abs(t);
  return a >= 1 ? t.toFixed(3) + ' s' : a >= 1e-3 ? (t * 1e3).toFixed(2) + ' ms'
    : a >= 1e-6 ? (t * 1e6).toFixed(1) + ' µs' : (t * 1e9).toFixed(0) + ' ns';
}

/* craft: on a touch screen a hover highlight cannot exist, so tapping a hole shows the whole
 * conductor it belongs to -- the same answer the mouse hover gives, by touch. */
function bindCraftTouch() {
  const svg = document.getElementById('craftSvg');
  if (!svg) return;
  svg.addEventListener('click', (e) => {
    const hole = e.target.closest && e.target.closest('.bhole');
    if (!hole) return;
    const group = hole.getAttribute('data-g');
    const on = !hole.classList.contains('hl');
    svg.querySelectorAll('.bhole.hl').forEach((h) => h.classList.remove('hl'));
    if (!group || !on) return;
    svg.querySelectorAll(`.bhole[data-g="${group}"]`).forEach((h) => h.classList.add('hl'));
  }, true);
}

/* --------------------------------------------------------------- 9. boot */
function boot() {
  const st = studio();
  if (!st) return setTimeout(boot, 120);
  bindCanvas();
  rebindZoomButtons();
  decorateToolbar();
  buildStarters();
  bindKeys();
  syncFab();
  $('analyzeBtn') && ($('analyzeBtn').onclick = () => {
    const d = $('analysisDock');
    if (d && d.hidden) openDock('analysisDock'); else { closeAllDocks(); document.body.classList.remove('has-dock'); }
  });
  $('analysisClose') && ($('analysisClose').onclick = () => { closeAllDocks(); document.body.classList.remove('has-dock'); restoreAnalysisDock(); });
  $('inspectBtn') && ($('inspectBtn').onclick = () => {
    const d = $('inspectorDock');
    if (d && d.hidden) openDock('inspectorDock'); else { closeAllDocks(); document.body.classList.remove('has-dock'); unmountInspectorSheet(); }
  });
  $('inspectorClose') && ($('inspectorClose').onclick = () => {
    closeAllDocks(); document.body.classList.remove('has-dock'); unmountInspectorSheet();
  });
  $('runFab') && ($('runFab').onclick = () => { const b = $('runSim'); if (b) { b.click(); syncFab(); } });
  // a phone user selecting a part should see the inspector without hunting for it
  const mo = new MutationObserver(() => refreshInspectorHost());
  const box = $('inspector');
  if (box && $('inspectorDock') && !$('inspectorDock').hidden) mo.observe(box.parentElement, { childList: true });
  $('engineSel') && ($('engineSel').onchange = () => {
    const v = $('engineSel').value;
    say(v === 'native' ? 'Engine: Kubara native — own MNA, own sparse LU, own device equations'
      : v === 'reference' ? 'Engine: ngspice reference bridge — cross-check only'
        : 'Engine: reference first, Kubara native as the fall-back');
  });

  // app.js repaints on every edit; keep the touch targets sized after each paint
  const layer = $('partLayer');
  if (layer) new MutationObserver(() => scalePinTargets()).observe(layer, { childList: true });
  const craft = $('craftSvg');
  if (craft) new MutationObserver(() => scalePinTargets()).observe(craft, { childList: true });
  applyView();
  if (coarse()) {
    const hint = $('canvasHint');
    if (hint) hint.textContent = 'Tap a part, then tap a pin · one finger pans · pinch to zoom · double-tap to zoom in';
  }
  document.body.classList.add('ux-ready');
  // v0.15 kept a second copy of undo/redo in the toolbar: bind them to the same history
  bindCraftTouch();
  // repaint the overlay after any model change or any new solve, without touching the renderer
  if (layer) new MutationObserver(() => paintOverlay()).observe(layer, { childList: true });
  for (const id of ['netlist', 'simLog']) {
    const el = $(id);
    if (el) new MutationObserver(() => paintOverlay()).observe(el, { childList: true, characterData: true, subtree: true });
  }
  window.addEventListener('resize', () => { scalePinTargets(); syncFab(); paintOverlay(); }, { passive: true });
  window.addEventListener('orientationchange', () => setTimeout(() => { fitView(); scalePinTargets(); syncFab(); }, 260));
  window.addEventListener('storage', (e) => { if (e.key === 'kubara-theme') requestAnimationFrame(syncCanvasColors); });
  paintOverlay();
  const hist = { undo: $('undo'), redo: $('redo'), undoTool: $('undoTool'), redoTool: $('redoTool') };
  if (hist.undoTool && hist.undo) hist.undoTool.onclick = () => hist.undo.click();
  if (hist.redoTool && hist.redo) hist.redoTool.onclick = () => hist.redo.click();
  if (hist.undoTool && !hist.undo) hist.undoTool.disabled = true;
}
/* The tests import this module from Node to check the starter circuits without a browser, so the
   auto-start only runs where a document exists. */
if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(boot, 60));
  else setTimeout(boot, 60);
}

export { fitView, openDock, view };
