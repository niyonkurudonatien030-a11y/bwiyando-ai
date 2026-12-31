"""kubara.pcb.rules — the design-rule set, one source of truth for DRC, routing and export.

Distances in mils.  Every value is stated, never defaulted silently; a rule a design
relies on appears in the exported DRC report so the fab assumption is visible.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Rules:
    trace_width: int = 8            # signal copper width
    power_width: int = 20
    clearance: int = 6              # copper-to-copper edge clearance
    pad_clearance: int = 10         # copper-to-pad clearance
    pad_to_pad: int = 12            # pad copper to pad copper
    drill_to_drill: int = 20        # drilled hole edge to drilled hole edge
    edge_clearance: int = 12        # copper to board edge
    via_drill: int = 12
    via_copper: int = 24
    grid: int = 2                   # routing/placement grid (mil)

    def annular_ring(self, drill: int, copper: int) -> int:
        return (copper - drill) // 2


DEFAULT_RULES = Rules()
