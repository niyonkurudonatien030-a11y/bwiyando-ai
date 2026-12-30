"""kubara.circuit.expansion -- realise model series resistances as real nodes.

Why expand instead of absorbing
-------------------------------
Device models carry terminal resistances: ``RS`` on a diode, ``RB``/``RE``/``RC`` on
a BJT, ``RG``/``RD``/``RS``/``RB`` on a MOSFET.  There are two ways to put them in a
simulator:

1. absorb them into the device stamp, which makes each device's Jacobian carry extra
   algebra and multiplies the number of places a sign error can hide;
2. **insert an internal node and an ordinary resistor**, which is algebraically
   identical, reuses the one resistor stamp the engine already trusts, and makes the
   dissipation visible in the power report (you can see how many milliwatts the
   base resistance burns, which a folded-in model cannot tell you).

Kubara does (2).  The internal nodes are named ``<device>_x`` and are excluded from
user-visible net lists unless asked for, but they *do* appear in the matrix, which is
why a board with 200 transistors has a few hundred extra unknowns -- the same thing a
real SPICE does.

A resistance of zero is skipped entirely: no node, no stamp, no cost.
"""
from __future__ import annotations

from ..core.errors import TopologyError

__all__ = ["expand_series_resistances", "EXPANSION_ORDER"]

#: per device kind, the (model parameter, terminal index, "before" side) it belongs to
EXPANSION_ORDER = {
    "D": (("RS", 1),),
    "Q": (("RB", 1), ("RC", 0), ("RE", 2)),
    "M": (("RG", 1), ("RD", 0), ("RS", 2), ("RB", 3)),
}


def expand_series_resistances(circuit, element, model) -> list[str]:
    """Rewire ``element`` onto internal nodes for each non-zero series resistance.

    Returns the names of the created internal nets (used by reporting to hide them).
    """
    kind = element.kind
    created: list[str] = []
    for parameter, terminal in EXPANSION_ORDER.get(kind, ()):
        value = model.p(parameter)
        if not value or value <= 0:
            continue
        if value <= 1e-12:
            # A femto-ohm is a modelling artefact, not a resistor; stamping one would
            # add a stiff 1e12-siemens conductance for no physical gain.
            continue
        external = element.nodes[terminal]
        internal_index = circuit.node(f"{element.name}_{parameter.lower()}")
        element.nodes[terminal] = internal_index
        resistor = circuit.add_resistor(f"{element.name}.{parameter}",
                                        [external, internal_index], value)
        # M2: an electrothermal run must count this dissipation as part of the *package*, not
        # as a separate device, so the element keeps a handle on the resistances it owns.
        if hasattr(element, "aux_elements"):
            element.aux_elements.append(resistor)
        if getattr(element, "temperature_k", None):
            resistor.tnom_k = element.tnom_k
            resistor.set_temperature(element.temperature_k)
        created.append(circuit.node_name(internal_index))
    if kind == "M":
        ro = model.p("RO")
        if ro:
            from .devices import Resistor
            extra = circuit.add(Resistor(f"{element.name}.RO", [element.nodes[3], element.nodes[2]], ro))
            if hasattr(element, "aux_elements"):
                element.aux_elements.append(extra)
    if kind == "Q":
        pass
    if kind not in EXPANSION_ORDER:
        raise TopologyError(f"no series-resistance expansion defined for '{kind}'")
    return created
