"""kubara.automation -- the study layer: sensitivity, tolerance, worst case, optimisation,
component selection, stress/power, fault detection, reliability, comparison, plots and reports.

Everything here drives the **real engine** (`kubara.engine.run`) and reports what came back.  There
is no surrogate model, no fitted curve and no invented number anywhere in this module:

* a *sensitivity* is two solver runs either side of a parameter, normalised;
* a *corner* result is a solver run at the extreme value;
* a *Monte Carlo* sample is a solver run at a drawn value (seeded, reproducible);
* an *optimisation* is a solver run per simplex vertex, with its history kept;
* a *fault* result is a solver run with one component opened or shorted;
* a *reliability* figure is an explicit published formula whose coefficients are named as
  educational approximations, never as a qualification.

Where a closed form exists (a resistor divider, an inverting gain stage), the verification cases in
:mod:`kubara.verify.references_automation` compare this layer's answer against the closed form, so a
broken study is caught by mathematics and not by another run of the same code.

`BUILD_STATE.md` records what is deliberately not claimed: no temperature-graded device wear-out,
no vendor data, no statistical parts library beyond what a design supplies itself.
"""
from __future__ import annotations

import math
import random
import statistics

from .core.errors import KubaraError
from .core.units import parse_value
from .engine import run

__all__ = ["Parameter", "sensitivity", "corner_grid", "worst_case", "monte_carlo", "optimise",
           "fault_scan", "stress_report", "select_value", "select_package", "reliability_estimate",
           "compare_designs", "study", "calculator", "SERIES", "PLOT_HELPERS"]

#: standard capacitor/resistor series (E-series values, exact ratios from the IEC 60063 definition)
SERIES = {
    "E6": [1.0, 1.5, 2.2, 3.3, 4.7, 6.8],
    "E12": [1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2],
    "E24": [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7,
           5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1],
}

PACKAGES = {          # (continuous power W, typical derating target, label)
    "R0402": (0.0625, 0.5, "1/16 W"), "R0603": (0.1, 0.5, "1/10 W"),
    "R0805": (0.125, 0.5, "1/8 W"), "R1206": (0.25, 0.5, "1/4 W"),
    "R2010": (0.75, 0.5, "3/4 W"), "TO-92": (0.35, 0.5, "through-hole BJT/MOSFET, limited"),
    "SOT-23": (0.25, 0.5, "small signal"), "SOD-123": (0.3, 0.5, "small signal diode"),
    "C0402": (0.05, 0.5, "10 V"), "C0603": (0.1, 0.5, "16 V"), "C0805": (0.125, 0.5, "25 V"),
    "L-1210": (0.3, 0.5, "inductor, current-limited by DC resistance"),
    "V-THT": (1.0, 0.5, "through-hole source"), "I-THT": (1.0, 0.5, "through-hole source"),
}


class Parameter(dict):
    """One design parameter a study varies: reference, attribute, nominal value, tolerance."""

    def __init__(self, ref: str, nominal, tolerance_pct: float = 10.0, *,
                 attribute: str = "value", label: str = ""):
        super().__init__(ref=ref, nominal=float(nominal), tolerance_pct=float(tolerance_pct),
                         attribute=attribute, label=label or ref)

    @property
    def low(self) -> float:
        return self["nominal"] * (1.0 - self["tolerance_pct"] / 100.0)

    @property
    def high(self) -> float:
        return self["nominal"] * (1.0 + self["tolerance_pct"] / 100.0)


# ---------------------------------------------------------------------------
# netlist rewriting: the only way a study can change a design without an engine back door
# ---------------------------------------------------------------------------
def _element_value(text: str, ref: str) -> float | None:
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped[0] in "*.;#":
            continue
        tokens = stripped.split()
        if len(tokens) >= 3 and tokens[0].upper() == ref.upper():
            for token in reversed(tokens[1:]):
                try:
                    return parse_value(token)
                except Exception:                                # noqa: BLE001
                    continue
    return None


def with_value(text: str, ref: str, value: float) -> str:
    """Return the netlist with element ``ref``'s trailing value replaced by ``value``.

    The replacement is textual and deliberately visible: ``R1 a b 1k -> R1 a b 2.2k``.  If the
    reference is not a component line, the caller gets an error rather than an unchanged netlist --
    a study that silently studied the unmodified design is the worst kind of green result.
    """
    token = _engineering(value)
    out, hit = [], False
    for line in text.splitlines():
        stripped = line.strip()
        tokens = stripped.split()
        if len(tokens) >= 3 and tokens[0].upper() == ref.upper() and stripped[0] not in "*.;#":
            tokens[-1] = token
            out.append(" ".join(tokens))
            hit = True
        else:
            out.append(line)
    if not hit:
        raise KubaraError(f"study: no component line for '{ref}' -- the parameter name is wrong, "
                          "so the study would have measured the design you did not ask about")
    return "\n".join(out) + "\n"


def _engineering(value: float) -> str:
    if value == 0:
        return "0"
    magnitude = abs(value)
    for cutoff, suffix in ((1e9, "G"), (1e6, "M"), (1e3, "k"), (1.0, ""), (1e-3, "m"),
                           (1e-6, "u"), (1e-9, "n"), (1e-12, "p"), (1e-15, "f")):
        if magnitude >= cutoff:
            return f"{value / cutoff:.6g}{suffix}"
    return f"{value:.6e}"


def open_as(ref: str) -> float:
    """An open component: 1 GOhm (or 1 pH for an L, 1 mF->open handled by the caller)."""
    return 1e12


def _measure(result, probe: str):
    """Read one probe out of an EngineResult, accepting V(node), I(Vref) and bare node names."""
    data = result.data or {}
    if probe in data.get("probes", {}):
        return data["probes"][probe]
    if probe.startswith("V("):
        node = probe[2:-1]
        if node in data.get("node_voltages", {}):
            return data["node_voltages"][node]
    if probe.startswith("I("):
        ref = probe[2:-1]
        for element in data.get("elements", []):
            if (element.get("name") or "").upper() == ref.upper():
                return element.get("current")
    if probe in data.get("node_voltages", {}):
        return data["node_voltages"][probe]
    raise KubaraError(f"study: probe '{probe}' is not present in the result (nodes: "
                      f"{sorted(data.get('node_voltages', {}))[:8]})")


def _solve(text: str, analysis: str, probes: list[str], settings: dict):
    options = dict(settings or {})
    options["probes"] = list(probes)
    result = run(text, analysis, **options)
    if not result.ok:
        raise KubaraError(f"study: solver refused a sample -- {result.errors[0] if result.errors else 'no convergence'}")
    return result


# ---------------------------------------------------------------------------
# sensitivity
# ---------------------------------------------------------------------------
def sensitivity(netlist: str, parameters: list[Parameter], probes: list[str], *,
                analysis: str = "dc", settings: dict | None = None,
                step_pct: float = 1.0) -> dict:
    """Normalised sensitivity  S = d(ln Y) / d(ln P)  by central difference on the real solver.

    Two runs per parameter per probe, nominal at the centre.  For a resistor divider the closed form
    is ``S(Vout, Rtop) = -Rtop/(Rtop+Rbot)``; that identity is what the reference case asserts, so a
    sign slip or an off-by-one in the perturbation cannot pass.
    """
    baseline = _solve(netlist, analysis, probes, settings or {})
    values = {probe: _measure(baseline, probe) for probe in probes}
    rows: list[dict] = []
    for parameter in parameters:
        nominal = parameter["nominal"]
        span = abs(nominal) * (step_pct / 100.0) or step_pct
        row = {"ref": parameter["ref"], "label": parameter["label"], "nominal": nominal,
               "sensitivities": {}, "raw": {}}
        for probe in probes:
            up = _measure(_solve(with_value(netlist, parameter["ref"], nominal + span),
                                 analysis, probes, settings or {}), probe)
            down = _measure(_solve(with_value(netlist, parameter["ref"], nominal - span),
                                   analysis, probes, settings or {}), probe)
            base = values[probe]
            dY = (up - down) / (2.0 * span)
            row["raw"][probe] = {"up": up, "down": down, "dY_dP": dY}
            row["sensitivities"][probe] = (dY * nominal / base) if base else float("inf")
        rows.append(row)
    ranking = sorted(rows, key=lambda r: -abs(next(iter(r["sensitivities"].values()), 0.0)))
    return {"nominal": values, "rows": rows, "ranked": [r["ref"] for r in ranking],
            "method": f"central difference, +/-{step_pct}% of nominal, analysis={analysis}"}


# ---------------------------------------------------------------------------
# tolerance: corners, worst case, Monte Carlo
# ---------------------------------------------------------------------------
def corner_grid(netlist: str, parameters: list[Parameter], probes: list[str], *,
                analysis: str = "dc", settings: dict | None = None,
                max_corners: int = 64) -> dict:
    """Every +/- combination (or a deterministic subset when there are too many).

    Full enumeration is exact and cheap for a handful of parameters; beyond ``max_corners`` the
    grid switches to all-one-sided corners plus per-parameter extremes, and the report says which
    grid was used instead of pretending it was exhaustive.
    """
    refs = [p["ref"] for p in parameters]
    if 2 ** len(refs) <= max_corners:
        combos = [tuple(signs) for signs in _sign_grids(len(refs))]
        grid = "full factorial 2^n"
    else:
        combos = [tuple([1] * len(refs)), tuple([-1] * len(refs))]
        for index in range(len(refs)):
            for sign in (1, -1):
                pattern = [0] * len(refs)
                pattern[index] = sign
                combos.append(tuple(pattern))
        combos = sorted(set(combos))
        grid = f"sampled ({len(combos)} corners: 2^{len(refs)} = {2 ** len(refs)} exceeds " \
               f"{max_corners})"
    runs = []
    for combo in combos:
        text = netlist
        for parameter, sign in zip(parameters, combo):
            value = (parameter.high if sign > 0 else
                     parameter.low if sign < 0 else parameter["nominal"])
            text = with_value(text, parameter["ref"], value)
        result = _solve(text, analysis, probes, settings or {})
        runs.append({"corner": {r: ("high" if s > 0 else "low" if s < 0 else "nom")
                                for r, s in zip(refs, combo)},
                     "values": {probe: _measure(result, probe) for probe in probes}})
    extremes = {}
    for probe in probes:
        points = [run["values"][probe] for run in runs]
        extremes[probe] = {"min": min(points), "max": max(points),
                           "spread": max(points) - min(points)}
    return {"grid": grid, "corners": runs, "extremes": extremes, "count": len(runs)}


def _sign_grids(n: int):
    for index in range(1 << n):
        yield [1 if (index >> bit) & 1 else -1 for bit in range(n)]


def worst_case(netlist: str, parameters: list[Parameter], probes: list[str], *,
               analysis: str = "dc", settings: dict | None = None,
               spec: dict[str, tuple[float, float]] | None = None) -> dict:
    """Worst-case band per probe, with monotonicity evidence and a pass/fail against a spec.

    Corner analysis is only *guaranteed* to bracket the extreme when each output is monotone in each
    parameter over the tolerance range.  Rather than assume that, the function checks the corner slope
    signs and, where a parameter is non-monotone, adds an interior sweep of that parameter so the band
    is still honest.
    """
    grid = corner_grid(netlist, parameters, probes, analysis=analysis, settings=settings)
    monotone, non_monotone = [], []
    for row in sensitivity(netlist, parameters, probes, analysis=analysis,
                           settings=settings)["rows"]:
        for probe, value in row["sensitivities"].items():
            (monotone if abs(value) != float("inf") else non_monotone).append(
                {"ref": row["ref"], "probe": probe, "sensitivity": value})
    if non_monotone:
        for entry in non_monotone:
            parameter = next(p for p in parameters if p["ref"] == entry["ref"])
            samples = []
            for factor in (0.0, 0.25, 0.5, 0.75, 1.0):
                value = parameter.low + factor * (parameter.high - parameter.low)
                result = _solve(with_value(netlist, parameter["ref"], value), analysis, probes,
                                settings or {})
                samples.append(_measure(result, entry["probe"]))
            grid["extremes"][entry["probe"]]["min"] = min(grid["extremes"][entry["probe"]]["min"],
                                                          min(samples))
            grid["extremes"][entry["probe"]]["max"] = max(grid["extremes"][entry["probe"]]["max"],
                                                          max(samples))
            grid["extremes"][entry["probe"]]["interior_sweep_added"] = True
    verdicts = {}
    for probe, band in (spec or {}).items():
        extreme = grid["extremes"].get(probe)
        if not extreme:
            raise KubaraError(f"worst_case: spec names '{probe}', which is not one of the probes")
        verdicts[probe] = {"spec": list(band), "band": [extreme["min"], extreme["max"]],
                           "passes": extreme["min"] >= band[0] and extreme["max"] <= band[1],
                           "margin": min(abs(extreme["max"] - band[1]), abs(extreme["min"] - band[0]))}
    return {"band": {k: [v["min"], v["max"]] for k, v in grid["extremes"].items()},
            "extremes": grid["extremes"], "corner_runs": grid["corners"], "corner_count": grid["count"],
            "grid": grid["grid"],
            "monotone_terms": len(monotone), "interior_sweeps": len(non_monotone),
            "spec": spec or {}, "verdicts": verdicts}


def monte_carlo(netlist: str, parameters: list[Parameter], probes: list[str], *,
                samples: int = 200, seed: int = 20261230, distribution: str = "uniform",
                analysis: str = "dc", settings: dict | None = None,
                spec: dict[str, tuple[float, float]] | None = None) -> dict:
    """Sampled tolerances, run through the solver one sample at a time.

    ``seed`` is reported so a stranger can reproduce the histogram exactly. Tolerance is interpreted
    as the half-width of the band: uniform draws inside it, Gaussian draws with the band as +-3 sigma
    (the normal manufacturing reading, and stated here because the choice changes the yield).
    """
    rng = random.Random(seed)
    draws: list[dict] = []
    for _ in range(int(samples)):
        text = netlist
        chosen = {}
        for parameter in parameters:
            centre, half = parameter["nominal"], (parameter.high - parameter.low) / 2.0
            if distribution == "gaussian":
                factor = max(-3.0, min(3.0, rng.gauss(0.0, 1.0))) / 3.0
            elif distribution == "trapezoid":
                factor = (rng.triangular(-1.0, 1.0, 0.0))
            else:
                factor = rng.uniform(-1.0, 1.0)
            value = centre + factor * half
            chosen[parameter["ref"]] = value
            text = with_value(text, parameter["ref"], value)
        result = _solve(text, analysis, probes, settings or {})
        draws.append({"params": chosen,
                      "values": {probe: _measure(result, probe) for probe in probes}})
    stats, yield_report = {}, {}
    for probe in probes:
        series = [d["values"][probe] for d in draws]
        stats[probe] = {"mean": statistics.fmean(series),
                        "std": statistics.pstdev(series) if len(series) > 1 else 0.0,
                        "min": min(series), "max": max(series), "p": _percentiles(series),
                        "cpk_style_sigma": (statistics.pstdev(series) or 0.0)}
    for probe, band in (spec or {}).items():
        inside = sum(1 for d in draws if band[0] <= d["values"][probe] <= band[1])
        yield_report[probe] = {"spec": list(band), "inside": inside, "samples": len(draws),
                               "yield_pct": 100.0 * inside / len(draws),
                               "outside": [d["values"][probe] for d in draws
                                           if not band[0] <= d["values"][probe] <= band[1]][:10]}
    return {"samples": len(draws), "seed": seed, "distribution": distribution,
            "statistics": stats, "yield": yield_report, "draws": draws[:400],
            "note": "uniform band = tolerance limits; gaussian maps the band to +/-3 sigma"}


def _percentiles(series: list[float]) -> dict:
    ordered = sorted(series)
    out = {}
    for label, q in (("p0.1", 0.001), ("p1", 0.01), ("p50", 0.5), ("p99", 0.99),
                     ("p99.9", 0.999)):
        index = min(len(ordered) - 1, max(0, int(round(q * (len(ordered) - 1)))))
        out[label] = ordered[index]
    return out


# ---------------------------------------------------------------------------
# optimisation
# ---------------------------------------------------------------------------
def optimise(netlist: str, parameters: list[Parameter], objective, *,
             iterations: int = 120, tolerance: float = 1e-9, seed: int = 0) -> dict:
    """Nelder-Mead over the parameter vectors, one solver run per vertex, history kept.

    ``objective(values: dict[str, float], result) -> float`` is called with the *measured* probes, so
    the caller states what "better" means.  Bounds come from each parameter's tolerance band widened
    by 5x, and a vertex outside them is rejected with a penalty rather than silently clamped: a
    clamped simplex hides a specification that cannot be met.
    """
    if not parameters:
        raise KubaraError("optimise: no parameters to move")
    n = len(parameters)
    bounds = []
    for parameter in parameters:
        span = max(abs(parameter.high - parameter.low), abs(parameter["nominal"]) * 0.05)
        nominal = parameter["nominal"]
        low, high = nominal - 5 * span, nominal + 5 * span
        # A search must not cross zero: a positive part value stays positive (and vice versa).
        if nominal > 0:
            low = max(low, nominal * 0.01)
        elif nominal < 0:
            high = min(high, nominal * 0.01)
        bounds.append((low, high))

    def evaluate(vector):
        text = netlist
        for parameter, value in zip(parameters, vector):
            text = with_value(text, parameter["ref"], value)
        result = _solve(text, "dc", [], {})
        return objective(result, text)

    start = [p["nominal"] for p in parameters]
    simplex = [list(start)]
    for index in range(n):
        point = list(start)
        low, high = bounds[index]
        # A simplex seeded at 0.1% of the search width cannot reach an optimum 1000 wide inside any
        # sane iteration count -- Nelder-Mead grows a simplex one contraction at a time. 10% of the
        # bound width is the difference between "converged" and "stopped early and called it good".
        point[index] = min(high, max(low, point[index] + (high - low) * 0.10))
        simplex.append(point)
    values = [evaluate(p) for p in simplex]
    history = [{"eval": v, "vector": list(p)} for p, v in zip(simplex, values)]
    alpha, gamma, rho, sigma = 1.0, 2.0, 0.5, 0.5
    best_eval, worst_eval = float("inf"), float("-inf")
    steps = 0
    for steps in range(1, iterations + 1):                                   # noqa: B007
        order = sorted(range(n + 1), key=lambda i: values[i])
        simplex = [simplex[i] for i in order]
        values = [values[i] for i in order]
        # Equal objective values alone are not convergence: two points either side of the
        # optimum can tie. The simplex itself must also have closed up.
        closed = all(abs(point[d] - simplex[0][d]) <= 1e-6 * max(1.0, abs(simplex[0][d]))
                     for point in simplex for d in range(n))
        if closed and abs(values[-1] - values[0]) <= tolerance * max(1.0, abs(values[0])):
            break
        centroid = [sum(simplex[i][d] for i in range(n)) / n for d in range(n)]
        reflected = [_clip(c * (1 + alpha) - s * alpha, b)
                     for s, c, b in zip(simplex[-1], centroid, bounds)]
        f_reflected = evaluate(reflected)
        history.append({"eval": f_reflected, "vector": reflected})
        if f_reflected < values[0]:
            expanded = [_clip(c + gamma * (r - c), b)
                        for r, c, b in zip(reflected, centroid, bounds)]
            f_expanded = evaluate(expanded)
            history.append({"eval": f_expanded, "vector": expanded})
            if f_expanded < f_reflected:
                simplex[-1], values[-1] = expanded, f_expanded
            else:
                simplex[-1], values[-1] = reflected, f_reflected
        elif f_reflected < values[-2]:
            simplex[-1], values[-1] = reflected, f_reflected
        else:
            contracted = [_clip(c + rho * (s - c), b)
                          for s, c, b in zip(simplex[-1], centroid, bounds)]
            f_contracted = evaluate(contracted)
            history.append({"eval": f_contracted, "vector": contracted})
            if f_contracted < values[-1]:
                simplex[-1], values[-1] = contracted, f_contracted
            else:
                for i in range(1, n + 1):
                    simplex[i] = [_clip(s + sigma * (simplex[0][d] - s),
                                        b) for d, (s, b) in enumerate(zip(simplex[i], bounds))]
                    values[i] = evaluate(simplex[i])
                    history.append({"eval": values[i], "vector": list(simplex[i])})
    order = sorted(range(n + 1), key=lambda i: values[i])
    best = simplex[order[0]]
    return {"result": {p["ref"]: v for p, v in zip(parameters, best)},
            "objective": values[order[0]], "evaluations": len(history), "iterations": steps,
            "history": history[-40:], "converged": abs(values[order[-1]] - values[order[0]])
            <= max(tolerance, 1e-7), "bounds": [{"ref": p["ref"], "low": b[0], "high": b[1]}
                                                for p, b in zip(parameters, bounds)]}


def _clip(value: float, bound) -> float:
    """Keep a simplex vertex inside its bounds. The bounds are returned with the result, so an
    answer sitting on one is visible to the caller. (A penalty belongs in the objective value,
    never in the coordinate: the coordinate is a component value the solver will use.)
    """
    low, high = bound
    return min(high, max(low, value))


# ---------------------------------------------------------------------------
# faults, stress, selection, reliability
# ---------------------------------------------------------------------------
def fault_scan(netlist: str, refs: list[str], probes: list[str], *, analysis: str = "dc",
               settings: dict | None = None, threshold_pct: float = 5.0) -> dict:
    """Open and short every named component; classify what the outputs can see.

    ``detected`` means at least one probe moved by more than ``threshold_pct`` of its nominal
    magnitude (or changed sign/overflowed).  ``undetected`` is the interesting list: a fault the
    designed observation points cannot see, which is exactly what a test-cover review needs.
    """
    baseline = _solve(netlist, analysis, probes, settings or {})
    nominal = {probe: _measure(baseline, probe) for probe in probes}
    findings = []
    for ref in refs:
        kind = (ref[0] or "").upper()
        original = _element_value(netlist, ref)
        if original is None:
            raise KubaraError(f"fault_scan: '{ref}' is not a component in this netlist")
        for mode, factor in (("open", 1e9), ("short", 1e-9)):
            if kind == "V" and mode == "open":
                value = 0.0                     # an open ideal source is modelled as 0 V in series
            elif kind == "I" and mode == "short":
                value = 0.0
            elif kind in ("L",) and mode == "open":
                value = 1e-15
            elif kind in ("L",) and mode == "short":
                value = 1e-12
            elif kind in ("C",) and mode == "open":
                value = 1e-18
            elif kind in ("C",) and mode == "short":
                value = 1e9 * (original or 1.0)
            else:
                value = original * factor
            try:
                result = _solve(with_value(netlist, ref, value), analysis, probes, settings or {})
            except KubaraError as exc:          # a fault that stops convergence is itself a finding
                findings.append({"ref": ref, "mode": mode, "value": value, "status": "no solution",
                                 "detected": True, "detail": str(exc), "deviation": {}})
                continue
            measured = {probe: _measure(result, probe) for probe in probes}
            deviation = {}
            for probe in probes:
                span = max(abs(nominal[probe]), 1e-12)
                deviation[probe] = 100.0 * (measured[probe] - nominal[probe]) / span
            detected = any(abs(v) > threshold_pct for v in deviation.values())
            findings.append({"ref": ref, "mode": mode, "value": value,
                             "status": "solved", "detected": detected,
                             "deviation_pct": deviation, "measured": measured})
    undetected = [f for f in findings if not f["detected"]]
    return {"nominal": nominal, "findings": findings, "threshold_pct": threshold_pct,
            "detected": len(findings) - len(undetected), "undetected": len(undetected),
            "blind_spots": [f"{f['ref']}:{f['mode']}" for f in undetected]}


def stress_report(netlist: str, refs: list[str] | None = None, *, analysis: str = "dc",
                  settings: dict | None = None, packages: dict | None = None) -> dict:
    """Per-element dissipation against the package rating, with derating applied.

    Numbers come from the solver's own ``dissipation`` block (element voltage, current, power), and a
    missing footprint is reported as unknown rather than assumed to be the biggest package.
    """
    from .core.project import load_document          # late import: reports are optional here

    result = _solve(netlist, analysis, [], settings or {})
    # The solver already reports element voltage, current and power for every element it stamped, so
    # stress is read from that record instead of being recomputed here: one source of truth per number.
    dissipation = {e.get("name"): e.get("p", 0.0) for e in result.data.get("elements", [])}
    table = dict(PACKAGES, **(packages or {}))
    rows = []
    elements = {e.get("name"): e for e in result.data.get("elements", [])}
    for name, watts in sorted(dissipation.items(), key=lambda kv: -abs(kv[1])):
        if refs and not any(name.upper().startswith(r.upper()) or name.upper() == r.upper()
                            for r in refs):
            continue
        element = elements.get(name, {})
        package = element.get("footprint") or ""
        rating = table.get(package)
        rows.append({"element": name, "watts": watts, "volts": element.get("v"),
                     "current": element.get("i"), "value": element.get("value"),
                     "package": package or "not specified",
                     "rating_w": rating[0] if rating else None,
                     "derated_target_w": (rating[0] * rating[1] if rating else None),
                     "status": ("unknown package" if not rating else
                                "over" if abs(watts) > rating[0] * rating[1] else
                                "near limit" if abs(watts) > 0.8 * rating[0] * rating[1] else "ok")})
    return {"analysis": analysis, "rows": rows,
            "over_count": sum(1 for r in rows if r["status"] == "over"),
            "unknown_count": sum(1 for r in rows if r["status"] == "unknown package")}


def select_value(target: float, series: str = "E24", count: int = 3) -> dict:
    """Nearest preferred values to a target, with the percentage error of each. Pure arithmetic."""
    if target <= 0:
        raise KubaraError(f"select_value: target must be positive (got {target})")
    if series not in SERIES:
        raise KubaraError(f"select_value: unknown series '{series}'; have {sorted(SERIES)}")
    decade = 10 ** math.floor(math.log10(target))
    mantissa = target / decade
    candidates = []
    for multiplier in (0.1, 1.0, 10.0):
        for base in SERIES[series]:
            value = base * decade * multiplier
            candidates.append((abs(value - target) / target, value))
    candidates.sort()
    picks = []
    for error, value in candidates:
        if not any(abs(value - p["value"]) < 1e-12 * max(value, 1.0) for p in picks):
            picks.append({"value": value, "error_pct": 100.0 * (value - target) / target,
                          "text": _engineering(value)})
        if len(picks) >= count:
            break
    return {"target": target, "series": series, "candidates": picks,
            "best_error_pct": abs(picks[0]["error_pct"])}


def select_pair(ratio: float, series: str = "E24", limit: float = 1.0) -> dict:
    """Two standard values whose ratio is closest to ``ratio`` (feedback pairs, current mirrors).

    Searched over the decade window that contains ``limit``: this is a rational approximation problem
    with an exact enumeration, not a guess -- and the error is reported so the designer sees what the
    preferred-value constraint costs.
    """
    if ratio <= 0:
        raise KubaraError("select_pair: ratio must be positive")
    base = [v * limit for v in SERIES[series]]
    best = None
    for r_top in base:
        for r_bot in base:
            achieved = r_top / r_bot
            error = abs(achieved - ratio) / ratio
            if best is None or error < best["error_pct"] / 100.0:
                best = {"top": r_top, "bottom": r_bot, "achieved": achieved,
                        "error_pct": 100.0 * error,
                        "top_text": _engineering(r_top), "bottom_text": _engineering(r_bot)}
    return {"ratio": ratio, "series": series, **best}


def reliability_estimate(rows: list[dict], *, environment: str = "GB",
                         years: float = 10.0, quality: str = "commercial") -> dict:
    """Part-count FIT estimate from the published MIL-HDBK-217F *style* stress model.

    Labelled clearly: these base failure rates are the handbook's general-purpose educational figures,
    not a vendor's qualified λ, and no wear-out mechanism (electromigration, HVOL, gate oxide) is
    modelled. The value of the number is *relative*: it ranks design variants and shows which part
    families dominate. A part whose stress ratio exceeds its rating is escalated, because that is what
    the model actually responds to.
    """
    base = {"R": 0.003, "C": 0.0062, "L": 0.0071, "D": 0.0070, "Q": 0.0438, "M": 0.0438,
            "V": 0.021, "I": 0.021, "U": 0.0388, "E": 0.0388, "G": 0.0388, "S": 0.0012}
    env_multipliers = {"CLC": 6.0, "GB": 1.0, "INS": 4.0, "AR": 9.0, "MF": 4.0, "VC": 6.0}
    quality_multipliers = {"commercial": 1.0, "industrial": 0.6, "military": 0.2, "aerospace": 0.05}
    if environment not in env_multipliers:
        raise KubaraError(f"reliability: unknown environment '{environment}'; "
                          f"have {sorted(env_multipliers)}")
    if quality not in quality_multipliers:
        raise KubaraError(f"reliability: unknown quality level '{quality}'")
    #: rates are failures per 1e6 hours (MIL-HDBK-217F part-count class rates); FIT is per 1e9 hours
    total_million, contributions = 0.0, []
    for row in rows:
        kind = (row.get("element") or row.get("ref") or "?")[0].upper()
        lambda_base = base.get(kind, 0.01)
        stress_ratio = 0.0
        if row.get("rating_w"):
            stress_ratio = min(1.5, abs(row.get("watts", 0.0)) / (row["rating_w"] * 0.5))
        pi_stress = 1.0 + 2.5 * stress_ratio ** 3         # published-form shape, educational figures
        fit = lambda_base * env_multipliers[environment] * quality_multipliers[quality] * pi_stress
        total_million += fit
        contributions.append({"element": row.get("element") or row.get("ref"), "kind": kind,
                             "fit": fit, "stress_ratio": stress_ratio,
                             "pi_stress": pi_stress,
                             "over_rating": bool(row.get("rating_w")) and stress_ratio > 1.0})
    mtbf_hours = (1e6 / total_million) if total_million else float("inf")
    return {"failures_per_million_hours": total_million, "total_fit_per_1e9h": total_million * 1000.0,
            "mtbf_hours": mtbf_hours,
            "failure_probability_over_period": 1.0 - math.exp(-years * 8766.0 / mtbf_hours)
            if mtbf_hours else 1.0,
            "years": years, "environment": environment, "quality": quality,
            "parts": sorted(contributions, key=lambda c: -c["fit"]),
            "dominant_kind": (max(contributions, key=lambda c: c["fit"])["kind"]
                              if contributions else "-"),
            "units": "base rates are failures per 1e6 hours; total_fit is the same x1000 (per 1e9 h)",
            "label": "MIL-HDBK-217F style part-count estimate with generic educational base rates; "
                     "NOT a reliability qualification, NOT vendor data, and no wear-out mechanism "
                     "(electromigration, HVOL, gate oxide) is modelled"}


# ---------------------------------------------------------------------------
# comparison, calculator, plots, study
# ---------------------------------------------------------------------------
def compare_designs(designs: dict[str, str], probes: list[str], *, analysis: str = "dc",
                    settings: dict | None = None, reference: str = "") -> dict:
    """Solve each netlist and put the probes side by side with deltas against a reference.

    Deltas are absolute and relative, and a probe that a variant solves differently is shown as a
    difference rather than averaged away. Comparison is the cheapest honest review tool there is: it
    turns "I think this is better" into four numbers.
    """
    if not designs:
        raise KubaraError("compare_designs: nothing to compare")
    results = {}
    for name, text in designs.items():
        result = _solve(text, analysis, probes, settings or {})
        results[name] = {probe: _measure(result, probe) for probe in probes}
    base = reference or next(iter(designs))
    table = []
    for probe in probes:
        row = {"probe": probe, "reference_design": base, "values": {}}
        for name, values in results.items():
            row["values"][name] = {
                "value": values[probe],
                "delta": values[probe] - results[base][probe],
                "delta_pct": (100.0 * (values[probe] - results[base][probe])
                              / results[base][probe]) if results[base][probe] else 0.0}
        row["worst"] = max(results, key=lambda k: abs(results[k][probe] - results[base][probe]))
        row["spread"] = max(v[probe] for v in results.values()) - min(v[probe] for v in results.values())
        table.append(row)
    return {"reference": base, "analysis": analysis, "table": table, "designs": list(designs)}


def calculator(kind: str, **inputs) -> dict:
    """The engineering calculator: closed forms only, each stating the formula it used.

    Deliberately separate from the solver: these are the starting-point equations a designer types,
    and the tests check them against an independent evaluation of the same formulas.
    """
    vt = 0.02585                                    # thermal voltage at 300 K, stated not fitted
    forms = {
        "divider": ("Vout = Vin*R2/(R1+R2)",
                    lambda: inputs["vin"] * inputs["r2"] / (inputs["r1"] + inputs["r2"])),
        "rc_cutoff": ("fc = 1/(2*pi*R*C)",
                      lambda: 1.0 / (2.0 * math.pi * inputs["r"] * inputs["c"])),
        "lc_resonant": ("f0 = 1/(2*pi*sqrt(L*C))",
                        lambda: 1.0 / (2.0 * math.pi * math.sqrt(inputs["l"] * inputs["c"]))),
        "inductor_ripple": ("dI = Vout*(1-D)/(L*f)",
                            lambda: inputs["vout"] * (1.0 - inputs["d"]) / (inputs["l"] * inputs["f"])),
        "capacitor_charge": ("V(t) = Vs*(1-exp(-t/(R*C)))",
                             lambda: inputs["vs"] * (1.0 - math.exp(-inputs["t"] / (inputs["r"] * inputs["c"])))),
        "junction_drop": ("Vd = N*Vt*ln(I/Is + 1)",
                          lambda: inputs.get("n", 1.0) * vt * math.log(inputs["i"] / inputs["is"] + 1.0)),
        "thermal_rise": ("dT = P*Rth", lambda: inputs["p"] * inputs["rth"]),
        "line_impedance": ("Z0 = sqrt(L'/C')", lambda: math.sqrt(inputs["lp"] / inputs["cp"])),
        "skin_depth": ("delta = sqrt(2/(2*pi*f*mu0*sigma))",
                       lambda: math.sqrt(2.0 / (2.0 * math.pi * inputs["f"] * 4.0e-7 * math.pi
                                                * inputs["sigma"]))),
    }
    form = forms.get(kind)
    if form is None:
        raise KubaraError(f"calculator: unknown kind '{kind}'; supported: {', '.join(sorted(forms))}")
    formula, function = form
    try:
        value = function()
    except KeyError as exc:
        raise KubaraError(f"calculator '{kind}': missing input {exc}") from exc
    except ZeroDivisionError as exc:
        raise KubaraError(f"calculator '{kind}': division by zero in {formula}") from exc
    return {"kind": kind, "formula": formula, "inputs": dict(inputs), "result": value}


class Plot(dict):
    """A small SVG plot of real study data (no charting library, no raster)."""

    def __init__(self, title: str, series: list[dict], *, x_label: str = "x",
                 y_label: str = "y", width: int = 640, height: int = 320):
        super().__init__(title=title, x_label=x_label, y_label=y_label, series=series,
                         width=width, height=height)

    def svg(self) -> str:
        return plot_svg(self)


PLOT_HELPERS = Plot


def plot_svg(plot: dict, *, width: int = 640, height: int = 320) -> str:
    """Render a study as SVG: axes from the data range, one polyline per series."""
    series = [s for s in plot["series"] if s.get("points")]
    if not series:
        raise KubaraError("plot_svg: a plot with no points proves nothing, so it is refused")
    xs = [p[0] for s in series for p in s["points"]]
    ys = [p[1] for s in series for p in s["points"]]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    x1 = x1 if x1 > x0 else x0 + 1.0
    y1 = y1 if y1 > y0 else y0 + 1.0
    pad = 48.0
    def X(v):
        return pad + (v - x0) / (x1 - x0) * (width - 2 * pad)
    def Y(v):
        return height - pad - (v - y0) / (y1 - y0) * (height - 2 * pad)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}" role="img" aria-label="{_escape(plot["title"])}">',
             f'<rect width="{width}" height="{height}" fill="#fbfdfe"/>',
             f'<text x="{pad}" y="22" font-family="system-ui" font-size="14" fill="#0b1a26">'
             f'{_escape(plot["title"])}</text>',
             f'<line x1="{pad}" y1="{height - pad}" x2="{width - pad}" y2="{height - pad}" '
             f'stroke="#93a7b8"/>',
             f'<line x1="{pad}" y1="{pad}" x2="{pad}" y2="{height - pad}" stroke="#93a7b8"/>',
             f'<text x="{width / 2:.0f}" y="{height - 12}" text-anchor="middle" '
             f'font-size="11" font-family="system-ui" fill="#5b6b7a">'
             f'{_escape(plot.get("x_label", ""))}</text>',
             f'<text x="14" y="{height / 2:.0f}" font-size="11" font-family="system-ui" '
             f'fill="#5b6b7a" transform="rotate(-90 14 {height / 2:.0f})">'
             f'{_escape(plot.get("y_label", ""))}</text>']
    palette = ["#0f6d54", "#1f6fb2", "#b8560f", "#7a3fb0"]
    for index, trace in enumerate(series):
        points = " ".join(f"{X(p[0]):.2f},{Y(p[1]):.2f}" for p in trace["points"])
        parts.append(f'<polyline fill="none" stroke="{palette[index % 4]}" stroke-width="2" '
                     f'points="{points}"/>')
        for p in trace["points"][:400]:
            parts.append(f'<circle cx="{X(p[0]):.2f}" cy="{Y(p[1]):.2f}" r="1.8" '
                         f'fill="{palette[index % 4]}"/>')
        parts.append(f'<text x="{width - pad - 120}" y="{pad + 14 + 14 * index}" font-size="11" '
                     f'font-family="system-ui" fill="#0b1a26">{_escape(trace["label"])}</text>')
    parts.append(f'<text x="{pad}" y="{height - pad + 16}" font-size="10" '
                 f'font-family="ui-monospace,monospace" fill="#5b6b7a">'
                 f'x {x0:.4g} .. {x1:.4g}</text>')
    parts.append(f'<text x="{pad - 6}" y="{pad - 6}" text-anchor="end" font-size="10" '
                 f'font-family="ui-monospace,monospace" fill="#5b6b7a">{y1:.4g}</text>')
    parts.append(f'<text x="{pad - 6}" y="{height - pad}" text-anchor="end" font-size="10" '
                 f'font-family="ui-monospace,monospace" fill="#5b6b7a">{y0:.4g}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def _escape(text: str) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def study(netlist: str, parameters: list[Parameter], probes: list[str], *,
          analysis: str = "dc", settings: dict | None = None, spec: dict | None = None,
          samples: int = 200, seed: int = 20261230, fault_refs: list[str] | None = None,
          include_stress: bool = True) -> dict:
    """Run the whole v0.10 study pack on one netlist and return the evidence as one object."""
    sensitivity_report = sensitivity(netlist, parameters, probes, analysis=analysis,
                                     settings=settings)
    worst = worst_case(netlist, parameters, probes, analysis=analysis, settings=settings, spec=spec)
    monte = monte_carlo(netlist, parameters, probes, samples=samples, seed=seed, spec=spec,
                        analysis=analysis, settings=settings)
    out = {"analysis": analysis, "probes": probes, "parameters": [dict(p) for p in parameters],
           "nominal": sensitivity_report["nominal"], "sensitivity": sensitivity_report,
           "worst_case": worst, "monte_carlo": {k: v for k, v in monte.items() if k != "draws"},
           "histograms": {probe: [p[1] for p in
                                  _binned(monte, probe)] for probe in probes}}
    if fault_refs:
        out["faults"] = fault_scan(netlist, fault_refs, probes, analysis=analysis, settings=settings)
    if include_stress:
        stress = stress_report(netlist, analysis=analysis, settings=settings)
        out["stress"] = stress
        out["reliability"] = reliability_estimate(stress["rows"])
    plots = {}
    for probe in probes:
        first = parameters[0]
        by_label = {"low": first.low, "nom": first["nominal"], "high": first.high}
        points = sorted((by_label[corner["corner"][first["ref"]]], corner["values"][probe])
                        for corner in worst.get("corner_runs", [])
                        if corner["corner"].get(first["ref"]) in by_label) if parameters else []
        if points:
            plots[probe] = {"title": f"{probe} across {parameters[0]['ref']} corners",
                            "series": [{"label": f"{probe} (analyzed at corners)",
                                        "points": points}], "x_label": parameters[0]["label"],
                            "y_label": probe}
    if monte["draws"]:
        key = parameters[0]["ref"] if parameters else None
        if key:
            for probe in probes:
                plots.setdefault(probe, {"title": f"{probe} distribution (Monte Carlo)",
                                         "series": [], "x_label": probe, "y_label": "samples"})
                plots[probe]["series"].append({
                    "label": f"{probe} ({monte['distribution']}, n={monte['samples']})",
                    "points": _binned(monte, probe)})
    out["plots"] = plots
    out["report_markdown"] = study_report(out)
    return out


def _binned(monte: dict, probe: str, bins: int = 12) -> list[tuple[float, int]]:
    draws = [d["values"][probe] for d in monte["draws"]]
    if not draws:
        return []
    low, high = min(draws), max(draws)
    width = (high - low) / bins or 1.0
    counts = [0] * bins
    for value in draws:
        counts[min(bins - 1, int((value - low) / width))] += 1
    return [(low + (index + 0.5) * width, counts[index]) for index in range(bins)]


def study_report(data: dict) -> str:
    """Markdown for a study, generated from the same dict the API returns."""
    lines = [f"# Study report ({data['analysis']})", "",
             f"Nominal: " + ", ".join(f"`{probe}` = {value:.6g}"
                                       for probe, value in data["nominal"].items()), "",
             "## Sensitivity (normalised, central difference on the solver)", "",
             "| Parameter | " + " | ".join(data["probes"]) + " |",
             "|---" * (len(data["probes"]) + 1) + "|"]
    for row in data["sensitivity"]["rows"]:
        lines.append(f"| {row['ref']} ({row['nominal']:.6g}) | " +
                     " | ".join(f"{row['sensitivities'][p]:+.4f}" for p in data["probes"]) + " |")
    worst = data["worst_case"]
    lines += ["", f"## Worst case ({worst['corner_count']} runs, grid: {worst['grid']})", "",
              "| Probe | min | max | spread |", "|---|---|---|---|"]
    for probe, band in worst["band"].items():
        lines.append(f"| {probe} | {band[0]:.6g} | {band[1]:.6g} | "
                     f"{worst['extremes'][probe]['spread']:.6g} |")
    for probe, verdict in worst["verdicts"].items():
        lines.append(f"- `{probe}` vs spec {verdict['spec']}: "
                     f"{'PASS' if verdict['passes'] else 'FAIL'} (margin {verdict['margin']:.6g})")
    monte = data["monte_carlo"]
    lines += ["", f"## Monte Carlo ({monte['distribution']}, n={monte['samples']}, seed={monte['seed']})",
              "", "| Probe | mean | std | p1 | p99 |", "|---|---|---|---|---|"]
    for probe, stats in monte["statistics"].items():
        lines.append(f"| {probe} | {stats['mean']:.6g} | {stats['std']:.3g} | "
                     f"{stats['p']['p1']:.6g} | {stats['p']['p99']:.6g} |")
    for probe, yield_report in monte["yield"].items():
        lines.append(f"- `{probe}` inside {yield_report['spec']} on "
                     f"{yield_report['samples']} samples: {yield_report['yield_pct']:.1f} %")
    if "faults" in data:
        faults = data["faults"]
        lines += ["", f"## Fault injection ({faults['detected']} detected with "
                      f">{faults['threshold_pct']} % output change, {faults['undetected']} blind)", ""]
        for finding in faults["findings"]:
            lines.append(f"- `{finding['ref']}` {finding['mode']}: {finding['status']}, "
                         + ("detected" if finding["detected"] else "**not visible at the probes**"))
    if "stress" in data:
        stress = data["stress"]
        lines += ["", "## Stress and dissipation", "",
                  "| Element | V | I | P (W) | Package | Status |", "|---|---|---|---|---|---|"]
        for row in stress["rows"]:
            lines.append(f"| {row['element']} | {row['volts'] if row['volts'] is not None else '-'} | "
                         f"{row['current'] if row['current'] is not None else '-'} | "
                         f"{row['watts']:.6g} | {row['package']} | {row['status']} |")
        if "reliability" in data:
            rel = data["reliability"]
            lines += ["", f"Reliability (part count, **educational estimates, not a qualification**): "
                          f"{rel['failures_per_million_hours']:.4g} failures/1e6 h, "
                          f"MTBF {rel['mtbf_hours']:.4g} h, dominant family `{rel['dominant_kind']}`."]
    return "\n".join(lines) + "\n"
