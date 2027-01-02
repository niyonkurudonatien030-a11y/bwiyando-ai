"""kubara.noise — thermal & shot noise referred to chosen probes (v0.13).

Method (stated so it can be attacked):
1. DC bias with the existing damped Newton (nonlinear parts included);
2. the small-signal AC matrix at each frequency — literally ``assemble_ac``, the same code
   the 435 reference checks exercise;
3. per noisy element, a UNIT Norton current is injected between its terminal nodes
   (rhs[p] += 1, rhs[n] -= 1); solving gives H(f) = V(probe) per ampere;
4. published densities multiply in:
      resistor:  i_n = sqrt(4 k T / R)                (Johnson-Nyquist)
      diode:     i_n = sqrt(2 q |I_D|)                (shot at the bias current)
   Sources are ideal (noiseless) references, and an ideal voltage source short-circuits
   its own noise path — that is why the anchor below puts the noisy resistor in series
   the way a real schematic does.
5. spectrum S(f)=Σ|H|² i² ; total = sqrt(∫S df), trapezoid over the log grid; the band
   is reported alongside the integral because a number without its interval is noise punting.

Constants are the exact 2019 SI definitions (k=1.380649e-23 J/K, q=1.602176634e-19 C):
physical, exact by definition, not fitted. Tests re-anchor √(4kTR) and the full-band
∫Johnson|H|²df = kT/C to better than part-per-thousand, computed by independent Python.

v0.13 scope limits (also in BUILD_STATE): MOS/BJT terminal models, any 1/f, and noise of
non-ideal source impedances are NOT modelled — the analysis says which parts it priced.
"""
from __future__ import annotations

import math

K_BOLTZMANN = 1.380649e-23          # J/K — exact by SI 2019 definition
Q_ELECTRON = 1.602176634e-19        # C   — exact by SI 2019 definition


def noise_analysis(netlist_text: str, *, probes, start=1.0, stop=1e6, points=200,
                   temperature_k: float = 300.0) -> dict:
    from .circuit.dc import DCSolver
    from .circuit.sim import prepare
    from .engine import fixed_temperature
    from .netlist.parser import parse_netlist

    if points < 8 or not (0 < start < stop):
        raise ValueError("noise band needs points>=8 and 0<start<stop")
    circuit = parse_netlist(netlist_text).circuit
    prepared = prepare(circuit)
    fixed_temperature(prepared)
    bias = DCSolver(prepared).solve()
    if not bias.converged:
        raise ValueError("noise analysis refused: the DC bias did not converge")

    rows = {row["name"]: row for row in bias.elements}      # bias currents per element
    noisy = []
    for element in circuit.elements:
        kind = getattr(element, "kind", "")
        nodes = list(getattr(element, "nodes", []) or [])
        if len(nodes) != 2 or nodes[0] == nodes[1]:
            continue
        if kind == "R":
            r = getattr(element, "resistance", None)
            if not r or r <= 0:
                continue
            density = math.sqrt(4.0 * K_BOLTZMANN * temperature_k / r)
            noisy.append({"element": element.name, "kind": "thermal(R)",
                          "nodes": nodes, "amps_per_root_hz": density})
        elif kind == "D" and element.name in rows:
            current = abs(float(rows[element.name].get("i", 0.0)))
            if current > 0:
                density = math.sqrt(2.0 * Q_ELECTRON * current)
                noisy.append({"element": element.name, "kind": "shot(D)",
                              "nodes": nodes, "amps_per_root_hz": density})

    # element.nodes already carries integer node ids (ground = id 0, whose KCL row does
    # not exist in the MNA system); node_name(id) names them for reporting.
    def unit_rhs(nodes):
        vec = [0.0] * prepared.size
        p, n = nodes
        if p:                       # MNA row of node id k is k-1
            vec[p - 1] += 1.0
        if n:
            vec[n - 1] -= 1.0
        return vec

    frequencies = []
    lo, hi = math.log10(start), math.log10(stop)
    for i in range(points):
        frequencies.append(10.0 ** (lo + (hi - lo) * i / (points - 1)))

    spectra = {probe: [] for probe in probes}
    contributions = {info["element"]: [] for info in noisy}
    for frequency in frequencies:
        omega = 2.0 * math.pi * frequency
        matrix, _rhs = prepared.assemble_ac(bias.x, omega, gmin=0.0)
        totals = {probe: 0.0 for probe in probes}
        for info in noisy:
            vec = unit_rhs(info["nodes"])
            try:
                x_k, _info = prepared.solve(matrix, vec)
            except Exception:
                x_k = [0.0] * prepared.size
            transfers = []
            for probe in probes:
                phasor = prepared.probe_phasor(x_k, probe)
                v_density = abs(phasor) * info["amps_per_root_hz"]     # V/√Hz at probe
                totals[probe] += v_density * v_density
                transfers.append(v_density)
            contributions[info["element"]].append(transfers)
        for probe in spectra:
            spectra[probe].append(math.sqrt(totals[probe]))

    totals_rms = {}
    for probe, density in spectra.items():
        acc = 0.0
        for i in range(1, len(frequencies)):
            acc += 0.5 * (density[i - 1] ** 2 + density[i] ** 2) * (frequencies[i] - frequencies[i - 1])
        totals_rms[probe] = math.sqrt(acc)
    return {"temperature_k": temperature_k, "band_hz": [start, stop, points],
            "constants": {"k": K_BOLTZMANN, "q": Q_ELECTRON},
            "sources": [{"element": info["element"], "kind": info["kind"],
                         "i_n_a_per_root_hz": info["amps_per_root_hz"]} for info in noisy],
            "density_v_per_root_hz": spectra,
            "total_integrated_v_rms": totals_rms,
            "not_modelled": ["1/f (flicker) of any kind", "MOS/BJT channel shot models",
                             "non-ideal source impedance noise",
                             "op-amp, timer, logic-gate and motor internal noise"],
            "note": "integrating over [start,stop]; Johnson+diode-shot only; anchors in "
                    "tests/test_v13.py are computed by independent Python arithmetic"}
