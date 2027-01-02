"""The tools that open inside Bwiyando AI, and the sister websites. Each tool keeps its own screen in apps/<name>.

    /apps/calculator/  /apps/circuit/  /apps/p61/  /apps/urubuga/   plain pages
    /apps/indimi/      programs, run by compilers.py
    /apps/ingoma/      beats and mixing          (its server.py is loaded here)
    /apps/inganzo/     writing, painting, scores (its server.py is loaded here)
    /apps/kiyando/     language teacher, a Flask app of its own
    /apps/inkoranya/   reference dictionary, on the words of Kiyando Teacher (ikiyando.py)
    /apps/inyandiko/   Word, Excel, PowerPoint, PDF and text files (docs.py)
    /apps/ifoto/       photo editor; its server.py asks the image model

Heavy tools are loaded the first time someone opens them, so the chat starts fast.
"""
import hmac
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
import keep

HERE = os.path.dirname(os.path.abspath(__file__))
APPS = os.path.join(HERE, "apps")
DATA = os.environ.get("DATA_DIR") or os.path.join(HERE, "data")
CODE = ("c cpp cc h hpp ino py js ts java cs go rs php rb pl sh lua r jl kt swift dart scala hs ml fs ex exs erl lisp pas f90 vb d nim zig cr "
        "groovy raku sql asm adb cob vim pony").split()

# id, name, what it does (shown to people and to the model), the same in Kinyarwanda, group, colour, file endings it opens.
# The order here is the order that people see.
CATALOG = [dict(zip(("id", "name", "about", "about_rw", "group", "color", "opens"), x)) for x in [
    ("ingazi", "Ingazi", "Professional network: skills with evidence, jobs, services, market, groups and courses.",
     "Ihuriro ry'abanyamwuga: ubushobozi bufite ibimenyetso, akazi, serivisi, isoko, amatsinda n'amasomo.", "Business and community", "blue", []),
    ("amatashield", "AmataShield", "Milk deals that farmers, collectors, drivers and buyers record together.",
     "Amasezerano y'amata yandikwa hamwe n'aborozi, abakusanya, abashoferi n'abaguzi.", "Business and community", "green", []),
    ("akera", "Akera", "Farm market for food, animals and materials, with vets and agronomists.",
     "Isoko ry'ibiribwa, amatungo n'ibikoresho by'ubuhinzi, hamwe na ba veterineri n'abagoronome.", "Business and community", "gold", []),
    ("calculator", "Engineering calculator", "Algebra, calculus, differential equations, matrices, statistics and 106 formulas, with every step.",
     "Aljebure, calculus, inganyagaciro diferansiyeli, matrice, ibarurishamibare n'amahame 106, n'intambwe zose.", "Engineering", "blue", []),
    ("kubara", "Kubara Lab", "Scientific computing in your browser: MATLAB-style scripts, plots, circuit and transistor analysis, signals, control and digital logic.",
     "Imibare ya gihanga muri browser: scripts zisa na MATLAB, ibishushanyo, isesengura ry'inziga na transistor, signals, control n'ibyuma bya digital.", "Engineering", "blue", ["m"]),
    ("kubarac", "Kubara Circuits", "The circuit simulator: schematic, breadboard, bench instruments, PCB, HDL, physics and EM labs, on Donatien\'s own engines.",
     "Shushanya inziga, uzigerageze na engines za Donatien za analog na digital, urebe waveforms, logic n'imiterere y'ibyuma.", "Engineering", "green", ["kubara"]),
    ("circuit", "Circuit animator", "Place parts, wire them and watch the circuit run, with oscilloscope, spectrum and Bode plot.",
     "Shyiraho ibice, ubihuze urebe inzira y'amashanyarazi ikora, harimo oscilloscope, spectrum na Bode plot.", "Engineering", "red", ["circuit"]),
    ("pie", "Bwiyando PIE", "Programming help that works without an AI key: examples, debugging, web projects and courses for C, C++, Python, JavaScript, HTML, CSS and SQL.",
     "Ubufasha mu kwandika porogaramu budasaba urufunguzo rwa AI: ingero, gukosora amakosa, imishinga y'imbuga n'amasomo ya C, C++, Python, JavaScript, HTML, CSS na SQL.", "Engineering", "blue", []),
    ("indimi", "Indimi", "Write and run code in 42 languages, with Python windows, charts and turtle.",
     "Andika kandi ukoreshe kode mu ndimi 42, harimo Python ifite windows, charts na turtle.", "Engineering", "green", CODE + ["html", "htm"]),
    ("p61", "Bwiyando P61", "The screens of the digital piano you can build.", "Amashusho ya piano ya elegitoroniki ushobora kwiyubakira.",
     "Engineering", "orange", []),
    ("inganzo", "Inganzo Studio", "Write poems and songs, paint, and edit music scores with a piano.",
     "Andika imivugo n'indirimbo, shushanya, unandike amanota y'umuziki ukoresheje piano.", "Music and art", "orange", ["musicxml", "mxl", "abc", "inganzo", "mid", "midi"]),
    ("ifoto", "Ifoto Studio", "Edit photos with layers, masks, repair, text and filters, and draw pictures from mathematics.",
     "Hindura amafoto ukoresheje layers, masks, gusana, inyandiko na filters, unashushanye ukoresheje imibare.", "Music and art", "gold",
     ["png", "jpg", "jpeg", "webp", "gif", "bmp", "svg", "ifoto"]),
    ("ingoma", "Ingoma Studio", "Make beats, mix, master, DJ and record your voice.", "Kora beats, vanga, tunganya indirimbo, ba DJ kandi ufate ijwi ryawe.",
     "Music and art", "red", ["ingoma"]),
    ("kiyando", "Kiyando Teacher", "Lessons, a 68,000-entry dictionary, a text checker, quizzes and exams.",
     "Amasomo, inkoranyamagambo y'amagambo 68.000, isuzuma ry'inyandiko, ibibazo n'ibizamini.", "Languages", "gold", []),
    ("inkoranya", "Reference dictionary", "Search 68,000 entries in English, Kinyarwanda, Kirundi and Ikiyando, with grammar rules and proverbs.",
     "Shakisha mu magambo 68.000 y'Icyongereza, Ikinyarwanda, Ikirundi n'Ikiyando, hamwe n'amategeko y'ikibonezamvugo n'imigani.", "Languages", "green", []),
    ("inyandiko", "Inyandiko", "Open, edit and save Word, Excel, PowerPoint, CSV and text files, and read PDF files.",
     "Fungura, hindura kandi ubike dosiye za Word, Excel, PowerPoint, CSV n'inyandiko, unasome PDF.", "Other apps", "blue",
     ["docx", "xlsx", "pptx", "pdf", "csv", "tsv", "md", "txt", "log", "json", "xml", "yaml", "yml", "ini", "toml", "css", "tex", "srt", "vtt"]),
    ("urubuga", "Urubuga", "Search the web and read pages without adverts.", "Shaka kuri interineti usome paji nta matangazo.", "Other apps", "green", []),
    ("rusha", "Rusha School", "School website and system: news, library, applications, marks, fees and messages.",
     "Urubuga na sisitemu by'ishuri: amakuru, isomero, gusaba umwanya, amanota, amafaranga y'ishuri n'ubutumwa.", "Other apps", "gold", []),
    ("impanzi", "IMPANZI", "Community for wisdom, projects, courses, a library and shared equipment.",
     "Umuryango w'ubwenge, imishinga, amasomo, isomero n'ibikoresho bisangiwe.", "Other apps", "red", []),
]]
# Websites of their own, with their own accounts: they open in a new tab. (known address, page to write to people)
# The owner can change an address inside Tools, or with INGAZI_URL, AMATASHIELD_URL, AKERA_URL, RUSHA_URL, IMPANZI_URL.
SITES = {"ingazi": ("https://inggazi.onrender.com", "/help"), "amatashield": ("https://nizidukamirwe.onrender.com", "/legal.html#report"),
         "akera": ("", "/legal.html#report"), "rusha": ("https://rusha.onrender.com", "/contact"), "impanzi": ("", "/contact")}
WEB = ("ingoma", "inganzo", "inyandiko", "ifoto")     # their pages are in a folder web/, next to server code that nobody may download
ALL = [a["id"] for a in CATALOG]
IDS = [i for i in ALL if i not in SITES]        # the tools inside this site
bp = Blueprint("hub", __name__)
heavy = threading.Semaphore(2)     # rendering songs and reading scanned scores needs much memory
_mods, _lock = {}, threading.Lock()
G = {}                             # filled by install(): me(), Problem, save_file ...

FONTS = "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; "
SAFE = "object-src 'none'; base-uri 'none'; frame-ancestors 'self'"
POLICY = {
    "calculator": "default-src 'self'; " + FONTS + "img-src 'self' data:; " + SAFE,
    "circuit": "default-src 'self'; script-src 'self' 'unsafe-inline'; " + FONTS + "img-src 'self' data:; " + SAFE,
    "p61": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; " + SAFE,
    "urubuga": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https://upload.wikimedia.org; " + SAFE,
    "indimi": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; " + SAFE,
    "ingoma": "default-src 'self' blob: data:; script-src 'self' blob:; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob: data:; " + SAFE,
    "inganzo": "default-src 'self' blob: data:; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob: data:; " + SAFE,
    "inyandiko": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; font-src 'self' data:; worker-src 'self' blob:; " + SAFE,
    "ifoto": "default-src 'self'; " + FONTS + "img-src 'self' blob: data:; " + SAFE,
    "kubara": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; media-src 'self' blob:; worker-src 'self' blob:; connect-src 'self' blob:; " + SAFE,
    "kubarac": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; " + SAFE,
    "pie": "default-src 'self'; script-src 'self'; style-src 'self'; " + SAFE,
    "inkoranya": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; " + SAFE,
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
    keep.folder("ingoma", os.environ["INGOMA_STORE"])     # put songs back before the app reads them
    return load("ingoma", "ingoma")


def inganzo():
    return load("inganzo", "inganzo")


# ---------- pages ----------

def address(app):
    """The website of a sister app, or "" when nobody has said it yet."""
    return (db.get("site:" + app) or os.environ.get(app.upper() + "_URL") or SITES[app][0]).strip().rstrip("/")


def catalog_now():
    return [{**a, "site": True, "url": address(a["id"]), "contact": SITES[a["id"]][1]} if a["id"] in SITES else a for a in CATALOG]


@bp.get("/api/apps")
def catalog():
    return jsonify(catalog_now())


@bp.post("/api/apps/<app>/url")
def set_address(app):
    G["owner"]()
    if app not in SITES:
        raise G["Problem"]("There is no such app.", 404)
    url = str((request.get_json(silent=True) or {}).get("url", "")).strip().rstrip("/")
    if url and not re.fullmatch(r"https://[a-z0-9-]+(\.[a-z0-9-]+)+(/[\w./-]*)?", url, re.I):
        raise G["Problem"]("Write the full address, such as https://akera.onrender.com")
    db.put("site:" + app, url)
    return jsonify(url=address(app))


# ---------- help in every app ----------

@bp.get("/help.js")
def help_script():
    """Our tools and the five sister apps show the same help. Each sister app also keeps a copy of its own."""
    r = send_from_directory(os.path.join(HERE, "static"), "help.js", mimetype="text/javascript")
    r.headers["Cache-Control"] = "no-cache"
    return r


@bp.route("/api/help", methods=["GET", "POST", "OPTIONS"])
def help_answer():
    """Answers about the apps for everybody, also from the sister websites. No cookies, no accounts, nothing is stored."""
    import local
    if request.method == "OPTIONS":
        r = Response(status=204)
    elif request.method == "GET":
        app = request.args.get("app", "")
        r = jsonify(local.pack(app if app in ALL else "bwiyando"))
    else:
        j = request.get_json(silent=True) or {}
        text, app, lang = str(j.get("text") or "").strip()[:600], str(j.get("app") or ""), str(j.get("lang") or "")
        if not text:
            raise G["Problem"]("Write a question first.")
        if too_many("help:" + str(request.remote_addr), 30):
            r = jsonify(error="Too many questions in one minute. Wait a little." if lang != "rw" else "Ibibazo byinshi mu munota umwe. Tegereza gato.")
            r.status_code = 429
        else:
            a = local.answer(text, lang=lang if lang in ("en", "rw") else "", app=app if app in ALL else "")
            a = local.refine(text, a, app, G["today"]()) if j.get("more") or not a["sure"] else a
            r = jsonify(text=local.written(a) if a["kind"] == "stuck" else a["text"], sure=a["sure"], more=a["more"], lang=a["lang"], go=a["go"],
                        open=[{"id": x["id"], "name": x["name"], "url": x["url"] if x.get("site") else request.host_url.rstrip("/") + f"/apps/{x['id']}/"}
                              for x in catalog_now() if x["id"] in a["apps"] and (x.get("url") or not x.get("site"))])
    r.headers["Access-Control-Allow-Origin"] = "*"
    r.headers["Access-Control-Allow-Headers"] = "Content-Type"
    r.headers["Access-Control-Max-Age"] = "86400"
    return r

@bp.get("/apps/<app>")
def add_slash(app):
    return redirect(f"/apps/{app}/" + ("?" + request.query_string.decode() if request.query_string else "")) if app in IDS else ("Not found", 404)


LIFT = {"ifoto": 128, "circuit": 52, "inganzo": 34, "calculator": 4, "kubara": 52}        # these tools have buttons at the bottom of a phone


def with_help(app, r):
    """The page of a tool, with the Help button. Inside the chat the chat shows its own button, so help.js stays quiet there."""
    r.direct_passthrough = False
    html = r.get_data(as_text=True)
    tag = f'<script src="/static/lang.js" defer></script><script src="/help.js" data-app="{app}" data-tool data-lift="{LIFT.get(app, 0)}" defer></script>'
    new = Response(html.replace("</body>", tag + "</body>", 1) if "</body>" in html else html + tag, mimetype="text/html")
    return new


@bp.get("/apps/<app>/", defaults={"path": "index.html"})
@bp.get("/apps/<app>/<path:path>")
def page(app, path):
    if app not in IDS or app == "kiyando":
        return "Not found", 404
    if app in ("ingoma", "inganzo") and path.startswith("api/"):
        return api(app, path[4:])
    G["me"]()
    folder = os.path.join(APPS, app, "web") if app in WEB else os.path.join(APPS, app)
    r = send_from_directory(folder, path)
    if path == "index.html":
        r = with_help(app, r)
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


# ---------- Inyandiko ----------

def _sent():
    """The file that the tool works on: ?id= of a file of this visitor, or the file itself."""
    if request.args.get("id"):
        f = G["file"](request.args["id"])
        return f["name"], bytes(f["data"])
    f = request.files.get("file")
    return (f.filename or "file", f.read()) if f else ("", b"")


@bp.post("/apps/inyandiko/api/open")
def doc_open():
    G["me"]()
    name, data = _sent()
    if not data:
        raise G["Problem"]("This file is empty.")
    try:
        with heavy:
            return jsonify(name=name, **load("inyandiko", "inyandiko", "docs.py").open_file(name, data))
    except G["Problem"]:
        raise
    except ValueError as e:
        raise G["Problem"](str(e))
    except Exception:
        G["app"].logger.exception("inyandiko open")
        raise G["Problem"]("This file could not be opened. It may be damaged.")


@bp.post("/apps/inyandiko/api/save")
def doc_save():
    """Gives the finished file, or keeps it for the chat with ?chat=1. The original comes with the request, so nothing is stored here."""
    import filemaker
    uid = G["me"]()
    _, data = _sent()
    try:
        j = json.loads(request.files["data"].read())
        name = filemaker.clean_name(j["name"])
        with heavy:
            made = load("inyandiko", "inyandiko", "docs.py").save_file(name, data, j)
    except ValueError as e:
        raise G["Problem"](str(e) if type(e) is ValueError else "The request was not understood.")
    except Exception:
        G["app"].logger.exception("inyandiko save")
        raise G["Problem"]("This file could not be saved. Undo your last change and try again.")
    if request.args.get("chat"):
        import tools
        if not session.get("admin") and db.count_use(G["today"](), "up:" + uid) > 40:
            raise G["Problem"]("You have added many files today. Come back tomorrow.", 429)
        try:
            return jsonify(tools.save_file({"owner": uid, "chat_id": "", "files": [], "admin": bool(session.get("admin"))}, name, made,
                                           filemaker.read_text(name, made)[:2_000_000]))
        except ValueError as e:
            raise G["Problem"](str(e))
    r = Response(made, mimetype=filemaker.mime_of(name))
    r.headers.set("Content-Disposition", "attachment", filename=name)
    r.headers["Content-Security-Policy"] = "sandbox"
    return r


# ---------- Ifoto Studio ----------

def _pictures(n=0):
    """AI pictures left today, for the whole site. The count is in the database, so a restart does not begin again."""
    day, m = G["today"](), load("ifoto", "ifoto")
    if n > 0 and db.count_use(day, "pictures") > m.DAILY:
        _pictures(-1)
        raise m.Problem(f"Today's {m.DAILY} pictures are used up. Come back tomorrow.", 429)
    if n < 0:
        db.run("UPDATE usage_log SET n=n-1 WHERE day=? AND who=? AND n>0", day, "pictures")
    row = db.one("SELECT n FROM usage_log WHERE day=? AND who=?", day, "pictures")
    return max(0, m.DAILY - (row["n"] if row else 0))


@bp.get("/apps/ifoto/api/status")
def ifoto_status():
    G["me"]()
    m = load("ifoto", "ifoto")
    return jsonify({"ready": m.READY, "in": bool(session.get("admin") or session.get("ifoto")), "closed": not m.PASSWORD, "left": _pictures(), "maker": "Google"})


@bp.post("/apps/ifoto/api/login")
def ifoto_login():
    uid, m = G["me"](), load("ifoto", "ifoto")
    if too_many("ifoto:" + str(request.remote_addr), 6):
        raise G["Problem"]("Too many tries. Wait a minute.", 429)
    given = str((request.get_json(silent=True) or {}).get("password", ""))
    if not uid or not m.PASSWORD or not hmac.compare_digest(given.encode(), m.PASSWORD.encode()):
        raise G["Problem"]("That is not the right password.", 403)
    session["ifoto"] = True
    return jsonify(ok=True)


@bp.post("/apps/ifoto/api/image")
def ifoto_image():
    G["me"]()
    m, j = load("ifoto", "ifoto"), request.get_json(silent=True)
    if not (session.get("admin") or session.get("ifoto")):
        raise G["Problem"]("Sign in first.", 401)
    if not isinstance(j, dict):
        raise G["Problem"]("The request was not understood.")
    try:
        return jsonify(**m.work(j, _pictures), left=_pictures())
    except m.Problem as e:
        raise G["Problem"](e.text, e.code)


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
    if too_many(request.remote_addr, 40):   # one run for each answer a program asks for
        return jsonify(error="Too many runs. Wait a minute, then run again."), 429
    try:
        return jsonify(compilers.run(compilers.language(j.get("language")), code, stdin, version))
    except compilers.ServiceError as e:
        return jsonify(error=f"The compiler service did not work: {e}. Try again shortly."), 502
    except ValueError as e:
        return jsonify(error=str(e)), 400


# ---------- Reference dictionary ----------

@bp.get("/apps/inkoranya/api/<what>")
def dictionary(what):
    G["me"]()
    q = lambda k: str(request.args.get(k, "")).strip()[:120]
    number = lambda k: max(0, min(int(q(k)) if q(k).isdigit() else 0, 100_000))
    if what == "search":
        return jsonify(ikiyando.search(q("q"), q("field"), q("only") == "1", number("from"), q("letter")[:1]))
    if what == "word":
        return jsonify(ikiyando.word(number("id")))
    if what == "about":
        return jsonify(ikiyando.about())
    if what == "book":
        return jsonify(ikiyando.book(q("part"), q("q")))
    return jsonify(error="no such API"), 404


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
    body = request.get_json(silent=True) or {}
    q, kind = str(body.get("q", "")).strip()[:300], body.get("kind")
    if kind == "pictures":
        return _web(lambda: tools.picture_search(q))
    find = tools.wiki_search if kind == "wikipedia" else tools.web_search
    return _web(lambda: [{"title": t, "url": u, "text": s} for t, u, s in find(q)])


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
        keep.tables("kiyando-learners", sys.modules["kiyando.db"].DB_PATH)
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
