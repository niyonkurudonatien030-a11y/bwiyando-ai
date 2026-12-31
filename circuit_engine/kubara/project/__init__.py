"""kubara.project -- the design document, its electrical meaning, and its compilation.

Public surface (v0.9).  Every entry point takes a *document dict* (format ``kubara.project``) and
returns plain JSON-able data, so the CLI, the HTTP API and the project-manager screen all use one
implementation:

``open_project``          normalise / migrate a document and report what the design is
``compile_project``       one cell or a whole tree -> hierarchical SPICE text (single entry point)
``check_project``         ERC + DRC findings, with the rule registry
``partition_project``     extract parts into a subcell, with measured before/after equivalence
``library_of``            model cards in use, their origin and their licence
``export_project``        json / bom-csv / nets-csv / netlist / svg / pdf
``simulate_project``      compile, check and run through :mod:`kubara.engine`

Nothing in this package imports an external simulator, and nothing imports a third-party library.
"""
from __future__ import annotations

from ..core.errors import TopologyError
from ..core.project import connectivity_defects, overlap_warnings
from .compiler import NETLIST_HEADER, compile_project
from .drc import run_drc
from .erc import RULES, report, run_erc
from .exporters import (EXPORT_FORMATS, export_bom_csv, export_json, export_nets_csv,
                        export_netlist, export_pdf, export_svg, EXPORT_FORMATS as FORMATS)
from .library import BUNDLED_FILES, LibraryPolicyError, library_report, open_bundled
from .partition import partition_document, partition_equivalence
from .schematic import compile_hierarchy, materialise_block_symbols

__all__ = ["compile_project", "compile_hierarchy", "open_project", "check_project",
           "connectivity_defects", "overlap_warnings",
           "partition_project", "library_of", "export_project", "simulate_project",
           "run_erc", "run_drc", "report", "RULES", "EXPORT_FORMATS", "BUNDLED_FILES",
           "LibraryPolicyError", "materialise_block_symbols"]


def open_project(document: dict) -> dict:
    """Normalise a document to v4 and describe the design tree without simulating anything."""
    from ..core.project import VERSION, dump_document, load_document

    project = load_document(document)
    changed = materialise_block_symbols(project)
    origin = project.meta.get("migrated_from", "")
    # Opening a document must say out loud what is wrong with its identities and its endpoint
    # names: the compiler refuses such a document, and the operator needs the list before that.
    defects = connectivity_defects(project)
    return {"defects": defects, "defect_count": len(defects),
            "document": _as_document(project),
            "name": project.name, "version": VERSION, "migrated_from": origin,
            "migration_notes": project.meta.get("migration_notes", []),
            "cells": [{"id": c.id, "name": c.name, "path": project.path_of(c.id),
                       "parent": c.parent, "ports": [p.to_json() for p in c.ports],
                       "params": dict(c.params),
                       "parts": len(project.cell_parts(c.id)),
                       "children": len(project.children_of(c.id))} for c in project.cells],
            "counts": {"parts": len(project.parts), "wires": len(project.wires),
                       "labels": len(project.labels), "cells": len(project.cells),
                       "symbols": len(project.symbols), "models": len(project.models),
                       "globals": len(project.globals)},
            "block_symbols_refreshed": changed,
            "dumped_bytes": len(dump_document(project).encode("utf-8"))}


def _as_document(project) -> dict:
    import json

    from ..core.project import dump_document

    return json.loads(dump_document(project))


def check_project(document: dict, *, treat_warnings_as_errors: bool = False,
                  compiled: dict | None = None) -> dict:
    """ERC + DRC in one call, with a combined verdict the UI can show as a single badge."""
    erc = run_erc(document, compiled=compiled,
                  treat_warnings_as_errors=treat_warnings_as_errors)
    drc = run_drc(document)
    findings = erc["findings"] + drc["findings"]
    return {"findings": findings, "errors": erc["errors"] + drc["errors"],
            "warnings": erc["warnings"] + drc["warnings"],
            "ok": erc["ok"] and drc["ok"],
            "erc": {k: v for k, v in erc.items() if k != "findings"},
            "drc": {k: v for k, v in drc.items() if k != "findings"},
            "rules": {code: {"severity": RULES[code][0], "title": RULES[code][1]}
                      for code in sorted(RULES)}}


def partition_project(document: dict, refs, *, cell: str = "", name: str = "",
                      cell_id: str = "", analysis: str = "dc",
                      settings: dict | None = None) -> dict:
    """Extract ``refs`` into a subcell and prove nothing changed electrically."""
    result = partition_document(document, refs, cell=cell or None, name=name,
                               cell_id=cell_id or None)
    equivalence = partition_equivalence(document, result["document"], analysis=analysis,
                                        settings=settings)
    checks = check_project(result["document"])
    return {"document": result["document"], "report": result["report"],
            "equivalence": {k: v for k, v in equivalence.items() if k != "netlists"},
            "checks": {"errors": checks["errors"], "warnings": checks["warnings"]}}


def library_of(document: dict) -> dict:
    return library_report(document)


def export_project(document: dict, fmt: str, *, cell: str = "", analysis: str = "dc",
                   settings: dict | None = None) -> dict:
    """One exporter for every format, so the API and the CLI cannot drift into supporting different sets."""
    if fmt not in EXPORT_FORMATS:
        raise TopologyError(f"unknown export format '{fmt}'; supported: "
                            + ", ".join(EXPORT_FORMATS))
    if fmt == "json":
        payload = export_json(document)
    elif fmt == "bom-csv":
        payload = export_bom_csv(document)
    elif fmt == "nets-csv":
        payload = export_nets_csv(document)
    elif fmt == "netlist":
        payload = export_netlist(document, analysis=analysis, settings=settings)
    elif fmt == "svg":
        payload = export_svg(document, cell=cell or None)
    else:
        payload = export_pdf(document, cell=cell or None)
    if isinstance(payload, bytes):
        # Binary stays binary inside the engine layer.  Encoding it here would force kubara/ to
        # depend on base64 for a *transport* concern; the API and the CLI encode when they need to.
        return {"format": fmt, "encoding": "bytes", "bytes": len(payload),
                "media_type": "application/pdf", "data": payload}
    media = {"json": "application/json", "bom-csv": "text/csv", "nets-csv": "text/csv",
             "netlist": "text/plain", "svg": "image/svg+xml"}[fmt]
    return {"format": fmt, "encoding": "text", "bytes": len(payload.encode("utf-8")),
            "media_type": media, "data": payload}


def simulate_project(document: dict, *, analysis: str = "dc", settings: dict | None = None,
                     temperature: float = 300.0, require_clean: bool = False) -> dict:
    """Check -> compile -> solve, with the rule report attached to the simulation result."""
    from ..engine import run

    compiled = compile_hierarchy(document, analysis=analysis, settings=settings)
    checks = check_project(document, compiled=compiled)
    blocking = [f for f in checks["findings"] if f["severity"] == "error"]
    if compiled["violations"] or (blocking and require_clean):
        return {"ok": False, "compiled": compiled, "checks": checks,
                "errors": (["compile: " + v for v in compiled["violations"]]
                           + [f"{f['code']}: {f['message']}" for f in blocking if require_clean]),
                "result": None}
    result = run(compiled["netlist"], analysis, temperature=temperature, **(settings or {}))
    return {"ok": result.ok, "compiled": compiled, "checks": checks,
            "errors": list(result.errors), "warnings": list(result.warnings),
            "data": result.data, "verification": result.verification,
            "circuit": result.circuit, "runtime_ms": result.runtime_ms,
            "netlist": compiled["netlist"]}
