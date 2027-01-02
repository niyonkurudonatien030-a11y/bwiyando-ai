import { LANGUAGES, GROUPS, byId, canRun } from "./languages.js";
import { highlight } from "./highlight.js";

const $ = (selector) => document.querySelector(selector);
const runnable = LANGUAGES.filter(canRun);

// ---- small helpers

/** Create an element: make("a", { href: "#" }, "text", child, ...) */
function make(tag, properties = {}, ...children) {
  const element = Object.assign(document.createElement(tag), properties);
  element.append(...children);
  return element;
}

const outside = (href, text, name) =>
  make("a", { href, target: "_blank", rel: "noopener", ariaLabel: `${name}: ${text}` }, text);

// Browser storage can be switched off, so every use is protected.
const memory = {
  get(key) { try { return localStorage.getItem(`indimi:${key}`); } catch { return null; } },
  set(key, value) { try { localStorage.setItem(`indimi:${key}`, value); } catch { /* not saved */ } },
  remove(key) { try { localStorage.removeItem(`indimi:${key}`); } catch { /* nothing saved */ } },
};

let toastTimer;
function toast(message) {
  $("#toast").textContent = message;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $("#toast").textContent = ""; }, 3000);
}

const samples = new Map();
function sampleOf(language, file = language.file) {
  if (!samples.has(file)) {
    const loading = fetch(`samples/${file}`).then((response) => {
      if (!response.ok) throw new Error("missing sample");
      return response.text();
    });
    loading.catch(() => samples.delete(file));
    samples.set(file, loading);
  }
  return samples.get(file);
}

// Share links hold the program after the "#", which browsers never send
// to the server.
function encode(text) {
  let binary = "";
  for (const byte of new TextEncoder().encode(text)) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}
function decode(text) {
  const binary = atob(text.replace(/-/g, "+").replace(/_/g, "/"));
  return new TextDecoder().decode(Uint8Array.from(binary, (letter) => letter.charCodeAt(0)));
}

function fillLanguages(select) {
  for (const [group, title] of Object.entries(GROUPS)) {
    const options = runnable.filter((language) => language.group === group)
      .map((language) => new Option(language.name, language.id));
    if (options.length) {
      const box = make("optgroup", { label: title });
      box.append(...options);
      select.append(box);
    }
  }
}

// ---- languages page

let group = "";

function drawCards() {
  const words = $("#search").value.trim().toLowerCase();
  const shown = LANGUAGES.filter((language) =>
    (!group || language.group === group) &&
    `${language.name} ${language.about} ${GROUPS[language.group]}`.toLowerCase().includes(words));
  $("#cards").replaceChildren(...Object.entries(GROUPS).flatMap(([id, title]) => {
    const members = shown.filter((language) => language.group === id);
    return members.length ? [make("section", { className: `group ${id}` },
      make("h2", {}, title), make("div", { className: "grid" }, ...members.map(card)))] : [];
  }));
  if (!shown.length) {
    $("#cards").append(make("p", { className: "none" }, "No language matches. Try a shorter word."));
  }
}

function card(language) {
  const links = make("div");
  if (canRun(language)) {
    links.append(make("a", { className: "go", href: `#/code/${language.id}`,
      ariaLabel: `Write ${language.name}` }, "Write code"));
  } else if (language.play) {
    const go = outside(language.play, "Run on its site", language.name);
    go.className = "go";
    links.append(go);
  }
  links.append(outside(language.site, "Official site", language.name),
    outside(language.docs, "Documentation", language.name));
  return make("article", { className: "card" },
    make("h3", {}, language.name, make("span", {}, String(language.year))),
    make("p", {}, language.about), links);
}

function setUpLanguages() {
  $("#count").textContent = `${runnable.length} languages run right here. ` +
    `${LANGUAGES.length - runnable.length} more have links to their own tools.`;
  $("#search").addEventListener("input", drawCards);
  for (const [id, title] of [["", "All"], ...Object.entries(GROUPS)]) {
    const button = make("button", { ariaPressed: String(id === group) }, title);
    button.addEventListener("click", () => {
      group = id;
      for (const other of $("#groups").children) other.ariaPressed = String(other === button);
      drawCards();
    });
    $("#groups").append(button);
  }
  drawCards();
}

// ---- editor

const source = $("#source");
let current = null;     // the language in the editor
let opening = 0;        // ignores slow answers for a language already left

function paint() {
  const code = source.value;
  $("#paint").innerHTML = highlight(code, current) + "\n";
  const lines = code.split("\n").length;
  $("#gutter").textContent = Array.from({ length: lines }, (_, i) => i + 1).join("\n");
}

function keepCode() {
  memory.set(`code:${current.id}`, source.value);
}

/** Change text so that Ctrl+Z still works. */
function insert(text) {
  source.focus();
  if (!document.execCommand("insertText", false, text)) {
    source.setRangeText(text, source.selectionStart, source.selectionEnd, "end");
    source.dispatchEvent(new Event("input"));
  }
}

function replaceAll(text) {
  source.value = text;
  source.dispatchEvent(new Event("input"));
}

let leaveWithTab = false;
source.addEventListener("keydown", (event) => {
  if (event.key === "Escape") { leaveWithTab = true; return; }
  if (event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return;
  const tab = current.id === "go" ? "\t" : ["ruby", "dart", "lua", "elixir", "html", "javascript", "typescript"]
    .includes(current.id) ? "  " : "    ";
  if (event.key === "Tab" && !leaveWithTab) {
    event.preventDefault();
    const start = source.value.lastIndexOf("\n", source.selectionStart - 1) + 1;
    const end = source.selectionEnd;
    const block = source.value.slice(start, end);
    if (event.shiftKey) {
      const less = block.replace(new RegExp(`^(\\t| {1,${tab.length === 2 ? 2 : 4}})`, "gm"), "");
      if (less !== block) {
        source.setSelectionRange(start, end);
        insert(less);
      }
    } else if (block.includes("\n") && source.selectionStart !== end) {
      source.setSelectionRange(start, end);
      insert(block.replace(/^(?=.)/gm, tab));
      source.setSelectionRange(start, source.selectionEnd);
    } else {
      insert(tab);
    }
  } else if (event.key === "Enter") {
    event.preventDefault();
    const before = source.value.slice(0, source.selectionStart);
    const line = before.slice(before.lastIndexOf("\n") + 1);
    const indent = line.match(/^[ \t]*/)[0];
    insert(`\n${indent}${/[{([:]\s*$/.test(line) ? tab : ""}`);
  }
  leaveWithTab = false;
});
source.addEventListener("input", () => { paint(); keepCode(); });

async function openLanguage(language, sharedCode) {
  const ticket = ++opening;
  stop();
  current = language;
  memory.set("last", language.id);
  $("#language").value = language.id;
  $("#site").href = language.site;
  $("#docs").href = language.docs;
  $("#input-box").hidden = language.browser === "html";
  $("#preview").hidden = true;
  clearStage();
  $("#examples").hidden = !language.examples;
  $("#examples").replaceChildren(new Option("Examples", ""),
    ...(language.examples ?? []).map(([title, file]) => new Option(title, file)));
  $("#result").replaceChildren();
  say("Press Run to see the result here.");
  loadVersions(language, ticket);

  let code = sharedCode ?? memory.get(`code:${language.id}`);
  if (code === null) {
    source.value = "";
    paint();
    try { code = await sampleOf(language); } catch { code = ""; }
    if (ticket !== opening) return;
    if (source.value) return;   // the visitor already started typing
  }
  source.value = code;
  paint();
  $("#editor").scrollTo(0, 0);
}

async function loadVersions(language, ticket) {
  const select = $("#version");
  const here = new Option("This browser", "browser");
  const first = language.browser === "python" ? [new Option("Automatic", ""), here]
    : language.browser ? [here] : [new Option("Newest", "")];
  select.replaceChildren(...first);
  if (!language.wandbox && !language.godbolt) return;
  try {
    const response = await fetch(`api/versions?language=${language.id}`);
    const { versions } = await response.json();
    if (ticket !== opening || !versions) return;
    if (!language.browser) select.replaceChildren();
    select.append(...versions.map((version) => new Option(version.label, version.id)));
  } catch { /* "Newest" still works */ }
}

// ---- running

let stopRun = null;   // stops the program that is running, if any

function say(text, kind = "") {
  $("#status").textContent = text;
  $("#status").className = kind;
}

function setBusy(stopper) {
  stopRun = stopper;
  $("#run").textContent = stopper ? "Stop" : "Run";
  $("#run").classList.toggle("busy", Boolean(stopper));
}

function stop() {
  const stopper = stopRun;
  if (!stopper) return;
  setBusy(null);
  stopper();
  say("Stopped.");
}

function addOutput(title, text, className = "") {
  if (!text) return;
  $("#result").append(make("h2", {}, title), make("pre", { className }, text));
}

async function start() {
  if (stopRun) return stop();
  if (!source.value.trim()) return say("Write some code first.", "bad");
  $("#result").replaceChildren();
  $("#preview").hidden = true;
  clearStage();
  if (current.browser === "html") return showPage();
  if (current.browser === "python") {
    await serverKnown;
    const choice = $("#version").value;
    if (server.python && ["", "local"].includes(choice)) return runPython(true);
    const [, computerOnly] = source.value.match(COMPUTER_ONLY) ?? [];
    if (computerOnly) {
      return say(`This program uses ${computerOnly}, which only works on a computer. Press Download, then run the file with Python there.`, "bad");
    }
    if (choice === "browser" || (choice === "" && WINDOW_IMPORT.test(source.value))) return runPython(false);
  }
  if ($("#version").value === "browser") return runHere();
  if (!$("#stdin").value && READS[current.id]?.test(source.value)) return converse(session(), []);
  return runOnServer();
}

/** Load one of the two sandboxed pages and give it the program. */
function openFrame(frame, address, message, onMessage) {
  const listen = (event) => {
    if (event.source !== frame.contentWindow) return;
    if (event.data?.ready) frame.contentWindow.postMessage(message, "*");
    else onMessage?.(event.data ?? {});
  };
  addEventListener("message", listen);
  frame.src = `${address}?${Date.now()}`;
  return () => removeEventListener("message", listen);
}

// Python programs with these imports run in the browser, where windows and
// charts can be drawn. The others run on Wandbox, which starts faster.
const WINDOW_IMPORT = /^[ \t]*(?:from|import)[ \t]+(?:[\w.]+[ \t]*,[ \t]*)*(tkinter|turtle|numpy|matplotlib|pandas|scipy|sympy|sklearn|PIL)\b/m;
const COMPUTER_ONLY = /^[ \t]*(?:from|import)[ \t]+(PySide\d|PyQt\d|pygame|kivy|wx|customtkinter|pyautogui|serial)\b/m;
const PYTHON_FILES = ["indimi_loop.py", "indimi_mpl.py", "indimi_tkagg.py", "turtle.py",
  ...["__init__", "constants", "font", "messagebox", "simpledialog", "filedialog", "colorchooser", "scrolledtext", "ttk"]
    .map((name) => `tkinter/${name}.py`)];

let pythonFiles;
function loadPythonFiles() {
  pythonFiles ??= Promise.all(PYTHON_FILES.map(async (name) => {
    const response = await fetch(`python/${name}`);
    if (!response.ok) throw new Error("missing file");
    return [name, await response.text()];
  })).then(Object.fromEntries);
  pythonFiles.catch(() => { pythonFiles = undefined; });
  return pythonFiles;
}

/** A place to print text while a program runs. */
function printer() {
  const output = make("pre");
  $("#result").append(make("h2", {}, "Output"), output);
  return {
    add(parts = []) {
      for (const part of parts) {
        output.append(make("span", { className: part.kind === "out" ? "" : "error" }, part.text));
      }
    },
    end(text) { if (!output.textContent) output.textContent = text; },
  };
}

// What this server can do. In local mode it runs programs on this computer.
let server = { local: false, python: "", ownPyodide: false };
const serverKnown = fetch("api/health").then((response) => response.json())
  .then((answer) => { server = answer; if (server.local) document.body.classList.add("local"); }).catch(() => {});

/** Run Python on this computer and pass messages to and from its windows. */
function connectLocal(frame) {
  const controller = new AbortController();
  let session = "", sending = Promise.resolve();
  const post = (address, data) => fetch(address, { method: "POST", signal: controller.signal,
    headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
  const give = (data) => frame.contentWindow?.postMessage({ fromPython: data }, "*");
  const read = async () => {
    try {
      const response = await post("api/local/start",
        { code: source.value, stdin: $("#stdin").value, width: $("#stage").clientWidth });
      if (!response.ok) throw new Error((await response.json()).error);
      const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
      for (let rest = ""; ;) {
        const { value, done } = await reader.read();
        if (done) break;
        const lines = (rest + value).split("\n");
        rest = lines.pop();
        for (const line of lines) {
          const message = JSON.parse(line);
          if (message.session) session = message.session;
          give(message);
        }
      }
      give({ done: true, ok: false, reason: "Indimi was closed on this computer" });
    } catch (error) {
      if (error.name !== "AbortError") give({ done: true, ok: false, reason: error.message.replace(/\.$/, "") });
    }
  };
  return {
    read,
    // One after the other, so that typed letters keep their order.
    send(event) { sending = sending.then(() => post("api/local/event", { session, event })).catch(() => {}); },
    stop() { controller.abort(); },
  };
}

let clearStage = () => {};
async function runPython(onComputer) {
  clearStage();
  let stopped = false;
  const stopper = () => { stopped = true; clearStage(); };
  setBusy(stopper);
  say("Starting Python…");
  let files = {};
  try { if (!onComputer) files = await loadPythonFiles(); } catch {
    if (!stopped) { setBusy(null); say("The server could not be reached. Check your internet connection, then run again.", "bad"); }
    return;
  }
  if (stopped) return;
  const output = printer();
  const frame = make("iframe", { className: "waiting", title: "Windows of the program" });
  frame.sandbox = "allow-scripts allow-downloads";
  const home = server.ownPyodide ? new URL("pyodide/", document.baseURI).href : "";
  const message = onComputer ? { local: true }
    : { code: source.value, stdin: $("#stdin").value, files, width: $("#stage").clientWidth, home };
  const place = onComputer ? "Ran on this computer." : "Ran in this browser.";
  const link = onComputer ? connectLocal(frame) : null;
  let opened = false;
  const close = openFrame(frame, "run-python.html", message, (data) => {
    if (data.toPython) return link?.send(data.toPython);
    output.add(data.parts);
    if (data.status) say(data.status);
    if (data.height) frame.style.height = `${Math.min(900, Math.max(240, data.height))}px`;
    if (data.window) {
      opened = true;
      frame.className = "";
      $(".right").classList.add("windowed");
      if (innerWidth <= 820) $("#status").scrollIntoView({ block: "start" });
    }
    if (data.done) {
      if (stopRun === stopper) setBusy(null);
      if (data.reason) say(`${data.reason}.`, "bad");
      else if (!data.ok && $("#result").textContent.includes("EOFError")) say("The program waits for typed values. Write them in \"Input for the program\", then run again.", "bad");
      else if (!data.ok && onComputer && missing()) say(`${missing()} is not installed. In a terminal, type: python -m pip install ${missing()}`, "bad");
      else if (!data.ok) say(`Stopped with an error. ${place}`, "bad");
      else if (data.open) say("Finished. The window no longer answers. To keep it working, end the program with root.mainloop().", "good");
      else say(`Finished. ${place}`, "good");
      output.end(opened ? "The program printed nothing. It used a window." : "The program printed nothing.");
    }
  });
  clearStage = () => { link?.stop(); close(); frame.remove(); $(".right").classList.remove("windowed"); clearStage = () => {}; };
  $("#stage").append(frame);
  if (link) frame.addEventListener("load", link.read, { once: true });
}

/** The library named in a "No module named" error, as pip calls it. */
function missing() {
  const name = $("#result").textContent.match(/No module named '(\w+)/)?.[1];
  return { cv2: "opencv-python", PIL: "pillow", sklearn: "scikit-learn", serial: "pyserial" }[name] ?? name;
}

let closePreview = () => {};
function showPage() {
  closePreview();
  $("#preview").hidden = false;
  closePreview = openFrame($("#preview"), "run-html.html", { code: source.value });
  say("Your page is shown below.", "good");
}

function runHere() {
  const frame = make("iframe", { hidden: true, title: "JavaScript runner" });
  frame.sandbox = "allow-scripts";
  let failed = false;
  const output = printer();
  const message = { code: source.value, stdin: $("#stdin").value };
  const started = performance.now();
  const close = openFrame(frame, "run-js.html", message, (data) => {
    if (data.parts?.some((part) => part.kind === "fail")) failed = true;
    output.add(data.parts);
    if (data.done) {
      close();
      frame.remove();
      setBusy(null);
      const time = `${Math.round(performance.now() - started)} ms, in this browser`;
      if (data.reason) say(`${data.reason}.`, "bad");
      else say(failed ? `Stopped with an error. ${time}` : `Finished. ${time}`, failed ? "bad" : "good");
      output.end("The program printed nothing.");
    }
  });
  setBusy(() => { close(); frame.remove(); });
  say("Running…");
  document.body.append(frame);
}

async function runOnServer() {
  const controller = new AbortController();
  const stopper = () => controller.abort();
  setBusy(stopper);
  say("Compiling and running…");
  try {
    const response = await fetch("api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal: controller.signal,
      body: JSON.stringify({ language: current.id, code: source.value,
        stdin: $("#stdin").value, version: $("#version").value }),
    });
    const result = await response.json();
    if (stopRun !== stopper) return;
    if (result.error) say(result.error, "bad");
    else showResult(result);
  } catch (error) {
    if (error.name !== "AbortError" && stopRun === stopper) {
      say("The server could not be reached. Check your internet connection, then run again.", "bad");
    }
  } finally {
    if (stopRun === stopper) setBusy(null);
  }
}

// A program that reads input is answered one question at a time. It is run again with all the answers
// given so far, and stopped at the next question, so the person sees it like a conversation.
const READS = {
  c: /\b(scanf|fgets)\s*\(/, cpp: /\b(cin|scanf|fgets)\b/, python: /\binput\s*\(|\bsys\.stdin\b/,
  java: /\bScanner\b|\bBufferedReader\b/,
};
const WAITS = 86; // the exit code that means "waiting for an answer"

/** The code with a few lines in front that stop it, instead of failing, when there is no answer yet. */
function waiting(language, code) {
  const leave = "fflush(stdout); exit(86);";
  if (language === "c" || (language === "cpp" && !/std::(scanf|fgets)/.test(code))) {
    const c = [
      "#include <stdio.h>", "#include <stdlib.h>",
      `static int indimi_read(int r) { if (r == EOF && feof(stdin)) { ${leave} } return r; }`,
      `static char *indimi_line(char *s, int n, FILE *f) { char *r = fgets(s, n, f); if (!r && f == stdin && feof(f)) { ${leave} } return r; }`,
      "#define scanf(...) indimi_read(scanf(__VA_ARGS__))",
      "#define fgets(s, n, f) indimi_line(s, n, f)",
    ];
    const cin = language === "cpp" ? [
      "#include <iostream>",
      "namespace { struct IndimiIn : std::streambuf { char c; int underflow() override { int k = getchar();",
      "  if (k == EOF) { std::cout.flush(); " + leave + " } c = k; setg(&c, &c, &c + 1); return (unsigned char)c; } } indimi_in;",
      "struct IndimiHook { IndimiHook() { static std::ios_base::Init init; std::cin.rdbuf(&indimi_in); } } indimi_hook; }",
    ] : [];
    return [...c, ...cin, "#line 1", code].join("\n");
  }
  return code;
}

/** What to show when a run stopped only because it has no answer yet, or null when it really ended. */
function asking(language, result) {
  if ((language === "c" || language === "cpp") && result.exit === WAITS) return { stdout: result.stdout || "", stderr: "" };
  const gone = { python: /EOFError/, java: /NoSuchElementException/ }[language];
  if (gone && !result.ok && gone.test(result.stderr || "")) return { stdout: result.stdout || "", stderr: "" };
  return null;
}

function session() {
  const screen = make("pre"), answer = make("input", { type: "text", autocomplete: "off", ariaLabel: "Your answer" });
  answer.placeholder = "Type your answer";
  const send = make("button", { className: "primary", type: "submit" }, "Send");
  const end = make("button", { type: "button" }, "No more answers");
  const form = make("form", { className: "answer", hidden: true }, answer, send, end);
  $("#result").append(make("h2", {}, "Program"), screen, form);
  return { screen, form, answer, end, shown: "", code: source.value, language: current.id, version: $("#version").value };
}

async function converse(talk, answers, last = false) {
  const controller = new AbortController();
  const stopper = () => { controller.abort(); talk.form.hidden = true; };
  setBusy(stopper);
  talk.form.hidden = true;
  say(answers.length ? "Working…" : "Compiling and running…");
  try {
    const response = await fetch("api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal: controller.signal,
      body: JSON.stringify({ language: talk.language, code: last ? talk.code : waiting(talk.language, talk.code),
        stdin: answers.map((line) => `${line}\n`).join(""), version: talk.version }),
    });
    const result = await response.json();
    if (stopRun !== stopper) return;
    setBusy(null);
    if (result.error) { talk.form.hidden = !answers.length; return say(result.error, "bad"); }
    const more = !last && asking(talk.language, result);
    const out = (more || result).stdout || "";
    // Only what is new is added, so the answers stay where they were typed.
    if (out.startsWith(talk.shown)) talk.screen.append(out.slice(talk.shown.length));
    else talk.screen.replaceChildren(out);
    talk.shown = out;
    if (!more) {
      talk.form.remove();
      if (!talk.screen.textContent) talk.screen.remove();
      return showResult({ ...result, stdout: "" }, true);
    }
    say("The program is waiting for your answer.", "good");
    talk.form.hidden = false;
    talk.form.onsubmit = (event) => {
      event.preventDefault();
      const line = talk.answer.value;
      talk.answer.value = "";
      talk.screen.append(make("b", {}, `${line}\n`));
      converse(talk, [...answers, line]);
    };
    talk.end.onclick = () => converse(talk, answers, true);
    talk.answer.focus();
    talk.form.scrollIntoView({ block: "nearest" });
  } catch (error) {
    if (error.name !== "AbortError" && stopRun === stopper) {
      setBusy(null);
      talk.form.hidden = false;
      say("The server could not be reached. Check your internet connection, then try again.", "bad");
    }
  }
}

function showResult(result, talked = false) {
  const where = `${(result.ms / 1000).toFixed(1)} s, ${result.version}${result.service ? ` on ${result.service}` : ""}`;
  if (result.ok) say(`Finished. ${where}`, "good");
  else if (result.stage === "compile") say(`The code did not compile. ${where}`, "bad");
  else say(`Stopped: ${result.signal || `exit code ${result.exit}`}. ${where}`, "bad");
  addOutput("Output", result.stdout);
  addOutput("Error output", result.stderr, result.ok ? "" : "error");
  addOutput("Compiler messages", result.compiler, result.stage === "compile" ? "error" : "");
  if (!talked && !$("#result").children.length) addOutput("Output", "The program printed nothing.");
  if (innerWidth <= 820) $("#status").scrollIntoView({ block: "start" });
}

function setUpEditor() {
  fillLanguages($("#language"));
  $("#language").addEventListener("change", (event) => { location.hash = `#/code/${event.target.value}`; });
  $("#run").addEventListener("click", start);
  addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter" && !$("#code").hidden) {
      event.preventDefault();
      if (!stopRun) start();
    }
  });
  $("#reset").addEventListener("click", async () => {
    const language = current;
    let sample;
    try { sample = await sampleOf(language); } catch { return toast("The example could not be loaded."); }
    if (current !== language || source.value === sample) return;
    if (source.value.trim() && !confirm("Replace your code with the example?")) return;
    replaceAll(sample);
    memory.remove(`code:${language.id}`);
  });
  $("#examples").addEventListener("change", async (event) => {
    const file = event.target.value, language = current;
    event.target.value = "";
    if (!file) return;
    const known = await Promise.all([...samples.values()].map((sample) => sample.catch(() => "")));
    let sample;
    try { sample = await sampleOf(language, file); } catch { return toast("The example could not be loaded."); }
    if (current !== language) return;
    if (source.value.trim() && !known.includes(source.value) && !confirm("Replace your code with this example?")) return;
    replaceAll(sample);
  });
  $("#open").addEventListener("click", () => $("#file").click());
  $("#file").addEventListener("change", async () => {
    const [file] = $("#file").files;
    $("#file").value = "";
    if (!file) return;
    if (file.size > 100_000) return toast("That file is too big. The limit is 100 KB.");
    replaceAll((await file.text()).replace(/\r\n?/g, "\n"));
  });
  $("#download").addEventListener("click", () => {
    const address = URL.createObjectURL(new Blob([source.value], { type: "text/plain" }));
    make("a", { href: address, download: `main.${current.file.split(".")[1]}` }).click();
    setTimeout(() => URL.revokeObjectURL(address), 1000);
  });
  $("#copy").addEventListener("click", () => copy(source.value, "Code copied."));
  $("#share").addEventListener("click", () => {
    const link = `${location.href.split("#")[0]}#/code/${current.id}?c=${encode(source.value)}`;
    if (link.length > 16_000) return toast("This program is too long for a link. Use Download.");
    copy(link, "Share link copied.");
  });
}

async function copy(text, message) {
  try {
    await navigator.clipboard.writeText(text);
    toast(message);
  } catch {
    toast("Your browser did not allow copying.");
  }
}

// ---- compare page

async function drawListing(section) {
  const language = byId.get(section.querySelector("select").value);
  const listing = section.querySelector("pre");
  section.querySelector("a").href = `#/code/${language.id}`;
  let code;
  try { code = await sampleOf(language); } catch { code = "The example could not be loaded."; }
  if (section.querySelector("select").value === language.id) listing.innerHTML = highlight(code, language);
}

function setUpCompare() {
  document.querySelectorAll(".pair section").forEach((section, index) => {
    const select = section.querySelector("select");
    fillLanguages(select);
    select.value = ["python", "c"][index];
    select.addEventListener("change", () => drawListing(section));
  });
}

// ---- pages, chosen by the address after "#"

function route() {
  const [path, query = ""] = location.hash.slice(1).split("?");
  const [, page = "", id = ""] = path.split("/");
  const view = ["code", "compare"].includes(page) ? page : "languages";
  for (const main of document.querySelectorAll("main")) main.hidden = main.id !== view;
  for (const link of document.querySelectorAll("nav a")) {
    if (link.dataset.view === view) link.ariaCurrent = "page";
    else link.removeAttribute("aria-current");
  }
  if (view === "compare") document.querySelectorAll(".pair section").forEach(drawListing);
  if (view !== "code") return stop();

  const wanted = byId.get(id) ?? byId.get(memory.get("last"));
  const language = wanted && canRun(wanted) ? wanted : byId.get("python");
  const shared = new URLSearchParams(query).get("c");
  if (shared) {
    let code;
    try { code = decode(shared); } catch { toast("This share link is damaged."); }
    openLanguage(language, code);
    // Clean the address, so that a reload does not undo later changes.
    history.replaceState(null, "", `#/code/${language.id}`);
    if (code !== undefined) serverKnown.then(() => say(server.local
      ? "This code came from a share link. It would run on your computer and could change your files. Run it only if you trust it."
      : "This code came from a share link. Read it before you run it.", server.local ? "bad" : ""));
  } else if (language !== current) {
    openLanguage(language);
  }
}

setUpLanguages();
setUpEditor();
setUpCompare();
addEventListener("hashchange", route);
route();

// A program made in the Bwiyando AI chat: ?file=<id>&name=<file name>
const asked = new URLSearchParams(location.search);
if (asked.get("file")) {
  const name = asked.get("name") ?? "", ending = name.split(".").pop().toLowerCase();
  const more = { h: "c", cc: "cpp", hpp: "cpp", ino: "cpp", htm: "html", f95: "fortran", pl: "perl" };
  const language = byId.get(more[ending]) ?? runnable.find((one) => one.file.toLowerCase().endsWith(`.${ending}`)) ?? byId.get("python");
  fetch(`/api/files/${encodeURIComponent(asked.get("file"))}`).then((answer) => (answer.ok ? answer.text() : Promise.reject()))
    .then((code) => { location.hash = `#/code/${language.id}?c=${encode(code)}`; })
    .catch(() => toast("This file no longer exists."));
}
