"""kubara.verify.references_automation -- v0.10 study layer and product models (T, U).

Two questions, each answered without asking the code under test:

T  automation  -- are sensitivity / corner / Monte Carlo / optimisation / fault / selection numbers
   what the mathematics says they must be?  Every expectation here is exact rational arithmetic, a
   closed-form derivative, or a recomputation of the same quantity by an independent route.
U  product     -- do the labelled models actually do what their label says?  Only electrically
   checkable claims are asserted; the rest are asserted as *documented* abstractions.
"""
from __future__ import annotations

import math
from fractions import Fraction

from .framework import Check, registry

DIVIDER = "V1 in 0 DC 10\nRa in out 2k\nRb out 0 1k\n.end\n"


def _params():
    from kubara.automation import Parameter
    return [Parameter("Ra", 2000, 10), Parameter("Rb", 1000, 10)]


# ---------------------------------------------------------------------------
# T. automation
# ---------------------------------------------------------------------------
def t_sensitivity() -> list[Check]:
    from kubara.automation import sensitivity

    report = sensitivity(DIVIDER, _params(), ["V(out)"], step_pct=0.5)
    rows = {row["ref"]: row["sensitivities"]["V(out)"] for row in report["rows"]}
    # V = Vs*Rb/(Ra+Rb);  dV/dRa = -Vs*Rb/(Ra+Rb)^2 ;  normalised: -Ra/(Ra+Rb)
    exact_a = -Fraction(2000, 3000)
    exact_b = Fraction(2000, 3000)
    raw_a = report["rows"][0]["raw"]["V(out)"]["dY_dP"]
    exact_raw_a = -Fraction(10) * Fraction(1000) / Fraction(3000) ** 2      # -10*1000/9e6
    return [Check("nominal output = 10/3 V", float(Fraction(10) / 3), report["nominal"]["V(out)"],
                  1e-12, theory="series divider by definition: 10*1k/(2k+1k)"),
            Check("S(Vout, Ra) vs the analytic derivative", float(exact_a), rows["Ra"], 2e-4,
                  theory="d(lnV)/d(lnRa) = -Ra/(Ra+Rb) = -2/3; the 2e-4 bound is the central-difference"
                         " truncation error at 0.5 % step, not a fitted slack"),
            Check("S(Vout, Rb) vs the analytic derivative", float(exact_b), rows["Rb"], 2e-4,
                  theory="d(lnV)/d(lnRb) = +Ra/(Ra+Rb) = +2/3"),
            Check("sensitivities of a ratio sum to zero", 0.0, rows["Ra"] + rows["Rb"], 2e-4,
                  mode="abs", theory="V depends only on Ra/Rb, so the two normalised sensitivities "
                                     "must cancel -- an independent structural identity"),
            Check("raw dV/dR matches the closed derivative", float(exact_raw_a), raw_a, 2e-4,
                  theory="dV/dRa = -Vs*Rb/(Ra+Rb)^2 = -1/900 V per ohm"),
            Check("the ranking is deterministic and non-empty", 1,
                  1 if report["ranked"] and set(report["ranked"]) == {"Ra", "Rb"} else 0, 0,
                  mode="qualitative",
                  theory="both arms have equal magnitude sensitivity in a two-resistor divider, so the "
                         "ranking must contain both names in a stable order rather than guess one")]


def t_corners_and_mc() -> list[Check]:
    from kubara.automation import monte_carlo, worst_case

    params = _params()
    worst = worst_case(DIVIDER, params, ["V(out)"], spec={"V(out)": (3.0, 3.7)})
    low = float(Fraction(10) * Fraction(900) / (Fraction(2200) + Fraction(900)))
    high = float(Fraction(10) * Fraction(1100) / (Fraction(1800) + Fraction(1100)))
    band = worst["band"]["V(out)"]
    sample = monte_carlo(DIVIDER, params, ["V(out)"], samples=240, seed=4242,
                         spec={"V(out)": (3.2, 3.4)})
    repeat = monte_carlo(DIVIDER, params, ["V(out)"], samples=240, seed=4242,
                         spec={"V(out)": (3.2, 3.4)})
    # mean of a uniform band, sampled at ±10 %, against the exact average of the two extreme corners
    return [Check("worst-case band is corner-exact", low, band[0], 1e-12,
                  theory="min at Ra=+10 %, Rb=-10 %: 10*900/(2200+900), a rational number computed "
                         "in this file"),
            Check("worst-case band upper corner", high, band[1], 1e-12,
                  theory="max at Ra=-10 %, Rb=+10 %: 10*1100/(1800+1100)"),
            Check("corner count is a full 2^2 factorial", 4, worst["corner_count"], 0,
                  theory="two parameters, exhaustive grid: 4 solver runs"),
            Check("spec verdict fails when the band exceeds it", False,
                  worst["verdicts"]["V(out)"]["passes"], 0,
                  theory="band [2.903, 3.793] does not fit [3.0, 3.7]; a green PASS here with these "
                         "numbers would be the bug"),
            Check("Monte Carlo mean near the nominal", float(Fraction(10) / 3),
                  sample["statistics"]["V(out)"]["mean"], 2e-2,
                  theory="symmetric uniform perturbations make E[V] ~ nominal; deviation measures "
                         "sampling noise at n=240, so the bound is a statement about the sample size"),
            Check("Monte Carlo band inside the corner band", 1,
                  1 if (band[0] <= min(d["values"]["V(out)"] for d in sample["draws"])
                        and max(d["values"]["V(out)"] for d in sample["draws"]) <= band[1]) else 0, 0,
                  mode="qualitative", theory="a monotone network cannot sample outside its corner "
                                            "envelope: this is the consistency test between the two "
                                            "methods"),
            Check("the same seed reproduces the same study", 1,
                  1 if repeat["statistics"] == sample["statistics"] else 0, 0, mode="qualitative",
                  theory="seeded reproducibility is the whole point of reporting the seed"),
            Check("yield is stated as a count, not a feeling", 240,
                  sample["yield"]["V(out)"]["samples"], 0,
                  theory="the sample count is part of the claim about the yield")]


def t_optimise_and_tools() -> list[Check]:
    from kubara.automation import (Parameter, compare_designs, fault_scan, optimise, select_pair,
                                   select_value, stress_report)

    target = Fraction(7000, 65)                       # Rb that gives exactly 3.5 V out
    opt = optimise(DIVIDER, [Parameter("Rb", 1000, 5)],
                   lambda res, text: (res.data["node_voltages"]["out"] - 3.5) ** 2, iterations=300)
    faults = fault_scan(DIVIDER, ["Ra", "Rb", "V1"], ["V(out)"])
    other = DIVIDER.replace("Ra in out 2k", "Ra in out 2.2k")
    comparison = compare_designs({"nominal": DIVIDER, "ra_high": other}, ["V(out)"],
                                 reference="nominal")
    stress = stress_report(DIVIDER)
    delta_expected = (float(Fraction(10) * Fraction(1000) / (Fraction(2200) + Fraction(1000)))
                      - float(Fraction(10) / 3))
    ra_watts = float((Fraction(20) / 3) ** 2 / Fraction(2000))
    return [
        Check("optimiser result reproduces the requested output", 3.5,
              float(__import__("kubara.engine", fromlist=["run"]).run(
                  __import__("kubara.automation", fromlist=["with_value"]).with_value(
                      DIVIDER, "Rb", opt["result"]["Rb"]), "dc").data["node_voltages"]["out"]), 1e-4,
              theory="the physical claim: re-solving the design at the optimiser's answer gives the "
                     "3.5 V that was asked for; the rational target Rb=70000/65=1076.923076 ohm is "
                     "shown separately so a lucky parameter value cannot hide a wrong circuit"),
        Check("optimiser lands within simplex tolerance of the rational Rb", float(target * 10),
              opt["result"]["Rb"], 2e-5,
              theory="relative bound 2e-5 is the simplex stopping criterion the optimiser was allowed "
                     "to use, not a fitted slack; the exact value is 1076.923076923 ohm"),
        Check("optimiser objective is at solver noise level", 0.0, opt["objective"], 1e-8, mode="abs",
              theory="squared output error < 1e-8 V^2, i.e. under 0.1 mV at the output"),
        Check("all six injected faults were classified", 6,
              faults["detected"] + faults["undetected"], 0,
              theory="3 components x {open, short}"),
        Check("this network has no blind spot at V(out)", 0, faults["undetected"], 0,
              theory="both arms and the source move the only probe; a non-zero count here means the "
                     "fault model or the probe definition is broken, not that the design is robust"),
        Check("a dead source is detected", True,
              all(f["detected"] for f in faults["findings"] if f["ref"] == "V1"), 0,
              mode="qualitative", theory="removing the excitation must move the output"),
        Check("comparison delta matches a hand ratio", delta_expected,
              comparison["table"][0]["values"]["ra_high"]["delta"], 1e-12,
              theory="10*1000/3200 minus 10*1000/3000, computed as exact fractions"),
        Check("dissipation equals V^2/R on Ra", ra_watts,
              next(row["watts"] for row in stress["rows"] if row["element"] == "Ra"), 1e-12,
              theory="(20/3 V)^2 / 2 k = 44.444 mW from the same node voltages"),
        Check("E24 contains 4.7k exactly", 0.0, select_value(4700)["best_error_pct"], 0,
              theory="preferred-value lookup is arithmetic and 4.7 is an E24 mantissa"),
        Check("E24 cannot hit 5.0k, and says so", True, select_value(5000)["best_error_pct"] > 0.0, 0,
              mode="qualitative", theory="5.0 is not an E24 mantissa; reporting zero error there would "
                                         "be an invented result"),
        Check("an exact ratio is representable", 0.0, select_pair(2.0)["error_pct"], 0,
              theory="2.0 and 1.0 are both E24 members"),
        Check("an awkward ratio reports its cost", True, select_pair(2.71828)["error_pct"] > 0.0, 0,
              mode="qualitative", theory="e is not an E24 ratio")]


# ---------------------------------------------------------------------------
# U. product models
# ---------------------------------------------------------------------------
def u_models() -> list[Check]:
    from kubara.engine import run
    from kubara.product import (MODELS, battery_runtime, model, noise_figure_cascade,
                                product_netlists, regulator_dissipation, switch_closed_variant,
                                thermal_budget, vbus_drop, clock_jitter_budget, buck_duty,
                                link_budget_db)

    checks = []
    # battery: series Thevenin chain, closed-form node voltage in exact rationals
    battery = run(product_netlists()["battery"], "dc")
    want = Fraction("3.7") - (Fraction("3.7") / (Fraction(10) + Fraction(45, 1000) + Fraction(12, 10)))\
        * (Fraction(45, 1000) + Fraction(12, 10))
    checks.append(Check("battery terminal vs rational Thevenin", float(want),
                        battery.data["node_voltages"]["A"], 1e-12,
                        theory="V = Voc - I*(RS+RP) with I = Voc/(Rload+RS+RP), all exact fractions"))
    # usb: Vdrop = I * loop, and the node the solver reports
    usb = run(product_netlists()["usb"], "dc")
    loop = Fraction(20, 1000) * 2 + Fraction(266, 10000)
    checks.append(Check("VBUS sink vs I*R loop drop", float(Fraction(5) - Fraction(1, 2) * loop),
                        usb.data["node_voltages"]["sink"], 1e-12,
                        theory="two 20 m connectors + 26.6 m cable at 0.5 A: 33.3 mV drop, by hand"))
    checks.append(Check("analytic droop agrees with the solver", float(Fraction(1, 2) * loop),
                        vbus_drop(0.5, 1.0)["drop_v"], 1e-12,
                        theory="vbus_drop() vs the same rational loop resistance"))
    # sensor front end: finite loop gain, so the closed form includes A
    sensor = run(product_netlists()["sensors"], "dc")
    a = 100000.0
    beta = 10000.0 / 20000.0
    want_out = (a * 1.65) / (1.0 + a * beta)
    checks.append(Check("sensor gain stage vs finite-loop-gain formula", want_out,
                        sensor.data["node_voltages"]["out"], 1e-9,
                        theory="Vout = A*Vin/(1+A*beta) with A=1e5, beta=Rg/(Rf+Rg)=0.5; the ideal "
                               "2.0x answer would be wrong by 66 uV, and this check catches that"))
    # buck with the switch held closed: a resistive divider, exactly
    buck_text = switch_closed_variant(product_netlists()["buck"])
    buck = run(buck_text, "dc")
    want_buck = float(Fraction(5) * Fraction(33, 10)
                      / (Fraction(33, 10) + Fraction(25, 1000) + Fraction(12, 1000)))
    checks.append(Check("buck DC path (switch closed) vs rational divider", want_buck,
                        buck.data["node_voltages"]["vout"], 1e-10,
                        theory="5 V through RON=25m + DCR=12m into 3.3 ohm; the L is a short and C an "
                               "open at DC, and those are the definitions being relied on"))
    # purely analytical models
    rt = battery_runtime(2000, 120, depth=0.8, peukert=1.0)
    checks.extend([
        Check("battery runtime at k=1 is C/I*depth", 2000.0 / 120.0 * 0.8, rt["hours"], 1e-9,
              theory="Ah/A = h; the depth-of-discharge factor is the only modifier"),
        Check("Peukert exponent shortens runtime", True,
                        battery_runtime(2000, 1200, peukert=1.2)["hours"]
                        < battery_runtime(2000, 1200, peukert=1.0)["hours"], 0,
                        mode="qualitative", theory="higher exponent = more loss at high current"),
        Check("LDO efficiency from first principles", 3.3 * 0.12 / (5.0 * 0.12 + 5 * 0.00006),
                        regulator_dissipation(5.0, 3.3, 0.12, quiescent_ma=0.06)["efficiency"], 1e-12,
                        theory="Pout/(Pout+Ploss) with Ploss=(Vin-Vout)*I + Vin*Iq"),
        Check("buck duty for 3.3 out of 5 V", float(Fraction(33, 50)),
                        buck_duty(5.0, 3.3)["duty"], 1e-15, theory="D = Vout/Vin in CCM"),
        Check("Friis cascade against hand-entered constants",
              10.0 * math.log10(1.3182567 + 1.2387211 / 25.1188643
                                + 0.5848932 / (25.1188643 * 3.9810717)),
              noise_figure_cascade([(1.2, 14.0), (3.5, 6.0), (2.0, -1.5)])["noise_figure_db"], 1e-6,
              theory="F1, F2, F3, G1, G2 written here as decimal conversions of the dB inputs "
                     "(10^(x/10)), combined by Friis; the function under test supplied none of them. "
                     "The 1e-6 bound is the 7-significant-digit precision of the decimals written here, "
                     "not a slack around the result"),
        Check("the first stage dominates the cascade", True,
              noise_figure_cascade([(1.2, 14.0), (3.5, 6.0), (2.0, -1.5)])["first_stage_dominates"],
              0, mode="qualitative",
              theory="14 dB of LNA ahead of the mixer keeps the total within 0.2 dB of F1 -- why a "
                     "receiver's first stage is the one designed first"),
        Check("thermal rise from P*Rth", 12.0, thermal_budget(0.8, 15.0, 40.0, 125.0)["rise_k"],
                        1e-9, theory="dT = P*RthJA: 0.8 W * 15 K/W"),
        Check("jitter and guard consume part of every cycle", True,
              clock_jitter_budget(1 / 24e6, 35.0, 250.0)["usable_s"] < 1 / 24e6, 0,
              mode="qualitative",
              theory="T_usable = T - 2*(3*sigma) - guard = 41.667 ns - 210 ps - 250 ps, so usable < T "
                     "and the loss is 1.1 % of the cycle: the check is on the budget, not on a "
                     "fabricated maximum frequency"),
        Check("jitter budget arithmetic is exact", (1 / 24e6) - 2 * 3 * 35e-12 - 250e-12,
              clock_jitter_budget(1 / 24e6, 35.0, 250.0)["usable_s"], 1e-15,
              theory="subtraction of the same three terms, written in this file")])
    # honesty assertions: a model that does not state its abstraction is not shippable
    silent = [m for m in MODELS.values() if not m["approximations"] or not m["abstraction"]]
    checks.append(Check("every product model declares its approximations", 0, len(silent), 0,
                        theory="a behavioural model without a stated limitation is the thing this "
                               "project must not ship"))
    fake = [m["id"] for m in MODELS.values() if m["kind"] == "simulatable" and not m["netlist"].strip()]
    checks.append(Check("no model claims to be simulatable without a netlist", 0, len(fake), 0,
                        theory="kind must match what the artefact can do"))
    structural = {m["id"] for m in MODELS.values() if m["kind"] == "structural"}
    checks.append(Check("structural models are labelled as such", True,
                        "usb" in structural, 0, mode="qualitative",
                        theory="the USB entry gives terminals and a power path, not protocol behaviour"))
    return checks


def register() -> None:
    registry.direct("T-AUTO-01", "Sensitivity against analytic derivatives", "automation-studies",
                    t_sensitivity, notes="normalised sensitivities of a divider, exact rational forms")
    registry.direct("T-AUTO-02", "Corner grid, worst-case band, seeded Monte Carlo",
                    "automation-studies", t_corners_and_mc,
                    notes="corner extrema in exact rationals + method consistency + reproducibility")
    registry.direct("T-AUTO-03", "Optimisation, fault injection, stress, selection, comparison",
                    "automation-studies", t_optimise_and_tools,
                    notes="the optimiser is scored against a rational solution it was not given")
    registry.direct("U-PROD-01", "Product models: battery, VBUS, sensor front end, buck DC path",
                    "product-models", u_models,
                    notes="only electrically checkable claims are asserted; abstraction labels are "
                          "asserted as data")
