"""docs.py - the Writer's file formats: HTML (the editor's own), DOCX, PDF, TXT, Markdown.

The editor in the browser stores formatted text as a small subset of HTML.  This module
reads that subset with Python's html.parser and writes Word (python-docx) and PDF
(ReportLab).  It can also read .docx back into HTML.
"""
import io
import re
from html import escape
from html.parser import HTMLParser

BLOCKS = {"p", "div", "h1", "h2", "h3", "li", "blockquote", "pre"}


class _Parser(HTMLParser):
    """HTML -> list of blocks: {tag, align, list, runs:[{text,b,i,u,s,color,size,font}]}."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks, self.stack, self.lists = [], [{}], []
        self.cur = None

    def _style(self, attrs):
        st = {}
        d = dict(attrs)
        css = d.get("style", "")
        for part in css.split(";"):
            if ":" in part:
                k, v = [x.strip().lower() for x in part.split(":", 1)]
                if k == "color":
                    st["color"] = v
                elif k == "font-size":
                    m = re.match(r"([\d.]+)(px|pt)?", v)
                    if m:
                        n = float(m.group(1))
                        st["size"] = n * 0.75 if m.group(2) == "px" else n
                elif k == "font-family":
                    st["font"] = v.split(",")[0].strip("'\" ")
                elif k == "font-weight" and v in ("bold", "700", "800", "900"):
                    st["b"] = True
                elif k == "font-style" and v == "italic":
                    st["i"] = True
                elif k == "text-decoration" and "underline" in v:
                    st["u"] = True
                elif k == "text-align":
                    st["align"] = v
        if d.get("color"):
            st["color"] = d["color"]
        if d.get("face"):
            st["font"] = d["face"]
        if d.get("size"):                      # <font size="1..7">
            st["size"] = {1: 8, 2: 10, 3: 12, 4: 14, 5: 18, 6: 24, 7: 36}.get(int(d["size"]), 12)
        if d.get("align"):
            st["align"] = d["align"]
        return st

    def _new_block(self, tag, attrs):
        st = self._style(attrs)
        self.cur = {"tag": tag, "align": st.get("align", "left"), "list": self.lists[-1] if self.lists and tag == "li" else None,
                    "runs": []}
        self.blocks.append(self.cur)

    def handle_starttag(self, tag, attrs):
        if tag in ("ul", "ol"):
            self.lists.append(tag)
            return
        if tag in BLOCKS:
            self._new_block(tag, attrs)
        if tag == "br":
            self._new_block("p", [])
            return
        st = dict(self.stack[-1])
        st.update(self._style(attrs))
        if tag in ("b", "strong"):
            st["b"] = True
        if tag in ("i", "em"):
            st["i"] = True
        if tag == "u":
            st["u"] = True
        if tag in ("s", "strike", "del"):
            st["s"] = True
        if tag in ("h1", "h2", "h3"):
            st["b"] = True
            st["size"] = {"h1": 22, "h2": 17, "h3": 14}[tag]
        self.stack.append(st)

    def handle_endtag(self, tag):
        if tag in ("ul", "ol"):
            if self.lists:
                self.lists.pop()
            return
        if len(self.stack) > 1 and tag != "br":
            self.stack.pop()
        if tag in BLOCKS:
            self.cur = None

    def handle_data(self, data):
        if not data.strip("\n") and self.cur is None:
            return
        if self.cur is None:
            self._new_block("p", [])
        run = dict(self.stack[-1])
        run["text"] = data.replace("\n", " ")
        self.cur["runs"].append(run)


def parse_html(html: str):
    p = _Parser()
    p.feed(html or "")
    return [b for b in p.blocks if b["runs"] or b["tag"] == "p"]


def html_to_text(html: str) -> str:
    out = []
    for b in parse_html(html):
        line = "".join(r["text"] for r in b["runs"])
        out.append(("- " if b["list"] == "ul" else "") + line)
    return "\n".join(out).strip() + "\n"


def html_to_markdown(html: str) -> str:
    out = []
    for b in parse_html(html):
        txt = ""
        for r in b["runs"]:
            t = r["text"]
            if r.get("b") and t.strip() and b["tag"] not in ("h1", "h2", "h3"):
                t = f"**{t}**"
            if r.get("i") and t.strip():
                t = f"*{t}*"
            txt += t
        prefix = {"h1": "# ", "h2": "## ", "h3": "### "}.get(b["tag"], "")
        if b["list"] == "ul":
            prefix = "- "
        elif b["list"] == "ol":
            prefix = "1. "
        out.append(prefix + txt)
    return "\n\n".join(out) + "\n"


def _hex(color):
    if not color:
        return None
    color = color.strip()
    m = re.match(r"rgb\((\d+),\s*(\d+),\s*(\d+)\)", color)
    if m:
        return "".join(f"{int(x):02X}" for x in m.groups())
    if color.startswith("#") and len(color) == 7:
        return color[1:].upper()
    if color.startswith("#") and len(color) == 4:
        return "".join(c * 2 for c in color[1:]).upper()
    return None


def html_to_docx(html: str, title="Untitled") -> bytes:
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    doc = Document()
    doc.core_properties.title = title
    align = {"center": WD_ALIGN_PARAGRAPH.CENTER, "right": WD_ALIGN_PARAGRAPH.RIGHT,
             "justify": WD_ALIGN_PARAGRAPH.JUSTIFY, "left": WD_ALIGN_PARAGRAPH.LEFT}
    for b in parse_html(html):
        style = {"h1": "Heading 1", "h2": "Heading 2", "h3": "Heading 3"}.get(b["tag"])
        if b["list"] == "ul":
            style = "List Bullet"
        elif b["list"] == "ol":
            style = "List Number"
        p = doc.add_paragraph(style=style) if style else doc.add_paragraph()
        p.alignment = align.get(b["align"], WD_ALIGN_PARAGRAPH.LEFT)
        for r in b["runs"]:
            run = p.add_run(r["text"])
            run.bold = r.get("b") or None
            run.italic = r.get("i") or None
            run.underline = r.get("u") or None
            if r.get("s"):
                run.font.strike = True
            if r.get("size"):
                run.font.size = Pt(r["size"])
            if r.get("font"):
                run.font.name = r["font"]
            c = _hex(r.get("color"))
            if c:
                run.font.color.rgb = RGBColor.from_string(c)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def docx_to_html(data: bytes) -> str:
    from docx import Document
    doc = Document(io.BytesIO(data))
    out = []
    for p in doc.paragraphs:
        tag = "p"
        name = (p.style.name or "").lower() if p.style is not None else ""
        if name.startswith("heading 1") or name == "title":
            tag = "h1"
        elif name.startswith("heading 2"):
            tag = "h2"
        elif name.startswith("heading"):
            tag = "h3"
        al = {1: "center", 2: "right", 3: "justify"}.get(int(p.alignment) if p.alignment is not None else 0, "")
        inner = ""
        for r in p.runs:
            t = escape(r.text)
            if not t:
                continue
            css = []
            if r.font.size:
                css.append(f"font-size:{r.font.size.pt:.0f}pt")
            if r.font.color is not None and r.font.color.rgb is not None:
                css.append(f"color:#{r.font.color.rgb}")
            if r.font.name:
                css.append(f"font-family:{r.font.name}")
            if css:
                t = f'<span style="{";".join(css)}">{t}</span>'
            if r.bold:
                t = f"<b>{t}</b>"
            if r.italic:
                t = f"<i>{t}</i>"
            if r.underline:
                t = f"<u>{t}</u>"
            inner += t
        style = f' style="text-align:{al}"' if al else ""
        out.append(f"<{tag}{style}>{inner or '<br>'}</{tag}>")
    return "\n".join(out)


def text_to_html(text: str) -> str:
    return "\n".join(f"<p>{escape(line) or '<br>'}</p>" for line in text.splitlines())


def html_to_pdf(html: str, title="Untitled") -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT, TA_JUSTIFY, TA_LEFT
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title=title, leftMargin=60, rightMargin=60, topMargin=60, bottomMargin=60)
    ss = getSampleStyleSheet()
    base = ParagraphStyle("body", parent=ss["Normal"], fontName="Times-Roman", fontSize=12, leading=17)
    story = []
    for b in parse_html(html):
        st = ParagraphStyle("x", parent=base, alignment={"center": TA_CENTER, "right": TA_RIGHT,
                                                          "justify": TA_JUSTIFY}.get(b["align"], TA_LEFT))
        if b["tag"] in ("h1", "h2", "h3"):
            st.fontName = "Times-Bold"
            st.fontSize = {"h1": 22, "h2": 17, "h3": 14}[b["tag"]]
            st.leading = st.fontSize * 1.3
            st.spaceAfter = 6
        frag = ""
        for r in b["runs"]:
            t = escape(r["text"])
            attrs = []
            if r.get("size"):
                attrs.append(f'size="{r["size"]:.0f}"')
            c = _hex(r.get("color"))
            if c:
                attrs.append(f'color="#{c}"')
            if attrs:
                t = f"<font {' '.join(attrs)}>{t}</font>"
            if r.get("b"):
                t = f"<b>{t}</b>"
            if r.get("i"):
                t = f"<i>{t}</i>"
            if r.get("u"):
                t = f"<u>{t}</u>"
            frag += t
        if b["list"]:
            frag = ("&bull; " if b["list"] == "ul" else "") + frag
        story.append(Paragraph(frag or "&nbsp;", st))
    if not story:
        story.append(Spacer(1, 12))
    doc.build(story)
    return buf.getvalue()


# ---------------------------------------------------------------- lyrics helper
def syllables(text: str):
    """Split a verse into singable pieces for lyrics.  Words already hyphenated by the
    poet ('ndi-ri-mba') are split at the hyphens; other words stay whole.
    The poet decides syllables: Kinyarwanda, English and French all hyphenate differently."""
    out = []
    for word in re.findall(r"[^\s]+", text):
        parts = word.split("-")
        for k, p in enumerate(parts):
            if p:
                out.append(p + ("-" if k < len(parts) - 1 else ""))
    return out
