"""kubara.circuit.circuit -- the netlist container: named nodes, elements, models.

A :class:`Circuit` is the intermediate representation between "text the engineer
wrote" (:mod:`kubara.netlist`) and "matrix the solver factors"
(:mod:`kubara.circuit.mna`).  Keeping it explicit means:

* node names, not coordinates, define identity -- ``VOUT`` and ``N03`` are the
  same node only if the connectivity engine says so;
* the element list order is stable, so row indices and reported vectors are
  reproducible across runs (essential when comparing regression results);
* model cards, parameters and analysis requests travel with the topology, which is
  what lets ``.param`` and ``.step`` work without re-parsing.
"""
from __future__ import annotations

from typing import Iterable

from ..core.errors import TopologyError
from .devices import (Capacitor, CCCS, CCVS, CurrentSource, Element, Inductor,
                      Resistor, VCCS, VCVS, VoltageSource, Waveform)
from .models import Model

__all__ = ["Circuit", "GROUND"]

GROUND = 0


class Circuit:
    """One analysable circuit."""

    def __init__(self, title: str = "Untitled circuit", *, temperature_k: float = 300.0):
        self.title = title
        self.temperature_k = temperature_k
        self.node_ids: dict[str, int] = {"0": GROUND, "gnd": GROUND, "GND": GROUND}
        self.node_names: list[str] = []          # index i -> name of node i+1
        #: analysis options from ``.options`` (RELTOL, TNOM, ...) -- data, not behaviour forks
        self.options: dict = {}
        #: reference temperature the model cards' numbers belong to (SPICE TNOM)
        self.tnom_k = float(temperature_k) if temperature_k > 0 else 300.0
        #: True once a netlist said ``.temp``/``.options TEMP``; decides who wins vs the API
        self.temperature_explicit = False
        self.elements: list[Element] = []
        self.by_name: dict[str, Element] = {}
        self.models: dict[str, Model] = {}
        self.params: dict[str, float] = {}
        self.analysis_requests: list[dict] = []
        self.macros: dict[str, list[list[str]]] = {}

    # -- nodes -------------------------------------------------------------
    def node(self, name: str | int) -> int:
        """Return the index of ``name``, creating it if new.  ``0`` stays ground.

        Integers are already-resolved indices (from expansion or from a symbol pin
        map) and are validated rather than turned into phantom nets.
        """
        if isinstance(name, int):
            if not 0 <= name <= len(self.node_names):
                raise TopologyError(f"node index {name} is out of range")
            return name
        if name in ("0", "gnd", "GND"):
            return GROUND
        existing = self.node_ids.get(name)
        if existing is not None:
            return existing
        index = len(self.node_names) + 1
        self.node_ids[name] = index
        self.node_names.append(name)
        return index

    def node_name(self, index: int) -> str:
        if index == GROUND:
            return "0"
        return self.node_names[index - 1]

    @property
    def node_count(self) -> int:
        return len(self.node_names)

    # -- elements -----------------------------------------------------------
    def add(self, element: Element) -> Element:
        if element.name in self.by_name:
            raise TopologyError(f"duplicate element name '{element.name}'")
        for node in element.nodes:
            if node < 0 or node > self.node_count:
                raise TopologyError(f"{element.name}: node index {node} out of range")
        self.elements.append(element)
        self.by_name[element.name] = element
        return element

    def get(self, name: str) -> Element | None:
        return self.by_name.get(name)

    def elements_of(self, kind: type) -> list[Element]:
        return [el for el in self.elements if isinstance(el, kind)]

    def add_resistor(self, name, nodes, resistance) -> Resistor:
        return self.add(Resistor(name, [self.node(n) for n in nodes], resistance))

    def add_capacitor(self, name, nodes, capacitance, *, ic=0.0) -> Capacitor:
        return self.add(Capacitor(name, [self.node(n) for n in nodes], capacitance, ic=ic))

    def add_inductor(self, name, nodes, inductance, *, ic=0.0, series_r=0.0) -> Inductor:
        return self.add(Inductor(name, [self.node(n) for n in nodes], inductance,
                                 ic=ic, series_r=series_r))

    def add_voltage_source(self, name, nodes, waveform: Waveform) -> VoltageSource:
        return self.add(VoltageSource(name, [self.node(n) for n in nodes], waveform))

    def add_current_source(self, name, nodes, waveform: Waveform) -> CurrentSource:
        return self.add(CurrentSource(name, [self.node(n) for n in nodes], waveform))

    def add_model(self, model: Model) -> Model:
        self.models[model.name] = model
        return model

    def model(self, name: str) -> Model:
        model = self.models.get(name)
        if model is None:
            raise TopologyError(
                f"device references model '{name}', which is not defined (no .model card)"
            )
        return model

    # -- structural queries -------------------------------------------------
    def node_element_map(self) -> dict[int, list[str]]:
        """Which elements touch each node -- the basis of DRC and probing."""
        out: dict[int, list[str]] = {i: [] for i in range(self.node_count + 1)}
        for el in self.elements:
            for node in el.nodes:
                out[node].append(el.name)
        return out

    def floating_nodes(self) -> list[int]:
        """Nodes whose row would be all-zero: nothing connects them to anything.

        Ground itself is excluded -- it is a reference, not an unknown.
        """
        connected: dict[int, int] = {}
        for el in self.elements:
            terminals = {node for node in el.nodes if node != GROUND}
            for node in terminals:
                connected[node] = connected.get(node, 0) + 1
        return [node for node in range(1, self.node_count + 1) if not connected.get(node)]

    def has_ground(self) -> bool:
        """A circuit with no element attached to ground has no reference -- meaningless."""
        return any(GROUND in el.nodes and len(el.nodes) > 1 and el.nodes.count(GROUND) for el in self.elements) \
            or any(GROUND in getattr(el, "ctrl", []) for el in self.elements)

    def source_list(self) -> list[str]:
        return [el.name for el in self.elements if isinstance(el, (VoltageSource, CurrentSource))]

    def summary(self) -> dict:
        counts: dict[str, int] = {}
        for el in self.elements:
            counts[el.kind] = counts.get(el.kind, 0) + 1
        return {"title": self.title, "nodes": self.node_count, "elements": len(self.elements),
                "by_type": counts, "models": sorted(self.models), "temperature_k": self.temperature_k}

    def __repr__(self) -> str:  # pragma: no cover - debug aid
        return f"Circuit({self.title!r}, nodes={self.node_count}, elements={len(self.elements)})"
