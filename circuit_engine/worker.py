"""One Kubara Circuits request, run in its own process so that a heavy circuit cannot stall the website.

Reads {"op": ..., "data": {...}} from standard input and writes {"status": ..., "body": ...}.
Same rules as the studio's own FastAPI layer (no file, library or shell directives in a netlist)."""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FORBIDDEN = (".control", ".endc", ".include", ".inc", ".lib", ".shell", ".exec", ".source")
SETTINGS = {"tstop", "tstep", "tstart", "method", "reltol", "abstol_voltage", "abstol_current", "hmax", "hmin",
            "max_newton", "max_steps", "start", "stop", "points", "sweep", "source", "parameter", "target",
            "values", "temperatures", "temperature", "probes", "frequencies", "charges", "self_heating",
            "thermal_tolerance", "thermal_passes", "ambient_temperature", "dc_start", "inner_analysis",
            "relative_tolerance"}
NUMBERS = SETTINGS - {"method", "sweep", "source", "parameter", "target", "values", "temperatures", "probes",
                      "frequencies", "charges", "self_heating", "dc_start", "inner_analysis"}
ANALYSES = ("dc", "tran", "ac", "dc-sweep", "param-sweep", "temp-sweep")


class Refused(Exception):
    pass


def netlist_of(data):
    text = str(data.get("netlist") or "")
    if not 5 <= len(text) <= 100_000 or "\x00" in text:
        raise Refused("The netlist is empty or too long.")
    for word in FORBIDDEN:
        if re.search(rf"(?im)^\s*{re.escape(word)}\b", text):
            raise Refused(f"'{word}' is not accepted: a netlist cannot read files or load libraries.")
    return text


def settings_of(given):
    from kubara.core.units import parse_value
    given = dict(given or {})
    unknown = sorted(set(given) - SETTINGS)
    if unknown:
        raise Refused("Unsupported setting: " + ", ".join(unknown))
    for key in NUMBERS & set(given):
        if isinstance(given[key], str):
            given[key] = float(parse_value(given[key], name=key))
    for key in ("points", "max_newton", "max_steps", "thermal_passes"):
        if key in given:
            given[key] = int(given[key])
    if given.get("points", 0) > 5000:
        raise Refused("At most 5000 points on this site.")
    if given.get("tstop") and given.get("tstep") and float(given["tstop"]) / float(given["tstep"]) > 50_000:
        raise Refused("That is more than 50 000 time steps. Use a larger step or a shorter stop time.")
    return given


def solve(netlist, analysis, settings):
    from kubara.engine import run
    if analysis not in ANALYSES:
        raise Refused("Unknown analysis.")
    out = run(netlist, analysis, **settings).to_json()
    out["native"] = True
    return out


def schematic(data):
    """The studio's Run button: the same request it used to send to ngspice, solved by Kubara's own engine."""
    netlist, kind = netlist_of(data), data.get("analysis", "tran")
    if kind == "tran":
        out = solve(netlist, "tran", settings_of({"tstop": data.get("stop", "10m"), "tstep": data.get("step", "10u")}))
        x, series = out["data"]["time"], out["data"]["series"]
    elif kind == "ac":
        out = solve(netlist, "ac", settings_of({"start": data.get("step", "10"), "stop": data.get("stop", "100k"), "points": 40, "sweep": "dec"}))
        x, series = out["data"]["frequencies"], out["data"]["magnitudes"]
    elif kind == "dc":
        out = solve(netlist, "dc-sweep", settings_of({"source": str(data.get("sweep_source", "V1")), "start": data.get("sweep_start", "0"),
                                                      "stop": data.get("sweep_stop", "5"), "points": 101}))
        x = out["data"]["values"]
        series = {k: [p.get(k) for p in out["data"]["points"]] for k in out["data"]["points"][0] if k.startswith("V(")}
    else:
        out = solve(netlist, "dc", {})
        x, series = [0], {f"V({k})": [v] for k, v in out["data"]["node_voltages"].items()}
    shown = [{"name": k, "values": v} for k, v in series.items() if k.startswith("V(")]
    log = "\n".join(out.get("warnings") or []) or "Solved."
    if kind == "op":
        log += "\n" + "\n".join(f"{s['name']} = {s['values'][0]:.6g} V" for s in shown)
    reply = {"engine": "kubara-native", "analysis": kind, "time": x, "series": shown, "samples": len(x), "log": log}
    for key in ("node_voltages", "elements"):     # the bench multimeter reads these after a DC run
        if key in out["data"]:
            reply[key] = out["data"][key]
    return reply


def monte_carlo_study(data):
    """DC tolerance study, as the studio's own /api/studies/monte-carlo does it."""
    from kubara.automation import Parameter, monte_carlo
    from kubara.core.units import parse_value
    netlist, probe = netlist_of(data), str(data.get("probe", ""))
    parameters = [Parameter(str(p["ref"]), parse_value(str(p["nominal"])), min(100.0, max(0.0, float(p.get("tolerance_pct", 5.0)))))
                  for p in list(data.get("parameters") or [])[:50]]
    spec = data.get("spec")
    out = monte_carlo(netlist, parameters, [probe], samples=max(2, min(int(data.get("samples", 100)), 1000)),
                      seed=int(data.get("seed", 1)), distribution=str(data.get("distribution", "gaussian")),
                      spec={probe: (spec[0], spec[1])} if spec else None)
    return {"statistics": out["statistics"][probe], "yield": out["yield"].get(probe), "values": [d["values"][probe] for d in out["draws"]],
            "samples": out["samples"], "seed": out["seed"], "distribution": out["distribution"]}


def answer(op, data):
    if op == "api":     # PCB, HDL, automation and project labs: the studio's own backend
        import webshim
        status, body = webshim.handle(data["method"], data["path"], data.get("body"))
        return {"status": status, "body": body}
    if op == "catalogue":
        import webshim
        return {"labs": webshim.catalogue()}
    if op == "schematic":
        return schematic(data)
    if op == "analyze":
        return solve(netlist_of(data), data.get("analysis", "dc"), settings_of(data.get("settings")))
    if op == "thermal":
        extra = {k: data[k] for k in ("ambient_temperature", "thermal_tolerance", "thermal_passes") if data.get(k) is not None}
        netlist = netlist_of(data)
        rth, cth = data.get("rth_k_per_w"), data.get("cth_j_per_k")
        if rth:   # heat every semiconductor line
            add = f" THJA={float(rth):g}" + (f" CTH={float(cth):g}" if cth else "")
            netlist = "\n".join(x + add if re.match(r"\s*[DQMdqm]\S*\s", x) else x for x in netlist.splitlines()) + "\n"
        out = solve(netlist, data.get("analysis", "dc"), settings_of({**(data.get("settings") or {}), **extra, "self_heating": True}))
        out["thermal_mode"] = "coupled"
        return out
    if op == "temperature-sweep":
        given = dict(data.get("settings") or {})
        if data.get("temperatures"):
            given["temperatures"] = [float(t) for t in data["temperatures"]][:200]
        else:
            given.update(start=data.get("start", 250), stop=data.get("stop", 400), points=min(int(data.get("points", 11)), 200))
        given.update({k: data[k] for k in ("tstop", "tstep", "probes") if data.get(k)})
        given["inner_analysis"] = data.get("analysis", "dc")
        out = solve(netlist_of(data), "temp-sweep", settings_of(given))
        out["thermal_mode"] = "sweep"
        return out
    if op == "netlist":
        from kubara.project.compiler import compile_project
        return compile_project(data)
    if op == "monte-carlo":
        return monte_carlo_study(data)
    if op == "health":
        from kubara.engine import ENGINE_NAME, ENGINE_VERSION
        return {"ok": True, "engine": ENGINE_NAME, "native_engine": "Kubara", "version": ENGINE_VERSION,
                "external_dependency": False, "analyses": sorted(ANALYSES)}
    if op == "model-specs":
        from kubara.circuit.models import EQUATIONS, MODEL_SPECS
        return {"kinds": {kind: {"parameters": [{"name": s.name, "default": s.default, "unit": s.unit, "note": s.note} for s in table.values()],
                                 "equations": EQUATIONS.get(kind, "not documented")} for kind, table in MODEL_SPECS.items()}}
    raise Refused("Unknown request.")


if __name__ == "__main__":
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (400 * 2**20,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    except (ImportError, ValueError, OSError):
        pass
    try:
        job = json.load(sys.stdin)
        body = answer(job["op"], job["data"])
        result = body if job["op"] == "api" else {"status": 200, "body": body}
        text = json.dumps(result, allow_nan=False, default=str)
    except MemoryError:
        text = json.dumps({"status": 422, "body": {"detail": "This circuit needs more memory than the site allows."}})
    except Exception as e:
        kind = type(e).__name__
        message = str(e) if isinstance(e, Refused) else f"{kind}: {e}"
        text = json.dumps({"status": 422, "body": {"detail": message[:1500]}})
    sys.stdout.write(text)
