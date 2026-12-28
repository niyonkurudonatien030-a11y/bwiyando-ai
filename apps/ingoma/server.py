"""server.py - Ingoma Studio's local server. Run:  python server.py   (opens the browser)

The browser does everything that must be live: playing the Studio, the DJ decks, the
video, recording the microphone. This server does the heavy and lasting work: analysing
tracks, rendering and mastering songs, keeping media and projects, forks and the feed.
On your computer it listens on 127.0.0.1 only. When the PORT variable is set (Render),
it listens on 0.0.0.0:$PORT with upload and storage limits.
"""
import base64
import json
import mimetypes
import os
import re
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ingoma import analysis, audio, instruments, project  # noqa: E402
from ingoma.store import Store  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HERE, "web")
STORE = Store(os.environ.get("INGOMA_STORE", os.path.join(HERE, "ingoma_data")))
CLOUD = bool(os.environ.get("PORT"))       # Render (and most hosts) set PORT; then we serve the world
MAX_BODY = int(os.environ.get("MAX_UPLOAD_MB", "60" if CLOUD else "1024")) * 1024 * 1024
STORE_MAX = int(os.environ.get("STORE_MAX_MB", "400" if CLOUD else "100000")) * 1024 * 1024
NOTICE = os.environ.get("STORAGE_NOTICE", "1" if CLOUD else "0") == "1"


def store_bytes():
    total = 0
    for d, _, fs in os.walk(STORE.root):
        for f in fs:
            try:
                total += os.path.getsize(os.path.join(d, f))
            except OSError:
                pass
    return total
LOCK = threading.Lock()                 # the store's meta.json is written by one request at a time


def load_audio(h):
    return audio.read_wav(STORE.get(h))


# ---------------------------------------------------------------- API
def api_demo(req, body):
    return project.demo_project()


def api_sounds(req, body):
    """The eight drums as WAV, so the browser plays exactly the sounds the renderer uses."""
    return {d: base64.b64encode(audio.write_wav(instruments.drum(d, 1.0, i + 1))).decode() for i, d in enumerate(instruments.DRUMS)}


def api_config(req, body):
    return {"cloud": CLOUD, "notice": NOTICE, "maxUploadMB": MAX_BODY // 2**20}


def api_backup(req, body):
    """Everything in the store as one zip (base64), so free-plan users can keep their work."""
    import zipfile, io
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for d, _, fs in os.walk(STORE.root):
            for f in fs:
                full = os.path.join(d, f)
                rel = os.path.relpath(full, STORE.root).replace(os.sep, "/")
                if not rel.endswith(".tmp"):
                    z.write(full, rel)
    return {"file": base64.b64encode(buf.getvalue()).decode(), "name": "ingoma-backup.zip"}


BACKUP_NAMES = re.compile(r"(objects/[0-9a-f]{2}/[0-9a-f]{62}|objects/meta\.json|projects/\w{1,64}\.json|"
                          r"history/\w{1,64}/\d{1,6}\.json|feed\.json)")


def api_restore(req, body):
    """Put a backup zip back. Only the store's own file names are accepted (no '../' tricks)."""
    import zipfile, io
    if store_bytes() + len(body) > STORE_MAX:
        raise ValueError("the server store is full")
    n = 0
    with zipfile.ZipFile(io.BytesIO(body)) as z, LOCK:
        for info in z.infolist():
            if not BACKUP_NAMES.fullmatch(info.filename) or info.file_size > MAX_BODY * 4:
                continue
            data = z.read(info)
            if info.filename == "objects/meta.json":
                merged = STORE.meta()
                merged.update(json.loads(data))
                data = json.dumps(merged).encode()
            STORE._write(os.path.join(STORE.root, *info.filename.split("/")), data)
            n += 1
    return {"restored": n}


def api_upload(req, body):
    if store_bytes() + len(body) > STORE_MAX:
        raise ValueError("the server store is full: download a backup and ask the owner to restart it")
    name = req.get("name", "file")
    mime = req.get("mime") or mimetypes.guess_type(name)[0] or "application/octet-stream"
    with LOCK:
        h = STORE.put(body, name, mime)
    info = None
    if body[:4] == b"RIFF":                              # WAV: analyse right away
        info = analysis.analyse(audio.read_wav(body))
        with LOCK:
            STORE.set_info(h, info)
    return {"hash": h, "info": info}


def api_analyse(req, body):
    """Body: raw float32 mono samples at `sr` (the browser decodes MP3, M4A, video... and sends this)."""
    sr = int(req.get("sr", 22050))
    m = np.frombuffer(body[:len(body) // 4 * 4], "<f4").astype(np.float64)
    info = analysis.analyse(m, sr)
    if req.get("hash"):
        with LOCK:
            STORE.set_info(req["hash"], info)
    return info


def api_library(req, body):
    out = []
    for h, m in STORE.meta().items():
        info = m.get("info") or {}
        out.append({"hash": h, "name": m.get("name", ""), "mime": m.get("mime", ""), "size": m.get("size", 0), "added": m.get("added", 0),
                    "bpm": info.get("bpm"), "key": info.get("key"), "camelot": info.get("camelot"), "lufs": info.get("lufs"),
                    "duration": info.get("duration"), "firstBeat": info.get("firstBeat"), "wave": info.get("wave"), "waveLow": info.get("waveLow")})
    return sorted(out, key=lambda x: -x["added"])


def _render(p, mstr=None):
    mix, stems = project.render(p, load_audio)
    report = None
    if mstr:
        mix, report = project.master(mix, mstr.get("preset", "Balanced"), float(mstr.get("target", -14)))
    wav = audio.write_wav(mix)
    info = analysis.analyse(mix)
    with LOCK:
        h = STORE.put(wav, (p.get("title") or "song") + (" (master)" if mstr else "") + ".wav", "audio/wav", info)
    return h, report, info, stems


def api_render(req, body):
    h, report, info, stems = _render(req["project"], req.get("master"))
    out = {"hash": h, "report": report, "info": {k: info[k] for k in ("bpm", "key", "camelot", "lufs", "duration", "peakDb")}}
    if req.get("stems"):
        names = [t["name"] for t in req["project"]["mixer"][1:]]
        out["stems"] = []
        for n, s in zip(names, stems):
            with LOCK:
                out["stems"].append({"name": n, "hash": STORE.put(audio.write_wav(s), f"{req['project'].get('title', 'song')} - {n}.wav", "audio/wav")})
    return out


def api_midi(req, body):
    return {"midi": base64.b64encode(project.to_midi(req["project"])).decode()}


def api_save(req, body):
    with LOCK:
        pid = STORE.save_project(req["project"])
    return {"id": pid, "version": STORE.versions(pid)}


def api_projects(req, body):
    return STORE.list_projects()


def api_load(req, body):
    return STORE.load_project(req["id"])


def api_fork(req, body):
    with LOCK:
        return {"id": STORE.fork(req["id"], req.get("owner", "Me"))}


def api_publish(req, body):
    p = STORE.load_project(req["id"])
    h, _, _, _ = _render(p, {"preset": "Balanced", "target": -14})
    with LOCK:
        STORE.publish(req["id"], req.get("caption", ""), h)
    return {"ok": True, "audio": h}


def api_feed(req, body):
    return STORE.feed()


def api_share(req, body):
    """One HTML page with the mastered song inside (base64 WAV), title and caption: send it on WhatsApp."""
    p = STORE.load_project(req["id"]) if req.get("id") else req["project"]
    h, report, info, _ = _render(p, {"preset": "Balanced", "target": -14})
    wav = base64.b64encode(STORE.get(h)).decode()
    esc = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;")
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(p.get('title', 'Song'))}</title><style>body{{font-family:system-ui,sans-serif;background:#14100c;color:#f6efe4;max-width:640px;margin:auto;padding:24px}}
h1{{color:#f5b800}}.m{{color:#b9ad9c}}audio{{width:100%;margin:18px 0}}</style></head><body>
<h1>{esc(p.get('title', 'Song'))}</h1><p class="m">{esc(p.get('owner', ''))} &middot; {info['bpm']:.0f} BPM &middot; {esc(info['key'])} &middot; {info['lufs']} LUFS</p>
<audio controls src="data:audio/wav;base64,{wav}"></audio><p>{esc(req.get('caption', ''))}</p><p class="m"><small>Made with Ingoma Studio</small></p></body></html>"""
    return {"html": html}


ROUTES = {"/api/demo": api_demo, "/api/sounds": api_sounds, "/api/upload": api_upload, "/api/analyse": api_analyse,
          "/api/library": api_library, "/api/render": api_render, "/api/midi": api_midi, "/api/save": api_save,
          "/api/projects": api_projects, "/api/load": api_load, "/api/fork": api_fork, "/api/publish": api_publish,
          "/api/feed": api_feed, "/api/share": api_share,
          "/api/config": api_config, "/api/backup": api_backup, "/api/restore": api_restore}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, mime="application/json", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/healthz":
            return self._send(200, b"ok", "text/plain")
        if path.startswith("/obj/"):
            return self._object(path[5:])
        if path.startswith("/api/"):
            return self._api(path, b"")
        if path == "/":
            path = "/index.html"
        f = os.path.normpath(os.path.join(WEB, path.lstrip("/")))
        if not f.startswith(WEB + os.sep) or not os.path.isfile(f):
            return self._send(404, b"not found", "text/plain")
        with open(f, "rb") as fh:
            self._send(200, fh.read(), mimetypes.guess_type(f)[0] or "application/octet-stream")

    do_HEAD = do_GET

    def _object(self, h):
        """Media with HTTP Range support, so <audio> and <video> can seek without loading everything."""
        if not re.fullmatch(r"[0-9a-f]{64}", h) or not STORE.has(h):
            return self._send(404, b"no such object", "text/plain")
        data = STORE.get(h)
        mime = STORE.meta().get(h, {}).get("mime", "application/octet-stream")
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes="):
            a, _, b = rng[6:].partition("-")
            start = int(a) if a else max(0, len(data) - int(b))
            end = int(b) if (a and b) else len(data) - 1
            end = min(end, len(data) - 1)
            return self._send(206, data[start:end + 1], mime, {"Content-Range": f"bytes {start}-{end}/{len(data)}", "Accept-Ranges": "bytes"})
        self._send(200, data, mime, {"Accept-Ranges": "bytes"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        if n > MAX_BODY:
            return self._send(413, b'{"error":"file too large"}')
        body = self.rfile.read(n) if n else b""
        self._api(self.path, body)

    def _api(self, path, body):
        route, _, query = path.partition("?")
        fn = ROUTES.get(route)
        if fn is None:
            return self._send(404, b'{"error":"no such API"}')
        try:
            req = {}
            if self.headers.get("Content-Type", "").startswith("application/json") and body:
                req = json.loads(body)
                body = b""
            for kv in query.split("&"):
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    from urllib.parse import unquote
                    req[k] = unquote(v)
            res = fn(req, body)
            self._send(200, json.dumps(res, ensure_ascii=False).encode("utf-8"))
        except Exception as e:                                 # report the error on screen instead of crashing
            self._send(500, json.dumps({"error": f"{type(e).__name__}: {e}"}).encode())


def main():
    port = int(os.environ.get("PORT") or os.environ.get("INGOMA_PORT", "8766"))
    host = "0.0.0.0" if CLOUD else "127.0.0.1"       # on your laptop, nobody else can reach it
    srv = ThreadingHTTPServer((host, port), Handler)
    url = f"http://127.0.0.1:{port}/"
    print(f"Ingoma Studio is running at {url}  (Ctrl+C to stop)", flush=True)
    if not CLOUD and "--no-browser" not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
