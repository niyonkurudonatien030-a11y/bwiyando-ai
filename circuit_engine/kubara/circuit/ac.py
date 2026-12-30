"""kubara.circuit.ac -- AC small-signal (frequency-domain) analysis.

What "AC analysis" actually means
---------------------------------
The circuit is solved in the frequency domain about its DC operating point:

* every nonlinear device is replaced by the **Jacobian at that operating point** --
  which is exactly its small-signal model (``gm``, ``gds``, ``rpi``, the diode's
  ``g + jw*Cd``);
* energy-storage elements become impedances, ``C -> j*omega*C`` and
  ``L -> 1/(j*omega*L)``, inside the same MNA topology;
* independent sources contribute only their ``AC`` magnitude/phase, never their DC
  value.

The result is the linear system  ``Y(jw) X(jw) = B(jw)``  per frequency.  The matrix
*pattern* is identical at every frequency, so the honest engineering statement is: AC
analysis is ``N`` solves of one symbolic matrix with re-filled numeric values, not ``N``
independent analyses.  (Caching the factorisation across frequencies is not generally
valid because the numeric values change; the cost is the ``N`` solves.)

Why this needs a complex sparse kernel
-------------------------------------
``Y`` is complex and non-symmetric -- dependent sources alone break the symmetry -- so
the solver must not assume Hermitian structure.  :class:`kubara.math.sparse.SparseLU`
handles complex entries with magnitude-based pivoting, which the tests verify against
``numpy.linalg.solve`` on complex systems.

Outputs
-------
Per probed node: magnitude, phase in degrees, and magnitude in dB
(``20*log10|V|``, the voltage-gain convention).  Bode-ready, and the corner frequency
of a verified single-pole filter comes out where the theory says it must.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..core.errors import KubaraError
from .sim import PreparedCircuit

__all__ = ["ACResult", "frequency_axis", "ac_sweep"]


@dataclass
class ACResult:
    frequencies: list[float]
    magnitudes: dict[str, list[float]] = field(default_factory=dict)
    phases: dict[str, list[float]] = field(default_factory=dict)
    decibels: dict[str, list[float]] = field(default_factory=dict)
    failed: list[float] = field(default_factory=list)
    diagnostics: dict = field(default_factory=dict)

    def gain_db(self, node: str) -> list[float]:
        return self.decibels[node]

    def bandwidth(self, node: str, *, drop_db: float = 3.0) -> float | None:
        """First frequency where the response falls ``drop_db`` below its maximum."""
        freqs, db = self.frequencies, self.decibels[node]
        if not freqs:
            return None
        peak = max(db)
        threshold = peak - drop_db
        for index, value in enumerate(db):
            if value <= threshold:
                if index == 0:
                    return freqs[0]
                previous = db[index - 1]
                span = previous - value
                if span == 0:
                    return freqs[index]
                fraction = (previous - threshold) / span
                return freqs[index - 1] + fraction * (freqs[index] - freqs[index - 1])
        return None

    def to_json(self) -> dict:
        return {"frequencies": self.frequencies, "magnitudes": self.magnitudes,
                "phases": self.phases, "decibels": self.decibels,
                "failed": self.failed, "diagnostics": self.diagnostics}


def frequency_axis(sweep: str, points: int, start: float, stop: float) -> list[float]:
    """Build the log/linear frequency axis.

    ``dec N`` places N points per decade, ``oct N`` N per octave, ``lin N`` spreads
    ``N`` points linearly across the range.  A log axis never contains 0 Hz, which
    matters because ``j*omega*C`` at DC is a different topology, not a small number.
    """
    if points < 2:
        raise KubaraError(f"an AC sweep needs at least 2 points, got {points}")
    if start <= 0 or stop <= 0:
        if sweep.lower().startswith(("dec", "oct")):
            raise KubaraError("logarithmic AC sweeps cannot include 0 Hz")
        return [start + (stop - start) * i / (points - 1) for i in range(points)]
    mode = sweep.lower()
    if mode.startswith("dec"):
        decades = math.log10(stop / start)
        total = max(2, int(round(decades * points)))
        return [start * 10.0 ** (decades * i / (total - 1)) for i in range(total)]
    if mode.startswith("oct"):
        octaves = math.log2(stop / start)
        total = max(2, int(round(octaves * points)))
        return [start * 2.0 ** (octaves * i / (total - 1)) for i in range(total)]
    if mode.startswith("lin"):
        return [start + (stop - start) * i / (points - 1) for i in range(points)]
    raise KubaraError(f"unknown AC sweep type '{sweep}' (use dec, oct or lin)")


def ac_sweep(prepared: PreparedCircuit, bias: list, *, frequencies: list[float],
             probes: list[str] | None = None) -> ACResult:
    """Solve the small-signal system at each frequency.

    ``bias`` must be a converged DC operating point -- the linearisation has no meaning
    otherwise, so an unconverged bias raises instead of producing smooth nonsense.
    """
    if bias is None:
        raise KubaraError("AC analysis requires a converged DC operating point")
    node_names = prepared.circuit.node_names
    targets = probes or [f"V({name})" for name in node_names]
    result = ACResult(frequencies=list(frequencies),
                      magnitudes={name: [] for name in targets},
                      phases={name: [] for name in targets},
                      decibels={name: [] for name in targets})
    for frequency in frequencies:
        omega = 2.0 * math.pi * frequency
        matrix, rhs = prepared.assemble_ac(bias, omega)
        try:
            x, info = prepared.solve(matrix, rhs)
        except Exception as exc:                    # a singular small-signal matrix is data
            result.failed.append(frequency)
            result.diagnostics.setdefault("errors", []).append(f"{frequency:g} Hz: {exc}")
            for name in targets:
                result.magnitudes[name].append(float("nan"))
                result.phases[name].append(float("nan"))
                result.decibels[name].append(float("nan"))
            continue
        if not all(math.isfinite(abs(value)) for value in x):
            result.failed.append(frequency)
        for name in targets:
            phasor = prepared.probe_phasor(x, name)
            magnitude = abs(phasor)
            result.magnitudes[name].append(magnitude)
            result.phases[name].append(math.degrees(math.atan2(phasor.imag, phasor.real)))
            result.decibels[name].append(20.0 * math.log10(magnitude) if magnitude > 0 else -float("inf"))
        result.diagnostics["last_info"] = info
    result.diagnostics["size"] = prepared.size
    result.diagnostics["points"] = len(frequencies)
    return result
