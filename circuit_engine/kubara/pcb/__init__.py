"""kubara.pcb — PCB build/layout/DRC/export (v0.12, in progress).

Honesty rule as everywhere in Kubara: what does not compute is refused or reported,
never quietly produced.  See BUILD_STATE.md for what v0.12 ships vs carries.
"""
from .model import board_from_netlist, board_from_project, Board, Part, Net  # noqa: F401
from .rules import Rules, DEFAULT_RULES                                       # noqa: F401


def build_and_layout(netlist_text, *, width=2000, height=1600, footprints=None,
                     rules=DEFAULT_RULES):
    from .place import place
    from .route import route_all
    from . import drc
    board = board_from_netlist(netlist_text, width=width, height=height,
                               footprints=footprints, rules=rules)
    placement = place(board)
    routing = route_all(board)
    report = drc.run(board)
    return {"board": board, "placement": placement, "routing": routing, "drc": report}


def run_pipeline(netlist_text, *, out_dir=None, width=2000, height=1600, footprints=None):
    """Everything: model, place, route, DRC, SVG, and (if out_dir) the audited export."""
    from .view import render_svg
    outcome = build_and_layout(netlist_text, width=width, height=height,
                               footprints=footprints)
    board = outcome["board"]
    outcome["svg"] = render_svg(board, outcome["drc"])
    outcome["clean"] = outcome["drc"]["clear"]
    if out_dir:
        from .export import export
        outcome["export"] = export(board, out_dir)
        outcome["clean"] = outcome["clean"] and outcome["export"]["audit"]["ok"]
    return outcome
