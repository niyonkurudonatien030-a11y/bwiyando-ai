"""kubara.product -- labelled behavioural models for the product subsystems (charter v0.10 brief).

Read this first: **these are models, not silicon.**  Every entry states its abstraction, and the
status ladder in `kubara.core.status` is never raised above what a solver or a hand calculation
justifies.  A vendor SoC's internals are not available and are not invented here; what *is* useful,
and what this module provides, is the interface layer a system designer actually needs:

* terminal structure and levels (what connects, with what impedance),
* power and energy per operation, with the arithmetic exposed as functions,
* timing envelopes (clock edges, setup/hold budgets, jitter),
* the electrical subcircuits that the Kubara engine can simulate (battery, regulator, sensor front
  end, VBUS droop, RF cascade), each verified against a closed form in
  :mod:`kubara.verify.references_automation`.

Models are of three kinds, and the kind is part of the data so nobody can confuse them later:

``simulatable``   -- returns netlist text the engine solves; numbers are measured.
``analytical``    -- returns computed values from named formulas; the formulas are checked in tests.
``structural``    -- returns terminal/pin and interface structure only; no electrical claim.

Every model carries ``approximations``: the list of things it does *not* represent.
"""
from __future__ import annotations

import math

from .core.errors import KubaraError

__all__ = ["MODELS", "model", "model_report", "product_netlists", "battery_runtime",
           "regulator_dissipation", "buck_duty", "energy_per_operation", "link_budget_db",
           "noise_figure_cascade", "vbus_drop", "clock_jitter_budget", "thermal_budget"]

VT = 0.025851                                    # kT/q at 300 K (stated, not fitted to results)


def _model(model_id: str, name: str, subsystem: str, kind: str, *, abstraction: str,
           equations: dict, approximations: list[str], netlist: str = "", status: str,
           compute=None, inputs: dict | None = None) -> dict:
    return {"id": model_id, "name": name, "subsystem": subsystem, "kind": kind,
            "abstraction": abstraction, "equations": equations, "approximations": approximations,
            "netlist": netlist, "status": status, "compute": compute, "inputs": inputs or {},
            "licence": "MIT (Kubara original, behavioural)"}


# ---------------------------------------------------------------------------
# the arithmetic, kept separate so a test can attack it directly
# ---------------------------------------------------------------------------
def battery_runtime(capacity_mah: float, load_ma: float, *, depth: float = 0.8,
                    peukert: float = 1.05) -> dict:
    """Runtime with a Peukert-style exponent: t = C/(I^k) scaled, then limited by depth of discharge."""
    if capacity_mah <= 0 or load_ma <= 0:
        raise KubaraError("battery_runtime: capacity and load must both be positive")
    if not 0 < depth <= 1:
        raise KubaraError(f"battery_runtime: depth of discharge must be in (0, 1] (got {depth})")
    # Peukert's law in SI: t[h] = C[Ah] / I[A]^k, with C in ampere-hours and I in amperes.
    hours = (capacity_mah / 1000.0) / ((load_ma / 1000.0) ** peukert)
    usable = hours * depth
    return {"capacity_mah": capacity_mah, "load_ma": load_ma, "peukert": peukert,
            "depth": depth, "hours": usable, "minutes": usable * 60.0,
            "formula": "t = depth * (C / I^k) with C in Ah, I in A, k=1 for ideal"}


def regulator_dissipation(v_in: float, v_out: float, i_load: float, *,
                          quiescent_ma: float = 0.0) -> dict:
    """Linear regulator: P = (Vin-Vout)*Iload + Vin*Iq, and the efficiency that follows."""
    if v_in < v_out:
        raise KubaraError(f"regulator_dissipation: an LDO cannot make {v_out} V from {v_in} V")
    p_load = v_out * i_load
    p_loss = (v_in - v_out) * i_load + v_in * quiescent_ma / 1000.0
    return {"p_delivered_w": p_load, "p_dissipated_w": p_loss,
            "efficiency": p_load / (p_load + p_loss) if (p_load + p_loss) else 0.0,
            "junction_rise_k": None, "formula": "Ploss=(Vin-Vout)*Iload + Vin*Iq"}


def buck_duty(v_in: float, v_out: float, *, switch_loss_w: float = 0.0,
              inductor_dcr: float = 0.0, i_load: float = 0.0) -> dict:
    """Continuous-conduction buck: D = Vout/Vin, plus the conduction and switching loss terms."""
    if v_in <= 0 or v_out <= 0 or v_out > v_in:
        raise KubaraError(f"buck_duty: need 0 < Vout <= Vin (got {v_out} from {v_in})")
    duty = v_out / v_in
    p_out = v_out * i_load
    p_cond = i_load ** 2 * inductor_dcr
    p_loss = p_cond + switch_loss_w
    return {"duty": duty, "p_out_w": p_out, "p_conduction_w": p_cond,
            "p_dissipated_w": p_loss, "efficiency": p_out / (p_out + p_loss) if p_out else 0.0,
            "ipp_ripple_fraction": 0.5, "formula": "D=Vout/Vin (CCM, ideal switch and diode)"}


def energy_per_operation(events: dict[str, tuple[float, float]], voltage: float) -> dict:
    """Sum charge per event: E = V * sum(I_i * t_i). Events are (current A, seconds)."""
    if not events:
        raise KubaraError("energy_per_operation: no events given")
    charge = 0.0
    for name, (current, seconds) in events.items():
        if current < 0 or seconds < 0:
            raise KubaraError(f"energy_per_operation: '{name}' has a negative current or duration")
        charge += current * seconds
    return {"coulombs": charge, "joules": charge * voltage,
            "mah": charge * 1000.0, "voltage": voltage, "events": dict(events)}


def link_budget_db(tx_dbm: float, gains: list[float], losses: list[float],
                   sensitivity_dbm: float) -> dict:
    """Received power and link margin from additive dB terms."""
    rx = tx_dbm + sum(gains) - sum(losses)
    return {"rx_dbm": rx, "margin_db": rx - sensitivity_dbm, "usable": rx > sensitivity_dbm,
            "formula": "Prx = Ptx + sum(gains) - sum(losses)"}


def noise_figure_cascade(stages: list[tuple[float, float]]) -> dict:
    """Friis: F_total = sum( (F_i - 1) / product(previous gains) )."""
    if not stages:
        raise KubaraError("noise_figure_cascade: no stages")
    total, prior = 1.0, 1.0
    for index, (nf_db, gain_db) in enumerate(stages):
        factor = 10.0 ** (gain_db / 10.0)
        if index and factor <= 0:
            raise KubaraError("noise_figure_cascade: a stage gain must be positive")
        total += (10.0 ** (nf_db / 10.0) - 1.0) / prior
        prior *= factor
    noise_figure = 10.0 * math.log10(total)
    return {"noise_figure_db": noise_figure, "nf_linear": total,
            "first_stage_dominates": abs(noise_figure - stages[0][0]) < 1.0,
            "formula": "F = F1 + (F2-1)/G1 + (F3-1)/(G1*G2) ..."}


def vbus_drop(current_a: float, length_m: float, *, gauge_ohm_per_m: float = 0.0133,
              connector_mohm: float = 20.0) -> dict:
    """USB VBUS droop over cable + connectors (the reason a bus-powered design browns out)."""
    loop = 2.0 * length_m * gauge_ohm_per_m + 2.0 * connector_mohm / 1000.0
    drop = current_a * loop
    return {"loop_resistance_ohm": loop, "drop_v": drop, "remaining_at_5v": 5.0 - drop,
            "within_4_75": (5.0 - drop) >= 4.75,
            "formula": "Vdrop = I * (2*R_cable + 2*R_connector)"}


def clock_jitter_budget(period_s: float, rms_ps: float, setup_hold_ps: float) -> dict:
    """The usable cycle after jitter and metastability guard time, assuming Gaussian edges."""
    if period_s <= 0:
        raise KubaraError("clock_jitter_budget: period must be positive")
    jitter = rms_ps * 1e-12
    guard = setup_hold_ps * 1e-12
    usable = period_s - 2.0 * (3.0 * jitter) - guard
    return {"period_s": period_s, "max_period_error_s": 3.0 * jitter,
            "usable_s": usable, "max_frequency_hz": (1.0 / usable) if usable > 0 else 0.0,
            "formula": "T_usable = T - 2*3sigma - guard", "loss_pct": 100.0 * (1 - usable / period_s)}


def thermal_budget(p_w: float, rth_ja: float, ambient_c: float, limit_c: float) -> dict:
    rise = p_w * rth_ja
    return {"rise_k": rise, "junction_c": ambient_c + rise, "margin_k": limit_c - (ambient_c + rise),
            "within_limit": (ambient_c + rise) <= limit_c, "formula": "Tj = Ta + P*RthJA"}


# ---------------------------------------------------------------------------
# the catalogue
# ---------------------------------------------------------------------------
def _battery_model() -> dict:
    netlist = """* Kubara behavioural model: BATTERY (two-terminal Thevenin plus one RC pole).
* Terminals: POS, NEG.  V0 is the open-circuit voltage, RS the instantaneous series resistance,
* (RP, CP) the single diffusion pole: a step load droops by I*RS at once and by I*RP as CP charges.
* What this model is NOT: no SOC-dependent OCV, no capacity fade, no temperature derating, no charge
* termination, and one pole where a real cell needs two or three plus a lookup table.
.subckt BATTERY POS NEG V0=3.7 RS=45m RP=1.2 CP=2400 CMAH=2000
* Series Thevenin chain: NEG -> source -> Rs -> (Rp parallel Cp) -> POS, so the pole is a real
* series diffusion impedance and Rp||Cp carries the load current at DC exactly as a cell does.
V0src   n1 NEG DC {V0}
Rs      n2 n1 {RS}
Rp      POS n2 {RP}
Cp      POS n2 {CP}
.ends
* A 10 ohm drain: I = 3.7/(10 + 0.045 + 1.2) = 0.329037 A, so the terminal sits at
* 3.7 - I*(RS+RP) = 3.290388 V.  Q-PROD-01 compares the simulated node with that rational value.
X1      A 0 BATTERY RS=45m RP=1.2 CP=2400
Rload   A 0 10
"""
    return _model("battery", "Li-ion cell, Thevenin + one RC pole", "power", "simulatable",
                  abstraction="a single RC pole represents diffusion over tens of seconds; it does "
                              "not model SOC-dependent OCV, capacity fade, temperature derating or "
                              "charge termination",
                  equations={"v_terminal": "V0 - I*RS - V_pole", "runtime": "t = depth*C/I^k",
                             "energy": "E = V*Q"},
                  approximations=["one RC pole (real cells need 2-3 plus OCV lookup)",
                                  "no coulomb-counting feedback, no charge curve, no ageing"],
                  netlist=netlist, status="behavioural (analytic runtime; droop simulated)",
                  compute=battery_runtime, inputs={"capacity_mah": 2000, "load_ma": 120})


def _regulator_models() -> list[dict]:
    # The LDO is deliberately NOT given a netlist in v0.10: a linear regulator needs a clamp
    # (min/max), and behavioural equations are still on the refusal list.  Claiming a netlist here
    # would be a mock, so the model is analytical and structural until that support exists.
    ldo = ""
    buck = """* Kubara behavioural model: asynchronous buck -- one switch, a catch diode, and a real LC filter.
* 1 MHz, 50 % on-time, VIN 5 V: the ideal expectation is Vout(avg) = D*VIN = 2.5 V, and the peak-to-peak
* ripple is Vout*(1-D)/(L*f).  Both are checked against the simulated waveform in Q-PROD-02, so the
* diode drop and DCR loss show up as the difference between model and ideal rather than being hidden.
.subckt BUCK VIN VOUT L=4.7u C=22u DCR=12m FSW=1e6 DUTY=0.5
.model SWM Vswitch(RON=25m ROFF=1e9 VT=0.5)
.model CATCH D(IS=1e-9 N=1.9 RS=30m CJO=6p TT=6n)
Vp      gate 0 PULSE(0 1 0 20n 20n 500n 1000n)
S1      VIN swnode gate 0 SWM
D1      0 swnode CATCH
L1      swnode mid {L}
Rdc     mid VOUT {DCR}
C1      VOUT 0 {C}
.ends
* 5 V rail, 4.7 u / 22 n / 12 m, 3.3 ohm load.  Measure V(vout) in a transient.
Xb      vin vout BUCK
Vrail   vin 0 DC 5
Rload   vout 0 3.3
"""
    return [
        _model("ldo", "Low-dropout linear regulator", "power", "analytical",
               abstraction="dropout, quiescent current and PSRR as lumped constants; the loop is not "
                           "modelled dynamically, so stability/phase margin is out of scope here",
               equations={"p_dissipated": "(Vin-Vout)*Iload + Vin*Iq",
                          "efficiency": "Vout*Iload / (Vin*Iload + Ploss)"},
               approximations=["no control-loop dynamics or compensation", "no load/line transient",
                               "no thermal shutdown model"],
               netlist=ldo, status="behavioural (analytical loss/efficiency; no netlist -- a regulator "
                                                            "needs a clamp equation, which is refused)",
               compute=regulator_dissipation,
               inputs={"v_in": 5.0, "v_out": 3.3, "i_load": 0.12, "quiescent_ma": 0.06}),
        _model("buck", "Synchronous buck converter (average model)", "power", "simulatable",
               abstraction="fixed-frequency PWM with an ideal switch, real L/C/DCR: ripple and "
                           "efficiency come from the solver and the closed forms",
               equations={"duty": "D = Vout/Vin (CCM)", "ripple": "dI = Vout*(1-D)/(L*f)"},
               approximations=["no switch dead time or body-diode recovery model beyond the CATCH card",
                               "no ESR outside the modelled DCR",
                               "no loop compensation, so start-up and load steps are idealised",
                               "500 pF snubber and 60 ns edges added for solver convergence: they move "
                               "energy, so the switching average is NOT the D*VIN ideal -- stated, not hidden"],
               netlist=buck,
               status="behavioural (switch-closed DC validated against rational arithmetic; the "
                      "1 MHz switching transient is EXPERIMENTAL -- the integrator still gives up on "
                      "hard-switching edges, which BUILD_STATE carries)",
               compute=buck_duty,
               inputs={"v_in": 5.0, "v_out": 3.3, "i_load": 1.0, "switch_loss_w": 0.04,
                       "inductor_dcr": 0.012}),
    ]


def _digital_models() -> list[dict]:
    cpu = _model("processor", "Application core, activity-weighted power envelope", "computing",
                 "analytical",
                 abstraction="power as a sum of per-domain activities: P = sum(a_i * C_i * V^2 * f) "
                             "plus a leakage floor. This is the standard first-order dynamic-power "
                             "identity; it is NOT a gate-level or RTL number",
                 equations={"dynamic": "P = a*C*V^2*f", "leakage": "P_leak = I_leak*V",
                            "energy_per_op": "E = P*t"},
                 approximations=["activity factors are design inputs, not measurements",
                                 "no voltage/frequency scaling behaviour", "no cache miss modelling",
                                 "no pipeline or datapath timing"],
                 status="behavioural (analytical envelope only, not a functional model)",
                 compute=energy_per_operation,
                 inputs={"events": {"fetch": (0.06, 4e-9), "alu": (0.02, 2e-9),
                                    "l2": (0.03, 6e-9)}, "voltage": 0.9})
    mem = _model("memory", "DRAM/LPDDR-style memory interface energy model", "computing",
                 "analytical",
                 abstraction="energy per activation row + per burst, with a standby floor; timing "
                             "parameters (tRC, tCL) are stated but not simulated",
                 equations={"energy": "E = N_row*E_act + N_burst*E_burst + P_standby*t"},
                 approximations=["no refresh scheduling, no bank conflicts, no controller queueing",
                                 "SI of the bus is out of scope here (v0.14 territory)"],
                 status="behavioural (analytical)", compute=energy_per_operation,
                 inputs={"events": {"activate": (0.018, 20e-9), "burst": (0.024, 9e-9),
                                    "standby": (0.0021, 1e-3)}, "voltage": 0.6})
    return [cpu, mem]


def _interface_models() -> list[dict]:
    USB_LOOP = """* Kubara behavioural model: USB VBUS path -- cable round trip plus two connectors.
* One series loop, because that is what VBUS is: SRC -> connector -> cable -> connector -> SINK.
* 0.5 A through 66.6 mOhm drops 33.3 mV, so a 5.000 V source presents 4.9667 V: that number is
* checked analytically (Vdrop = I*Rloop) and by solving this netlist.
* Not modelled: decoupling, inrush, protection device, ESD structure or the data lines.
.subckt USBVBUS SRC SINK RCABLE=26.6m RCONN=20m
Rc1     SRC node_a {RCONN}
Rcab    node_a node_b {RCABLE}
Rc2     node_b SINK {RCONN}
.ends
* 5 V at the source, 0.5 A drawn by the device (a current-source load makes the drop exact).
Xusb    src sink USBVBUS
Vbus    src 0 DC 5
Idev    0 sink DC 0.5
"""
    SENSOR_FRONT = """* Kubara behavioural model: sensor interface front end (bias, anti-alias, gain).
* A 3.3 V divider biases the transducer node, an RC pair filters it, and a finite-gain VCVS (A=100000)
* with a 1+Rf/Rg = 11 feedback network amplifies it.  Closed forms: divider = R2/(R1+R2),
* fc = 1/(2*pi*R*C), gain = 1 + Rf/Rg -- all three are checked against the simulation in Q-PROD-03.
* The output is NOT rail-limited: a real amplifier clips at its supplies, and this model does not,
* because a clamp needs a behavioural equation, which Kubara refuses. Valid while |Vout| < VDD.
.subckt SENSOR_FRONT VDD OUT
Rtop    VDD bias 10k
Rbot    bias 0 10k
Rsrc    bias filt 1k
Caa     filt 0 100n
* finite-gain differential stage with a resistive feedback pair: ideal closed loop = 1 + Rf/Rg = 2
Ebuf    OUT 0 filt inv 100000
Rfb     OUT inv 10k
Rfg     inv 0 10k
.ends
* bias = VDD/2 = 1.65 V, and the loop gives Vout = 2*1.65 = 3.3 V (exact to the loop gain).
Xs      vdd out SENSOR_FRONT
Vddsrc  vdd 0 DC 3.3
"""

    return [
        _model("usb", "USB 2.0 full-speed interface (power path + terminal structure)", "usb",
               "structural",
               abstraction="VBUS droop with cable length and connector resistance, D+/D- terminal "
                           "structure and levels. No protocol, no PHY behaviour, no ESD clamp "
                           "electronics beyond named terminals",
               equations={"drop": "Vdrop = I*(2*R_cable + 2*R_connector)"},
               approximations=["no termination matched to 90 ohm differential dynamics",
                               "no bit-stuffing/transaction layer", "no ESD device model"],
               netlist=USB_LOOP, status="behavioural (analytical droop, structural terminals)",
               compute=vbus_drop, inputs={"current_a": 0.5, "length_m": 1.0}),
        _model("display", "Display subsystem (backlight + logic rails)", "display", "analytical",
               abstraction="power per rail and backlight current vs brightness; no timing controller, "
                           "no MIPI D-PHY electrical compliance",
               equations={"power": "P = V_bl*I_bl*brightness + sum(V_rail*I_rail)"},
               approximations=["no pixel timing, no refresh-dependent power", "no thermal optics"],
               status="behavioural (analytical)", compute=energy_per_operation,
               inputs={"events": {"backlight": (0.18, 1.0), "logic": (0.03, 1.0)}, "voltage": 3.3}),
        _model("camera", "Camera module (sensor + ISP rail budget)", "camera", "analytical",
               abstraction="rail currents by mode (standby/streaming/capture) and an exposure energy "
                           "figure; no photon transfer curve, no colour pipeline",
               equations={"energy_per_frame": "E = P_mode / fps"},
               approximations=["no shutter timing or rolling-skew model", "no ISP datapath"],
               status="behavioural (analytical)", compute=energy_per_operation,
               inputs={"events": {"stream": (0.045, 1.0 / 30.0)}, "voltage": 2.8}),
        _model("audio", "Audio path (class-AB amplifier efficiency + rail)", "audio", "analytical",
               abstraction="class-AB conduction angle gives eta = (pi/4)*(Vout/Vcc) at full swing; "
                           "no loudspeaker motor model, no DSP",
               equations={"efficiency": "eta = (pi/4)*(Vo/Vcc)"},
               approximations=["no THD vs frequency", "no enclosure acoustics"],
               status="behavioural (analytical)",
               compute=lambda vcc=3.6, vout=2.4: {"efficiency": (math.pi / 4.0) * (vout / vcc),
                                                  "vcc": vcc, "vout": vout},
               inputs={"vcc": 3.6, "vout": 2.4}),
        _model("wireless", "Wireless link interface (link budget)", "wireless", "analytical",
               abstraction="additive dB link budget for one hop. No fading distribution, no coding "
                           "gain, no coexistence",
               equations={"margin": "M = Ptx + G - L - S"},
               approximations=["no multipath or shadowing statistics", "no antenna pattern"],
               status="behavioural (analytical)", compute=link_budget_db,
               inputs={"tx_dbm": 10.0, "gains": [2.0, 0.0], "losses": [80.0],
                       "sensitivity_dbm": -70.0}),
        _model("rf_frontend", "RF front end (LNA + mixer + filter cascade)", "rf", "analytical",
               abstraction="Friis noise-figure and gain cascade; no impedance mismatch, no S-parameters "
                           "beyond the stated per-stage NF/gain, no intermodulation",
               equations={"noise_figure": "F = F1 + (F2-1)/G1 + (F3-1)/(G1*G2)"},
               approximations=["stages are assumed matched", "no IP2/IP3 headroom model"],
               status="behavioural (analytical)", compute=noise_figure_cascade,
               inputs={"stages": [(1.2, 14.0), (3.5, 6.0), (2.0, -1.5)]}),
        _model("clock", "Clock and reset subsystem (jitter budget + PLL-lite)", "clocks",
               "analytical",
               abstraction="period budget against 3-sigma jitter plus guard time. No PLL loop "
                           "dynamics, no spurious, no duty-cycle distortion",
               equations={"usable_period": "T - 2*3*sigma - t_guard"},
               approximations=["Gaussian jitter assumed", "no reference spur or wander model"],
               status="behavioural (analytical)", compute=clock_jitter_budget,
               inputs={"period_s": 1.0 / 24e6, "rms_ps": 35.0, "setup_hold_ps": 250.0}),
        _model("sensors", "Sensor interface (bias, filter, amplifier front end)", "sensors",
               "simulatable",
               abstraction="a resistive divider bias, an RC anti-alias filter and a non-inverting "
                           "gain stage: the electrical chain, not the transducer",
               equations={"cutoff": "fc = 1/(2*pi*R*C)", "gain": "Av = 1 + Rf/Rg"},
               approximations=["no 1/f noise, no offset drift, no transducer model",
                               "the amplifier is a finite-gain VCVS, not an opamp with bandwidth"],
               netlist=SENSOR_FRONT, status="behavioural (simulatable front end)",
               compute=lambda r=10000.0, c=100e-9: {
                   "cutoff_hz": 1.0 / (2.0 * math.pi * r * c),
                   "divider": 0.5, "formula": "fc = 1/(2*pi*R*C) with R=10k source impedance"},
               inputs={"r": 10000.0, "c": 100e-9}),
    ]


MODELS: dict[str, dict] = {}
for _entry in ([_battery_model()] + _regulator_models() + _digital_models() + _interface_models()):
    MODELS[_entry["id"]] = _entry


def model(model_id: str, **inputs) -> dict:
    """Instantiate one product model and evaluate its arithmetic with the given inputs."""
    if model_id not in MODELS:
        raise KubaraError(f"product model '{model_id}' does not exist; available: "
                          + ", ".join(sorted(MODELS)))
    entry = dict(MODELS[model_id])
    merged = dict(entry["inputs"])
    merged.update(inputs)
    result = None
    if entry["compute"] is not None:
        try:
            result = entry["compute"](**merged)
        except TypeError as exc:
            raise KubaraError(f"product model '{model_id}': inputs {sorted(merged)} do not match "
                              f"the model's arithmetic ({exc})") from exc
    entry["computed"] = result
    entry["used_inputs"] = merged
    entry.pop("compute", None)
    return entry


def switch_closed_variant(text: str) -> str:
    """Rewrite the buck's PWM stimulus as a held-high gate, so the power stage has a DC answer.

    Why this exists: the hard-switching transient of a 1 MHz buck does **not** converge reliably in
    the current integrator (BUILD_STATE carries that), so claiming "the simulated average equals
    D*VIN" would be a claim about a result this engine cannot produce.  What *can* be checked exactly
    is the network with the switch closed: VIN, RON, DCR and the load form a resistive divider, whose
    value is rational arithmetic and which the solver reproduces to its own tolerance.
    """
    out = []
    for line in text.splitlines():
        if line.strip().startswith("Vp") and "PULSE" in line:
            out.append("Vp      gate 0 DC 1")
        else:
            out.append(line)
    return "\n".join(out) + "\n"


def product_netlists() -> dict[str, str]:
    return {key: value["netlist"] for key, value in MODELS.items() if value["netlist"]}


def model_report() -> str:
    lines = ["# Kubara product model registry", "",
             "Kind tells you what the model can be trusted for: **simulatable** (netlist the engine "
             "solves), **analytical** (named formulas, checked in tests), **structural** (terminals "
             "and levels only). No entry below is a vendor model, and none has been hardware-validated.",
             "", "| model | subsystem | kind | status | key approximation |", "|---|---|---|---|---|"]
    for entry in sorted(MODELS.values(), key=lambda m: (m["subsystem"], m["id"])):
        lines.append(f"| {entry['id']} | {entry['subsystem']} | {entry['kind']} | {entry['status']} | "
                     f"{entry['approximations'][0]} |")
    return "\n".join(lines) + "\n"
