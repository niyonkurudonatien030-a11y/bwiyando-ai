"""server.py - Inganzo Studio, the runnable version.

    python server.py            then open http://localhost:8765 (opens by itself)

Python does the heavy work (engraving, file formats, sound, OMR, PDF, DOCX);
the screens are HTML/CSS/JavaScript in the browser.  Only the standard library
is needed for the server itself; see requirements.txt for the rest.
"""
import base64
import json
import mimetypes
import os
import sys
import threading
import traceback
import webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from inganzo.score import Score, demo_score              # noqa: E402
from inganzo import musicxml, midi, abc, engrave, synth, docs, project, omr  # noqa: E402

WEB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
CLOUD = bool(os.environ.get("PORT"))      # Render and most hosts set PORT
PORT = int(os.environ.get("PORT") or os.environ.get("INGANZO_PORT", "8765"))
MAX_BODY = int(os.environ.get("MAX_UPLOAD_MB", "40" if CLOUD else "200")) * 1024 * 1024


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


# ------------------------------------------------------------------ API handlers
def api_demo(req):
    return {"score": demo_score().to_dict()}


def api_engrave(req):
    sc = Score.from_dict(req["score"])
    sel = tuple(req["selected"]) if req.get("selected") else None
    cur = tuple(req["cursor"]) if req.get("cursor") else None
    play = tuple(req["playing"]) if req.get("playing") else None
    svg, geo = engrave.to_svg(sc, selected=sel, cursor=cur, playing=play, page_w=req.get("width", 794))
    return {"svg": svg, "geometry": geo}


def api_export_score(req):
    sc = Score.from_dict(req["score"])
    kind = req["type"]
    name = (sc.title or "score").replace("/", "-")
    if kind == "musicxml":
        return {"file": b64(musicxml.to_musicxml(sc)), "name": name + ".musicxml", "mime": "application/vnd.recordare.musicxml+xml"}
    if kind == "mxl":
        return {"file": b64(musicxml.to_mxl(sc)), "name": name + ".mxl", "mime": "application/vnd.recordare.musicxml"}
    if kind == "midi":
        return {"file": b64(midi.to_midi(sc)), "name": name + ".mid", "mime": "audio/midi"}
    if kind == "abc":
        return {"file": b64(abc.to_abc(sc).encode()), "name": name + ".abc", "mime": "text/plain"}
    if kind == "svg":
        svg, _ = engrave.to_svg(sc)
        return {"file": b64(svg.encode()), "name": name + ".svg", "mime": "image/svg+xml"}
    if kind == "pdf":
        import io
        buf = io.BytesIO()
        engrave.to_pdf(sc, buf)
        return {"file": b64(buf.getvalue()), "name": name + ".pdf", "mime": "application/pdf"}
    if kind == "wav":
        return {"file": b64(synth.score_to_wav(sc)), "name": name + ".wav", "mime": "audio/wav"}
    raise ValueError("unknown export type " + kind)


def api_export_text(req):
    html, kind = req.get("html", ""), req["type"]
    title = req.get("title", "Untitled")
    if kind == "docx":
        return {"file": b64(docs.html_to_docx(html, title)), "name": title + ".docx",
                "mime": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
    if kind == "pdf":
        return {"file": b64(docs.html_to_pdf(html, title)), "name": title + ".pdf", "mime": "application/pdf"}
    if kind == "txt":
        return {"file": b64(docs.html_to_text(html).encode()), "name": title + ".txt", "mime": "text/plain"}
    if kind == "md":
        return {"file": b64(docs.html_to_markdown(html).encode()), "name": title + ".md", "mime": "text/markdown"}
    if kind == "html":
        page = f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{title}</title></head><body>{html}</body></html>"
        return {"file": b64(page.encode()), "name": title + ".html", "mime": "text/html"}
    raise ValueError("unknown text type " + kind)


def api_open(req):
    """Open any supported file: decide by extension what it becomes."""
    name = req["name"]
    data = base64.b64decode(req["data"])
    ext = os.path.splitext(name)[1].lower()
    if ext in (".musicxml", ".xml", ".mxl"):
        return {"kind": "score", "score": musicxml.from_musicxml(data).to_dict()}
    if ext in (".mid", ".midi"):
        return {"kind": "score", "score": midi.from_midi(data, os.path.splitext(name)[0]).to_dict()}
    if ext == ".abc":
        return {"kind": "score", "score": abc.from_abc(data.decode("utf-8", "replace")).to_dict()}
    if ext == ".inganzo":
        return {"kind": "project", "project": project.load(data)}
    if ext == ".docx":
        return {"kind": "text", "html": docs.docx_to_html(data)}
    if ext in (".txt", ".md"):
        return {"kind": "text", "html": docs.text_to_html(data.decode("utf-8", "replace"))}
    if ext in (".html", ".htm"):
        return {"kind": "text", "html": data.decode("utf-8", "replace")}
    if ext in (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"):
        mime = mimetypes.guess_type(name)[0] or "image/png"
        return {"kind": "image", "url": f"data:{mime};base64,{req['data']}"}
    if ext == ".pdf":
        import tempfile, cv2
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(data)
            path = f.name
        pages = omr.pdf_pages(path, dpi=110)
        os.unlink(path)
        urls = []
        for p in pages[:20]:
            ok, png = cv2.imencode(".png", p)
            urls.append("data:image/png;base64," + b64(png.tobytes()))
        return {"kind": "pdf", "pages": urls, "name": name}
    if ext == ".mscz":
        raise ValueError("MuseScore files: in MuseScore choose File > Export > MusicXML, then open the .mxl here.")
    raise ValueError(f"Inganzo Studio cannot open {ext} files yet.")


def api_omr(req):
    import tempfile
    data = base64.b64decode(req["data"])
    suffix = os.path.splitext(req["name"])[1].lower() or ".pdf"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
        f.write(data)
        path = f.name
    try:
        sc, rep = omr.recognise_file(path, grand_staff=req.get("grand", "auto"))
    finally:
        os.unlink(path)
    sc.title = os.path.splitext(req["name"])[0]
    return {"score": sc.to_dict(), "report": rep}


def api_save_project(req):
    return {"file": b64(project.save(req["project"])), "name": req["project"].get("title", "Untitled") + ".inganzo",
            "mime": "application/zip"}


def api_share(req):
    proj = req["project"]
    wav = synth.score_to_wav(Score.from_dict(proj["score"])) if proj.get("score") and req.get("audio", True) else None
    page = project.share_page(proj, wav, req.get("merged_png"))
    return {"file": b64(page), "name": proj.get("title", "Untitled") + " - share.html", "mime": "text/html"}


def api_text_to_lyrics(req):
    return {"syllables": docs.syllables(req.get("text", ""))}


ROUTES = {"/api/demo": api_demo, "/api/engrave": api_engrave, "/api/export_score": api_export_score,
          "/api/export_text": api_export_text, "/api/open": api_open, "/api/omr": api_omr,
          "/api/save_project": api_save_project, "/api/share": api_share, "/api/syllables": api_text_to_lyrics}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass                                           # keep the console quiet

    def _send(self, code, body: bytes, mime="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/healthz":
            return self._send(200, b"ok", "text/plain")
        if path == "/":
            path = "/index.html"
        full = os.path.normpath(os.path.join(WEB, path.lstrip("/")))
        if not full.startswith(WEB + os.sep) or not os.path.isfile(full):
            return self._send(404, b"not found", "text/plain")
        with open(full, "rb") as f:
            self._send(200, f.read(), mimetypes.guess_type(full)[0] or "application/octet-stream")

    def do_POST(self):
        fn = ROUTES.get(self.path)
        if fn is None:
            return self._send(404, b'{"error":"no such API"}')
        n = int(self.headers.get("Content-Length", "0"))
        if n > MAX_BODY:
            return self._send(413, b'{"error":"file too large"}')
        try:
            req = json.loads(self.rfile.read(n) or b"{}")
            res = fn(req)
            self._send(200, json.dumps(res, ensure_ascii=False).encode("utf-8"))
        except Exception as e:                      # report the error to the screen
            traceback.print_exc()
            self._send(400, json.dumps({"error": str(e)}).encode("utf-8"))


def main():
    host = "0.0.0.0" if CLOUD else "127.0.0.1"
    srv = ThreadingHTTPServer((host, PORT), Handler)
    url = f"http://localhost:{PORT}"
    print(f"Inganzo Studio is running at {url}  (Ctrl+C to stop)", flush=True)
    if not CLOUD and "--no-browser" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
