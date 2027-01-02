"""Kubara Circuits (the founder's own circuit engine) as part of this site."""
import json
import os
import re
import subprocess
import sys
import threading

from flask import Blueprint, Response, jsonify, request

bp = Blueprint("circuits", __name__)
G = {}
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "circuit_engine")
BUSY = threading.BoundedSemaphore(2)     # the server is small: two circuits at a time
API = "/apps/kubarac/api/"


def _with_models(netlist):
    """The studio writes part names such as 1N4148 without .model lines: take them from the model library."""
    with open(os.path.join(HERE, "models", "kubara-discrete-models.lib"), encoding="utf-8") as f:
        library = {p[1]: p[2] for p in (line.split(None, 2) for line in f) if len(p) == 3 and p[0] == ".model"}
    lines = netlist.split("\n")
    rows = [line.split() for line in lines if line.split()]
    have = {r[1].upper() for r in rows if r[0].lower() == ".model" and len(r) > 1}
    used = {r[-1] for r in rows if r[0][0].upper() in "DQM"}
    # the 555, op-amp, NAND and motor: Kubara's own teaching models, added when the netlist names one without a .model line
    parts = {"NE555": "TIMER555()", "LM741": "OPAMP()", "HC00": "LOGIC(FUNC=0)", "MOTOR": "MOTOR()"}
    behaviour = [".model %s %s" % (name, parts[name]) for name in sorted(parts)
                 if name not in have and any(r[0][0].upper() in "OYUN" and r[-1].upper() == name for r in rows)]
    extra = [".model %s %s" % (name, re.sub(r"\s+Xtb=\S+?(?=[\s)])", "", library[mine])) for name, mine in
             (("1N4148", "KUBARA_1N4148"), ("DLED", "KUBARA_LED"), ("2N2222", "KUBARA_2N2222"), ("2N7000", "KUBARA_2N7000"))
             if name in used and name.upper() not in have and mine in library]
    end = next((i for i, line in enumerate(lines) if line.strip().lower() == ".end"), len(lines))
    return "\n".join(lines[:end] + extra + behaviour + lines[end:])


def run(op, data, seconds=25):
    """(status, body) from a separate process."""
    if not BUSY.acquire(timeout=10):
        return 429, {"detail": "Other circuits are being solved. Try again in a moment."}
    try:
        p = subprocess.run([sys.executable, os.path.join(HERE, "worker.py")], input=json.dumps({"op": op, "data": data}),
                           capture_output=True, text=True, timeout=seconds, env={"PATH": os.environ.get("PATH", "")})
        if p.returncode < 0:                # the worker's own CPU limit ended it
            return 422, {"detail": "This circuit took too long to solve. Use a shorter stop time: a few periods are enough."}
        out = json.loads(p.stdout)
        return out["status"], out["body"]
    except subprocess.TimeoutExpired:
        return 422, {"detail": "This circuit took too long to solve. Use fewer points or a shorter time."}
    except (ValueError, KeyError, OSError):
        return 500, {"detail": "The circuit engine stopped unexpectedly. The circuit may be too large."}
    finally:
        BUSY.release()


def _reply(op, data):
    status, body = run(op, data)
    return jsonify(body), status


@bp.post(API + "simulate")
def simulate():
    G["me"]()
    data = G["body"]()
    if isinstance(data.get("netlist"), str):
        data = dict(data, netlist=_with_models(data["netlist"]))
    return _reply("schematic", data)


@bp.post(API + "engine/<any(analyze, thermal, netlist, 'temperature-sweep'):op>")
def engine(op):
    G["me"]()
    return _reply(op, request.get_json(silent=True) if op == "netlist" and request.is_json else G["body"]())


@bp.post(API + "studies/monte-carlo")
def monte_carlo():
    G["me"]()
    data = G["body"]()
    if isinstance(data.get("netlist"), str):
        data = dict(data, netlist=_with_models(data["netlist"]))
    return _reply("monte-carlo", data)


@bp.get(API + "health")
def health():
    return jsonify(ok=True, ngspice=False, engine="kubara-native", native_available=True)


@bp.get(API + "engine/<any(health, 'model-specs'):op>")
def about(op):
    return _reply(op, {})


@bp.get(API + "engine/examples")
def examples():
    folder, out = os.path.join(HERE, "examples", "native"), []
    for name in sorted(n for n in os.listdir(folder) if n.endswith(".cir")):
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            out.append({"name": name[:-4], "netlist": f.read()})
    return jsonify(examples=out)


@bp.get(API + "engine/verification")
def verification():
    with open(os.path.join(HERE, "verification", "report.json"), encoding="utf-8") as f:
        return Response(f.read(), mimetype="application/json")


@bp.route(API + "<any(pcb, hdl, automation, project, physics, em):area>/<path:rest>", methods=["GET", "POST"])
def lab(area, rest):
    G["me"]()
    body = G["body"]() if request.method == "POST" else None
    return _reply("api", {"method": request.method, "path": f"/api/{area}/{rest}", "body": body})


# What the assistant may call by itself.
TOOL = {"type": "function", "function": {"name": "simulate_netlist", "description":
        "Solve a SPICE-style netlist with Kubara Circuits, the founder's own engine, and get node voltages or waveform values. "
        "Lines like 'V1 IN 0 DC 10 AC 1', 'R1 IN OUT 10k', 'C1 OUT 0 10n', 'D1 a b DM' with '.model DM D(IS=1e-15)', "
        "PULSE(low high delay rise fall width period), .subckt and K coupling. For tran give tstop and tstep; for ac give start and stop in Hz. "
        "A 555 is a Y line with 8 nodes in pin order, 'Y1 gnd trig out reset ctrl thres disch vcc NE555' (U is NOT a 555). "
        "Op-amp: 'O1 in+ in- out v+ v- LM741'. NAND gate: 'U1 a b y vcc gnd HC00'. DC motor: 'N1 + - MOTOR'. "
        "555 astable: 'R1 vcc dis 15k', 'R2 dis th 20k', 'C1 th 0 100n', 'C2 ctl 0 10n', 'Y1 0 th out vcc ctl th dis vcc NE555'; "
        "use tran over 4 to 6 periods.",
        "parameters": {"type": "object", "properties": {"netlist": {"type": "string"}, "analysis": {"type": "string", "enum": ["dc", "tran", "ac"]},
                       "tstop": {"type": "string"}, "tstep": {"type": "string"}, "start": {"type": "string"}, "stop": {"type": "string"}},
                       "required": ["netlist", "analysis"]}}}


def tool(args):
    """The same engine for the assistant, with waveforms cut down to what it needs to read."""
    kind = args.get("analysis", "dc")
    settings = {}
    if kind == "tran":
        settings = {"tstop": args.get("tstop", "1m"), "tstep": args.get("tstep", "2u")}
    elif kind == "ac":
        settings = {"start": args.get("start", "10"), "stop": args.get("stop", "1Meg"), "points": 20, "sweep": "dec"}
    status, body = run("analyze", {"netlist": _with_models(args["netlist"]), "analysis": kind, "settings": settings})
    if status != 200:
        raise ValueError(str(body.get("detail"))[:800])
    data = body["data"]
    if kind == "dc":
        out = {"node_voltages": data["node_voltages"], "elements": data["elements"][:30]}
    else:
        x = data["time" if kind == "tran" else "frequencies"]
        series = data["series" if kind == "tran" else "magnitudes"]
        every = max(1, len(x) // 40)
        out = {"x": x[::every], "series": {k: v[::every] for k, v in list(series.items())[:8]},
               "summary": {k: {"min": min(v), "max": max(v), "last": v[-1]} for k, v in series.items() if v}}
    out["warnings"] = body.get("warnings")
    return json.dumps(out)[:14000]


ENGINE_OPS = {"engine/analyze": "analyze", "engine/thermal": "thermal", "engine/temperature-sweep": "temperature-sweep",
              "engine/netlist": "netlist", "engine/model-specs": "model-specs", "studies/monte-carlo": "monte-carlo"}


def labs():
    """What the assistant can ask for, read from the running code."""
    status, body = run("catalogue", {})
    if status != 200:
        raise ValueError("The list of labs could not be read.")
    return ([f"POST {path}  body: netlist, analysis, settings" for path in list(ENGINE_OPS)[:3]]
            + ["POST engine/netlist  body: an editor project (parts, wires)", "GET engine/model-specs",
               'POST studies/monte-carlo  body: netlist, parameters [{"ref","nominal","tolerance_pct"}], probe, samples']
            + [f"{x['method']} {x['path'][len('/api/'):]}" + (f"  body: {json.dumps(x['body'])}" if x["body"] else "")
               + (f"  # {x['about']}" if x["about"] else "") for x in body["labs"]])


def lab_call(path, data=None):
    """(status, answer) for one lab address such as 'physics/noise' or 'engine/analyze'."""
    path = str(path).strip().lstrip("/").removeprefix("api/")
    if isinstance((data or {}).get("netlist"), str):
        data = dict(data, netlist=_with_models(data["netlist"]))
    if path in ENGINE_OPS:
        return run(ENGINE_OPS[path], data or {}, seconds=60)
    method = "GET" if data is None else "POST"
    status, body = run("api", {"method": method, "path": "/api/" + path, "body": data}, seconds=60)
    if status == 404 and data == {}:
        status, body = run("api", {"method": "GET", "path": "/api/" + path, "body": None})
    return status, body
