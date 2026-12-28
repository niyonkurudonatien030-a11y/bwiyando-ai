/* Ingoma Studio - the browser half. Live sound, screens and recording happen here;
   analysis, rendering, mastering and storage happen in server.py.
   Sections: helpers - audio engine - instruments - sequencer - studio (rack, piano roll,
   playlist, mixer, browser) - DJ decks - recorder - player - feed - files - keys - start */
"use strict";
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const el = (tag, attrs = {}, html = "") => { const e = document.createElement(tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (html) e.innerHTML = html; return e; };
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const S = { project: null, pattern: 0, chan: 0, room: "studio", library: [], sounds: {}, buffers: {}, dirty: false };

async function api(path, data, raw) {
  const opt = data === undefined ? { method: "GET" } : raw ? { method: "POST", body: data } : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) };
  const r = await fetch(path, opt);
  const j = await r.json();
  if (j && j.error) throw new Error(j.error);
  return j;
}
function toast(msg, ms = 2600) { const t = $("#toast"); t.textContent = msg; t.classList.add("show"); clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove("show"), ms); }
function guard(fn) { return async (...a) => { try { return await fn(...a); } catch (e) { console.error(e); toast("Problem: " + e.message, 5000); } }; }
function ask(title, fields) {           // small form dialog: fields [{id,label,type,value,options}]
  return new Promise(res => {
    $("#dlg-title").textContent = title;
    const b = $("#dlg-body"); b.innerHTML = "";
    for (const f of fields) {
      const l = el("label", {}, `<span>${f.label}</span>`);
      let inp;
      if (f.options) { inp = el("select"); for (const o of f.options) inp.append(el("option", { value: o }, o)); }
      else inp = el("input", { type: f.type || "text" });
      inp.value = f.value ?? ""; inp.id = "f-" + f.id; l.append(inp); b.append(l);
    }
    $("#dlg").classList.remove("hidden");
    const done = ok => { $("#dlg").classList.add("hidden"); $("#dlg-ok").onclick = $("#dlg-cancel").onclick = null;
      if (!ok) return res(null); const v = {}; for (const f of fields) v[f.id] = $("#f-" + f.id).value; res(v); };
    $("#dlg-ok").onclick = () => done(true); $("#dlg-cancel").onclick = () => done(false);
  });
}
function download(name, data, mime) {
  const blob = data instanceof Blob ? data : new Blob([data], { type: mime });
  const a = el("a", { href: URL.createObjectURL(blob), download: name }); document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}
const b64ToBytes = b => Uint8Array.from(atob(b), c => c.charCodeAt(0));
const fmtTime = s => { s = Math.max(0, s || 0); return Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2, "0"); };
function pickFile(accept, multiple = false) {
  return new Promise(res => { const f = $("#file-in"); f.accept = accept; f.multiple = multiple; f.value = ""; f.onchange = () => res([...f.files]); f.click(); });
}
const setDirty = () => { S.dirty = true; document.title = "* Ingoma Studio"; };

/* ===================================================================== AUDIO ENGINE */
const A = {
  ctx: null, master: null, limiter: null, analyser: null, reverbIn: null, delayIn: null, tracks: [],
  init() {
    if (this.ctx) return;
    const c = this.ctx = new (window.AudioContext || window.webkitAudioContext)({ latencyHint: "interactive" });
    this.master = c.createGain();
    this.limiter = c.createDynamicsCompressor();          // fast, hard compressor used as a safety limiter
    Object.assign(this.limiter, {}); this.limiter.threshold.value = -2; this.limiter.knee.value = 0; this.limiter.ratio.value = 20;
    this.limiter.attack.value = 0.002; this.limiter.release.value = 0.08;
    this.analyser = c.createAnalyser(); this.analyser.fftSize = 2048;
    this.master.connect(this.limiter).connect(this.analyser).connect(c.destination);
    this.streamDest = c.createMediaStreamDestination(); this.analyser.connect(this.streamDest);   // for recording the DJ mix
    // shared effect buses: a convolution reverb (impulse = decaying noise) and a ping-pong delay
    this.reverbIn = c.createGain(); const conv = c.createConvolver(); conv.buffer = this.impulse(2.2);
    this.reverbIn.connect(conv).connect(this.master);
    this.delayIn = c.createGain();
    const dl = c.createDelay(2), dr = c.createDelay(2), fb = c.createGain(), merge = c.createChannelMerger(2);
    fb.gain.value = 0.4; this.delayNodes = [dl, dr];
    this.delayIn.connect(dl); dl.connect(dr); dr.connect(fb).connect(dl); dl.connect(merge, 0, 0); dr.connect(merge, 0, 1); merge.connect(this.master);
    this.buildMixer();
  },
  impulse(sec) {
    const n = Math.floor(sec * this.ctx.sampleRate), b = this.ctx.createBuffer(2, n, this.ctx.sampleRate);
    for (let ch = 0; ch < 2; ch++) { const d = b.getChannelData(ch); for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / n, 3) * 0.6; }
    return b;
  },
  buildMixer() {                                        // one chain per mixer track: in -> EQ -> comp -> pan -> fader
    if (!this.ctx || !S.project) return;
    for (const t of this.tracks) { try { t.out.disconnect(); } catch (e) {} }
    const c = this.ctx;
    this.tracks = S.project.mixer.map((m, i) => {
      if (i === 0) return { input: this.master, out: this.master };
      const input = c.createGain(), lo = c.createBiquadFilter(), mid = c.createBiquadFilter(), hi = c.createBiquadFilter();
      lo.type = "lowshelf"; lo.frequency.value = 250; mid.type = "peaking"; mid.frequency.value = 1200; mid.Q.value = 0.8; hi.type = "highshelf"; hi.frequency.value = 4000;
      const comp = c.createDynamicsCompressor(), pan = c.createStereoPanner(), fader = c.createGain(), rv = c.createGain(), dy = c.createGain(), meter = c.createAnalyser();
      comp.threshold.value = -16; comp.ratio.value = 3.5;
      meter.fftSize = 512;
      input.connect(lo).connect(mid).connect(hi);
      const t = { input, lo, mid, hi, comp, pan, fader, rv, dy, meter, out: fader };
      fader.connect(this.master); fader.connect(rv).connect(this.reverbIn); fader.connect(dy).connect(this.delayIn); fader.connect(meter);
      this.routeComp(t, m.comp);
      return t;
    });
    this.applyMixer();
  },
  routeComp(t, on) { try { t.hi.disconnect(); t.comp.disconnect(); } catch (e) {} if (on) t.hi.connect(t.comp).connect(t.pan); else t.hi.connect(t.pan); t.pan.connect(t.fader); },
  applyMixer() {
    if (!this.ctx) return;
    const mx = S.project.mixer, anySolo = mx.slice(1).some(m => m.solo);
    this.master.gain.value = mx[0].vol;
    mx.forEach((m, i) => {
      if (!i) return; const t = this.tracks[i]; if (!t) return;
      const on = !m.mute && (!anySolo || m.solo);
      t.lo.gain.value = m.eq[0]; t.mid.gain.value = m.eq[1]; t.hi.gain.value = m.eq[2];
      t.pan.pan.value = m.pan; t.fader.gain.value = on ? m.vol : 0; t.rv.gain.value = m.reverb; t.dy.gain.value = m.delay;
    });
    const sps = 60 / S.project.bpm / 4; for (const d of this.delayNodes) d.delayTime.value = sps * 3;   // dotted-eighth echo
  },
  dest(mixerIndex) { const t = this.tracks[clamp(mixerIndex | 0, 0, this.tracks.length - 1)]; return t ? t.input : this.master; },
  level(an) { const d = new Float32Array(an.fftSize); an.getFloatTimeDomainData(d); let p = 0; for (const v of d) p = Math.max(p, Math.abs(v)); return p; },
  async decode(arrayBuf) { this.init(); return await this.ctx.decodeAudioData(arrayBuf); },
  async bufferFor(hash) {                              // decoded audio by hash, cached
    if (!S.buffers[hash]) S.buffers[hash] = await this.decode(await (await fetch("obj/" + hash)).arrayBuffer());
    return S.buffers[hash];
  },
};

/* ===================================================================== INSTRUMENTS (live) */
const PRESETS = {   // the same numbers as ingoma/instruments.py
  Lead: { w1: "sawtooth", w2: "sawtooth", det: 9, mix2: .5, oct2: 0, a: .005, d: .2, s: .6, r: .25, cut: 3000, res: .3, env: 2500, gain: .35 },
  Pad: { w1: "sawtooth", w2: "sawtooth", det: 14, mix2: .5, oct2: 0, a: .4, d: .5, s: .8, r: .9, cut: 1500, res: .3, env: 800, gain: .25 },
  Bass: { w1: "square", w2: "sawtooth", det: 4, mix2: .5, oct2: -1, a: .003, d: .18, s: .5, r: .1, cut: 600, res: .45, env: 1800, gain: .35 },
  "808": { w1: "sine", w2: "sine", det: 0, mix2: 0, oct2: 0, a: .002, d: 1.2, s: 0, r: .3, cut: 8000, res: .3, env: 0, gain: .55, glide: 7, drive: 2.5 },
  Pluck: { w1: "sawtooth", w2: "square", det: 9, mix2: .5, oct2: 0, a: .001, d: .25, s: 0, r: .2, cut: 900, res: .4, env: 5000, gain: .35 },
  Keys: { w1: "triangle", w2: "sine", det: 9, mix2: .3, oct2: 1, a: .004, d: .6, s: .3, r: .35, cut: 4000, res: .3, env: 1500, gain: .35 },
};
const P61 = ["Grand piano", "Bright piano", "Electric piano", "Organ", "Strings", "Inanga"];
const DRUMS = ["kick", "snare", "clap", "hat", "openhat", "tom", "rim", "shaker"];
const midiHz = m => 440 * Math.pow(2, (m - 69) / 12);
let driveCurve = null;
const I = {
  drum(name, t, vel, dest) {
    const b = S.sounds[name]; if (!b) return;
    const s = A.ctx.createBufferSource(), g = A.ctx.createGain(); s.buffer = b; g.gain.value = vel;
    s.connect(g).connect(dest); s.start(t);
  },
  synth(preset, key, t, len, vel, dest) {
    const p = PRESETS[preset] || PRESETS.Lead, c = A.ctx, f = midiHz(key);
    const o1 = c.createOscillator(), o2 = c.createOscillator(), g1 = c.createGain(), g2 = c.createGain(), lp = c.createBiquadFilter(), amp = c.createGain();
    o1.type = p.w1; o2.type = p.w2; o2.detune.value = p.det + 1200 * p.oct2;
    if (p.glide) { o1.frequency.setValueAtTime(f * Math.pow(2, p.glide / 12), t); o1.frequency.setTargetAtTime(f, t, 1 / 30); } else o1.frequency.value = f;
    o2.frequency.value = f;
    g1.gain.value = 1 - p.mix2; g2.gain.value = p.mix2;
    lp.type = "lowpass"; lp.Q.value = 0.7 + 4 * p.res;
    const peakCut = Math.min(16000, p.cut + p.env), susCut = Math.min(16000, p.cut + p.env * p.s);
    lp.frequency.setValueAtTime(p.cut, t); lp.frequency.linearRampToValueAtTime(peakCut, t + p.a); lp.frequency.setTargetAtTime(susCut, t + p.a, p.d / 4);
    const top = vel * p.gain, end = t + Math.max(len, p.a);
    amp.gain.setValueAtTime(0, t); amp.gain.linearRampToValueAtTime(top, t + p.a);       // attack
    amp.gain.setTargetAtTime(top * p.s, t + p.a, p.d / 4);                                // decay to sustain
    amp.gain.setTargetAtTime(0, end, p.r / 4);                                            // release
    o1.connect(g1).connect(lp); o2.connect(g2).connect(lp);
    let last = lp;
    if (p.drive) { if (!driveCurve) { driveCurve = new Float32Array(1024); for (let i = 0; i < 1024; i++) { const x = i / 511.5 - 1; driveCurve[i] = Math.tanh(x * 3.5) / Math.tanh(3.5); } }
      const ws = c.createWaveShaper(); ws.curve = driveCurve; lp.connect(ws); last = ws; }
    last.connect(amp).connect(dest);
    const stop = end + p.r * 1.5 + 0.05;
    o1.start(t); o2.start(t); o1.stop(stop); o2.stop(stop);
  },
  p61(patch, key, t, len, vel, dest) {
    // the P61 voices, simplified for live playing: additive partials (piano, organ), FM (electric piano),
    // detuned saws (strings) and a Karplus-Strong-like burst (inanga). The exported WAV uses the full models.
    const c = A.ctx, f = midiHz(key), amp = c.createGain(), end = t + len;
    amp.connect(dest);
    if (patch === 2) {                                   // electric piano: 2-operator FM
      const car = c.createOscillator(), mod = c.createOscillator(), mg = c.createGain();
      car.frequency.value = f; mod.frequency.value = f;
      mg.gain.setValueAtTime(f * (0.6 + 3 * vel), t); mg.gain.setTargetAtTime(f * 0.25, t, 0.35);
      mod.connect(mg).connect(car.frequency); car.connect(amp);
      amp.gain.setValueAtTime(0.3 * (0.3 + vel), t); amp.gain.setTargetAtTime(0, t, 2.6 * Math.pow(2, -(key - 60) / 24)); amp.gain.setTargetAtTime(0, end, 0.08);
      car.start(t); mod.start(t); car.stop(end + 1); mod.stop(end + 1); return;
    }
    if (patch === 4) {                                   // strings
      for (const d of [-6, 6]) { const o = c.createOscillator(); o.type = "sawtooth"; o.frequency.value = f; o.detune.value = d; const lp = c.createBiquadFilter(); lp.frequency.value = 2000 + 3000 * vel; o.connect(lp).connect(amp); o.start(t); o.stop(end + 0.6); }
      amp.gain.setValueAtTime(0, t); amp.gain.linearRampToValueAtTime(0.08, t + 0.25); amp.gain.setTargetAtTime(0, end, 0.15); return;
    }
    const ratios = patch === 3 ? [0.5, 1, 1.5, 2, 3, 4, 5, 8] : [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
    const amps = patch === 3 ? [.55, 1, .45, .6, .3, .35, .15, .2] : ratios.map(k => (Math.abs(Math.sin(Math.PI * k / 8)) + 0.15) / Math.pow(k, patch === 1 ? 0.8 : 1.15));
    const B = 3e-4 * Math.pow(2, (key - 60) / 19);
    const real = new Float32Array(1), imag = new Float32Array(1);
    ratios.forEach((r, i) => {
      const fk = patch === 3 ? r * f : r * f * Math.sqrt(1 + B * r * r); if (fk > 15000) return;
      const o = c.createOscillator(), g = c.createGain(); o.frequency.value = fk;
      const a = amps[i] * (patch === 3 ? 0.06 : 0.22 * (0.25 + vel * vel));
      g.gain.setValueAtTime(a, t);
      if (patch === 3) g.gain.setTargetAtTime(0, end, 0.02);
      else if (patch === 5) g.gain.setTargetAtTime(0, t, 1.5 / (1 + i * 0.6));
      else { const t2 = 8 * Math.pow(2, -(key - 36) / 18); g.gain.setTargetAtTime(a * 0.3, t, 0.22 * t2 / (1 + 0.25 * i)); g.gain.setTargetAtTime(0, end, 0.12); }
      o.connect(g).connect(amp); o.start(t); o.stop(end + (patch === 5 ? 3 : 1.5));
    });
    amp.gain.value = 1;
  },
  async sample(hash, semis, t, len, vel, dest) {
    const b = S.buffers[hash]; if (!b) { A.bufferFor(hash); return; }
    const s = A.ctx.createBufferSource(), g = A.ctx.createGain(); s.buffer = b; s.playbackRate.value = Math.pow(2, semis / 12);
    g.gain.setValueAtTime(vel, t); g.gain.setTargetAtTime(0, t + len + 1, 0.02);
    s.connect(g).connect(dest); s.start(t); s.stop(t + len + 1.2);
  },
  play(ch, key, t, len, vel) {
    const c = S.project.channels[ch], dest = A.dest(c.mixer), g = A.ctx.createGain(), pan = A.ctx.createStereoPanner();
    g.gain.value = c.vol; pan.pan.value = c.pan; g.connect(pan).connect(dest);
    if (c.type === "drum") this.drum(c.drum, t, vel, g);
    else if (c.type === "synth") this.synth(c.preset, key, t, len, vel, g);
    else if (c.type === "p61") this.p61(c.patch | 0, key, t, len, vel, g);
    else if (c.type === "sample" && c.sample) this.sample(c.sample, key - c.root, t, len, vel, g);
  },
};

/* ===================================================================== SEQUENCER */
// Classic Web Audio "look-ahead" scheduler: a timer wakes every 25 ms and schedules every
// note that starts in the next 120 ms at its exact time on the audio clock.
const Seq = {
  playing: false, start: 0, events: [], next: 0, loopLen: 0, timer: null, sources: [], onBar: null, step: -1,
  sps() { return 60 / S.project.bpm / 4; },
  build(songMode) {                                    // every note of the song (or of the current pattern) with its time
    const p = S.project, sps = this.sps(), ev = [];
    const addPattern = (pi, startSec, steps) => {
      const pt = p.patterns[pi]; if (!pt) return;
      for (let s0 = 0; s0 < steps; s0 += pt.length) {
        const base = startSec + s0 * sps;
        p.channels.forEach((c, ch) => {
          (pt.steps[ch] || []).forEach((v, s) => { if (v > 0 && s0 + s < steps) ev.push({ t: base + s * sps + (s % 2 ? p.swing * sps : 0), ch, key: c.root, len: sps * 0.9, vel: v }); });
          for (const n of (pt.notes[ch] || [])) if (s0 + n.start < steps) ev.push({ t: base + n.start * sps, ch, key: n.key, len: n.len * sps, vel: n.vel });
        });
      }
    };
    if (songMode) { for (const c of p.playlist) if (c.type === "pattern") addPattern(c.pattern, c.start * 16 * sps, Math.round(c.length * 16)); this.loopLen = 0; }
    else { const pt = p.patterns[S.pattern]; addPattern(S.pattern, 0, pt.length); this.loopLen = pt.length * sps; }
    ev.sort((a, b) => a.t - b.t);
    this.events = ev;
  },
  async play(fromBar = 0, songMode = $("#t-song").checked) {
    A.init(); await A.ctx.resume();
    this.stop(); this.build(songMode);
    this.songMode = songMode;
    const spb = this.sps() * 16;
    this.offset = songMode ? fromBar * spb : 0;
    this.start = A.ctx.currentTime + 0.08 - this.offset;
    this.next = this.events.findIndex(e => e.t >= this.offset); if (this.next < 0) this.next = this.events.length;
    this.cycle = 0; this.playing = true;
    if (songMode) for (const c of S.project.playlist) if (c.type === "audio" && c.hash) this.startClip(c, spb);
    this.timer = setInterval(() => this.tick(), 25);
    $("#t-play").classList.add("on");
    this.tick();
  },
  async startClip(c, spb) {                            // recorded audio on the playlist
    const b = await A.bufferFor(c.hash); if (!this.playing) return;
    const at = this.start + c.start * spb, now = A.ctx.currentTime, len = c.length * spb;
    let off = c.offset, when = at;
    if (at < now) { off += now - at; when = now; }
    if (off >= c.offset + len || off >= b.duration) return;
    const s = A.ctx.createBufferSource(), g = A.ctx.createGain(); s.buffer = b; g.gain.value = c.gain ?? 1;
    s.connect(g).connect(A.dest(c.mixer)); s.start(when, off, Math.max(0, c.offset + len - off)); this.sources.push(s);
  },
  tick() {
    if (!this.playing) return;
    const ahead = A.ctx.currentTime + 0.12;
    for (;;) {
      if (this.next >= this.events.length) {
        if (this.loopLen) { this.cycle++; this.start += this.loopLen; this.next = 0; if (!this.events.length) break; continue; }
        break;
      }
      const e = this.events[this.next], when = this.start + e.t;
      if (when > ahead) break;
      if (when >= A.ctx.currentTime - 0.01) I.play(e.ch, e.key, when, e.len, e.vel);
      this.next++;
    }
    if (this.songMode && this.next >= this.events.length && this.pos() > lengthBars() * this.sps() * 16 + 1.5) this.stop();
  },
  pos() { return this.playing ? A.ctx.currentTime - this.start : 0; },   // seconds into the song (or the loop)
  stop() {
    this.playing = false; clearInterval(this.timer);
    for (const s of this.sources) try { s.stop(); } catch (e) {}
    this.sources = []; $("#t-play").classList.remove("on");
  },
};
const lengthBars = () => Math.max(0, ...S.project.playlist.map(c => c.start + c.length));

/* ===================================================================== STUDIO: browser + rack */
function newChannel(type, value) {
  const p = S.project;
  const base = { name: "Channel", type, drum: "kick", preset: "Lead", sample: "", patch: 0, root: 60, mixer: 1, vol: 0.8, pan: 0 };
  if (type === "drum") Object.assign(base, { name: value[0].toUpperCase() + value.slice(1), drum: value, mixer: 1 });
  if (type === "synth") Object.assign(base, { name: value, preset: value, mixer: Math.min(p.mixer.length - 1, 4) });
  if (type === "p61") Object.assign(base, { name: P61[value], patch: value, mixer: Math.min(p.mixer.length - 1, 3) });
  if (type === "sample") { const it = S.library.find(x => x.hash === value); Object.assign(base, { name: (it ? it.name : "Sample").replace(/\.\w+$/, "").slice(0, 16), sample: value, mixer: Math.min(p.mixer.length - 1, 5) }); A.bufferFor(value); }
  p.channels.push(base);
  for (const pt of p.patterns) { pt.steps.push(new Array(pt.length).fill(0)); pt.notes.push([]); }
  S.chan = p.channels.length - 1; setDirty(); drawStudio();
}
function drawBrowser() {
  const mk = (box, label, fn) => { const b = el("button", { class: "item" }, label); b.onclick = guard(fn); $(box).append(b); };
  for (const id of ["#br-drums", "#br-synth", "#br-p61", "#br-samples"]) $(id).innerHTML = "";
  DRUMS.forEach(d => mk("#br-drums", "+ " + d, () => newChannel("drum", d)));
  Object.keys(PRESETS).forEach(n => mk("#br-synth", "+ " + n, () => newChannel("synth", n)));
  P61.forEach((n, i) => mk("#br-p61", "+ " + n, () => newChannel("p61", i)));
  S.library.filter(x => x.mime.startsWith("audio")).slice(0, 30).forEach(x => mk("#br-samples", "+ " + x.name.slice(0, 22), () => newChannel("sample", x.hash)));
}
function drawRack() {
  const p = S.project, pt = p.patterns[S.pattern], box = $("#rack-rows"); box.innerHTML = "";
  const ps = $("#pat-select"); ps.innerHTML = ""; p.patterns.forEach((q, i) => ps.append(el("option", { value: i }, q.name))); ps.value = S.pattern;
  $("#pat-len").value = pt.length; $("#swing").value = p.swing;
  p.channels.forEach((c, ch) => {
    const row = el("div", { class: "row" });
    const led = el("button", { class: "led" + (c.vol > 0 ? "" : " off"), title: "Mute / unmute" });
    led.onclick = () => { c._v = c.vol > 0 ? c.vol : (c._v || 0.8); c.vol = c.vol > 0 ? 0 : c._v; setDirty(); drawRack(); };
    const name = el("button", { class: "cname" + (ch === S.chan ? " sel" : ""), title: c.type + " - click to select, double-click to rename, right-click to delete" }, c.name);
    name.onclick = () => { S.chan = ch; preview(ch); drawRack(); drawRoll(); };
    name.ondblclick = async () => { const v = await ask("Channel", [{ id: "n", label: "Name", value: c.name }, { id: "m", label: "Mixer track", type: "number", value: c.mixer }, { id: "r", label: "Root note (MIDI)", type: "number", value: c.root }]);
      if (v) { c.name = v.n; c.mixer = clamp(+v.m, 0, p.mixer.length - 1); c.root = +v.r; setDirty(); drawStudio(); } };
    name.oncontextmenu = e => { e.preventDefault(); if (p.channels.length > 1 && confirm("Delete channel " + c.name + "?")) { p.channels.splice(ch, 1); for (const q of p.patterns) { q.steps.splice(ch, 1); q.notes.splice(ch, 1); } S.chan = 0; setDirty(); drawStudio(); } };
    const vol = el("input", { type: "range", min: 0, max: 1, step: 0.01, title: "Volume" }); vol.value = c.vol; vol.oninput = () => { c.vol = +vol.value; setDirty(); };
    const steps = el("div", { class: "steps" });
    const melodic = c.type !== "drum" && (pt.notes[ch] || []).length;
    for (let s = 0; s < pt.length; s++) {
      const b = el("button", { class: "step" + (Math.floor(s / 4) % 2 ? " b4" : "") + (pt.steps[ch][s] > 0 ? " on" : ""), "data-s": s });
      b.style.opacity = pt.steps[ch][s] > 0 ? 0.45 + 0.55 * pt.steps[ch][s] : "";
      b.onclick = e => { pt.steps[ch][s] = pt.steps[ch][s] > 0 ? 0 : (e.shiftKey ? 0.5 : 1); if (pt.steps[ch][s]) preview(ch); setDirty(); drawRack(); };
      steps.append(b);
    }
    if (melodic) steps.title = "This channel also has piano-roll notes";
    row.append(led, name, vol, steps);
    box.append(row);
  });
}
function preview(ch) { A.init(); A.ctx.resume(); const c = S.project.channels[ch]; I.play(ch, c.type === "drum" ? c.root : 60, A.ctx.currentTime + 0.01, 0.3, 0.8); }

/* ---------------------------------------------------------------- piano roll */
const PR = { low: 36, high: 84, cw: 18, rh: 11, drag: null };
function drawRoll() {
  const p = S.project, pt = p.patterns[S.pattern], ch = S.chan, c = p.channels[ch], cv = $("#pr-canvas");
  $("#pr-chan").textContent = c ? `${c.name} (${c.type})` : "-";
  const rows = PR.high - PR.low + 1, W = 34 + pt.length * PR.cw, H = rows * PR.rh;
  cv.width = W; cv.height = H;
  const g = cv.getContext("2d");
  for (let k = PR.high; k >= PR.low; k--) {
    const y = (PR.high - k) * PR.rh, black = [1, 3, 6, 8, 10].includes(k % 12);
    g.fillStyle = black ? "#120e0b" : "#1c1612"; g.fillRect(34, y, W, PR.rh);
    g.fillStyle = black ? "#222" : "#ddd"; g.fillRect(0, y, 32, PR.rh - 1);
    if (k % 12 === 0) { g.fillStyle = "#14100c"; g.font = "9px sans-serif"; g.fillText("C" + (k / 12 - 1), 3, y + PR.rh - 2); }
  }
  for (let s = 0; s <= pt.length; s++) { g.fillStyle = s % 16 === 0 ? "#6a5a4a" : s % 4 === 0 ? "#3d3229" : "#28201a"; g.fillRect(34 + s * PR.cw, 0, 1, H); }
  if (!c) return;
  for (const n of pt.notes[ch] || []) {
    const x = 34 + n.start * PR.cw, y = (PR.high - n.key) * PR.rh;
    g.fillStyle = `rgba(247,127,0,${0.45 + 0.55 * n.vel})`; g.fillRect(x + 1, y + 1, n.len * PR.cw - 2, PR.rh - 2);
    g.fillStyle = "#f5b800"; g.fillRect(x + n.len * PR.cw - 4, y + 1, 3, PR.rh - 2);
  }
  if (Seq.playing && !Seq.songMode) { const s = (Seq.pos() / Seq.sps()) % pt.length; g.fillStyle = "#3a86ff"; g.fillRect(34 + s * PR.cw, 0, 2, H); }
}
function rollEvent(e) {
  const pt = S.project.patterns[S.pattern], ch = S.chan, cv = $("#pr-canvas"), r = cv.getBoundingClientRect();
  const x = e.clientX - r.left - 34, y = e.clientY - r.top;
  return { pt, ch, step: x / PR.cw, key: PR.high - Math.floor(y / PR.rh) };
}
function rollHit(pt, ch, step, key) { return (pt.notes[ch] || []).findIndex(n => n.key === key && step >= n.start && step < n.start + n.len); }

/* ---------------------------------------------------------------- playlist */
const PL = { bar: 46, lane: 34, lanes: 6, drag: null };
const COLORS = ["#e63946", "#f77f00", "#f5b800", "#2a9d8f", "#3a86ff", "#9b5de5"];
function drawPlaylist() {
  const p = S.project, cv = $("#pl-canvas");
  const bars = Math.max(16, Math.ceil(lengthBars()) + 4), lanes = Math.max(PL.lanes, 1 + Math.max(0, ...p.playlist.map(c => c.lane)));
  cv.width = 70 + bars * PL.bar; cv.height = 18 + lanes * PL.lane;
  const g = cv.getContext("2d");
  g.fillStyle = "#17120e"; g.fillRect(0, 0, cv.width, cv.height);
  g.font = "10px sans-serif";
  for (let b = 0; b <= bars; b++) { const x = 70 + b * PL.bar; g.fillStyle = b % 4 ? "#2a221b" : "#4a3d31"; g.fillRect(x, 0, 1, cv.height); if (b < bars) { g.fillStyle = "#a89b8a"; g.fillText(b + 1, x + 3, 12); } }
  for (let l = 0; l < lanes; l++) { const y = 18 + l * PL.lane; g.fillStyle = l % 2 ? "#1b1511" : "#1e1814"; g.fillRect(70, y, cv.width, PL.lane); g.fillStyle = "#a89b8a"; g.fillText("Track " + (l + 1), 6, y + 20); }
  for (const c of p.playlist) {
    const x = 70 + c.start * PL.bar, y = 18 + c.lane * PL.lane, w = c.length * PL.bar;
    const col = c.type === "audio" ? "#3a86ff" : COLORS[c.pattern % COLORS.length];
    g.fillStyle = col + "55"; g.fillRect(x + 1, y + 2, w - 2, PL.lane - 4);
    g.fillStyle = col; g.fillRect(x + 1, y + 2, w - 2, 12);
    g.fillStyle = "#14100c"; g.fillText(c.type === "audio" ? (libName(c.hash) || "audio") : (p.patterns[c.pattern] || {}).name || "?", x + 4, y + 12);
    if (c.type === "audio") { const it = S.library.find(q => q.hash === c.hash); if (it && it.wave) drawWave(g, it.wave, x + 1, y + 15, w - 2, PL.lane - 18, col, c.offset / (it.duration || 1), (c.length * 16 * Seq.sps()) / (it.duration || 1)); }
  }
  if (Seq.playing && Seq.songMode) { const x = 70 + Seq.pos() / (Seq.sps() * 16) * PL.bar; g.fillStyle = "#f5b800"; g.fillRect(x, 0, 2, cv.height); }
}
function drawWave(g, wave, x, y, w, h, col, from = 0, frac = 1) {
  g.fillStyle = col; const n = wave.length;
  for (let i = 0; i < w; i++) { const k = Math.floor((from + frac * i / w) * n); if (k < 0 || k >= n) continue; const a = wave[k] * h / 2; g.fillRect(x + i, y + h / 2 - a, 1, Math.max(1, 2 * a)); }
}
const libName = h => { const it = S.library.find(q => q.hash === h); return it ? it.name : ""; };
function plEvent(e) { const r = $("#pl-canvas").getBoundingClientRect(); return { bar: (e.clientX - r.left - 70) / PL.bar, lane: Math.floor((e.clientY - r.top - 18) / PL.lane) }; }
function plHit(bar, lane) { return S.project.playlist.findIndex(c => c.lane === lane && bar >= c.start && bar < c.start + c.length); }

/* ---------------------------------------------------------------- mixer */
function drawMixer() {
  const p = S.project, box = $("#mx-strips"); box.innerHTML = "";
  p.mixer.forEach((m, i) => {
    const s = el("div", { class: "strip" + (i ? "" : " master") });
    const nm = el("div", { class: "nm", title: "double-click to rename" }, m.name);
    nm.ondblclick = async () => { const v = await ask("Mixer track", [{ id: "n", label: "Name", value: m.name }]); if (v) { m.name = v.n; drawMixer(); } };
    s.append(nm);
    const knob = (label, key, min, max, step, idx) => {
      const l = el("label", {}, label), r = el("input", { type: "range", min, max, step });
      r.value = idx === undefined ? m[key] : m[key][idx];
      r.oninput = () => { if (idx === undefined) m[key] = +r.value; else m[key][idx] = +r.value; A.applyMixer(); setDirty(); };
      r.ondblclick = () => { r.value = key === "vol" ? 0.8 : 0; r.oninput(); };
      l.append(r); s.append(l);
    };
    if (i) { knob("Hi", "eq", -24, 12, 0.5, 2); knob("Mid", "eq", -24, 12, 0.5, 1); knob("Lo", "eq", -24, 12, 0.5, 0); knob("Rev", "reverb", 0, 1, 0.01); knob("Dly", "delay", 0, 1, 0.01); knob("Pan", "pan", -1, 1, 0.01); }
    knob("Vol", "vol", 0, 1.2, 0.01);
    if (i) {
      const ms = el("div", { class: "ms" });
      for (const [k, t, cls] of [["mute", "M", "m"], ["solo", "S", "s"], ["comp", "C", "c"]]) {
        const b = el("button", { class: cls + (m[k] ? " on" : ""), title: { mute: "Mute", solo: "Solo", comp: "Compressor" }[k] }, t);
        b.onclick = () => { m[k] = !m[k]; if (k === "comp" && A.tracks[i]) A.routeComp(A.tracks[i], m.comp); A.applyMixer(); setDirty(); drawMixer(); };
        ms.append(b);
      }
      s.append(ms);
    }
    const mt = el("canvas", { width: 90, height: 8, "data-i": i }); s.append(mt);
    box.append(s);
  });
}
function drawStudio() { drawRack(); drawRoll(); drawPlaylist(); drawMixer(); drawBrowser(); fillRecTracks(); }

/* ===================================================================== DJ DECKS */
// Each deck is an <audio> or <video> element routed through Web Audio:
// element -> gain -> EQ (low shelf, peak, high shelf) -> filter -> volume -> crossfader -> master
// "Key lock" is the browser's preservesPitch: tempo changes without pitch change.
class Deck {
  constructor(id, color) {
    this.id = id; this.color = color; this.item = null; this.info = null; this.cues = Array(8).fill(null); this.loop = null; this.cuePoint = 0;
    const root = $("#deck" + id);
    root.innerHTML = `
      <div class="dhead"><div class="dtitle">Deck ${id}: drop a track here</div><div class="dinfo">--- BPM</div></div>
      <canvas class="zoom"></canvas><canvas class="over"></canvas>
      <div class="dbody"><div class="dleft">
        <video playsinline></video>
        <div class="tbtns"><button class="play">&#9654;</button><button class="cue">CUE</button><button class="sync">SYNC</button>
          <button class="kl on" title="Key lock: change tempo, keep pitch">KEY</button><button class="jb">&laquo;4</button><button class="jf">4&raquo;</button>
          <button class="nb" title="Nudge back">&minus;</button><button class="nf" title="Nudge forward">+</button><button class="load">Load&hellip;</button></div>
        <div class="pads">${[1,2,3,4,5,6,7,8].map(n => `<button data-c="${n - 1}">${n}</button>`).join("")}</div>
        <div class="loops">${[0.5, 1, 2, 4, 8, 16].map(b => `<button data-l="${b}">${b < 1 ? "&frac12;" : b}</button>`).join("")}<button data-l="0">off</button></div>
      </div><div class="dright">
        <div class="knob">Gain<input class="k-gain" type="range" min="0" max="2" step="0.01" value="1"></div>
        <div class="knob">Hi<input class="k-hi" type="range" min="-26" max="6" step="0.5" value="0"></div>
        <div class="knob">Mid<input class="k-mid" type="range" min="-26" max="6" step="0.5" value="0"></div>
        <div class="knob">Low<input class="k-lo" type="range" min="-26" max="6" step="0.5" value="0"></div>
        <div class="knob">Filter<input class="k-flt" type="range" min="-1" max="1" step="0.01" value="0"></div>
        <div class="knob">Volume<input class="k-vol" type="range" min="0" max="1" step="0.01" value="1"></div>
        <div class="knob">Pitch<input class="k-pitch" type="range" min="-16" max="16" step="0.05" value="0"></div>
        <div class="knob"><span class="pv">0.00 %</span><button class="p0">reset</button></div>
        <div class="knob">Range<select class="prange"><option>8</option><option selected>16</option><option>50</option></select></div>
        <div class="knob">BPM<span><button class="half" title="Tempo detected twice too fast">/2</button> <button class="dbl" title="Tempo detected twice too slow">&times;2</button></span></div>
      </div></div>`;
    this.root = root; this.media = root.querySelector("video"); this.zoom = root.querySelector(".zoom"); this.over = root.querySelector(".over");
    this.media.preservesPitch = true; this.media.crossOrigin = "anonymous";
    const q = s => root.querySelector(s);
    q(".play").onclick = () => this.toggle();
    q(".cue").onclick = () => this.cue();
    q(".sync").onclick = () => this.sync(this.other());
    q(".kl").onclick = e => { this.media.preservesPitch = !this.media.preservesPitch; e.target.classList.toggle("on", this.media.preservesPitch); };
    q(".jb").onclick = () => this.jump(-4); q(".jf").onclick = () => this.jump(4);
    q(".nb").onclick = () => this.nudge(-0.02); q(".nf").onclick = () => this.nudge(0.02);
    q(".load").onclick = guard(async () => { const [f] = await pickFile("audio/*,video/*"); if (f) { const it = await addMedia(f); this.load(it); } });
    root.querySelectorAll(".pads button").forEach(b => { b.onclick = e => this.hotCue(+b.dataset.c, e.shiftKey); });
    root.querySelectorAll(".loops button").forEach(b => { b.onclick = () => this.setLoop(+b.dataset.l); });
    this.k = { gain: q(".k-gain"), hi: q(".k-hi"), mid: q(".k-mid"), lo: q(".k-lo"), flt: q(".k-flt"), vol: q(".k-vol"), pitch: q(".k-pitch") };
    for (const k in this.k) { this.k[k].oninput = () => this.apply(); this.k[k].ondblclick = () => { this.k[k].value = k === "gain" || k === "vol" ? 1 : 0; this.apply(); }; }
    q(".p0").onclick = () => { this.k.pitch.value = 0; this.apply(); };
    q(".prange").onchange = e => { const r = +e.target.value; this.k.pitch.min = -r; this.k.pitch.max = r; this.apply(); };
    // tempo detectors can report half or double the tempo a person feels (87 or 174): one click fixes it
    q(".half").onclick = () => { if (this.info && this.info.bpm) { this.info.bpm /= 2; drawLibrary(); } };
    q(".dbl").onclick = () => { if (this.info && this.info.bpm) { this.info.bpm *= 2; drawLibrary(); } };
    this.over.onclick = e => { if (!this.media.duration) return; const r = this.over.getBoundingClientRect(); this.media.currentTime = (e.clientX - r.left) / r.width * this.media.duration; };
    root.ondragover = e => e.preventDefault();
    root.ondrop = guard(async e => { e.preventDefault(); const f = e.dataTransfer.files[0]; if (f) this.load(await addMedia(f)); else { const h = e.dataTransfer.getData("text/hash"); if (h) this.load(S.library.find(x => x.hash === h)); } });
  }
  other() { return this.id === "A" ? DJ.b : DJ.a; }
  wire() {                                             // build the audio graph once, when the AudioContext exists
    if (this.src) return;
    A.init(); const c = A.ctx;
    this.src = c.createMediaElementSource(this.media);
    this.gain = c.createGain(); this.lo = c.createBiquadFilter(); this.mid = c.createBiquadFilter(); this.hi = c.createBiquadFilter(); this.flt = c.createBiquadFilter();
    this.vol = c.createGain(); this.xf = c.createGain(); this.meter = c.createAnalyser(); this.meter.fftSize = 512;
    this.lo.type = "lowshelf"; this.lo.frequency.value = 250; this.mid.type = "peaking"; this.mid.frequency.value = 1200; this.mid.Q.value = 0.8; this.hi.type = "highshelf"; this.hi.frequency.value = 4000;
    this.flt.type = "allpass";
    this.src.connect(this.gain).connect(this.lo).connect(this.mid).connect(this.hi).connect(this.flt).connect(this.vol).connect(this.xf).connect(DJ.bus);
    this.vol.connect(this.meter);
    this.apply();
  }
  load(item) {
    if (!item) return;
    this.wire();
    this.item = item; this.info = item; this.cues.fill(null); this.loop = null;
    this.media.src = "obj/" + item.hash;
    this.media.classList.toggle("show", item.mime.startsWith("video"));
    this.root.querySelector(".dtitle").textContent = item.name;
    this.cuePoint = item.firstBeat || 0;
    this.media.onloadedmetadata = () => { this.media.currentTime = this.cuePoint; };
    this.root.querySelectorAll(".pads button").forEach(b => b.classList.remove("set"));
    this.root.querySelectorAll(".loops button").forEach(b => b.classList.remove("on"));
    if (!item.bpm) analyseItem(item).then(() => { this.info = item; });
    drawLibrary();
  }
  rate() { return 1 + this.k.pitch.value / 100; }
  bpm() { return this.info && this.info.bpm ? this.info.bpm * this.rate() : 0; }
  apply() {
    if (!this.src) return;
    this.gain.gain.value = +this.k.gain.value;
    this.hi.gain.value = +this.k.hi.value; this.mid.gain.value = +this.k.mid.value; this.lo.gain.value = +this.k.lo.value;
    const f = +this.k.flt.value;                         // filter knob: left low-pass, right high-pass, centre off
    if (Math.abs(f) < 0.02) this.flt.type = "allpass";
    else if (f < 0) { this.flt.type = "lowpass"; this.flt.frequency.value = 20000 * Math.pow(0.01, -f); this.flt.Q.value = 1.2; }
    else { this.flt.type = "highpass"; this.flt.frequency.value = 20 * Math.pow(300, f); this.flt.Q.value = 1.2; }
    this.vol.gain.value = +this.k.vol.value;
    this.media.playbackRate = this.rate();
    this.root.querySelector(".pv").textContent = (this.k.pitch.value >= 0 ? "+" : "") + (+this.k.pitch.value).toFixed(2) + " %";
  }
  toggle() { if (!this.item) return; A.ctx.resume(); if (this.media.paused) this.media.play(); else this.media.pause(); }
  cue() { if (!this.item) return; if (!this.media.paused) { this.media.pause(); this.media.currentTime = this.cuePoint; } else this.cuePoint = this.media.currentTime; }
  beatLen() { return this.info && this.info.bpm ? 60 / this.info.bpm : 0.5; }       // seconds of track time
  phase() { const x = (this.media.currentTime - (this.info.firstBeat || 0)) / this.beatLen(); return x - Math.floor(x); }
  sync(master) {
    if (!master || !master.item || !this.item || !this.info.bpm || !master.info.bpm) return toast("Both decks need an analysed track to sync");
    // 87 BPM hip-hop can mix with 174 BPM drum and bass: try the master tempo, half and double, keep the closest
    const cands = [0.25, 0.5, 1, 2, 4].map(k => master.bpm() * k);
    const target = cands.reduce((a, b) => Math.abs(Math.log2(b / this.info.bpm)) < Math.abs(Math.log2(a / this.info.bpm)) ? b : a);
    const need = (target / this.info.bpm - 1) * 100, range = +this.k.pitch.max;
    if (Math.abs(need) > range) toast(`Deck ${this.id} would need ${need.toFixed(1)} %: more than the +-${range} % pitch range`);
    this.k.pitch.value = clamp(need, -range, range); this.apply();
    let d = master.phase() - this.phase(); if (d > 0.5) d -= 1; if (d < -0.5) d += 1;
    this.media.currentTime += d * this.beatLen();      // line up the beats
    // a media seek lands a few milliseconds late, so measure again once it has settled and correct the rest
    clearTimeout(this._fine);
    this._fine = setTimeout(() => { let e = master.phase() - this.phase(); if (e > 0.5) e -= 1; if (e < -0.5) e += 1;
      if (Math.abs(e) > 0.005) this.media.currentTime += e * this.beatLen(); }, 400);
  }
  jump(beats) { this.media.currentTime = Math.max(0, this.media.currentTime + beats * this.beatLen()); }
  nudge(frac) {                                        // like pushing the platter: a short speed change
    this.media.playbackRate = this.rate() * (1 + frac * 4);
    clearTimeout(this._n); this._n = setTimeout(() => { this.media.playbackRate = this.rate(); }, 250);
  }
  hotCue(n, clear) {
    const b = this.root.querySelector(`.pads button[data-c="${n}"]`);
    if (clear) { this.cues[n] = null; b.classList.remove("set"); return; }
    if (this.cues[n] === null) { this.cues[n] = this.media.currentTime; b.classList.add("set"); }
    else { this.media.currentTime = this.cues[n]; if (this.media.paused) this.media.play(); }
  }
  setLoop(beats) {
    this.root.querySelectorAll(".loops button").forEach(x => x.classList.toggle("on", +x.dataset.l === beats && beats > 0));
    if (!beats) { this.loop = null; return; }
    const first = this.info.firstBeat || 0, bl = this.beatLen();
    const k = Math.round((this.media.currentTime - first) / bl);   // snap the start to the nearest beat
    this.loop = { a: first + k * bl, b: first + (k + beats) * bl };
  }
  frame() {                                            // called ~60 times a second
    if (this.loop && this.media.currentTime >= this.loop.b) this.media.currentTime -= this.loop.b - this.loop.a;
    this.root.querySelector(".play").classList.toggle("on", !this.media.paused);
    const i = this.info;
    this.root.querySelector(".dinfo").textContent = i ? `${this.bpm() ? this.bpm().toFixed(2) : "---"} BPM  ${i.camelot || ""}  ${fmtTime(this.media.currentTime)} / ${fmtTime(this.media.duration)}` : "--- BPM";
    this.drawWave();
  }
  drawWave() {
    const z = this.zoom, o = this.over;
    for (const c of [z, o]) { const w = c.clientWidth | 0, h = c.clientHeight | 0; if (c.width !== w) c.width = w; if (c.height !== h) c.height = h; }
    const gz = z.getContext("2d"), go = o.getContext("2d");
    gz.fillStyle = "#0d0a08"; gz.fillRect(0, 0, z.width, z.height); go.fillStyle = "#0d0a08"; go.fillRect(0, 0, o.width, o.height);
    const it = this.info; if (!it || !it.wave || !this.media.duration) return;
    const dur = this.media.duration, t = this.media.currentTime, n = it.wave.length;
    // overview: whole track, played part dimmed
    for (let x = 0; x < o.width; x++) { const k = Math.floor(x / o.width * n), a = it.wave[k] * o.height / 2;
      go.fillStyle = x / o.width < t / dur ? "#555" : this.color; go.fillRect(x, o.height / 2 - a, 1, 2 * a + 1); }
    go.fillStyle = "#fff"; go.fillRect(t / dur * o.width, 0, 2, o.height);
    for (const c of this.cues) if (c !== null) { go.fillStyle = "#f77f00"; go.fillRect(c / dur * o.width, 0, 2, 6); }
    // zoomed: 8 seconds around the play head, coloured by bass energy, with the beat grid
    const span = 8, x0 = t - span / 2, pxs = z.width / span, h2 = z.height / 2;
    for (let x = 0; x < z.width; x++) {
      const tt = x0 + x / pxs; if (tt < 0 || tt > dur) continue;
      const k = Math.floor(tt / dur * n), a = it.wave[k] * h2 * 0.95, low = it.waveLow ? it.waveLow[k] : 0;
      gz.fillStyle = low > 0.35 ? "#e63946" : low > 0.15 ? "#f77f00" : this.color;
      gz.fillRect(x, h2 - a, 1, 2 * a + 1);
    }
    if (it.bpm) { const bl = 60 / it.bpm, f = it.firstBeat || 0;
      for (let b = Math.ceil((x0 - f) / bl); f + b * bl < x0 + span; b++) { const x = (f + b * bl - x0) * pxs; gz.fillStyle = b % 4 === 0 ? "#f5b800" : "#ffffff40"; gz.fillRect(x, 0, b % 4 === 0 ? 2 : 1, b % 4 === 0 ? z.height : 10); } }
    if (this.loop) { gz.fillStyle = "#2a9d8f40"; gz.fillRect((this.loop.a - x0) * pxs, 0, (this.loop.b - this.loop.a) * pxs, z.height); }
    gz.fillStyle = "#fff"; gz.fillRect(z.width / 2, 0, 2, z.height);
  }
}
const DJ = {
  a: null, b: null, bus: null, rec: null, chunks: [], auto: false,
  init() {
    this.a = new Deck("A", "#3a86ff"); this.b = new Deck("B", "#e63946");
    $("#dj-xf").oninput = () => this.applyXf(); $("#dj-curve").onchange = () => this.applyXf();
    $("#dj-master").oninput = () => { if (this.bus) this.bus.gain.value = +$("#dj-master").value; };
    $("#dj-video").onclick = () => this.videoOut();
    $("#dj-rec").onclick = guard(() => this.record());
    $("#dj-auto").onclick = () => { this.auto = !this.auto; $("#dj-auto").classList.toggle("on", this.auto); toast(this.auto ? "Auto-mix on: the next track starts 16 beats before the end" : "Auto-mix off"); };
  },
  wire() { if (this.bus) return; A.init(); this.bus = A.ctx.createGain(); this.bus.gain.value = +$("#dj-master").value; this.bus.connect(A.master); },
  applyXf() {
    if (!this.a.src || !this.b.src) return;
    const x = +$("#dj-xf").value, curve = +$("#dj-curve").value;
    let ga, gb;
    if (curve === 0) { ga = Math.cos(x * Math.PI / 2); gb = Math.sin(x * Math.PI / 2); }   // constant power
    else { ga = Math.min(1, (1 - x) * 8); gb = Math.min(1, x * 8); }                      // scratch cut
    this.a.xf.gain.value = ga; this.b.xf.gain.value = gb;
  },
  frame() {
    if (S.room !== "dj") return;
    this.a.frame(); this.b.frame();
    if (this.a.src) { meter($("#vuA"), A.level(this.a.meter)); meter($("#vuB"), this.b.src ? A.level(this.b.meter) : 0); meter($("#vuM"), A.level(A.analyser)); }
    this.videoMix();
    if (this.auto) this.autoStep();
  },
  videoMix() {                                         // the video crossfade: both decks drawn with the crossfader as opacity
    const cv = $("#dj-vmix"), g = cv.getContext("2d"), x = +$("#dj-xf").value;
    g.fillStyle = "#000"; g.fillRect(0, 0, cv.width, cv.height);
    for (const [d, a] of [[this.a, 1 - x], [this.b, x]]) if (d.item && d.item.mime.startsWith("video") && d.media.readyState >= 2) { g.globalAlpha = a; g.drawImage(d.media, 0, 0, cv.width, cv.height); }
    g.globalAlpha = 1;
    if (this.vwin && !this.vwin.closed) { const vc = this.vwin.document.querySelector("canvas"); if (vc) vc.getContext("2d").drawImage(cv, 0, 0, vc.width, vc.height); }
  },
  videoOut() { this.vwin = window.open("", "ingoma-video", "width=960,height=540"); this.vwin.document.body.style.cssText = "margin:0;background:#000"; this.vwin.document.body.innerHTML = '<canvas width="1280" height="720" style="width:100vw;height:100vh;object-fit:contain"></canvas>'; },
  async record() {
    this.wire();
    if (this.rec) { this.rec.stop(); return; }
    this.chunks = []; this.rec = new MediaRecorder(A.streamDest.stream);
    this.rec.ondataavailable = e => this.chunks.push(e.data);
    this.rec.onstop = guard(async () => { $("#dj-rec").classList.remove("on"); const blob = new Blob(this.chunks, { type: this.rec.mimeType }); this.rec = null;
      const f = new File([blob], "DJ mix " + new Date().toLocaleString().replace(/[/:]/g, "-") + ".webm", { type: blob.type }); await addMedia(f); toast("Mix saved to the library"); });
    this.rec.start(); $("#dj-rec").classList.add("on"); toast("Recording the mix - press again to stop");
  },
  autoStep() {                                         // simple auto-DJ: near the end of the playing deck, sync and fade in the other
    const pl = !this.a.media.paused ? this.a : !this.b.media.paused ? this.b : null; if (!pl || !pl.info || !pl.info.bpm) return;
    const nx = pl.other(); if (!nx.item) return;
    const left = (pl.media.duration - pl.media.currentTime) / pl.rate(), fade = 16 * 60 / pl.bpm();
    if (left < fade && nx.media.paused && !this._fading) { nx.media.currentTime = nx.info.firstBeat || 0; nx.media.play(); nx.sync(pl); this._fading = { from: pl, to: nx, t0: performance.now(), len: fade * 1000 }; }
    if (this._fading) { const f = clamp((performance.now() - this._fading.t0) / this._fading.len, 0, 1); $("#dj-xf").value = this._fading.to === this.b ? f : 1 - f; this.applyXf();
      if (f >= 1) { this._fading.from.media.pause(); this._fading = null; } }
  },
};
function meter(cv, level) {
  const g = cv.getContext("2d"), h = cv.height, w = cv.width, v = clamp((20 * Math.log10(level + 1e-6) + 48) / 48, 0, 1);
  g.fillStyle = "#000"; g.fillRect(0, 0, w, h);
  if (w > h) { g.fillStyle = v > 0.9 ? "#e63946" : v > 0.7 ? "#f5b800" : "#2a9d8f"; g.fillRect(0, 0, v * w, h); }
  else { for (let i = 0; i < 24; i++) { const y = h - (i + 1) * h / 24; if (i / 24 < v) { g.fillStyle = i > 20 ? "#e63946" : i > 15 ? "#f5b800" : "#2a9d8f"; g.fillRect(0, y + 1, w, h / 24 - 2); } } }
}

/* ---------------------------------------------------------------- media library */
async function addMedia(file) {
  const buf = await file.arrayBuffer();
  const r = await api(`api/upload?name=${encodeURIComponent(file.name)}&mime=${encodeURIComponent(file.type || "")}`, buf, true);
  await loadLibrary();
  const it = S.library.find(x => x.hash === r.hash);
  if (it && !it.bpm && (it.mime.startsWith("audio") || it.mime.startsWith("video"))) await analyseItem(it, buf);
  toast("Added " + file.name);
  return S.library.find(x => x.hash === r.hash);
}
async function analyseItem(it, buf) {
  // decode in the browser (MP3, M4A, OGG, WebM, video soundtracks...), send a mono 22 050 Hz copy for analysis
  try {
    buf = buf || await (await fetch("obj/" + it.hash)).arrayBuffer();
    const ab = await A.decode(buf.slice(0));
    const off = new OfflineAudioContext(1, Math.ceil(ab.duration * 22050), 22050);
    const s = off.createBufferSource(); s.buffer = ab; s.connect(off.destination); s.start();
    const mono = (await off.startRendering()).getChannelData(0);
    const info = await api(`api/analyse?hash=${it.hash}&sr=22050`, mono.buffer, true);
    Object.assign(it, info);
    drawLibrary();
  } catch (e) { console.warn("analysis failed", e); }
}
async function loadLibrary() { S.library = await api("api/library"); drawLibrary(); drawPlayerList(); drawBrowser(); }
const CAMELOT_OK = (a, b) => { if (!a || !b) return false; const na = parseInt(a), nb = parseInt(b), la = a.slice(-1), lb = b.slice(-1);
  return (na === nb) || (la === lb && (Math.abs(na - nb) === 1 || Math.abs(na - nb) === 11)); };   // same, one step round the wheel, or relative major/minor
function drawLibrary() {
  const tb = $("#lib-table tbody"); if (!tb) return; tb.innerHTML = "";
  const q = ($("#lib-search").value || "").toLowerCase();
  const playing = [DJ.a, DJ.b].find(d => d && d.item && !d.media.paused);
  for (const it of S.library) {
    if (!(it.mime.startsWith("audio") || it.mime.startsWith("video"))) continue;
    if (q && !it.name.toLowerCase().includes(q)) continue;
    const good = playing && playing.info && CAMELOT_OK(playing.info.camelot, it.camelot);
    const tr = el("tr", { draggable: "true" }, `<td>${esc(it.name)}</td><td>${it.bpm ? it.bpm.toFixed(1) : "..."}</td><td class="${good ? "good" : ""}">${it.camelot || ""} ${it.key || ""}</td><td>${fmtTime(it.duration)}</td><td>${it.lufs ?? ""}</td><td>${it.mime.startsWith("video") ? "video" : "audio"}</td>
      <td><button data-d="A">A</button> <button data-d="B">B</button></td>`);
    tr.ondragstart = e => e.dataTransfer.setData("text/hash", it.hash);
    tr.ondblclick = () => (DJ.a.item && !DJ.a.media.paused ? DJ.b : DJ.a).load(it);
    tr.querySelectorAll("button").forEach(b => b.onclick = e => { e.stopPropagation(); (b.dataset.d === "A" ? DJ.a : DJ.b).load(it); });
    tb.append(tr);
  }
}

/* ===================================================================== RECORDER */
const REC = { stream: null, mr: null, chunks: [], startCtx: 0, bar: 2, track: 0, monitorNode: null, inMeter: null, takes: [] };
function fillRecTracks() {
  const s = $("#rec-track"); if (!s || !S.project) return; const v = s.value; s.innerHTML = "";
  S.project.mixer.forEach((m, i) => { if (i) s.append(el("option", { value: i }, m.name)); });
  s.value = v || String(Math.min(5, S.project.mixer.length - 1));
}
async function recEnable() {
  A.init(); await A.ctx.resume();
  const dev = $("#rec-input").value;
  // echo cancellation and auto gain would change the singer's sound, so they are turned off
  REC.stream = await navigator.mediaDevices.getUserMedia({ audio: { deviceId: dev ? { exact: dev } : undefined, echoCancellation: false, noiseSuppression: false, autoGainControl: false } });
  const src = A.ctx.createMediaStreamSource(REC.stream);
  REC.inMeter = A.ctx.createAnalyser(); REC.inMeter.fftSize = 1024; src.connect(REC.inMeter);
  REC.monitorNode = A.ctx.createGain(); REC.monitorNode.gain.value = 0; src.connect(REC.monitorNode).connect(A.master);
  const devs = await navigator.mediaDevices.enumerateDevices(), sel = $("#rec-input"); const cur = sel.value; sel.innerHTML = '<option value="">default microphone</option>';
  devs.filter(d => d.kind === "audioinput").forEach(d => sel.append(el("option", { value: d.deviceId }, d.label || "microphone")));
  sel.value = cur; $("#rec-enable").textContent = "Microphone ready"; $("#rec-status").textContent = "Ready. Wear headphones, or the speakers will leak into the recording.";
}
async function recToggle() {
  if (REC.mr) { REC.mr.stop(); return; }
  if (!REC.stream) await recEnable();
  const bar = Math.max(1, +$("#rec-bar").value) - 1, count = $("#rec-count").checked ? 1 : 0, spb = Seq.sps() * 16;
  REC.bar = bar; REC.track = +$("#rec-track").value;
  REC.chunks = []; REC.mr = new MediaRecorder(REC.stream);
  REC.mr.ondataavailable = e => REC.chunks.push(e.data);
  REC.mr.onstop = guard(recFinish);
  await Seq.play(Math.max(0, bar - count), true);
  if ($("#rec-click").checked) clickTrack(Seq.start, lengthBars() + 2);
  // the recording starts now; we remember when, on the audio clock, so the take can be placed exactly
  REC.startCtx = A.ctx.currentTime; REC.mr.start();
  REC.songAtStart = REC.startCtx - Seq.start;
  $("#rec-go").classList.add("on"); $("#t-rec").classList.add("on"); $("#rec-go").innerHTML = "&#9632; Stop";
  $("#rec-status").textContent = count ? "Count-in..." : "Recording...";
}
function clickTrack(start, bars) {                     // metronome: high click on beat 1, lower on 2, 3, 4
  const beat = Seq.sps() * 4;
  for (let b = 0; b < bars * 4; b++) { const t = start + b * beat; if (t < A.ctx.currentTime) continue;
    const o = A.ctx.createOscillator(), g = A.ctx.createGain(); o.frequency.value = b % 4 ? 1000 : 1600;
    g.gain.setValueAtTime(0.25, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.05); o.connect(g).connect(A.ctx.destination); o.start(t); o.stop(t + 0.06); REC.clicks = (REC.clicks || []).concat(o); }
}
async function recFinish() {
  Seq.stop(); (REC.clicks || []).forEach(o => { try { o.stop(); } catch (e) {} }); REC.clicks = [];
  $("#rec-go").classList.remove("on"); $("#t-rec").classList.remove("on"); $("#rec-go").innerHTML = "&#9679; Record";
  const blob = new Blob(REC.chunks, { type: REC.mr.mimeType }); REC.mr = null;
  const ab = await A.decode(await blob.arrayBuffer());
  // latency: the singer heard the beat late (output latency) and the microphone delivers late (input latency),
  // so file time 0 belongs to an EARLIER song time. Browsers report part of this; the "Latency fix" box adds the rest.
  const lat = (A.ctx.outputLatency || 0) + (A.ctx.baseLatency || 0) + (+$("#rec-lat").value || 0) / 1000;
  const spb = Seq.sps() * 16, songStart = REC.songAtStart - lat;      // the song time of the first recorded sample
  const wav = encodeWav(ab);
  const name = `Take ${REC.takes.length + 1} - ${S.project.mixer[REC.track].name}.wav`;
  const r = await api(`api/upload?name=${encodeURIComponent(name)}&mime=audio/wav`, wav, true);
  // place the clip: start at the record bar, offset into the file by (record bar - song time of sample 0)
  const startSec = REC.bar * spb, offset = Math.max(0, startSec - songStart), len = (ab.duration - offset) / spb;
  const clip = { type: "audio", hash: r.hash, lane: 2 + (REC.takes.length % 4), mixer: REC.track, start: REC.bar, length: Math.max(0.25, Math.round(len * 4) / 4), offset, gain: 1, pattern: 0 };
  S.project.playlist.push(clip); setDirty();
  await loadLibrary();
  REC.takes.push({ hash: r.hash, name, clip, info: r.info });
  drawTakes(); drawPlaylist();
  $("#rec-status").textContent = `Saved ${name}: ${ab.duration.toFixed(1)} s, latency fix ${(lat * 1000).toFixed(0)} ms. It is on the playlist at bar ${REC.bar + 1}.`;
}
function encodeWav(ab) {                               // AudioBuffer -> 16-bit stereo WAV at the buffer's rate
  const n = ab.length, ch = [ab.getChannelData(0), ab.numberOfChannels > 1 ? ab.getChannelData(1) : ab.getChannelData(0)];
  const buf = new ArrayBuffer(44 + n * 4), v = new DataView(buf), w = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
  w(0, "RIFF"); v.setUint32(4, 36 + n * 4, true); w(8, "WAVEfmt "); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 2, true);
  v.setUint32(24, ab.sampleRate, true); v.setUint32(28, ab.sampleRate * 4, true); v.setUint16(32, 4, true); v.setUint16(34, 16, true); w(36, "data"); v.setUint32(40, n * 4, true);
  for (let i = 0, o = 44; i < n; i++) for (let c = 0; c < 2; c++, o += 2) v.setInt16(o, clamp(Math.round(ch[c][i] * 32767), -32768, 32767), true);
  return buf;
}
function drawTakes() {
  const box = $("#takes"); box.innerHTML = "";
  if (!REC.takes.length) box.innerHTML = '<div class="hint">No takes yet.</div>';
  for (const t of REC.takes) {
    const d = el("div", { class: "take" }), cv = el("canvas", { width: 300, height: 40 }), it = S.library.find(x => x.hash === t.hash);
    if (it && it.wave) drawWave(cv.getContext("2d"), it.wave, 0, 0, 300, 40, "#3a86ff");
    const play = el("button", {}, "&#9654;"); play.onclick = () => { const a = new Audio("obj/" + t.hash); a.play(); };
    const del = el("button", {}, "Remove from song"); del.onclick = () => { S.project.playlist = S.project.playlist.filter(c => c !== t.clip); REC.takes = REC.takes.filter(x => x !== t); drawTakes(); drawPlaylist(); setDirty(); };
    d.append(play, cv, el("span", {}, `${esc(t.name)} &middot; bar ${t.clip.start + 1} &middot; ${esc(S.project.mixer[t.clip.mixer].name)}`), del); box.append(d);
  }
}

/* ===================================================================== PLAYER */
const PM = { queue: [], cur: -1, shuffle: false, repeat: false, ab: null, an: null, src: null };
function drawPlayerList() {
  const box = $("#pm-list"); if (!box) return; box.innerHTML = "";
  const q = ($("#pm-search").value || "").toLowerCase();
  for (const it of S.library) {
    const video = it.mime.startsWith("video"); if (!video && !it.mime.startsWith("audio")) continue;
    if (q && !it.name.toLowerCase().includes(q)) continue;
    const d = el("div", { class: "mitem" + (PM.queue[PM.cur] === it.hash ? " cur" : "") }, `<div class="ic ${video ? "v" : "a"}">${video ? "&#9654;" : "&#9835;"}</div><div><div>${esc(it.name)}</div><div class="sub">${fmtTime(it.duration)}${it.bpm ? " &middot; " + it.bpm.toFixed(0) + " BPM" : ""}${it.key ? " &middot; " + it.key : ""}</div></div>`);
    d.onclick = () => { PM.queue = S.library.filter(x => x.mime.startsWith("audio") || x.mime.startsWith("video")).map(x => x.hash); pmPlay(PM.queue.indexOf(it.hash)); };
    box.append(d);
  }
  drawQueue();
}
function drawQueue() {
  const box = $("#pm-queue"); box.innerHTML = "";
  PM.queue.forEach((h, i) => { const d = el("div", { class: "mitem" + (i === PM.cur ? " cur" : "") }, `${i + 1}. ${libName(h)}`); d.onclick = () => pmPlay(i); box.append(d); });
}
function pmWire() {
  if (PM.src) return; A.init();
  const v = $("#pm-video"); v.crossOrigin = "anonymous";
  PM.src = A.ctx.createMediaElementSource(v); PM.an = A.ctx.createAnalyser(); PM.an.fftSize = 512;
  PM.src.connect(PM.an); PM.src.connect(A.master);
}
function pmPlay(i) {
  if (i < 0 || i >= PM.queue.length) return;
  pmWire(); A.ctx.resume();
  PM.cur = i; PM.ab = null; $("#pm-ab").classList.remove("on");
  const it = S.library.find(x => x.hash === PM.queue[i]), v = $("#pm-video");
  v.src = "obj/" + it.hash; v.playbackRate = +$("#pm-speed").value; v.preservesPitch = true; v.volume = +$("#pm-vol").value;
  v.classList.toggle("show", it.mime.startsWith("video")); $("#pm-title").textContent = it.name;
  v.play(); drawPlayerList();
}
function pmNext(step = 1) {
  if (!PM.queue.length) return;
  let i = PM.shuffle ? Math.floor(Math.random() * PM.queue.length) : PM.cur + step;
  if (i >= PM.queue.length) { if (!PM.repeat) return; i = 0; } if (i < 0) i = PM.queue.length - 1;
  pmPlay(i);
}
function pmFrame() {
  if (S.room !== "player") return;
  const v = $("#pm-video");
  if (v.duration) { $("#pm-seek").value = v.currentTime / v.duration * 1000; $("#pm-time").textContent = fmtTime(v.currentTime) + " / " + fmtTime(v.duration); }
  $("#pm-play").innerHTML = v.paused ? "&#9654;" : "&#10074;&#10074;";
  if (PM.ab && PM.ab.b && v.currentTime >= PM.ab.b) v.currentTime = PM.ab.a;
  const cv = $("#pm-vis"), w = cv.clientWidth | 0, h = cv.clientHeight | 0; if (cv.width !== w) cv.width = w; if (cv.height !== h) cv.height = h;
  const g = cv.getContext("2d"); g.clearRect(0, 0, w, h);
  if (!PM.an) return;
  const d = new Uint8Array(PM.an.frequencyBinCount); PM.an.getByteFrequencyData(d);
  const bars = 64, cols = ["#e63946", "#f77f00", "#f5b800", "#2a9d8f", "#3a86ff"];
  for (let i = 0; i < bars; i++) {
    const k = Math.floor(Math.pow(i / bars, 1.7) * d.length * 0.8);   // more bars for the low notes, like the ear
    const a = d[k] / 255 * h * (v.classList.contains("show") ? 0.5 : 0.95);
    g.fillStyle = cols[Math.floor(i / bars * 5)] + (v.classList.contains("show") ? "aa" : ""); g.fillRect(i * w / bars + 1, h - a, w / bars - 2, a);
  }
}

/* ===================================================================== FEED */
async function drawFeed() {
  const feed = await api("api/feed"), box = $("#feed-list"); box.innerHTML = "";
  if (!feed.length) box.innerHTML = '<div class="hint">Nothing published yet. Use Export &rarr; Publish to feed.</div>';
  for (const p of feed) {
    const d = el("div", { class: "post" }, `<div class="art"></div><div style="flex:1"><div class="t">${esc(p.title)}</div><div class="s">${esc(p.owner || "me")}${p.parent ? " &middot; remix" : ""} &middot; ${new Date(p.time * 1000).toLocaleString()}</div><div>${esc(p.caption)}</div></div>`);
    if (p.audio) { const au = el("audio", { controls: "", src: "obj/" + p.audio, preload: "none" }); d.append(au); }
    const fork = el("button", {}, "Fork &amp; remix"); fork.onclick = guard(async () => { const who = (await ask("Fork", [{ id: "o", label: "Your name", value: "Me" }])); if (!who) return;
      const r = await api("api/fork", { id: p.project, owner: who.o }); await openProject(r.id); showRoom("studio"); toast("Forked: your own copy, the original stays as it was"); });
    d.append(fork); box.append(d);
  }
  const projs = await api("api/projects"), pl = $("#proj-list"); pl.innerHTML = "";
  for (const p of projs) { const d = el("div", { class: "post" }, `<div style="flex:1"><div class="t">${esc(p.title)}</div><div class="s">${esc(p.owner)} &middot; version ${p.version}${p.parent ? " &middot; forked from " + esc(p.parent) : ""}</div></div>`);
    const o = el("button", {}, "Open"); o.onclick = guard(async () => { await openProject(p.id); showRoom("studio"); }); d.append(o); pl.append(d); }
}
async function openProject(id) { setProject(await api("api/load", { id })); }

/* ===================================================================== FILES */
function setProject(p) {
  S.project = p; S.pattern = 0; S.chan = 0; Seq.stop();
  for (const pt of p.patterns) { while (pt.steps.length < p.channels.length) pt.steps.push(new Array(pt.length).fill(0)); while (pt.notes.length < p.channels.length) pt.notes.push([]); }
  $("#p-title").value = p.title; $("#t-bpm").value = p.bpm;
  for (const c of p.channels) if (c.type === "sample" && c.sample) A.bufferFor(c.sample).catch(() => {});
  if (A.ctx) A.buildMixer();
  S.dirty = false; document.title = "Ingoma Studio"; drawStudio();
}
const exportActions = {
  wav: async () => { toast("Rendering..."); const r = await api("api/render", { project: S.project }); download(S.project.title + ".wav", await (await fetch("obj/" + r.hash)).blob()); toast(`Rendered: ${r.info.duration.toFixed(1)} s, ${r.info.lufs} LUFS`); },
  master: async () => { const v = await ask("Master the song", [{ id: "p", label: "Style", options: ["Balanced", "Warm", "Bright", "Loud"] }, { id: "t", label: "Loudness target (LUFS)", type: "number", value: -14 }]); if (!v) return;
    toast("Rendering and mastering..."); const r = await api("api/render", { project: S.project, master: { preset: v.p, target: +v.t } });
    download(S.project.title + " (master).wav", await (await fetch("obj/" + r.hash)).blob());
    toast(`Mastered: ${r.report.lufsBefore} -> ${r.report.lufsAfter} LUFS, peak ${r.report.peakAfter} dBFS`, 6000); },
  stems: async () => { toast("Rendering stems..."); const r = await api("api/render", { project: S.project, stems: true });
    for (const s of r.stems) download(`${S.project.title} - ${s.name}.wav`, await (await fetch("obj/" + s.hash)).blob()); },
  midi: async () => { const r = await api("api/midi", { project: S.project }); download(S.project.title + ".mid", b64ToBytes(r.midi), "audio/midi"); },
  json: async () => download(S.project.title + ".ingoma.json", JSON.stringify(S.project, null, 1), "application/json"),
  open: async () => { const [f] = await pickFile(".json"); if (f) setProject(JSON.parse(await f.text())); },
  share: async () => { const v = await ask("Share page", [{ id: "c", label: "Caption", value: "" }]); if (!v) return; toast("Making the share page...");
    const r = await api("api/share", { project: S.project, caption: v.c }); download(S.project.title + ".html", r.html, "text/html"); },
  publish: async () => { const v = await ask("Publish to the feed", [{ id: "o", label: "Your name", value: S.project.owner || "" }, { id: "c", label: "Caption", value: "" }]); if (!v) return;
    S.project.owner = v.o; await save(); toast("Rendering and publishing..."); await api("api/publish", { id: S.project.id, caption: v.c }); toast("Published"); if (S.room === "feed") drawFeed(); },
  demo: async () => setProject(await api("api/demo", {})),
  backup: async () => { toast("Packing the backup..."); const r = await api("api/backup", {}); download(r.name, b64ToBytes(r.file), "application/zip"); },
  restore: async () => { const [f] = await pickFile(".zip"); if (!f) return; toast("Restoring...");
    const r = await (await fetch("api/restore", { method: "POST", body: await f.arrayBuffer() })).json();
    if (r.error) throw new Error(r.error); toast(`Restored ${r.restored} files`); await loadLibrary(); if (S.room === "feed") drawFeed(); },
  new: async () => { const p = await api("api/demo", {}); p.title = "Untitled"; p.id = ""; p.parent = ""; p.patterns = [{ name: "Pattern 1", length: 16, steps: [], notes: [] }];
    p.channels = p.channels.slice(0, 4); p.playlist = [{ type: "pattern", pattern: 0, lane: 0, mixer: 1, start: 0, length: 4, hash: "", offset: 0, gain: 1 }];
    p.patterns[0].steps = p.channels.map(() => new Array(16).fill(0)); p.patterns[0].notes = p.channels.map(() => []); setProject(p); },
};
async function save() { S.project.title = $("#p-title").value; const r = await api("api/save", { project: S.project }); S.project.id = r.id; S.project.version = r.version; S.dirty = false; document.title = "Ingoma Studio"; toast(`Saved (version ${r.version})`); }

/* ===================================================================== ROOMS, KEYS, LOOP */
function showRoom(r) {
  S.room = r; $$("#rooms button").forEach(b => b.classList.toggle("on", b.dataset.room === r)); $$(".room").forEach(s => s.classList.toggle("on", s.id === r));
  if (r === "feed") drawFeed().catch(e => toast(e.message));
  if (r === "dj") { A.init(); DJ.wire(); drawLibrary(); }
  if (r === "studio") drawStudio();
}
function frame() {
  if (S.project && Seq.playing) {
    const sps = Seq.sps(), t = Seq.pos(), step = Math.floor(t / sps);
    const bar = Math.floor(step / 16), beat = Math.floor(step / 4) % 4, s = step % 4;
    $("#t-pos").textContent = `${bar + 1}.${beat + 1}.${s + 1}`;
    if (S.room === "studio") {
      const pt = S.project.patterns[S.pattern], ls = Seq.songMode ? -1 : ((step % pt.length) + pt.length) % pt.length;
      if (ls !== Seq.step) { $$(".step.play").forEach(b => b.classList.remove("play")); if (ls >= 0) $$(`.step[data-s="${ls}"]`).forEach(b => b.classList.add("play")); Seq.step = ls; }
      drawPlaylist(); if (!Seq.songMode) drawRoll();
    }
  }
  if (A.ctx) {
    meter($("#t-meter"), A.level(A.analyser));
    if (S.room === "studio") $$("#mx-strips canvas").forEach(c => { const t = A.tracks[+c.dataset.i]; meter(c, +c.dataset.i === 0 ? A.level(A.analyser) : t && t.meter ? A.level(t.meter) : 0); });
    if (S.room === "record" && REC.inMeter) meter($("#rec-meter"), A.level(REC.inMeter));
  }
  if (DJ.a) DJ.frame();
  pmFrame();
  requestAnimationFrame(frame);
}
function bindUI() {
  $$("#rooms button").forEach(b => b.onclick = () => showRoom(b.dataset.room));
  $("#t-play").onclick = guard(() => Seq.playing ? Seq.stop() : Seq.play(0));
  $("#t-rec").onclick = guard(() => { showRoom("record"); recToggle(); });
  $("#t-bpm").onchange = () => { S.project.bpm = clamp(+$("#t-bpm").value, 40, 240); A.applyMixer(); setDirty(); if (Seq.playing) Seq.play(0); };
  $("#p-title").onchange = () => { S.project.title = $("#p-title").value; setDirty(); };
  $("#b-save").onclick = guard(save);
  $("#b-export").onclick = e => { e.stopPropagation(); $("#export-menu").classList.toggle("hidden"); };
  document.addEventListener("click", () => $("#export-menu").classList.add("hidden"));
  $$("#export-menu button").forEach(b => b.onclick = guard(() => exportActions[b.dataset.x]()));
  $("#pat-select").onchange = () => { S.pattern = +$("#pat-select").value; drawRack(); drawRoll(); if (Seq.playing && !Seq.songMode) Seq.play(0, false); };
  $("#pat-new").onclick = () => { const p = S.project; p.patterns.push({ name: "Pattern " + (p.patterns.length + 1), length: 16, steps: p.channels.map(() => new Array(16).fill(0)), notes: p.channels.map(() => []) }); S.pattern = p.patterns.length - 1; setDirty(); drawStudio(); };
  $("#pat-len").onchange = () => { const pt = S.project.patterns[S.pattern], L = +$("#pat-len").value; pt.length = L; pt.steps = pt.steps.map(r => (r.concat(new Array(L).fill(0))).slice(0, L)); setDirty(); drawRack(); drawRoll(); };
  $("#swing").oninput = () => { S.project.swing = +$("#swing").value; setDirty(); };
  $("#rack-clear").onclick = () => { const pt = S.project.patterns[S.pattern]; if (confirm("Clear every step and note of " + pt.name + "?")) { pt.steps = pt.steps.map(r => r.map(() => 0)); pt.notes = pt.notes.map(() => []); setDirty(); drawRack(); drawRoll(); } };
  $("#br-import").onclick = guard(async () => { const fs = await pickFile("audio/*", true); for (const f of fs) await addMedia(f); });
  // piano roll mouse
  const pr = $("#pr-canvas");
  pr.onmousedown = e => {
    if (e.button !== 0) return; const { pt, ch, step, key } = rollEvent(e); if (step < 0 || key < PR.low || key > PR.high) return;
    const i = rollHit(pt, ch, step, key);
    if (i >= 0) { const n = pt.notes[ch][i]; PR.drag = { n, mode: step > n.start + n.len - 0.5 ? "len" : "move", dx: step - n.start }; }
    else { const snap = +$("#pr-snap").value, n = { start: Math.floor(step / snap) * snap, len: +$("#pr-len").value, key, vel: 0.8 }; pt.notes[ch].push(n); PR.drag = { n, mode: "len", dx: 0 };
      const c = S.project.channels[ch]; A.init(); A.ctx.resume(); I.play(ch, key, A.ctx.currentTime + 0.01, 0.25, 0.8); setDirty(); }
    drawRoll();
  };
  pr.onmousemove = e => { if (!PR.drag) return; const { pt, step, key } = rollEvent(e), snap = +$("#pr-snap").value, n = PR.drag.n;
    if (PR.drag.mode === "len") n.len = Math.max(snap, Math.round((step - n.start) / snap) * snap || snap);
    else { n.start = clamp(Math.round((step - PR.drag.dx) / snap) * snap, 0, pt.length - n.len); n.key = clamp(key, PR.low, PR.high); }
    setDirty(); drawRoll(); };
  window.addEventListener("mouseup", () => { PR.drag = null; PL.drag = null; });
  pr.oncontextmenu = e => { e.preventDefault(); const { pt, ch, step, key } = rollEvent(e), i = rollHit(pt, ch, step, key); if (i >= 0) { pt.notes[ch].splice(i, 1); setDirty(); drawRoll(); } };
  // playlist mouse
  const pl = $("#pl-canvas");
  pl.onmousedown = e => {
    if (e.button !== 0) return; const { bar, lane } = plEvent(e); if (bar < 0 || lane < 0) return;
    const i = plHit(bar, lane);
    if (i >= 0) { const c = S.project.playlist[i]; PL.drag = { c, dx: bar - c.start }; }
    else { const pt = S.project.patterns[S.pattern], c = { type: "pattern", pattern: S.pattern, lane, mixer: 1, start: Math.floor(bar), length: pt.length / 16, hash: "", offset: 0, gain: 1 };
      S.project.playlist.push(c); PL.drag = { c, dx: bar - c.start }; setDirty(); }
    drawPlaylist();
  };
  pl.onmousemove = e => { if (!PL.drag) return; const { bar, lane } = plEvent(e); PL.drag.c.start = Math.max(0, Math.round((bar - PL.drag.dx) * 4) / 4); PL.drag.c.lane = Math.max(0, lane); setDirty(); drawPlaylist(); };
  pl.oncontextmenu = e => { e.preventDefault(); const { bar, lane } = plEvent(e), i = plHit(bar, lane); if (i >= 0) { S.project.playlist.splice(i, 1); setDirty(); drawPlaylist(); } };
  pl.ondblclick = e => { const { bar, lane } = plEvent(e), i = plHit(bar, lane); if (i >= 0 && S.project.playlist[i].type === "pattern") { S.pattern = S.project.playlist[i].pattern; drawRack(); drawRoll(); } };
  $("#mx-add").onclick = () => { S.project.mixer.push({ name: "Insert " + S.project.mixer.length, vol: 0.8, pan: 0, eq: [0, 0, 0], reverb: 0, delay: 0, mute: false, solo: false, comp: false }); A.buildMixer(); setDirty(); drawMixer(); fillRecTracks(); };
  // DJ + library
  DJ.init();
  $("#lib-search").oninput = drawLibrary;
  $("#lib-add").onclick = guard(async () => { const fs = await pickFile("audio/*,video/*", true); for (const f of fs) await addMedia(f); });
  // recorder
  $("#rec-enable").onclick = guard(recEnable);
  $("#rec-go").onclick = guard(recToggle);
  $("#rec-monitor").onchange = () => { if (REC.monitorNode) REC.monitorNode.gain.value = $("#rec-monitor").checked ? 1 : 0; };
  // player
  const v = $("#pm-video");
  $("#pm-play").onclick = () => { if (PM.cur < 0) { drawPlayerList(); const first = $("#pm-list .mitem"); if (first) first.click(); return; } A.ctx.resume(); v.paused ? v.play() : v.pause(); };
  $("#pm-next").onclick = () => pmNext(1); $("#pm-prev").onclick = () => pmNext(-1);
  v.onended = () => pmNext(1);
  $("#pm-seek").oninput = () => { if (v.duration) v.currentTime = $("#pm-seek").value / 1000 * v.duration; };
  $("#pm-speed").onchange = () => { v.playbackRate = +$("#pm-speed").value; };
  $("#pm-vol").oninput = () => { v.volume = +$("#pm-vol").value; };
  $("#pm-shuffle").onclick = e => { PM.shuffle = !PM.shuffle; e.target.classList.toggle("on", PM.shuffle); };
  $("#pm-repeat").onclick = e => { PM.repeat = !PM.repeat; e.target.classList.toggle("on", PM.repeat); };
  $("#pm-ab").onclick = e => { if (!PM.ab) { PM.ab = { a: v.currentTime }; toast("A set - press again at B"); } else if (!PM.ab.b) { PM.ab.b = v.currentTime; e.target.classList.add("on"); } else { PM.ab = null; e.target.classList.remove("on"); } };
  $("#pm-full").onclick = () => $("#pm-stage").requestFullscreen && $("#pm-stage").requestFullscreen();
  $("#pm-search").oninput = drawPlayerList;
  $("#pm-add").onclick = guard(async () => { const fs = await pickFile("audio/*,video/*", true); for (const f of fs) await addMedia(f); });
  document.body.ondragover = e => e.preventDefault();
  // keyboard
  window.addEventListener("keydown", e => {
    if (e.target.matches("input,select,textarea")) return;
    if (e.code === "Space") { e.preventDefault(); if (S.room === "player") $("#pm-play").click(); else $("#t-play").click(); }
    else if (e.ctrlKey && e.key === "s") { e.preventDefault(); guard(save)(); }
    else if (e.key === "r" && !e.ctrlKey) $("#t-rec").click();
    else if (S.room === "dj" && !e.ctrlKey) {
      const map = { q: () => DJ.a.toggle(), p: () => DJ.b.toggle(), w: () => DJ.a.cue(), o: () => DJ.b.cue(), s: () => DJ.a.sync(DJ.b), l: () => DJ.b.sync(DJ.a) };
      if (map[e.key]) map[e.key]();
      if (e.key >= "1" && e.key <= "8") DJ.a.hotCue(+e.key - 1, e.shiftKey);
    }
    else if (e.key >= "1" && e.key <= "5" && !e.ctrlKey) showRoom(["studio", "dj", "record", "player", "feed"][+e.key - 1]);
  });
  window.addEventListener("beforeunload", e => { if (S.dirty) { e.preventDefault(); e.returnValue = ""; } });
}
async function start() {
  bindUI();
  const snd = await api("api/sounds");
  A.init();                                             // the context starts suspended until the first click: browsers require a gesture
  for (const k in snd) S.sounds[k] = await A.ctx.decodeAudioData(b64ToBytes(snd[k]).buffer);
  setProject(await api("api/demo", {}));
  const cfg = await api("api/config", {});
  if (cfg.notice && !localStorage.getItem("ig-note")) { $("#cloud-note").classList.remove("hidden");
    $("#cloud-x").onclick = () => { $("#cloud-note").classList.add("hidden"); try { localStorage.setItem("ig-note", "1"); } catch (e) {} }; }
  const given = new URLSearchParams(location.search).get("file");          // a song made in the chat
  if (given) { const r = await fetch("/api/files/" + encodeURIComponent(given)); if (r.ok) setProject(await r.json()); }
  await loadLibrary();
  drawTakes();
  window.addEventListener("pointerdown", () => A.ctx.resume(), { once: true });
  requestAnimationFrame(frame);
  window.Ingoma = { S, A, I, Seq, DJ, REC, PM, exportActions, showRoom, setProject, addMedia, save };   // for tests
}
start().catch(e => toast("Start failed: " + e.message, 8000));
