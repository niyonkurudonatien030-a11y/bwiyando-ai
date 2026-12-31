/* Programs, video editing, attached sound and video, and the person's account.
   Everything here works in the person's own browser. Python runs in the sealed frame /lab. */
"use strict";
const BwiLab = (() => {
  const $ = (id) => document.getElementById(id);
  let frame = null, ready = null, queue = Promise.resolve(), pending = null;

  /* ---------- the sandbox ---------- */
  function open() {
    if (ready) return ready;
    ready = new Promise((ok, no) => {
      frame = el("iframe", { src: "/lab", hidden: true, title: "Python" });
      frame.setAttribute("sandbox", "allow-scripts");
      const late = setTimeout(() => { close(); no(new Error("The program frame did not start.")); }, 20000);
      frame.hello = () => { clearTimeout(late); ok(); };
      document.body.append(frame);
    });
    return ready;
  }
  function close() {
    frame?.contentWindow?.postMessage({ stop: true }, "*");
    frame?.remove(); frame = null; ready = null;
  }
  addEventListener("message", (e) => {
    if (!frame || e.source !== frame.contentWindow || !e.data) return;
    if (e.data.ready) return frame.hello();
    if (!pending || e.data.id !== pending.id) return;
    if (e.data.status) return pending.say(e.data.status);
    if (e.data.done) pending.done(e.data);
  });

  // One program at a time. 180 seconds covers the first download of Python.
  function python(code, files, say) {
    const turn = queue.then(async () => {
      await open();
      const id = String(Math.random()).slice(2);
      return new Promise((done) => {
        const finish = (r) => { clearTimeout(late); pending = null; done(r); };
        const late = setTimeout(() => { close(); finish({ ok: false, out: "The program ran too long and was stopped.", files: [] }); }, 180000);
        pending = { id, say, done: finish };
        frame.contentWindow.postMessage({ id, code, files }, "*");
      });
    });
    queue = turn.catch(() => {});
    return turn;
  }
  function stop() {
    if (kwait) kwait.done({ ok: false, out: "Stopped.", files: [] });
    if (pending) { const p = pending; close(); p.done({ ok: false, out: "Stopped.", files: [] }); }
  }

  /* ---------- Kubara Lab, in its own sealed frame ---------- */
  const ENGINE = ["lang/parser", "lang/engine", "lang/library", "lang/toolboxes", "num/kernel", "num/api", "circuit/devices", "circuit/mna",
    "circuit/netlist", "circuit/api", "signal/api", "control/api", "digital/api", "physics/api", "phone/api", "app/worker"];
  let parts = null, kframe = null, kwait = null;
  const source = (n) => fetch(`/apps/kubara/js/${n}.js`).then((r) => { if (!r.ok) throw new Error("Kubara Lab could not be loaded."); return r.text(); });
  addEventListener("message", (e) => {
    if (!kframe || e.source !== kframe.contentWindow || !e.data) return;
    if (e.data.ready) kframe.hello?.();
    else if (e.data.done && kwait && e.data.id === kwait.id) kwait.done(e.data);
  });
  function kubaraStop() { kframe?.contentWindow?.postMessage({ stop: true }, "*"); kframe?.remove(); kframe = null; }
  async function kubara(code, say) {
    say("Opening Kubara Lab…");
    parts = parts || Promise.all([Promise.all(ENGINE.map(source)).then((t) => t.join("\n;\n")), source("viz/plot")]);
    const [engine, drawing] = await parts.catch((x) => { parts = null; throw x; });
    kubaraStop();
    await new Promise((ok, no) => {
      // Off the screen, not hidden: figures need a real size to be drawn.
      kframe = el("iframe", { src: "/lab/kubara", title: "Kubara", style: "position:fixed;left:-9999px;width:820px;height:640px;border:0" });
      kframe.setAttribute("sandbox", "allow-scripts");
      const late = setTimeout(() => no(new Error("The Kubara frame did not start.")), 20000);
      kframe.hello = () => { clearTimeout(late); ok(); };
      document.body.append(kframe);
    });
    say("Running in Kubara Lab…");
    return new Promise((done) => {
      const id = String(Math.random()).slice(2);
      const finish = (r) => { clearTimeout(late); kwait = null; kubaraStop(); done(r); };
      const late = setTimeout(() => finish({ ok: false, out: "The script ran too long and was stopped.", files: [] }), 75000);
      kwait = { id, done: finish };
      kframe.contentWindow.postMessage({ id, code, engine, drawing }, "*");
    });
  }

  /* ---------- what a run looks like ---------- */
  const PIC = /\.(png|jpe?g|webp|gif)$/i;
  function card(run) {
    const state = el("span", { textContent: run.status || (run.ok ? "Finished" : "Failed") });
    const out = el("pre", { className: "out", textContent: run.out || "", hidden: !run.out });
    const box = el("details", { className: "run", open: !!run.status },
      el("summary", {}, el("b", { textContent: run.purpose }), state),
      run.code ? el("pre", {}, el("code", { textContent: run.code })) : null, out);
    box.say = (t) => { state.textContent = t; };
    box.done = (ok, text) => {
      state.textContent = ok ? "Finished" : "Failed"; box.classList.toggle("failed", !ok);
      out.textContent = text || ""; out.hidden = !text; box.open = !ok;
    };
    box.classList.toggle("failed", !run.status && !run.ok);
    return box;
  }

  const b64 = (blob) => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result.split(",")[1]); r.onerror = no; r.readAsDataURL(blob); });
  async function bytes(f) {
    const r = await fetch("/api/files/" + f.id);
    if (!r.ok) throw new Error(`${f.name} could not be read.`);
    return r.blob();
  }

  // A job that the assistant asked for. The answer stream waits until we report back.
  async function job(task, box, stopped) {
    let result;
    try {
      if (task.kind === "video") {
        const made = await video(await bytes(task.files[0]), task.files[0].name, task.how, (t) => box.say(t));
        result = { ok: true, out: made.note, files: [{ name: made.name, b64: await b64(made.blob) }] };
      } else if (task.kind === "kubara") {
        result = await kubara(task.code, (t) => box.say(t));
      } else {
        const files = [];
        for (const f of task.files) files.push({ name: f.name, data: await (await bytes(f)).arrayBuffer() });
        result = await python(task.code, files, (t) => box.say(t));
      }
    } catch (e) { result = { ok: false, out: String(e.message || e), files: [] }; }
    box.done(result.ok, result.out);
    if (stopped()) return;
    const body = { job: task.job, ok: result.ok, out: result.out, files: result.files };
    if (JSON.stringify(body).length > 23e6) { body.files = []; body.out += "\nThe files were too large to send."; }
    await api("/chat/ran", { json: body }).catch((e) => toast(e.message));
  }

  // The Run button on a Python block in an answer.
  async function manual(code, after) {
    let box = after.nextElementSibling;
    if (box?.classList.contains("manual")) box.remove();
    box = el("div", { className: "manual" }); after.after(box);
    const c = card({ purpose: "Your run", status: "Starting…" }); box.append(c);
    const r = await python(code, [], (t) => c.say(t));
    c.done(r.ok, r.out || (r.files.length ? "" : "It printed nothing.")); c.open = true;
    for (const f of r.files || []) {
      const ext = f.name.split(".").pop().toLowerCase();
      const url = `data:${PIC.test(f.name) ? "image/" + (ext === "jpg" ? "jpeg" : ext) : "application/octet-stream"};base64,${f.b64}`;
      box.append(el("a", { href: url, download: f.name }, PIC.test(f.name) ? el("img", { src: url, alt: f.name }) : "Download " + f.name));
    }
  }

  /* ---------- attached sound and video ---------- */
  const isVideo = (f) => f.type.startsWith("video/");
  const isSound = (f) => f.type.startsWith("audio/") && !/midi|wav|mpeg|mp3/.test(f.type);
  const stem = (n) => n.replace(/\.\w+$/, "");

  // Any sound the browser can read becomes a small mono WAV that the assistant can hear.
  async function wav(file, name, most = 240) {
    const ctx = new AudioContext();
    try {
      const sound = await ctx.decodeAudioData(await file.arrayBuffer());
      const rate = 16000, seconds = Math.min(sound.duration, most);
      const off = new OfflineAudioContext(1, Math.max(1, Math.floor(seconds * rate)), rate);
      const src = off.createBufferSource(); src.buffer = sound; src.connect(off.destination); src.start();
      const data = (await off.startRendering()).getChannelData(0);
      const v = new DataView(new ArrayBuffer(44 + data.length * 2));
      const text = (at, s) => [...s].forEach((c, i) => v.setUint8(at + i, c.charCodeAt(0)));
      text(0, "RIFF"); v.setUint32(4, 36 + data.length * 2, true); text(8, "WAVEfmt "); v.setUint32(16, 16, true);
      v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true);
      v.setUint16(32, 2, true); v.setUint16(34, 16, true); text(36, "data"); v.setUint32(40, data.length * 2, true);
      data.forEach((x, i) => v.setInt16(44 + i * 2, Math.max(-1, Math.min(1, x)) * 32767, true));
      return new File([v], name, { type: "audio/wav" });
    } finally { ctx.close(); }
  }

  const once = (target, name, ms = 15000) => new Promise((ok, no) => {
    const late = setTimeout(() => no(new Error("This video could not be read by your browser.")), ms);
    target.addEventListener(name, () => { clearTimeout(late); ok(); }, { once: true });
    target.addEventListener("error", () => { clearTimeout(late); no(new Error("This video could not be read by your browser.")); }, { once: true });
  });
  async function load(blob) {
    const v = el("video", { src: URL.createObjectURL(blob), muted: true, playsInline: true, preload: "auto" });
    const got = once(v, "loadeddata"); v.load(); await got;
    return v;
  }

  // What a video becomes: a few still pictures with their times, its sound, and the video itself if small enough.
  async function split(file) {
    const out = [];
    try {
      const v = await load(file), length = Number.isFinite(v.duration) ? v.duration : 0;
      const c = el("canvas"), k = Math.min(1, 900 / Math.max(v.videoWidth, v.videoHeight));
      c.width = Math.max(2, v.videoWidth * k); c.height = Math.max(2, v.videoHeight * k);
      const g = c.getContext("2d"), n = length > 30 ? 5 : length > 6 ? 4 : 3;
      for (let i = 0; i < n; i++) {
        const t = length * (i + 0.5) / n, there = once(v, "seeked");
        v.currentTime = t; await there; g.drawImage(v, 0, 0, c.width, c.height);
        const blob = await new Promise((ok) => c.toBlob(ok, "image/jpeg", 0.8));
        out.push(new File([blob], `${stem(file.name)} at ${Math.floor(t / 60)}m${String(Math.floor(t % 60)).padStart(2, "0")}s.jpg`, { type: "image/jpeg" }));
      }
      URL.revokeObjectURL(v.src);
    } catch (e) { toast(e.message); }
    try { out.push(await wav(file, stem(file.name) + " sound.wav")); } catch { /* silent video, or sound this browser cannot read */ }
    if (file.size <= 24e6) out.unshift(file);
    else toast("The video is larger than 25 MB, so only its pictures and sound are sent.");
    return out.length ? out : [file];
  }
  async function prepare(file) {
    if (isVideo(file)) return split(file);
    if (isSound(file)) { try { return [await wav(file, stem(file.name) + ".wav")]; } catch { /* send as it is */ } }
    return [file];
  }

  /* ---------- video editing ---------- */
  const LOOKS = { grayscale: "grayscale(1)", sepia: "sepia(1)", bright: "brightness(1.25)", contrast: "contrast(1.35)", warm: "sepia(.3) saturate(1.3)" };
  async function video(blob, name, how, say) {
    if (!window.MediaRecorder) throw new Error("This browser cannot record video.");
    const v = await load(blob), length = Number.isFinite(v.duration) ? v.duration : 90;
    const speed = Math.min(2, Math.max(0.5, +how.speed || 1));
    const from = Math.min(Math.max(0, +how.start || 0), length), to = Math.min(+how.end || length, length, from + 90 * speed);
    if (to - from < 0.2) throw new Error("The start and end leave nothing to keep.");
    const wide = Math.min(1280, Math.max(160, +how.width || v.videoWidth)), c = el("canvas");
    c.width = wide - (wide % 2); c.height = Math.round(wide * v.videoHeight / v.videoWidth / 2) * 2;
    const g = c.getContext("2d");
    const draw = () => {
      g.filter = LOOKS[how.look] || "none"; g.drawImage(v, 0, 0, c.width, c.height); g.filter = "none";
      if (how.caption) {
        const size = Math.max(14, c.height / 16); g.font = `600 ${size}px sans-serif`; g.textAlign = "center";
        g.lineWidth = size / 6; g.strokeStyle = "#000"; g.fillStyle = "#fff";
        g.strokeText(how.caption, c.width / 2, c.height - size, c.width * 0.94); g.fillText(how.caption, c.width / 2, c.height - size, c.width * 0.94);
      }
    };
    const start = once(v, "seeked"); v.currentTime = from || 0.001; await start; draw();
    const stream = c.captureStream(30);
    let ctx = null, note = "";
    if (!how.mute) {
      ctx = new AudioContext(); await Promise.race([ctx.resume(), new Promise((ok) => setTimeout(ok, 800))]);
      if (ctx.state === "running") {
        const out = ctx.createMediaStreamDestination(); v.muted = false;
        ctx.createMediaElementSource(v).connect(out); out.stream.getAudioTracks().forEach((t) => stream.addTrack(t));
      } else note = " The browser did not allow sound, so the result is silent.";
    }
    const type = ["video/webm;codecs=vp9,opus", "video/webm;codecs=vp8,opus", "video/webm", "video/mp4"].find((t) => MediaRecorder.isTypeSupported(t));
    const rec = new MediaRecorder(stream, { mimeType: type, videoBitsPerSecond: Math.min(2_500_000, 80e6 / ((to - from) / speed + 1)) }), parts = [];
    rec.ondataavailable = (e) => parts.push(e.data);
    const stopped = once(rec, "stop", 200000);
    v.playbackRate = speed; rec.start();
    await v.play().catch(() => { v.muted = true; note = " The browser did not allow sound, so the result is silent."; return v.play(); });
    await new Promise((ok) => {
      const late = setTimeout(end, ((to - from) / speed + 15) * 1000);
      function end() { clearTimeout(late); clearInterval(tick); ok(); }
      const tick = setInterval(() => { draw(); say(`Recording ${Math.round(100 * (v.currentTime - from) / (to - from))}%`); if (v.currentTime >= to || v.ended) end(); }, 33);
    });
    v.pause(); rec.stop(); await stopped; ctx?.close(); URL.revokeObjectURL(v.src);
    const ext = type.startsWith("video/mp4") ? "mp4" : "webm";
    return { name: `${stem(name)} edited.${ext}`, blob: new Blob(parts, { type: type.split(";")[0] }), note: `Made ${((to - from) / speed).toFixed(1)} seconds of video.` + note };
  }

  /* ---------- account and memory ---------- */
  let me = "";
  function account(name) {
    me = name || "";
    $("account").lastElementChild.textContent = me || "Sign in";
    $("account").lastElementChild.toggleAttribute("data-raw", !!me);
  }
  const fail = (e) => { $("aerr").textContent = e.message; };
  async function memories() {
    const list = await api("/memory");
    $("mlistmine").replaceChildren(...(list.length ? list.map((m) => el("div", { className: "src" },
      el("p", { textContent: (m.kind === "skill" ? "Skill: " : "") + m.text.slice(0, 300) }),
      iconBtn("edit", "Change this", () => {
        const text = prompt("Change what the assistant remembers", m.text);
        if (text?.trim()) api("/memory/" + m.id, { method: "PUT", json: { text } }).then(memories, fail);
      }),
      iconBtn("bin", "Forget this", () => api("/memory/" + m.id, { method: "DELETE" }).then(memories, fail)))) : [el("p", { textContent: "Nothing yet. Tell the assistant about yourself, or add it here." })]));
  }
  async function show() {
    $("aerr").textContent = "";
    for (const i of $("acc").querySelectorAll("input")) i.value = "";
    $("aout").hidden = !!me; $("ain").hidden = !me; $("awho").textContent = me;
    $("acc").showModal();
    if (me) await memories().catch(fail);
  }
  function wire() {
    $("account").onclick = () => { if (phone()) side(false); show(); };
    const enter = (what) => async (e) => {
      e.preventDefault();
      try { await api("/account/" + what, { json: { name: $("aname2").value, password: $("apass").value } }); $("acc").close(); await start(); fresh(); toast("Signed in"); }
      catch (x) { fail(x); }
    };
    $("alogin").onclick = enter("login");
    $("aregister").onclick = enter("register");
    $("alogout").onclick = async () => { await api("/account/logout", { json: {} }); $("acc").close(); await start(); fresh(); toast("Signed out"); };
    $("madd").onclick = () => api("/memory", { json: { text: $("mtext").value } }).then(() => { $("mtext").value = ""; return memories(); }).catch(fail);
    $("apsave").onclick = () => api("/account/password", { json: { old: $("apold").value, new: $("apnew").value } }).then(() => { $("apold").value = $("apnew").value = ""; toast("Password changed"); }, fail);
    $("adel").onclick = () => {
      if (!confirm("Delete your account with all its chats, files and memory? This cannot be undone.")) return;
      api("/account/delete", { json: { password: $("adelpass").value } }).then(async () => { $("acc").close(); await start(); fresh(); toast("Account deleted"); }, fail);
    };
  }
  return { card, job, manual, stop, prepare, account, wire, video, python };
})();
