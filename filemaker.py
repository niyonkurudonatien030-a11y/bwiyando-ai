"""Makes and reads files. Document libraries load only when they are needed."""
import csv
import io
import json
import mimetypes
import os
import re
import struct
import wave
import zipfile
from array import array
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
GREEN, GOLD, INK = "12783F", "E8B21A", "17251E"
OFFICE = {"docx", "pdf", "pptx", "xlsx"}
BINARY = {"mp4", "mov", "avi", "mkv", "mp3", "jpg", "jpeg", "png", "gif", "webp", "exe", "apk", "doc", "xls", "ppt",
          "psd", "dwg", "iso", "ttf", "woff", "woff2", "7z", "rar", "gz", "tar", "zip", "wav", "mid", "midi"}
MIME = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "pdf": "application/pdf", "md": "text/markdown", "svg": "image/svg+xml", "json": "application/json",
    "mid": "audio/midi", "wav": "audio/wav", "mp3": "audio/mpeg", "m4a": "audio/mp4", "ogg": "audio/ogg",
    "mp4": "video/mp4", "webm": "video/webm", "mov": "video/quicktime", "zip": "application/zip", "html": "text/html", "csv": "text/csv",
}


def ext_of(name):
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def mime_of(name):
    return MIME.get(ext_of(name)) or mimetypes.guess_type(name)[0] or "text/plain"


def clean_name(name, default="file.txt"):
    name = re.sub(r'[\x00-\x1f\\/:*?"<>|]+', "-", os.path.basename(str(name or "").replace("\\", "/"))).strip(". ")
    return name[-120:] or default


# ---------- a small Markdown reader shared by Word, PDF and PowerPoint ----------

def blocks(md):
    """Markdown -> [(kind, value)]: h(level,text) p ul ol(items of (depth,text)) table code quote hr"""
    lines = md.replace("\r", "").split("\n")
    out, i = [], 0
    item = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
    special = re.compile(r"^\s*(#{1,6}\s|```|>|([-*+]|\d+[.)])\s|(-{3,}|\*{3,}|_{3,})\s*$|\|)")
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
        elif ln.strip().startswith("```"):
            i += 1
            buf = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append(("code", "\n".join(buf)))
        elif re.match(r"^\s*(-{3,}|\*{3,}|_{3,})\s*$", ln):
            out.append(("hr", None))
            i += 1
        elif m := re.match(r"^\s*(#{1,6})\s+(.*?)\s*#*$", ln):
            out.append(("h", (len(m.group(1)), m.group(2))))
            i += 1
        elif ln.strip().startswith("|"):
            table = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", lines[i].strip().strip("|"))]
                if not all(re.fullmatch(r":?-+:?", c or "-") for c in cells):
                    table.append(cells)
                i += 1
            if table:
                w = max(map(len, table))
                out.append(("table", [r + [""] * (w - len(r)) for r in table]))
        elif ln.strip().startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip("> "))
                i += 1
            out.append(("quote", " ".join(buf)))
        elif m := item.match(ln):
            kind, items = ("ol" if m.group(2)[0].isdigit() else "ul"), []
            while i < len(lines):
                m = item.match(lines[i])
                if m:
                    depth = min(len(m.group(1).expandtabs(4)) // 2, 3)
                    if depth == 0 and items and ("ol" if m.group(2)[0].isdigit() else "ul") != kind:
                        break
                    items.append((depth, m.group(3)))
                elif lines[i].strip() and lines[i].startswith("  ") and items:
                    items[-1] = (items[-1][0], items[-1][1] + " " + lines[i].strip())
                else:
                    break
                i += 1
            out.append((kind, items))
        else:
            buf = [ln.strip()]
            i += 1
            while i < len(lines) and lines[i].strip() and not special.match(lines[i]):
                buf.append(lines[i].strip())
                i += 1
            out.append(("p", " ".join(buf)))
    return out


INLINE = re.compile(r"\*\*(.+?)\*\*|__(.+?)__|(?<![\w*])\*([^*\s][^*]*?)\*(?!\w)|`([^`]+)`|!?\[([^\]]*)\]\((\S+?)\)")


def runs(text):
    """Inline Markdown -> [(text, style, url)], style in '', 'b', 'i', 'c', 'a'"""
    out, pos = [], 0
    for m in INLINE.finditer(text):
        if m.start() > pos:
            out.append((text[pos:m.start()], "", None))
        b = m.group(1) or m.group(2)
        if b:
            out.append((b, "b", None))
        elif m.group(3):
            out.append((m.group(3), "i", None))
        elif m.group(4):
            out.append((m.group(4), "c", None))
        else:
            out.append((m.group(5) or m.group(6), "a", m.group(6)))
        pos = m.end()
    if pos < len(text):
        out.append((text[pos:], "", None))
    return out


def plain(text):
    return "".join(r[0] for r in runs(text))


# ---------- writers ----------

def make_docx(md):
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor

    d = Document()
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(11)
    for n in range(1, 5):
        f = d.styles[f"Heading {n}"].font
        f.name, f.color.rgb = "Calibri", RGBColor.from_string(GREEN if n < 3 else INK)

    def write(p, text, bold=False):
        for t, s, url in runs(text):
            r = p.add_run(t)
            r.bold = True if bold or s == "b" else None
            r.italic = True if s == "i" else None
            if s == "c":
                r.font.name = "Consolas"
            if s == "a":
                r.font.color.rgb = RGBColor(0x1F, 0x5F, 0xBF)
                r.font.underline = True
                if url.startswith("http"):
                    link = OxmlElement("w:hyperlink")
                    link.set(qn("r:id"), p.part.relate_to(
                        url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True))
                    p._p.remove(r._r)
                    link.append(r._r)
                    p._p.append(link)

    for kind, v in blocks(md):
        if kind == "h":
            write(d.add_heading(level=min(v[0], 4)), v[1])
        elif kind == "p":
            write(d.add_paragraph(), v)
        elif kind == "quote":
            write(d.add_paragraph(style="Intense Quote"), v)
        elif kind == "ul":
            for depth, t in v:
                write(d.add_paragraph(style="List Bullet" + (f" {depth + 1}" if 0 < depth < 3 else "")), t)
        elif kind == "ol":
            # Numbers are typed so that every list starts again at 1.
            count = {}
            for depth, t in v:
                count[depth] = count.get(depth, 0) + 1
                for deeper in [x for x in count if x > depth]:
                    del count[deeper]
                p = d.add_paragraph()
                p.paragraph_format.left_indent = Pt(24 * (depth + 1))
                p.paragraph_format.first_line_indent = Pt(-20)
                p.paragraph_format.space_after = Pt(3)
                p.paragraph_format.tab_stops.add_tab_stop(Pt(24 * (depth + 1)))
                p.add_run(f"{count[depth]}.\t")
                write(p, t)
        elif kind == "code":
            r = d.add_paragraph().add_run(v)
            r.font.name, r.font.size = "Consolas", Pt(9.5)
        elif kind == "hr":
            d.add_paragraph("_" * 60)
        elif kind == "table":
            t = d.add_table(rows=len(v), cols=len(v[0]), style="Table Grid")
            for y, row in enumerate(v):
                for x, cell in enumerate(row):
                    write(t.cell(y, x).paragraphs[0], cell, bold=y == 0)
            d.add_paragraph()
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def make_pdf(md, title=""):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import HRFlowable, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle

    if "Body" not in pdfmetrics.getRegisteredFontNames():
        for name, f in (("Body", "DejaVuSans"), ("Body-B", "DejaVuSans-Bold"), ("Body-I", "DejaVuSans-Oblique"),
                        ("Mono", "DejaVuSansMono")):
            pdfmetrics.registerFont(TTFont(name, os.path.join(HERE, "fonts", f + ".ttf")))
        pdfmetrics.registerFontFamily("Body", normal="Body", bold="Body-B", italic="Body-I", boldItalic="Body-B")
    green, ink = colors.HexColor("#" + GREEN), colors.HexColor("#" + INK)
    body = ParagraphStyle("b", fontName="Body", fontSize=10, leading=15.5, textColor=ink, spaceAfter=7)
    cellst = ParagraphStyle("c", parent=body, fontSize=8.8, leading=12.5, spaceAfter=0)
    headst = ParagraphStyle("ch", parent=cellst, fontName="Body-B", textColor=colors.white)
    code = ParagraphStyle("k", fontName="Mono", fontSize=8, leading=11, backColor=colors.HexColor("#F1F4F2"),
                          borderPadding=7, spaceBefore=6, spaceAfter=13, textColor=ink)
    quote = ParagraphStyle("q", parent=body, leftIndent=14, fontName="Body-I")
    sizes = {1: 20, 2: 14.5, 3: 12}

    def rich(text):
        out = []
        for t, s, url in runs(text):
            t = escape(t)
            out.append({"b": f"<b>{t}</b>", "i": f"<i>{t}</i>", "c": f'<font face="Mono">{t}</font>',
                        "a": f'<a href="{escape(url or "", True)}" color="#1F5FBF"><u>{t}</u></a>'}.get(s, t))
        return "".join(out)

    story, width = [], A4[0] - 110
    for kind, v in blocks(md):
        if kind == "h":
            sz = sizes.get(v[0], 10.5)
            st = ParagraphStyle("h", fontName="Body-B", fontSize=sz, leading=sz * 1.3, textColor=green if v[0] < 3 else ink,
                                spaceBefore=sz * 0.7, spaceAfter=sz * 0.4, keepWithNext=1)
            story.append(Paragraph(rich(v[1]), st))
        elif kind == "p":
            story.append(Paragraph(rich(v), body))
        elif kind == "quote":
            story.append(Paragraph(rich(v), quote))
        elif kind in ("ul", "ol"):
            count = {}
            for depth, t in v:
                count[depth] = count.get(depth, 0) + 1
                for deeper in [x for x in count if x > depth]:
                    del count[deeper]
                mark = f"{count[depth]}." if kind == "ol" else "•"
                ind = 20 + 16 * depth
                story.append(Paragraph(rich(t), ParagraphStyle("li", parent=body, leftIndent=ind, bulletIndent=ind - 17,
                                                              spaceAfter=3), bulletText=mark))
            story.append(Spacer(1, 5))
        elif kind == "code":
            wrapped = "\n".join(l[i:i + 95] for l in v.expandtabs(4).split("\n") for i in range(0, max(len(l), 1), 95))
            story.append(Preformatted(wrapped, code))
        elif kind == "hr":
            story.append(HRFlowable(width="100%", color=colors.HexColor("#C9D3CD"), spaceBefore=6, spaceAfter=10))
        elif kind == "table":
            data = [[Paragraph(rich(c), headst if y == 0 else cellst) for c in row] for y, row in enumerate(v)]
            weight = [min(max(len(plain(r[x])) for r in v), 40) + 6 for x in range(len(v[0]))]
            tb = Table(data, colWidths=[width * w / sum(weight) for w in weight], repeatRows=1)
            tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), green), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#C9D3CD")),
                                    ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
            story += [Spacer(1, 4), tb, Spacer(1, 11)]

    def foot(c, doc):
        c.setFont("Body", 8)
        c.setFillColor(colors.HexColor("#6B7A72"))
        c.drawRightString(A4[0] - 55, 30, str(doc.page))

    b = io.BytesIO()
    SimpleDocTemplate(b, pagesize=A4, leftMargin=55, rightMargin=55, topMargin=55, bottomMargin=55,
                      title=title).build(story or [Paragraph(" ", body)], onFirstPage=foot, onLaterPages=foot)
    return b.getvalue()


def make_pptx(md):
    """'# Title' makes the cover; each '## Heading' makes a slide; 'Notes:' lines become speaker notes."""
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Inches, Pt

    slides, cur = [], None
    for kind, v in blocks(md):
        if kind == "h" and v[0] <= 2:
            cur = {"title": plain(v[1]), "cover": v[0] == 1 and not slides, "body": [], "table": None, "notes": []}
            slides.append(cur)
        elif kind == "hr":
            continue
        else:
            if cur is None:
                cur = {"title": "", "cover": False, "body": [], "table": None, "notes": []}
                slides.append(cur)
            if kind == "table":
                cur["table"] = v
            elif kind in ("ul", "ol"):
                n = 0
                for d, t in v:
                    n += d == 0
                    cur["body"].append((d, f"{n}. {t}" if kind == "ol" and d == 0 else ("• " if d == 0 else "– ") + t))
            elif kind == "p" and v.lower().startswith("notes:"):
                cur["notes"].append(plain(v[6:].strip()))
            else:
                cur["body"].append((0, v[1] if kind == "h" else v))
    p = Presentation()
    p.slide_width, p.slide_height = Inches(13.333), Inches(7.5)
    rgb = RGBColor.from_string

    def put(tf, items, size, color):
        tf.word_wrap = True
        for i, (depth, t) in enumerate(items):
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            para.space_after = Pt(size * 0.45)
            for txt, s, _ in runs(("    " * depth) + t):
                r = para.add_run()
                r.text, r.font.size, r.font.name = txt, Pt(size - 3 * bool(depth)), "Calibri"
                r.font.bold, r.font.italic, r.font.color.rgb = s == "b", s == "i", rgb(color)

    for s in slides or [{"title": "", "cover": False, "body": [], "table": None, "notes": []}]:
        sl = p.slides.add_slide(p.slide_layouts[5])
        if s["cover"]:
            sl.background.fill.solid()
            sl.background.fill.fore_color.rgb = rgb(GREEN)
        t = sl.shapes.title
        t.left, t.width = Inches(0.8), Inches(11.7)
        t.top, t.height = (Inches(2.3), Inches(1.7)) if s["cover"] else (Inches(0.45), Inches(1.1))
        t.text_frame.word_wrap = True
        t.text_frame.text = s["title"]
        para = t.text_frame.paragraphs[0]
        para.alignment = 1
        para.font.size, para.font.bold, para.font.name = Pt(44 if s["cover"] else 30), True, "Calibri"
        para.font.color.rgb = rgb("FFFFFF" if s["cover"] else GREEN)
        top = 4.1 if s["cover"] else 1.7
        if s["body"]:
            box = sl.shapes.add_textbox(Inches(0.8), Inches(top), Inches(11.7), Inches(1.4 if s["table"] else 5.2))
            chars = sum(len(b[1]) + 40 for b in s["body"])
            size = 22 if s["cover"] else 22 if chars < 550 else 18 if chars < 900 else 14
            put(box.text_frame, s["body"], size, "FFFFFF" if s["cover"] else INK)
            if s["table"]:
                top += 0.55 * len(s["body"]) + 0.2
        if s["table"]:
            v = s["table"]
            tb = sl.shapes.add_table(len(v), len(v[0]), Inches(0.8), Inches(top), Inches(11.7), Inches(0.42 * len(v))).table
            for y, row in enumerate(v):
                for x, c in enumerate(row):
                    cell = tb.cell(y, x)
                    cell.text = plain(c)
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = rgb(GREEN if y == 0 else "FFFFFF" if y % 2 else "F1F4F2")
                    f = cell.text_frame.paragraphs[0].font
                    f.size, f.bold, f.color.rgb = Pt(14), y == 0, rgb("FFFFFF" if y == 0 else INK)
        if s["notes"]:
            sl.notes_slide.notes_text_frame.text = "\n".join(s["notes"])
    b = io.BytesIO()
    p.save(b)
    return b.getvalue()


def _number(s):
    s = s.strip()
    if re.fullmatch(r"-?(0|[1-9]\d*)", s) and len(s) < 16:
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s) and len(s) < 18:
        return float(s)
    return s


def make_xlsx(text):
    """CSV text. A line '## Sheet: Name' starts another sheet. Cells starting with = are formulas."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    wb.remove(wb.active)
    parts = re.split(r"(?im)^##\s*(?:sheet:)?\s*(.+)$", text.strip())
    pairs = ([("Sheet1", parts[0])] if parts[0].strip() else []) + list(zip(parts[1::2], parts[2::2]))
    for name, body in pairs or [("Sheet1", "")]:
        ws = wb.create_sheet(re.sub(r"[\[\]:*?/\\]", "-", name.strip())[:31])
        widths = {}
        for y, row in enumerate(csv.reader(io.StringIO(body.strip()), skipinitialspace=True), 1):
            for x, v in enumerate(row, 1):
                c = ws.cell(y, x, _number(v))
                if not v.startswith("="):
                    widths[x] = max(widths.get(x, 0), len(v))
                if y == 1:
                    c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=GREEN)
        for x, w in widths.items():
            ws.column_dimensions[get_column_letter(x)].width = min(max(w + 3, 11), 55)
        ws.freeze_panes = "A2"
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def make(name, content):
    """Return the bytes for a file, choosing the writer from the file extension."""
    e = ext_of(name)
    if e in OFFICE:
        try:
            if e == "pdf":
                return make_pdf(content, name.rsplit(".", 1)[0])
            return {"docx": make_docx, "pptx": make_pptx, "xlsx": make_xlsx}[e](content)
        except ImportError as err:
            raise ValueError(f"The server is missing the library for .{e} files ({err.name}). Install requirements.txt.")
    if e in BINARY:
        raise ValueError(f"This tool cannot write .{e} files. Use docx, pdf, pptx, xlsx, svg, html, csv or any text or code "
                         "format; use create_music for wav and mid, create_project for zip.")
    if e == "json":
        json.loads(content)
    return content.encode("utf-8")


def make_zip(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files[:200]:
            path = "/".join(p for p in str(f["path"]).replace("\\", "/").split("/") if p not in ("", ".", ".."))
            z.writestr(path or "file.txt", make(path, f["content"]))
    return b.getvalue()


# ---------- music ----------

STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def parse_notes(text):
    """'C4:1 [C4,E4,G4]:2 R:0.5' -> [([midi numbers], beats)]"""
    out = []
    for m in re.finditer(r"(\[[^\]]+\]|[A-Ga-gRr][#b♯♭]?-?\d?)(?::(\d+(?:\.\d+)?|\.\d+))?", text):
        beats = min(float(m.group(2) or 1), 32)
        pitches = []
        for n in re.findall(r"([A-Ga-g])([#b♯♭]?)(-?\d)", m.group(1)):
            v = 12 * (int(n[2]) + 1) + STEP[n[0].upper()] + {"#": 1, "♯": 1, "b": -1, "♭": -1}.get(n[1], 0)
            if 0 <= v <= 127:
                pitches.append(v)
        out.append((pitches, beats))
    return out


def make_music(tempo, tracks):
    """Return (midi bytes, wav bytes)."""
    tempo = max(30, min(int(tempo or 100), 260))
    parsed = [(max(0, min(int(t.get("instrument") or 0), 127)), parse_notes(t["notes"])) for t in tracks[:8]]
    if not any(p for _, ns in parsed for p, _ in ns):
        raise ValueError("No notes found. Write notes like: C4:1 E4:0.5 [C4,E4,G4]:2 R:1")

    def var(n):
        s = [n & 127]
        while n := n >> 7:
            s.append((n & 127) | 128)
        return bytes(reversed(s))

    def chunk(ev):
        ev += b"\x00\xff\x2f\x00"
        return b"MTrk" + struct.pack(">I", len(ev)) + ev

    midi = b"MThd" + struct.pack(">IHHH", 6, 1, len(parsed) + 1, 480)
    midi += chunk(b"\x00\xff\x51\x03" + struct.pack(">I", 60000000 // tempo)[1:])
    for ch, (inst, notes) in enumerate(parsed):
        ev, wait = b"\x00" + bytes([0xC0 | ch, inst]), 0
        for ps, beats in notes:
            ticks = round(beats * 480)
            if not ps:
                wait += ticks
                continue
            for i, p in enumerate(ps):
                ev += var(0 if i else wait) + bytes([0x90 | ch, p, 88])
            for i, p in enumerate(ps):
                ev += var(0 if i else ticks) + bytes([0x80 | ch, p, 0])
            wait = 0
        midi += chunk(ev)

    # A plain plucked tone, in pure Python; the first 45 seconds only, to spare a small server.
    import math
    rate, limit = 16000, 45
    N = 2048
    table = [math.sin(2 * math.pi * i / N) + 0.45 * math.sin(4 * math.pi * i / N) + 0.2 * math.sin(6 * math.pi * i / N) for i in range(N)]
    beat = 60 / tempo
    secs = min(max(sum(b for _, b in ns) for _, ns in parsed) * beat + 0.6, limit)
    buf = array("f", bytes(4 * int(secs * rate)))
    for _, notes in parsed:
        t = 0.0
        for ps, beats in notes:
            a, b = int(t * rate), min(int((t + beats * beat + 0.25) * rate), len(buf))
            for p in ps:
                step, ph, amp = 440 * 2 ** ((p - 69) / 12) * N / rate, 0.0, 1.0
                hold, d1, d2 = a + int(beats * beat * rate), 1 - 1.6 / rate, 1 - 18 / rate
                for i in range(a, b):
                    buf[i] += table[int(ph) % N] * (amp if i - a > 80 else amp * (i - a) / 80)
                    ph += step
                    amp *= d1 if i < hold else d2
            t += beats * beat
    peak = max(max(buf), -min(buf), 0.01)
    pcm = array("h", (int(x / peak * 27000) for x in buf))
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())
    return midi, out.getvalue()


# ---------- readers ----------

def read_text(name, data):
    """Text inside an uploaded file ('' for images). Raises ValueError if it cannot be read."""
    e = ext_of(name)
    if e in ("png", "jpg", "jpeg", "gif", "webp", "mp3", "wav", "m4a", "ogg", "mp4", "webm", "mov"):
        return ""
    try:
        if e == "pdf":
            from pypdf import PdfReader
            return "\n\n".join(filter(None, ((p.extract_text() or "").strip() for p in PdfReader(io.BytesIO(data)).pages)))
        if e == "docx":
            from docx import Document
            from docx.table import Table
            out = []
            for it in Document(io.BytesIO(data)).iter_inner_content():
                if isinstance(it, Table):
                    out += [" | ".join(c.text.strip() for c in r.cells) for r in it.rows]
                elif it.text.strip():
                    out.append(it.text)
            return "\n".join(out)
        if e == "xlsx":
            from openpyxl import load_workbook
            out = []
            for ws in load_workbook(io.BytesIO(data), read_only=True, data_only=True):
                out.append(f"## Sheet: {ws.title}")
                for r in ws.iter_rows(values_only=True):
                    if any(c is not None for c in r):
                        out.append(",".join("" if c is None else str(c) for c in r))
            return "\n".join(out)
        if e == "pptx":
            from pptx import Presentation
            out = []
            for n, s in enumerate(Presentation(io.BytesIO(data)).slides, 1):
                out.append(f"## Slide {n}")
                for sh in s.shapes:
                    if sh.has_text_frame and sh.text_frame.text.strip():
                        out.append(sh.text_frame.text)
                    if sh.has_table:
                        out += [" | ".join(c.text for c in r.cells) for r in sh.table.rows]
            return "\n".join(out)
        if e in ("html", "htm"):
            from bs4 import BeautifulSoup
            s = BeautifulSoup(data, "html.parser")
            for t in s(["script", "style"]):
                t.decompose()
            return s.get_text("\n", strip=True)
    except ImportError as err:
        raise ValueError(f"The server is missing the library for .{e} files ({err.name}).")
    except Exception:
        raise ValueError(f"{name} could not be opened. It may be damaged or locked with a password.")
    if e in BINARY or b"\x00" in data[:4000]:
        raise ValueError(f"Bwiyando AI cannot read .{e} files yet. Try PDF, Word, Excel, PowerPoint, text, code or an image.")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")
