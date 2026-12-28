"""Inyandiko: opens Word, Excel, PowerPoint, CSV, Markdown and text files for the screen, and saves them again.

The rule for saving: what the person did not change goes back exactly as it was. So a Word paragraph, an Excel cell or a
slide that was left alone keeps every detail, also details that the screen cannot show. Nothing is stored here: each
request brings the file or its number.
"""
import base64
import copy
import csv
import datetime
import io
import re
import zipfile
from html import escape

import filemaker

TEXT = {"txt", "log", "json", "xml", "yaml", "yml", "ini", "toml", "css", "tex", "srt", "vtt", "netlist"}
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
PICTURES = {"image/png", "image/jpeg", "image/gif", "image/bmp", "image/webp"}
MAX_CELLS, MAX_ROWS = 60_000, 5_000


def check_zip(data):
    """Office files are ZIP files. A small one can hide gigabytes, so look before opening."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > 150_000_000:
                raise ValueError("This file is too large to open here.")
    except zipfile.BadZipFile:
        raise ValueError("This file could not be opened. It may be damaged, locked with a password, or an old .doc, .xls or .ppt file. "
                         "Save it as .docx, .xlsx or .pptx first.")


def open_file(name, data):
    e = filemaker.ext_of(name)
    if e in ("docx", "xlsx", "pptx"):
        check_zip(data)
        try:
            return {"docx": open_docx, "xlsx": open_xlsx, "pptx": open_pptx}[e](data)
        except ImportError as err:
            raise ValueError(f"The server is missing the library for .{e} files ({err.name}).")
        except Exception:
            raise ValueError("This file could not be opened. It may be damaged, or its name may have the wrong ending.")
    if e == "pdf":
        return {"kind": "doc", "html": from_pdf(name, data), "ext": "docx"}
    if e in ("doc", "xls", "ppt", "odt", "ods", "odp", "rtf"):
        raise ValueError(f"Old .{e} files cannot be opened here. Save the file as .docx, .xlsx or .pptx first.")
    text = filemaker.read_text(name if e in TEXT | {"md", "csv", "tsv"} else "file.txt", data)
    if e == "md":
        return {"kind": "doc", "html": from_markdown(text), "ext": "md"}
    if e in ("csv", "tsv"):
        return open_csv(text, e)
    return {"kind": "text", "text": text[:2_000_000], "ext": e or "txt"}


# ---------- Word: to the screen ----------

PLAIN_P = {W + x for x in ("pPr", "r", "hyperlink", "proofErr", "bookmarkStart", "bookmarkEnd", "permStart", "permEnd")}
PLAIN_R = {W + x for x in ("rPr", "t", "tab", "br", "cr", "noBreakHyphen", "softHyphen", "lastRenderedPageBreak", "drawing")}
MARK = {"yellow": "#ffff00", "green": "#00ff00", "cyan": "#00ffff", "magenta": "#ff00ff", "blue": "#0000ff", "red": "#ff0000", "darkBlue": "#000080",
        "darkCyan": "#008080", "darkGreen": "#008000", "darkMagenta": "#800080", "darkRed": "#800000", "darkYellow": "#808000", "darkGray": "#808080",
        "lightGray": "#c0c0c0", "black": "#000000", "white": "#ffffff"}
SAFE_FONT = re.compile(r"[^\w \-]")


def on(x):
    return x is not None and x.get(W + "val", "1") not in ("0", "false", "none", "off")


class Word:
    """One Word file, with its blocks numbered in order."""

    def __init__(self, data):
        from docx import Document
        self.d = Document(io.BytesIO(data))
        self.body = self.d.element.body
        self.blocks = [x for x in self.body if x.tag != W + "sectPr"]
        self.drawings = list(self.body.iter(W + "drawing"))
        self.where = {id(x): n for n, x in enumerate(self.drawings)}
        self.names = {s.style_id: s.name or "" for s in self.d.styles}

    def picture(self, n):
        """(mime, bytes) of drawing n when it is one plain picture in the line of text."""
        x = self.drawings[n]
        b = x.findall(".//" + A + "blip")
        if len(b) != 1 or x.find("{*}inline") is None or not b[0].get(R + "embed"):
            return None
        part = self.d.part.related_parts.get(b[0].get(R + "embed"))
        return (part.content_type, part.blob) if part is not None and part.content_type in PICTURES else None

    def kept(self, p):
        """Paragraphs with parts the screen cannot edit (fields, notes, formulas, shapes) are shown, but locked."""
        for x in p:
            if x.tag not in PLAIN_P:
                return True
            for r in ([x] if x.tag == W + "r" else x.findall(W + "r")):
                for y in r:
                    if y.tag not in PLAIN_R or y.tag == W + "br" and y.get(W + "type") in ("page", "column") or \
                            y.tag == W + "drawing" and not self.picture(self.where[id(y)]):
                        return True
        return False

    def format_of(self, num, level):
        """'ul' or 'ol' of a numbered paragraph."""
        try:
            root = self.d.part.numbering_part.element
        except (KeyError, NotImplementedError):
            return "ul"
        for n in root.findall(W + "num"):
            if n.get(W + "numId") == num:
                ab = n.find(W + "abstractNumId").get(W + "val")
                for a in root.findall(W + "abstractNum"):
                    if a.get(W + "abstractNumId") == ab:
                        for lv in a.findall(W + "lvl"):
                            if lv.get(W + "ilvl") == str(level):
                                f = lv.find(W + "numFmt")
                                return "ul" if f is not None and f.get(W + "val") == "bullet" else "ol"
        return "ul"

    def look(self, p):
        """What kind of paragraph this is: {tag, list, depth, align, typed}. typed: the number is written as text."""
        o = {"tag": "p", "list": "", "depth": 0, "align": "", "typed": 0}
        pr = p.find(W + "pPr")
        get = lambda n: pr.find(W + n) if pr is not None else None
        style = get("pStyle")
        name = self.names.get(style.get(W + "val"), "") if style is not None else ""
        if m := re.match(r"(?i)heading (\d)", name):
            o["tag"] = "h" + str(min(int(m[1]), 4))
        elif name.lower() == "title":
            o["tag"] = "h1"
        elif "quote" in name.lower():
            o["tag"] = "blockquote"
        elif m := re.match(r"List (Bullet|Number)(?: (\d))?$", name):
            o["list"], o["depth"] = "ul" if m[1] == "Bullet" else "ol", int(m[2] or 1) - 1
        if (jc := get("jc")) is not None:
            o["align"] = {"center": "center", "right": "right", "end": "right", "both": "justify"}.get(jc.get(W + "val"), "")
        if (num := get("numPr")) is not None and num.find(W + "numId") is not None:
            if num.find(W + "numId").get(W + "val") == "0":
                o["list"] = ""
            elif o["tag"] == "p":
                lv = num.find(W + "ilvl")
                o["depth"] = int(lv.get(W + "val")) if lv is not None else 0
                o["list"] = self.format_of(num.find(W + "numId").get(W + "val"), o["depth"])
        ind = get("ind")
        if o["tag"] == "p" and not o["list"] and ind is not None and ind.get(W + "hanging"):
            m = re.match(r"(\d{1,3}\.|•)\t", self.text(p))
            if m:
                o["list"] = "ul" if m[1] == "•" else "ol"
                o["typed"] = 1 if m[1] == "•" else int(m[1][:-1])
                o["depth"] = max(0, min(3, round(int(ind.get(W + "left") or ind.get(W + "start") or 480) / 480) - 1))
        o["depth"] = min(o["depth"], 3)
        return o

    @staticmethod
    def text(p):
        return "".join("\t" if x.tag == W + "tab" else "\n" if x.tag in (W + "br", W + "cr") else x.text or ""
                       for x in p.iter(W + "t", W + "tab", W + "br", W + "cr") if x.getparent().tag == W + "r")

    def run(self, r):
        out = []
        for x in r:
            if x.tag == W + "t":
                out.append(escape(x.text or ""))
            elif x.tag == W + "tab":
                out.append("\t")
            elif x.tag in (W + "br", W + "cr"):
                out.append("<br>")
            elif x.tag == W + "noBreakHyphen":
                out.append("\u2011")
            elif x.tag == W + "drawing":
                n = self.where[id(x)]
                mime, data = self.picture(n)
                ext = x.find(".//{*}extent")
                w = f' width="{round(int(ext.get("cx")) / 9525)}"' if ext is not None else ""
                out.append(f'<img data-d="{n}"{w} src="data:{mime};base64,{base64.b64encode(data).decode()}" alt="">')
        t = "".join(out)
        pr = r.find(W + "rPr")
        if pr is None or not t:
            return t
        css = []
        if (c := pr.find(W + "color")) is not None and re.fullmatch(r"[0-9A-Fa-f]{6}", c.get(W + "val") or "") and c.get(W + "val") != "000000":
            css.append("color:#" + c.get(W + "val").lower())
        if (z := pr.find(W + "sz")) is not None and (z.get(W + "val") or "").isdigit():
            css.append(f"font-size:{int(z.get(W + 'val')) / 2:g}pt")
        if (f := pr.find(W + "rFonts")) is not None and f.get(W + "ascii"):
            css.append(f"font-family:{SAFE_FONT.sub('', f.get(W + 'ascii'))}")
        if (h := pr.find(W + "highlight")) is not None and h.get(W + "val") in MARK:
            css.append("background-color:" + MARK[h.get(W + "val")])
        if css:
            t = f'<span style="{";".join(css)}">{t}</span>'
        v = pr.find(W + "vertAlign")
        v = v.get(W + "val") if v is not None else ""
        for tag, yes in (("sub", v == "subscript"), ("sup", v == "superscript"), ("s", on(pr.find(W + "strike"))), ("u", on(pr.find(W + "u"))),
                         ("i", on(pr.find(W + "i"))), ("b", on(pr.find(W + "b")))):
            if yes:
                t = f"<{tag}>{t}</{tag}>"
        return t

    def inside(self, p, look=None):
        out = []
        for x in p:
            if x.tag == W + "r":
                out.append(self.run(x))
            elif x.tag == W + "hyperlink":
                rel = self.d.part.rels.get(x.get(R + "id") or "")
                url = rel.target_ref if rel is not None and rel.is_external else ""
                t = "".join(self.run(r) for r in x.findall(W + "r"))
                out.append(f'<a href="{escape(url, True)}">{t}</a>' if re.match(r"(?i)(https?:|mailto:)", url) else t)
        t = "".join(out)
        if look and look["typed"]:
            t = re.sub(r"^((?:<[^>]+>)*)(?:\d{1,3}\.|•)\t?", r"\1", t).lstrip("\t")
            t = re.sub(r"^(?:<(\w+)[^>]*></\1>)+", "", t).lstrip("\t")
        return t or "<br>"

    def paragraph(self, p, k):
        if self.kept(p):
            t = self.text(p).strip()
            page = any(b.get(W + "type") == "page" for b in p.iter(W + "br"))
            return f'<div class="keep" data-k="{k}" contenteditable="false">{escape(t) or ("Page break" if page else "Drawing or field")}</div>'
        o = self.look(p)
        a = f' data-list="{o["list"]}" data-depth="{o["depth"]}"' if o["list"] else ""
        a += f' data-start="{o["typed"]}"' if o["typed"] and o["list"] == "ol" else ""
        a += f' style="text-align:{o["align"]}"' if o["align"] else ""
        return f'<{o["tag"]} data-k="{k}"{a}>{self.inside(p, o)}</{o["tag"]}>'

    def table(self, t, k):
        if any(x.tag not in (W + "tblPr", W + "tblGrid", W + "tr", W + "bookmarkStart", W + "bookmarkEnd") for x in t) or t.find(".//" + W + "tc//" + W + "tbl") is not None:
            return self.kept_block(t, k)
        out = []
        for y, tr in enumerate(t.findall(W + "tr")):
            cells = []
            if tr.find(W + "sdt") is not None:
                return self.kept_block(t, k)
            for x, tc in enumerate(tr.findall(W + "tc")):
                ps = tc.findall(W + "p")
                locked = len(ps) != len([q for q in tc if q.tag != W + "tcPr"]) or any(self.kept(p) for p in ps)
                pr = tc.find(W + "tcPr")
                span = pr.find(W + "gridSpan") if pr is not None else None
                shd = pr.find(W + "shd") if pr is not None else None
                a = f' colspan="{int(span.get(W + "val"))}"' if span is not None else ""
                if shd is not None and re.fullmatch(r"[0-9A-Fa-f]{6}", shd.get(W + "fill") or ""):
                    a += f' style="background:#{shd.get(W + "fill")}"'
                inner = "".join(f"<p{self.align(p)}>{self.inside(p)}</p>" for p in ps) if not locked else escape("\n".join(map(self.text, ps)))
                cells.append(f'<td data-c="{x}"{a}{" contenteditable=false" if locked else ""}>{inner}</td>')
            out.append(f'<tr data-r="{y}">{"".join(cells)}</tr>')
        return f'<table data-k="{k}"><tbody>{"".join(out)}</tbody></table>'

    def align(self, p):
        a = self.look(p)["align"]
        return f' style="text-align:{a}"' if a else ""

    def kept_block(self, x, k):
        t = " ".join("".join(y.text or "" for y in p.iter(W + "t")) for p in x.iter(W + "p")).strip()
        return f'<div class="keep" data-k="{k}" contenteditable="false">{escape(t[:1500]) or "Part of the file that is kept as it is"}</div>'

    def html(self):
        f = {W + "p": self.paragraph, W + "tbl": self.table}
        skip = {W + "bookmarkStart", W + "bookmarkEnd", W + "proofErr"}
        return "\n".join(f.get(x.tag, self.kept_block)(x, k) for k, x in enumerate(self.blocks) if x.tag not in skip)


def open_docx(data):
    return {"kind": "doc", "html": Word(data).html() or "<p><br></p>", "ext": "docx"}


# ---------- Markdown and PDF text: to the screen ----------

def rich(text):
    out = []
    for t, s, url in filemaker.runs(text):
        t = escape(t)
        ok = url and re.match(r"(?i)(https?:|mailto:)", url)
        out.append({"b": f"<b>{t}</b>", "i": f"<i>{t}</i>", "c": f'<span style="font-family:Consolas">{t}</span>',
                    "a": f'<a href="{escape(url or "", True)}">{t}</a>' if ok else t}.get(s, t))
    return "".join(out) or "<br>"


def from_markdown(md):
    out = []
    for kind, v in filemaker.blocks(md):
        if kind == "h":
            n = min(v[0], 4)
            out.append(f"<h{n}>{rich(v[1])}</h{n}>")
        elif kind in ("ul", "ol"):
            out += [f'<p data-list="{kind}" data-depth="{d}">{rich(t)}</p>' for d, t in v]
        elif kind == "quote":
            out.append(f"<blockquote>{rich(v)}</blockquote>")
        elif kind == "code":
            out.append(f'<p><span style="font-family:Consolas">{"<br>".join(escape(x) for x in v.split(chr(10)))}</span></p>')
        elif kind == "table":
            rows = ["".join(f"<td><p>{('<b>' + rich(c) + '</b>') if y == 0 and c else rich(c)}</p></td>" for c in r) for y, r in enumerate(v)]
            out.append("<table><tbody>" + "".join(f"<tr>{r}</tr>" for r in rows) + "</tbody></table>")
        elif kind == "hr":
            out.append("<p>" + "_" * 40 + "</p>")
        else:
            out.append(f"<p>{rich(v)}</p>")
    return "\n".join(out) or "<p><br></p>"


def from_pdf(name, data):
    """The words of a PDF as paragraphs. A line that ends early, or a sentence that ends, closes a paragraph."""
    text = filemaker.read_text(name, data)
    if not text.strip():
        raise ValueError("This PDF holds no text, only pictures of pages (a scan), so it cannot be edited.")
    out = []
    for page in text.split("\n\n"):
        lines = [x.strip() for x in page.strip().split("\n")]
        for end in (0, -1):         # the number of the page
            if len(lines) > 1 and re.fullmatch(r"\d{1,4}", lines[end]):
                lines.pop(end)
        wide = max(map(len, lines), default=0)
        buf = []
        for i, x in enumerate(lines):
            if x:
                buf.append(x)
            short = len(x) < wide * .75
            if buf and (not x or short or i == len(lines) - 1 or x[-1:] in ".!?:" and len(x) < wide * .9 or re.match(r"[•▪◦\-–]\s|\d{1,3}[.)]\s", lines[i + 1])):
                out.append(" ".join(buf))
                buf = []
    html = []
    for t in out:
        m = re.match(r"(?:([•▪◦])|(\d{1,3})[.)])\s+(.*)", t, re.S)
        html.append(f'<p data-list="{"ul" if m[1] else "ol"}" data-depth="0"{"" if m[1] else f" data-start={m[2]}"}>{escape(m[3])}</p>' if m and m[3] else f"<p>{escape(t)}</p>")
    return "\n".join(html)


# ---------- the screen's HTML, read back ----------

def css_of(x):
    return {k.strip().lower(): v.strip() for k, _, v in (p.partition(":") for p in (x.get("style") or "").split(";")) if v.strip()}


def colour(v):
    v = (v or "").strip().lower()
    if m := re.fullmatch(r"#([0-9a-f]{6})", v):
        return m[1]
    if m := re.fullmatch(r"#([0-9a-f])([0-9a-f])([0-9a-f])", v):
        return "".join(c * 2 for c in m.groups())
    if m := re.fullmatch(r"rgba?\((\d+), *(\d+), *(\d+)(?:, *[\d.]+)?\)", v):
        return "%02x%02x%02x" % tuple(min(255, int(c)) for c in m.groups())
    return ""


def pieces(html):
    """[(text or '\\n' or img tag, {b,i,u,s,sub,sup,color,size,font,mark,url})]"""
    from bs4 import BeautifulSoup, NavigableString
    out = []
    names = {"strong": "b", "em": "i", "strike": "s", "del": "s", "ins": "u"}

    def walk(x, st):
        for y in x.children:
            if type(y) is NavigableString:
                if str(y):
                    out.append((str(y).replace("\u200b", ""), st))
                continue
            if isinstance(y, NavigableString) or y.name in ("script", "style"):
                continue
            n, s = names.get(y.name, y.name), dict(st)
            if n == "br":
                out.append(("\n", st))
                continue
            if n == "img":
                out.append((y, st))
                continue
            if n in ("b", "i", "u", "s", "sub", "sup"):
                s[n] = True
            if n == "a" and re.match(r"(?i)(https?:|mailto:)", y.get("href") or ""):
                s["url"] = y["href"]
            c = css_of(y)
            if n == "font" and y.get("color"):
                c.setdefault("color", y["color"])
            if colour(c.get("color")):
                s["color"] = colour(c["color"])
            if colour(c.get("background-color")):
                s["mark"] = colour(c["background-color"])
            if m := re.fullmatch(r"([\d.]+)(pt|px)", c.get("font-size", "")):
                s["size"] = float(m[1]) * (1 if m[2] == "pt" else .75)
            if c.get("font-family"):
                s["font"] = SAFE_FONT.sub("", c["font-family"].split(",")[0]).strip()
            if c.get("font-weight") in ("bold", "700", "600"):
                s["b"] = True
            if c.get("font-weight") in ("normal", "400"):
                s.pop("b", None)
            if c.get("font-style") == "italic":
                s["i"] = True
            if "underline" in c.get("text-decoration", "") + c.get("text-decoration-line", ""):
                s["u"] = True
            walk(y, s)
    walk(BeautifulSoup(html or "", "html.parser"), {})
    while out and out[-1][0] == "\n":       # the browser keeps an empty line open with <br>
        out.pop()
    return out


def cell_lines(html):
    """The paragraphs inside a table cell: [(html, align)]"""
    from bs4 import BeautifulSoup
    s, out, loose = BeautifulSoup(html or "", "html.parser"), [], []
    for x in list(s.children):
        if getattr(x, "name", None) in ("p", "div"):
            if "".join(loose).strip():
                out.append(("".join(loose), ""))
            loose = []
            out.append((x.decode_contents(), css_of(x).get("text-align", "")))
        else:
            loose.append(str(x) if getattr(x, "name", None) else escape(str(x)))
    if "".join(loose).strip():
        out.append(("".join(loose), ""))
    return out or [("", "")]


def picture_of(tag, word=None):
    """bytes of an <img> on the page: one of the original file, or a new one. Other addresses are never opened."""
    if tag.get("data-d") and word and tag["data-d"].isdigit() and int(tag["data-d"]) < len(word.drawings):
        got = word.picture(int(tag["data-d"]))
        return got and got[1]
    m = re.match(r"data:image/(png|jpeg|gif);base64,", tag.get("src") or "")
    try:
        return base64.b64decode(tag["src"][m.end():], validate=True) if m else None
    except ValueError:
        return None


# ---------- Word: saving ----------

class Writer:
    def __init__(self, data):
        self.src = Word(data)
        self.d = self.src.d

    def element(self, tag, **k):
        from docx.oxml import OxmlElement
        x = OxmlElement("w:" + tag)
        for a, v in k.items():
            x.set(W + a, str(v))
        return x

    def fill(self, p, html):
        """Write the pieces into the empty paragraph element p."""
        from docx.shared import Emu, Pt, RGBColor
        from docx.text.paragraph import Paragraph
        par = Paragraph(p, self.d._body)
        for t, st in pieces(html):
            if not isinstance(t, str):
                n = t.get("data-d")
                if n and n.isdigit() and int(n) < len(self.src.drawings):
                    r = par.add_run()
                    r._r.append(copy.deepcopy(self.src.drawings[int(n)]))
                elif blob := picture_of(t):
                    wide = max(20, min(int(float(t.get("width") or 0)) or 480, 620)) * 9525
                    try:
                        pic = par.add_run().add_picture(io.BytesIO(blob), width=Emu(wide))
                    except Exception:
                        raise ValueError("A picture in this document could not be saved. Use PNG or JPEG pictures.")
                    pic._inline.docPr.set("id", str(9000 + len(list(self.d.element.body.iter(W + "drawing")))))
                continue
            r = par.add_run()
            for i, line in enumerate(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", t).split("\n")):
                if i:
                    r.add_break()
                r.add_text(line)
            f = r.font
            for a, k in (("bold", "b"), ("italic", "i"), ("underline", "u"), ("strike", "s"), ("subscript", "sub"), ("superscript", "sup")):
                if st.get(k):
                    setattr(f, a, True)
            if st.get("size"):
                f.size = Pt(max(4, min(200, round(st["size"] * 2) / 2)))
            if st.get("font"):
                f.name = st["font"]
            if st.get("color"):
                f.color.rgb = RGBColor.from_string(st["color"].upper())
            if st.get("mark"):
                near = min(MARK, key=lambda n: sum((int(MARK[n][i:i + 2], 16) - int(st["mark"][i - 1:i + 1], 16)) ** 2 for i in (1, 3, 5)))
                if near != "white":
                    r._r.get_or_add_rPr().append(self.element("highlight", val=near))
            if st.get("url"):
                link = self.element("hyperlink")
                link.set(R + "id", self.d.part.relate_to(st["url"], "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True))
                p.remove(r._r)
                link.append(r._r)
                p.append(link)
                if not st.get("color"):
                    f.color.rgb, f.underline = RGBColor(0x1F, 0x5F, 0xBF), True
        # Word wants the parts of rPr in a fixed order; a highlight that was added last must come before size.
        for pr in p.iter(W + "rPr"):
            h, z = pr.find(W + "highlight"), pr.find(W + "sz")
            if h is not None:
                pr.remove(h)
                if z is not None:
                    z.addprevious(h)
                else:
                    after = [x for x in pr if x.tag in (W + "u", W + "vertAlign")]
                    after[0].addprevious(h) if after else pr.append(h)

    def style(self, *names):
        for n in names:
            for i, have in self.src.names.items():
                if have.lower() == n.lower():
                    return i
        return None

    def paragraph(self, b, number):
        """One paragraph. number is the number that a typed list item gets."""
        old = self.src.blocks[b["k"]] if isinstance(b.get("k"), int) and 0 <= b["k"] < len(self.src.blocks) else None
        if old is not None and old.tag != W + "p":
            old = None
        look = self.src.look(old) if old is not None else None
        now = {"tag": b.get("tag"), "list": b.get("list") or "", "depth": int(b.get("depth") or 0) if b.get("list") else 0, "align": b.get("align") or ""}
        now["align"] = "" if now["align"] in ("left", "start") else now["align"]
        p = self.element("p")
        same = look and all(look[k] == now[k] for k in now if k != "align")
        if same and (pr := old.find(W + "pPr")) is not None:
            p.append(copy.deepcopy(pr))
            for x in p.iter(W + "sectPr"):
                x.getparent().remove(x)
                break
        typed = look["typed"] if same else 0
        from docx.enum.text import WD_ALIGN_PARAGRAPH as AL
        from docx.shared import Pt
        from docx.text.paragraph import Paragraph
        par = Paragraph(p, self.d._body)
        if not same:
            pr, tag = p.get_or_add_pPr(), now["tag"]
            sid = None
            if re.fullmatch(r"h[1-6]", tag or ""):
                sid = self.style("heading " + tag[1])
            elif tag == "blockquote":
                sid = self.style("Intense Quote", "Quote")
            elif now["list"] == "ul":
                sid = self.style("List Bullet" + (f" {now['depth'] + 1}" if 0 < now["depth"] < 3 else ""))
            if sid:
                pr.insert(0, self.element("pStyle", val=sid))
            elif re.fullmatch(r"h[1-6]", tag or ""):
                b = {**b, "html": f'<b><span style="font-size:{ {"1": 20, "2": 15, "3": 13}.get(tag[1], 12)}pt">{b.get("html", "")}</span></b>'}
            if now["list"] and not sid:
                typed = 1
                f = par.paragraph_format
                f.left_indent, f.first_line_indent, f.space_after = Pt(24 * (now["depth"] + 1)), Pt(-20), Pt(3)
                f.tab_stops.add_tab_stop(Pt(24 * (now["depth"] + 1)))
        if not look or look["align"] != now["align"]:
            par.alignment = {"center": AL.CENTER, "right": AL.RIGHT, "justify": AL.JUSTIFY}.get(now["align"])
        if typed:
            par.add_run(f"{number}.\t" if now["list"] == "ol" else "•\t")
        self.fill(p, b.get("html"))
        return p

    def cell(self, tc, html):
        ps = tc.findall(W + "p")
        lines = cell_lines(html)
        pr = ps[0].find(W + "pPr") if ps else None
        prs = [q.find(W + "pPr") for q in ps]
        for q in ps:
            tc.remove(q)
        from docx.enum.text import WD_ALIGN_PARAGRAPH as AL
        from docx.text.paragraph import Paragraph
        for i, (h, al) in enumerate(lines):
            p = self.element("p")
            q = prs[i] if i < len(prs) else pr
            if q is not None:
                p.append(copy.deepcopy(q))
            if al:
                Paragraph(p, self.d._body).alignment = {"center": AL.CENTER, "right": AL.RIGHT, "justify": AL.JUSTIFY}.get(al)
            self.fill(p, h)
            tc.append(p)

    def table(self, b):
        rows = [r for r in b.get("rows") or [] if r.get("cells")]
        if not rows:
            return None
        old = self.src.blocks[b["k"]] if isinstance(b.get("k"), int) and 0 <= b["k"] < len(self.src.blocks) else None
        if old is None or old.tag != W + "tbl":
            n = max(len(r["cells"]) for r in rows)
            t = self.d.add_table(rows=len(rows), cols=n)
            grid = self.style("Table Grid")
            if grid:
                t.style = self.d.styles["Table Grid"]
            else:
                bd = self.element("tblBorders")
                for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
                    bd.append(self.element(side, val="single", sz=4, space=0, color="808080"))
                t._tbl.tblPr.append(bd)
            for r, tr in zip(rows, t._tbl.findall(W + "tr")):
                for c, tc in zip(r["cells"], tr.findall(W + "tc")):
                    self.cell(tc, c.get("html"))
            t._tbl.getparent().remove(t._tbl)
            return t._tbl
        t, src = copy.deepcopy(old), old.findall(W + "tr")
        for tr in t.findall(W + "tr"):
            t.remove(tr)
        columns = 0
        for r in rows:
            at = min(max(int(r.get("r") or 0), 0), len(src) - 1)
            tr = copy.deepcopy(src[at])
            have = tr.findall(W + "tc")
            for tc in have:
                tr.remove(tc)
            for c in r["cells"]:
                tc = copy.deepcopy(have[min(max(int(c.get("c") or 0), 0), len(have) - 1)])
                if not c.get("same"):
                    self.cell(tc, c.get("html"))
                tr.append(tc)
            columns = max(columns, len(r["cells"]))
            t.append(tr)
        grid = t.find(W + "tblGrid")
        if grid is not None and len(src) and len(src[0].findall(W + "tc")) == len(grid):   # a table without joined cells
            total = sum(int(g.get(W + "w") or 0) for g in grid)
            if columns != len(grid):
                for g in list(grid):
                    grid.remove(g)
                for _ in range(columns):
                    grid.append(self.element("gridCol", w=total // columns))
                for w in t.iter(W + "tcW"):
                    w.set(W + "w", str(total // columns))
                    w.set(W + "type", "dxa")
        return t

    def save(self, blocks):
        body, out, count, first = self.src.body, [], {}, set()
        for b in blocks:
            k = b.get("k")
            old = self.src.blocks[k] if isinstance(k, int) and 0 <= k < len(self.src.blocks) else None
            kind, depth = b.get("list") or "", int(b.get("depth") or 0) if b.get("list") else 0
            if kind == "ol":
                if depth not in count:
                    look = self.src.look(old) if old is not None and old.tag == W + "p" else None
                    count[depth] = (look["typed"] if look and look["typed"] else int(b.get("start") or 1)) - 1
                count[depth] += 1
                for d in [d for d in count if d > depth]:
                    del count[d]
            else:
                count = {d: n for d, n in count.items() if kind and d < depth}
            if b.get("same") and old is not None:
                x = copy.deepcopy(old)
                if k in first:
                    for s in list(x.iter(W + "sectPr")):
                        s.getparent().remove(s)
                if kind == "ol" and self.src.look(old)["typed"]:
                    t = next((t for t in x.iter(W + "t") if re.match(r"\d{1,3}\.", t.text or "")), None)
                    if t is not None:
                        t.text = re.sub(r"^\d{1,3}\.", f"{count[depth]}.", t.text)
            elif b.get("type") == "table":
                x = self.table(b)
            elif b.get("type") == "keep":
                continue
            else:
                x = self.paragraph(b, count.get(depth, 1))
            if x is not None:
                first.add(k)
                out.append(x)
                if x.tag == W + "tbl":
                    out.append(None)
        for x in self.src.blocks:
            body.remove(x)
        end, last = body.find(W + "sectPr"), None
        for i, x in enumerate(out):
            if x is None:       # Word needs a paragraph between two tables, and after the last one
                nxt = next((y for y in out[i + 1:] if y is not None), None)
                if nxt is not None and nxt.tag != W + "tbl":
                    continue
                x = self.element("p")
            end.addprevious(x) if end is not None else body.append(x)
            last = x
        if last is None:
            x = self.element("p")
            end.addprevious(x) if end is not None else body.append(x)
        b = io.BytesIO()
        self.d.save(b)
        return b.getvalue()


def save_docx(data, blocks):
    return Writer(data or filemaker.make_docx("")).save(blocks)


# ---------- the same blocks as Markdown and as PDF ----------

def to_markdown(blocks):
    def line(html):
        out = []
        for t, s in pieces(html):
            if not isinstance(t, str):
                continue
            core = t.strip()
            if core and t != "\n":
                a, b = t[:len(t) - len(t.lstrip())], t[len(t.rstrip()):]
                m = f"**{core}**" if s.get("b") else f"*{core}*" if s.get("i") else f"`{core}`" if s.get("font") in ("Consolas", "Courier New") else core
                t = a + (f"[{core}]({s['url']})" if s.get("url") else m) + b
            out.append(t.replace("\n", "  \n"))
        return "".join(out).strip()
    out, count, was = [], {}, ""
    for b in blocks:
        kind, d = b.get("list") or "", int(b.get("depth") or 0) if b.get("list") else 0
        if not kind:
            count = {}
        if b.get("type") == "table":
            rows = [[" ".join(filter(None, (line(h) for h, _ in cell_lines(c.get("html"))))).replace("|", "\\|").replace("  \n", " ") for c in r["cells"]] for r in b.get("rows") or []]
            if rows:
                rows[0] = [re.sub(r"^\*\*(.*)\*\*$", r"\1", c) for c in rows[0]]
                rows.insert(1, ["---"] * len(rows[0]))
                out.append("\n" + "\n".join("| " + " | ".join(r) + " |" for r in rows))
            was = ""
            continue
        t = escape_text(b) if b.get("type") == "keep" else line(b.get("html"))
        if kind:
            count[d] = count.get(d, int(b.get("start") or 1) - 1) + 1 if kind == "ol" else 0
            if kind == "ul":
                del count[d]
            for x in [x for x in count if x > d]:
                del count[x]
            t = "   " * d + (f"{count[d]}. " if kind == "ol" else "- ") + t
        elif re.fullmatch(r"h[1-6]", b.get("tag") or ""):
            t = "#" * int(b["tag"][1]) + " " + re.sub(r"^\*\*(.*)\*\*$", r"\1", t)
        elif b.get("tag") == "blockquote":
            t = "> " + t
        if t.strip():
            out.append(("" if kind and was == kind else "\n") + t)
            was = kind
    return "\n".join(out).strip() + "\n"


def escape_text(b):
    from bs4 import BeautifulSoup
    return BeautifulSoup(b.get("html") or "", "html.parser").get_text(" ")


def to_pdf(blocks, title, data=None):
    """The document as PDF, with pictures. It uses the look of the PDF files that the chat makes."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    filemaker.make_pdf("a")     # registers the fonts
    word = Word(data) if data else None
    width = A4[0] - 110
    ink = colors.HexColor("#" + filemaker.INK)
    body = ParagraphStyle("b", fontName="Body", fontSize=10, leading=15, textColor=ink, spaceAfter=6)
    AL = {"center": 1, "right": 2, "justify": 4}

    def flow(html, st, bullet=None, wide=width):
        out, buf = [], []

        def push():
            if "".join(buf).strip():
                out.append(Paragraph("".join(buf), st, bulletText=bullet if not out else None))
            buf.clear()
        for t, s in pieces(html):
            if not isinstance(t, str):
                blob = picture_of(t, word)
                if blob:
                    push()
                    try:
                        pic = ImageReader(io.BytesIO(blob))
                        pic.getRGBData()
                        w, h = pic.getSize()
                    except Exception:
                        continue        # a damaged picture must not stop the document
                    k = min(float(t.get("width") or w) * .75 / w, wide / w, 600 / h)
                    im = Image(io.BytesIO(blob), w * k, h * k)
                    im.hAlign = {1: "CENTER", 2: "RIGHT"}.get(st.alignment, "LEFT")
                    out += [im, Spacer(1, 6)]
                continue
            x = escape(t).replace("\n", "<br/>").replace("\t", "&nbsp;&nbsp;&nbsp;&nbsp;")
            for k in ("b", "i", "u", "sub"):
                x = f"<{k}>{x}</{k}>" if s.get(k) else x
            x = f"<super>{x}</super>" if s.get("sup") else x
            x = f"<strike>{x}</strike>" if s.get("s") else x
            f = ('face="Mono" ' if s.get("font") in ("Consolas", "Courier New") else "") + (f'size="{min(s["size"], 40):g}" ' if s.get("size") and abs(s["size"] - 11) > .6 else "") + (f'color="#{s["color"]}"' if s.get("color") else "")
            x = f"<font {f}>{x}</font>" if f else x
            x = f'<a href="{escape(s["url"], True)}" color="#1F5FBF">{x}</a>' if s.get("url") else x
            buf.append(x)
        push()
        return out

    story, count = [], {}
    for b in blocks:
        kind, d = b.get("list") or "", int(b.get("depth") or 0) if b.get("list") else 0
        if not kind:
            count = {}
        al = AL.get(b.get("align"), 0)
        if b.get("type") == "table":
            rows = b.get("rows") or []
            n = max((sum(max(1, int(c.get("span") or 1)) for c in r["cells"]) for r in rows), default=0)
            if not n:
                continue
            col, grid, look = width / n, [], [("GRID", (0, 0), (-1, -1), .5, colors.HexColor("#A9B5AE")), ("VALIGN", (0, 0), (-1, -1), "TOP")]
            small = ParagraphStyle("c", parent=body, fontSize=9 if n < 8 else 7, leading=13 if n < 8 else 9, spaceAfter=0)
            for y, r in enumerate(rows):
                line = []
                for c in r["cells"]:
                    sp = max(1, int(c.get("span") or 1))
                    x = len(line)
                    if sp > 1:
                        look.append(("SPAN", (x, y), (x + sp - 1, y)))
                    if colour(c.get("bg")):
                        look.append(("BACKGROUND", (x, y), (x + sp - 1, y), colors.HexColor("#" + colour(c["bg"]))))
                    line += [[f for h, a in cell_lines(c.get("html")) for f in flow(h, ParagraphStyle("x", parent=small, alignment=AL.get(a, 0)), wide=col * sp - 14)]] + [""] * (sp - 1)
                grid.append(line + [""] * (n - len(line)))
            t = Table(grid, colWidths=[col] * n)
            t.setStyle(TableStyle(look))
            story += [Spacer(1, 3), t, Spacer(1, 9)]
            continue
        if b.get("type") == "keep":
            t = escape_text(b)
            story += [Paragraph(escape(t), body)] if t not in ("Page break", "Drawing or field") else []
            continue
        tag = b.get("tag") or "p"
        if re.fullmatch(r"h[1-6]", tag):
            z = {"1": 20, "2": 14.5, "3": 12}.get(tag[1], 10.5)
            st = ParagraphStyle("h", fontName="Body-B", fontSize=z, leading=z * 1.3, alignment=al, textColor=colors.HexColor("#" + filemaker.GREEN) if tag in ("h1", "h2") else ink,
                                spaceBefore=z * .7, spaceAfter=z * .4, keepWithNext=1)
            story += flow(b.get("html"), st)
        elif kind:
            count[d] = count.get(d, int(b.get("start") or 1) - 1) + 1 if kind == "ol" else 0
            if kind == "ul":
                del count[d]
            for x in [x for x in count if x > d]:
                del count[x]
            st = ParagraphStyle("l", parent=body, leftIndent=20 + 16 * d, bulletIndent=3 + 16 * d, spaceAfter=3, alignment=al)
            story += flow(b.get("html"), st, f"{count[d]}." if kind == "ol" else "•")
        else:
            st = ParagraphStyle("p", parent=body, alignment=al, leftIndent=14 if tag == "blockquote" else 0)
            story += flow(b.get("html"), st) or [Spacer(1, 8)]

    def foot(c, doc):
        c.setFont("Body", 8)
        c.setFillColor(colors.HexColor("#6B7A72"))
        c.drawRightString(A4[0] - 55, 30, str(doc.page))
    out = io.BytesIO()
    SimpleDocTemplate(out, pagesize=A4, leftMargin=55, rightMargin=55, topMargin=55, bottomMargin=55, title=title).build(
        story or [Paragraph(" ", body)], onFirstPage=foot, onLaterPages=foot)
    return out.getvalue()


# ---------- Excel and CSV ----------

THEME = ["FFFFFF", "000000", "E7E6E6", "44546A", "4472C4", "ED7D31", "A5A5A5", "FFC000", "5B9BD5", "70AD47"]


def _rgb(c):
    if c is None:
        return ""
    if c.type == "rgb" and isinstance(c.rgb, str) and len(c.rgb) == 8:
        return "" if c.rgb == "00000000" else c.rgb[2:]
    if c.type == "theme" and isinstance(c.theme, int) and c.theme < len(THEME):
        h, t = THEME[c.theme], c.tint or 0
        return "".join("%02X" % round(v + (255 - v) * t if t > 0 else v * (1 + t)) for v in (int(h[i:i + 2], 16) for i in (0, 2, 4)))
    return ""


def plain(v):
    """A cell value as something that JSON knows. Dates become the day number that Excel uses."""
    if isinstance(v, (datetime.datetime, datetime.date, datetime.time, datetime.timedelta)):
        from openpyxl.utils.datetime import to_excel
        if isinstance(v, datetime.time):
            return (v.hour * 3600 + v.minute * 60 + v.second) / 86400
        return to_excel(v)
    if v is None or isinstance(v, (int, float, str, bool)):
        return v
    return getattr(v, "text", None) or str(v)


def open_xlsx(data):
    from openpyxl import load_workbook
    f = load_workbook(io.BytesIO(data))
    known = load_workbook(io.BytesIO(data), data_only=True)
    looks, where, sheets, left = [], {}, [], MAX_CELLS
    for ws in f.worksheets:
        cells, old, cut = {}, known[ws.title], False
        for row in ws.iter_rows(max_row=min(ws.max_row, MAX_ROWS)):
            for c in row:
                if c.value is None and not c.has_style or c.__class__.__name__ == "MergedCell":
                    continue
                if not left:
                    cut = True
                    break
                left -= 1
                look = {"n": c.number_format} if c.number_format != "General" else {}
                if c.has_style:
                    fill = _rgb(c.fill.fgColor) if c.fill.fill_type == "solid" else ""
                    look.update({k: v for k, v in (("b", c.font.b), ("i", c.font.i), ("u", bool(c.font.u)), ("c", _rgb(c.font.color)), ("f", fill),
                                                   ("a", c.alignment.horizontal), ("w", c.alignment.wrap_text)) if v and v != "general"})
                if c.value is None and not look:
                    continue
                key = str(look)
                if key not in where:
                    where[key] = len(looks)
                    looks.append(look)
                o = {"v": plain(c.value), "s": where[key]}
                if c.data_type == "f":
                    o["c"] = plain(old[c.coordinate].value)
                    if not isinstance(c.value, str):
                        o["lock"] = 1
                elif isinstance(o["v"], str) and o["v"].startswith("="):
                    o["t"] = 1      # words that begin with =
                cells[c.coordinate] = o
        sheets.append({"name": ws.title, "cells": cells, "cut": cut or ws.max_row > MAX_ROWS, "merged": [str(m) for m in ws.merged_cells.ranges][:2000],
                       "widths": {k: round(d.width, 1) for k, d in ws.column_dimensions.items() if d.width and not d.hidden}})
    return {"kind": "sheet", "sheets": sheets, "looks": looks, "ext": "xlsx"}


def open_csv(text, ext):
    from openpyxl.utils import get_column_letter
    first = text.split("\n", 1)[0]
    mark = "\t" if ext == "tsv" else ";" if first.count(";") > first.count(",") else ","
    cells, n, cut = {}, 0, False
    for y, row in enumerate(csv.reader(io.StringIO(text), delimiter=mark), 1):
        if y > MAX_ROWS or n > MAX_CELLS:
            cut = True
            break
        for x, v in enumerate(row, 1):
            if v:
                cells[f"{get_column_letter(x)}{y}"] = {"v": filemaker._number(v)}
                n += 1
    return {"kind": "sheet", "sheets": [{"name": "Sheet1", "cells": cells, "widths": {}, "merged": [], "cut": cut}], "looks": [], "ext": ext, "mark": mark}


def save_xlsx(data, sheets):
    """Change only the edited cells inside the file. Charts, pictures, colours and all other parts stay."""
    from lxml import etree
    from openpyxl.utils.cell import coordinate_from_string, column_index_from_string, get_column_letter
    safe = etree.XMLParser(resolve_entities=False, no_network=True)
    parts, order = {}, []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for i in z.infolist():
            parts[i.filename] = z.read(i)
            order.append(i.filename)
    book = etree.fromstring(parts["xl/workbook.xml"], safe)
    rels = {r.get("Id"): r.get("Target") for r in etree.fromstring(parts["xl/_rels/workbook.xml.rels"], safe)}
    paths = {s.get("name"): rels[s.get(R + "id")] for s in book.iter(S + "sheet")}
    spot = lambda ref: (lambda c, r: (r, column_index_from_string(c)))(*coordinate_from_string(ref))
    changed = False

    def put(c, v, known=None):
        style = c.get("s")
        for x in list(c):
            c.remove(x)
        ref = c.get("r")
        c.attrib.clear()
        c.set("r", ref)
        if style:
            c.set("s", style)
        if isinstance(v, dict):         # words, also when they begin with =
            v, words = v.get("text", ""), True
        else:
            words = False
        if v is None or v == "":
            return
        if isinstance(v, bool):
            c.set("t", "b")
            etree.SubElement(c, S + "v").text = str(int(v))
        elif isinstance(v, (int, float)):
            etree.SubElement(c, S + "v").text = repr(v)
        elif v.startswith("=") and len(v) > 1 and not words:
            etree.SubElement(c, S + "f").text = v[1:]
            cache(c, known)
        else:
            c.set("t", "inlineStr")
            t = etree.SubElement(etree.SubElement(c, S + "is"), S + "t")
            t.text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(v))[:32767]
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")

    def cache(c, v):
        """The result that a program shows before it calculates by itself."""
        old = c.find(S + "v")
        if old is not None:
            c.remove(old)
        c.attrib.pop("t", None)
        if v is None or isinstance(v, str) and v.startswith("#"):
            return
        if isinstance(v, (bool, str)):
            c.set("t", "b" if isinstance(v, bool) else "str")
        x = etree.SubElement(c, S + "v")
        x.text = str(int(v)) if isinstance(v, bool) else repr(v) if isinstance(v, (int, float)) else v

    for sh in sheets:
        edits, calc = sh.get("edits") or {}, sh.get("calc") or {}
        if sh.get("name") not in paths or not (edits or calc):
            continue
        path = paths[sh["name"]].lstrip("/")
        path = path if path.startswith("xl/") else "xl/" + path
        root = etree.fromstring(parts[path], safe)
        area = root.find(S + "sheetData")
        rows = {int(r.get("r")): r for r in area if r.get("r")}
        have = {c.get("r"): c for r in area for c in r if c.get("r")}
        # A formula that others borrow must be written out for them before it changes.
        for ref in edits:
            f = have[ref].find(S + "f") if ref in have else None
            if f is not None and f.get("t") == "shared" and f.get("ref"):
                from openpyxl.formula.translate import Translator
                for other, c in have.items():
                    g = c.find(S + "f")
                    if g is not None and g is not f and g.get("si") == f.get("si") and g.get("t") == "shared":
                        g.text = Translator("=" + (f.text or ""), origin=ref).translate_formula(other)[1:]
                        g.attrib.clear()
        for ref in sorted(edits, key=lambda r: spot(r)):
            y, x = spot(ref)
            if y > 1_048_576 or x > 16_384:
                continue
            changed = True
            if ref not in have:
                if y not in rows:
                    row = etree.Element(S + "row", r=str(y))
                    after = [n for n in rows if n < y]
                    rows[max(after)].addnext(row) if after else area.insert(0, row)
                    rows[y] = row
                c = etree.Element(S + "c", r=ref)
                before = [d for d in rows[y] if d.get("r") and spot(d.get("r"))[1] < x]
                before[-1].addnext(c) if before else rows[y].insert(0, c)
                rows[y].attrib.pop("spans", None)
                have[ref] = c
            put(have[ref], edits[ref], calc.get(ref))
        for ref, v in calc.items():
            if ref in have and ref not in edits and have[ref].find(S + "f") is not None:
                cache(have[ref], v)
        if have and (d := root.find(S + "dimension")) is not None:
            at = [spot(r) for r in have]
            d.set("ref", f"A1:{get_column_letter(max(a[1] for a in at))}{max(a[0] for a in at)}")
        parts[path] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    if changed:
        # The old order of calculation no longer fits. Excel makes a new one and calculates when it opens the file.
        for p in [p for p in parts if p.lower().endswith("calcchain.xml")]:
            del parts[p]
            order.remove(p)
            for q, tag in (("[Content_Types].xml", "PartName"), ("xl/_rels/workbook.xml.rels", "Target")):
                r = etree.fromstring(parts[q], safe)
                for x in list(r):
                    if (x.get(tag) or "").lower().endswith("calcchain.xml"):
                        r.remove(x)
                parts[q] = etree.tostring(r, xml_declaration=True, encoding="UTF-8", standalone=True)
        pr = book.find(S + "calcPr")
        if pr is None:
            pr = etree.Element(S + "calcPr")
            later = [x for x in book if etree.QName(x).localname in ("oleSize", "customWorkbookViews", "pivotCaches", "smartTagPr", "smartTagTypes", "webPublishing", "fileRecoveryPr", "webPublishObjects", "extLst")]
            later[0].addprevious(pr) if later else book.append(pr)
        pr.set("fullCalcOnLoad", "1")
        parts["xl/workbook.xml"] = etree.tostring(book, xml_declaration=True, encoding="UTF-8", standalone=True)
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n in order:
            z.writestr(n, parts[n])
    return b.getvalue()


def save_grid(rows, ext, mark=","):
    """A table that did not come from an Excel file: [[value, ...], ...]"""
    if ext in ("csv", "tsv"):
        out = io.StringIO()
        w = csv.writer(out, delimiter="\t" if ext == "tsv" else mark if mark in ",;" else ",", lineterminator="\r\n")
        w.writerows([["" if v is None else v for v in r] for r in rows])
        return ("\ufeff" + out.getvalue()).encode("utf-8")
    out = io.StringIO()
    csv.writer(out).writerows([["" if v is None else v for v in r] for r in rows])
    return filemaker.make_xlsx("## Sheet: Sheet1\n" + out.getvalue())


# ---------- PowerPoint ----------

def deck(data):
    from pptx import Presentation
    return Presentation(io.BytesIO(data))


def hex_of(fn):
    try:
        return str(fn())
    except Exception:       # a theme colour, or none
        return ""


def frame(tf, size, col):
    """The paragraphs of a text box: [{t, z, c, b, i, a, d}]"""
    out = []
    for p in tf.paragraphs:
        r = p.runs[0].font if p.runs else p.font
        z = r.size or p.font.size
        out.append({"t": "".join(x.text for x in p.runs) if p.runs else "", "z": z.pt if z else size, "c": hex_of(lambda: r.color.rgb) or hex_of(lambda: p.font.color.rgb) or col,
                    "b": bool(r.bold if r.bold is not None else p.font.bold), "i": bool(r.italic), "a": {2: "center", 3: "right", 4: "justify"}.get(int(p.alignment or 0), ""),
                    "r": [{"t": x.text, "b": bool(x.font.bold), "i": bool(x.font.italic), "c": hex_of(lambda: x.font.color.rgb)} for x in p.runs] if len(p.runs) > 1 else [],
                    "lock": int(any(x.tag.rsplit("}", 1)[-1] not in ("pPr", "r", "endParaRPr") for x in p._p))})
    return out


def open_pptx(data):
    p = deck(data)
    w, h, slides, room = p.slide_width, p.slide_height, [], 9_000_000
    for s in p.slides:
        shapes = []
        for sh in s.shapes:
            if sh.width is None or sh.left is None:
                continue
            o = {"id": sh.shape_id, "x": sh.left / w * 100, "y": sh.top / h * 100, "w": sh.width / w * 100, "h": sh.height / h * 100}
            if sh.has_text_frame:
                title = sh.is_placeholder and int(sh.placeholder_format.type or 0) in (1, 3)
                fill = hex_of(lambda: sh.fill.fore_color.rgb if sh.fill.type == 1 else 1 / 0)
                shapes.append({**o, "kind": "text", "f": fill, "p": frame(sh.text_frame, 40 if title else 24 if sh.is_placeholder else 18, "")})
            elif getattr(sh, "has_table", False) and sh.has_table:
                shapes.append({**o, "kind": "table", "rows": [[{"f": hex_of(lambda: c.fill.fore_color.rgb if c.fill.type == 1 else 1 / 0), "p": frame(c.text_frame, 18, "")} for c in r.cells] for r in sh.table.rows]})
            elif sh.shape_type == 13 and sh.image.content_type in PICTURES and len(sh.image.blob) < room:
                room -= len(sh.image.blob)
                shapes.append({**o, "kind": "picture", "src": f"data:{sh.image.content_type};base64,{base64.b64encode(sh.image.blob).decode()}"})
            else:
                shapes.append({**o, "kind": "other", "name": "Chart" if getattr(sh, "has_chart", False) and sh.has_chart else "Drawing"})
        bg = hex_of(lambda: s.background.fill.fore_color.rgb if s.background.fill.type == 1 else 1 / 0) if s._element.cSld.find("{*}bg") is not None else ""
        slides.append({"bg": bg, "shapes": shapes, "notes": s.notes_slide.notes_text_frame.text if s.has_notes_slide and s.notes_slide.notes_text_frame is not None else ""})
    return {"kind": "slides", "slides": slides, "ratio": w / h, "points": w / 12700, "ext": "pptx"}


def retext(tf, lines):
    """New words in a text box. A paragraph keeps the look of its first letters."""
    ps = list(tf.paragraphs)
    for i, t in enumerate(lines):
        t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(t))
        if i >= len(ps):
            x = copy.deepcopy(ps[-1]._p)
            ps[-1]._p.addnext(x)
            ps = list(tf.paragraphs)
        p = ps[i]
        if "".join(r.text for r in p.runs) == t:
            continue
        if p.runs:
            p.runs[0].text = t
            for r in p.runs[1:]:
                p._p.remove(r._r)
        elif t:
            p.add_run().text = t
    for p in ps[max(1, len(lines)):]:
        p._p.getparent().remove(p._p)


def save_pptx(data, edits):
    """edits: [{slide, id, lines} or {slide, id, row, col, lines} or {slide, notes}]"""
    p = deck(data)
    slides = list(p.slides)
    for e in edits:
        s = slides[int(e["slide"])]
        if "notes" in e:
            s.notes_slide.notes_text_frame.text = str(e["notes"])
            continue
        sh = next((x for x in s.shapes if x.shape_id == e["id"]), None)
        if sh is None:
            continue
        retext(sh.table.cell(int(e["row"]), int(e["col"])).text_frame if "row" in e else sh.text_frame, e["lines"] or [""])
    b = io.BytesIO()
    p.save(b)
    return b.getvalue()


# ---------- one door for saving ----------

def save_file(name, data, j):
    """(bytes) of the file called name. data is the original file or b''. j is what the screen sent."""
    e, kind = filemaker.ext_of(name), j.get("kind")
    old = filemaker.ext_of(str(j.get("from") or ""))
    if data and old in ("docx", "xlsx", "pptx"):
        check_zip(data)
    word = data if old == "docx" else b""
    if kind == "doc":
        blocks = j.get("blocks") or []
        if e == "docx":
            return save_docx(word, blocks)
        if e == "pdf":
            return to_pdf(blocks, name.rsplit(".", 1)[0], word)
        if e in ("md", "txt"):
            return to_markdown(blocks).encode("utf-8")
    if kind == "sheet":
        if e == "xlsx" and old == "xlsx" and data:
            return save_xlsx(data, j.get("sheets") or [])
        if e in ("xlsx", "csv", "tsv"):
            return save_grid(j.get("rows") or [], e, j.get("mark") or ",")
    if kind == "slides" and e == "pptx" and data:
        return save_pptx(data, j.get("edits") or [])
    raise ValueError(f"This cannot be saved as .{e}.")
