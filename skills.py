"""The owner's own tools as functions that the language model can call."""
import json
import os
import re
import subprocess

import compilers
import filemaker
import hub
import ikiyando

HERE = os.path.dirname(os.path.abspath(__file__))
S, N, I = {"type": "string"}, {"type": "number"}, {"type": "integer"}


def _fn(name, desc, props, need=()):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": props, "required": list(need)}}}


D = lambda t, d: {**t, "description": d}
TOOLS = [
    _fn("calculate", "Exact mathematics with every step and a check. Use it for any calculation that matters instead of working it out yourself. "
        "Operations: evaluate, solve, system (equations separated by ;), factor, expand, simplify, apart (partial fractions), derivative, integral, limit, "
        "taylor, laplace, inverse_laplace, fourier (upper = half period L), ode (write y' and y''; initial = 'y(x0), y\\'(x0)'; at = x0; upper = end), "
        "pde (values: kind heat|wave|laplace|adv|class and f,g,c,L,T,a0,aL...), matrix_det, matrix_inv, matrix_eig, matrix_rref, matrix_mul, matrix_solve, "
        "statistics (values: test desc|reg|ci|t1|t2|anova|chi|count|bayes, x, y, kind, at, alpha, mu0, n, r, pa, pba, pbn), "
        "distribution (values: name normal|t|chi2|F|exp|uniform|weibull|binom|poisson|geom|hyper, its parameters, find le|ge|bt|eq|inv, a, b), "
        "logic (Boolean expression such as A'B+C), base (values.from), formula (106 engineering formulas: expression = words to search, "
        "variable = unknown, values = known quantities), program (small language: input, print, for, while, if, solve).",
        {"operation": S, "expression": D(S, "Such as x^2*sin(x), e^(-t), sqrt(2)"), "variable": S, "lower": S, "upper": S, "at": S, "order": I, "initial": S,
         "a": D(S, "Matrix A: rows separated by ;"), "b": D(S, "Matrix B"), "values": {"type": "object", "description": "Named values"},
         "chart": D({"type": "boolean"}, "true to also make a graph")}, ["operation"]),
    _fn("solve_circuit", "Solve and draw an electronic circuit from a netlist. Gives voltages, currents, power, the Kirchhoff equations, graphs, and a "
        "file that opens in the live circuit simulator. One part per line, 0 is ground: 'R1 in out 1k', 'C1 out 0 1u', 'L1 a b 10m', 'V1 in 0 12', "
        "'V1 in 0 SIN offset amplitude hertz', 'V1 in 0 SQUARE low high hertz duty', 'V1 in 0 STEP 0 5 0', 'D1 anode cathode SI|LED|SCHOTTKY', "
        "'Z1 anode cathode 5.1', 'Q1 collector base emitter NPN 100', 'M1 drain gate source NMOS threshold K', 'U1 in+ in- out OPAMP -15 15', "
        "'U1 in gnd out REG 5', 'U1 gnd trig out reset ctrl thr dis vcc 555', 'U1 a b y AND 5' (also OR NAND NOR XOR, NOT a y), 'T1 p1 p2 s1 s2 ratio', "
        "'S1 a b ON'. Extra lines ask for more: '.tran 10m', '.ac 10 100k', '.phasor 50', '.sweep V1 0 15', '.thevenin a b', '.probe out in'.",
        {"title": S, "netlist": S}, ["netlist"]),
    _fn("run_code", "Compile and run a program and see what it prints. Languages: " + ", ".join(
        x["id"] for x in compilers.LANGUAGES.values() if x.get("wandbox") or x.get("godbolt")) + ". No internet, files or extra libraries inside. "
        "Test code before you give it. Set filename to also give the person the program, which they can open in Indimi. "
        "tkinter, turtle, numpy and matplotlib programs run only in Indimi: give those with create_file.",
        {"language": S, "code": S, "stdin": S, "filename": S}, ["language", "code"]),
    _fn("ikiyando_lookup", "The dictionary of 68,000 entries: Ikiyando scientific words (approved or only proposed), everyday Kinyarwanda and Kirundi. "
        "Search English, Kinyarwanda, Kirundi or Ikiyando words. Use it before writing any technical word in Kinyarwanda, Kirundi or Ikiyando.",
        {"words": {"type": "array", "items": S}}, ["words"]),
    _fn("ikiyando_check", "Check an Ikiyando, Kinyarwanda or Kirundi text for agreement, sound rules, English words and words that were replaced.", {"text": S}, ["text"]),
    _fn("ikiyando_guide", "Grammar lessons, naming rules for science (elements, compounds, units, biology), example sentences, proverbs. "
        "topic is a rule code such as K2 or I6, or words. topic 'translation method' gives the owner's full method for translating books.",
        {"topic": S, "offset": I}, ["topic"]),
    _fn("make_score", "Write sheet music. Give ABC notation (X:1, T:title, C:composer, M:4/4, L:1/8, Q:1/4=96, K:G, the notes, then w: lyrics). No triplets and no > rhythm: write the exact lengths. "
        "Makes a picture, a PDF, a recording and a MusicXML file that opens in Inganzo Studio.",
        {"abc": S, "instrument": D(S, "grand, bright, epiano, organ, strings or inanga (Rwandan trough zither)")}, ["abc"]),
    _fn("make_beat", "Make a beat or song with Ingoma Studio: a recording and a project that opens in Ingoma Studio. Drum lines have 16 characters per bar, "
        "x = hit, X = loud, . = silence. Notes look like 'A1:2 R:1 C2:1' (note:beats), chords '[A3,C4,E4]:4'.",
        {"title": S, "bpm": I, "bars": D(I, "1 to 4 bars that repeat"), "repeats": D(I, "how many times, 1 to 8"),
         "drums": {"type": "object", "description": "Keys: kick, snare, clap, hat, openhat, tom, rim, shaker"},
         "bass": S, "chords": S, "melody": S, "swing": D(N, "0 to 0.5"), "chord_sound": D(S, "piano, epiano, organ, strings or inanga")}, ["title", "bpm", "bars"]),
    _fn("open_tool", "Show a button that opens one of the apps: the tools in this site, when the person wants to work by hand, and the sister websites. " + " ".join(
        f"{a['id']}: {a['about']}" for a in hub.CATALOG), {"tool": {"type": "string", "enum": hub.ALL}}, ["tool"]),
]
OWNER = [_fn("read_my_code", "Read the source code of the owner's own projects: p61 (piano firmware in C) or urubuga (desktop browser in Python). "
             "Without a file it lists the files.", {"project": {"type": "string", "enum": ["p61", "urubuga"]}, "file": S, "offset": I}, ["project"])]
NAMES = {t["function"]["name"] for t in TOOLS + OWNER}


def label(name, a):
    g = lambda k: str(a.get(k) or "")[:70]
    return {"calculate": f"Calculating: {g('operation').replace('_', ' ')} {g('expression')}".strip(), "solve_circuit": f"Solving the circuit {g('title')}".strip(),
            "run_code": f"Running {g('language')} code", "ikiyando_lookup": "Looking in the dictionary for " + ", ".join(map(str, a.get("words") or []))[:80],
            "ikiyando_check": "Checking the Ikiyando text", "ikiyando_guide": f"Reading the language rules: {g('topic')}", "make_score": "Writing the score",
            "make_beat": f"Making the beat {g('title')}", "open_tool": f"Finding the tool {g('tool')}", "read_my_code": f"Reading {g('project')} {g('file')}"}.get(name, name)


def engine(request):
    """Ask engine/engine.js. A separate process, so an endless calculation can be stopped."""
    try:
        r = subprocess.run([os.environ.get("NODE_PATH_BIN") or "node", "--max-old-space-size=160", os.path.join(HERE, "engine", "engine.js")],
                           input=json.dumps(request), capture_output=True, text=True, encoding="utf-8", timeout=25)
    except FileNotFoundError:
        raise ValueError("Node.js is not installed on this server, so the calculator engine cannot run. The calculator screen still works.")
    except subprocess.TimeoutExpired:
        raise ValueError("This calculation took longer than 25 seconds and was stopped.")
    try:
        out = json.loads(r.stdout)
    except ValueError:
        raise ValueError("The calculation used too much memory or failed.")
    if out.get("error"):
        raise ValueError(out["error"])
    return out


def _table(t):
    return "\n".join(" | ".join(r) for r in [t["head"]] + t["rows"]) if t else ""


def _worked(o):
    out = []
    if o.get("given"):
        out.append("Given: " + "; ".join(o["given"]))
    if o.get("find"):
        out.append("Find: " + o["find"])
    out += [f"Step {i}. " + " : ".join(x for x in s if x) for i, s in enumerate(o.get("steps") or [], 1)]
    if o.get("answer"):
        out.append("Answer: " + "\n".join(o["answer"]))
    out += [_table(o.get("table"))] + ["Check: " + c for c in o.get("check") or []] + ([o["note"]] if o.get("note") else [])
    return "\n".join(x for x in out if x)


SEEN = "The person already sees the files below your answer."


def run(name, a, ctx, save):
    if name == "calculate":
        o = engine({**a, "tool": "calculate"})
        for i, svg in enumerate(o.get("charts") or []):
            save(ctx, f"graph{i + 1 if i else ''}.svg", svg.encode(), svg)
        return _worked(o)[:14000] + ("\nA graph was made. " + SEEN if o.get("charts") else "") + "\nShow the person the steps, in your own order and their language."
    if name == "solve_circuit":
        title = filemaker.clean_name(a.get("title") or "Circuit", "Circuit")
        o, out = engine({"tool": "circuit", "netlist": a["netlist"]}), []
        for r in o["results"]:
            out.append(f"=== {r['analysis']} ===\n" + (f"This did not work: {r['error']}" if r.get("error") else _worked(r)))
            for i, svg in enumerate(r.get("charts") or []):
                save(ctx, f"{title} {r['analysis'].lower()}{' ' + str(i + 1) if i else ''}.svg", svg.encode(), svg)
        if o.get("drawing"):
            save(ctx, title + ".circuit", o["drawing"].encode(), o["drawing"])
            out.append("The circuit file opens in the live simulator. " + SEEN)
        else:
            out.append("The live simulator has no matching part, so there is no circuit file.")
        return "\n\n".join(out)[:16000]
    if name == "run_code":
        lang = compilers.language(a["language"])
        if hub.too_many(ctx["owner"], 15):
            raise ValueError("Too many programs in one minute. Wait a little.")
        try:
            r = compilers.run(lang, a["code"], a.get("stdin") or "")
            out = f"{lang['name']}, {r['version']} on {r['service']}: " + ("finished" if r["ok"] else "stopped at compiling" if r["stage"] == "compile" else f"failed, exit code {r['exit']} {r['signal']}")
            for k, t in (("compiler", "Compiler messages"), ("stdout", "Output"), ("stderr", "Errors")):
                if r[k].strip():
                    out += f"\n{t}:\n{r[k][:6000]}"
            if r["ok"] and not r["stdout"].strip():
                out += "\nIt printed nothing."
        except compilers.ServiceError as e:
            out = f"The program did not run: {e}. Say that it is not tested."
        if a.get("filename"):
            fn = filemaker.clean_name(a["filename"])
            save(ctx, fn, a["code"].encode(), a["code"])
            out += f"\n{fn} was given to the person with a button to open it in Indimi."
        return out
    if name == "ikiyando_lookup":
        w = a["words"]
        return ikiyando.lookup(w if isinstance(w, list) else re.split(r"[,;\n]", str(w))) + "\n\n" + ikiyando.POLICY
    if name == "ikiyando_check":
        return ikiyando.check(a["text"])
    if name == "ikiyando_guide":
        return ikiyando.guide(a["topic"], a.get("offset"))
    if name == "make_score":
        return score(a, ctx, save)
    if name == "make_beat":
        return beat(a, ctx, save)
    if name == "open_tool":
        t = next((x for x in hub.CATALOG if x["id"] == a["tool"]), None)
        if not t:
            raise ValueError("There is no such tool.")
        if t["id"] in hub.SITES and not hub.address(t["id"]):
            return f"The website address of {t['name']} is not known yet. The owner can add it under Tools."
        if t["id"] not in ctx["apps"]:
            ctx["apps"].append(t["id"])
        return f"The person sees a button that opens {t['name']}."
    if name == "read_my_code":
        if not ctx.get("admin"):
            return "Only the owner can read this."
        folder = os.path.join(HERE, "knowledge", a["project"] if a["project"] in ("p61", "urubuga") else "p61")
        have = sorted(os.listdir(folder))
        if not a.get("file"):
            return "Files: " + ", ".join(have)
        if a["file"] not in have:
            raise ValueError("No such file. Files: " + ", ".join(have))
        t, k = open(os.path.join(folder, a["file"]), encoding="utf-8").read(), max(0, int(a.get("offset") or 0))
        return t[k:k + 24000] + (f"\n[More follows. Continue with offset {k + 24000}.]" if k + 24000 < len(t) else "")
    return "There is no such tool."


def score(a, ctx, save):
    m = hub.inganzo()
    try:
        sc = m.abc.from_abc(a["abc"].replace("\\n", "\n"))
    except (ValueError, IndexError, KeyError) as e:
        raise ValueError(f"The ABC notation could not be read ({e}). Check the header lines and the notes.")
    if not any(ev.kind == "note" for p in sc.parts for me in p.measures for ev in me.events):
        raise ValueError("The ABC notation has no notes.")
    voices = m.synth.VOICES
    for p in sc.parts:
        p.instrument = a.get("instrument") if a.get("instrument") in voices else "grand"
    want = sc.measure_ticks()
    odd = [i + 1 for p in sc.parts for i, me in enumerate(p.measures) if me.ticks() > want]
    seconds = max(sum(me.ticks() for me in p.measures) for p in sc.parts) / 480 * 60 / max(sc.tempo, 20)
    base = filemaker.clean_name(sc.title or "Score", "Score")
    svg, _ = m.engrave.to_svg(sc)
    import io
    pdf = io.BytesIO()
    m.engrave.to_pdf(sc, pdf)
    save(ctx, base + ".svg", svg.encode(), "")
    save(ctx, base + ".pdf", pdf.getvalue(), a["abc"])
    save(ctx, base + ".musicxml", m.musicxml.to_musicxml(sc), a["abc"])
    if seconds <= 90:
        with hub.heavy:
            save(ctx, base + ".wav", m.synth.score_to_wav(sc))
    return (f"Made the picture, PDF and MusicXML{' and the recording' if seconds <= 90 else ' (too long for a recording)'}: {sc.n_measures()} bars, {seconds:.0f} seconds. "
            + (f"Bars {odd[:10]} have too many beats: correct the notes and call again. " if odd else "") + SEEN + " The MusicXML opens in Inganzo Studio.")


PATCH = {"piano": 0, "bright": 1, "epiano": 2, "organ": 3, "strings": 4, "inanga": 5}


def beat(a, ctx, save):
    m = hub.ingoma()
    P, bars, reps = m.project, max(1, min(int(a.get("bars") or 1), 4)), max(1, min(int(a.get("repeats") or 2), 8))
    bpm = max(50, min(int(a.get("bpm") or 96), 200))
    while reps > 1 and bars * reps * 240 / bpm > 60:
        reps -= 1
    steps, chans, rows, notes = bars * 16, [], [], []
    for d, line in (a.get("drums") or {}).items():
        d = str(d).lower().replace(" ", "").replace("-", "").replace("hihat", "hat").replace("_", "")
        if d not in m.instruments.DRUMS:
            raise ValueError("Drums are: " + ", ".join(m.instruments.DRUMS))
        hits = [{"x": 0.8, "X": 1.0, "o": 0.8}.get(c, 0) for c in re.sub(r"[\s|]", "", str(line))] or [0]
        chans.append(P.channel(d.capitalize(), "drum", drum=d, mixer=1, vol=0.5 if d in ("hat", "openhat", "shaker") else 0.85))
        rows.append([hits[i % len(hits)] for i in range(steps)])
        notes.append([])
    for key, make in (("bass", lambda: P.channel("Bass", "synth", preset="808", mixer=2, vol=0.9)),
                      ("chords", lambda: P.channel("Chords", "p61", patch=PATCH.get(str(a.get("chord_sound") or "epiano"), 2), mixer=3, vol=0.7)),
                      ("melody", lambda: P.channel("Melody", "synth", preset="Pluck", mixer=4, vol=0.55))):
        if not str(a.get(key) or "").strip():
            continue
        at, got = 0.0, []
        for pitches, beats in filemaker.parse_notes(str(a[key])):
            if at >= steps:
                break
            got += [dict(start=at, len=min(beats * 4, steps - at) * 0.95, key=k, vel=0.85) for k in pitches]
            at += beats * 4
        chans.append(make())
        rows.append([0] * steps)
        notes.append(got)
    if not any(any(r) for r in rows) and not any(notes):
        raise ValueError("Give at least one drum line or some notes.")
    p = P.demo_project()
    p.update(title=str(a["title"])[:80], owner="Bwiyando AI", bpm=bpm, swing=max(0, min(float(a.get("swing") or 0), 0.5)), channels=chans,
             patterns=[dict(name="Pattern 1", length=steps, steps=rows, notes=notes)],
             playlist=[dict(type="pattern", pattern=0, lane=0, mixer=1, start=0, length=bars * reps, hash="", offset=0, gain=1)])
    P.fix_shapes(p)
    with hub.heavy:
        mix, _ = P.render(p)
        mix, rep = P.master(mix, "Balanced", -14)
        wav = m.audio.write_wav(mix)
    base = filemaker.clean_name(p["title"], "Beat")
    save(ctx, base + ".wav", wav)
    text = json.dumps(p, ensure_ascii=False)
    save(ctx, base + ".ingoma", text.encode(), text)
    return f"Made the recording ({len(mix) / 44100:.0f} seconds, {bpm} BPM, {rep['lufsAfter']} LUFS) and the project, which opens in Ingoma Studio. {SEEN}"
