"""kubara.physics -- derived semiconductor and thermal physics, free of solver state.

These modules hold the *equations*, not the matrices: how a parameter moves with
temperature, what charge a junction stores, how a lumped thermal path integrates.  Keeping
them separate from ``kubara.circuit`` means the same derivation serves the diode, the BJT,
the MOSFET and the verification references from one source of truth, and it keeps the
dependency direction one-way (physics -> math/core, never back into the MNA layer).

Every relation here carries its derivation in its docstring, with its units and its
assumptions, and each is checked by an independent reference in ``kubara.verify``.
"""
from __future__ import annotations

from .junction import charge_pair, depletion_capacitance, depletion_charge
from .moscharge import intrinsic_charges, overlap_charge, soft_overdrive, split_functions
from .temperature import (EG_SILICON_V, MOBILITY_EXPONENT, beta_scale, describe,
                          junction_capacitance, junction_potential, kp_scale,
                          mobility_scale, passive_coefficient, permittivity_scale, ratio,
                          saturation_current, surface_potential, threshold_voltage,
                          transit_time, vthermal)
from .thermal import ThermalMode, ThermalPath, runaway_gain

__all__ = [
    "depletion_charge", "depletion_capacitance", "charge_pair",
    "intrinsic_charges", "split_functions", "soft_overdrive", "overlap_charge",
    "ratio", "vthermal", "saturation_current", "junction_potential", "surface_potential",
    "junction_capacitance", "permittivity_scale", "mobility_scale", "kp_scale",
    "transit_time", "beta_scale", "threshold_voltage", "passive_coefficient", "describe",
    "EG_SILICON_V", "MOBILITY_EXPONENT",
    "ThermalPath", "ThermalMode", "runaway_gain",
]
