/* Kubara Circuits -- browser engine.  v0.15 stage 3: the real pin model.
 *
 * This file mirrors kubara/core/symbols.py.  One table of pins (number, name, role, x, y),
 * one rotation rule (quarter turns about the part origin, (dx,dy)->(-dy,dx), the same as
 * _pin_coordinates), one connection rule (wires join pins AND coincident pins of DIFFERENT
 * parts join -- the editor no longer disagrees with the kernel), and one refusal list:
 * symbols with no simulation model are VISUAL ONLY and block simulation by name.
 * If a number here moves, tests/test_v15_stage3.py fails on both sides of the wall.
 */
export const componentCatalog=[
{type:'R',name:'Resistor',category:'Passive',icon:'R',description:'Fixed resistance — 2 pins',defaultValue:'1k',symbol:'resistor'},{type:'C',name:'Capacitor',category:'Passive',icon:'||',description:'Capacitance — 2 pins',defaultValue:'100n',symbol:'capacitor'},{type:'L',name:'Inductor',category:'Passive',icon:'∿',description:'Inductance — 2 pins',defaultValue:'10m',symbol:'inductor'},{type:'X',name:'Potentiometer',category:'Passive',icon:'↗',description:'Two ends + wiper — visual only',defaultValue:'10k',symbol:'potentiometer'},
{type:'V',name:'Voltage source',category:'Sources',icon:'V',description:'Independent voltage source',defaultValue:'5',symbol:'voltage_source'},{type:'I',name:'Current source',category:'Sources',icon:'I',description:'Independent current source',defaultValue:'1m',symbol:'current_source'},{type:'BAT',name:'Battery',category:'Sources',icon:'+',description:'DC battery source',defaultValue:'9',symbol:'battery'},
{type:'D',name:'Diode 1N4148',category:'Semiconductors',icon:'▷',description:'Anode + cathode',defaultValue:'1N4148',symbol:'diode'},{type:'LED',name:'LED',category:'Semiconductors',icon:'↗',description:'Anode + cathode',defaultValue:'LED-GREEN',symbol:'led'},{type:'Q',name:'NPN transistor',category:'Semiconductors',icon:'N',description:'2N2222 — C, B, E (TO-92 1=E 2=B 3=C)',defaultValue:'2N2222',symbol:'npn'},{type:'M',name:'NMOS transistor',category:'Semiconductors',icon:'M',description:'2N7000 — D, G, S, bulk (TO-92 1=S 2=G 3=D)',defaultValue:'2N7000',symbol:'nfet'},
{type:'OP',name:'Op-amp LM741',category:'Analog ICs',icon:'▷',description:'8 real pins: 1 OFFSET_N1 … 8 NC — visual only',defaultValue:'LM741',symbol:'lm741'},{type:'T',name:'NE555 timer',category:'Analog ICs',icon:'◱',description:'8 real pins: 1 GND … 8 VCC — visual only',defaultValue:'NE555',symbol:'ne555'},{type:'U',name:'74HC00 NAND',category:'Digital ICs',icon:'IC',description:'14 real pins incl. GND/VCC — visual only',defaultValue:'74HC00',symbol:'nand2_74'},{type:'GATE',name:'Logic gate',category:'Digital ICs',icon:'&',description:'Ideal 2-input gate — visual only',defaultValue:'AND',symbol:'nand2'},
{type:'SW',name:'Switch',category:'Electromechanical',icon:'S',description:'SPST drawing — blocked until a real switch model exists',defaultValue:'open',symbol:'switch_spst'},{type:'MOTOR',name:'DC motor',category:'Electromechanical',icon:'M',description:'Motor symbol — visual only',defaultValue:'MOTOR-DC',symbol:'motor'},{type:'GND',name:'Ground',category:'Connectors',icon:'⏚',description:'Reference node — 1 pin (REF)',symbol:'ground'},{type:'PROBE',name:'Voltage probe',category:'Instruments',icon:'V',description:'Measurement marker — 1 pin (MEAS)',symbol:'probe'},{type:'JUNC',name:'Junction',category:'Connectors',icon:'●',description:'Wire junction marker',symbol:'probe'}];

/* ------------------------------------------------------------ the pin tables
 * [number, name, role, x, y] exactly as kubara/core/symbols.py declares them.
 * Unit = one canvas px = 10 units of the 20 px snap grid, sharing the kernel grid. */
export const SYMBOLS = {
  resistor:       {graphic:'resistor',  bbox:{x0:-10,y0:-12,x1:50,y1:12}, pins:[['1','A','passive',0,0],['2','B','passive',40,0]]},
  capacitor:      {graphic:'capacitor', bbox:{x0:-10,y0:-16,x1:50,y1:16}, pins:[['1','A','passive',0,0],['2','B','passive',40,0]]},
  inductor:       {graphic:'inductor',  bbox:{x0:-10,y0:-12,x1:50,y1:12}, pins:[['1','A','passive',0,0],['2','B','passive',40,0]]},
  potentiometer:  {graphic:'potentiometer',bbox:{x0:-10,y0:-30,x1:50,y1:12},pins:[['1','A','passive',0,0],['2','W','passive',20,-20],['3','B','passive',40,0]]},
  network_r4:     {graphic:'dip',       bbox:{x0:-14,y0:-34,x1:54,y1:34}, pins:[['1','IN','passive',0,0],['2','GND','ground',40,-20],['3','OUT','passive',40,20],['4','VREF','passive',0,-20]]},
  voltage_source: {graphic:'source_v',  bbox:{x0:-10,y0:-22,x1:50,y1:22}, pins:[['1','PLUS','power',0,0],['2','MINUS','ground',40,0]]},
  current_source: {graphic:'source_i',  bbox:{x0:-10,y0:-22,x1:50,y1:22}, pins:[['1','PLUS','power',0,0],['2','MINUS','ground',40,0]]},
  battery:        {graphic:'source_v',  bbox:{x0:-10,y0:-22,x1:50,y1:22}, pins:[['1','PLUS','power',0,0],['2','MINUS','ground',40,0]]},
  diode:          {graphic:'diode',     bbox:{x0:-10,y0:-16,x1:50,y1:16}, pins:[['1','ANODE','passive',0,0],['2','CATHODE','passive',40,0]]},
  led:            {graphic:'diode',     bbox:{x0:-10,y0:-30,x1:50,y1:16}, pins:[['1','ANODE','passive',0,0],['2','CATHODE','passive',40,0]]},
  zener:          {graphic:'diode',     bbox:{x0:-10,y0:-16,x1:50,y1:16}, pins:[['1','ANODE','passive',0,0],['2','CATHODE','passive',40,0]]},
  npn:            {graphic:'bjt_npn',   bbox:{x0:-10,y0:-32,x1:54,y1:32}, pins:[['3','COLLECTOR','passive',40,-20],['2','BASE','input',0,0],['1','EMITTER','passive',40,20]]},
  pnp:            {graphic:'bjt_pnp',   bbox:{x0:-10,y0:-32,x1:54,y1:32}, pins:[['1','COLLECTOR','passive',40,20],['2','BASE','input',0,0],['3','EMITTER','passive',40,-20]]},
  nfet:           {graphic:'nfet',      bbox:{x0:-10,y0:-32,x1:54,y1:54}, pins:[['3','DRAIN','passive',40,-20],['2','GATE','input',0,0],['1','SOURCE','passive',40,20],['B','BODY','passive',20,40]]},
  pfet:           {graphic:'pfet',      bbox:{x0:-10,y0:-54,x1:54,y1:32}, pins:[['3','DRAIN','passive',40,20],['2','GATE','input',0,0],['1','SOURCE','passive',40,-20],['B','BODY','passive',20,40]]},
  opamp_5:        {graphic:'opamp',     bbox:{x0:-10,y0:-50,x1:70,y1:50}, pins:[['3','NON_INVERTING','input',0,-20],['2','INVERTING','input',0,20],['7','VPOS','power',20,-40],['4','VNEG','power',20,40],['6','OUTPUT','output',60,0]]},
  lm741:          {graphic:'dip8',      bbox:{x0:-14,y0:-44,x1:54,y1:44}, pins:[['1','OFFSET_N1','passive',0,-30],['2','IN-','input',0,-10],['3','IN+','input',0,10],['4','V-','power',0,30],['5','OFFSET_N2','passive',40,30],['6','OUT','output',40,10],['7','V+','power',40,-10],['8','NC','passive',40,-30]]},
  ne555:          {graphic:'dip8',      bbox:{x0:-14,y0:-44,x1:54,y1:44}, pins:[['1','GND','ground',0,-30],['2','TRIG','input',0,-10],['3','OUT','output',0,10],['4','RESET','input',0,30],['5','CTRL','passive',40,30],['6','THRES','input',40,10],['7','DISCH','output',40,-10],['8','VCC','power',40,-30]]},
  comparator:     {graphic:'opamp',     bbox:{x0:-10,y0:-30,x1:70,y1:30}, pins:[['3','IN+','input',0,-20],['2','IN-','input',0,20],['6','OUT','output',60,0]]},
  vcvs:           {graphic:'diamond',   bbox:{x0:-10,y0:-30,x1:54,y1:30}, pins:[['1','OUT+','output',0,0],['2','OUT-','ground',40,0],['3','IN+','input',40,20],['4','IN-','input',0,20]]},
  vccs:           {graphic:'diamond',   bbox:{x0:-10,y0:-30,x1:54,y1:30}, pins:[['1','OUT+','output',0,0],['2','OUT-','ground',40,0],['3','IN+','input',40,20],['4','IN-','input',0,20]]},
  nand2:          {graphic:'gate_and',  bbox:{x0:-10,y0:-24,x1:54,y1:24}, pins:[['1','A','input',0,-10],['2','B','input',0,10],['3','Y','output',40,0]]},
  buf:            {graphic:'gate_buf',  bbox:{x0:-10,y0:-16,x1:54,y1:16}, pins:[['1','A','input',0,0],['2','Y','output',40,0]]},
  nand2_74:       {graphic:'dip14',     bbox:{x0:-14,y0:-74,x1:54,y1:74}, pins:[['1','1A','input',0,-60],['2','1B','input',0,-40],['3','1Y','output',0,-20],['4','2A','input',0,0],['5','2B','input',0,20],['6','2Y','output',0,40],['7','GND','ground',0,60],['8','3Y','output',40,60],['9','3A','input',40,40],['10','3B','input',40,20],['11','4Y','output',40,0],['12','4A','input',40,-20],['13','4B','input',40,-40],['14','VCC','power',40,-60]]},
  switch_spst:    {graphic:'switch',    bbox:{x0:-10,y0:-20,x1:50,y1:20}, pins:[['1','A','passive',0,0],['2','B','passive',40,0]]},
  motor:          {graphic:'motor',     bbox:{x0:-10,y0:-24,x1:50,y1:24}, pins:[['1','A','passive',0,0],['2','B','passive',40,0]]},
  ground:         {graphic:'ground',    bbox:{x0:-16,y0:-24,x1:16,y1:4},  pins:[['1','REF','ground',0,0]]},
  probe:          {graphic:'probe',     bbox:{x0:-12,y0:-12,x1:12,y1:12}, pins:[['1','MEAS','test',0,0]]},
  generic2:       {graphic:'box',       bbox:{x0:-10,y0:-14,x1:50,y1:14}, pins:[['1','A','passive',0,0],['2','B','passive',40,0]]},
};
const catalogType = t => componentCatalog.find(c => c.type === t) || null;
/** kernel symbol id for an editor part (v3 parts carry it; v2 and hand-made ones fall back to the catalogue) */
export function symbolIdFor(p){
  return p.symbol || catalogType(p.type)?.symbol ||
         ({R:'resistor',C:'capacitor',L:'inductor',X:'potentiometer',V:'voltage_source',
           I:'current_source',BAT:'battery',D:'diode',LED:'led',Q:'npn',M:'nfet',
           OP:'lm741',U:'nand2_74',GATE:'nand2',SW:'switch_spst',MOTOR:'motor',
           GND:'ground',PROBE:'probe',JUNC:'probe'})[p.type] || 'generic2';
}
export function symbolOf(p){ return SYMBOLS[symbolIdFor(p)] || SYMBOLS.generic2; }
export const MARKER_TYPES = ['GND','PROBE','JUNC'];
const isMarker = p => MARKER_TYPES.includes(p.type);
/** symbols the kernel cannot simulate yet -- draw, net and export, but block the solver
 *  with this message on both sides of the wall (kubara VISUAL_ONLY_SYMBOLS mirrors this) */
export const VISUAL_ONLY = new Set(['opamp_5','opamp_3','comparator','lm741','ne555','nand2','buf',
  'nand2_74','motor','network_r4','generic2']);
/** the element kinds Kubara's netlist emitter can actually write from the browser,
 *  and the pin ORDER each line uses (SPICE node order, like SYMBOL_TO_ELEMENT in the kernel) */
const EMIT = {
  R:  {symbol:'resistor',    kind:'R', pins:['A','B']},
  C:  {symbol:'capacitor',   kind:'R', pins:['A','B']},
  L:  {symbol:'inductor',    kind:'R', pins:['A','B']},
  V:  {symbol:'voltage_source',kind:'V',pins:['PLUS','MINUS']},
  I:  {symbol:'current_source',kind:'I',pins:['PLUS','MINUS']},
  D:  {symbol:'diode',       kind:'D', pins:['ANODE','CATHODE']},
  LED:{symbol:'led',         kind:'D', pins:['ANODE','CATHODE']},
  BAT:{symbol:'battery',     kind:'V', pins:['PLUS','MINUS']},
  Q:  {symbol:'npn',         kind:'Q', pins:['COLLECTOR','BASE','EMITTER']},
  M:  {symbol:'nfet',        kind:'M', pins:['DRAIN','GATE','SOURCE','BODY']},
};

/* ------------------------------------------------------------------ geometry */
/** Every electrical pin of a placed part, in canvas coordinates.  The rotation is the
 *  kernel rotation: quarter turns about the part origin, (dx,dy) -> (-dy,dx). */
export function pinsOf(p){
  const s = symbolOf(p);
  const turns = ((Math.floor((Number(p.rotation) || 0) / 90) % 4) + 4) % 4;
  return s.pins.map(([n, name, role, x, y]) => {
    let dx = x, dy = y;
    for (let i = 0; i < turns; i++){ const t = dx; dx = -dy; dy = t; }
    return { n, name, role, x: (p.x || 0) + dx, y: (p.y || 0) + dy };
  });
}
/** the old browser contract, now answered by the pin table (index 0/1 = first two pins) */
export function terminalsOf(p){ return pinsOf(p).map(q => [q.x, q.y]); }

/* ------------------------------------------------------------ endpoint names */
export function duplicatePartIds(parts){
  const seen = new Map();
  for (const p of parts){ const key = String(p.id); if (!seen.has(key)) seen.set(key, []); seen.get(key).push(p.ref || `#${key}`); }
  return [...seen].filter(([, refs]) => refs.length > 1).map(([id, refs]) => ({ id, refs }));
}
/** '' when `ref` names exactly one pin (by NAME or datasheet NUMBER) of exactly one component. */
export function endpointError(parts, ref){
  const m = /^([^:]+):(.+)$/.exec(String(ref ?? ''));
  if (!ref || ref === 'undefined' || ref === 'null') return `'${ref}' is not a pin reference`;
  if (!m) return `'${ref}' is not a pin reference (expected <component id>:<pin>)`;
  const hits = parts.filter(p => String(p.id) === m[1]);
  if (!hits.length) return `no component with id ${m[1]} is on the sheet`;
  if (hits.length > 1) return `id ${m[1]} belongs to ${hits.length} components (${hits.map(h => h.ref || h.id).join(', ')})`;
  const pin = m[2];
  const sym = symbolOf(hits[0]);
  const found = sym.pins.find(q => q[1] === pin || q[0] === pin);
  if (!found){
    const names = sym.pins.map(q => `${q[0]}:${q[1]}`).join(', ');
    const hint = (pin === '0' || pin === '1')
      ? ' -- this editor file predates the pin model; open and re-save it to migrate' : '';
    return `component ${m[1]} (${hits[0].ref || hits[0].id}, ${symbolIdFor(hits[0])}) has pins ${names}; '${pin}' is not one of them${hint}`;
  }
  return '';
}
/** Identity + endpoint faults that make the nets meaningless: refuse before netlisting. */
export function connectivityDefects(parts, wires){
  const out = [], ambiguous = new Set(duplicatePartIds(parts).map(d => d.id));
  for (const d of duplicatePartIds(parts)) out.push({ kind: 'duplicate-part-id', id: d.id, where: `id ${d.id}`,
    message: `component id ${d.id} is used by ${d.refs.length} parts (${d.refs.join(', ')}): pins are named '${d.id}:<pin>', so both parts share one set of nets`,
    fix: 'give every component its own id' });
  const seen = new Set();
  for (const w of wires || []) for (const end of [w.a, w.b]){
    const why = endpointError(parts, end);
    if (!why || seen.has(String(end)) || ambiguous.has(String(end).split(':')[0])) continue;
    seen.add(String(end));
    out.push({ kind: 'unknown-wire-endpoint', ref: end, wire: w.id, where: `wire ${w.id ?? ''}`,
      message: `wire ${w.id ?? ''} ends at '${end}': ${why}. The wire creates a net no component belongs to, and the pin you meant stays disconnected`,
      fix: 're-draw the wire onto a pin that exists; a typo must not be guessed' });
  }
  return out;
}

/** ``part:3`` -> ``part:BASE`` when 3 is that pin's datasheet NUMBER (kernel canonical_ref:
 *  references resolve by name or number, but nets are keyed by the name -- without this a
 *  wire drawn to a number would ghost onto its own net and leave the real pin unconnected). */
export function canonicalRef(parts, ref){
  const m = /^([^:]+):(.+)$/.exec(String(ref ?? ''));
  if (!m) return String(ref ?? '');
  const hits = parts.filter(p => String(p.id) === m[1]);
  if (hits.length !== 1) return String(ref);
  const pins = pinsOf(hits[0]);
  if (pins.some(q => q.name === m[2])) return String(ref);
  const byNum = pins.find(q => q.n === m[2]);
  return byNum ? `${hits[0].id}:${byNum.name}` : String(ref); }
/* ------------------------------------------------------------- the net rules
 * One implementation of the drawing's electrical meaning, shared by the net count,
 * the PCB pads, the netlist text and the local solver -- and matching the kernel:
 * wires join pins; coincident pins of DIFFERENT parts join; pins of ONE part never
 * join each other; a GND REF pins the whole group to the reference node.          */
export function netGroups(parts, wires){
  const parent = new Map();
  const find = x => { if (!parent.has(x)) parent.set(x, x); if (parent.get(x) !== x) parent.set(x, find(parent.get(x))); return parent.get(x); };
  const join = (a, b) => { parent.set(find(a), find(b)); };
  const ref = (p, pin) => `${p.id}:${pin.name}`;
  const all = [];
  for (const p of parts) for (const q of pinsOf(p)){ if (isMarker(p) && q.name !== (p.type === 'GND' ? 'REF' : 'MEAS')) continue; all.push({ part: p, pin: q }); }
  for (const e of all) find(ref(e.part, e.pin));
  for (const w of wires || []) if (String(w.a).includes(':')) join(canonicalRef(parts, w.a), canonicalRef(parts, w.b));
  const byCoord = new Map();
  for (const e of all){
    const key = `${e.pin.x},${e.pin.y}`;
    const list = byCoord.get(key) || [];
    list.push(e); byCoord.set(key, list);
  }
  for (const list of byCoord.values()){
    for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length; j++){
      if (String(list[i].part.id) !== String(list[j].part.id))
        join(ref(list[i].part, list[i].pin), ref(list[j].part, list[j].pin));
    }
  }
  for (const p of parts) if (p.type === 'GND') parent.set(find(`${p.id}:REF`), GROUND);
  const groups = new Map();
  for (const key of [...parent.keys()]) {
    const root = find(key);
    if (!groups.has(root)) groups.set(root, []);
    groups.get(root).push(key);
  }
  const names = new Map();
  const roots = [...groups.keys()].filter(r => r !== GROUND)
    .sort((a, b) => groups.get(a).sort()[0].localeCompare(groups.get(b).sort()[0]));
  roots.forEach((r, i) => names.set(r, `N${String(i + 1).padStart(2, '0')}`));
  return { find, nameOf: k => (find(k) === GROUND ? '0' : (names.get(find(k)) || '')), groups, roots: [GROUND, ...roots] };
}
/** Union-find root for the reference node; not a legal 'id:pin', so no drawn endpoint can become ground by accident. */
export const GROUND = '__kubara_reference__';
/** Pin groups where more than one PART meets by coincidence -- the contact joins to draw as dots and warn about. */
export function coincidentGroups(parts, wires){
  const touch = new Set();
  for (const w of wires || []){ touch.add(canonicalRef(parts, w.a)); touch.add(canonicalRef(parts, w.b)); }
  const byCoord = new Map();
  for (const p of parts) for (const q of pinsOf(p)){
    if (isMarker(p) && q.name !== (p.type === 'GND' ? 'REF' : 'MEAS')) continue;
    const key = `${q.x},${q.y}`;
    const list = byCoord.get(key) || [];
    list.push({ id: String(p.id), ref: p.ref || `#${p.id}`, pin: q.name, role: q.role });
    byCoord.set(key, list);
  }
  const out = [];
  for (const [key, list] of byCoord){
    const uniq = [...new Map(list.map(e => [`${e.id}:${e.pin}`, e])).values()];
    const ids = new Set(uniq.map(e => e.id));
    if (ids.size < 2) continue;                       // same-part coincidence is a symbol flaw, not a join
    const contact = uniq.some(e => !touch.has(`${e.id}:${e.pin}`));
    out.push({ at: key.split(',').map(Number), pins: uniq, joins: !contact ? 'explicit' : 'contact' });
  }
  return out;
}
/** Parts held to the circuit purely by coincidence.  Same sentence as the kernel's DRC-08:
 *  the contact is real in BOTH views now -- stage 3 ended the editor/engine disagreement. */
export function overlapConflicts(parts, wires){
  const touch = new Set();
  for (const w of wires || []){ touch.add(canonicalRef(parts, w.a)); touch.add(canonicalRef(parts, w.b)); }
  const nets = netGroups(parts, wires);
  const out = [];
  for (const p of parts){
    if (isMarker(p)) continue;
    const mine = pinsOf(p).map(q => `${p.id}:${q.name}`);
    if (mine.some(m => touch.has(m))) continue;       // at least one pin was drawn to: intentional
    const hits = [];
    for (const g of coincidentGroups(parts, wires)){
      const here = g.pins.filter(e => String(e.id) === String(p.id));
      const others = g.pins.filter(e => String(e.id) !== String(p.id));
      if (!here.length || !others.length) continue;
      for (const e of here)
        hits.push({ pin: `${p.id}:${e.pin}`, at: g.at, with: others.map(o => `${o.id}:${o.pin}`),
                    onGround: others.some(o => String(o.id) === String(parts.find(q => q.type === 'GND')?.id)) });
    }
    if (!hits.length) continue;
    const onGround = hits.some(h => h.onGround);
    const netsHere = [...new Set(hits.map(h => `${nets.nameOf(h.pin)} at (${h.at.join(', ')})`))].sort();
    out.push({ id: p.id, ref: p.ref || `#${p.id}`, pins: hits.map(h => h.pin), joins: hits, onGround,
      message: `${p.ref || `#${p.id}`} was placed on top of existing pins and has no wire of its own: `
        + `it joins ${netsHere.join(', ')} by contact alone`
        + '. Contact is a connection here and in the compile engine (stage 3 unified it) -- '
        + 'move the part off the existing pins, or draw the wires you meant so the connection is visible'
        + (onGround ? ' -- one of those pins is the reference node, so the part is tied to 0 V' : '') });
  }
  return out;
}

/* ----------------------------------------------------------------- netlist */
export const unit = s => { const SCALE = { p:1e-12, n:1e-9, u:1e-6, 'µ':1e-6, m:1e-3, k:1e3, K:1e3, M:1e6, G:1e9 };
  const raw = String(s ?? '').trim().replace(/^DC\s+/i,'').replace(/^AC\s+/i,'');
  if (/^(PULSE|SIN|EXP|PWL)\b/i.test(raw)) throw Error(`Not a scalar value: ${raw.slice(0,14)}…`);
  const body = raw.replace(/(?:ohm|Ω|V|A|F|H|Hz|W)$/i,'').trim();
  let mm = body.match(/^([+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?)\s*([pnumkMGKµ])?$/i);
  if (mm) { const suf = mm[2]; const sc = (suf === undefined || suf === '') ? 1 : (SCALE[suf] ?? SCALE[suf.toLowerCase()] ?? 1);
            return Number(mm[1]) * sc; }
  mm = body.match(/^([+-]?\d+)([pnumkKMµ])(\d+)$/);
  if (mm) { const ch = mm[2]; const sc = SCALE[ch] ?? SCALE[ch.toLowerCase()] ?? 1;
            return Number(`${mm[1]}.${mm[3]}`) * sc; }
  throw Error(`Invalid engineering value: ${s}`); };

export function makeNetlist(parts, wires){
  const defects = connectivityDefects(parts, wires);
  const lines = ['* Kubara Circuits generated SPICE netlist',
                 '* Pin order per device follows kubara/core/symbols.py (74HC00/LM741/NE555 numbers verified against datasheets)',
                 '* Verify device pin order and model availability before production use'];
  if (defects.length){
    lines.push(`* REFUSED: ${defects.length} unresolved connection(s) in this schematic:`);
    for (const d of defects) lines.push(`*   - ${d.message}`);
    lines.push('*   fix: ' + defects[0].fix, '* no device lines were emitted', '.end');
    return lines.join('\n');
  }
  for (const c of overlapConflicts(parts, wires)) lines.push(`* WARNING: ${c.message}`);
  const nets = netGroups(parts, wires);
  for (const p of parts){
    if (isMarker(p)) continue;
    const emit = EMIT[p.type];
    const sid = symbolIdFor(p);
    if (!emit){
      if (VISUAL_ONLY.has(sid))
        lines.push(`* VISUAL ONLY: ${p.ref || '#' + p.id} (${sid}) has ${pinsOf(p).length} pins and no simulation model -- remove it or accept layout-only use`);
      else if (p.type === 'X')
        lines.push(`* BLOCKED: ${p.ref || '#' + p.id}: a potentiometer is three resistive terminals, not a netlist construct -- wire it as two resistors`);
      else if (p.type === 'SW')
        lines.push(`* BLOCKED: ${p.ref || '#' + p.id}: the switch symbol has 2 pins; the switch element needs a control pair -- simulation blocked`);
      else
        lines.push(`* BLOCKED: ${p.ref || '#' + p.id}: unknown component type '${p.type}' -- no model invented for it`);
      continue;
    }
    const nodes = emit.pins.map(name => nets.nameOf(`${p.id}:${name}`));
    if (nodes.some(n => !n)){                      // a pin with no net must never default to 0
      lines.push(`* BLOCKED: ${p.ref || '#' + p.id}: pin(s) with no net -- refusing to place them on the reference node`);
      continue;
    }
    const r = p.ref || (emit.kind === 'V' ? 'V' : emit.kind) + p.id;
    const v = p.value || '1';
    if (emit.kind === 'R') lines.push(`${r} ${nodes.join(' ')} ${unit(v)}`);
    else if (emit.kind === 'V') lines.push(`${r} ${nodes.join(' ')} ${/^(PULSE|SIN|EXP|PWL|DC|AC)\b/i.test(String(v).trim()) ? v : 'DC ' + unit(v)}`);
    else if (emit.kind === 'I') lines.push(`${r} ${nodes.join(' ')} ${/^(PULSE|SIN|EXP|PWL|DC|AC)\b/i.test(String(v).trim()) ? v : 'DC ' + unit(v)}`);
    else if (emit.kind === 'D') lines.push(`${r} ${nodes.join(' ')} ${v === 'LED-GREEN' ? 'DLED' : v}`);
    else if (emit.kind === 'Q') lines.push(`${r} ${nodes.join(' ')} ${v}`);      // C B E -- no more `a b b` fictions
    else if (emit.kind === 'M') lines.push(`${r} ${nodes.join(' ')} ${v}`);      // D G S BULK
  }
  lines.push('.end');
  return lines.join('\n');
}

export function validateCircuit(parts, wires){
  const errors = [];
  for (const d of connectivityDefects(parts, wires)) errors.push(`${d.message}. ${d.fix}.`);
  for (const o of overlapConflicts(parts, wires)) errors.push(`${o.message}.`);
  if (!parts.some(p => p.type === 'GND')) errors.push('Add a ground reference before simulation.');
  if (!parts.some(p => EMIT[p.type])) errors.push('Place at least one supported electrical device.');
  for (const p of parts){
    if (EMIT[p.type]){
      if (['R', 'C', 'L'].includes(p.type)){ try { if (!(unit(p.value) > 0)) errors.push(`${p.ref}: value must be positive.`); } catch (e){ errors.push(`${p.ref}: ${e.message}`); } }
      continue;
    }
    if (isMarker(p)) continue;
    const sid = symbolIdFor(p);
    if (VISUAL_ONLY.has(sid))
      errors.push(`${p.ref || '#' + p.id} (${symbolOf(p).pins.length}-pin symbol '${sid}') is visual only -- no simulation model exists, so simulation is blocked rather than approximated. Remove it, or keep it for layout and netlists.`);
    else if (p.type === 'X')
      errors.push(`${p.ref || '#' + p.id}: potentiometer (taper) elements are not yet mapped to a netlist construct -- wire it as two resistors or a coupling block.`);
    else if (p.type === 'SW')
      errors.push(`${p.ref || '#' + p.id}: the switch drawing has 2 pins but the switch element needs a control pair; simulation is blocked.`);
    else errors.push(`${p.ref || '#' + p.id}: unknown component type '${p.type}' -- refusing to guess a model for it.`);
  }
  if (!wires.length) errors.push('Connect component pins with the Wire tool.');
  return errors;
}

/* ------------------------------------------------------- local DC fallback */
export function runLocalDC(parts, wires){
  const bad = connectivityDefects(parts, wires);
  if (bad.length) throw Error(`Cannot solve: ${bad.length} unresolved connection(s): ${bad[0].message}`);
  const blocked = parts.filter(p => !isMarker(p) && !EMIT[p.type]);
  if (blocked.length)
    throw Error(`Local DC blocked: ${blocked.map(p => p.ref || '#' + p.id).join(', ')} `
      + (VISUAL_ONLY.has(symbolIdFor(blocked[0])) ? 'is/are visual only -- no model exists.' : 'is/are not simulatable here.'));
  const nets = netGroups(parts, wires);
  const index = new Map();
  const node = k => { const n = nets.nameOf(k); if (n === '0') return 0; if (!index.has(n)) index.set(n, index.size + 1); return index.get(n); };
  for (const p of parts) if (EMIT[p.type]) for (const q of pinsOf(p)) node(`${p.id}:${q.name}`);
  const rparts = parts.filter(p => p.type === 'R');
  const sources = parts.filter(p => ['V', 'BAT'].includes(p.type));
  if (!sources.length) throw Error('Local DC solver needs an independent voltage source.');
  const n = index.size, m = sources.length, size = n + m;
  if (!n) throw Error('No electrical nodes found.');
  const A = Array.from({ length: size }, () => Array(size).fill(0)), b = Array(size).fill(0);
  const stamp = (p, q, g) => { if (p) A[p - 1][p - 1] += g; if (q) A[q - 1][q - 1] += g; if (p && q){ A[p - 1][q - 1] -= g; A[q - 1][p - 1] -= g; } };
  for (const p of rparts){
    const a = node(`${p.id}:A`), c = node(`${p.id}:B`), r = unit(p.value);
    if (!(r > 0)) throw Error('Resistance must be positive');
    stamp(a, c, 1 / r);
  }
  sources.forEach((p, i) => {
    const a = node(`${p.id}:PLUS`), c = node(`${p.id}:MINUS`), k = n + i;
    if (a){ A[a - 1][k] = 1; A[k][a - 1] = 1; }
    if (c){ A[c - 1][k] = -1; A[k][c - 1] = -1; }
    b[k] = unit(p.value);
  });
  for (let i = 0; i < n; i++) A[i][i] += 1e-12;
  for (let c = 0; c < size; c++){
    let pivot = c;
    for (let r = c + 1; r < size; r++) if (Math.abs(A[r][c]) > Math.abs(A[pivot][c])) pivot = r;
    if (Math.abs(A[pivot][c]) < 1e-15) throw Error('Singular circuit. Check floating nodes and source conflicts.');
    [A[c], A[pivot]] = [A[pivot], A[c]]; [b[c], b[pivot]] = [b[pivot], b[c]];
    for (let r = c + 1; r < size; r++){ const f = A[r][c] / A[c][c]; for (let k = c; k < size; k++) A[r][k] -= f * A[c][k]; b[r] -= f * b[c]; }
  }
  for (let r = size - 1; r >= 0; r--){ for (let k = r + 1; k < size; k++) b[r] -= A[r][k] * b[k]; b[r] /= A[r][r]; }
  const volts = {};
  for (const [nm, idx] of index.entries()) volts[nm] = b[idx - 1] || 0;
  volts['0'] = 0;
  const vals = parts.filter(p => p.type === 'PROBE').map((p, i) => ({ name: `Probe ${i + 1}`, value: b[node(`${p.id}:MEAS`) - 1] || 0 }));
  return { engine: 'Kubara local DC solver', samples: 1, node_voltages: volts,
    series: vals.length ? [{ name: 'Operating point', values: vals.map(x => x.value) }] : [{ name: 'Node voltages', values: b.slice(0, n) }],
    log: [...vals.map(x => `${x.name}: ${x.value.toFixed(6)} V`),
          ...[...index.entries()].map(([k, v]) => `${k}: ${b[v - 1]?.toFixed(6)} V`)].join('\n') };
}

/* =========================================================== stage 4: colour + artwork
 * Task 2 needs three answers the renderer cannot invent: (1) which FAMILY a part is, which drives
 * the token colour; (2) the resistor's COLOUR BANDS computed from its declared value and tolerance
 * (a real part number, never a decorative stripe); (3) a WIRE ROLE -- power, ground or signal -- so
 * conductors can be coloured by electrical meaning and recoloured by the user.  All three are pure
 * and exported, so tests can check them without a browser, and the Python side proves AA contrast. */

/** family -> the CSS custom property that colours its parts.  Mirrors kubara-ui.css tokens. */
export const FAMILY_TOKEN = {
  Passive: 'var(--fam-passive)', Sources: 'var(--fam-source)', Semiconductors: 'var(--fam-semi)',
  'Analog ICs': 'var(--fam-analog)', 'Digital ICs': 'var(--fam-digital)',
  Electromechanical: 'var(--fam-electro)', Connectors: 'var(--fam-line)', Instruments: 'var(--fam-instrument)',
};
export function familyOf(p){
  const def = catalogType(p.type);
  return def?.category || 'Passive';
}
export function familyToken(p){ return FAMILY_TOKEN[familyOf(p)] || 'var(--fam-line)'; }

/* ---- resistor value -> colour bands ------------------------------------------------
 * IEC 60062 digit/multiplier/tolerance colours, computed from the value string.  A 1 kΩ 5 % part
 * is brown-black-red-gold: digits 1,0 -> brown/black; two more zeros (x100) -> red; 5 % -> gold.
 * Returns null when the value is not a plain resistance, so the renderer draws a clean body
 * rather than inventing a code for a value it cannot read. */
const BAND = ['black','brown','red','orange','yellow','green','blue','violet','grey','white'];
const TOL_BAND = { '1':'brown', '2':'red', '5':'gold', '10':'silver', '':'gold' };
/* resistor-specific number parse: accepts plain values (220), the shared unit() grammar (68k,
 * 100n) AND the decimal-marker notation engineers actually type on a resistor (4k7 = 4.7e3,
 * 2M2, 1R5).  Returns null rather than inventing a code for a value it cannot read. */
const RESO_SCALE = { p:[1e-12], n:[1e-9], u:[1e-6], 'µ':[1e-6], m:[1e-3], k:[1e3], K:[1e3], M:[1e6], r:[1], R:[1] };
export function parseResistance(text){
  const s = String(text || '').trim().replace(/(?:ohm|Ω)$/i,'').replace(/(\d)[rR]$/, '$1');   // trailing R = ohms unit
  if (!s) return null;
  if (/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)) return Number(s);
  const m = /^(\d*)([pnumkKMµrR])(\d*)$/.exec(s);                                             // a-marker: 4k7, 1R5
  if (m && (m[1] || m[3])){
    const sc = (RESO_SCALE[m[2]] || RESO_SCALE[m[2].toLowerCase()] || [1])[0];
    return m[1] && m[3] ? Number(`${m[1]}.${m[3]}`) * sc
         : m[1] ? Number(m[1]) * sc
         : Number('0.' + m[3]) * sc;
  }
  try { return unit(s); } catch (e) { return null; }
}
export function colourBands(value, tolPct = '5'){
  const ohms = parseResistance(value);
  if (ohms === null || !(ohms > 0) || !isFinite(ohms)) return null;
  // express as d.ddd e N with two significant digits where possible (E-series-friendly)
  const exp = Math.floor(Math.log10(ohms) + 1e-9);            // ohms = 10^exp * m, 1<=m<10
  let d1 = Math.round(ohms / Math.pow(10, exp - 1));          // first two digits as a number 10..99
  let mult = exp - 1;
  if (d1 >= 100){ d1 = Math.round(d1 / 10); mult += 1; }
  if (d1 < 10){ d1 = d1 * 10; mult -= 1; }
  if (mult < 0) return null;                                   // sub-ohm is not a 4-band code
  const n1 = Math.floor(d1 / 10), n2 = d1 % 10;
  const tol = String(tolPct ?? '5');
  const tband = TOL_BAND[tol] === '' ? (tol === '2' ? 'red' : tol === '1' ? 'brown' : 'gold')
            : TOL_BAND[tol];
  const bands = [BAND[n1], BAND[n2], BAND[mult]];
  if (tband) bands.push(tband);
  return { bands, digits: `${d1}e${mult}`, tolerance: tol };
}

/* ---- role of a conductor -------------------------------------------------------------------
 * A net is 'ground' if it reaches a GND REF, 'power' if it reaches a voltage-source/battery terminal
 * that is not ground, else 'signal'.  This is derived from connectivity, not guessed from coordinates,
 * so moving a part cannot silently change a wire's colour. */
/** Classify every net: 'ground' | 'power' | 'signal'.  A net is ground if it answers to node 0
 *  (a GND REF reaches it); power if any pin ON the net carries the 'power' ROLE (a source PLUS, an
 *  IC VCC, an op-amp V+); otherwise signal.  Derived from connectivity -- moving a part sideways
 *  cannot repaint a wire that was not electrically touched. */
export function netRoles(parts, wires){
  const nets = netGroups(parts, wires);
  const roles = {};
  for (const [root] of nets.groups){
    const name = nets.nameOf(root);
    roles[name] = name === '0' ? 'ground' : 'signal';
  }
  for (const p of parts){
    if (MARKER_TYPES.includes(p.type)) continue;
    for (const q of pinsOf(p)){
      const nm = nets.nameOf(`${p.id}:${q.name}`);
      if (nm === '0') roles[nm] = 'ground';
      else if (q.role === 'power' && roles[nm] !== 'ground') roles[nm] = 'power';
    }
  }
  return { roles, nets };
}
/** colour for a wire given the endpoint net role; a user-set w.wireRole overrides everything. */
export function wireClass(role, index = 0){
  if (role === 'ground') return 'wire wire-ground';
  if (role === 'power')  return 'wire wire-power';
  return `wire wire-sig wire-sig-${(index % 6) + 1}`;
}

/* ---- LED lighting: only when a simulation PROVED forward current ---------------------------
 * The renderer never invents a glow.  runSim stores state.simulation with node_voltages; a diode
 * lights only if the solved anode node is above the cathode node by the model's forward drop.  No
 * simulation, or a reverse one, and the LED stays dark -- exactly the honesty rule the brief asks. */
export function ledForward(simulation, anet, knet, drop = 1.8){
  const nv = simulation && (simulation.node_voltages || simulation.data?.node_voltages);
  if (!nv) return false;
  const a = nv[anet], k = nv[knet];
  return typeof a === 'number' && typeof k === 'number' && (a - k) >= drop;
}

/* ------------------------------------------------------------ old-file compatibility (v0 -> v3)
 * v2 editor documents stored pins as "id:0" (left lead) and "id:1" (right lead).  Those
 * indices are rewritten to the datasheet pin NAMES the two old leads physically touched
 * (kubara/core/symbols.py LEGACY_TERMINAL_MEANING is the same table).  Anything the old
 * canvas could not express (the other 12 pins of the NAND, the op-amp supplies, the BJT
 * emitter) is REPORTED, per part and by name -- never quietly absorbed into "fixed".     */
export const LEGACY_TERMINAL_MEANING = {
  resistor: ['A', 'B'], capacitor: ['A', 'B'], inductor: ['A', 'B'],
  potentiometer: ['A', 'W'], voltage_source: ['PLUS', 'MINUS'], current_source: ['PLUS', 'MINUS'],
  battery: ['PLUS', 'MINUS'], diode: ['ANODE', 'CATHODE'], led: ['ANODE', 'CATHODE'],
  zener: ['ANODE', 'CATHODE'], npn: ['COLLECTOR', 'BASE'], pnp: ['COLLECTOR', 'BASE'],
  nfet: ['DRAIN', 'GATE'], pfet: ['DRAIN', 'GATE'], opamp_5: ['NON_INVERTING', 'OUTPUT'],
  lm741: ['IN+', 'OUT'], nand2_74: ['1A', '1B'], ne555: null, switch_spst: ['A', 'B'],
  motor: ['A', 'B'], generic2: ['A', 'B'], nand2: ['A', 'Y'], buf: ['A', 'Y'],
  ground: ['REF'], probe: ['MEAS'],
};
/** Migrate a pre-v3 editor document IN PLACE semantics: returns a NEW document plus notes. */
export function migrateLegacyDoc(d){
  const notes = [];
  const version = Number(d.version) || 0;
  if (version >= 3) return { doc: d, notes };
  const parts = (d.parts || []).map(p => ({ ...p, symbol: symbolIdFor(p) }));
  const byId = new Map(parts.map(p => [String(p.id), p]));
  const mapEnd = ref => {
    const m = /^([^:]+):([01])$/.exec(String(ref ?? ''));
    if (!m) return String(ref ?? ref);
    const p = byId.get(m[1]);
    if (!p) return String(ref);
    const meaning = LEGACY_TERMINAL_MEANING[symbolIdFor(p)];
    if (!meaning){
      notes.push(`wire on '${ref}': the '${symbolIdFor(p)}' symbol has no fixed old-terminal pair -- `
        + 'this connection COULD NOT BE MAPPED, re-draw it');
      return `${p.id}:${p.type === 'U' ? '1A' : (pinsOf(p)[0]?.name || 'A')}`;
    }
    const name = meaning[Number(m[2])];
    if (!name){
      notes.push(`wire on '${ref}': ${symbolIdFor(p)} exposes ${pinsOf(p).length} pins, and old `
        + `terminal ${m[2]} reached none that match -- re-draw it`);
      return ref;
    }
    return `${p.id}:${name}`;
  };
  const wires = (d.wires || []).map(w => ({ ...w, a: mapEnd(w.a), b: mapEnd(w.b) }));
  for (const p of parts){
    const full = pinsOf(p).map(q => q.name);
    if (full.length > 2)
      notes.push(`${p.ref || '#' + p.id} (${symbolIdFor(p)}) now shows all ${full.length} pins `
        + `(${full.join(', ')}); the old canvas had two terminals -- please verify the rest`);
  }
  return { doc: { ...d, version: PROJECT_VERSION, format: 'kubara-circuits', parts, wires }, notes };
}
export const PROJECT_VERSION = 4;

/* =========================================================== stage 5: lab instruments
 * Everything here is arithmetic over numbers the solver produced. If a vector is missing,
 * short, or non-finite, the helpers return null and the UI prints NO DATA -- an instrument
 * may never invent a reading, a waveform, or a frequency. */

/** Normalise any result shape (Kubara engine object-map, ngspice rows, local solver) to
 *  {time:[...], series:{name:[...]}, nodes:{name:V}, elements:[{name,v,i,p}]} or null. */
export function simShape(sim){
  if(!sim) return null;
  const d=sim.data||sim; const out={time:[],series:{},nodes:{},elements:[]};
  const t=d.time||(sim.time||[]);
  if(Array.isArray(t)&&t.length>1) out.time=t.map(Number);
  const s=d.series||sim.series;
  if(s&&!Array.isArray(s)&&typeof s==='object') out.series=Object.fromEntries(Object.entries(s)
      .map(([k,v])=>[String(k).toUpperCase(),Array.isArray(v)?v:[]]));
  else if(Array.isArray(s)) for(const row of s) if(row&&Array.isArray(row.values))
      out.series[String(row.name||'trace').toUpperCase()]=row.values;
  out.nodes=d.node_voltages||sim.node_voltages||{};
  out.elements=d.elements||sim.elements||[]; return out;
}
/** Pick the voltage series for a net: 'V(out)', 'out', case-insensitive. Null when absent. */
export function waveFor(shape,net){
  if(!shape||!net) return null;
  const keys=['V('+net+')',net,String(net).toUpperCase()].map(k=>k.toUpperCase());
  for(const k of keys) if(shape.series[k]&&shape.series[k].length>1) return shape.series[k];
  return null;
}
/** Measurements over one solved vector: min/max/pp/mean/rms + edge-derived frequency/period/rise.
 *  Returns null per-measure (not 0) wherever the data cannot support a claim. */
export function analyseWaveform(time,values){
  if(!time||!values||time.length<3||values.length!==time.length) return null;
  const v=values.filter(Number.isFinite); if(v.length!==values.length||v.length<3) return null;
  const vmin=Math.min(...v),vmax=Math.max(...v),span=vmax-vmin;
  const mean=v.reduce((a,b)=>a+b,0)/v.length;
  const vrms=Math.sqrt(v.reduce((a,b)=>a+b*b,0)/v.length);
  const out={vmin,vmax,vpp:span,vmean:mean,vrms,period:null,freq:null,rise:null,edges:[]};
  if(span>1e-9){                                   // hysteresis edge detection only for cyclical data
    const lo=vmin+span*0.2,hi=vmin+span*0.8;let armed=true;const up=[];
    const t0=time[0],t1=time[time.length-1],step=(t1-t0)/(time.length-1);
    for(let i=1;i<v.length;i++){
      if(step<=0||!Number.isFinite(step))break;
      if(armed&&v[i]>=hi){armed=false;up.push(time[i]);}
      else if(!armed&&v[i]<=lo)armed=true;
    } out.edges=up.length;
    if(up.length>1){const p=up[1]-up[0]; if(p>0){out.period=p;out.freq=1/p;}}
  }
  return out;
}
/** Rise time 10..90 % around the first rising edge -- null when the edge data is too coarse. */
export function riseTime(time,values,meas){
  if(!meas||meas.vpp==null||meas.vpp<1e-9)return null;
  const lo=meas.vmin+0.1*meas.vpp,hi=meas.vmin+0.9*meas.vpp;let t10=null,t90=null;
  for(let i=1;i<values.length;i++){
    if(t10===null&&values[i]>=lo&&values[i-1]<lo)t10=time[i];
    if(t10!==null&&values[i]>=hi&&values[i-1]<hi){t90=time[i];break;}
  }
  return t10!==null&&t90!==null&&t90>t10?t90-t10:null;
}
/** Digital classification of a solved vector: 1 above threshold, 0 below half-threshold, else X.
 *  (X = indeterminate level, shown as such -- never coerced.) Counted transitions included. */
export function classifyLevels(values,threshold=2.5){
  if(!values||!values.length) return null;
  const rows=values.map(v=>!Number.isFinite(v)?'X':v>=threshold?'1':v<=threshold/2?'0':'X');
  let edges=0; for(let i=1;i<rows.length;i++) if(rows[i]!==rows[i-1]&&rows[i]!=='X'&&rows[i-1]!=='X') edges++;
  return {rows,edges};
}
/** DMM readings from op data: DC volts to ground, DC current through a device, resistance=|v|/|i|. */
export function dmmRead(shape,mode,target){
  if(!shape||!target) return null;
  if(mode==='vdc'){const v=shape.nodes[target];return v===undefined?null:{value:v,unit:'V DC'};}
  const el=(shape.elements||[]).find(e=>e.name&&e.name.toUpperCase()===String(target).toUpperCase());
  if(!el) return null;
  if(mode==='adc'){const f=(Number.isFinite(el.i)?Math.abs(el.i):null);return f===null?null:{value:f,unit:'A DC'};}
  if(mode==='res'){ if(!Number.isFinite(el.i)||Math.abs(el.i)<1e-12) return {value:null,unit:'Ω',overflow:true};
    return {value:Math.abs(el.v/el.i),unit:'Ω'}; }
  return null;
}

/* =========================================================== stage 6: Circuit Craft
 * Real boards, real internal connections. The breadboard is modelled the way the plastic
 * sandwich actually works: under every 5-hole column strip (a-e, then f-j) lives ONE spring;
 * the two halves are separate conductors -- that is WHY an IC must straddle the centre gap;
 * and each power rail is a long strip of its own. Stripboard rows are unbroken copper until
 * the tool cuts them. Perfboard holes are islands: only wire joins them.
 * Hole ids: breadboard '<row><col>' rows a..j (top half a-e, bottom f-j, columns 1..63) and
 * rails 'TP<n>','TA<n>','BP<n>','BA<n>' (top +, top -, bottom +, bottom -; n 1..25).
 * Strip/perf '<COL><row>' like 'C12'. All pure, Node-testable, DOM-free. */
export function boardModel(kind){
  if(kind==='breadboard') return {kind, half:['a','b','c','d','e'], cols:63, railLen:50,
    rails:['TP','TA','BP','BA'], cuttable:false};   // 63*10 + 4*50 = the 830 tie points (MB-102 class)
  if(kind==='stripboard') return {kind, cols:26, rowCount:30, cuttable:true, pitchMil:100};
  return {kind:'perfboard', cols:26, rowCount:30, cuttable:false, pitchMil:100};
}
/** the base conductor of one hole before any wire; null means a true island. */
export function tieOf(kind, hole, cuts){
  if(!hole) return null;
  if(kind==='breadboard'){
    const rail=/^(TP|TA|BP|BA)(\d{1,2})$/.exec(hole);
    if(rail) return 'rail:'+rail[1];                            // one long strip per rail
    const m=/^([a-j])(\d{1,2})$/.exec(hole); if(!m) return null;
    const col=+m[2]; if(col<1||col>63) return null;
    return 'tie:'+(m[1].charCodeAt(0)>='f'.charCodeAt(0)?'B':'T')+':'+col;   // a-e top bank, f-j bottom
  }
  if(kind==='stripboard'){
    const m=/^([A-Z]+)(\d{1,2})$/.exec(hole); if(!m) return null;
    const col=m[1].charCodeAt(0)-64, row=+m[2];
    // a cut at "row@between" (cut BETWEEN column k and k+1) splits the strip; the segment's
    // key is its leftmost column, so every hole between two cuts shares one conductor
    const cutsHere=(cuts||[]).map(c=>/^(\d+)@(\d+)$/.exec(c)).filter(x=>x&&+x[1]===row).map(x=>+x[2]);
    const segStart=Math.max(0,...cutsHere.filter(x=>x<col))+1;
    return 'strip:'+row+':'+segStart;
  }
  return null;                                                  // perfboard: islands
}
/** where each PIN of a placed symbol lands, by package geometry. Returns {pin: hole} or throws
 *  on an impossible layout. This encodes the physical convention, not a drawing shortcut. */
export function pinHoles(kind, symbolId, anchor, opts={}){
  const pins=(SYMBOLS[symbolId]||SYMBOLS.generic2)?.pins||[];
  const names=opts.flip?pins.map(p=>p[1]).reverse():pins.map(p=>p[1]);
  const out={};
  if(kind==='breadboard'){
    const m=/^([a-j])(\d{1,2})$/.exec(anchor||''); if(!m) throw Error(`anchor '${anchor}' is not a breadboard hole`);
    const col=+m[2]; const n=names.length;
    const dip=symbolId==='lm741'||symbolId==='ne555'||symbolId==='nand2_74'||symbolId==='network_r4';
    if(dip){                                                    // straddle the gap, CCW like the package
      const half=Math.floor(n/2);
      for(let i=0;i<half;i++) out[names[i]]='e'+(col+i);
      for(let i=half;i<n;i++) out[names[i]]='f'+(col+(n-1-i));
    }else if(n===1){out[names[0]]='e'+col;}
    else{for(let i=0;i<n;i++) out[names[i]]=(i%2? 'f': 'e')+(col+Math.floor(i/2)+(names[i]==='BODY'?1:0));}
    return out;
  }
  if(kind==='stripboard'||kind==='perfboard'){
    const m=/^([A-Z]+)(\d{1,2})$/.exec(anchor||''); if(!m) throw Error(`anchor '${anchor}' is not a board hole`);
    const c0=m[1].charCodeAt(0)-64, r0=+m[2], n=names.length;
    if(n===1){out[names[0]]=`${Letter(c0)}${r0}`;return out;}
    // every pin gets its OWN strip row: on a stripboard two pins may never share a row unless
    // the design wants them joined (the caller cuts between, or wires deliberately)
    for(let i=0;i<n;i++) out[names[i]]=`${Letter(c0+(symbolId.startsWith('dip')||i>=2?i:0))}${r0}`;
    // 2-pin passives: straight across one row -- valid ONLY with a track cut between the pads;
    // the auto-builder cuts it, the compare reports it as shorted otherwise (real behaviour)
    if(n===2){out[names[0]]=`${Letter(c0)}${r0}`;out[names[1]]=`${Letter(c0+1)}${r0}`;}
    else if(n>=3){for(let i=0;i<n;i++) out[names[i]]=`${Letter(c0)}${r0+i}`;}
    return out;
  }
  throw Error('unknown board kind '+kind);
}
export const Letter=n=>{const L=[];while(n>0){const m=(n-1)%26;L.unshift(String.fromCharCode(65+m));n=Math.floor((n-1)/26);}return L.join('');};
/** union-find over board holes: base conductors + every drawn link. `allHoles` (optional) seats
 *  EVERY hole of the board into itsspring/rail/strip, so a hover over a rail names the whole
 *  conductor even where nothing is plugged. Returns api with .group(hole). */
export function boardNets(kind, placements, links, cuts, allHoles){
  const parent=new Map();
  const find=x=>{if(!parent.has(x))parent.set(x,x);if(parent.get(x)!==x)parent.set(x,find(parent.get(x)));return parent.get(x);};
  const join=(a,b)=>parent.set(find(a),find(b));
  for(const h of (allHoles||[])){
    find('hole>'+h);
    const t=tieOf(kind,h,cuts);
    if(t!==null) join('hole>'+h,'tie>'+t);
  }
  for(const pl of placements||[]) for(const h of Object.values(pl.holes||{})){
    find('hole>'+h);
    const t=tieOf(kind,h,cuts);
    if(t!==null) join('hole>'+h,'tie>'+t);      // the hole sits in whose spring; islands stay islands
  }
  for(const l of links||[]) if(l.a&&l.b){
    for(const h of [l.a,l.b]){ find('hole>'+h); const t=tieOf(kind,h,cuts); if(t!==null) join('hole>'+h,'tie>'+t); }
    join('hole>'+l.a,'hole>'+l.b);
  }
  return {group:hole=>find('hole>'+hole), holes(){return [...parent.keys()].filter(k=>k.startsWith('hole>')).map(k=>k.slice(5));}};
}
/** Compare the built board against the schematic. `schematic`={parts,wires}; both engines'
 *  net answer for the drawing is netGroups(). Returns {placed, unplaced, missing, shorts,
 *  redundant, ok}. Ground symbols are not placed on a board -- their net is checked through
 *  the members that ARE placed. */
export function craftCompare(kind, placements, links, cuts, schematic){
  const defects=[];
  const nets=netGroups(schematic.parts||[], schematic.wires||[]);
  const bn=boardNets(kind, placements, links, cuts);
  const refHoles={}; const placed=new Set();
  for(const pl of placements||[]){
    const p=(schematic.parts||[]).find(x=>String(x.ref||x.id)===String(pl.ref));
    if(!p){defects.push({kind:'unknown-ref', ref:pl.ref}); continue;}
    placed.add(String(pl.ref));
    refHoles[String(pl.ref)]=pl.holes||{};
  }
  const unplaced=[...new Set((schematic.parts||[]).filter(p=>!['GND','PROBE','JUNC'].includes(p.type))
    .map(p=>String(p.ref||p.id)))].filter(r=>!placed.has(r));
  // expected groups: every ref:PIN of a placed part carries its schematic net name
  const byNet={}; const byGroup={};
  for(const [ref,holes] of Object.entries(refHoles)) for(const [pin,hole] of Object.entries(holes)){
    const net=nets.nameOf(`${(schematic.parts||[]).find(p=>String(p.ref||p.id)===ref).id}:${pin}`);
    if(!net) continue;
    (byNet[net]??=[]).push({at:`${ref}.${pin}`,group:bn.group(hole)});
    (byGroup[bn.group(hole)]??=[]).push({at:`${ref}.${pin}`,net});
  }
  const missing=[];
  for(const [net,members] of Object.entries(byNet)){
    if(net==='0'&&!members.length) continue;
    const groups=new Set(members.map(m=>m.group));
    if(groups.size>1) missing.push({net, members:members.map(m=>m.at)});
  }
  const shorts=[];
  for(const [group,members] of Object.entries(byGroup)){
    const n=new Set(members.map(m=>m.net));
    if(n.size>1) shorts.push({group, nets:[...n].sort(), members:members.map(m=>`${m.at}(${m.net})`)});
  }
  // redundant: a link whose two holes already share the base conductor (same tie even with wires removed)
  const bare=boardNets(kind, placements, [], cuts);
  const redundant=[];
  for(const l of links||[]) if(l.a&&l.b&&bare.group(l.a)===bare.group(l.b)
    && !(placements||[]).some(pl=>{const hs=Object.values(pl.holes||{});return hs.includes(l.a)&&hs.includes(l.b);}))
    redundant.push({from:l.a,to:l.b});
  return {placed:[...placed], unplaced, missing, shorts, redundant, ok:!missing.length&&!shorts.length, defects};
}
