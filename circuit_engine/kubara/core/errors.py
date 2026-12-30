"""kubara.core.errors -- the exception taxonomy for the whole platform.

Every engine failure must be explainable to an engineer, not presented as a
stack trace.  Each error carries the stage that produced it so that the API and
the UI can report *what to fix in the circuit*, which is the difference between
a tool and a toy.
"""
from __future__ import annotations

__all__ = [
    "KubaraError",
    "UnitError",
    "NetlistError",
    "ModelParameterError",
    "TopologyError",
    "LinearAlgebraError",
    "ConvergenceError",
    "VerificationError",
]


class KubaraError(Exception):
    """Base class for every error raised by Kubara's own code."""

    stage = "engine"

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"[{self.stage}] {self.args[0] if self.args else self.__class__.__name__}"


class UnitError(KubaraError):
    """An engineering value could not be parsed (e.g. ``R1 = 4k7x``)."""

    stage = "units"


class NetlistError(KubaraError):
    """The netlist text is malformed or uses an unsupported construct."""

    stage = "netlist"

    def __init__(self, message: str, line_no: int | None = None, line: str | None = None):
        super().__init__(message)
        self.line_no = line_no
        self.line = line

    def __str__(self) -> str:
        where = f" (line {self.line_no})" if self.line_no else ""
        detail = f"\n    >> {self.line}" if self.line else ""
        return f"[netlist] {self.args[0]}{where}{detail}"


class ModelParameterError(KubaraError):
    """A model card is missing a parameter needed by its equations."""

    stage = "model"


class TopologyError(KubaraError):
    """The circuit graph itself is unanalyzable: no ground, floating node, voltage-source loop."""

    stage = "topology"


class LinearAlgebraError(KubaraError):
    """The numerical kernel could not factor or solve a matrix."""

    stage = "linalg"


class ConvergenceError(KubaraError):
    """Newton-Raphson or the transient integrator failed to converge.

    A real simulator must say *where* it gave up and *what* the residual looked
    like; guessing silently is how wrong engineering conclusions get shipped.
    """

    stage = "convergence"

    def __init__(self, message: str, *, iterations: int = 0, residual: float | None = None,
                 time: float | None = None, device: str | None = None, trace: str = ""):
        super().__init__(message)
        self.iterations = iterations
        self.residual = residual
        self.time = time
        self.device = device
        self.trace = trace

    def __str__(self) -> str:
        bits = [f"[convergence] {self.args[0]}"]
        if self.iterations:
            bits.append(f"after {self.iterations} iterations")
        if self.residual is not None:
            bits.append(f"residual={self.residual:.3e}")
        if self.time is not None:
            bits.append(f"at t={self.time:.6e} s")
        if self.device:
            bits.append(f"hardest device: {self.device}")
        return ", ".join(bits)


class VerificationError(KubaraError):
    """A reference-circuit check exceeded its declared tolerance."""

    stage = "verification"

    def __init__(self, message: str, *, expected=None, actual=None, error=None, tolerance=None):
        super().__init__(message)
        self.expected = expected
        self.actual = actual
        self.error = error
        self.tolerance = tolerance
