"""The tools that open inside Bwiyando AI. Each one keeps its own screen in apps/<name>.

    /apps/calculator/  /apps/circuit/  /apps/p61/  /apps/urubuga/   plain pages
    /apps/indimi/      programs, run by compilers.py
    /apps/ingoma/      beats and mixing          (its server.py is loaded here)
    /apps/inganzo/     writing, painting, scores (its server.py is loaded here)
    /apps/kiyando/     language teacher, a Flask app of its own

Heavy tools are loaded the first time someone opens them, so the chat starts fast.
"""
import importlib.util
import json
import os
import re
import sys
import threading
import time

from flask import Blueprint, Response, jsonify, redirect, request, send_from_directory, session

import compilers
import db
import ikiyando

HERE = os.path.dirname(os.path.abspath(__file__))
APPS = os.path.join(HERE, "apps")
DATA = os.environ.get("DATA_DIR") or os.path.join(HERE, "data")
CODE = ("c cpp cc h hpp ino py js ts java cs go rs php rb pl sh lua r jl kt swift dart scala hs ml fs ex exs erl lisp pas f90 vb d nim zig cr "
        "groovy raku sql asm adb cob vim pony").split()

# id, name, what it does (shown to people and to the model), group, colour, file endings it opens
CATALOG = [dict(zip(("id", "name", "about", "group", "color", "opens"), x)) for x in [
    ("calculator", "Engineering calculator", "Algebra, calculus, differential equations, matrices, statistics and 106 formulas, with every step.",
     "Engineering", "blue", []),
    ("circuit", "Circuit simulator", "Place parts, wire them and watch the circuit run, with oscilloscope, spectrum and Bode plot.",
     "Engineering", "red", ["circuit"]),
    ("indimi", "Indimi", "Write and run code in 42 languages, with Python windows, charts and turtle.", "Engineering", "green", CODE),
    ("p61", "Bwiyando P61", "The screens of the digital piano you can build.", "Engineering", "orange", []),
    ("kiyando", "Kiyando Teacher", "Lessons, a 68,000-entry dictionary, a text checker, quizzes and exams.", "Languages", "gold", []),
    ("inganzo", "Inganzo Studio", "Write poems and songs, paint, and edit music scores with a piano.", "Music and art", "orange",
     ["musicxml", "mxl", "abc", "inganzo", "mid", "midi"]),
    ("ingoma", "Ingoma Studio", "Make beats, mix, master, DJ and record your voice.", "Music and art", "red", ["ingoma"]),
    ("urubuga", "Urubuga", "Search the web and read pages without adverts.", "Everyday", "blue", []),
]]
IDS = [a["id"] for a in CATALOG]
bp = Blueprint("hub", __name__)
heavy = threading.Semaphore(2)     # rendering songs and reading scanned scores needs much memory
_mods, _lock = {}, threading.Lock()
G = {}                             # filled by install(): me(), Problem, save_file ...

FONTS = "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; "
SAFE = "object-src 'none'; base-uri 'none'; frame-ancestors 'self'"
POLICY = {
    "calculator": "default-src 'self'; " + FONTS + "img-src 'self' data:; " + SAFE,
    "circuit": "default-src 'self'; script-src 'self' 'unsafe-inline'; " + FONTS + "img-src 'self' data:; " + SAFE,
    "p61": "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; " + SAFE,
    "urubuga": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; " + SAFE,
    "indimi": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; " + SAFE,
    "ingoma": "default-src 'self' blob: data:; script-src 'self' blob:; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob: data:; " + SAFE,
    "inganzo": "default-src 'self' blob: data:; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob: data:; " + SAFE,
    "kiyando": "default-src 'self'; script-src 'self' 'unsafe-inline'; " + FONTS + "img-src 'self' data:; " + SAFE,
}
# People's own programs run in these pages. "sandbox" gives them an empty origin: they cannot touch the chat.
FRAMES = {
    "run-js.html": "sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' blob:; worker-src blob:; frame-ancestors 'self'",
    "run-html.html": "sandbox allow-scripts allow-modals allow-forms; default-src https: data: blob: 'unsafe-inline' 'unsafe-eval'; frame-ancestors 'self'",
    "run-python.html": "sandbox allow-scripts allow-downloads; default-src 'none'; style-src 'unsafe-inline'; img-src data: blob:; "
                       "script-src 'self' 'unsafe-inline' 'unsafe-eval' blob: https://cdn.jsdelivr.net; worker-src blob:; "
                       "connect-src 'self' https://cdn.jsdelivr.net; frame-ancestors 'self'",
}


def load(name, folder, file="server.py"):
    """Import apps/<folder>/<file> once, under a name of its own."""
    with _lock:
        if name not in _mods:
            here = os.path.join(APPS, folder)
            if here not in sys.path:
                sys.path.append(here)
            spec = importlib.util.spec_from_file_location("bwiyando_" + name, os.path.join(here, file))
            m = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = m
            try:
                spec.loader.exec_module(m)
            except ImportError as e:
                sys.modules.pop(spec.name, None)
                raise ValueError(f"This tool needs a library that is not installed here ({e.name}).")
            _mods[name] = m
        return _mods[name]


def ingoma():
    os.environ.setdefault("INGOMA_STORE", os.path.join(DATA, "ingoma"))
    return load("ingoma", "ingoma")


def inganzo():
    return load("inganzo", "inganzo")


# ---------- pages ----------

@bp.get("/api/apps")
def catalog():
    return jsonify(CATALOG)


@bp.get("/apps/<app>")
def add_slash(app):
    return redirect(f"/apps/{app}/" + ("?" + request.query_string.decode() if request.query_string else "")) if app in IDS else ("Not found", 404)


@bp.get("/apps/<app>/", defaults={"path": "index.html"})
@bp.get("/apps/<app>/<path:path>")
def page(app, path):
    if app not in IDS or app == "kiyando":
        return "Not found", 404
    if app in ("ingoma", "inganzo") and path.startswith("api/"):
        return api(app, path[4:])
    G["me"]()
    folder = os.path.join(APPS, app, "web") if app in ("ingoma", "inganzo") else os.path.join(APPS, app)
    r = send_from_directory(folder, path)
    if app == "indimi" and path.startswith(("samples/", "python/")):
        r.headers["Content-Type"] = "text/plain; charset=utf-8"     # source code, never a page
    r.headers["Content-Security-Policy"] = FRAMES.get(path, POLICY[app]) if app == "indimi" else POLICY[app]
    r.headers["Cache-Control"] = "no-cache"
    return r


# ---------- Ingoma and Inganzo ----------

@bp.post("/apps/<app>/api/<name>")
def api(app, name):
    if app not in ("ingoma", "inganzo"):
        return jsonify(error="no such API"), 404
    G["me"]()
    if app == "ingoma" and name in ("backup", "restore"):
        # The store is shared by all visitors, so taking or replacing all of it is for the owner.
        G["owner"]()
    m = ingoma() if app == "ingoma" else inganzo()
    fn = m.ROUTES.get("/api/" + name)
    if not fn:
        return jsonify(error="no such API"), 404
    request.max_content_length = 60 * 1024 * 1024
    data = request.get_data()
    try:
        if app == "inganzo":
            args = (json.loads(data or b"{}"),)
        else:
            req = {}
            if data and request.content_type and request.content_type.startswith("application/json"):
                req, data = json.loads(data), b""
            args = ({**req, **request.args.to_dict()}, data)
        if name in ("render", "publish", "share", "omr", "analyse", "upload", "export_score"):
            with heavy:
                return jsonify(fn(*args))
        return jsonify(fn(*args))
    except Exception as e:
        return jsonify(error=str(e) or type(e).__name__), 400


@bp.get("/apps/ingoma/obj/<h>")
def media(h):
    G["me"]()
    m = ingoma()
    if not re.fullmatch(r"[0-9a-f]{64}", h) or not m.STORE.has(h):
        return "Not found", 404
    from io import BytesIO
    from flask import send_file
    mime = m.STORE.meta().get(h, {}).get("mime", "")
    if not mime.startswith(("audio/", "video/")):
        mime = "application/octet-stream"
    r = send_file(BytesIO(m.STORE.get(h)), mimetype=mime, conditional=True)
    r.headers["Content-Security-Policy"] = "sandbox"
    return r


# ---------- Indimi ----------

_runs = {}


def too_many(who, limit=20):
    now = time.time()
    if len(_runs) > 5000:
        _runs.clear()
    recent = [t for t in _runs.get(who, []) if t > now - 60]
    _runs[who] = recent + [now]
    return len(recent) >= limit


@bp.get("/apps/indimi/api/health")
def indimi_health():
    return jsonify(ok=True, local=False, python="", ownPyodide=os.path.exists(os.path.join(APPS, "indimi", "pyodide", "pyodide.js")))


@bp.get("/apps/indimi/api/versions")
def indimi_versions():
    G["me"]()
    try:
        return jsonify(versions=compilers.versions(compilers.language(request.args.get("language"))))
    except compilers.ServiceError as e:
        return jsonify(error=f"The compiler service did not work: {e}. Try again shortly."), 502
    except ValueError as e:
        return jsonify(error=str(e)), 400


@bp.post("/apps/indimi/api/run")
def indimi_run():
    G["me"]()
    j = request.get_json(silent=True) or {}
    code, stdin, version = (j.get(k) or "" for k in ("code", "stdin", "version"))
    if not all(isinstance(x, str) for x in (code, stdin, version)) or not code.strip():
        return jsonify(error="Write some code first."), 400
    if too_many(request.remote_addr):
        return jsonify(error="Too many runs. Wait a minute, then run again."), 429
    try:
        return jsonify(compilers.run(compilers.language(j.get("language")), code, stdin, version))
    except compilers.ServiceError as e:
        return jsonify(error=f"The compiler service did not work: {e}. Try again shortly."), 502
    except ValueError as e:
        return jsonify(error=str(e)), 400


# ---------- Urubuga ----------

def _web(work):
    uid = G["me"]()
    if not session.get("admin") and db.count_use(G["today"](), "web:" + uid) > 150:
        raise G["Problem"]("You have opened many pages today. Come back tomorrow.", 429)
    try:
        return jsonify(work())
    except ValueError as e:
        raise G["Problem"](str(e))


@bp.post("/apps/urubuga/api/search")
def web_search():
    import tools
    q = str((request.get_json(silent=True) or {}).get("q", "")).strip()[:300]
    return _web(lambda: [{"title": t, "url": u, "text": s} for t, u, s in tools.web_search(q)])


@bp.post("/apps/urubuga/api/read")
def web_read():
    import tools
    url = str((request.get_json(silent=True) or {}).get("url", "")).strip()[:2000]

    def work():
        title, text = tools.page_text(url)
        return {"title": title, "text": text[:200_000], "url": url if re.match(r"https?://", url, re.I) else "https://" + url}
    return _web(work)


@bp.get("/apps/urubuga/desktop")
def desktop():
    G["me"]()
    return send_from_directory(os.path.join(HERE, "knowledge", "urubuga"), "browser.py", as_attachment=True, mimetype="application/octet-stream")


# ---------- Kiyando Teacher ----------

def kiyando_app():
    ikiyando.ready()
    first = "kiyando" not in _mods
    m = load("kiyando", "kiyando", "app.py").app
    if first:
        m.config.update(SESSION_COOKIE_NAME="kiyando", SESSION_COOKIE_PATH="/apps/kiyando", SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")),
                        MAX_CONTENT_LENGTH=2 * 1024 * 1024)
        m.secret_key = "kiyando:" + str(G["app"].secret_key)
    return m


class Mount:
    """Hands /apps/kiyando/... to the teacher app, for people who may use the site."""

    def __init__(self, app):
        self.app, self.inner = app, app.wsgi_app

    def __call__(self, environ, start):
        path = environ.get("PATH_INFO", "")
        if not path.startswith("/apps/kiyando/"):
            return self.inner(environ, start)
        with self.app.request_context(environ):
            owner = bool(session.get("admin"))
            if G["access"] and not owner and not session.get("in"):
                return Response("Enter the access code in Bwiyando AI first.", 401, mimetype="text/plain")(environ, start)
        inner = {**environ, "SCRIPT_NAME": environ.get("SCRIPT_NAME", "") + "/apps/kiyando", "PATH_INFO": path[len("/apps/kiyando"):], "bwiyando.owner": owner}
        inner.pop("werkzeug.request", None)

        def begin(status, headers, exc=None):
            headers += [("Content-Security-Policy", POLICY["kiyando"]), ("X-Content-Type-Options", "nosniff"), ("Referrer-Policy", "same-origin")]
            return start(status, headers, exc)
        return kiyando_app().wsgi_app(inner, begin)


def install(app, **shared):
    G.update(shared, app=app)
    app.register_blueprint(bp)
    app.wsgi_app = Mount(app)
