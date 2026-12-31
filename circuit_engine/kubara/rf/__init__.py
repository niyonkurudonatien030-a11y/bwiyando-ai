"""kubara.rf -- RF and electromagnetic tooling we implement ourselves.

``network`` holds the analytic microwave tooling (lines, matching, S-parameters, filter
prototypes).  ``field`` holds a 2-D finite-difference electrostatic solver: the first real
numerical field computation in the project, verified against analytic capacitor geometries.

This package is intentionally modest and honest.  Full 3-D electromagnetic simulation is a
multi-year effort and is recorded as *not implemented* in ``docs/ROADMAP.md`` rather than
claimed by a pretty picture.
"""

# v0.14 additions (submodules import cheaply; names live at kubara.rf.<name>)
from . import magnetic, antenna, touchstone, bounce, xtalk, si, emc  # noqa: E402,F401
