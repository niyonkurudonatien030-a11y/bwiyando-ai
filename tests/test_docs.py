"""Run with: python tests/test_docs.py     (Inyandiko: what a person did not change must come back unchanged)"""
import io
import os
import re
import struct
import sys
import zipfile
import zlib

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "apps", "inyandiko")]
import docs  # noqa: E402
import filemaker  # noqa: E402
from bs4 import BeautifulSoup  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"".join(struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d)) for k, d in (
    (b"IHDR", struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)), (b"IDAT", zlib.compress(b"\0" + b"\x12\x78\x3f" * 2 + b"\0" + b"\xe8\xb2\x1a" * 2)), (b"IEND", b"")))


def page(html, edit=None):
    """What the browser sends for this page. edit: {number of the block: new html}"""
    out = []
    for n, b in enumerate(x for x in BeautifulSoup(html, "html.parser").children if x.name):
        k = int(b["data-k"]) if b.get("data-k") else None
        o = {"k": k, "same": k is not None and n not in (edit or {}), "tag": b.name, "list": b.get("data-list", ""), "depth": int(b.get("data-depth", 0)),
             "start": int(b["data-start"]) if b.get("data-start") else None, "align": docs.css_of(b).get("text-align", ""), "html": (edit or {}).get(n, b.decode_contents())}
        if "keep" in (b.get("class") or []):
            o["type"] = "keep"
        if b.name == "table":
            o["type"] = "table"
            o["rows"] = [{"r": int(r["data-r"]) if r.get("data-r") else None, "cells": [{"c": int(c["data-c"]) if c.get("data-c") else None, "same": True, "html": c.decode_contents()} for c in r("td")]} for r in b("tr")]
        out.append(o)
    return out


def word():
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.shared import Inches, Pt, RGBColor
    d = Document()
    d.sections[0].header.paragraphs[0].text = "University of Rwanda"
    d.add_heading("Raporo", 1)
    p = d.add_paragraph("Muraho ")
    r = p.add_run("mwese")
    r.bold, r.font.size, r.font.color.rgb, r.font.name = True, Pt(14), RGBColor(0xC8, 0x32, 0x1F), "Georgia"
    p.paragraph_format.space_after = Pt(33)
    d.add_paragraph("one", style="List Bullet")
    d.add_paragraph("first", style="List Number")
    d.add_paragraph("second", style="List Number")
    d.add_paragraph().add_run().add_picture(io.BytesIO(PNG), width=Inches(1))
    t = d.add_table(2, 2, style="Table Grid")
    for i, c in enumerate(c for r in t.rows for c in r.cells):
        c.text = f"cell {i}"
    p = d.add_paragraph("Page ")
    f = OxmlElement("w:fldSimple")
    f.set(docs.W + "instr", "PAGE")
    p._p.append(f)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def body(data):
    from docx import Document
    from lxml import etree
    return [etree.tostring(x) for x in Document(io.BytesIO(data)).element.body]


def test_word():
    from docx import Document
    a = word()
    html = docs.open_docx(a)["html"]
    assert "<h1" in html and 'data-list="ul"' in html and 'data-list="ol"' in html and 'data-d="0"' in html and 'class="keep"' in html, html
    assert "color:#c8321f" in html and "font-size:14pt" in html and "font-family:Georgia" in html
    assert body(docs.save_docx(a, page(html))) == body(a), "an unchanged file stays the same, block by block"
    n = page(html)
    x = docs.save_docx(a, page(html, {1: 'Muraho <b>neza</b> <i>cyane</i><span style="background-color: rgb(255, 255, 0);"> &amp; murakoze</span>'}))
    d = Document(io.BytesIO(x))
    p = d.paragraphs[1]
    assert p.text == "Muraho neza cyane & murakoze" and p.runs[1].bold and p.runs[3].italic and p.paragraph_format.space_after.pt == 33, [r.text for r in p.runs]
    assert d.sections[0].header.paragraphs[0].text == "University of Rwanda"
    same = [i for i, (q, w) in enumerate(zip(body(a), body(x))) if q != w]
    assert same == [1], same
    # New blocks, a table with one more row and one changed cell, a new picture
    t = next(b for b in n if b.get("type") == "table")
    t["same"] = False
    t["rows"][0]["cells"][1] = {"c": 1, "same": False, "html": "<p>new <b>words</b></p>"}
    t["rows"].append({"r": 1, "cells": [{"c": 0, "html": "<p>x</p>"}, {"c": 1, "html": "y<br>z"}]})
    src = "data:image/png;base64," + __import__("base64").b64encode(PNG).decode()
    n += [{"tag": "h2", "html": "Extra"}, {"tag": "p", "list": "ol", "html": "a"}, {"tag": "p", "list": "ol", "html": "b"}, {"tag": "p", "html": f'<img src="{src}" width="90">', "align": "center"},
          {"type": "table", "rows": [{"cells": [{"html": "<p>1</p>"}, {"html": "2"}]}]}]
    d = Document(io.BytesIO(docs.save_docx(a, n)))
    assert [[c.text for c in r.cells] for r in d.tables[0].rows] == [["cell 0", "new words"], ["cell 2", "cell 3"], ["x", "y\nz"]], [[c.text for c in r.cells] for r in d.tables[0].rows]
    assert [p.text for p in d.paragraphs if p.text][-3:] == ["Extra", "1.\ta", "2.\tb"] and len(d.inline_shapes) == 2 and d.tables[1].cell(0, 1).text == "2"
    # A file that the chat made: typed numbers count again after a line is added
    m = filemaker.make_docx("# T\n\n1. a\n2. b\n3. c\n")
    b = page(docs.open_docx(m)["html"])
    assert [x["list"] for x in b] == ["", "ol", "ol", "ol"]
    b.insert(2, {"k": 1, "same": False, "tag": "p", "list": "ol", "depth": 0, "html": "new"})
    assert [p.text for p in Document(io.BytesIO(docs.save_docx(m, b))).paragraphs][1:] == ["1.\ta", "2.\tnew", "3.\tb", "4.\tc"]
    # Scripts and foreign addresses never pass
    d = Document(io.BytesIO(docs.save_docx(b"", [{"tag": "p", "html": '<a href="javascript:x()">k</a><script>1</script><img src="https://x.rw/a.png">'}])))
    assert d.paragraphs[0].text == "k" and not [r for r in d.part.rels.values() if r.is_external]
    pdf = docs.to_pdf(page(html), "T", a)
    from pypdf import PdfReader
    r = PdfReader(io.BytesIO(pdf))
    assert "mwese" in r.pages[0].extract_text() and len(r.pages[0].images) == 1 and "cell 3" in r.pages[0].extract_text()


def test_markdown():
    md = "# Title\n\nSome **bold** and *slanted* words, [here](https://ur.ac.rw).\n\n- a\n- b\n   - c\n\n1. x\n2. y\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n> said\n"
    assert docs.to_markdown(page(docs.from_markdown(md))) == md, docs.to_markdown(page(docs.from_markdown(md)))
    made = filemaker.make_pdf("# Amata\n\nThis is the first long sentence of a paragraph that needs more than one single line on the paper to be complete, and here it ends.\n\n- point\n")
    html = docs.from_pdf("a.pdf", made)
    assert "Amata</p>" in html and "complete, and here it ends.</p>" in html, html


def test_excel():
    from openpyxl import Workbook, load_workbook
    from openpyxl.chart import BarChart, Reference
    from openpyxl.styles import Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = "Amata & co"
    for r in (["Day", "Litres", "Price"], ["Mon", 12, 400], ["Tue", 15.5, 400]):
        ws.append(r)
    ws["D2"] = "=B2*C2"
    ws["B2"].font, ws["B2"].fill, ws["B2"].number_format = Font(bold=True, color="FF0000"), PatternFill("solid", fgColor="FFF2CC"), "0.00"
    ws["A5"] = __import__("datetime").date(2026, 12, 28)
    ch = BarChart()
    ch.add_data(Reference(ws, min_col=2, min_row=1, max_row=3), titles_from_data=True)
    ws.add_chart(ch, "F2")
    wb.create_sheet("Two")["A1"] = "='Amata & co'!D2"
    b = io.BytesIO()
    wb.save(b)
    a = b.getvalue()
    j = docs.open_file("x.xlsx", a)
    c, look = j["sheets"][0]["cells"], j["looks"]
    assert c["B2"]["v"] == 12 and look[c["B2"]["s"]] == {"n": "0.00", "b": True, "c": "FF0000", "f": "FFF2CC"} and c["D2"]["v"] == "=B2*C2" and c["A5"]["v"] == 46384, c
    out = docs.save_xlsx(a, [{"name": "Amata & co", "edits": {"B2": 20, "B9": "new <x>", "AA1": {"text": "=no"}, "A3": None, "D3": "=B3*C3", "E1": True}, "calc": {"D2": 8000, "D3": 6200}}, {"name": "Two", "edits": {}, "calc": {"A1": 8000}}])
    z, y = zipfile.ZipFile(io.BytesIO(a)), zipfile.ZipFile(io.BytesIO(out))
    changed = [n for n in z.namelist() if z.read(n) != y.read(n)]
    assert set(changed) <= {"xl/workbook.xml", "xl/worksheets/sheet1.xml", "xl/worksheets/sheet2.xml"} and "xl/charts/chart1.xml" in y.namelist(), changed
    w, v = load_workbook(io.BytesIO(out)), load_workbook(io.BytesIO(out), data_only=True)
    s = w["Amata & co"]
    assert (s["B2"].value, s["B2"].font.b, s["B2"].number_format, s["B9"].value, s["A3"].value, s["D3"].value, s["E1"].value) == (20, True, "0.00", "new <x>", None, "=B3*C3", True)
    assert s["AA1"].value == "=no" and s["AA1"].data_type == "s" or s["AA1"].data_type == "inlineStr", s["AA1"].data_type
    assert v["Amata & co"]["D2"].value == 8000 and v["Two"]["A1"].value == 8000 and w.calculation.fullCalcOnLoad
    # Borrowed (shared) formulas survive a change of the first one
    x = zipfile.ZipFile(io.BytesIO(a))
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as o:
        for n in x.namelist():
            t = x.read(n)
            if n.endswith("sheet1.xml"):
                t = re.sub(rb'<c r="D2"[^>]*>.*?</c>', b'<c r="D2"><f t="shared" ref="D2:D3" si="0">B2*C2</f></c>', t)
                t = re.sub(rb'(<c r="C3"[^>]*>.*?</c>)', rb'\1<c r="D3"><f t="shared" si="0"/></c>', t)
            o.writestr(n, t)
    out = docs.save_xlsx(b.getvalue(), [{"name": "Amata & co", "edits": {"D2": 1}}])
    s = load_workbook(io.BytesIO(out))["Amata & co"]
    assert (s["D2"].value, s["D3"].value) == (1, "=B3*C3"), (s["D2"].value, s["D3"].value)
    # CSV
    j = docs.open_file("a.csv", "izina;umubare\nAna;007\nBen;3.5\n".encode())
    assert j["mark"] == ";" and j["sheets"][0]["cells"]["B2"]["v"] == "007" and j["sheets"][0]["cells"]["B3"]["v"] == 3.5
    assert docs.save_grid([["a", 1.5], [None, "x;y"]], "csv", ";").decode("utf-8-sig") == 'a;1.5\r\n;"x;y"\r\n'


def test_slides():
    from pptx import Presentation
    a = filemaker.make_pptx("# Bwiyando\n\n## Plan\n- **one** two\n- three\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\nNotes: say hello\n")
    j = docs.open_file("a.pptx", a)
    s = j["slides"][1]
    text, table = s["shapes"][1], s["shapes"][2]
    assert j["slides"][0]["bg"] == "12783F" and [p["t"] for p in text["p"]] == ["• one two", "• three"] and s["notes"] == "say hello"
    out = docs.save_pptx(a, [{"slide": 1, "id": text["id"], "lines": ["• one two", "• four", "• five"]}, {"slide": 1, "id": table["id"], "row": 1, "col": 1, "lines": ["9"]}, {"slide": 1, "notes": "bye"}])
    p = Presentation(io.BytesIO(out)).slides[1]
    tf = p.shapes[1].text_frame
    assert [x.text for x in tf.paragraphs] == ["• one two", "• four", "• five"] and tf.paragraphs[0].runs[1].font.bold and tf.paragraphs[2].runs[0].font.size == tf.paragraphs[1].runs[0].font.size
    assert p.shapes[2].table.cell(1, 1).text == "9" and p.notes_slide.notes_text_frame.text == "bye"


def test_refusals():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("big", b"0" * 160_000_000)
    for name, data in (("a.docx", b"no"), ("a.xls", b"\xd0\xcf"), ("a.docx", b.getvalue()), ("a.xlsx", filemaker.make_docx("a"))):
        try:
            docs.open_file(name, data)
        except ValueError:
            continue
        raise AssertionError(name)


for f in (test_word, test_markdown, test_excel, test_slides, test_refusals):
    f()
print("Documents: all checks passed.")
