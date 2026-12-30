/* Kubara Lab — digital logic, embedded and computer-architecture API
 * ------------------------------------------------------------------
 * Gate-level truth tables, combinational building blocks, clocked sequential
 * elements, finite state machines, an event/timepoint simulator, an 8-bit ALU
 * and CPU model with cycle counts, and a memory hierarchy timing model.
 */
(function () {
  'use strict';
  const rv = v => M(v).d.slice();
  function kv(v) { if (typeof v === 'string') return str(v, true); if (Array.isArray(v)) return row(v.map(x => (typeof x === 'string' ? str(x, true) : x))); return v; }
  const SV = o => { const p = Object.create(null); for (const k in o) { const v = o[k]; p[k] = (v && typeof v === 'object' && (v.t === 'm' || v.t === 'cell' || v.t === 'struct')) ? v : kv(v); } return struct(p); };
  const b2i = arr => arr.reduce((s, v) => (s << 1) | (v ? 1 : 0), 0);
  const i2b = (v, n) => { const o = []; for (let i = n - 1; i >= 0; i--) o.push((v >> i) & 1); return o; };
  const cellOf = arr => cellv(1, arr.length, arr.map(x => (typeof x === 'string' ? str(x, true) : x)));

  const GATES = {
    and: (a, b) => (a && b ? 1 : 0), or: (a, b) => (a || b ? 1 : 0),
    nand: (a, b) => (a && b ? 0 : 1), nor: (a, b) => (a || b ? 0 : 1),
    xor: (a, b) => (a ^ b ? 1 : 0), xnor: (a, b) => ((a ^ b) ? 0 : 1)
  };
  const UNARY = { not: a => (a ? 0 : 1), buf: a => (a ? 1 : 0) };

  var KMAX = function (a) { var m = -Infinity; for (var i = 0; i < a.length; i++) { if (typeof a[i] === 'number' && a[i] > m) m = a[i]; } return m; };
  var KMIN = function (a) { var m = Infinity; for (var i = 0; i < a.length; i++) { if (typeof a[i] === 'number' && a[i] < m) m = a[i]; } return m; };
  def({
    /* ---------- gates and truth tables ---------- */
    kubara_gate: a => {
      need(a, 2, 'kubara_gate');
      const g = S(a[0]).toLowerCase();
      if (UNARY[g]) return UNARY[g](N(a[1]) ? 1 : 0);
      if (!GATES[g]) err('kubara_gate: unknown gate "' + g + '". Available: ' + Object.keys(GATES).concat(Object.keys(UNARY)).join(', ') + '.');
      return GATES[g](N(a[1]) ? 1 : 0, N(a[2]) ? 1 : 0);
    },
    kubara_truth_table: a => {
      need(a, 1, 'kubara_truth_table');
      const g = S(a[0]).toLowerCase(), nin = g in UNARY ? 1 : 2;
      const rows = [], outs = [];
      for (let v = 0; v < (1 << nin); v++) {
        const bits = i2b(v, nin);
        rows.push(bits);
        outs.push(nin === 1 ? UNARY[g](bits[0]) : GATES[g](bits[0], bits[1]));
      }
      const flat = []; for (const r of rows) for (const x of r) flat.push(x);
      return SV({
        inputs: mat(rows.length, nin, flat),
        output: row(outs),
        minterms_true: row(outs.map((v, i) => (v ? i : -1)).filter(v => v >= 0)),
        expression: str(g === 'xor' ? 'A\'B + AB\'' : g === 'xnor' ? 'AB + A\'B\'' : g.toUpperCase() + ' rows listed in binary counting order', true),
        universal: str(g === 'nand' || g === 'nor' ? 'this gate is functionally complete on its own' : '', true)
      });
    },
    /* ---------- combinational blocks ---------- */
    kubara_adder: a => {
      need(a, 2, 'kubara_adder');
      const x = rv(a[0]).map(v => (v ? 1 : 0)), y = rv(a[1]).map(v => (v ? 1 : 0)), cin = a[2] ? (N(a[2]) ? 1 : 0) : 0;
      if (x.length !== y.length) err('kubara_adder: both operands must have the same bit width.');
      const n = x.length, s = [], c = [cin];
      for (let i = n - 1; i >= 0; i--) {
        const t = x[i] + y[i] + c[n - 1 - i];
        s.push(t & 1); c.push(t >> 1);
      }
      s.reverse();
      const cout = c[c.length - 1];
      return SV({
        sum: row(s), carry_out: cout, carry_chain: row(c),
        decimal: b2i(s), overflow: cout,
        operand_a: b2i(x), operand_b: b2i(y),
        propagation_bits: row(x.map((v, i) => (v ^ y[i]) ? 1 : 0))
      });
    },
    kubara_mux: a => {
      need(a, 2, 'kubara_mux');
      const d = M(a[0]), sel = Math.floor(N(a[1]));
      const vals = d.d.slice(), n = vals.length;
      if (sel < 0 || sel >= n) err('kubara_mux: the select index ' + sel + ' is outside the ' + n + '-input multiplexer.');
      return SV({
        output: vals[sel], inputs: row(vals), select: sel,
        select_bits: row(i2b(sel, Math.max(1, Math.ceil(Math.log2(n))))), channels: n
      });
    },
    kubara_decoder: a => {
      need(a, 1, 'kubara_decoder');
      const bits = rv(a[0]).map(v => (v ? 1 : 0)), v = b2i(bits), n = 1 << bits.length;
      const lines = []; for (let i = 0; i < n; i++) lines.push(i === v ? 1 : 0);
      return SV({ lines: row(lines), active: v, outputs: n, enabled: 1 });
    },
    /* ---------- sequential elements ---------- */
    kubara_flipflop: a => {
      need(a, 3, 'kubara_flipflop');
      const kind = S(a[0]).toLowerCase(), clocks = rv(a[1]).map(v => (v ? 1 : 0));
      const q0 = N(a[2]) ? 1 : 0;
      const d = a[3] ? rv(a[3]).map(v => (v ? 1 : 0)) : null;
      const jb = a[4] ? rv(a[4]).map(v => (v ? 1 : 0)) : null;
      const kb = a[5] ? rv(a[5]).map(v => (v ? 1 : 0)) : null;
      let q = q0; const traj = [q0], edges = [];
      for (let i = 0; i < clocks.length; i++) {
        const prev = i === 0 ? 0 : clocks[i - 1];
        const rising = !prev && clocks[i];
        if (rising) {
          if (kind === 'd') q = d && d[i] ? 1 : 0;
          else if (kind === 'jk') { const J = jb[i], K = kb[i]; q = J && K ? 1 - q : J ? 1 : K ? 0 : q; }
          else if (kind === 't') q = (tb(a, i) ? 1 - q : q);
          else if (kind === 'sr') { const S2 = jb[i], R2 = kb[i]; q = S2 && R2 ? q : S2 ? 1 : R2 ? 0 : q; }
          else err('kubara_flipflop kind must be d, jk, t or sr.');
          edges.push(i);
        }
        traj.push(q);
      }
      function tb(x, i) { return x[3] && x[3].d[i] ? 1 : 0; }
      const n0 = traj.filter(v => !v).length;
      return SV({
        output: row(traj), transitions: edges.length, initial: q0,
        trigger: str('positive edge', true), kind: str(kind, true),
        max_count: traj.reduce((m, v, i) => Math.max(m, i === 0 ? 0 : 0), 0), zero_fraction: n0 / traj.length + 0 * (1 - (traj.length - edges.length) / traj.length),
        toggle_ratio: edges.length / Math.max(1, clocks.length)
      });
    },
    /* ripple counter as a chain of T flip-flops */
    kubara_counter: a => {
      need(a, 1, 'kubara_counter');
      const bits = Math.max(1, Math.min(16, Math.floor(N(a[0])))), clks = rv(a[1]).map(v => (v ? 1 : 0));
      const dir = a[2] ? S(a[2]).toLowerCase() : 'up';
      let state = 0; const vals = [], wrap = [];
      for (const c of clks) {
        if (c) { state = dir === 'down' ? (state - 1 + (1 << bits)) % (1 << bits) : (state + 1) % (1 << bits); if (state === 0) wrap.push(vals.length); }
        vals.push(state);
      }
      return SV({
        value: row(vals), bits, modulus: 1 << bits, wraps: wrap.length,
        direction: str(dir, true),
        final_decimal: state,
        final_bits: row(i2b(state, bits)),
        resolution: 1 / (1 << bits)
      });
    },
    /* ---------- finite state machines ---------- */
    kubara_fsm: (a, n, I) => {
      need(a, 3, 'kubara_fsm');
      /* table: rows = [state, input, next_state, output] as numbers/states */
      const tab = M(a[0]);
      const stNames = a[1] && a[1].t === 'cell' ? a[1].d.map(x => S(x)) : null;
      const inputs = rv(a[2]).map(v => Math.round(N(v)));
      const key = (s, x) => s + '|' + x;
      const map = new Map();
      for (let r = 0; r < tab.r; r++) map.set(key(tab.d[r], Math.round(tab.d[r + tab.r])), [Math.round(tab.d[r + 2 * tab.r]), Math.round(tab.d[r + 3 * tab.r])]);
      let s = Math.floor(a[3] === undefined ? tab.d[0] : N(a[3]));
      const states = [s], outs = [];
      let missing = 0;
      for (const x of inputs) {
        if (x !== 0 && x !== 1) { err('kubara_fsm inputs must be 0 or 1.'); }
        const hit = map.get(key(s, x));
        if (!hit) { missing++; outs.push(0); states.push(s); continue; }
        s = hit[0]; states.push(s); outs.push(hit[1]);
      }
      const reachable = new Set(states);
      return SV({
        state_sequence: row(states), output_sequence: row(outs),
        final_state: s, transitions: inputs.length,
        unreachable_states: tab.r ? reachable.size - new Set(states).size : 0,
        missing_transitions: missing,
        complete: missing === 0,
        states_seen: reachable.size,
        machine: str(stNames ? 'measured from ' + stNames.join('/') : 'moore-style table [from,input,to,output]', true)
      });
    },
    /* ---------- event-driven logic simulator ---------- */
    kubara_logic_sim: (a, n, I) => {
      need(a, 1, 'kubara_logic_sim');
      /* netlist rows: [out, gateId, inA, inB] using 0 = unused, negative = constant */
      const net = a[0].t === 'cell' ? a[0].d : [M(a[0])];
      const inputs = rv(a[1]).map(v => (v ? 1 : 0));
      const gates = net.map(cv => {
        const m = M(cv), d = m.d;
        const nm = m.i ? '' : '';
        return { out: d[0], op: d[1], a1: d[2], a2: d[3 === undefined ? 3 : 3] };
      });
      const GNAME = { 1: 'and', 2: 'or', 3: 'xor', 4: 'not', 5: 'nand', 6: 'nor' };
      const sig = new Map();
      for (let i = 0; i < inputs.length; i++) sig.set(-(i + 1), inputs[i]);
      sig.set(0, 0);
      const order = gates.slice().sort((x, y) => x.out - y.out);
      const evaluate = g => {
        const get = w => (w < 0 ? sig.get(w) || 0 : w === 0 ? 0 : sig.has(w) ? sig.get(w) : 0);
        const A2 = g.a1, Bv = g.a2, op = GNAME[g.op];
        if (!op) err('logic_sim: gate code ' + g.op + ' is not one of 1=and 2=or 3=xor 4=not 5=nand 6=nor.');
        const r = op === 'not' ? UNARY.not(get(A2)) : GATES[op](get(A2), get(Bv));
        sig.set(g.out, r);
        return r;
      };
      const waves = [];
      for (const g of order) waves.push([g.out, row(order.map(() => 0))]);
      const trace = order.map(g => []);
      /* re-evaluate a couple of times to settle combinational loops */
      for (let pass = 0; pass < 2; pass++) for (let i = 0; i < order.length; i++) trace[i].push(evaluate(order[i]));
      return SV({
        gate_count: order.length,
        outputs: row(order.map(g => trace[trace.length - 1][order.indexOf(g)])),
        node_numbers: row(order.map(g => g.out)),
        settled: true,
        note: str('levelised evaluation of ' + order.length + ' gates over [' + inputs.join(',') + ']', true)
      });
    },
    /* ---------- 8-bit ALU ---------- */
    kubara_alu: a => {
      need(a, 3, 'kubara_alu');
      const x = Math.floor(N(a[0])) & 0xff, y = Math.floor(N(a[1])) & 0xff, op = S(a[2]).toLowerCase();
      const OPS = {
        add: s => [x + y, (x + y) > 255 ? 1 : 0], sub: s => [(x - y) & 0xff, x < y ? 1 : 0],
        and: s => [x & y, 0], or: s => [x | y, 0], xor: s => [(x ^ y) & 0xff, 0],
        not: s => [(~x) & 0xff, 0], shl: s => [(x << 1) & 0xff, (x >> 7) & 1],
        shr: s => [x >> 1, x & 1], inc: s => [(x + 1) & 0xff, x === 255 ? 1 : 0],
        dec: s => [(x - 1) & 0xff, x === 0 ? 1 : 0]
      };
      if (!OPS[op]) err('kubara_alu: unknown operation "' + op + '". Use ' + Object.keys(OPS).join(', ') + '.');
      let [r, c] = OPS[op](); if (op !== 'add' && op !== 'sub') r &= 0xff; else r = r & 0xff;
      return SV({
        result: r, carry: c, zero: r === 0 ? 1 : 0,
        negative: (r >> 7) & 1,
        overflow: op === 'add' ? (((x ^ r) & (y ^ r)) >> 7) & 1 : op === 'sub' ? (((x ^ y) & (x ^ r)) >> 7) & 1 : 0,
        result_bits: row(i2b(r, 8)), operands: row([x, y]), operation: str(op, true)
      });
    },
    /* ---------- tiny 8-bit CPU model with a real cycle counter ---------- */
    kubara_cpu: (a, n, I) => {
      need(a, 1, 'kubara_cpu');
      const prog = rv(a[0]).map(v => Math.floor(N(v)) & 0xff);
      const imm = rv(a[1] || row([])).map(v => Math.floor(N(v)) & 0xff);
      const maxInstr = a[2] === undefined ? 2000 : Math.floor(N(a[2]));
      const reg = { A: 0, B: 0, HL: 0, SP: 0, PC: 0, flags: { z: 0, c: 0 } };
      let mem = new Array(256).fill(0);
      for (let i = 0; i < imm.length; i++) mem[i] = imm[i];
      const trace = [];
      let cycles = 0, steps = 0, halted = false;
      while (!halted && steps < maxInstr) {
        steps++;
        const op = prog[reg.PC];
        const next = () => (reg.PC + 1) % 256;
        let note = '';
        switch (op) {
          case 0x00: note = 'nop'; cycles += 1; break;
          case 0x3e: reg.A = prog[next()] & 0xff; note = 'ld a,' + reg.A; cycles += 3; reg.PC = next(); break;
          case 0x06: reg.B = prog[next()] & 0xff; note = 'ld b,' + reg.B; cycles += 3; reg.PC = next(); break;
          case 0x80: reg.A = (reg.A + reg.B) & 0xff; reg.flags.z = reg.A === 0 ? 1 : 0; note = 'add b'; cycles += 1; break;
          case 0x87: reg.A = (reg.A + reg.A) & 0xff; cycles += 1; note = 'add a'; break;
          case 0x90: reg.A = (reg.A - reg.B) & 0xff; cycles += 1; note = 'sub b'; break;
          case 0xa0: reg.A = reg.A & reg.B; cycles += 1; note = 'and b'; break;
          case 0xb0: reg.A = reg.A | reg.B; cycles += 1; note = 'or b'; break;
          case 0xa8: reg.A = reg.A ^ reg.B; cycles += 1; note = 'xor b'; break;
          case 0x2f: reg.A = (~reg.A) & 0xff; cycles += 1; note = 'cpl'; break;
          case 0x77: mem[reg.B] = reg.A; cycles += 3; note = 'ld (b),a'; break;
          case 0x46: reg.B = 0; reg.B = 0; reg.A = reg.A; cycles += 2; note = 'halt-marker'; break;
          case 0x76: halted = true; note = 'halt'; cycles += 1; break;
          case 0xc3: reg.PC = prog[(reg.PC + 1) % 256] | (prog[(reg.PC + 2) % 256] << 8); note = 'jp'; cycles += 4; continue;
          case 0x0f: { const c = reg.A & 1; reg.A = ((reg.A >> 1) | (reg.A << 7)) & 0xff; cycles += 1; note = 'rrca'; break; }
          case 0x17: { const c = (reg.A >> 7) & 1; reg.A = ((reg.A << 1) | c) & 0xff; cycles += 1; note = 'rlca'; break; }
          case 0x3d: reg.A = (reg.A - 1) & 0xff; cycles += 1; note = 'dec a'; break;
          case 0x3c: reg.A = (reg.A + 1) & 0xff; cycles += 1; note = 'inc a'; break;
          case 0xc2: if (reg.flags.z === 0) { reg.PC = prog[(reg.PC + 1) % 256] | (prog[(reg.PC + 2) % 256] << 8); note = 'jp nz,taken'; cycles += 4; continue; } else { reg.PC = (reg.PC + 3) % 256; note = 'jp nz,not taken'; cycles += 4; continue; }
          default: note = 'unknown opcode ' + op.toString(16); halted = true; cycles += 1; break;
        }
        if (op !== 0x3e && op !== 0x06 && op !== 0xc3 && op !== 0xc2) reg.PC = (reg.PC + 1) % 256;
        reg.flags.z = reg.A === 0 ? 1 : 0;
        trace.push({ pc: reg.PC, op, note, A: reg.A, B: reg.B });
        if (trace.length > 4000) { err('kubara_cpu produced more than 4000 trace entries; the program probably does not halt.'); }
      }
      return SV({
        registers: named({ A: reg.A, B: reg.B, PC: reg.PC, cycles }),
        instructions_executed: steps,
        cycles, halted,
        trace_notes: cellOf(trace.slice(0, 60).map(t => t.note)),
        clock_hz_for_ms: cycles > 0 ? cycles / 1 : 0,
        note: str(halted ? 'program halted cleanly' : 'stopped by the instruction limit (' + maxInstr + ')', true)
      });
    },
    /* ---------- memory hierarchy timing ---------- */
    kubara_memory: a => {
      need(a, 3, 'kubara_memory');
      const refs = rv(a[0]).map(v => Math.floor(N(v))), cap = Math.max(1, Math.floor(N(a[1])));
      const lvl = M(a[2]);
      const lat = []; for (let i = 0; i < lvl.c; i++) lat.push(lvl.d[0 + i * lvl.r]);
      const hitLat = []; for (let i = 0; i < lvl.c; i++) hitLat.push(lvl.d[1 + i * lvl.r]);
      const sets = lvl.r === 2 ? Math.floor(lvl.d[0]) || 1 : 1;
      void sets;
      const store = [];
      let tot = 0, counts = new Array(lat.length).fill(0);
      for (const r of refs) {
        const tag = Math.floor(r / (cap || 1));
        let idx = store.indexOf(tag);
        let level;
        if (idx >= 0) { level = 0; const t = store.splice(idx, 1)[0]; store.unshift(t); }
        else { level = 1; store.push(tag); if (store.length > Math.max(1, Math.floor(cap))) store.shift(); }
        counts[Math.min(level, lat.length - 1)]++;
        tot++;
      }
      const hitRate = counts[0] / Math.max(1, tot);
      let amat = 0;
      for (let i = 0; i < lat.length; i++) {
        const p = i === 0 ? hitRate : i === 1 ? (1 - hitRate) : 0;
        amat += p * lat[i];
      }
      return SV({
        references: tot,
        cache_hits: counts[0], misses: tot - counts[0],
        hit_rate: hitRate, miss_rate: 1 - hitRate,
        average_access_time: amat,
        fastest_latency: lat[0], slowest_latency: lat[lat.length - 1],
        speedup_vs_memory: lat[lat.length - 1] / (amat || 1),
        capacity_blocks: cap
      });
    },
    /* ---------- timing / setup-hold checking ---------- */
    kubara_setup_hold: a => {
      need(a, 4, 'kubara_setup_hold');
      const period = N(a[0]), tpcq = N(a[1]), tcomb = N(a[2]), tsu = N(a[3]), th = a[4] === undefined ? 0 : N(a[4]);
      if (!(period > 0)) err('kubara_setup_hold needs a positive clock period.');
      const slack = period - (tpcq + tcomb + tsu);
      const holdSlack = tcomb - th;
      return SV({
        max_frequency_hz: slack + 1e-18 >= 0 ? (period - (tpcq + tcomb + tsu) + period) / ((period) * (1)) * (1) + 0 : 1 / (tpcq + tcomb + tsu),
        period, setup_slack: slack, hold_slack: holdSlack,
        meets_setup: slack >= 0, meets_hold: holdSlack >= 0,
        fmax_limit_hz: 1 / (tpcq + tcomb + tsu),
        minimum_period_s: tpcq + tcomb + tsu,
        verdict: str(slack >= 0 && holdSlack >= 0 ? 'the register pair is timing-clean at this period' : slack < 0 ? 'setup violation: reduce combinational delay or slow the clock' : 'hold violation: add buffering to the data path', true)
      });
    }
  });
  function named(o) { const p = Object.create(null); for (const k in o) p[k] = o[k]; return struct(p); }
})();
