"""kubara.project.exporters -- the design leaves this tool as documents another tool can read.

Five exports, each with a stated guarantee, because "it exports" is worthless without "and the
output means the same design":

===================  =========================================================
json                 lossless round-trip: load(export(doc)) == doc, key order
                     aside, asserted in the test suite
bom csv              one row per *distinct* part (value + footprint + model),
                     refdes folded into a list, quantity summed
netlist csv          one row per pin: cell, net, part, pin name, pin role
netlist text         the same hierarchical SPICE the engine solves
svg / pdf            picture of the cell, generated from the same geometry the
                     connectivity engine used -- never a screenshot
===================  =========================================================

PDF is written by hand (no dependency, core engines stay stdlib-only).  It is a real PDF: catalog,
page tree, per-cell page, content stream with line and text operators, xref table whose offsets are
computed from the bytes actually written, ``startxref`` and ``%%EOF``.  The tests re-derive every
xref offset and fail if one object header is not where the table claims it is -- a "PDF" that a
viewer cannot reopen is not an export.
"""
from __future__ import annotations

import csv
import io
import json
import re

from ..core.errors import TopologyError
from ..core.project import _pin_coordinates, dump_document, load_document, materialise_block_symbols
from ..core.symbols import SYMBOL_TO_ELEMENT
from .drc import cell_extents
from .schematic import compile_hierarchy

__all__ = ["export_json", "export_bom_csv", "export_nets_csv", "export_netlist", "export_svg",
           "export_pdf", "EXPORT_FORMATS"]

EXPORT_FORMATS = ("json", "bom-csv", "nets-csv", "netlist", "svg", "pdf")


def export_json(document: dict, *, indent: int = 2) -> str:
    """The project as Kubara's own format v4 (migrated on the way out, never lossily)."""
    return dump_document(load_document(document), indent=indent)


# ---------------------------------------------------------------------------
# tabular exports
# ---------------------------------------------------------------------------
def export_bom_csv(document: dict, *, separator: str = ",") -> str:
    """Bill of materials, folded by (symbol, value, footprint, model)."""
    project = load_document(document)
    materialise_block_symbols(project)
    rows: dict[tuple, dict] = {}
    for part in project.parts:
        element = SYMBOL_TO_ELEMENT.get(part.symbol)
        if part.is_block:
            element = "BLOCK"
        if element in ("GND", "PROBE") or part.symbol in ("ground", "probe"):
            continue                      # symbols with no purchasable body are not BOM lines
        if part.symbol == "coupler":
            continue                      # a coupling statement lives in the netlist, not the BOM
        key = (part.symbol, part.value, part.footprint, (part.model or "").upper(),
               str(part.params.get("cell", "")))
        row = rows.setdefault(key, {"refdes": [], "qty": 0, "cells": set(), "cost": None,
                                    "params": {}})
        row["refdes"].append(part.ref or part.id)
        row["qty"] += 1
        row["cells"].add(project.path_of(part.cell))
        for note in ("tolerance", "rating", "package", "cost", "part"):
            if part.params.get(note) is not None:
                row["params"][note] = str(part.params[note])
        if part.params.get("cost") is not None:
            row["cost"] = part.params["cost"]
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n", delimiter=separator)
    writer.writerow(["qty", "reference", "value", "symbol", "cell", "footprint", "model",
                     "unit_cost", "params", "note"])
    header_note = ("# unit_cost comes from part.params.cost where the design supplies it; Kubara "
                   "does not invent prices")
    for (symbol, value, footprint, model, cell_id), row in sorted(
            rows.items(), key=lambda kv: (kv[0][0], kv[1]["refdes"][0])):
        if symbol.startswith("block:"):
            shown_symbol, shown_value = "block", "cell:" + symbol.split(":", 1)[1]
        else:
            shown_symbol, shown_value = symbol, value
        writer.writerow([row["qty"], " ".join(sorted(row["refdes"])), shown_value, shown_symbol,
                         ";".join(sorted(row["cells"])), footprint,
                         model, row["cost"] if row["cost"] is not None else "",
                         ";".join(f"{k}={v}" for k, v in sorted(row["params"].items())),
                         "block instance" if symbol == "BLOCK" else ""])
    return header_note + "\n" + buffer.getvalue()


def export_nets_csv(document: dict, *, compiled: dict | None = None,
                    separator: str = ",") -> str:
    """Connectivity table: one row per pin, per cell, with the net it belongs to."""
    compiled = compiled or compile_hierarchy(document)
    project = compiled.get("project") or load_document(document)
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n", delimiter=separator)
    writer.writerow(["cell", "net", "part", "pin", "role", "kind", "labelled"])
    labelled = {f"{l.get('cell', 'root')}|{l.get('pin')}|{l.get('name')}" for l in project.labels}
    for entry in compiled["cells"]:
        cid = entry["id"]
        for net, members in sorted(entry["nets"].items()):
            for member in members:
                if member.startswith("port:"):
                    bit = member.split(":")[-1]
                    writer.writerow([entry["path"], net, "(port)", bit, "port",
                                     entry.get("block") or "root", "port"])
                    continue
                pid, _, pin = member.partition(":")
                label_ref, role, kind = pid, "?", ""
                try:
                    part = project.part(pid)
                    label_ref = part.ref or part.id
                    role = project.symbol_of(part).pin(pin).role
                    kind = SYMBOL_TO_ELEMENT.get(part.symbol, "")
                except TopologyError:
                    pass
                is_labelled = f"{cid}|{member}|{net}" in labelled
                writer.writerow([entry["path"], net, label_ref, pin, role, kind,
                                 "yes" if is_labelled else ""])
    return buffer.getvalue()


def export_netlist(document: dict, *, analysis: str = "dc", settings: dict | None = None,
                   flattened: bool = False) -> str:
    """The netlist text the engine solves, hierarchical by construction.

    ``flattened=True`` is refused rather than faked: the parser flattens *while building the
    circuit* (net renaming happens together with reference mangling), so a "flat netlist" written
    back out of the parser would be a second spelling of the design that no test could tie to the
    first.  The flattened *result* -- element names and their hierarchy paths -- is what
    :func:`kubara.engine.run` reports, and that is the honest place to read it.
    """
    compiled = compile_hierarchy(document, analysis=analysis, settings=settings)
    if flattened:
        raise TopologyError("a flattened netlist text export is not implemented: the compiler emits "
                            "hierarchical .subckt/X (verified equal to the flat hand-written netlist "
                            "by O-HIER-01 and the v0.9 equivalence cases); per-instance flattened "
                            "names are reported by kubara.engine.run() in 'hierarchy'")
    return compiled["netlist"]


# ---------------------------------------------------------------------------
# drawings
# ---------------------------------------------------------------------------
_SVG_STYLE = """<style>
 .wire{stroke:#1b2733;stroke-width:1.6;fill:none}
 .body{fill:#fff;stroke:#1b2733;stroke-width:1.6}
 .block{fill:#eef3f7;stroke:#0f6d54;stroke-width:1.8}
 .pin{stroke:#1b2733;stroke-width:1.2}
 .ref{font:11px system-ui,sans-serif;fill:#0b1a26}
 .val{font:9px system-ui,sans-serif;fill:#5b6b7a}
 .lbl{font:9px ui-monospace,monospace;fill:#0f6d54}
 .grid{stroke:#dfe7ee;stroke-width:.5}
</style>"""


def _cell_geometry(project, cell_id: str) -> dict:
    """Everything drawn: symbol boxes, pins, wires, labels, in design coordinates."""
    cell = project.cell(cell_id)
    shapes: list[dict] = []
    for part in project.cell_parts(cell_id):
        if part.symbol == "coupler":
            shapes.append({"kind": "note", "x": part.x, "y": part.y,
                           "text": f"{part.ref or part.id} {part.params.get('couple', '')} "
                                   f"k={part.params.get('k', part.value)}"})
            continue
        try:
            symbol = project.symbol_of(part)
        except TopologyError:
            continue
        x0, y0, x1, y1 = symbol.bbox
        x0, x1 = min(x0, 0), max(x1, 0)
        y0, y1 = min(y0, 0), max(y1, 0)
        # stage 3: the box rotates with the pins.  Before this, a rotated part drew a
        # pin field sticking out of an unrotated rectangle -- the SVG disagreed with the
        # netlist about what was where, which is exactly what an exporter must not do.
        turns = (int(part.rotation) // 90) % 4
        corners = [(x0, y0), (x1, y0), (x0, y1), (x1, y1)]
        for _ in range(turns):
            corners = [(-cy, cx) for cx, cy in corners]
        if part.mirror:
            corners = [(-cx, cy) for cx, cy in corners]
        left = min(cx for cx, _ in corners) + part.x
        right = max(cx for cx, _ in corners) + part.x
        top = min(cy for cy, _c in corners) + part.y
        bottom = max(cy for cy, _c in corners) + part.y
        coords = _pin_coordinates(part, project)
        shapes.append({"kind": "block" if part.is_block else "body",
                       "rect": (left, top, right, bottom),
                       "ref": part.ref or part.id, "value": part.value,
                       "pins": [{"name": name, "x": px, "y": py, "role": project.symbol_of(part)
                                 .pin(name.split(":")[-1]).role}
                                for name, (px, py) in sorted(coords.items())]})
    wires = [{"a": w.a, "b": w.b, "id": w.id} for w in project.wires if w.cell == cell_id]
    pin_xy = {}
    for shape in shapes:
        for pin in shape.get("pins", []):
            pin_xy[f"{shape['ref']}:{pin['name']}"] = (pin["x"], pin["y"])
    for part in project.cell_parts(cell_id):
        for name, (px, py) in _pin_coordinates(part, project).items():
            pin_xy[name] = (px, py)
    segments = [(pin_xy.get(w["a"]), pin_xy.get(w["b"]), w["id"]) for w in wires]
    labels = [{"pin": str(l.get("pin", "")), "name": str(l.get("name", "")),
               "at": pin_xy.get(str(l.get("pin", "")))}
              for l in project.labels if str(l.get("cell", "root")) == cell_id]
    ports = []
    for port in cell.ports:
        ports.append({"name": port.name, "direction": port.direction, "kind": port.kind,
                      "width": port.width,
                      "at": pin_xy.get(f"port:{cell_id}:{port.name}")})
    return {"shapes": shapes, "segments": segments, "labels": labels, "ports": ports,
            "path": project.path_of(cell_id), "box": cell_extents(project, cell_id)}


def export_svg(document: dict, *, cell: str | None = None, scale: float = 2.0) -> str:
    """One SVG page per cell (or a single cell), drawn from design coordinates."""
    project = load_document(document)
    materialise_block_symbols(project)
    cell_ids = [cell] if cell else [c.id for c in project.cells]
    pages = []
    for index, cell_id in enumerate(cell_ids):
        geometry = _cell_geometry(project, cell_id)
        x0, y0, x1, y1 = geometry["box"]
        width, height = int((x1 - x0) * scale), int((y1 - y0) * scale)
        parts = [f'<g id="cell-{index}" transform="translate({-x0 * scale},{y1 * scale}) '
                 f'scale({scale},{-scale})">',
                 f'<title>{_xml(geometry["path"])}</title>']
        for shape in geometry["shapes"]:
            if shape["kind"] == "note":          # coupling statements have no body
                nx, ny = shape["x"], shape["y"]
                parts.append(f'<text class="lbl" x="{nx}" y="{ny}" '
                             f'transform="scale(1,-1) translate(0,{-ny})">{_xml(shape["text"])}</text>')
                continue
            left, top, right, bottom = shape["rect"]
            parts.append(f'<rect class="{shape["kind"]}" x="{left}" y="{top}" '
                         f'width="{max(right - left, 1)}" height="{max(bottom - top, 1)}"/>')
            parts.append(f'<text class="ref" x="{left}" y="{bottom + 14}" '
                         f'transform="scale(1,-1) translate(0,{-(bottom + 14)})">'
                         f'{_xml(shape["ref"])}</text>')
            if shape.get("value"):
                parts.append(f'<text class="val" x="{left}" y="{top - 6}" '
                             f'transform="scale(1,-1) translate(0,{-(top - 6)})">'
                             f'{_xml(shape["value"])}</text>')
            for pin in shape["pins"]:
                parts.append(f'<circle class="pin" cx="{pin["x"]}" cy="{pin["y"]}" r="1.6"/>')
        for a, b, wire_id in geometry["segments"]:
            if not a or not b:
                continue
            parts.append(f'<line class="wire" x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}"/>')
        for label in geometry["labels"]:
            if not label["at"]:
                continue
            px, py = label["at"]
            parts.append(f'<text class="lbl" x="{px + 3}" y="{py - 3}" '
                         f'transform="scale(1,-1) translate(0,{-(py - 3)})">'
                         f'{_xml(label["name"])}</text>')
        parts.append("</g>")
        pages.append((cell_id, geometry, width, height, parts))
    total_h = sum(max(p[2], 60) + 34 for p in pages)
    total_w = max([p[2] for p in pages] + [400])
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" height="{total_h}" '
           f'viewBox="0 0 {total_w} {total_h}" role="img" '
           f'aria-label="Kubara schematic: {_xml(project.name)}">', _SVG_STYLE]
    y = 0
    for cell_id, geometry, width, height, parts in pages:
        out.append(f'<g transform="translate(0,{y})">')
        out.append(f'<rect x="0" y="0" width="{width}" height="{height + 34}" fill="#fbfdfe" '
                   f'stroke="#c8d4de"/>')
        out.append(f'<text x="8" y="20" font-family="system-ui" font-size="13" fill="#0b1a26">'
                   f'{_xml(geometry["path"])}  ({len(geometry["shapes"])} parts)</text>')
        out.extend(parts)
        out.append("</g>")
        y += height + 34
    out.append("</svg>")
    return "\n".join(out)


def _xml(text: str) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


# ---------------------------------------------------------------------------
# PDF (written directly: the core stays standard-library only)
# ---------------------------------------------------------------------------
PAGE_W, PAGE_H = 841.89, 595.28          # A4 landscape, points
MARGIN = 36.0


def _pdf_escape(text: str) -> str:
    out = []
    for char in str(text):
        if char in "()\\":
            out.append("\\" + char)
        elif 32 <= ord(char) < 127:
            out.append(char)
        else:
            out.append(" " if char.isspace() else "?")
    return "".join(out)


def _stream_for_cell(geometry: dict, title: str) -> str:
    """One page's content stream: the cell drawn into the printable area, y-up."""
    x0, y0, x1, y1 = geometry["box"]
    width, height = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
    k = min((PAGE_W - 2 * MARGIN) / width, (PAGE_H - 2 * MARGIN - 20) / height)
    ox = MARGIN + ((PAGE_W - 2 * MARGIN) - width * k) / 2 - x0 * k
    oy = MARGIN + 20 + ((PAGE_H - 2 * MARGIN - 20) - height * k) / 2 + y1 * k

    def X(value: float) -> float:
        return round(ox + value * k, 3)

    def Y(value: float) -> float:
        return round(oy - value * k, 3)

    ops = ["BT /F2 12 Tf 36 560 Td (%s) Tj ET" % _pdf_escape(title),
           "BT /F1 9 Tf 36 546 Td (Kubara Circuits v0.9 -- schematic export, design units) Tj ET",
           "0.10 0.15 0.20 RG 0.10 0.15 0.20 rg"]
    for shape in geometry["shapes"]:
        if shape["kind"] == "note":
            continue                              # drawn as text below
        left, top, right, bottom = shape["rect"]
        lw, lh = max((right - left) * k, 2.0), max(abs(bottom - top) * k, 2.0)
        style = "0.06 0.42 0.33" if shape["kind"] == "block" else "0.10 0.15 0.20"
        ops.append(f"{style} RG {X(left):.3f} {Y(bottom):.3f} {lw:.3f} {lh:.3f} re S")
        ops.append(f"BT /F1 8 Tf {X(left):.3f} {Y(bottom) - 10:.3f} Td "
                   f"({_pdf_escape(shape['ref'])}) Tj ET")
        if shape.get("value"):
            ops.append(f"BT /F1 7 Tf {X(left):.3f} {Y(top) + 10:.3f} Td "
                       f"({_pdf_escape(shape['value'])}) Tj ET")
        for pin in shape["pins"]:
            ops.append(f"0.10 0.15 0.20 rg {X(pin['x']) - 1:.3f} {Y(pin['y']) - 1:.3f} 2 2 re f "
                       f"0.10 0.15 0.20 rg")
    ops.append("0.10 0.15 0.20 RG")
    for a, b, _wire_id in geometry["segments"]:
        if not a or not b:
            continue
        ops.append(f"{X(a[0]):.3f} {Y(a[1]):.3f} m {X(b[0]):.3f} {Y(b[1]):.3f} l S")
    for label in geometry["labels"]:
        if not label["at"]:
            continue
        px, py = label["at"]
        ops.append(f"0.06 0.42 0.33 rg BT /F3 7 Tf {X(px) + 3:.3f} {Y(py) + 3:.3f} Td "
                   f"({_pdf_escape(label['name'])}) Tj ET")
    for note in [s for s in geometry["shapes"] if s.get("kind") == "note"]:
        ops.append(f"BT /F1 7 Tf {X(note['x']):.3f} {Y(note['y']):.3f} Td "
                   f"({_pdf_escape(note.get('text', ''))}) Tj ET")
    return "\n".join(ops) + "\n"


def export_pdf(document: dict, *, cell: str | None = None) -> bytes:
    """One PDF page per cell, drawn from the same geometry as the SVG (never a screenshot)."""
    project = load_document(document)
    materialise_block_symbols(project)
    cell_ids = [cell] if cell else [c.id for c in project.cells]
    pages = []
    for cid in cell_ids:
        geometry = _cell_geometry(project, cid)
        pages.append((_stream_for_cell(geometry, f"{project.name} -- {geometry['path']}"),
                      geometry))

    #: slots 1 and 2 are reserved so /Root and /Pages have known object numbers before the
    #: page tree exists; leaving either unpatched would ship a PDF whose trailer points at
    #: an empty object, which is the failure mode a viewer reports as "file is damaged".
    objects: list[bytes] = [b"", b""]

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)                     # object number (1-based)

    catalog_number = 1
    pages_number = 2
    font_numbers = {}
    for i, name in enumerate(("F1", "F2", "F3"), start=3):
        encoding = b"/Encoding /MacRomanEncoding" if name == "F1" else b""
        base = {"F1": "Helvetica", "F2": "Helvetica-Bold", "F3": "Helvetica-Oblique"}[name]
        font_numbers[name] = add(f"<< /Type /Font /Subtype /Type1 /BaseFont /{base} "
                                 f"{encoding.decode() if encoding else ''}>>".encode("ascii"))
    page_refs: list[str] = []
    streams: list[bytes] = []
    for content, geometry in pages:
        page_number = add(b"")                                   # placeholder: needs content ref
        data = content.encode("latin-1", "replace")
        content_number = add(b"<< /Length %d >>\nstream\n%sendstream" % (len(data), data))
        streams.append(data)
        objects[page_number - 1] = (
            f"<< /Type /Page /Parent {pages_number} 0 R /MediaBox [0 0 {PAGE_W} {PAGE_H}] "
            f"/Resources << /Font << /F1 {font_numbers['F1']} 0 R /F2 {font_numbers['F2']} 0 R "
            f"/F3 {font_numbers['F3']} 0 R >> >> /Contents {content_number} 0 R >>").encode("ascii")
        page_refs.append(f"{page_number} 0 R")
    objects[pages_number - 1] = ("<< /Type /Pages /Kids [%s] /Count %d >>"
                                 % (" ".join(page_refs), len(page_refs))).encode("ascii")
    objects[catalog_number - 1] = f"<< /Type /Catalog /Pages {pages_number} 0 R >>".encode("ascii")
    if any(not payload for payload in objects):
        raise TopologyError("internal export error: a PDF object was never filled in")

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = []
    for number, payload in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode("ascii") + payload + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode("ascii")
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += b"%010d 00000 n \n" % offset
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_number} 0 R >>\n"
            f"startxref\n{xref_at}\n%%EOF\n").encode("ascii")
    return bytes(out)
