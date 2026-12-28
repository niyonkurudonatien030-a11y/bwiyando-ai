"""project.py - the .inganzo project file and the share page.

An .inganzo file is a ZIP (like .docx and .mscz) holding everything one work needs:

    manifest.json        title, author, version, which parts exist
    text.html            the poem or song text from the Writer
    score.json           the score in Inganzo's own form (exact)
    score.musicxml       the same score for other programs (MuseScore etc.)
    paint/layer-N.png    each painting layer, bottom first
    paint/layers.json    names, visibility and opacity of the layers
"""
import base64
import io
import json
import zipfile
from html import escape
from .score import Score
from . import musicxml, engrave

VERSION = "1.0"


def _png_bytes(data_url: str) -> bytes:
    return base64.b64decode(data_url.split(",", 1)[1]) if data_url and "," in data_url else b""


def save(project: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        layers = project.get("paint", {}).get("layers", [])
        manifest = {"app": "Inganzo Studio", "version": VERSION, "title": project.get("title", "Untitled"),
                    "author": project.get("author", ""), "has": {"text": bool(project.get("text")),
                    "score": bool(project.get("score")), "paint": bool(layers)}}
        z.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        z.writestr("text.html", project.get("text", ""))
        if project.get("score"):
            sc = Score.from_dict(project["score"])
            z.writestr("score.json", sc.to_json())
            z.writestr("score.musicxml", musicxml.to_musicxml(sc))
        meta = []
        for i, L in enumerate(layers):
            z.writestr(f"paint/layer-{i}.png", _png_bytes(L.get("png", "")))
            meta.append({k: L.get(k) for k in ("name", "visible", "opacity")})
        z.writestr("paint/layers.json", json.dumps({"width": project.get("paint", {}).get("width", 1200),
                                                    "height": project.get("paint", {}).get("height", 800),
                                                    "layers": meta}))
    return buf.getvalue()


def load(data: bytes) -> dict:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        man = json.loads(z.read("manifest.json")) if "manifest.json" in names else {}
        proj = {"title": man.get("title", "Untitled"), "author": man.get("author", ""),
                "text": z.read("text.html").decode("utf-8") if "text.html" in names else ""}
        if "score.json" in names:
            proj["score"] = Score.from_json(z.read("score.json").decode("utf-8")).to_dict()
        elif "score.musicxml" in names:
            proj["score"] = musicxml.from_musicxml(z.read("score.musicxml")).to_dict()
        if "paint/layers.json" in names:
            info = json.loads(z.read("paint/layers.json"))
            layers = []
            for i, m in enumerate(info.get("layers", [])):
                png = z.read(f"paint/layer-{i}.png")
                layers.append(dict(m, png="data:image/png;base64," + base64.b64encode(png).decode()))
            proj["paint"] = {"width": info.get("width"), "height": info.get("height"), "layers": layers}
    return proj


def share_page(project: dict, wav_bytes: bytes = None, merged_png: str = None) -> bytes:
    """One self-contained HTML file with the poem, the picture, the score and its sound.
    It opens in any phone browser, so it can be sent on WhatsApp or by e-mail."""
    title = escape(project.get("title", "Untitled"))
    author = escape(project.get("author", ""))
    parts = [f"<h1>{title}</h1>", f"<p class='by'>{author}</p>" if author else ""]
    if merged_png:
        parts.append(f"<img src='{merged_png}' alt='painting'>")
    if project.get("text"):
        parts.append(f"<section class='poem'>{project['text']}</section>")
    if project.get("score"):
        svg, _ = engrave.to_svg(Score.from_dict(project["score"]), page_w=794)
        parts.append(f"<section class='score'>{svg}</section>")
    if wav_bytes:
        b64 = base64.b64encode(wav_bytes).decode()
        parts.append(f"<audio controls src='data:audio/wav;base64,{b64}'></audio>")
    css = ("body{margin:0;font:17px/1.6 Georgia,serif;background:#faf6f0;color:#1d1a17}"
           "main{max-width:820px;margin:auto;padding:24px 16px}h1{font-size:34px;margin:.2em 0}"
           ".by{color:#7a6b5a;margin-top:0}img,svg{max-width:100%;height:auto;border-radius:8px}"
           ".poem{white-space:normal;margin:24px 0}.score{background:#fff;padding:8px;border-radius:8px}"
           "audio{width:100%;margin:16px 0}footer{color:#7a6b5a;font-size:13px;margin-top:32px}")
    html = (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'><title>{title}</title>"
            f"<style>{css}</style></head><body><main>{''.join(parts)}"
            f"<footer>Made with Inganzo Studio</footer></main></body></html>")
    return html.encode("utf-8")
