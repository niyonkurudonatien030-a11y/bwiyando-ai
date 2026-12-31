"""Kubara Circuits working by itself: netlist in; schematic, simulation, waveforms, PCB, Gerbers and checks out.

The schematic is drawn as a rail diagram: every node is a horizontal line, every part stands between
its nodes. It is correct by construction for any netlist, and only dots are connections."""
import io
import json
import math
import re
import zipfile
from html import escape

import circuits

GROUND = ("0", "gnd", "GND")
PINS = {"R": 2, "C": 2, "L": 2, "V": 2, "I": 2, "D": 2, "Q": 3, "M": 3, "J": 3, "E": 4, "G": 4, "S": 4}
LABELS = {"Q": "CBE", "M": "DGS", "J": "DGS"}
COLOURS = ("#ffd54a", "#4ad9ff", "#ff6fae", "#7dff8a", "#c79bff", "#ffa25c")
NUMBER = re.compile(r"^\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?)\s*(meg|t|g|k|m|u|µ|n|p|f)?", re.I)
SCALE = {"t": 1e12, "g": 1e9, "meg": 1e6, "k": 1e3, "m": 1e-3, "u": 1e-6, "µ": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}


def value(text):
    m = NUMBER.match(str(text))
    if not m:
        raise ValueError(f"'{text}' is not a number.")
    return float(m[1]) * SCALE.get((m[2] or "").lower(), 1)


def parts_of(netlist):
    """[(name, [nodes], rest)] of the top level; .subckt bodies and directives are skipped."""
    lines, out, inside = [], [], 0
    for raw in netlist.splitlines():
        line = raw.split(";")[0].strip()
        if line.startswith("+") and lines:
            lines[-1] += " " + line[1:]
        elif line and not line.startswith("*"):
            lines.append(line)
    for line in lines:
        w = line.split()
        head = w[0].lower()
        if head == ".subckt":
            inside += 1
        elif head == ".ends":
            inside -= 1
        if inside or head.startswith(".") or w[0][0].upper() == "K":
            continue
        kind = w[0][0].upper()
        n = PINS.get(kind)
        if kind == "X":
            plain = [x for x in w[1:] if "=" not in x]
            n = len(plain) - 1
        if n is None or len(w) < n + 1:
            continue
        nodes = ["0" if x in GROUND else x for x in w[1:n + 1]]
        out.append((w[0], nodes, " ".join(w[n + 1:])))
    return out


def _text(x, y, s, size=12, anchor="start", colour="#1d2b3a", weight="400"):
    return (f'<text x="{x}" y="{y}" font-family="sans-serif" font-size="{size}" text-anchor="{anchor}" '
            f'fill="{colour}" font-weight="{weight}">{escape(str(s))}</text>')


def _line(x1, y1, x2, y2, w=2, colour="#1d2b3a"):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{colour}" stroke-width="{w}" stroke-linecap="round"/>'


def _symbol(kind, x, y):
    ink = 'stroke="#1d2b3a" stroke-width="2"'
    box = lambda h: f'<rect x="{x - 10}" y="{y - h / 2}" width="20" height="{h}" fill="#fff" {ink}/>'
    circle = f'<circle cx="{x}" cy="{y}" r="17" fill="#fff" {ink}/>'
    if kind == "R":
        return box(36)
    if kind == "C":
        return f'<rect x="{x - 14}" y="{y - 5}" width="28" height="10" fill="#fff"/>' + _line(x - 14, y - 5, x + 14, y - 5, 3) + _line(x - 14, y + 5, x + 14, y + 5, 3)
    if kind == "L":
        return (f'<rect x="{x - 6}" y="{y - 18}" width="12" height="36" fill="#fff"/><path d="M{x} {y - 18}'
                + "a7 6 0 0 1 0 12" * 3 + f'" fill="none" {ink}/>')
    if kind == "V":
        return circle + _text(x, y - 3, "+", 14, "middle") + _text(x, y + 13, "−", 14, "middle")
    if kind == "I":
        return circle + _line(x, y - 9, x, y + 9) + f'<path d="M{x - 5} {y + 3}L{x} {y + 10}L{x + 5} {y + 3}" fill="none" {ink}/>'
    if kind == "D":
        return f'<path d="M{x - 11} {y - 10}H{x + 11}L{x} {y + 9}Z" fill="#fff" {ink}/>' + _line(x - 11, y + 10, x + 11, y + 10)
    if kind in "QMJ":
        return circle + _line(x - 7, y - 11, x - 7, y + 11, 3) + _line(x - 7, y - 4, x, y - 17) + _line(x - 7, y + 4, x, y + 17) + _line(x - 17, y, x - 7, y)
    return box(40) + _text(x, y + 4, kind, 11, "middle")


def schematic(netlist, title="Circuit"):
    parts = parts_of(netlist)
    if not parts:
        raise ValueError("The netlist has no parts to draw.")
    if len(parts) > 60:
        raise ValueError("At most 60 parts can be drawn in one picture.")
    nodes = list(dict.fromkeys(n for _, ns, _ in parts for n in ns if n != "0"))
    if any("0" in ns for _, ns, _ in parts):
        nodes.append("0")
    rail = {n: 80 + i * 80 for i, n in enumerate(nodes)}
    used, wires, over, x = {n: [] for n in nodes}, [], [], 110
    for name, ns, rest in parts:
        kind, extra = name[0].upper(), max(0, len(ns) - 2)
        x += 34 * extra
        main = (ns[0], ns[-1])
        top, low = sorted((rail[main[0]], rail[main[1]]))
        if top == low:
            low = top + 40
            wires.append(_line(x, low, x + 24, low) + _line(x + 24, low, x + 24, top) + _line(x + 24, top, x, top))
        mid = top + 40
        wires.append(_line(x, top, x, low))
        for n in main:
            used[n].append(x)
        # For a diode, voltage source or transistor the first pin must be the upper one, as drawn.
        flipped = rail[main[0]] > rail[main[1]]
        symbol = _symbol(kind, x, mid)
        over.append(f'<g transform="rotate(180 {x} {mid})">{_symbol(kind, x, mid)}</g>' if flipped and kind in "VID" else symbol)
        for k, n in enumerate(ns[1:-1]):
            tap, y = x - 30 - 16 * k, mid + 7 * k
            wires.append(_line(x - 17, y, tap, y) + _line(tap, y, tap, rail[n]))
            used[n].append(tap)
        if extra:
            pins = LABELS.get(kind, "")
            legend = " ".join(f"{pins[i] if i < len(pins) else i + 1}={n}" for i, n in enumerate(ns))
            over.append(_text(x + 20, mid + 30, legend, 9, colour="#667"))
        over.append(_text(x + 20, mid - 4, name, 13, weight="700") + _text(x + 20, mid + 14, rest[:14], 11, colour="#355"))
        x += 112
    width, height = x + 20, max(rail.values()) + 80
    rails, dots = [], []
    for n, y in rail.items():
        xs = used[n]
        if xs:
            rails.append(_line(60, y, max(xs), y) + _text(8, y + 4, "GND" if n == "0" else n, 12, weight="700", colour="#0b6e4f"))
            dots += [f'<circle cx="{i}" cy="{y}" r="4" fill="#0b6e4f"/>' for i in xs]
    if "0" in rail:
        y = rail["0"]
        rails.append(_line(60, y, 60, y + 14) + _line(48, y + 14, 72, y + 14) + _line(52, y + 19, 68, y + 19) + _line(56, y + 24, 64, y + 24))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            f'<rect width="{width}" height="{height}" fill="#fff"/>' + _text(8, 24, title[:90], 16, weight="700")
            + "".join(rails + wires + dots + over) + "</svg>")


def _nice(x):
    if x <= 0:
        return 1.0
    p = 10 ** math.floor(math.log10(x))
    return next(m * p for m in (1, 2, 5, 10) if m * p >= x * 0.999)


def _si(v, unit):
    for factor, prefix in ((1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "µ"), (1e-9, "n")):
        if abs(v) >= factor * 0.999:
            return f"{v / factor:.3g} {prefix}{unit}"
    return f"{v:.3g} {unit}"


def scope(xs, series, ac=False, title="Oscilloscope"):
    """Traces on a 10 by 8 grid; for AC, magnitude in dB against log frequency."""
    names = list(series)[:6]
    data = {n: ([20 * math.log10(max(abs(v), 1e-12)) for v in series[n]] if ac else series[n]) for n in names}
    low = min(min(v) for v in data.values())
    high = max(max(v) for v in data.values())
    if ac:
        low = max(low, high - 100)
    step = _nice((high - low) / 7 or abs(high) / 4 or 0.25)
    base = math.floor(low / step) * step
    while base + 8 * step < high:
        step = _nice(step * 1.01)
        base = math.floor(low / step) * step
    xmap = (lambda v: math.log10(v)) if ac else (lambda v: v)
    x0, x1 = xmap(xs[0]), xmap(xs[-1])
    px = lambda v: 60 + 600 * (xmap(v) - x0) / ((x1 - x0) or 1)
    py = lambda v: 40 + 360 - 360 * (max(v, base) - base) / (8 * step)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="720" height="' + str(470 + 18 * len(names)) + '">',
           f'<rect width="720" height="{470 + 18 * len(names)}" fill="#07131a"/>', _text(60, 26, title[:80], 15, colour="#dff", weight="700")]
    for i in range(11):
        out.append(_line(60 + 60 * i, 40, 60 + 60 * i, 400, 1, "#1d3b47"))
    for i in range(9):
        out.append(_line(60, 40 + 45 * i, 660, 40 + 45 * i, 1, "#1d3b47"))
        out.append(_text(54, 404 - 45 * i, f"{base + i * step:.4g}", 10, "end", "#9bb"))
    for k, n in enumerate(names):
        stride = max(1, len(xs) // 1200)
        points = " ".join(f"{px(xs[i]):.1f},{py(data[n][i]):.1f}" for i in range(0, len(xs), stride))
        out.append(f'<polyline fill="none" stroke="{COLOURS[k]}" stroke-width="2" points="{points}"/>')
        unit = "dB" if ac else "V"
        out.append(_text(60, 462 + 18 * k, f"{n}: min {min(data[n]):.4g} {unit}, max {max(data[n]):.4g} {unit}, "
                         f"peak to peak {max(data[n]) - min(data[n]):.4g} {unit}", 12, colour=COLOURS[k]))
    foot = (f"{_si(xs[0], 'Hz')} to {_si(xs[-1], 'Hz')} (log), {step:.3g} dB/div" if ac
            else f"{_si((xs[-1] - xs[0]) / 10, 's')}/div, {step:.3g} V/div")
    out.append(_text(60, 428, foot, 12, colour="#dff"))
    return "".join(out) + "</svg>"


def studio_project(netlist, title):
    """A .kubara drawing that opens in Kubara Circuits, or None when a part needs more than two pins."""
    parts = parts_of(netlist)
    types = {"R": "R", "C": "C", "L": "L", "V": "V", "I": "I", "D": "D"}
    drawn, wires, pins = [], [], {}
    for name, ns, rest in parts:
        kind = name[0].upper()
        if kind not in types:
            return None
        if kind in "VI" and not re.fullmatch(r"(?i)(dc\s+)?[\d.]+[a-zµ]*", rest.strip()):
            return None         # the studio draws DC sources only
        i = len(drawn) + 1
        text = re.sub(r"(?i)^dc\s+", "", rest.strip()) if kind in "VI" else (rest.split() or ["1"])[0]
        drawn.append({"id": i, "type": kind, "x": 160 + 160 * ((i - 1) % 5), "y": 140 + 160 * ((i - 1) // 5),
                      "rotation": 0, "value": text, "ref": name})
        for end, node in enumerate(ns):
            pins.setdefault(node, []).append(f"{i}:{end}")
    if "0" in pins:
        g = len(drawn) + 1
        drawn.append({"id": g, "type": "GND", "x": 100, "y": 460, "rotation": 0, "value": "", "ref": ""})
        pins["0"].insert(0, f"{g}:0")
    for chain in pins.values():
        for a, b in zip(chain, chain[1:]):
            wires.append({"id": len(wires) + 1, "a": a, "b": b})
    return json.dumps({"format": "kubara-circuits", "version": 2, "projectName": title, "parts": drawn, "wires": wires, "pcbTracks": []}, indent=1)


def _simulate(netlist, kind, settings):
    status, body = circuits.run("analyze", {"netlist": netlist, "analysis": kind, "settings": settings})
    if status != 200:
        raise ValueError(str(body.get("detail"))[:800])
    return body


def _measure(name, values):
    how = {"max": max, "min": min, "last": lambda v: v[-1], "mean": lambda v: sum(v) / len(v), "pp": lambda v: max(v) - min(v)}
    if name not in how:
        raise ValueError("A check measures max, min, last, mean or pp.")
    return how[name](values)


def check(series, expect):
    """Compare what was asked for with what the simulation shows."""
    out, by = [], {k.lower(): v for k, v in series.items()}
    for e in (expect or [])[:20]:
        node = str(e.get("node", ""))
        values = by.get(node.lower()) or by.get(f"v({node.lower()})")
        if values is None:
            out.append({"check": node, "pass": False, "note": "no such node in the results"})
            continue
        got, want = _measure(e.get("measure", "last"), values), value(e.get("target", 0))
        allowed = abs(want) * float(e.get("tolerance_pct", 5)) / 100 or float(e.get("tolerance", 0.05))
        out.append({"check": f"{e.get('measure', 'last')} of {node}", "target": want, "measured": round(got, 6),
                    "allowed_error": round(allowed, 6), "pass": abs(got - want) <= allowed})
    return out


def design(netlist, analysis="dc", settings=None, title="Circuit", expect=None, pcb=True):
    """Everything about one circuit: ({file name: bytes or text}, report dict)."""
    netlist = netlist.strip() + "\n"
    title = " ".join(str(title).split())[:80] or "Circuit"
    stem = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-")[:40] or "circuit"
    settings = settings or {}
    netlist_run = circuits._with_models(netlist)
    if analysis == "tran":
        given = {"tstop": settings.get("tstop", "10m"), "tstep": settings.get("tstep", "10u")}
    elif analysis == "ac":
        given = {"start": settings.get("start", "10"), "stop": settings.get("stop", "1Meg"), "points": 30, "sweep": "dec"}
    elif analysis == "dc":
        given = {}
    else:
        raise ValueError("The analysis is dc, tran or ac.")
    files = {f"{stem}.cir": netlist_run, f"{stem}-schematic.svg": schematic(netlist, title)}
    body = _simulate(netlist_run, analysis, given)
    data = body["data"]
    report = {"analysis": analysis, "parts": [f"{n} {' '.join(ns)} {r}".strip() for n, ns, r in parts_of(netlist)],
              "warnings": body.get("warnings") or []}
    if analysis == "dc":
        series = {f"V({k})": [v] for k, v in data["node_voltages"].items()}
        report["node_voltages"] = data["node_voltages"]
        report["elements"] = [{k: e.get(k) for k in ("name", "v", "i", "p")} for e in data["elements"][:40]]
    else:
        xs = data["time" if analysis == "tran" else "frequencies"]
        series = data["series" if analysis == "tran" else "magnitudes"]
        shown = {k: v for k, v in series.items() if k.startswith("V(") and v}
        if shown:
            files[f"{stem}-waveforms.svg"] = scope(xs, shown, analysis == "ac", title)
        if analysis == "tran":
            report["simulated_time"] = f"0 to {_si(xs[-1], 's')}; min and max include the start-up"
        report["signals"] = {k: {"min": min(v), "max": max(v), "last": v[-1]} for k, v in list(shown.items())[:10]}
        if analysis == "ac":
            report["corner_minus_3dB"] = {}
            for k, v in list(shown.items())[:6]:
                top = max(v)
                cut = next((f"{_si(xs[i], 'Hz')}" for i in range(v.index(top), len(v)) if v[i] <= top / math.sqrt(2)), None)
                if cut:
                    report["corner_minus_3dB"][k] = cut
    report["checks"] = check(series, expect)
    drawing = studio_project(netlist, title)
    if drawing:
        files[f"{stem}.kubara"] = drawing
    if pcb:
        count = len(parts_of(netlist))
        ask = {"netlist": netlist_run, "width_mil": min(20000, max(800, 260 * count)), "height_mil": 700}
        status, board = circuits.run("api", {"method": "POST", "path": "/api/pcb/fabfiles", "body": ask})
        if status != 200:
            report["pcb"] = f"No PCB: {board.get('detail')}"
        else:
            bundle = io.BytesIO()
            with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as z:
                for name, one in board["files"].items():
                    z.writestr(name, one["text"])
            files[f"{stem}-gerbers.zip"] = bundle.getvalue()
            status, view = circuits.run("api", {"method": "POST", "path": "/api/pcb/layout", "body": ask})
            if status == 200:
                files[f"{stem}-pcb.svg"] = view["svg"]
                report["pcb"] = {"clean": view["clean"], "drc_errors": board["drc_errors"], "gerber_audit_ok": board["audit"]["ok"],
                                 "routing_failed": view["routing"]["failed"],
                                 "note": "Board uses default footprints. Check every footprint and pin order against the datasheet before ordering."}
    lines = [f"# {title}", "", f"Analysis: {analysis}. Engine: Kubara Circuits.", "", "## Netlist", "```", netlist_run.strip(), "```", ""]
    for key in ("node_voltages", "signals", "corner_minus_3dB", "checks", "pcb", "warnings"):
        if report.get(key):
            lines += [f"## {key.replace('_', ' ').capitalize()}", "```", json.dumps(report[key], indent=1), "```", ""]
    files[f"{stem}-report.md"] = "\n".join(lines)
    return files, report
