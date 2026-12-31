"""Kubara project API (v0.9): the design document, the rules and the exports, over HTTP.

Every route here is a thin, validating wrapper over :mod:`kubara.project`.  That is deliberate:
the CLI (``scripts/run_project.py``), the project-manager screen (``project-lab.html``) and this API
must not be three implementations of the same flow that can disagree about an answer.  The engine
decides what the circuit is; this module only decides whether the request was legal and how the
result is shaped for a browser.

Error contract, matching the rest of the API:

* 413 -- the document is absurdly large
* 422 -- the request body is not a Kubara document / an unknown format or analysis
* 400 -- the document is a Kubara document that this engine cannot compile (with the reason)

A design with ERC errors is **not** an HTTP error: the findings are the payload and the body says
``ok: false``.  Reporting rule violations as HTTP status codes would hide *which* rule fired, and the
whole point of a rule engine is the explanation.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

ROOT = Path(__file__).resolve().parents[1]

from kubara.core.errors import KubaraError, TopologyError                   # noqa: E402
from kubara.project import (EXPORT_FORMATS, check_project, compile_hierarchy,  # noqa: E402
                            library_of, open_project, partition_project, simulate_project)
from kubara.project.erc import RULES                                        # noqa: E402
from kubara.project.library import BUNDLED_FILES, LibraryPolicyError        # noqa: E402

router = APIRouter(prefix="/api/project", tags=["project"])

MAX_DOCUMENT_BYTES = 4_000_000
PROJECT_EXAMPLES = ROOT / "examples" / "project"
ANALYSES = ("dc", "ac", "tran", "dc-sweep")


class ProjectRequest(BaseModel):
    document: dict[str, Any]
    analysis: Literal["dc", "ac", "tran", "dc-sweep"] = "dc"
    settings: dict[str, Any] = Field(default_factory=dict)
    temperature: float = Field(default=300.0, gt=0.0, le=500.0)

    @field_validator("document")
    @classmethod
    def _validate_document(cls, value: dict) -> dict:
        try:
            text = json.dumps(value)
        except (TypeError, ValueError) as exc:
            raise ValueError("the document must be JSON-serialisable") from exc
        if len(text) > MAX_DOCUMENT_BYTES:
            raise HTTPException(413, f"project document exceeds {MAX_DOCUMENT_BYTES} bytes")
        if "parts" in value and not isinstance(value["parts"], list):
            raise ValueError("'parts' must be a list of components")
        if "cells" in value and not isinstance(value["cells"], list):
            raise ValueError("'cells' must be a list of design cells")
        if not re.search(r"[A-Za-z0-9]", text):
            raise ValueError("the document is empty")
        return value


class ExportRequest(ProjectRequest):
    format: Literal["json", "bom-csv", "nets-csv", "netlist", "svg", "pdf", "flat"] = "json"
    cell: str = Field(default="", max_length=64)


class PartitionRequest(ProjectRequest):
    refs: list[str] = Field(min_length=1, max_length=4096)
    cell: str = Field(default="", max_length=64)
    name: str = Field(default="", max_length=64)
    cell_id: str = Field(default="", max_length=64)
    treat_warnings_as_errors: bool = False


def _compile(request: ProjectRequest) -> dict:
    try:
        return compile_hierarchy(request.document, analysis=request.analysis,
                                 settings=request.settings)
    except (TopologyError, KubaraError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/health")
def health() -> dict:
    return {"ok": True, "capability": "project", "format": "kubara.project", "version": 4,
            "exports": list(EXPORT_FORMATS), "analyses": list(ANALYSES),
            "rules": len(RULES), "bundled_libraries": sorted(BUNDLED_FILES)}


@router.get("/rules")
def rules() -> dict:
    return {"count": len(RULES),
            "rules": [{"code": code, "severity": RULES[code][0], "title": RULES[code][1]}
                      for code in sorted(RULES)]}


@router.get("/examples")
def examples() -> dict:
    out = []
    for path in sorted(PROJECT_EXAMPLES.glob("*.kubproj")):
        document = json.loads(path.read_text(encoding="utf-8"))
        header = (document.get("meta") or {}).get("header", "")
        first_line = header.split("\n")[0] if header else ""
        cells, parts = len(document.get("cells", [])), len(document.get("parts", []))
        out.append({"name": path.name, "title": document.get("projectName", path.name),
                    "cells": cells, "parts": parts, "note": first_line})
    return {"examples": out, "count": len(out)}


@router.get("/examples/{name}")
def example(name: str) -> dict:
    safe = re.sub(r"[^A-Za-z0-9._-]", "", name)
    path = PROJECT_EXAMPLES / safe
    if not path.is_file():
        raise HTTPException(404, f"no bundled project example named '{safe}'")
    document = json.loads(path.read_text(encoding="utf-8"))
    return {"name": safe, "document": document, "source": str(path.relative_to(ROOT))}


@router.post("/open")
def open_document(request: ProjectRequest) -> dict:
    report = open_project(request.document)
    report.pop("document", None)              # the caller already has the document
    return report


@router.post("/compile")
def compile_document(request: ProjectRequest) -> dict:
    compiled = _compile(request)
    return {"netlist": compiled["netlist"], "violations": compiled["violations"],
            "warnings": compiled["warnings"], "overlaps": compiled["overlaps"],
            "unmapped": compiled["unmapped"], "instances": compiled["instances"],
            "globals": compiled["globals"], "stats": compiled["stats"],
            "cells": [{"id": c["id"], "path": c["path"], "block": c["block"],
                       "ports": c["ports"], "params": c["params"], "parts": c["parts"],
                       "nets": sorted(c["nets"]), "depth": c["depth"],
                       "wrapped": c["wrapped"]} for c in compiled["cells"]],
            "ok": not compiled["violations"]}


@router.post("/check")
def check_document(request: ProjectRequest) -> dict:
    """Rules over the document as drawn.

    A document the compiler refuses is exactly the document the checker is for, so the compile
    result is an optimisation here, not a precondition: when it fails, the findings are recomputed
    from the drawing (which is what ``run_erc``/``run_drc`` can do) and the refusal reason is added
    as its own finding.  Returning only an HTTP-style ``detail`` would leave the screen showing
    "no findings".
    """
    try:
        compiled = _compile(request)
    except HTTPException as exc:
        report = check_project(request.document, treat_warnings_as_errors=False)
        report["findings"] = report["findings"] + [{
            "code": "ERC-14", "severity": "error", "title": RULES["ERC-14"][1],
            "message": f"the compiler refused this document: {exc.detail}",
            "where": "compile", "fix": "resolve the listed reference, then re-run the check",
            "cell": "", "ref": ""}]
        report["errors"] = report["errors"] + 1
        report["ok"] = False
        report["refused"] = str(exc.detail)
        return report
    return check_project(request.document, compiled=compiled,
                         treat_warnings_as_errors=False)


@router.post("/partition")
def partition(request: PartitionRequest) -> dict:
    try:
        return partition_project(request.document, request.refs, cell=request.cell,
                                 name=request.name, cell_id=request.cell_id,
                                 analysis=request.analysis, settings=request.settings)
    except (ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (TopologyError, KubaraError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/export")
def export(request: ExportRequest) -> dict:
    if request.format == "flat":
        raise HTTPException(422, "a flattened netlist text export is not implemented (see "
                                 "kubara.project.exporters.export_netlist); choose 'netlist' for the "
                                 "hierarchical text the engine solves")
    if request.format not in EXPORT_FORMATS:
        raise HTTPException(422, f"unknown export format '{request.format}'; supported: "
                                 + ", ".join(EXPORT_FORMATS))
    try:
        return export_document(request)
    except (TopologyError, KubaraError) as exc:
        raise HTTPException(400, str(exc)) from exc


def export_document(request: ExportRequest) -> dict:
    """Export, then make the payload JSON-safe: base64 is this layer's job, not the engine's."""
    import base64

    from kubara.project import export_project

    result = export_project(request.document, request.format, cell=request.cell,
                            analysis=request.analysis, settings=request.settings)
    if isinstance(result.get("data"), (bytes, bytearray)):
        result = dict(result)
        result["data"] = base64.b64encode(result["data"]).decode("ascii")
        result["encoding"] = "base64"
    return result


@router.post("/simulate")
def simulate(request: ProjectRequest) -> dict:
    compiled = _compile(request)
    report = simulate_project(request.document, analysis=request.analysis,
                              settings=request.settings, temperature=request.temperature)
    report["compiled"] = {"cells": compiled["stats"], "instances": compiled["instances"]}
    return report


@router.get("/library")
def library_index() -> dict:
    """What may be read at all: the bundled files and their licences (see the policy note)."""
    return {"bundled": sorted(BUNDLED_FILES), "licences": dict(BUNDLED_FILES),
            "exports": list(EXPORT_FORMATS),
            "note": "POST /api/project/library with a document for that design's resolved models; "
                    "no route accepts a filesystem path -- only these bundled names may be read"}


@router.post("/library")
def library_for_document(request: ProjectRequest) -> dict:
    try:
        return library_of(request.document)
    except LibraryPolicyError as exc:
        raise HTTPException(403, str(exc)) from exc
