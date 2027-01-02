/* studio-extras.js -- navigation carried over from the v0.15 studio review: real menus, a command
 * palette (Ctrl+K), drag-and-drop parts, a switch toggle and the optional outside tools.
 * It only presses buttons and calls functions the app already has. */
import { componentCatalog, makeNetlist, pinsOf, unit, switchClosed } from './engine.js';

const $ = (id) => document.getElementById(id);

/** CircuitJS (falstad.com) import text; parts with no equivalent are reported, never dropped silently */
export function toFalstad(parts,wires){
  const k=v=>Math.round(v*0.8), pt=q=>`${k(q.x)} ${k(q.y)}`;
  const lines=['$ 1 0.000001 10 50 5 50'], skipped=[];
  const find=ref=>{const [id,pin]=String(ref).split(':');const p=parts.find(x=>String(x.id)===id);
    return p&&pinsOf(p).find(q=>q.name===pin||q.n===pin);};
  for(const p of parts){
    const pins=pinsOf(p), by=n=>pins.find(q=>q.name===n), v=String(p.value||'').trim();
    try{
      if(p.type==='R')lines.push(`r ${pt(by('A'))} ${pt(by('B'))} 0 ${unit(v)}`);
      else if(p.type==='C')lines.push(`c ${pt(by('A'))} ${pt(by('B'))} 0 ${unit(v)} 0 0`);
      else if(p.type==='L')lines.push(`l ${pt(by('A'))} ${pt(by('B'))} 0 ${unit(v)} 0`);
      else if(p.type==='V'||p.type==='BAT'){
        const sin=/^SIN\s*\(\s*(\S+)\s+(\S+)\s+(\S+?)\s*\)$/i.exec(v);
        const tail=sin?`0 1 ${unit(sin[3])} ${unit(sin[2])} ${unit(sin[1])} 0 0.5`
                      :`0 0 40 ${unit(v.replace(/^DC\s+/i,''))} 0 0 0.5`;
        lines.push(`v ${pt(by('MINUS'))} ${pt(by('PLUS'))} ${tail}`);}
      else if(p.type==='D')lines.push(`d ${pt(by('ANODE'))} ${pt(by('CATHODE'))} 2 default`);
      else if(p.type==='LED')lines.push(`162 ${pt(by('ANODE'))} ${pt(by('CATHODE'))} 2 default-led 0 1 0 0.01`);
      else if(p.type==='GND'){const q=pins[0];lines.push(`g ${pt(q)} ${k(q.x)} ${k(q.y)+16} 0 0`);}
      else if(p.type!=='PROBE'&&p.type!=='JUNC')skipped.push(p.ref||p.type);
    }catch(e){skipped.push(p.ref||p.type);}
  }
  for(const w of wires){const a=find(w.a),b=find(w.b);if(!a||!b)continue;
    if(a.x!==b.x&&a.y!==b.y)lines.push(`w ${pt(a)} ${k(b.x)} ${k(a.y)} 0`,`w ${k(b.x)} ${k(a.y)} ${pt(b)} 0`);
    else lines.push(`w ${pt(a)} ${pt(b)} 0`);}
  return {text:lines.join('\n'),skipped};
}

const K = () => window.kubara;
const h = (tag, attrs = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  n.append(...kids);
  return n;
};
const press = (id) => () => $(id)?.click();
const view = (v) => () => K().selectView(v);
const tool = (t) => () => { K().selectView('schematic'); document.querySelector(`[data-tool="${t}"]`)?.click(); };
const snap = (v) => Math.round(v / 20) * 20;

function centre() {
  const b = $('schematic').viewBox.baseVal;
  return [snap(b.x + b.width / 2), snap(b.y + b.height / 2)];
}
const place = (type, x, y) => () => {
  K().selectView('schematic');
  const [cx, cy] = centre();
  K().state.pendingType = null;
  K().addPart(type, x ?? cx, y ?? cy);
};

const MENUS = {
  File: [['New', press('newProject')], ['Open…', press('openProject')], ['Save', press('saveProject'), 'Ctrl+S'], ['Export', press('exportProject')]],
  Edit: [['Undo', press('undo')], ['Redo', press('redo')], ['Rotate', press('rotate')], ['Delete', press('delete'), 'Del']],
  View: [['Schematic', view('schematic')], ['PCB layout', view('pcb')], ['Instruments', view('instruments')], ['Circuit Craft', view('craft')], ['SPICE netlist', view('netlist')], ['Fit circuit', press('zoomFit')]],
  Place: [['Resistor', place('R')], ['Capacitor', place('C')], ['Voltage source', place('V')], ['LED', place('LED')], ['Ground', place('GND')], ['Find a part…', () => palette()]],
  Design: [['Select', tool('select'), 'V'], ['Wire', tool('wire'), 'W'], ['Junction', tool('junction')], ['Probe', tool('probe')]],
  Simulate: [['Run', press('runSim'), 'Ctrl+Enter'], ['Stop', press('stopSim')], ['Noise and tolerance studies…', press('studiesBtn')]],
  PCB: [['Open board', view('pcb')], ['Route by hand', () => { K().selectView('pcb'); $('handRoute')?.click(); }], ['Design-rule check', () => { K().selectView('pcb'); $('runDrc')?.click(); }], ['Download Gerbers', () => { K().selectView('pcb'); $('exportGerber')?.click(); }]],
  Tools: [['Find tool or part…', () => palette(), 'Ctrl+K'], ['Outside tools…', () => outsideTools()]],
  Help: [['Keyboard shortcuts', () => $('shortcutsBtn')?.click()], ['Find anything…', () => palette(), 'Ctrl+K']],
};

function dialog(title, ...body) {
  const close = h('button', { type: 'button' }, 'Close');
  const d = h('dialog', { class: 'st-dialog', 'aria-label': title },
    h('div', { class: 'st-head' }, h('b', {}, title), close), h('div', { class: 'st-body' }, ...body));
  close.onclick = () => d.close();
  d.addEventListener('close', () => d.remove());
  document.body.append(d);
  d.showModal();
  return d;
}

function palette() {
  if (document.querySelector('.kx-palette')) return;
  const all = [];
  for (const [menu, items] of Object.entries(MENUS)) {
    for (const [label, run] of items) if (!/^Find/.test(label)) all.push({ label, kind: menu, run });
  }
  for (const c of componentCatalog) all.push({ label: c.name, kind: 'Part', run: place(c.type) });
  for (const a of document.querySelectorAll('#kxNav a')) all.push({ label: a.textContent.trim(), kind: 'Lab', run: () => { location.href = a.href; } });
  const input = h('input', { type: 'search', placeholder: 'Type a tool, part or lab…', 'aria-label': 'Search tools and parts' });
  const list = h('div', { class: 'kx-hits' });
  const d = dialog('Find', input, list);
  d.classList.add('kx-palette');
  let hits = all;
  const go = (c) => { if (!c) return; d.close(); c.run(); };
  const draw = () => {
    const words = input.value.toLowerCase().split(/\s+/);
    hits = all.filter((c) => words.every((w) => `${c.label} ${c.kind}`.toLowerCase().includes(w)));
    list.replaceChildren(...hits.slice(0, 40).map((c) => {
      const b = h('button', { type: 'button' }, h('span', {}, c.label), h('small', {}, c.kind));
      b.onclick = () => go(c);
      return b;
    }));
  };
  input.addEventListener('input', draw);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { e.preventDefault(); go(hits[0]); }
    if (e.key === 'ArrowDown') { e.preventDefault(); list.firstChild?.focus(); }
  });
  draw();
  input.focus();
}

function outsideTools() {
  const { parts, wires } = K().state;
  const { text, skipped } = toFalstad(parts, wires);
  const link = (href, label) => h('a', { href, target: '_blank', rel: 'noopener noreferrer' }, label);
  const save = h('button', { type: 'button' }, 'Download .cir netlist');
  save.onclick = () => {
    const a = h('a', { download: 'kubara-circuit.cir', href: URL.createObjectURL(new Blob([makeNetlist(parts, wires)], { type: 'text/plain' })) });
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  const values = [...new Set(parts.filter((p) => ['OP', 'T', 'U', 'Q', 'QP', 'M', 'MP', 'D', 'LED'].includes(p.type)).map((p) => p.value))].filter(Boolean);
  dialog('Outside tools',
    h('p', {}, 'Optional. Kubara works without them. A link opens another website and sends it only what the link contains.'),
    h('p', {}, skipped.length ? `CircuitJS will not receive: ${skipped.join(', ')}.` : 'All parts on the sheet transfer to CircuitJS, which uses its own device models.'),
    link(`https://www.falstad.com/circuit/circuitjs.html?cct=${encodeURIComponent(text)}`, 'Open this circuit in CircuitJS'),
    save,
    ...values.map((v) => link(`https://duckduckgo.com/?q=${encodeURIComponent(`${v} datasheet pdf`)}`, `Search for the ${v} datasheet`)));
}

let pop = null;
function closeMenu() {
  pop?.remove();
  pop = null;
  document.querySelectorAll('[data-menu]').forEach((b) => b.setAttribute('aria-expanded', 'false'));
}
function openMenu(button) {
  const was = button.getAttribute('aria-expanded') === 'true';
  closeMenu();
  if (was) return;
  button.setAttribute('aria-expanded', 'true');
  pop = h('div', { class: 'kx-menu', role: 'menu' }, ...MENUS[button.dataset.menu].map(([label, run, key]) => {
    const b = h('button', { type: 'button', role: 'menuitem' }, h('span', {}, label), h('kbd', {}, key || ''));
    b.onclick = () => { closeMenu(); run(); };
    return b;
  }));
  (button.closest('[role="navigation"]') || document.body).append(pop);
  pop.setAttribute('aria-label', button.dataset.menu);
  const r = button.getBoundingClientRect();
  pop.style.top = `${Math.max(4, Math.min(r.bottom + 2, innerHeight - pop.offsetHeight - 4))}px`;
  pop.style.left = `${Math.max(4, Math.min(r.left, innerWidth - pop.offsetWidth - 4))}px`;
  pop.firstChild.focus();
}

function boot() {
  if (!K() || !$('library')) return setTimeout(boot, 150);
  // app.js only toasts a hint on menu clicks; a fresh button replaces that with a real menu
  document.querySelectorAll('[data-menu]').forEach((old) => {
    const b = old.cloneNode(true);
    b.setAttribute('aria-haspopup', 'menu');
    b.setAttribute('aria-expanded', 'false');
    b.addEventListener('click', (e) => { e.stopPropagation(); openMenu(b); });
    old.replaceWith(b);
  });
  document.addEventListener('click', (e) => { if (pop && !pop.contains(e.target)) closeMenu(); });
  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); closeMenu(); palette(); }
    if (e.key === 'Escape') closeMenu();
  });

  const library = $('library'), svg = $('schematic');
  const arm = () => library.querySelectorAll('.lib-item').forEach((b) => { b.draggable = true; });
  new MutationObserver(arm).observe(library, { childList: true, subtree: true });
  arm();
  library.addEventListener('dragstart', (e) => {
    const item = e.target.closest?.('.lib-item');
    if (item?.dataset.type) e.dataTransfer.setData('text/kubara-part', item.dataset.type);
  });
  svg.addEventListener('dragover', (e) => { if (e.dataTransfer.types.includes('text/kubara-part')) e.preventDefault(); });
  svg.addEventListener('drop', (e) => {
    const type = e.dataTransfer.getData('text/kubara-part');
    if (!type) return;
    e.preventDefault();
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse());
    place(type, snap(p.x), snap(p.y))();
  });

  // an Open/Closed button in the inspector while a switch is selected
  const inspector = $('inspector');
  const switchButton = () => {
    const part = K().state.parts.find((p) => p.id === K().state.selected);
    if (!part || part.type !== 'SW' || inspector.querySelector('.kx-switch')) return;
    const b = h('button', { type: 'button', class: 'kx-switch' }, switchClosed(part) ? 'Switch is closed: open it' : 'Switch is open: close it');
    b.onclick = () => { K().checkpoint(); part.value = switchClosed(part) ? 'open' : 'closed'; K().state.simulation = null; K().render(); };
    inspector.prepend(b);
  };
  new MutationObserver(switchButton).observe(inspector, { childList: true });
  switchButton();
}
if (typeof document !== 'undefined') {
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(boot, 110));
  else setTimeout(boot, 110);
}
