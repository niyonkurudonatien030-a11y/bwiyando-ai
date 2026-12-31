"""Kubara Circuits -- the native engineering engines.

Everything under this package is Kubara's own implementation: the numerical kernels, the netlist
reader, the MNA assembly, the Newton/transient/AC solvers, the device equations, the digital
event scheduler and the field solver.  Nothing here invokes ngspice, a vendor library, or any
external simulation engine.  If this package works, the capability is ours.

Module map (see docs/ARCHITECTURE.md for the interfaces and the dependency direction)
-------------------------------------------------------------------------------------
``kubara.core``      units, constants, errors, verification-status ladder, project format, symbols
``kubara.math``      dense + sparse LU, FFT, eigenvalues, root finding, quadrature, interpolation
``kubara.netlist``   our SPICE-subset reader
``kubara.circuit``   Circuit, MNA, devices, DC / transient / AC / sweeps
``kubara.digital``   four-state event-driven logic simulation and logic minimisation
``kubara.project``   schematic document -> netlist compilation
``kubara.rf``        transmission-line / matching / S-parameter maths and a 2-D field solver
``kubara.verify``    reference circuits and the independently-derived expected values
``kubara.engine``    the public API: run(netlist, analysis, **settings)
"""

__version__ = "0.15.0"
__all__ = ["__version__"]
