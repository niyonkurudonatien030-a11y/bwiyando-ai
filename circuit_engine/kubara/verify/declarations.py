"""kubara.verify.declarations -- what is true about this code base, as data.

Charter rule 11 requires every feature to carry a status and forbids claiming more than is
built.  These declarations are read by ``GET /api/status``, rendered into
``docs/VERIFICATION.md`` and asserted by ``tests/test_verification.py``, so the claim and the
evidence cannot drift apart silently.
"""
from __future__ import annotations

from ..core.status import Level

# feature id -> (level, evidence, tolerance, caveats, module)
DECLARATIONS: dict[str, tuple[Level, str, str, list[str], str]] = {
    "math.dense_lu": (Level.NUMERICALLY_VALIDATED,
        "tests/test_math.py + verification KERNEL-01 (vs numpy, vs sparse kernel, L.U=P.A)",
        "1e-9 relative on random systems up to n=40", [], "kubara.math.dense"),
    "math.sparse_lu": (Level.NUMERICALLY_VALIDATED,
        "KERNEL-01: max|L.U - P.A| and solve error vs dense kernel and numpy on 40 matrices, real and complex",
        "1e-9", [], "kubara.math.sparse"),
    "math.fft": (Level.NUMERICALLY_VALIDATED,
        "KERNEL-01: radix-2 FFT against the O(N^2) DFT definition; ifft round trip; peak-bin location",
        "1e-10", ["power-of-two lengths only; a non-coherent record leaks, which thd() reports"], "kubara.math.fft"),
    "math.eigen": (Level.UNIT_TESTED,
        "tests/test_math.py compares QR eigenvalues with numpy for symmetric/general/defective matrices",
        "1e-7", ["real Schur form only; no eigenvectors yet"], "kubara.math.eigen"),
    "math.scalars": (Level.UNIT_TESTED,
        "tests/test_math.py: brent, quadrature, spline, statistics against known values",
        "1e-10", [], "kubara.math.scalars"),
    "netlist.parser": (Level.INTEGRATION_TESTED,
        "tests/test_netlist.py + every verification case parses through it",
        "n/a", ["subcircuits (.subckt/X), coupled inductors (K) and behavioural sources are rejected, not guessed"],
        "kubara.netlist.parser"),
    "analog.mna_assembly": (Level.NUMERICALLY_VALIDATED,
        "linear DC cases: node voltages vs Cramer/Legendre hand solutions; KCL residual; power balance",
        "1e-12 relative", [], "kubara.circuit.mna"),
    "analog.dc_newton": (Level.NUMERICALLY_VALIDATED,
        "DC-LIN.*, DC-NL.* cases; residual measured on the device equations; iteration counts recorded",
        "1e-9 relative row residual", [], "kubara.circuit.dc"),
    "analog.transient": (Level.NUMERICALLY_VALIDATED,
        "TR-LIN-01..05, TR-NL-01 (M1) + CHG-D-04/05, TR-Q-01, TR-M-01/02 (M2): exponential, RL, RLC "
        "closed forms, junction/diffusion/transit charge integrals, charge-conservation identities",
        "depends on reltol; TR cases assert 1e-3..2e-2 absolute worst error; M2 charge identities "
        "assert 1e-9..5e-3 relative",
        ["charge storage is modelled in all three semiconductor families and participates in the "
         "time-domain solve (verified by integral identities, not by waveform shape)",
         "quasi-static charge: no non-quasistatic distributed-channel model, so behaviour above "
         "~gm/(2*pi*Q) is not captured"], "kubara.circuit.transient"),
    "analog.ac_small_signal": (Level.NUMERICALLY_VALIDATED,
        "AC-LIN-01..03, AC-RF-01 (M1) + XME-M-01/02, CHG-Q-02, CHG-M-04 (M2): exact single-pole "
        "magnitude/phase, resonance, Q magnification, and AC-vs-transient agreement on a charged "
        "diode (1e-2 relative, 1.5 deg) with the gate-coupling transcapacitance measured from a sweep",
        "1e-12 relative on magnitude for passives; 2e-2 on the charged-device cross-method case",
        ["device capacitances now come from dQ/dV, the same object the transient integrates, so "
         "transistor high-frequency response and fT are modelled and cross-checked",
         "no gate leakage current, no 1/f or shot noise, no substrate network in the BJT"],
        "kubara.circuit.ac"),
    "analog.dc_sweep_and_param_sweep": (Level.UNIT_TESTED,
        "tests/test_analog.py sweeps a source and a parameter with continuation",
        "n/a", [], "kubara.circuit.sweep"),
    "devices.diode": (Level.NUMERICALLY_VALIDATED,
        "DC-NL-01/02/03 (M1) + CHG-D-01..03 (charge = Simpson integral of C, dQ/dV = C at 14 biases "
        "to 1e-7 relative) + CHG-D-04/05 (recovery) + TEMP-D-01/02 (IS(T), Vt, VJ(T), CJO(T), TBV)",
        "1e-7 relative on the charge integral; 1e-12 on IS(T)/CJO(T) ratios",
        ["breakdown is an exponential knee approximation with an optional TBV coefficient, not an "
         "avalanche generation model",
         "M2 corrected M1's depletion-charge integral, which was not the integral of the "
         "capacitance the same class stamped (dQ/dV came out negative in reversal)"],
        "kubara.circuit.semiconductors"),
    "devices.bjt": (Level.NUMERICALLY_VALIDATED,
        "DC-NL-05/06 (M1) + CHG-Q-01/02/03 (terminal charges vs an independently re-derived "
        "Gummel-Poon charge model, Jacobian vs finite differences, PNP mirroring) + TR-Q-01 "
        "(turn-on slope = I_B/(CJE+CBC), beta plateau, charge integral) + TEMP-Q-01/02",
        "5e-3 relative on total base charge (near-cancellation limited), 1e-6 on the charge "
        "Jacobian, 1e-12 on the temperature laws",
        ["base charge is stored between base-emitter and base-collector and is carried through the "
         "transient companion and the AC matrix - switching delay and fT are now physical",
         "the qB excess-charge normalisation is Kubara's (qB -> 1 at zero bias, so TF keeps the "
         "textbook definition); no Kirk effect, no base-resistance modulation, no substrate diode",
         "KCL-internal (ic+ib+ie=0) and charge-internal (qB+qE+qC=0) are both asserted"],
        "kubara.circuit.semiconductors"),
    "devices.mosfet": (Level.NUMERICALLY_VALIDATED,
        "DC-NL-07..10 (M1) + CHG-M-01..04 (terminal-charge conservation over 96 points, partition "
        "vs the 2/3 - 2/5 - 4/15 analytic limits to 1e-16, gate-charge integral identity, capacitance "
        "matrix vs finite differences) + TR-M-01/02 (switching) + TEMP-M-01/02",
        "1e-9 relative on the partition closed forms, 1e-9 conservation residual normalised, "
        "1e-9 on COX/KP/VTO temperature laws",
        ["charge-conserved quasi-Fermi (Ward/Slotman-style) partition: QG+QD+QS+QB = 0 by "
         "construction, no gate current, quasi-static only",
         "LEVEL=1 (2 accepted as 1); no velocity saturation, GIDL, DIBL, accumulation charge or "
         "quantum-centroid correction to TOX; subthreshold tail is a documented extension"],
        "kubara.circuit.semiconductors"),
    "devices.opamp_macro": (Level.DESIGNED,
        "not implemented: no stamp or model", "n/a",
        ["use E/G/R primitives to build a macromodel until this is implemented and verified"],
        "kubara.circuit.devices"),
    "devices.tline": (Level.DESIGNED,
        "analytic transmission-line maths exists in kubara.rf.network but there is no MNA element yet",
        "n/a", ["lossy distributed lines need the Bergeron companion model"], "kubara.rf.network"),
    "digital.event_kernel": (Level.UNIT_TESTED,
        "tests/test_digital.py: ring oscillator period, setup of delta-cycle limits, 4-state resolution",
        "n/a", ["no fanout/loading modelling, no timing violations yet beyond X propagation"],
        "kubara.digital.engine"),
    "digital.gates": (Level.UNIT_TESTED,
        "tests/test_digital.py compares every gate's enumeration with its Boolean definition",
        "exact", [], "kubara.digital.gates"),
    "digital.sequential": (Level.UNIT_TESTED,
        "tests/test_digital.py: TFF divide-by-2, 4-bit counter sequence/rollover, shift register, SR latch",
        "n/a", ["setup/hold violations are reported as X, not as metastability simulation"],
        "kubara.digital.sequential"),
    "hdl.verilog": (Level.NOT_IMPLEMENTED,
        "nothing", "n/a", ["not started: no lexer, no elaboration; do not describe Kubara as an HDL tool"],
        "kubara.digital"),
    "schematic.connectivity": (Level.UNIT_TESTED,
        "tests/test_connectivity.py: union-find nets, coincident-pin joining, labels, multi-pin symbols",
        "exact", ["the browser editor and the kernel share one pin table since v0.15 stage 3 "
                  "(engine.js mirrors kubara/core/symbols.py; tests/test_v15_stage3.py binds both "
                  "to the same datasheet numbers); coincident pins join a net in BOTH views, with "
                  "DRC-08 saying so"],
        "kubara.core.project"),
    "pcb.board_model": (Level.NOT_IMPLEMENTED, "nothing", "n/a",
        ["v0.5's PCB view is an SVG preview; no layer stack, DRC or Gerber generator exists"], "kubara.pcb"),
    "rf.network_analytic": (Level.UNIT_TESTED,
        "tests/test_rf.py: microstrip/coax impedance limits, S-parameter round trip, cascade identity, "
        "matching networks re-solved to |S11|~0, resonator f0/Q",
        "1e-9 relative on round trips", ["closed-form only; geometry effects limited to those formulas"],
        "kubara.rf.network"),
    "rf.field_solver_2d": (Level.UNIT_TESTED,
        "tests/test_rf.py: uniform-field capacitance vs eps*A/d, 2nd-order convergence ratio measured",
        "1e-2 relative at n>=121, ratio ~4 per refinement",
        ["2-D electrostatic only; 3-D, magnetic and full-wave are NOT implemented"], "kubara.rf.field"),
    "mixed_signal.bridge": (Level.DESIGNED, "not implemented", "n/a",
        ["analog and digital engines run separately; no synchronisation or A/D interface yet"], "kubara"),
    "thermal.fixed_and_sweep": (Level.NUMERICALLY_VALIDATED,
        "TEMP-* families: temperature is an analysis input applied to model cards and passives; "
        "sweeps re-solve at each point with continuation",
        "1e-9..1e-12 relative against closed forms", ["reported as mode 'fixed'/'sweep': dissipation "
         "is measured but has no electrical effect"], "kubara.physics.temperature"),
    "thermal.electrothermal_coupled": (Level.NUMERICALLY_VALIDATED,
        "THR-K-01 (first-order heating curve), THR-K-02 (fixed point checked from the opposite "
        "direction), THR-K-03 (runaway refused), THR-K-04 (sweep vs coupled labelling)",
        "5e-3 relative on the 1-exp(-t/Rth*Cth) curve; 1e-6 on the steady state",
        ["lumped single-pole Rth/Cth per device with block Gauss-Seidel coupling to the electrical "
         "solve - NOT a distributed or multi-pole Zth(t) board model, and no package/heat-sink geometry",
         "coupling refuses to publish when |Rth*dP/dT| >= 1 or when Tj would leave 150-600 K, "
         "reporting thermal runaway instead of a number"], "kubara.circuit.thermal"),
    "thermal.electrothermal_monolithic": (Level.NOT_IMPLEMENTED,
        "not implemented: the thermal state is not a Jacobian unknown", "n/a",
        ["a monolithic electrothermal matrix would be needed for strongly coupled snap-back "
         "analysis; the partitioned scheme is adequate for the validated range and says so"],
        "kubara.circuit.thermal"),
    "processor.isa": (Level.NOT_IMPLEMENTED, "nothing", "n/a",
        ["the CPU/ISA/assembler/emulator track has not started; see docs/ROADMAP.md milestone M6"], "kubara.cpu"),
    "phone.reference": (Level.DESIGNED,
        "subsystem partitioning document only (docs/KUBARA_PHONE.md)", "n/a",
        ["no schematics, no electrical validation - an architecture, not a design"], "docs"),
    "engine.ngspice_bridge": (Level.INTEGRATION_TESTED,
        "retained from v0.5 as /api/simulate for cross-checking only",
        "n/a", ["NOT Kubara's engine; absent in this build environment, so nothing in the verification "
         "report depends on it"], "backend.main"),
    # ---- v0.9 design flow (project base) -------------------------------------------
    # ---- v0.10 automation and product models ---------------------------------------
    "automation.studies": (Level.NUMERICALLY_VALIDATED,
        "T-AUTO-01 (analytic derivatives, structural identity S+S=0), T-AUTO-02 (rational corner "
        "extrema + seeded reproducibility), T-AUTO-03 (optimiser re-solved at its own answer)",
        "1e-12 on corner/rational values; 2e-4 relative on central-difference sensitivities (stated "
        "as truncation of the difference, not fitted)",
        ["sensitivity and corners assume monotonicity and *verify* it, adding an interior sweep when a "
         "parameter is non-monotone; Monte Carlo draws are uniform/gaussian over the tolerance band "
         "declared in the design -- there is no statistical parts database here"],
        "kubara.automation"),
    "automation.fault_detection": (Level.INTEGRATION_TESTED,
        "T-AUTO-03 injects open/short on every named component and classifies what the probes can see",
        "n/a (5 % default deviation threshold, reported)",
        ["DC-level fault model only: opens/shorts as extreme values. No intermittent faults, no "
         "parameter drift, no test-point coverage analysis"],
        "kubara.automation"),
    "automation.reliability": (Level.UNIT_TESTED,
        "tests/test_v10.py checks the arithmetic against hand evaluation of the same formula",
        "n/a",
        ["MIL-HDBK-217F STYLE part-count arithmetic with generic educational base rates: NOT a "
         "qualification, NOT vendor data, no wear-out mechanism, no mission profile integration"],
        "kubara.automation"),
    "automation.optimisation": (Level.NUMERICALLY_VALIDATED,
        "T-AUTO-03: the optimum is re-solved and must reproduce the requested output; the rational "
        "target is computed independently in the case file",
        "objective < 1e-8 (V^2); parameter within 2e-5 relative of the exact solution",
        ["Nelder-Mead on a bounded simplex with penalty walls; unconstrained global optimality is not "
         "claimed and multimodal objectives are not searched exhaustively"],
        "kubara.automation"),
    "product.models": (Level.NUMERICALLY_VALIDATED,
        "U-PROD-01: battery Thevenin droop, USB VBUS drop, sensor finite-gain stage and the buck's "
        "switch-closed DC path, each against exact rational arithmetic or a stated closed form",
        "1e-10 relative against the closed forms",
        ["every model is labelled simulatable / analytical / structural and states its approximations; "
         "these are interface and energy models, not vendor device models, and none is hardware-validated",
         "the buck's 1 MHz hard-switching transient is NOT reproduced by the integrator at tight "
         "tolerances (carried limitation), so no average-vs-D*Vin claim is made for it",
         "the LDO has no netlist: a regulator needs clamp equations, which the engine refuses"],
        "kubara.product"),

    "project.format_v4": (Level.NUMERICALLY_VALIDATED,
        "tests/test_v09.py migration + round-trip cases; S-EXP-01 export/load equality",
        "byte-identical after export -> load -> export",
        ["v1/v2/v3 documents migrate; v3 label-merging across pages becomes cell-scoped, and the "
         "migration records the affected names instead of choosing a reading for the user"],
        "kubara.core.project"),
    "project.hierarchy_capture": (Level.NUMERICALLY_VALIDATED,
        "Q-PROJ-01..03 (exact rational algebra, rational divider cascades, bisection on the diode "
        "equation), tests/test_v09.py compile cases",
        "1e-12 relative on DC node voltages against hand arithmetic",
        ["ports bind to nets by label or by drawing; a port part object is not needed, and no "
         "electrical meaning is attached to page geometry",
         "behavioural sources are usable inside cells, but B-element equations remain refused"],
        "kubara.project.schematic"),
    "project.partition": (Level.NUMERICALLY_VALIDATED,
        "Q-PROJ-04: DC/AC/tran equivalence by matched numeric path after extracting a subcell",
        "8 * epsilon * scale, derived from reassociation only; measured 1.33e-15 V on the fixture",
        ["element names inside the new cell change (that is what hierarchy means), so the comparison "
         "matches by name and reports the renamed set instead of ignoring it"],
        "kubara.project.partition"),
    "project.erc": (Level.INTEGRATION_TESTED,
        "R-ERC-01: every rule has a fixture that breaks exactly that rule, measured as a delta "
        "against a clean design; R-ERC-02 refuses malformed trees at compile time",
        "n/a (symbolic verdicts)",
        ["driver/conflict analysis is structural (pin roles and element kinds), not a solve; a net "
         "reachable through a passive is treated as driven by design, which is right for analog "
         "coupling and coarser than a full fault-injection engine"],
        "kubara.project.erc"),
    "project.drc": (Level.INTEGRATION_TESTED,
        "tests/test_v09.py DRC cases + R-ERC-01 fixtures", "n/a",
        ["geometry rules use symbol bounding boxes; no copper/annular-ring rules yet (that is the "
         "PCB stage, v0.12)"], "kubara.project.drc"),
    "project.exports": (Level.INTEGRATED_TESTED if False else Level.INTEGRATION_TESTED,
        "S-EXP-01: JSON round-trip, BOM/net CSV counts against the compiled design, SVG parsed with "
        "xml.etree, PDF cross-reference table re-derived from the bytes",
        "exact for structure; CSV counts matched to the netlist",
        ["PDF is vector text/lines written by kubara.project.exporters (no dependency, no raster), "
         "single font set, no layer or OCR support",
         "no DXF/Fritzing/KiCad import yet -- v0.9 exports Kubara's own format plus CSV/SVG/PDF/netlist"],
        "kubara.project.exporters"),
    "project.library_policy": (Level.UNIT_TESTED,
        "tests/test_v09.py refuse paths outside models/ and unknown files; duplicate/unsupported "
        "cards raise", "n/a",
        ["only the two files listed in BUNDLED_FILES may be read; .include/.lib in a netlist remain "
         "refused (v0.8 policy)"], "kubara.project.library"),
    "ui.project_manager": (Level.INTEGRATION_TESTED,
        "project-lab.html + tests/test_v09.py endpoint contract tests (in-process ASGI)",
        "n/a", ["the screen reads the same API the CLI uses; it is not a canvas editor -- schematic "
                "drawing/editing UI remains the v0.5 editor, and hierarchy is managed here"],
        "project-lab.js"),

    "ui.schematic_editor": (Level.INTEGRATION_TESTED,
        "v0.5 editor; tests/test_v15_stage3.py checks pins, rotation, hit-testing, net and netlist",
        "n/a", ["the canvas now draws real pin counts (transistor 3, MOSFET 4, op-amp 5, 74HC00 14, "
                "LM741 8) from the shared pin model; ICs without a simulation model are marked "
                "visual-only and refuse to simulate rather than being reduced to two terminals"],
        "app.js"),
}


def register_status(registry) -> None:
    for feature, (level, evidence, tolerance, caveats, module) in DECLARATIONS.items():
        registry.declare(feature, level, evidence=evidence, tolerance=tolerance,
                         caveats=caveats, owner_module=module)
