"""kubara.circuit.sim -- preparation, assembly, linear solving and factor reuse.

Preparation is separated from assembly because the *structure* of the MNA system is
fixed for a whole analysis while its *values* change on every Newton iteration and
every transient step:

* ``prepare()`` allocates element rows and resolves control-source references once,
  so a bad reference is a design-time error instead of a mid-solve crash;
* ``assemble_*()`` clears and re-stamps, which is what an iterative solver needs;
* ``solve()`` picks the sparse kernel, verifies the residual, and only then falls back
  to the dense kernel -- a fallback we count and report rather than hide, because a
  circuit that regularly defeats the sparse path is telling us something about its
  conditioning.

No solve in Kubara is accepted on "it ran".  Every returned vector carries a measured
residual.
"""
from __future__ import annotations

import math

from ..core.errors import LinearAlgebraError, TopologyError
from ..math.dense import DenseMatrix, lu_factor, lu_solve, matvec
from ..math.sparse import SparseLU, SparseMatrix
from .circuit import GROUND, Circuit
from .devices import CurrentSource, Inductor, VoltageSource
from .mna import MNASystem, kcl_terms

__all__ = ["PreparedCircuit", "prepare", "power_balance", "vector_norm", "dissipation_map"]


class PreparedCircuit:
    """A circuit plus its fixed row map, ready to be assembled repeatedly."""

    def __init__(self, circuit: Circuit):
        self.circuit = circuit
        self.system = MNASystem(circuit.node_count)
        self._internal_rows: dict[str, int] = {}
        for element in circuit.elements:
            element.allocate(self.system)
        for element in circuit.elements:
            element.link(self.system)
        self.size = self.system.size
        # Nodes that sit on an exponential device.  Newton needs a voltage limiter there:
        # exp(V/Vt) has no curvature bound, so an unrestricted step from a bad start overshoots
        # into the clamped region and then crawls.  SPICE engines solve this with a junction
        # limiter; this is the same idea, applied only where a junction actually touches.
        self.exponential_nodes: set[int] = set()
        for element in circuit.elements:
            name = type(element).__name__
            if name in ("Diode", "BJT"):
                self.exponential_nodes.update(index for index in element.nodes if index)
            # MOSFET nodes are deliberately NOT included: a MOSFET gate legitimately slews the full
            # rail in a few nanoseconds, so a limiter sized to a junction (20*Vt per iteration)
            # stalls Newton instead of helping it. Measured during M2 while chasing a 4-stage
            # inverter-chain failure -- including them made convergence worse, not better. The
            # MOSFET's exponential subthreshold tail and soft overdrive are bounded by their own
            # construction, and the remaining step-size stress is handled by the integrator choice
            # (backward Euler) documented in docs/NUMERICAL_METHODS.md.

        # The limiter bound, in volts: a junction's exponential branch has no curvature bound, so
        # an unrestricted Newton step from a poor start lands where the tangent continuation is
        # hundreds of amperes and the iteration bounces instead of converging.  SPICE engines
        # solve this by capping the per-iteration change on junction nodes.
        from ..core.units import thermal_voltage
        self.junction_step_limit = 20.0 * thermal_voltage(circuit.temperature_k)
        self.assemblies = 0
        self.factorizations = 0
        #: factorisations skipped because the assembled matrix was byte-identical to the last one
        self.lu_reuses = 0
        self._lu_signature = None
        self._lu_factor = None
        #: M2: electrothermal coupling, empty unless :meth:`enable_thermal` is called
        self._thermal_paths: dict = {}
        self.thermal_settings: dict = {}
        self.thermal_pending: dict = {}
        self.thermal_passes = 0
        self.thermal_max_gain = 0.0
        #: accepted-sample records for the electrothermal report and the UI's thermal plot
        self.thermal_trace: list = []
        self.power_trace: list = []
        self.clock = 0.0
        self.dense_fallbacks = 0
        self.last_info: dict = {}
        self._validate()

    # -- structural validation ---------------------------------------------
    def _validate(self) -> None:
        """Fail loudly on the circuit mistakes that have no answer.

        Run *after* row allocation so the messages can name the node the way the engineer
        named it, and before any solve, because "singular matrix" is a useless error when
        the real problem was a net with one pin on it.
        """
        circuit = self.circuit
        if not circuit.elements:
            raise TopologyError("the circuit contains no elements")
        connected = {node for element in circuit.elements for node in element.nodes}
        connected |= {node for element in circuit.elements if hasattr(element, "control_row")
                      for node in getattr(element, "ctrl", [])}
        if GROUND not in connected:
            raise TopologyError(
                "nothing is connected to ground (node 0): node voltages are only defined "
                "relative to a reference, so this circuit has no solution. Add a GND symbol.")
        single_pin = []
        for index in range(1, circuit.node_count + 1):
            touching = [el.name for el in circuit.elements
                        if index in el.nodes or index in getattr(el, "ctrl", [])]
            if len(touching) == 1 and index in getattr(circuit.by_name[touching[0]], "open_ok", ()):
                continue
            if len(touching) <= 1:
                single_pin.append(f"{circuit.node_name(index)} ({', '.join(touching) or 'nothing'})")
        if single_pin:
            raise TopologyError(
                f"{len(single_pin)} net(s) connect to only one component pin and therefore "
                f"carry no current: {'; '.join(single_pin[:6])}")
        for element in circuit.elements:
            if element.kind not in ("V", "E", "H"):
                continue
            for node in element.nodes:
                if not node:
                    continue
                neighbours = [other for other in circuit.elements
                              if node in other.nodes and other is not element
                              and other.kind in ("V", "E", "H")]
                if neighbours:
                    raise TopologyError(
                        f"ideal source '{element.name}' is tied directly to ideal source "
                        f"'{neighbours[0].name}' at net {circuit.node_name(node)}: a loop of "
                        "ideal voltage sources has no solution. Add the resistance you know is "
                        "there (wire, track, or an explicit series R).")

    # -- assembly ----------------------------------------------------------
    def _reset(self) -> None:
        self.system.clear()

    def assemble_dc(self, x: list | None = None, *, gmin: float = 0.0,
                    source_scale: float = 1.0) -> tuple[SparseMatrix, list]:
        """Assemble the operating-point (or one transient step's) system.

        With ``x`` given, nonlinear devices are stamped in Newton-companion form.  The transient
        assembly (:meth:`assemble_transient`) is deliberately a sibling of this method rather than
        a flag on it: the stamping set differs (companion models replace DC stamps), and folding
        the two together is where a nonlinear device can silently vanish from time-domain runs.
        """
        system = self.system
        self.assemblies += 1
        system.clear()
        for element in self.circuit.elements:
            if source_scale != 1.0 and isinstance(element, (VoltageSource, CurrentSource)):
                element.scale = source_scale   # source stepping for hard convergence cases
            element.stamp(system)
            if source_scale != 1.0 and isinstance(element, (VoltageSource, CurrentSource)):
                element.scale = 1.0
        if gmin:
            for node in range(1, system.node_count + 1):
                system.add(node, node, gmin)
        if x is not None:
            for element in self.circuit.elements:
                element.stamp_iterative(system, x)
        return system.matrix(), system.rhs()

    def assemble_ac(self, bias: list, omega: float, *, gmin: float = 0.0
                    ) -> tuple[SparseMatrix, list]:
        """Small-signal system at angular frequency ``omega``, linearised at ``bias``.

        Every element must contribute here.  The rule used is: a linear element contributes
        its DC stamp (its small-signal model *is* its linear model -- a resistor is a
        resistor); a dynamic element contributes its ``s = j*omega`` companion; a nonlinear
        element contributes its Jacobian at the operating point; an independent source
        contributes its AC phasor instead of its DC value.  Getting this distribution wrong
        silently produces a smooth, plausible, untrue Bode plot.
        """
        system = self.system
        self.assemblies += 1
        system.clear()
        sources = []
        for element in self.circuit.elements:
            if element.kind in ("V", "I"):
                sources.append(element)
            elif getattr(element, "nonlinear", False) or getattr(element, "dynamic", False):
                element.stamp_small_signal(system, bias, omega)
            else:
                element.stamp(system)
        # A transistor's Newton linearisation also writes its DC offset currents to the
        # right-hand side.  Only the AC value of an independent source may drive AC analysis.
        system.clear_rhs()
        for element in sources:
            element.stamp_small_signal(system, bias, omega)
        if gmin:
            for node in range(1, system.node_count + 1):
                system.add(node, node, gmin)
        return system.matrix(), system.rhs()

    def assemble_initial(self) -> tuple[SparseMatrix, list]:
        """DC-equivalent system in which every ``IC=`` element is enforced as a source.

        Capacitors become voltage sources of their initial voltage and inductors current sources
        of their initial current; everything else stamps as usual.  Solving this gives the state
        vector at t = 0+, which is what a transient must start from.  Skipping it (and starting
        from a DC solution where a capacitor is an open circuit) silently discards ``IC=``.
        """
        system = self.system
        self.assemblies += 1
        system.clear()
        for element in self.circuit.elements:
            if getattr(element, "dynamic", False):
                element.stamp_initial(system)
            else:
                element.stamp(system)
        for element in self.circuit.elements:
            if getattr(element, "nonlinear", False):
                element.stamp_iterative(system, [0.0] * system.size)
        return system.matrix(), system.rhs()

    def assemble_transient(self, x: list, h: float, method: str) -> tuple[SparseMatrix, list]:
        """Companion-model system for one integration step of size ``h``."""
        system = self.system
        self.assemblies += 1
        system.clear()
        for element in self.circuit.elements:
            element.stamp_transient(system, x, h, method)
        return system.matrix(), system.rhs()

    # -- solving -----------------------------------------------------------
    def _signature(self, matrix: SparseMatrix, drop: float):
        """Identity of the linear system, cheap enough to test on every solve.

        MNA re-stamps the whole matrix on each Newton iteration and each transient step.  For a
        network whose devices are linear -- and for a transient step that repeats a size it has
        already solved -- the stamps come out identical, so re-factorising is pure waste.  The
        signature is the exact CSR content (positions and values, not a sample), so a reuse can
        only ever happen on the same matrix, and a changed device model, a changed step size or a
        changed temperature all miss the cache by construction rather than by luck.
        """
        return (matrix.rows, matrix.cols, matrix.nnz, drop,
                tuple(matrix.col_idx), tuple(matrix.values))

    def solve(self, matrix: SparseMatrix, rhs: list, *, drop: float = 0.0,
              refine: int = 2) -> tuple[list, dict]:
        info = {"size": self.size, "nnz": matrix.nnz, "path": "sparse"}
        rhs_norm = vector_norm(rhs) or 1.0
        signature = self._signature(matrix, drop)
        factor = None
        if self._lu_signature == signature and self._lu_factor is not None:
            factor = self._lu_factor
            self.lu_reuses += 1
            info["lu"] = "reused"
        else:
            self.factorizations += 1
            info["lu"] = "fresh"
        try:
            factor = factor or SparseLU(matrix, drop=drop).factor()
            x = factor.solve(rhs)
            residual = matrix_residual(matrix, x, rhs)
            if not math.isfinite(residual) or residual > 1e-6 * rhs_norm:
                raise LinearAlgebraError(f"sparse solve residual {residual:.3e}")
            if refine:
                x = self._refine(matrix, rhs, x, factor.solve, iterations=refine)
            info["residual"] = matrix_residual(matrix, x, rhs)
            info["fill"] = factor.filled
            self._lu_signature = signature
            self._lu_factor = factor
        except (LinearAlgebraError, RecursionError, KeyError) as exc:
            self.dense_fallbacks += 1
            self._lu_signature = None
            self._lu_factor = None
            info["path"] = f"dense (sparse unusable: {exc})"
            dense = matrix.to_dense()
            factored, pivot, _ = lu_factor(dense)
            x = lu_solve(factored, pivot, rhs)
            if refine:
                for _ in range(refine):
                    res = [rhs[i] - matvec(dense, x)[i] for i in range(dense.rows)]
                    x = [x[i] + lu_solve(factored, pivot, res)[i] for i in range(dense.rows)]
            info["residual"] = matrix_residual_dense(dense, x, rhs)
        self.last_info = info
        return x, info

    def _refine(self, matrix, rhs, x, resolvable, *, iterations: int) -> list:
        for _ in range(iterations):
            ax = matrix.matvec(x)
            res = [rhs[i] - ax[i] for i in range(matrix.rows)]
            if vector_norm(res) <= 1e-16 * (vector_norm(rhs) or 1.0):
                break
            try:
                dx = resolvable(res)
            except LinearAlgebraError:
                break
            x = [x[i] + dx[i] for i in range(matrix.rows)]
        return x

    # -- measurement ------------------------------------------------------
    def true_residual(self, matrix: SparseMatrix, rhs: list, x: list) -> float:
        return matrix_residual(matrix, x, rhs)

    def kcl_residual(self, x: list) -> float:
        """Max |sum of currents into a node|, recomputed from the device equations."""
        imbalance = [0.0] * (self.system.node_count + 1)
        for element in self.circuit.elements:
            for node, current in kcl_terms(element, x):
                if node:
                    imbalance[node] += current
        return max(abs(v) for v in imbalance[1:] or [0.0])

    def node_voltages(self, x: list) -> dict[str, float]:
        return {self.circuit.node_name(i + 1): x[i] for i in range(self.system.node_count)}

    def probe(self, x: list, spec: str) -> float:
        """Evaluate ``V(net)``, ``V(a,b)`` or ``I(Vsource)`` exactly as a probe would."""
        spec = spec.strip()
        low = spec.lower()
        if low.startswith("v(") and low.endswith(")"):
            target = spec[2:-1].strip()
            if "+" in target:
                a, _, b = target.partition("+")
                return self._node_value(x, a.strip()) - self._node_value(x, b.strip())
            if "," in target:
                a, _, b = target.partition(",")
                return self._node_value(x, a.strip()) - self._node_value(x, b.strip())
            return self._node_value(x, target)
        if low.startswith("i(") and low.endswith(")"):
            target = spec[2:-1].strip()
            element = self.circuit.get(target)
            if element is None:
                raise TopologyError(f"probe I({target}): no such element")
            if element.kind in ("V", "E", "H", "L"):
                # these carry their own MNA unknown: read it directly (exact, no re-evaluation)
                return x[self.system.rows_by_name[target] - 1]
            if element.kind == "I":
                return element.time_value
            # R, C, G, F and the semiconductors report their branch current from the solution
            return element.terminal_report(x).get("i", 0.0)
        raise TopologyError(f"unrecognised probe '{spec}'")

    def _node_value(self, x: list, name: str):
        index = self.circuit.node_ids.get(name)
        if index is None:
            raise TopologyError(f"probe references unknown net '{name}'")
        return 0.0 if index == GROUND else x[index - 1]

    def rebuild_values(self) -> None:
        """Re-read element values after a parameter sweep changed them.

        Values live on the element objects, so nothing structural happens here; the
        method exists so the sweep code states its intent explicitly instead of relying
        on the assembly being value-driven by accident.
        """
        return None

    def probe_phasor(self, x: list, spec: str) -> complex:
        """AC counterpart of :meth:`probe`: the unknown vector holds phasors."""
        return complex(self.probe(x, spec))

    def zero_state(self) -> list:
        return [0.0] * self.size

    def apply_initial_conditions(self, x: list) -> list:
        """Force ``IC=`` values into the state vector before a transient starts.

        A capacitor voltage and an inductor current are the state of the network: SPICE treats
        ``IC=`` as an override of the DC operating point for exactly that reason.  Ignoring it
        silently turns ``IC=8`` into ``0`` and makes every discharge reference case wrong.
        """
        from .devices import Capacitor, Inductor
        result = list(x)
        for element in self.circuit.elements:
            if isinstance(element, Capacitor) and element.ic:
                p, n = element.nodes
                if p and not n:
                    result[p - 1] = element.ic
                elif n and not p:
                    result[n - 1] = -element.ic
                elif p and n:
                    # Neither terminal is the reference: the difference is what is defined, so
                    # shift both by half the correction and keep the mean potential.
                    mean = 0.5 * (result[p - 1] + result[n - 1])
                    result[p - 1] = mean + 0.5 * element.ic
                    result[n - 1] = mean - 0.5 * element.ic
            elif isinstance(element, Inductor) and element.ic and element.row:
                result[element.row - 1] = element.ic
        return result

    def begin_transient(self, x: list) -> None:
        for element in self.circuit.elements:
            element.begin_transient(x)
        for path in self.thermal_paths.values():
            path.commit(path.temperature_k, 0.0)

    # -- M2 electrothermal state -------------------------------------------
    @property
    def thermal_paths(self) -> dict:
        """``{element_name: ThermalPath}`` for every device that is allowed to heat up."""
        return getattr(self, "_thermal_paths", {})

    def enable_thermal(self, paths, *, tolerance_k: float = 1e-3, max_passes: int = 8,
                       damping: float = 1.0) -> None:
        """Turn on coupled (self-heating) transient analysis for these paths.

        ``tolerance_k`` is how tight the *intra-step* electrical/thermal fixed point must get;
        ``max_passes`` bounds it.  A step whose coupling iteration will not close raises rather
        than continuing with a temperature that was never a solution of both equations.
        """
        self._thermal_paths = {path.owner: path for path in paths}
        self.thermal_settings = {"tolerance_k": tolerance_k, "max_passes": max_passes,
                                 "damping": damping}
        self.thermal_pending: dict[str, float] = {}
        self.thermal_passes = 0
        self.thermal_max_gain = 0.0

    def apply_temperatures(self, temperatures: dict[str, float] | None = None) -> None:
        """Push device temperatures into the electrical models (no-op when nothing is coupled)."""
        if not self.thermal_paths:
            return
        for name, path in self.thermal_paths.items():
            element = self.circuit.get(name)
            if element is None:
                continue
            value = (temperatures or {}).get(name, path.temperature_k)
            if hasattr(element, "set_temperature"):
                element.set_temperature(value)

    def coupled_step(self, x: list, solve_once, h: float) -> tuple[list, bool, float]:
        """One thermal-coupled electrical step: iterate power -> temperature -> device models.

        ``solve_once(guess)`` runs the electrical solver; this loop wraps it with the implicit
        trapezoidal update of each first-order thermal path, so a step is accepted only when
        node voltages and junction temperatures are *mutually* consistent.  Returns
        ``(x, converged, worst_delta_kelvin)``.
        """
        settings = getattr(self, "thermal_settings", {}) or {}
        tolerance = float(settings.get("tolerance_k", 1e-3))
        passes = int(settings.get("max_passes", 8))
        damping = float(settings.get("damping", 1.0))
        temperatures = {name: path.temperature_k for name, path in self.thermal_paths.items()}
        guess = list(x)
        worst = math.inf
        converged = False
        for _pass in range(max(1, passes)):
            solution = solve_once(guess)
            guess = solution.x
            power = dissipation_map(self, guess)
            worst = 0.0
            for name, path in self.thermal_paths.items():
                new_t, _gain = path.step(power.get(name, 0.0), h)
                delta = (new_t - temperatures[name]) * damping
                temperatures[name] = temperatures[name] + delta
                worst = max(worst, abs(delta))
                self.thermal_max_gain = max(getattr(self, "thermal_max_gain", 0.0), abs(_gain))
            self.apply_temperatures(temperatures)
            # A temperature change invalidates nothing in the electrical solution except the
            # device parameters, so warm-starting from the previous iterate is both correct and
            # the reason one step costs only a couple of extra Newton iterations.
            if worst <= tolerance:
                converged = True
                break
        self.thermal_pending = temperatures
        self.thermal_passes = getattr(self, "thermal_passes", 0) + (1 if self.thermal_paths else 0)
        return guess, converged, worst

    def save_transient(self, x: list) -> None:
        for element in self.circuit.elements:
            element.save_state(x)

    def snapshot_history(self):
        """Every device's integration history, in element order, plus the thermal state.

        A rejected transient step must roll back *both* the electrical device memory and the
        junction temperatures, or the retry would integrate against a temperature that came from
        a solution that never happened.  Returning one opaque value keeps the caller honest --
        it cannot restore half of the state by accident.
        """
        return ([element.history() for element in self.circuit.elements],
                {name: path.history() for name, path in self.thermal_paths.items()},
                dict(getattr(self, "thermal_pending", {}) or {}))

    def restore_history(self, snapshot: list[tuple]) -> None:
        """Roll the whole network back to a snapshot: the rejected step never happened.

        Step rejection is only valid if *every* device's memory is restored together.
        Restoring a subset is exactly how a simulator ends up with a waveform that
        respects KCL at the sample points but integrated the wrong equations in between.
        """
        if isinstance(snapshot, tuple) and len(snapshot) == 3:
            element_states, thermal, pending = snapshot
            for element, state in zip(self.circuit.elements, element_states):
                element.restore(state)
            for name, state in thermal.items():
                path = self.thermal_paths.get(name)
                if path is not None:
                    path.restore(state)
            self.thermal_pending = dict(pending)
            self.apply_temperatures(pending)
            return
        # legacy  flat history list (no thermal state attached)
        for element, state in zip(self.circuit.elements, snapshot):
            element.restore(state)

    def commit_history(self, x: list, h: float, method: str) -> None:
        """Latch this accepted point as the history for the next step."""
        for element in self.circuit.elements:
            if hasattr(element, "configure_step"):
                element.configure_step(h, method)
            element.save_state(x)
        if self.thermal_paths:                   # latch the coupled temperature only if accepted
            pending = getattr(self, "thermal_pending", {}) or {}
            power = dissipation_map(self, x)
            for name, path in self.thermal_paths.items():
                path.commit(pending.get(name, path.temperature_k), power.get(name, 0.0))
            # one row per device per accepted sample would bloat the report; the transient records
            # the *hotmost* device plus the total, which is what a thermal plot needs
            stamp = getattr(self, "clock", 0.0)
            for name, path in self.thermal_paths.items():
                # one row per device per accepted sample: a thermal plot needs the pairing, and a
                # multi-device board must not have its devices interleaved
                self.thermal_trace.append([stamp, name, path.temperature_k])
                self.power_trace.append([stamp, name, power.get(name, 0.0)])


def prepare(circuit: Circuit) -> PreparedCircuit:
    return PreparedCircuit(circuit)


# --------------------------------------------------------------------------
# residuals and norms
# --------------------------------------------------------------------------
def matrix_residual(matrix: SparseMatrix, x: list, rhs: list) -> float:
    """``||A x - b||_inf`` measured with the sparse product, not the factors."""
    ax = matrix.matvec(x)
    return max((abs(ax[i] - rhs[i]) for i in range(matrix.rows)), default=0.0)


def matrix_residual_dense(dense: DenseMatrix, x: list, rhs: list) -> float:
    ax = matvec(dense, x)
    return max((abs(ax[i] - rhs[i]) for i in range(dense.rows)), default=0.0)


def residual_profile(matrix: SparseMatrix, rhs: list, x: list) -> dict:
    """Row-wise residual of ``A x - b``, absolute and relative.

    The relative figure divides by the magnitude of the terms in that row, so a
    1 pA mismatch on a 10 mA node and a 1 uV mismatch on a source equation are both
    reported as "~1e-10 of the row", which is what makes one tolerance usable for a
    whole board instead of one tolerance per unit.
    """
    ax = matrix.matvec(x)
    worst_abs = 0.0
    worst_rel = 0.0
    worst_row = -1
    for i in range(matrix.rows):
        row_terms = 0.0
        for k in range(matrix.row_ptr[i], matrix.row_ptr[i + 1]):
            row_terms += abs(matrix.values[k] * x[matrix.col_idx[k]])
        diff = abs(ax[i] - rhs[i])
        scale = max(row_terms, 1e-12)
        rel = diff / scale
        if diff > worst_abs:
            worst_abs = diff
        if rel > worst_rel:
            worst_rel, worst_row = rel, i + 1
    return {"absolute": worst_abs, "relative": worst_rel, "worst_row": worst_row}


def dissipation_map(prepared, x: list) -> dict[str, float]:
    """Watts dissipated by every element that can heat up, device *plus* its own series R's.

    Lives here rather than in :mod:`kubara.circuit.thermal` because it walks the prepared
    network (avoiding an import cycle) and because it is also what the power report shows:
    "where did the energy go" and "what is getting hot" are the same measurement.  Devices
    supply their own :meth:`dissipation` (which includes the internal series resistances node
    expansion gave them); plain elements fall back to their terminal-report power.
    """
    out: dict[str, float] = {}
    for element in prepared.circuit.elements:
        path = getattr(element, "thermal", None)
        if path is None:
            continue
        meter = getattr(element, "dissipation", None)
        out[element.name] = abs(meter(x)) if callable(meter) else abs(
            element.terminal_report(x).get("p", 0.0) or 0.0)
    return out


def vector_norm(vec: list) -> float:
    return max((abs(v) for v in vec), default=0.0)


# --------------------------------------------------------------------------
# energy bookkeeping
# --------------------------------------------------------------------------
def power_balance(prepared: PreparedCircuit, x: list) -> dict:
    """Sum of device power, which must be zero for a valid solution.

    Sources report negative ``p`` (delivering), passives positive (dissipating).  A
    non-zero sum means a stamp has a sign error -- a class of bug that node voltages
    alone can hide perfectly, because flipping one current sign leaves KCL looking
    satisfied while the energy story is nonsense.
    """
    generated: list[tuple[str, float]] = []
    absorbed: list[tuple[str, float]] = []
    total = 0.0
    delivered = 0.0
    for element in prepared.circuit.elements:
        report = element.terminal_report(x)
        power = report.get("p")
        if power is None:
            continue
        total += power
        delivered += -power if power < 0 else 0.0
        if power < -1e-15:
            generated.append((element.name, -power))
        elif power > 1e-15:
            absorbed.append((element.name, power))
    consumed = sum(value for _, value in absorbed)
    reference = max(delivered, consumed)
    return {"generated": generated, "absorbed": absorbed, "balance": total,
            "delivered_watts": delivered, "absorbed_watts": consumed,
            # Guarded denominator: a circuit whose only "source" is a 1e-17 A gate
            # leakage would otherwise report an absurd relative imbalance for a
            # perfectly balanced power budget measured in nanowatts.
            "relative_imbalance": (abs(total) / reference) if reference > 1e-12 else 0.0,
            "meaningful": reference > 1e-9}
