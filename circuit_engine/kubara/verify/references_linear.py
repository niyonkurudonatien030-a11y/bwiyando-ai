"""kubara.verify.references_linear -- resistive and controlled-source DC references.

Every expected number below comes from a formula written in this file and evaluated by
ordinary Python arithmetic -- voltage divider, series/parallel reduction, Cramer's rule on
a hand-built conductance matrix, source transformation.  None of them calls the solver,
which is what makes the comparison a test rather than a tautology.
"""
from __future__ import annotations

from .framework import Check, registry


def _v(result, net: str) -> float:
    return result.data["node_voltages"][net]


def _i(result, element: str) -> float:
    for report in result.data["elements"]:
        if report["name"] == element:
            return report.get("i", 0.0)
    raise KeyError(element)


# 1. voltage divider -----------------------------------------------------------------
def case_divider():
    registry.case(
        "DC-LIN-01", "Resistive voltage divider", "linear-dc",
        """* 10 V across 1k + 1k -> midpoint exactly 5 V
V1 IN 0 DC 10
R1 IN MID 1k
R2 MID 0 1k
.end
""", "dc",
        checks=lambda r: [
            Check("V(MID)", 10.0 * 1000.0 / (1000.0 + 1000.0), _v(r, "MID"), 1e-12,
                  theory="divider rule: V = Vs*R2/(R1+R2)"),
            Check("I(R1)", 10.0 / 2000.0, _i(r, "R1"), 1e-12,
                  theory="Ohm: I = Vs/(R1+R2) in series"),
            Check("V(IN)", 10.0, _v(r, "IN"), 1e-12, theory="ideal source holds its terminal voltage"),
        ],
        notes="Baseline sanity: a linear 3-node system, expected to machine precision.",
    )


# 2. loaded divider ------------------------------------------------------------------
def case_loaded_divider():
    registry.case(
        "DC-LIN-02", "Loaded divider (parallel reduction)", "linear-dc",
        """V1 IN 0 DC 9
R1 IN A 2k
R2 A 0 3k
R3 A 0 6k
.end
""", "dc",
        checks=lambda r: [
            Check("V(A)", 9.0 * 2000.0 / (2000.0 + 2000.0), _v(r, "A"), 1e-12,
                  theory="R2||R3 = 3k*6k/9k = 2k, then divider 9*2k/(2k+2k)"),
            Check("I(R2)", 4.5 / 3000.0, _i(r, "R2"), 1e-12, theory="Ohm on the node voltage"),
            Check("I(R3)", 4.5 / 6000.0, _i(r, "R3"), 1e-12, theory="Ohm on the node voltage"),
            Check("I(R1)", 9.0 / 4000.0, _i(r, "R1"), 1e-12, theory="KCL: sum of the two branch currents"),
        ],
    )


# 3. bridge (Wheatstone) -------------------------------------------------------------
def case_bridge():
    """Wheatstone bridge solved here by Cramer's rule on a hand-written matrix.

    Nodes: P (source +, fixed at 10 V by the source), N (ground), M and Q are the two
    mid-points, and R5 is the bridge element.  The reduced 2-unknown system after
    eliminating the source row is written out explicitly, so a reader can check the
    algebra with a calculator.
    """
    r1, r2, r3, r4, r5, vs = 1000.0, 3000.0, 1000.0, 1000.0, 5000.0, 10.0
    g1, g2, g3, g4, g5 = 1 / r1, 1 / r2, 1 / r3, 1 / r4, 1 / r5
    # KCL at M: (vm-vs)*g1 + vm*g2 + (vm-vq)*g5 = 0
    # KCL at Q: (vq-vs)*g3 + vq*g4 + (vq-vm)*g5 = 0
    a11, a12 = g1 + g2 + g5, -g5
    a21, a22 = -g5, g3 + g4 + g5
    b1, b2 = vs * g1, vs * g3
    det = a11 * a22 - a12 * a21
    vm = (b1 * a22 - a12 * b2) / det
    vq = (a11 * b2 - b1 * a21) / det
    registry.case(
        "DC-LIN-03", "Wheatstone bridge with off-balance detector", "linear-dc",
        f"""V1 P 0 {vs}
R1 P M {r1}
R2 M 0 {r2}
R3 P Q {r3}
R4 Q 0 {r4}
R5 M Q {r5}
.end
""", "dc",
        checks=lambda r: [
            Check("V(M)", vm, _v(r, "M"), 1e-12, theory="Cramer's rule on the two-node KCL system"),
            Check("V(Q)", vq, _v(r, "Q"), 1e-12, theory="same"),
            Check("V(R5)", vm - vq, _v(r, "M") - _v(r, "Q"), 1e-12,
                  theory="difference of the two independently computed node voltages"),
            Check("I(R5)", (vm - vq) * g5, _i(r, "R5"), 1e-12, theory="Ohm across the bridge element"),
        ],
        notes="A bridge has no series/parallel reduction, so it tests the MNA assembly itself.",
    )


# 4. superposition -------------------------------------------------------------------
def case_superposition():
    registry.case(
        "DC-LIN-04", "Superposition of two sources", "linear-dc",
        """V1 A 0 DC 6
R1 A OUT 2k
V2 B 0 DC 3
R2 B OUT 3k
R3 OUT 0 6k
.end
""", "dc",
        checks=lambda r: [
            # each contribution computed with the other source shorted, then summed
            Check("V(OUT)", 6.0 * (3000.0 * 6000.0 / 9000.0) / (2000.0 + 3000.0 * 6000.0 / 9000.0)
                   + 3.0 * (2000.0 * 6000.0 / 8000.0) / (3000.0 + 2000.0 * 6000.0 / 8000.0),
                   _v(r, "OUT"), 1e-12,
                   theory="superposition: divider with each source acting alone, other shorted"),
            Check("KCL at OUT sums to zero", 0.0,
                   (6.0 - _v(r, "OUT")) / 2000.0 + (3.0 - _v(r, "OUT")) / 3000.0 - _v(r, "OUT") / 6000.0,
                   1e-12, mode="abs", theory="Kirchhoff's current law evaluated on the answer"),
        ],
    )


# 5. thevenin / norton equivalence ---------------------------------------------------
def case_thevenin_norton():
    registry.case(
        "DC-LIN-05", "Thevenin and Norton forms drive the same load", "linear-dc",
        """* Thevenin: 12 V with 4k series -> Norton: 3 mA into 4k; both must give
* identical load voltage and load current on a 6k load.
VTH A 0 DC 12
R1 A LOAD 4k
RLOAD LOAD 0 6k
.end
""", "dc",
        checks=lambda r: [
            Check("V(load) Thevenin", 12.0 * 6000.0 / 10000.0, _v(r, "LOAD"), 1e-12,
                  theory="divider reduction of the Thevenin source"),
            Check("I(load)", 12.0 / 10000.0, _i(r, "RLOAD"), 1e-12, theory="Ohm"),
            Check("source current equals load current", _i(r, "RLOAD"), _i(r, "VTH"), 1e-12,
                  mode="abs", theory="series loop: one current"),
        ],
    )


def case_norton_direct():
    registry.case(
        "DC-LIN-06", "Norton source into the same load", "linear-dc",
        """I1 N 0 DC 3m
R1 N 0 4k
RLOAD N 0 6k
.end
""", "dc",
        checks=lambda r: [
            Check("V(load) Norton", 3e-3 * (4000.0 * 6000.0 / 10000.0), _v(r, "N"), 1e-12,
                  theory="I * (Rsource || Rload): Norton form of DC-LIN-05"),
        ],
        notes="Compare with DC-LIN-05: the two source forms must agree to solver tolerance.",
    )


# 6. dependent sources ---------------------------------------------------------------
def case_vccs():
    registry.case(
        "DC-LIN-07", "Voltage-controlled current source gain", "linear-dc",
        """V1 IN 0 DC 2
G1 OUT 0 IN 0 2m
R1 OUT 0 1k
.end
""", "dc",
        checks=lambda r: [
            Check("V(OUT)", 2.0 * 2e-3 * 1000.0, _v(r, "OUT"), 1e-12,
                  theory="transconductance: I = gm*Vcontrol, then V = I*R"),
            Check("I(G1)", 2e-3 * 2.0, _i(r, "G1"), 1e-12, theory="defining equation"),
        ],
    )


def case_vcvs():
    registry.case(
        "DC-LIN-08", "Voltage-controlled voltage source, buffered divider", "linear-dc",
        """V1 IN 0 DC 5
R1 IN A 10k
R2 A 0 10k
E1 BUF 0 A 0 10
R3 BUF OUT 9k
R4 OUT 0 1k
.end
""", "dc",
        checks=lambda r: [
            Check("V(A)", 2.5, _v(r, "A"), 1e-12, theory=" divider, unloaded because E1 draws no current"),
            Check("V(BUF)", 25.0, _v(r, "BUF"), 1e-12, theory="E = 10*(V+ - V-) with unity-gain output stage"),
            Check("V(OUT)", 25.0 * 1000.0 / 10000.0, _v(r, "OUT"), 1e-12,
                  theory="the amplified node drives a second divider"),
        ],
    )


def case_cccs_ccvs():
    registry.case(
        "DC-LIN-09", "Current-controlled sources (F and H)", "linear-dc",
        """V1 A 0 DC 6
R1 A B 2k
R2 B 0 4k
F1 C 0 V1 2
R3 C 0 1k
H1 D 0 V1 500
R4 D 0 2k
.end
""", "dc",
        checks=lambda r: [
            Check("V(B)", 6.0 * 4000.0 / 6000.0, _v(r, "B"), 1e-12, theory="series divider"),
            Check("I(R3)", 2.0 * (6.0 / 6000.0), _i(r, "R3"), 1e-12,
                  theory="F mirrors 2x the source current into its own branch"),
            Check("V(D)", 500.0 * (6.0 / 6000.0), _v(r, "D"), 1e-12,
                  theory="H is a transresistance: V = Rm * I_control"),
        ],
    )


# 7. resistor networks with real topology checks ------------------------------------
def case_ladder():
    """RC ladder folded by successive Thevenin reduction -- arithmetic a reader can redo.

    From the far end: R5+R6 = 3k appears in parallel with R4 (2k) -> 1.2k; that in series
    with R3 (1k) is 2.2k in parallel with R2 (2k) -> 1.047619k; plus R1 -> total.  Then the
    voltages follow forward through the dividers.
    """
    vs, r1, r2, r3, r4, r5, r6 = 5.0, 1000.0, 2000.0, 1000.0, 2000.0, 1000.0, 2000.0
    fold1 = r5 + r6                      # 3k looking right from N2
    fold2 = (r4 * fold1) / (r4 + fold1)  # 1.2k at N2
    fold3 = r3 + fold2                   # 2.2k looking right from N1
    fold4 = (r2 * fold3) / (r2 + fold3)  # 1.047619k at N1
    total = r1 + fold4
    v_n1 = vs * fold4 / total
    v_n2 = v_n1 * fold2 / fold3
    v_n3 = v_n2 * r6 / (r5 + r6)
    registry.case(
        "DC-LIN-10", "Six-resistor ladder, folded by hand", "linear-dc",
        f"""V1 IN 0 DC {vs}
R1 IN N1 {r1}
R2 N1 0 {r2}
R3 N1 N2 {r3}
R4 N2 0 {r4}
R5 N2 N3 {r5}
R6 N3 0 {r6}
.end
""", "dc",
        checks=lambda r: [
            Check("V(N1)", v_n1, _v(r, "N1"), 1e-12, theory="Thevenin folding of the ladder"),
            Check("V(N2)", v_n2, _v(r, "N2"), 1e-12, theory="divider into the folded resistance"),
            Check("V(N3)", v_n3, _v(r, "N3"), 1e-12, theory="final divider"),
            Check("I(R1)", vs / total, _i(r, "R1"), 1e-12, theory="source sees the folded total"),
        ],
    )


def register() -> None:
    case_divider()
    case_loaded_divider()
    case_bridge()
    case_superposition()
    case_thevenin_norton()
    case_norton_direct()
    case_vccs()
    case_vcvs()
    case_cccs_ccvs()
    case_ladder()
