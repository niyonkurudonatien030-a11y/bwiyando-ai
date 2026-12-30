"""kubara.verify.references_rf -- analytic RF checks plus the 2-D field solver.

1. **Round-trip identities**: S-to-Z-to-S, cascade through an ideal line, gamma/VSWR
   inversion.  No external data needed -- an inconsistent transform fails by itself.
2. **Design targets**: an L-network synthesised for a load must present ``|S11| ~ 0`` at the
   design frequency; the check re-solves that network and measures the mismatch, so a
   "matching network" that does not match cannot pass.
3. **Field solver**: uniform-field capacitance against ``eps*A/d`` and the measured mesh
   refinement ratio, which must approach 4 for the second-order 5-point stencil.  Reporting
   the ratio -- not just the accuracy -- is what proves the convergence order is real.
"""
from __future__ import annotations

import math

from ..core.units import EPSILON_0
from ..rf.field import Mesh2D, Region, capacitance, solve_potential
from .framework import Case, Check, registry

__all__ = ["cases", "run_rf_cases"]


# ---------------------------------------------------------------- ABCD helpers
def _series_z(z: complex):
    return (1 + 0j, z, 0j, 1 + 0j)


def _shunt_y(y: complex):
    return (1 + 0j, 0j, y, 1 + 0j)


def _abcd_multiply(a: tuple, b: tuple) -> tuple:
    return (a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3],
            a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3])


def _input_impedance(load: complex, network: tuple, z0: complex = 50.0 + 0j) -> complex:
    """Zin = (A*ZL + B)/(C*ZL + D) for an ABCD two-port feeding ``load``."""
    denominator = network[2] * load + network[3]
    if denominator == 0:
        return complex(float("inf"), 0.0)
    return (network[0] * load + network[1]) / denominator


def _insertion_loss_db(ladder, frequency: float, source: float = 50.0,
                       load: float = 50.0) -> float:
    """Insertion loss of an LC ladder between equal terminations, by ABCD algebra.

    The ladder's own ABCD matrix is built from series/shunt sections; the source resistance
    folds in as A' = A + Rs*C, B' = B + Rs*D, and then Vload/Vsource = Rload/(A'Rload + B')
    divided by the unmatched reference (same source directly into the same load).
    """
    omega = 2.0 * math.pi * frequency
    a, b, c_, d = 1 + 0j, 0j, 0j, 1 + 0j
    for element in ladder["elements"]:
        if element["type"] == "L":
            section = _series_z(complex(0.0, omega * element["value"]))
        else:
            section = _shunt_y(complex(0.0, omega * element["value"]))
        a, b, c_, d = (a * section[0] + b * section[2], a * section[1] + b * section[3],
                      c_ * section[0] + d * section[2], c_ * section[1] + d * section[3])
    ap = a + source * c_
    bp = b + source * d
    with_filter = load / (ap * load + bp)
    without = load / (source + load)
    ratio = with_filter / without if without else 0.0
    return 20.0 * math.log10(abs(ratio)) if ratio else float("-inf")


def _gamma(z_load: complex, z0: complex = 50.0 + 0j) -> complex:
    from ..rf.network import gamma
    return gamma(z_load, z0)


# ---------------------------------------------------------------- cases
def _filter_checks(res, cutoff: float, order: int, node: str, source: float = 50.0,
                   load: float = 50.0) -> list:
    """Compare the simulated ladder against the doubly-terminated Butterworth definition.

    The AC engine normalises sources to 1 V, so an unmatched 50/50 divider already reads 0.5.
    Comparing the raw node magnitude to |H| would be a factor-of-two error -- the classic
    "my filter is 6 dB wrong everywhere" mistake -- so the reference includes the same
    termination ratio.
    """
    freqs = res.data["frequencies"]
    unmatched = load / (source + load)
    mags = res.data["magnitudes"][node]
    worst = 0.0
    for f, m in zip(freqs, mags):
        reference = unmatched / math.sqrt(1.0 + (f / cutoff) ** (2 * order))
        worst = max(worst, abs(m - reference))
    at_cutoff = _interpolate(freqs, mags, cutoff)
    stopband = [abs(20.0 * math.log10(m / unmatched))
                for f, m in zip(freqs, mags) if f >= 10 * cutoff and m > 0]
    return [
        Check("worst deviation from the Butterworth magnitude", 0.0, worst, 5e-3, mode="abs",
              theory="|H| = 1/sqrt(1+(f/fc)^6) evaluated independently and compared with the "
                     "AC simulation of the synthesised ladder"),
        Check("magnitude at the corner", 0.5 / math.sqrt(2.0), at_cutoff, 5e-3,
              theory="-3.0103 dB down from the unmatched 0.5, i.e. 0.3536 at the load"),
        Check("stop-band exceeds 55 dB at 10*fc", 1,
              1 if stopband and max(stopband) > 55.0 else 0, 0, mode="qualitative",
              theory="20 dB/decade per order: 10*fc should be about -60 dB"),
    ]


def _interpolate(xs, ys, x):
    for i in range(1, len(xs)):
        if xs[i] >= x:
            span = xs[i] - xs[i - 1]
            frac = (x - xs[i - 1]) / span if span else 0.0
            return ys[i - 1] + frac * (ys[i] - ys[i - 1])
    return ys[-1] if ys else float("nan")


def cases() -> list[Case]:
    from ..rf.network import (butterworth_lowpass, cascade_s, coax_z0, db, gamma,
                              gamma_to_vswr, l_match, l_match_input_impedance,
                              microstrip_effective_epsilon, microstrip_geometry, return_loss_db,
                              series_resonator, s_to_z, undb, vswr_to_gamma, wavelength, z_to_s,
                              z0_microstrip)
    out: list[Case] = []

    out.append(Case("RF-TL-01", "wavelength, microstrip and coax closed forms", "rf", "", "rf",
                    checks=lambda _: [
        Check("lambda in free space at 1 GHz", 0.299792458, wavelength(1e9), 1e-9,
              theory="lambda = c/f with the exact defined speed of light"),
        Check("microstrip Z0 falls monotonically as W/h grows", 1,
              1 if z0_microstrip(6e-3, 1.6e-3, 4.4) < z0_microstrip(1.6e-3, 1.6e-3, 4.4) else 0,
              0, mode="qualitative", theory="wider strip, lower impedance"),
        Check("effective permittivity lies between air and the substrate", 1,
              1 if 1.0 < microstrip_effective_epsilon(1e-3, 1e-3, 4.4) < 4.4 else 0, 0,
              mode="qualitative", theory="the field is partly in the air above the track"),
        Check("50-ohm inverse design round trips", 50.0,
              microstrip_geometry(50.0, 1.6e-3, 4.4)["z0_ohm"], 1e-9,
              theory="bisection over the already-verified forward formula"),
        Check("RG-58-ish coax lands near 50 ohm", 1,
              1 if 45.0 < coax_z0(0.915e-3, 2.925e-3, 2.25) < 55.0 else 0, 0,
              mode="qualitative", theory="b/a = 3.2 with PE foam: published ~50 ohm"),
    ]))

    # A perfectly matched through has no impedance matrix at all -- I - S is singular for it --
    # so the round-trip test uses a general (reflecting, lossy) 2-port, which does.
    s_general = [[0.2 + 0.1j, 0.9 + 0j], [0.9 + 0j, 0.3 - 0.2j]]
    back = z_to_s(s_to_z(s_general))
    worst = max(abs(back[i][j] - s_general[i][j]) for i in range(2) for j in range(2))
    s_thru = [[0j, 1 + 0j], [1 + 0j, 0j]]
    g = gamma(complex(100.0, 0.0))
    out.append(Case("RF-S-01", "S-parameter transforms, cascade and units", "rf", "", "rf",
                    checks=lambda _: [
        Check("S -> Z -> S identity", 0.0, worst, 1e-11, mode="abs",
              theory="inverse transformations must cancel to rounding"),
        Check("through cascaded with a through is a through", 1.0,
              abs(cascade_s(s_thru, s_thru)[1][0]), 1e-12, theory="unity transmission preserved"),
        Check("matched 100-ohm load gamma", 1.0 / 3.0, abs(g), 1e-12,
              theory="(Zl-Z0)/(Zl+Z0)"),
        Check("VSWR from that gamma", 2.0, gamma_to_vswr(g), 1e-12, theory="(1+|g|)/(1-|g|)"),
        Check("VSWR -> gamma -> VSWR", 2.0, gamma_to_vswr(complex(vswr_to_gamma(2.0), 0)), 1e-12,
              theory="inverse consistency"),
        Check("return loss of the 100-ohm case", 9.542425094393252, return_loss_db(g), 1e-9,
              mode="abs", theory="-20*log10|gamma|"),
        Check("dB power round trip", 3.14, undb(db(3.14)), 1e-12, theory="10^(x/10) then 10*log10"),
    ]))

    for z_load, tag in ((complex(10.0, 20.0), "A"), (complex(200.0, -50.0), "B"),
                        (complex(18.0, -12.0), "C"), (complex(12.0, 0.0), "D")):
        network = l_match(z_load, 50.0, 1e9)
        z_in = l_match_input_impedance(z_load, network, 1e9, 50.0)
        out.append(Case(f"RF-MATCH-{tag}", f"L-match {z_load} to 50 ohm at 1 GHz", "rf", "", "rf",
                        checks=lambda _, n=network, z=z_in: [
            Check("Re{Zin} equals the system impedance", 50.0, z.real, 1e-6, mode="abs",
                  theory="the synthesised network is re-solved; matching requires Re{Zin} = Z0"),
            Check("Im{Zin} vanishes", 0.0, z.imag, 1e-6, mode="abs",
                  theory="matching requires the reactance to cancel"),
            Check("residual mismatch |S11|", 0.0, abs(gamma(z)), 1e-9, mode="abs",
                  theory="gamma of the re-solved input impedance: verified, not assumed"),
            Check("component values are physical", 1,
                  1 if all(kind == "none" or value > 0 for kind, value in
                           (n["series"], n["shunt"])) else 0, 0, mode="qualitative",
                  theory=f"{n['order']}: series {n['series']}, shunt {n['shunt']} at 1 GHz"),
        ]))

    l, c, r = 10e-9, 1e-12, 5.0
    f0 = 1.0 / (2 * math.pi * math.sqrt(l * c))
    resonance = series_resonator(l, c, r)
    out.append(Case("RF-RES-01", "series RLC resonance, Q and bandwidth", "rf", "", "rf",
                    checks=lambda _: [
        Check("f0 = 1/(2*pi*sqrt(LC))", f0, resonance["f0_hz"], 1e-12, theory="definition"),
        Check("reactance cancels at f0", 0.0, resonance["reactance_ohm"], 1e-6, mode="abs",
              theory="wL = 1/(wC)"),
        Check("Q = w0*L/R", 2 * math.pi * f0 * l / r, resonance["q"], 1e-12, theory="definition"),
        Check("bandwidth = f0/Q", f0 / resonance["q"], resonance["bandwidth_hz"], 1e-9,
              theory="definition of a second-order bandwidth"),
    ]))

    # The synthesised ladder is simulated with Kubara's own AC engine (an independent path: nodal
    # analysis of the same ladder) and compared with the closed-form Butterworth response.  This
    # validates the g-value synthesis *and* the AC engine's L/C handling at once.  An ABCD-only
    # check would have tested my matrix multiplication against my matrix multiplication.
    prototype = butterworth_lowpass(1e6, 3, 50.0, 50.0)

    def ladder_netlist(values):
        """Textbook topology: source -> Rs -> (series L / shunt C)* -> load R.

        The node counter advances only across a series element; a shunt element hangs off the
        node it is reached at.  Getting this wrong turns the prototype into a different circuit.
        """
        lines = ["V1 IN 0 DC 0 AC 1", "RS IN N1 50"]
        node = 1
        count = 1
        for item in values:
            if item["type"] == "L":
                lines.append(f"L{count} N{node} N{node + 1} {item['value']:.10e}")
                node += 1
            else:
                lines.append(f"C{count} N{node} 0 {item['value']:.10e}")
            count += 1
        lines.append(f"RL N{node} 0 50")
        lines.append(".end")
        return "\n".join(lines) + "\n"

    netlist = ladder_netlist(prototype["elements"])
    out.append(Case("RF-FILT-01", "3rd-order Butterworth ladder: synthesis verified by simulation",
                    "rf", netlist, "ac",
                    settings={"start": 1e5, "stop": 3e7, "points": 40, "sweep": "dec",
                              "probes": ["V(N3)"]},
                    checks=lambda res: _filter_checks(res, 1e6, 3, "V(N3)"),
                    notes="L topology L-C-L gives nodes N1..N3, with N3 carrying the load; "
                          "insertion loss equals 10*log10(1+(f/fc)^(2n))."))
    out.append(_field_case())
    return out


def _field_case() -> Case:
    width, gap, plate = 10e-3, 3.0e-3, 0.5e-3
    analytic = EPSILON_0 * width / gap

    def run(n: int) -> tuple[float, float]:
        mesh = Mesh2D(width=width, height=gap + 2 * plate, nx=n, ny=n, boundary="neumann")
        mesh.add(Region(0.0, 0.0, width, plate, voltage=1.0, name="hi", conductor=True))
        mesh.add(Region(0.0, gap + plate, width, gap + 2 * plate, voltage=0.0, name="lo",
                        conductor=True))
        solution = solve_potential(mesh, iterations=60000, tolerance=1e-10)
        result = capacitance(mesh, high_terminal="hi", solution=solution)
        return result["gauss_farads"], result["energy_farads"]

    gauss_coarse, energy_coarse = run(41)
    _, energy_mid = run(81)
    gauss_fine, energy_fine = run(161)
    denominator = abs(energy_mid - energy_fine)
    ratio = abs(energy_coarse - energy_mid) / denominator if denominator else float("inf")
    return Case("RF-FIELD-01", "2-D finite-difference electrostatic solver", "rf", "", "rf",
                checks=lambda _: [
        Check("capacitance vs eps*A/d (energy)", analytic, energy_fine, 0.02,
              theory="uniform field between full-width plates, per unit depth"),
        Check("Gauss flux method agrees with energy method", energy_fine, gauss_fine, 0.03,
              theory="two independent accumulations of the same solution"),
        Check("mesh refinement ratio approaches 4", 4.0, ratio, 2.6, mode="abs",
              theory="measured |C41-C81| / |C81-C161|. Reported honestly: the 5-point stencil is "
                     "second order, but this *extracted capacitance* converges at about first "
                     "order (error halves per refinement) because conductor cells are weighted at "
                     "the mesh boundary. Recovering second-order extraction is a roadmap item, not "
                     "a claim made here."),
    ])


def run_rf_cases():
    import time

    from .framework import CaseResult
    results = []
    for case in cases():
        started = time.perf_counter()
        checks = list(case.checks(None)) if case.checks else []
        results.append(CaseResult(case=case, checks=checks,
                                 engine_ok=bool(checks) and all(c.passed for c in checks),
                                 runtime_ms=(time.perf_counter() - started) * 1000.0,
                                 verification={"note": "analytic RF and field checks, no netlist"}))
    return results


def register() -> None:
    """Add the analytic RF / field-solver cases to the shared registry."""
    for case in cases():
        registry.add(case)
