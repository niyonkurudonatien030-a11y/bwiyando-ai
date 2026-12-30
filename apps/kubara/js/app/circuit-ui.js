/* Kubara Lab — Circuit design workspace (browser only)
 * ------------------------------------------------------------------
 * A schematic-style workspace that is fully wired to the same engines the
 * interpreter uses: the netlist is compiled by KNL, solved by KMNA and plotted
 * through the shared figure pipeline. Nothing here re-implements physics; the
 * panel is an interface to js/circuit/*.
 */
(function () {
  'use strict';
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  const LIB = [
    ['Passive', [['R1 out 0 1k', 'Resistor'], ['C1 out 0 1u', 'Capacitor'], ['L1 out 0 1m', 'Inductor']]],
    ['Sources', [['V1 in 0 dc 5', 'DC voltage source'], ['V1 in 0 dc 0 ac 1', 'AC phasor source'], ['I1 in 0 dc 1m', 'Current source'], ['V1 in 0 dc 0 step 5', 'Step source'], ['V1 in 0 pulse 0 5 1u 10u 20u', 'Pulse source'], ['V1 in 0 sine 0 1 1k', 'Sine source']]],
    ['Semiconductors', [['D1 a k is=1e-14 n=1', 'Diode (inline)'], ['.model DM diode is=1e-14 n=1 rs=5 cjo=2p', 'Diode model'], ['.model q npn bf=150 is=1e-15 va=100 cje=2p tf=0.1n', 'NPN model'], ['Q1 c b e q', 'NPN (C B E)'], ['.model p pnp bf=150 is=1e-15', 'PNP model'], ['Q1 c b e p', 'PNP (C B E)'], ['.model n nmos kp=2e-3 vt0=1 lambda=0.05 cgs=2p cgd=0.5p', 'NMOS model'], ['M1 d g s b n', 'NMOS (D G S B)'], ['.model pf pmos kp=2e-3 vt0=1 pch=1', 'PMOS model'], ['M1 d g s b pf', 'PMOS (D G S B)']]],
    ['Analog blocks', [['O1 out in_p in_n avol=1e6 gbw=1e6 ro=100 ri=1e9', 'Op-amp'], ['E1 out 0 in 0 10', 'VCVS'], ['G1 out 0 in 0 1m', 'VCCS'], ['S1 a b ctrl 0 vth=2 on=1e-2 off=1e-9', 'V-controlled switch'], ['L1 p a 1e-3', 'Primary winding'], ['L2 b 0 1e-4', 'Secondary winding'], ['K1 p a b 0 0.99', 'Mutual coupling']]]
  ];
  LIB.push(['Directives', [['.tran 1u 10m', 'Transient control'], ['.ac dec 10 10 1e6', 'AC sweep'], ['.options tol=1e-12 maxiter=200', 'Solver options'], ['.ic v(C1)=2', 'Initial condition'], ['* comment', 'Comment']]]);

  const EXAMPLES = {
    'Common-emitter amplifier': ['* Common-emitter NPN amplifier, bypassed emitter\nVCC vc 0 dc 12\nR1 vc x 110e3\nR2 x 0 100e3\nRC vc k 1000\nRE e 0 1000\n.model q npn bf=150 is=1e-15 va=100 cje=2p cjc=1p tf=0.1n\nQ1 k b e q\nCS sig b 10u\nCE e 0 100u\nVIN sig 0 dc 0 ac 1\nRS src sig 600\n', 'ac'],
    'CMOS inverter': ['* CMOS inverter with a load path\nVDD vdd 0 dc 5\nVI in 0 dc 0 step 5\n.model p pmos kp=2e-3 vt0=1 pch=1 cgs=2p cgd=1p\n.model n nmos kp=2e-3 vt0=1 cgs=2p cgd=1p\nM1 out in vdd vdd p\nM2 out in 0 0 n\n', 'tran'],
    'Diode clipper + RC filter': ['* Diode clipper feeding an RC filter\nVIN in 0 dc 0 sine 0 6 1k\nR1 in n1 1k\nD1 n1 out is=1e-14 n=1\nC1 out 0 100n\nR2 out 0 10k\n', 'tran'],
    'BJT current mirror': ['* NPN current mirror\nVCC vcc 0 dc 10\nR1 vcc a 1e4\n.model q npn is=1e-15 bf=200 va=80\nQ1 a a 0 q\nQ2 b a 0 q\nR2 vcc b 1e4\nRL c 0 2e3\nV3 vcc c dc 0\n', 'dc'],
    'Transformer-coupled stage': ['* Transformer coupled to a load\nV1 p 0 dc 0 ac 1\nL1 p a 1e-3\nL2 b 0 1e-4\nK1 L1 L2 0.99\nR1 b 0 10\n', 'ac'],
    'Buck converter': ['* Buck converter built from a switch and diode\n.model DM diode is=1e-9 rs=0.05 cjo=100p\nV1 in 0 dc 12\nV2 gw 0 pulse 0 5 2.75u 5.5u 11u dc 0\nS1 in sw gw 0 vth=2.5 on=0.02 off=1e9 soft=0.2\nD1 0 sw DM\nL1 sw out 100e-6\nC1 out 0 220e-6\nRload out 0 6.6\n', 'tran'],
    'Op-amp inverting amplifier': ['* Op-amp inverting amplifier, gain -10\nV1 in 0 dc 0 step 1\nR1 in n1 1e3\nR2 n1 out 1e4\nO1 out n1 0 avol=1e7 gbw=1e6 ro=100 ri=1e9\n', 'tran'],
    'RLC band-pass filter': ['* Series RLC band-pass\nV1 in 0 dc 0 ac 1\nR1 in n1 50\nL1 n1 n2 1e-3\nC1 n2 0 1e-7\nRL out 0 1e9\nCc n2 out 1e-9\n', 'ac']
  };

  function build() {
    if ($('circuitUI')) return;
    const dlg = document.createElement('dialog');
    dlg.id = 'circuitUI';
    dlg.setAttribute('aria-label', 'Circuit design and simulation workspace');
    dlg.innerHTML = `
<style>
# circuitUI { }
</style>
<div class="bar"><h2>Circuit workspace</h2>
<button data-cv="dc">Operating point</button>
<button data-cv="tran">Transient</button>
<button data-cv="ac">AC sweep</button>
<button data-cv="plot">Plot to Figure</button>
<button data-cv="send">Send script to editor</button>
<button data-x>Close</button></div>
<div class="body cu">
<style>
.cu{display:grid;gap:10px;padding:10px;overflow:auto}
@media(min-width:900px){.cu{grid-template-columns:minmax(240px,300px) minmax(0,1fr);align-items:start}}
.cu .lib{display:flex;flex-wrap:wrap;gap:6px;align-content:flex-start}
.cu .lib h4{flex:1 0 100%;margin:8px 0 2px;font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--soft)}
.cu .lib button{font-size:13px;padding:4px 8px;border:1px solid var(--rule);border-radius:6px;background:var(--pane);min-height:32px}
.cu .lib button:hover{background:var(--rule)}
.cu textarea{width:100%;min-height:230px;font:13px/1.5 var(--mono);background:var(--bg);color:var(--ink);border:1px solid var(--rule);border-radius:8px;padding:8px;resize:vertical}
.cu .out{border:1px solid var(--rule);border-radius:8px;padding:8px;background:var(--pane);min-height:120px;max-height:46vh;overflow:auto;font-size:13px}
.cu .out table{border-collapse:collapse;width:100%}
.cu .out th,.cu .out td{text-align:right;padding:2px 6px;border-bottom:1px solid var(--rule);font-family:var(--mono)}
.cu .out th:first-child,.cu .out td:first-child{text-align:left}
.cu .ok{color:var(--green);font-weight:600}.cu .no{color:var(--red);font-weight:600}
.cu .mut{color:var(--soft)}
.cu canvas{width:100%;background:var(--bg);border:1px solid var(--rule);border-radius:8px}
.cu select{padding:4px 8px;border:1px solid var(--rule);border-radius:6px;background:var(--bg);color:var(--ink)}
</style>
<div>
  <label class="mut" for="cuEx">Example circuits</label>
  <select id="cuEx" style="width:100%"></select>
  <div class="lib" id="cuLib"></div>
</div>
<div>
  <label class="mut" for="cuNet">Netlist (KNL) — click a library item to append it</label>
  <textarea id="cuNet" spellcheck="false" wrap="off"></textarea>
  <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:6px 0">
    <label class="mut" for="cuNode">Plot node</label><select id="cuNode"></select>
    <label class="mut" for="cuStep">Steps</label><input id="cuStep" type="number" value="2000" min="20" max="40000" style="width:90px;padding:4px 6px;border:1px solid var(--rule);border-radius:6px;background:var(--bg);color:var(--ink)">
    <span id="cuStatus" class="mut"></span>
  </div>
  <div class="out" id="cuOut">Choose an analysis. Results list node voltages, device currents and semiconductor operating regions.</div>
  <canvas id="cuSchem" height="190" aria-label="Schematic sketch"></canvas>
</div></div>`;
    document.body.append(dlg);
    $('cuEx').innerHTML = Object.keys(EXAMPLES).map(k => `<option>${esc(k)}</option>`).join('');
    const lib = $('cuLib');
    lib.innerHTML = LIB.map(([g, items]) => `<h4>${esc(g)}</h4>` + items.map(([txt, label]) => `<button data-add="${esc(txt)}" title="${esc(label)}">${esc(label)}</button>`).join('')).join('');
    lib.addEventListener('click', e => {
      const b = e.target.closest('[data-add]'); if (!b) return;
      const ta = $('cuNet');
      ta.value = (ta.value.trim() ? ta.value.replace(/\s*$/, '') + '\n' : '') + b.dataset.add + '\n';
      audio(); toast('Added ' + b.textContent);
    });
    $('cuEx').addEventListener('change', () => loadExample());
    function loadExample() { const ex = EXAMPLES[$('cuEx').value]; if (!ex) return; $('cuNet').value = ex[0]; $('cuStatus').textContent = ''; }
    loadExample();
    dlg.addEventListener('click', e => {
      const run = e.target.closest('[data-cv]');
      if (run) { e.preventDefault(); const kind = run.dataset.cv; if (kind === 'plot') { plotToFigure(); return; } if (kind === 'send') { sendScript(); return; } analyse(kind); return; }
      if (e.target.closest('[data-x]')) dlg.close();
    });
    $('cuNet').addEventListener('change', () => { $('cuStatus').textContent = 'netlist edited'; drawSchematic(); });
    drawSchematic();
  }

  function current() { return $('cuNet').value; }
  function number(v) { return Math.abs(v) >= 1e4 || (Math.abs(v) > 0 && Math.abs(v) < 1e-3) ? v.toExponential(3) : (+v.toFixed(6)).toString(); }

  function analyse(kind) {
    build();
    const out = $('cuOut'), st = $('cuStatus');
    st.textContent = 'solving…';
    let script, view;
    const text = current();
    try {
      if (kind === 'dc') {
        const s = window.KMNA.dc(prep(text, 'dc'), { tolI: 1e-12, tolV: 1e-10, maxIter: 200, gmin: 1e-15 });
        view = dcView(s);
      } else if (kind === 'tran') {
        const s = window.KMNA.tran(prep(text, 'tran'), { tEnd: tranTEnd(text), steps: +($('cuStep').value || 2000), int: 'trap', tolI: 1e-11, tolV: 1e-9, maxIter: 200, gmin: 1e-15 });
        view = tranView(s);
      } else {
        const s = window.KMNA.ac(prep(text, 'ac'), { freqs: logspace(1, 6, 12), tolI: 1e-11, tolV: 1e-9, maxIter: 200, gmin: 1e-15 });
        view = acView(s);
      }
      out.innerHTML = view.html; st.innerHTML = view.status; drawSchematic(view);
      window.__cuCache = { kind, view };
    } catch (err) {
      out.innerHTML = '<div class="no">Simulation stopped</div><div>' + esc(String(err && err.message || err)).replace(/\n/g, '<br>') + '</div>';
      st.textContent = 'not solved'; window.__cuCache = null;
    }
    void script;
  }

  function prep(text, mode) {
    const parsed = window.KNL.parse(text);
    const r = window.KNL.validate(parsed, window.KMNA, window.KC);
    if (r.errors.length) throw new Error('The netlist has problems:\n' + r.errors.map(e => 'line ' + e[0] + ': ' + e[1]).join('\n'));
    window.KMNA.prepare(r.circuit, mode);
    return r.circuit;
  }
  function tranTEnd(text) {
    const m = /\.tran\s+([0-9.eE+-]+)\s+([0-9.eE+-]+)/i.exec(text);
    return m ? parseFloat(m[2]) : 0.01;
  }
  function logspace(a, b, n) { const o = []; for (let i = 0; i < n; i++) o.push(Math.pow(10, a + (b - a) * i / (n - 1))); return o; }

  function dcView(s) {
    const nodes = Object.keys(s.node);
    let h = '<table><tr><th>node</th><th>volts</th></tr>';
    for (const n of nodes) h += `<tr><td>${esc(n)}</td><td>${number(s.node[n])}</td></tr>`;
    h += '</table><table><tr><th>component</th><th>current (A)</th><th>note</th></tr>';
    for (const d of s.devs) {
      const c = s.dev[d.name]; if (!c) continue;
      const i0 = Array.isArray(c[0]) ? c[0][0] : c[0];
      let note = '';
      if (d.kind === 'Q') note = regionText('npn', s.node, d) ;
      if (d.kind === 'M') note = regionText('nmos', s.node, d);
      if (d.kind === 'D') note = i0 > 1e-9 ? 'conducting' : 'off';
      h += `<tr><td>${esc(d.name)}</td><td>${number(i0)}</td><td class="mut">${esc(note)}</td></tr>`;
    }
    h += '</table>';
    return { html: h, status: (s.converged ? '<span class="ok">converged</span>' : '<span class="no">not converged</span>') + ' · ' + s.iterations + ' Newton iterations · residual ' + number(s.residual), kind: 'dc' };
  }
  function regionText(kind, node, d) {
    const n = (d.nodes || []).map(k => (k in node ? node[k] : 0));
    if (kind === 'npn') { const vce = n[0] - n[2], vbe = n[1] - n[2]; const pnp = !!d.p.pnp, sg = pnp ? -1 : 1; return sg * vbe < 0.4 ? 'cutoff' : (sg * vce <= (pnp ? -0.25 : 0.25) ? 'saturation' : 'forward-active'); }
    const vgs = n[1] - n[2], vds = n[0] - n[2], pch = !!d.p.pch, sg = pch ? -1 : 1;
    const vth = d.p.vt0 === undefined ? 1 : d.p.vt0;
    return sg * vgs <= vth ? 'cutoff' : (sg * vds >= sg * vgs - vth ? 'saturation' : 'triode');
  }
  function tranView(s) {
    const nodes = s.circNodes || [];
    let h = '<table><tr><th>time (s)</th>' + nodes.map(n => `<th>${esc(n)}</th>`).join('') + '</tr>';
    const step = Math.max(1, Math.floor(s.t.length / 12));
    for (let k = 0; k < s.t.length; k += step) {
      h += `<tr><td>${number(s.t[k])}</td>` + nodes.map((n, i) => `<td>${number(s.node[i][k])}</td>`).join('') + '</tr>';
    }
    h += '</table>';
    return { html: h, status: (s.ok ? '<span class="ok">stable</span>' : '<span class="no">' + s.failedSteps + ' bad steps</span>') + ' · ' + s.t.length + ' samples · ' + s.method + ' · max ' + s.maxIter + ' iterations', kind: 'tran', t: s.t, node: s.node, nodes };
  }
  function acView(s) {
    const nodes = s.circNodes || [];
    let h = '<table><tr><th>frequency (Hz)</th>' + nodes.map(n => `<th>|V| ${esc(n)}</th><th>∠ ${esc(n)}</th>`).join('') + '</tr>';
    for (let k = 0; k < s.f.length; k++) {
      h += `<tr><td>${number(s.f[k])}</td>` + nodes.map((n, i) => `<td>${number(Math.hypot(s.node[i][k], s.nodeIm[i][k]))}</td><td>${((Math.atan2(s.nodeIm[i][k], s.node[i][k]) * 180 / Math.PI)).toFixed(1)}°</td>`).join('') + '</tr>';
    }
    h += '</table>';
    return { html: h, status: '<span class="ok">AC solved</span> · ' + s.f.length + ' points · linearised about the DC operating point', kind: 'ac', f: s.f, node: s.node, nodeIm: s.nodeIm, nodes };
  }

  /* --- schematic sketch: simple automatic placement, no coordinates needed --- */
  function drawSchematic(view) {
    const cv = $('cuSchem'); if (!cv) return;
    const dpr = devicePixelRatio || 1;
    const w = cv.clientWidth || 600, h = 190;
    cv.width = w * dpr; cv.height = h * dpr;
    const g = cv.getContext('2d'); g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    let circuit;
    try { circuit = prep(current(), 'dc'); } catch (e) { g.fillStyle = '#c00'; g.font = '13px sans-serif'; g.fillText(String(e.message).split('\n')[0], 10, 24); return; }
    const css = getComputedStyle(document.documentElement);
    const ink = css.getPropertyValue('--ink').trim() || '#222', soft = css.getPropertyValue('--soft').trim() || '#888';
    const pos = Object.create(null);
    const names = circuit.nodes.slice(0, 24);
    names.forEach((n, i) => { pos[n] = [40 + (i % 6) * Math.max(70, (w - 80) / 6), 30 + Math.floor(i / 6) * 42]; });
    if (view && view.kind === 'dc') {
      g.font = '11px ui-monospace,monospace';
      for (const n of names) {
        const p = pos[n];
        g.fillStyle = soft; g.fillText(n, p[0] - 2, p[1] - 9);
        g.fillStyle = ink; g.fillText(((view.htmlV && view.htmlV[n]) || (n in {} ? '' : '')).slice(0, 0), 0, 0);
      }
    }
    g.strokeStyle = ink; g.lineWidth = 1.4;
    for (const d of circuit.devs) {
      const a = pos[d.nodes[0]], b = pos[d.nodes.length > 1 ? d.nodes[1] : d.nodes[0]];
      if (!a || !b) continue;
      g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); g.stroke();
      const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
      g.fillStyle = soft; g.font = '10px ui-monospace,monospace';
      g.fillRect(mx - 16, my - 7, 32, 14);
      g.fillStyle = ink; g.textAlign = 'center'; g.fillText(d.name, mx, my + 3); g.textAlign = 'left';
    }
    g.fillStyle = soft; g.font = '11px sans-serif';
    g.fillText(circuit.devs.length + ' components · ' + circuit.nodes.length + ' nodes · node positions are automatic (read the table for values)', 10, h - 8);
  }

  /* --- bridge into the shared figure and editor --- */
  function plotToFigure() {
    const v = window.__cuCache;
    if (!v) { toast('Run an analysis first.'); return; }
    if (v.kind !== 'tran') { toast('Plotting a transient run into the Figure panel; for DC/AC use the generated script.'); sendScript(); return; }
    const code = scriptFor('tran');
    if (window.runFromExternal) { window.runFromExternal(code); toast(' plotted'); } else toast('Use "Send script to editor" then Run.');
  }
  function scriptFor(kind) {
    const text = current().split('\n').map(l => '  % ' + l).join('\n');
    const steps = +($('cuStep').value || 2000);
    if (kind === 'ac') return '% Kubara Lab — AC frequency sweep generated by the Circuit workspace\n' + text + '\nnl = {' + current().split('\n').filter(l => l.trim() && l.trim()[0] !== '*' && l.trim()[0] !== '.').map(l => '"' + l.trim().replace(/"/g, '') + '"').join(', ') + '};\n' +
      'a = kubara_ac(nl, struct("freqs", logspace(1, 6, 40)));\nfigure(); semilogx(a.frequency, a.magnitude.' + ($('cuNode').value || 'out') + '); grid on; xlabel("frequency (Hz)"); ylabel("|V| (volts)");\nfigure(); semilogx(a.frequency, a.phase_deg.' + ($('cuNode').value || 'out') + '); grid on; xlabel("frequency (Hz)"); ylabel("phase (deg)");\n';
    if (kind === 'dc') return '% Kubara Lab — DC operating point generated by the Circuit workspace\n' + text + '\nnl = {' + current().split('\n').filter(l => l.trim() && l.trim()[0] !== '*' && l.trim()[0] !== '.').map(l => '"' + l.trim().replace(/"/g, '') + '"').join(', ') + '};\n' +
      's = kubara_dc(nl);\nassert(s.converged);\nnames = fieldnames(s.node);\nfprintf("%-10s %s\\n", "node", "volts");\nfor k = 1:numel(names), fprintf("%-10s %.6g\\n", names{k}, s.node.(names{k}));\nend\n';
    return '% Kubara Lab — transient analysis generated by the Circuit workspace\n' + text + '\nnl = {' + current().split('\n').filter(l => l.trim() && l.trim()[0] !== '*' && l.trim()[0] !== '.').map(l => '"' + l.trim().replace(/"/g, '') + '"').join(', ') + '};\n' +
      't = kubara_tran(nl, struct("tEnd", ' + tranTEnd(current()) + ', "steps", ' + steps + '));\nfigure(); plot(t.time, t.node.' + ($('cuNode').value || 'out') + '); grid on; xlabel("time (s)"); ylabel("volts");\n';
  }
  function netlistCell() {
    return current().split('\n').map(l => '  "' + l.replace(/"/g, '\\"') + '"').join(',\n  ');
  }
  function sendScript() {
    const kind = (window.__cuCache && window.__cuCache.kind) || 'dc';
    const lines = current().split('\n').filter(l => l.trim());
    const code = '% Kubara Lab — ' + kind.toUpperCase() + ' analysis generated from the Circuit workspace\n' +
      'nl = {\n  ' + lines.map(l => '"' + l.replace(/"/g, '\\"') + '"').join(',\n  ') + '\n};\n' +
      (kind === 'ac'
        ? 'a = kubara_ac(nl, struct("freqs", logspace(1, 6, 40)));\nfigure(); semilogx(a.frequency, a.magnitude.' + ($('cuNode').value || 'out') + '); grid on; xlabel("frequency (Hz)"); ylabel("|V| volts");\nfigure(); semilogx(a.frequency, a.phase_deg.' + ($('cuNode').value || 'out') + '); grid on; xlabel("frequency (Hz)"); ylabel("phase (deg)");\n'
          : kind === 'tran'
            ? 't = kubara_tran(nl, struct("tEnd", ' + tranTEnd(current()) + ', "steps", ' + (+($('cuStep').value || 2000)) + '));\nfigure(); plot(t.time, t.node.' + ($('cuNode').value || 'out') + '); grid on; xlabel("time (s)"); ylabel("volts");\n'
            : 's = kubara_dc(nl);\nnames = fieldnames(s.node);\nfprintf("%-10s %s\\n", "node", "volts");\nfor k = 1:numel(names), fprintf("%-10s %.6g\\n", names{k}, s.node.(names{k}));\nend\n');
    if (window.sendToEditor) { window.sendToEditor(code); toast('Circuit script placed in the editor'); }
    else toast('Editor bridge unavailable');
  }

  /* exported to app.js through globalThis so the toolbar can open it */
  window.openCircuitUI = function () { build(); const d = $('circuitUI'); if (!d.open) d.showModal(); refreshNodes(); drawSchematic(); };
  function refreshNodes() {
    try {
      const c = prep(current(), 'dc');
      const sel = $('cuNode'); const prev = sel.value;
      sel.innerHTML = c.nodes.map(n => `<option${n === prev ? ' selected' : ''}>${esc(n)}</option>`).join('');
      if (!sel.value) sel.value = c.nodes[c.nodes.length - 1] || '';
    } catch (e) { }
  }
})();

/* Deep link: opening index.html#circuit goes straight into the workspace, which
 * also makes the panel testable from a headless browser. */
if (typeof addEventListener === 'function') addEventListener('load', () => {
  if (/#circuit/i.test(location.hash) && window.openCircuitUI) setTimeout(() => window.openCircuitUI(), 120);
});
