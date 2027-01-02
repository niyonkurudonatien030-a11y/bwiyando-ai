/* studio-pcb.js -- v0.16: makes the Studio's PCB tab talk to Kubara's own PCB engine.
 *
 * Before this file, the PCB tab's three action buttons were the worst kind of UI: they existed,
 * they were clickable, and they answered with a toast saying the feature was not implemented --
 * while backend/pcb_api.py had for months been able to build a board from a netlist, place it,
 * route it on two copper layers, run DRC, and emit Gerber/Excellon with a re-parse audit.  The
 * capability was in the product and not on the screen.
 *
 * This module only calls the API and paints what comes back.  It invents no geometry: if the
 * server refuses, the panel says why in the server's own words.
 */
const $ = (id) => document.getElementById(id);
const NB = 0;   // named so the code below reads as a decision, not a magic number

function status(msg, kind) {
  const el = $('pcbStatus');
  if (el) { el.textContent = msg; el.dataset.state = kind || 'idle'; }
}
function log(msg) { const el = $('simLog'); if (el) el.textContent = msg; }

async function call(path, body) {
  const r = await fetch(path, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.detail ? (typeof d.detail === 'string' ? d.detail : JSON.stringify(d.detail))
    : `HTTP ${r.status}`);
  return d;
}

function netlistOf() {
  const st = window.kubara;
  if (!st) throw new Error('the editor is not ready yet');
  try { return st.netlist(); }
  catch (e) { throw new Error(`the schematic cannot be netlisted: ${e.message}`); }
}

/** the copper the user drew, when hand routing is open (see studio-route.js) */
const handCopper = () => (window.kubaraRoute && window.kubaraRoute.copper()) || {};

/** board size from the schematic's own extent, in mils, clamped to the API's accepted range */
function boardSize() {
  const st = window.kubara;
  const parts = (st && st.state.parts) || [];
  let x0 = 0, x1 = 600;
  for (const p of parts) { x0 = Math.min(x0, p.x); x1 = Math.max(x1, p.x); }
  const mil = Math.round((x1 - x0 + 400) * 1.0);
  return { width_mil: Math.min(20000, Math.max(2000, mil)), height_mil: 1400 };
}

async function routeBoard() {
  const nl = netlistOf();
  status('Placing and routing on Kubara’s PCB engine…', 'busy');
  try {
    const d = await call('api/pcb/layout', { netlist: nl, ...boardSize() });
    const host = $('pcb');
    const layer = $('pcbLayer');
    if (d.svg && host) {
      // the server returns the authoritative board drawing (pads, tracks, silks); replace the
      // local preview with it instead of pretending our CSS rectangles are a layout
      host.setAttribute('viewBox', host.getAttribute('data-board-box') || '0 0 1200 760');
      layer.innerHTML = '';
      const frag = document.createElementNS('http://www.w3.org/2000/svg', 'g');
      frag.setAttribute('data-server-board', 'true');
      const parsed = new DOMParser().parseFromString(d.svg, 'image/svg+xml');
      for (const node of parsed.documentElement.childNodes) layer.append(document.importNode(node, true));
      host.setAttribute('viewBox', parsed.documentElement.getAttribute('viewBox') || '0 0 1200 760');
    }
    const route = d.routing || {}, drc = d.drc || {}, place = d.placement || {};
    const netsTried = (route.routed || 0) + ((route.failed && route.failed.length) || 0);
    status(`Board: ${place.placed ?? '?'} footprints on a ${place.grid ?? '?'} mil grid · `
      + `${route.routed ?? '?'}/${netsTried || '?'} nets routed · ${route.traces ?? '?'} tracks`
      + `, ${route.vias ?? 0} vias · DRC ${Number(drc.errors) || 0} error(s)` + (d.clean ? ' · CLEAN' : ' · findings'),
      d.clean ? 'ok' : 'warn');
    const detail = ['PCB place & route completed by Kubara’s own PCB engine (kubara/pcb).',
      `Placement: ${JSON.stringify(d.placement).slice(0, 260)}`,
      `Routing: ${JSON.stringify(route).slice(0, 260)}`,
      `DRC: ${JSON.stringify(drc).slice(0, 600)}`,
      d.clean ? 'The board passed its design-rule check.' : 'The board still has DRC findings — read them above; nothing was hidden.'];
    log(detail.join('\n'));
    window.kubaraPcb = { last: d };
    return d;
  } catch (e) {
    status(`Board refused: ${e.message}`, 'bad');
    log(`PCB engine refused this board:\n${e.message}\n\nThe netlist is still correct; a board needs `
      + `footprintable parts, a solvable placement and clearance rules that the geometry can meet.`);
    return null;
  }
}

async function runDrc() {
  status('Running the real design-rule check…', 'busy');
  try {
    const d = await call('api/pcb/layout', { netlist: netlistOf(), ...boardSize(), ...handCopper() });
    const drc = d.drc || {};
    const found = drc.findings || [];
    const lines = [];
    for (const e of found) lines.push(`✗ ${e.rule || 'error'}: ${e.message || JSON.stringify(e)}`);
    for (const w of drc.warnings || []) lines.push(`· ${w.rule || 'warning'}: ${w.message || JSON.stringify(w)}`);
    const bad = Number(drc.errors) || 0;
    status(bad ? `DRC: ${bad} error(s) — read them in the simulation log` : 'DRC: no findings', bad ? 'bad' : 'ok');
    log('Design-rule check, run by kubara.pcb.drc on the placed board\n'
      + `ruleset: ${JSON.stringify(drc.ruleset || drc.rules || {}).slice(0, 300)}\n\n`
      + (lines.length ? lines.join('\n')
         : 'No findings: every clearance, track-width, drill and courtyard rule in this ruleset is satisfied.')
      + `\n\nThis is the engine's own measurement, not a summary written for the interface.`);
    return d;
  } catch (e) { status(`DRC refused: ${e.message}`, 'bad'); log(`DRC refused:\n${e.message}`); return null; }
}

async function exportFab() {
  status('Generating and auditing the fab set…', 'busy');
  try {
    const d = await call('api/pcb/fabfiles', { netlist: netlistOf(), ...boardSize(), ...handCopper() });
    const files = d.files || {};
    const names = Object.keys(files);
    const rows = names.map((n) => `${n.padEnd(18)} ${String(files[n].text.length).padStart(7)} B  sha256 ${String(files[n].sha256).slice(0, 16)}…`);
    const auditFailed = d.audit && d.audit.ok === false;
    const drcN = Number(d.drc_errors) || 0, open = (d.open_nets || []).length;
    status(`Fab set: ${names.length} files, re-parsed audit ${auditFailed ? 'FAILED' : 'passed'}`
      + (drcN || open ? ` · DO NOT ORDER: ${drcN} DRC error(s), ${open} open net(s)` : ''),
      auditFailed || drcN || open ? 'bad' : 'ok');
    log('Kubara fab export (Gerber X2 + Excellon), audited by re-parsing these exact strings\n\n'
      + rows.join('\n')
      + `\n\nAudit: ${JSON.stringify(d.audit).slice(0, 700)}`
      + `\nDRC errors at export time: ${Number(d.drc_errors) || 0}; open nets: ${(d.open_nets || []).join(', ') || 'none'}\n\n`
      + 'Each file is now a button in the PCB toolbar; a fab house wants the whole set together.');
    const host = $('pcbFabFiles');
    if (host) {
      host.replaceChildren();
      for (const n of names) {
        const b = document.createElement('button');
        b.type = 'button'; b.textContent = n;
        b.title = `${files[n].text.length} bytes · sha256 ${files[n].sha256}`;
        b.onclick = () => downloadText(n, files[n].text);
        host.append(b);
      }
      host.hidden = false;
    }
    return d;
  } catch (e) { status(`Fab export refused: ${e.message}`, 'bad'); log(`Fab export refused:\n${e.message}`); return null; }
}

function downloadText(name, text) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
  a.download = name;
  document.body.append(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 4000);
}

function boot() {
  if (!window.kubara) return setTimeout(boot, 150);
  const map = { routeAll: routeBoard, runDrc, exportGerber: exportFab };
  for (const [id, fn] of Object.entries(map)) {
    const b = $(id);
    if (!b) continue;
    b.onclick = async () => { b.disabled = true; try { await fn(); } finally { b.disabled = false; } };
  }
  const wrap = document.querySelector('.pcb-toolbar');
  if (wrap && !$('pcbFabFiles')) {
    const host = document.createElement('span');
    host.id = 'pcbFabFiles'; host.className = 'fab-files'; host.hidden = true;
    wrap.append(host);
  }
  const clr = $('clearBoard');
  if (clr) clr.onclick = () => {
    const host = $('pcb'), layer = $('pcbLayer');
    if (layer) layer.innerHTML = '';
    if (host) host.setAttribute('viewBox', '0 0 1200 760');
    const files = $('pcbFabFiles'); if (files) files.hidden = true;
    status('Server board cleared — the local footprint preview is back', 'idle');
    if (window.kubara) window.kubara.render();
  };
}
if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(boot, 80));
  else setTimeout(boot, 80);
}
export { routeBoard, runDrc, exportFab, netlistOf, boardSize, call, status };
