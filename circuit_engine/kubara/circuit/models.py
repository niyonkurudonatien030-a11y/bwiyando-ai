"""kubara.circuit.models -- the extensible component-model framework (charter 1D).

A "model" in Kubara is not just a line of SPICE text.  Every model card carries:

* ``kind``       -- which device family consumes it (diode / npn / pnp / nmos / ...)
* ``params``     -- validated parameters with units, defaults and sane ranges
* ``equations``  -- a human-readable statement of what is actually implemented
* ``limits``     -- absolute maximum ratings, checked after every analysis
* ``provenance`` -- where the numbers came from, and whether they are measured,
                   generic-textbook, or vendor-published
* ``license``    -- redistribution terms, recorded *before* shipping, per charter 10
* ``validated``  -- the verification level reached (charter 11)

Fabricating a vendor model is forbidden by the project charter, so the cards that
ship in ``models/`` are generic educational approximations and say so in this
metadata.  When a genuine vendor card is added later, ``provenance`` and ``license``
are the fields that make that legal and traceable.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..core.errors import ModelParameterError
from ..core.units import Q_ELECTRON, K_BOLTZMANN, T_NOMINAL_K, parse_value

__all__ = ["ParamSpec", "Model", "MODEL_SPECS", "model_from_text", "parse_model_line"]


@dataclass(frozen=True)
class ParamSpec:
    """Definition of one model parameter: name, default, unit and physical range."""

    name: str
    default: float = 0.0
    unit: str = ""
    minimum: float | None = None
    maximum: float | None = None
    positive: bool = False
    note: str = ""

    def check(self, value: float, model_name: str) -> float:
        if not math.isfinite(value):
            raise ModelParameterError(f"{model_name}: parameter {self.name} is not finite")
        if self.positive and value <= 0:
            raise ModelParameterError(f"{model_name}: {self.name}={value:g} must be > 0")
        if self.minimum is not None and value < self.minimum:
            raise ModelParameterError(
                f"{model_name}: {self.name}={value:g} is below the supported minimum {self.minimum:g}"
            )
        if self.maximum is not None and value > self.maximum:
            raise ModelParameterError(
                f"{model_name}: {self.name}={value:g} exceeds the supported maximum {self.maximum:g}"
            )
        return value


def _specs(entries: list[tuple], *, extra: tuple[str, ...] = ()) -> dict[str, ParamSpec]:
    return {e[0]: e[1] for e in entries}


# --------------------------------------------------------------------------
# parameter tables per device family
# --------------------------------------------------------------------------
DIODE_PARAMS: dict[str, ParamSpec] = {
    "IS": ParamSpec("IS", 1e-14, "A", positive=True, note="saturation current"),
    "N": ParamSpec("N", 1.0, "", positive=True, note="emission coefficient"),
    "RS": ParamSpec("RS", 0.0, "ohm", note="series resistance"),
    "TT": ParamSpec("TT", 0.0, "s", note="transit time (diffusion charge)"),
    "CJO": ParamSpec("CJO", 0.0, "F", note="zero-bias junction capacitance"),
    "VJ": ParamSpec("VJ", 0.7, "V", positive=True, note="junction potential at TNOM"),
    "M": ParamSpec("M", 0.5, "", minimum=0.0, maximum=1.0,
                   note="junction grading coefficient (0..1: the closed-form charge integral "
                        "diverges for M>1 and is linear for M=0)"),
    "FC": ParamSpec("FC", 0.5, "", minimum=1e-4, maximum=0.9999,
                    note="forward-bias depletion cap breakpoint fraction"),
    "BV": ParamSpec("BV", 0.0, "V", note="reverse breakdown voltage"),
    "IBV": ParamSpec("IBV", 1e-3, "A", note="current at BV"),
    "EG": ParamSpec("EG", 1.11, "eV", note="bandgap energy (drives IS(T) and VJ(T))"),
    "XTI": ParamSpec("XTI", 3.0, "", minimum=0.0,
                     note="saturation-current temperature exponent"),
    "TBV": ParamSpec("TBV", 0.0, "1/K", note="first-order breakdown-voltage temperature "
                                             "coefficient about TNOM; 0 holds BV fixed"),
}

BJT_PARAMS: dict[str, ParamSpec] = {
    "IS": ParamSpec("IS", 1e-16, "A", positive=True, note="transport saturation current"),
    "BF": ParamSpec("BF", 100.0, "", positive=True, note="forward ideal beta"),
    "NF": ParamSpec("NF", 1.0, "", positive=True, note="forward emission coefficient"),
    "BR": ParamSpec("BR", 1.0, "", positive=True, note="reverse ideal beta"),
    "NR": ParamSpec("NR", 1.0, "", positive=True, note="reverse emission coefficient"),
    "VAF": ParamSpec("VAF", 0.0, "V", note="forward Early voltage (0 = ignored)"),
    "VAR": ParamSpec("VAR", 0.0, "V", note="reverse Early voltage"),
    "IKF": ParamSpec("IKF", 0.0, "A", note="forward knee current (beta rolloff)"),
    "IKR": ParamSpec("IKR", 0.0, "A", note="reverse knee current"),
    "ISE": ParamSpec("ISE", 0.0, "A", note="B-E leakage saturation current"),
    "ISC": ParamSpec("ISC", 0.0, "A", note="B-C leakage saturation current"),
    "NE": ParamSpec("NE", 1.5, "", positive=True, note="B-E leakage emission coeff"),
    "NC": ParamSpec("NC", 2.0, "", positive=True, note="B-C leakage emission coeff"),
    "RB": ParamSpec("RB", 0.0, "ohm", note="base spreading resistance"),
    "RE": ParamSpec("RE", 0.0, "ohm", note="emitter series resistance"),
    "RC": ParamSpec("RC", 0.0, "ohm", note="collector series resistance"),
    "CJE": ParamSpec("CJE", 0.0, "F", note="B-E zero-bias depletion capacitance (x area)"),
    "VJE": ParamSpec("VJE", 0.75, "V", positive=True, note="B-E junction potential at TNOM"),
    "MJE": ParamSpec("MJE", 0.33, "", minimum=0.0, maximum=1.0),
    "CJC": ParamSpec("CJC", 0.0, "F", note="B-C zero-bias depletion capacitance (x area)"),
    "VJC": ParamSpec("VJC", 0.75, "V", positive=True, note="B-C junction potential at TNOM"),
    "MJC": ParamSpec("MJC", 0.33, "", minimum=0.0, maximum=1.0),
    "TF": ParamSpec("TF", 0.0, "s", note="ideal forward transit time (base charge / collector current)"),
    "TR": ParamSpec("TR", 0.0, "s", note="ideal reverse transit time"),
    "XTI": ParamSpec("XTI", 3.0, "", minimum=0.0, note="IS(T) temperature exponent"),
    "EG": ParamSpec("EG", 1.11, "eV", note="bandgap energy (IS, junction potentials, TF)"),
    "FC": ParamSpec("FC", 0.5, "", minimum=1e-4, maximum=0.9999,
                    note="depletion-cap breakpoint fraction for both junctions"),
    "AF": ParamSpec("AF", 1.0, "", minimum=0.0,
                    note="exponent of the BF/BR temperature law beta(T)=beta(TNOM)*(T/TNOM)^AF; "
                         "0 pins the gain at all temperatures"),
}

MOSFET_PARAMS: dict[str, ParamSpec] = {
    "LEVEL": ParamSpec("LEVEL", 1.0, "", note="1 = square law, 3 = Shichman-Hodges short-channel"),
    "VTO": ParamSpec("VTO", 0.0, "V", note="threshold voltage"),
    "KP": ParamSpec("KP", 2e-5, "A/V^2", note="transconductance parameter (u*Cox)"),
    "LAMBDA": ParamSpec("LAMBDA", 0.0, "1/V", note="channel-length modulation"),
    "RD": ParamSpec("RD", 0.0, "ohm"),
    "RS": ParamSpec("RS", 0.0, "ohm"),
    "RG": ParamSpec("RG", 0.0, "ohm"),
    "RB": ParamSpec("RB", 0.0, "ohm", note="bulk (body) node resistance"),
    "RO": ParamSpec("RO", 0.0, "ohm", note="output resistance in parallel"),
    "CBD": ParamSpec("CBD", 0.0, "F", note="drain-bulk junction capacitance"),
    "CBS": ParamSpec("CBS", 0.0, "F", note="source-bulk junction capacitance"),
    "CGDO": ParamSpec("CGDO", 0.0, "F/m", note="gate-drain overlap capacitance per length"),
    "CGSO": ParamSpec("CGSO", 0.0, "F/m"),
    "CGBO": ParamSpec("CGBO", 0.0, "F/m"),
    "PHI": ParamSpec("PHI", 0.6, "V", note="surface inversion potential 2*phi_f at TNOM"),
    "GAMMA": ParamSpec("GAMMA", 0.0, "V/sqrt(V)", note="body-effect coefficient"),
    "KT1": ParamSpec("KT1", 0.0, "V/K", note="explicit threshold voltage temperature coefficient. "
                                             "When the card states KT1, VTO(T)=VTO+KT1*(T-TNOM)"
                                             "+KT2*(T-TNOM)^2 replaces the derived law; when it "
                                             "is absent the engine derives VTO(T) from PHI/EG"),
    "KT2": ParamSpec("KT2", 0.0, "V/K^2", note="quadratic threshold temperature term (only with KT1)"),
    "ISUB": ParamSpec("ISUB", 1e-15, "A", minimum=0.0,
                      note="subthreshold tail prefactor per W/L at TNOM; scales with T like a "
                           "junction saturation current (leakage rises with temperature)"),
    "EG": ParamSpec("EG", 1.11, "eV", note="channel-material bandgap: drives VTO(T), PHI(T), "
                                           "GAMMA(T) and the subthreshold leakage"),
    "EPSROX": ParamSpec("EPSROX", 3.9, "", minimum=0.0,
                        note="relative permittivity of the gate dielectric, used to turn TOX into "
                             "an oxide capacitance per unit area when UO cannot supply one"),
    "DELTA": ParamSpec("DELTA", 0.0, "", note="bulk-threshold narrow-width param"),
    "UO": ParamSpec("UO", 600.0, "cm^2/V-s", note="surface mobility"),
    "THETA": ParamSpec("THETA", 0.0, "1/V", note="mobility modulation"),
    "VSAT": ParamSpec("VSAT", 0.0, "m/s", note="saturation velocity"),
    "TOX": ParamSpec("TOX", 1e-7, "m", note="gate oxide thickness"),
    "L": ParamSpec("L", 1e-4, "m", positive=True, note="channel length"),
    "W": ParamSpec("W", 1e-4, "m", positive=True, note="channel width"),
    "AD": ParamSpec("AD", 0.0, "m^2"),
    "AS": ParamSpec("AS", 0.0, "m^2"),
    "CJ": ParamSpec("CJ", 0.0, "F/m^2"),
    "MJ": ParamSpec("MJ", 0.5, "", minimum=0.0, maximum=1.0),
    "PB": ParamSpec("PB", 0.7, "V", positive=True, note="bulk junction potential at TNOM"),
    "FC": ParamSpec("FC", 0.5, "", minimum=1e-4, maximum=0.9999),
    "NSUB": ParamSpec("NSUB", 0.0, "cm^-3"),
    "TPG": ParamSpec("TPG", 1.0, "", note="gate type: +1 enhance NMOS, -1 PMOS"),
}

OPAMP_PARAMS: dict[str, ParamSpec] = {
    # defaults are LM741 typical values at +/-15 V, 25 C (TI SNOSC25)
    "AV": ParamSpec("AV", 2e5, "", positive=True, note="open-loop DC gain"),
    "GBW": ParamSpec("GBW", 1e6, "Hz", positive=True, note="gain-bandwidth product"),
    "RIN": ParamSpec("RIN", 2e6, "ohm", positive=True, note="differential input resistance"),
    "ROUT": ParamSpec("ROUT", 75.0, "ohm", positive=True, note="open-loop output resistance"),
    "VOS": ParamSpec("VOS", 1e-3, "V", note="input offset voltage"),
    "IB": ParamSpec("IB", 80e-9, "A", note="input bias current into each input"),
    "IOS": ParamSpec("IOS", 20e-9, "A", note="input offset current"),
    "CMRR": ParamSpec("CMRR", 90.0, "dB"),
    "SR": ParamSpec("SR", 0.5, "V/us", note="slew-rate limit; 0 disables the limiter"),
    "ISC": ParamSpec("ISC", 25e-3, "A", positive=True, note="output short-circuit current"),
    "HEADROOM": ParamSpec("HEADROOM", 1.0, "V", note="output stops this far inside each rail"),
    "IQ": ParamSpec("IQ", 1.7e-3, "A", note="supply current"),
}

TIMER_PARAMS: dict[str, ParamSpec] = {
    "RDIV": ParamSpec("RDIV", 5e3, "ohm", positive=True, note="one of the three divider resistors"),
    "VDROP": ParamSpec("VDROP", 1.5, "V", note="VCC minus output-high voltage"),
    "VOL": ParamSpec("VOL", 0.1, "V", note="output-low voltage"),
    "ROUT": ParamSpec("ROUT", 10.0, "ohm", positive=True),
    "IMAX": ParamSpec("IMAX", 0.2, "A", positive=True),
    "RDIS": ParamSpec("RDIS", 10.0, "ohm", positive=True, note="discharge transistor on-resistance"),
    "TD": ParamSpec("TD", 1e-7, "s", positive=True, note="latch response time"),
    "IQ": ParamSpec("IQ", 3e-3, "A", note="supply current"),
}

LOGIC_PARAMS: dict[str, ParamSpec] = {
    "FUNC": ParamSpec("FUNC", 0.0, "", note="0 NAND, 1 AND, 2 NOR, 3 OR, 4 XOR"),
    "VTH": ParamSpec("VTH", 0.5, "", positive=True, note="input threshold as a fraction of VCC"),
    "TPD": ParamSpec("TPD", 9e-9, "s", positive=True, note="propagation delay"),
    "ROUT": ParamSpec("ROUT", 50.0, "ohm", positive=True),
    "IMAX": ParamSpec("IMAX", 25e-3, "A", positive=True),
}

MOTOR_PARAMS: dict[str, ParamSpec] = {
    "R": ParamSpec("R", 6.0, "ohm", positive=True, note="armature resistance"),
    "L": ParamSpec("L", 2e-3, "H", positive=True, note="armature inductance"),
    "KE": ParamSpec("KE", 0.01, "V.s/rad", positive=True, note="back-EMF constant (= torque constant)"),
    "J": ParamSpec("J", 2e-6, "kg.m^2", positive=True, note="rotor and load inertia"),
    "B": ParamSpec("B", 1e-6, "N.m.s", note="viscous friction"),
    "TLOAD": ParamSpec("TLOAD", 0.0, "N.m", note="constant load torque"),
}

LINE_PARAMS: dict[str, ParamSpec] = {
    "Z0": ParamSpec("Z0", 50.0, "ohm", positive=True, note="characteristic impedance"),
    "TD": ParamSpec("TD", 1e-9, "s", positive=True, note="one-way delay"),
    "L": ParamSpec("L", 0.0, "H", note="lossy model inductance per length"),
    "C": ParamSpec("C", 0.0, "F", note="lossy model capacitance per length"),
    "R": ParamSpec("R", 0.0, "ohm/m", note="series resistance per length"),
    "G": ParamSpec("G", 0.0, "S/m", note="shunt conductance per length"),
}

VSWITCH_PARAMS: dict[str, ParamSpec] = {
    "RON": ParamSpec("RON", 1.0, "ohm", positive=True, note="closed resistance"),
    "ROFF": ParamSpec("ROFF", 1e9, "ohm", positive=True, note="open resistance"),
    "VT": ParamSpec("VT", 0.5, "V", note="threshold"),
    "VH": ParamSpec("VH", 0.0, "V", note="hysteresis width"),
    "VT0": ParamSpec("VT0", 0.0, "V"), "VTO": ParamSpec("VTO", 0.0, "V"),
    "IT": ParamSpec("IT", 1e-12, "A", note="current threshold (unsupported, parsed)"),
}

#: device kind -> parameter table
MODEL_SPECS: dict[str, dict[str, ParamSpec]] = {
    "diode": DIODE_PARAMS,
    "npn": BJT_PARAMS,
    "pnp": BJT_PARAMS,
    "nmos": MOSFET_PARAMS,
    "pmos": MOSFET_PARAMS,
    "opamp": OPAMP_PARAMS,
    "timer555": TIMER_PARAMS,
    "logic": LOGIC_PARAMS,
    "motor": MOTOR_PARAMS,
    "tline": LINE_PARAMS,
    "vswitch": VSWITCH_PARAMS,
}

#: SPICE writes a one-letter device kind in the element line and a short name in the
#: .model card.  Accept the standard spellings; they denote the same model family.
#: SPICE parameter spellings this engine accepts for a model kind, mapped onto the name the
#: device code actually reads.  Only spellings that describe the SAME law are listed here --
#: an alias is not a place to invent physics.
PARAM_ALIASES: dict[str, dict[str, str]] = {
    "npn": {"XTB": "AF"},
    "pnp": {"XTB": "AF"},
}

KIND_ALIASES = {
    "d": "diode", "diode": "diode", "dsn": "diode", "dsh": "diode", "dos": "diode",
    "n": "nmos", "nmos": "nmos", "nmosf": "nmos", "njf": "nmos",
    "p": "pmos", "pmos": "pmos", "pmosf": "pmos", "pjf": "pmos",
    "npn": "npn", "pnp": "pnp",
    "sw": "vswitch", "vswitch": "vswitch", "aswitch": "vswitch", "sswitch": "vswitch",
    "oline": "tline", "ltran": "tline", "tline": "tline",
}

#: device kind -> the equations actually implemented by the engine, written out so a
#: reader of the catalogue learns something true about the code rather than a slogan.
EQUATIONS: dict[str, str] = {
    "diode": "I = IS*(exp(Vd/(N*Vt)) - 1); the exponential is continued along its tangent "
             "beyond VDMAX so the Jacobian stays finite. Junction charge "
             "Qj = CJO*VJ/(1-M)*((VJ-Vd) - VJ*(1-Vd/VJ)^(1-M)) with the FC forward breakpoint; "
             "diffusion charge Qd = TT*I. Reverse breakdown for Vd < -BV is exponential, "
             "I -= IBV*(exp((-Vd-BV)/(N*Vt)) - 1), continuous in value and slope at the knee.",
    "npn": "Classical transport model with Gummel-Poon injection and M2 base charge: "
           "I1 = IS*(exp(Vbe/(NF*Vt)) - exp(Vbc/(NR*Vt))); base current = I1/BF + I2 - I3 "
           "with leakage diodes I2, I3; Early effect divides I1 by (1 - Vce/VAF) and by "
           "(1 + Vbc/VAR); IKF/IKR give the sqrt(1+4k) high-injection factor; RB, RE, RC "
           "and the two junction caps + TF/TR diffusion charges complete the model.",
    "pnp": "Identical equations to npn with all terminal currents reversed.",
    "nmos": "Level 1 Shichman-Hodges: linear region "
            "Id = KP*(W/L)*((Vgs-Vtb)*Vds - Vds^2/2)*(1+LAMBDA*Vds); saturation "
            "Id = KP*(W/L)*(Vgs-Vtb)^2/2*(1+LAMBDA*Vds), transition smoothed with soft_max; "
            "Vtb = VTO + GAMMA*(sqrt(2*PHI - Vbs) - sqrt(2*PHI)) is the body effect; "
            "THETA adds mobility modulation.  Terminal charges QG/QD/QS/QB come from the "
            "charge-conserved quasi-Fermi split Qch=-Cox*W*L*U*S_ch(psi), "
            "QS=-Cox*W*L*U*S_qs(psi), QD=Qch-QS, Qb=-Cox*W*L*GAMMA*sqrt(2PHI-Vbs)*logistic(Vgt/nVt), "
            "QG=-(Qch+Qb), plus CGSO/CGDO/CGBO overlap and CBS/CBD junction charge; "
            "QG+QD+QS+QB=0 identically.  VTO/KP/PHI/GAMMA/COX and the subthreshold leakage are "
            "temperature-scaled about TNOM.",
    "pmos": "Same as nmos with all terminal voltages negated.",
    "opamp": "Behavioural macromodel built out of primitives: Rin between inputs, "
             "A(vd) single-pole gain, Rout to output, VP/VN clipping, VOS/IB/IOS errors.",
    "tline": "Lossless Bergeron travelling-wave companion (v + z*i history sources); "
             "RLCG losses use a lumped-pi discretisation.",
}

LIMITS: dict[str, dict[str, tuple[str, str]]] = {
    "diode": {"Vr": ("BV", "reverse voltage"), "If": ("IBV", "forward current at BV")},
    "npn": {"Vce": ("VAF", "Early-limited"), "Ic": ("IKF", "beta rolloff")},
    "pnp": {"Vce": ("VAR", "Early-limited"), "Ic": ("IKR", "beta rolloff")},
    "nmos": {"Vds": ("BV", "drain breakdown")},
    "pmos": {"Vds": ("BV", "source breakdown")},
}


# --- M2 additions to the model-card contract -------------------------------------------------
# Temperature coefficients that are *derived* rather than stored are marked (derived); the engine
# never needs them on the card, but a reader of the catalogue should know which is which.
TEMPERATURE_ORIGIN = {
    "diode": {
        "IS": "IS(TNOM); IS(T) = IS*theta^(XTI/N)*exp((EG/N)*(1/Vt0-1/Vt))",
        "TT": "TT(TNOM); TT(T) = TT*theta^1.5 (D = mu*Vt ~ T^-1.5, tau ~ W^2/D)",
        "CJO": "CJO(TNOM); CJO(T) = CJO*sqrt(theta*VJ/phi(T))",
        "VJ": "phi(TNOM); phi(T) = theta*phi + 3*Vt(T)*ln(1/theta) + EG*(1-theta)",
        "BV": "BV(TNOM); BV(T) = BV*(1 + TBV*(T-TNOM)) -- TBV defaults to 0 (no assumed sign)",
        "EG": "bandgap in volts; drives IS(T), VJ(T), CJO(T)",
        "XTI": "exponent of the IS(T) power-law prefactor",
        "TBV": "first-order breakdown temperature coefficient, 1/K",
    },
    "npn": {
        "IS": "IS(TNOM) scaled like the diode, with NF",
        "ISE": "scaled with NE", "ISC": "scaled with NC",
        "BF": "BF(T) = BF*theta^AF", "BR": "BR(T) = BR*theta^AF", "AF": "beta temperature exponent",
        "CJE": "scaled with VJE, EG", "CJC": "scaled with VJC, EG",
        "TF": "TF(T) = TF*theta^1.5", "TR": "TR(T) = TR*theta^1.5",
        "VAF": "held constant -- no first-order law is claimed (see docs/M2_PHYSICS.md 7)",
        "VAR": "held constant",
    },
    "nmos": {
        "VTO": "VTO(T) derived from 2*phi_f(T) and GAMMA(T); KT1/KT1 replace it when stated",
        "KP": "KP(T) = KP*theta^-2.5 (mobility); Cox itself is geometric and does not move",
        "PHI": "phi_f(T): theta*2phi_f + 3*Vt*ln(1/theta) + EG*(1-theta), halved back",
        "GAMMA": "GAMMA(T) = GAMMA*sqrt(theta) (permittivity ~ T, Cox geometric)",
        "CBD": "scaled with PB, EG", "CBS": "scaled with PB, EG",
        "ISUB": "ISUB(T) follows the ni^2 law, so leakage rises by orders of magnitude",
        "CGSO": "held constant (oxide geometry)", "CGDO": "held constant", "CGBO": "held constant",
        "LAMBDA": "held constant", "UO": "reference mobility used to derive Cox = KP/(UO*1e-4)",
        "KT1": "optional measured dVTO/dT (V/K); presence switches from derived to stated law",
    },
}

@dataclass
class Model:
    """One device model card."""

    name: str
    kind: str
    params: dict[str, float] = field(default_factory=dict)
    provenance: str = "unset"
    license: str = "MIT"
    validated: str = "implemented"
    notes: str = ""
    temperature_k: float = T_NOMINAL_K
    #: temperature the card's numbers were measured at.  Every M2 temperature law is a
    #: *ratio about this reference*, so a card quoted at 27 degC says TNOM=27 and stays right.
    tnom_k: float = T_NOMINAL_K
    #: how the engine treated temperature: "nominal" until something moves it
    thermal_state: str = "nominal"

    def __post_init__(self) -> None:
        if self.kind not in MODEL_SPECS:
            raise ModelParameterError(f"unknown model kind '{self.kind}' for model '{self.name}'")
        table = MODEL_SPECS[self.kind]
        merged: dict[str, float] = {}
        for key, value in self.params.items():
            spec = table.get(key)
            if spec is None:
                raise ModelParameterError(
                    f"{self.name}: '{key}' is not a parameter of kind '{self.kind}' "
                    f"(known: {', '.join(sorted(table))})"
                )
            merged[key] = spec.check(float(value), self.name)
        self.params = merged
        self._defaults_cache = {k: p.default for k, p in table.items()}

    # -- parameter access with defaults ------------------------------------
    def p(self, name: str) -> float:
        if name in self.params:
            return self.params[name]
        return self._defaults_cache[name]

    def has(self, name: str) -> bool:
        return name in self.params

    @property
    def thermal_voltage(self) -> float:
        """Vt = kT/q, temperature-scoped the way the charter's 'thermal behaviour' item needs."""
        return K_BOLTZMANN * self.temperature_k / Q_ELECTRON

    def set_temperature(self, temperature_k: float) -> None:
        """Move the card to an analysis temperature (the engine calls this, not the parser).

        Devices read their physics from the card *at their own temperature*, so a card is a
        template: ``IS`` stays the TNOM value on the card and the temperature law happens inside
        the device.  What this method carries is the reference and the current operating point,
        which is what ``thermal_voltage`` and the derived constants need.
        """
        if temperature_k <= 0.0:
            raise ModelParameterError(f"{self.name}: temperature must be positive kelvin")
        self.thermal_state = "shifted" if abs(temperature_k - self.tnom_k) > 1e-9 else "nominal"
        self.temperature_k = temperature_k

    def equations(self) -> str:
        return EQUATIONS.get(self.kind, "not documented")

    def temperature_origin(self, name: str) -> str:
        """How this parameter behaves with temperature: derived law, or deliberately constant."""
        family = "npn" if self.kind in ("npn", "pnp") else ("nmos" if self.kind in ("nmos", "pmos") else self.kind)
        return TEMPERATURE_ORIGIN.get(family, {}).get(name, "")

    def spec_table(self) -> list[dict]:
        table = MODEL_SPECS[self.kind]
        return [
            {
                "name": key,
                "value": self.params.get(key, spec.default),
                "default": spec.default,
                "unit": spec.unit,
                "note": spec.note,
                "explicit": key in self.params,
                "temperature": self.temperature_origin(key),
            }
            for key, spec in table.items()
        ]

    def to_json(self) -> dict:
        return {
            "name": self.name,
            "kind": self.kind,
            "params": self.params,
            "provenance": self.provenance,
            "license": self.license,
            "validated": self.validated,
            "notes": self.notes,
            "temperature_k": self.temperature_k,
            "tnom_k": self.tnom_k,
            "thermal_state": self.thermal_state,
            "temperature_c": self.temperature_k - 273.15,
            "temperature_shift_from_tnom_k": self.temperature_k - self.tnom_k,
            "equations": self.equations(),
            "spec": self.spec_table(),
        }

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"Model({self.name}, {self.kind}, {len(self.params)} params)"


# --------------------------------------------------------------------------
# .model line handling
# --------------------------------------------------------------------------
def parse_model_line(tokens: list[str]) -> tuple[str, str, dict[str, float]]:
    """Parse ``.model NAME KIND PARAM=VALUE ...``.

    Bare parameters (``.model Q NPN IS=1e-16 BF=200``) are the only accepted form;
    positional parameters are an extension we deliberately do not implement so that
    a typo cannot silently change a device physics parameter.
    """
    if len(tokens) < 3:
        raise ModelParameterError("a .model line needs at least: .model NAME KIND")
    name, kind = tokens[1].upper(), tokens[2].lower()
    kind = KIND_ALIASES.get(kind, kind)
    if kind not in MODEL_SPECS:
        raise ModelParameterError(
            f"model '{name}': kind '{tokens[2]}' maps to '{kind}', which Kubara does not "
            f"implement (supported kinds: {', '.join(sorted(MODEL_SPECS))})"
        )
    #: SPICE spells the beta temperature exponent ``XTB`` on a BJT card while this engine
    #: published it as ``AF`` (the BSIM name for the same law, BF(T)=BF*theta^AF).  A card may
    #: use either spelling; XTB is accepted as the SPICE alias instead of being refused, which is
    #: what made the shipped models/kubara-discrete-models.lib unloadable in v0.15 (its 2N2222
    #: card carried XTB=1.5).  When a card states both, AF wins -- the explicit engine name.
    aliases = PARAM_ALIASES.get(kind, {})
    supplied = {t.split("=", 1)[0].upper() for t in tokens[3:] if "=" in t}
    params: dict[str, float] = {}
    index = 3
    while index < len(tokens):
        token = tokens[index]
        if "=" not in token:
            raise ModelParameterError(f"model '{name}': parameter '{token}' needs PARAM=VALUE form")
        key, _, raw = token.partition("=")
        key = key.upper()
        if key == "TEMP":
            index += 1
            continue
        target = aliases.get(key, key)
        if target not in MODEL_SPECS[kind]:
            hint = ""
            for kind_name, table in PARAM_ALIASES.items():
                if key in table:
                    hint = (f" -- '{key}' is the SPICE spelling of '{table[key]}', accepted on "
                            f"kind '{kind_name}' (this kind does not define it either)")
                    break
            raise ModelParameterError(
                f"model '{name}': unknown parameter '{key}' for kind '{kind}'{hint}"
            )
        if key in aliases:
            if aliases[key] in supplied:
                index += 1        # the card stated AF as well: the engine name wins, no double count
                continue
            key = aliases[key]    # XTB -> AF: same law, SPICE spelling accepted
        params[key] = parse_value(raw, name=f"{name}.{key}")
        index += 1
    return name, kind, params


def model_from_text(line: str) -> Model:
    """Build a :class:`Model` directly from a single netlist line."""
    from ..core.lex import split_tokens

    from ..core.lex import normalise_model_tokens
    tokens = normalise_model_tokens(split_tokens(line))
    name, kind, params = parse_model_line(tokens)
    return Model(name=name, kind=kind, params=params)
