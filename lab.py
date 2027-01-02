"""Work that the assistant does in the person's own browser: Python programs and video editing.

Nothing a model or a visitor writes is ever run on this server. The answer stream asks the page to run it
in a sealed frame (static/lab.html), then waits for the page to send back what happened."""
import base64
import re
import threading
import time

from flask import Blueprint, jsonify, request

import db
import filemaker

bp = Blueprint("lab", __name__)
G = {}
JOBS, _lock = {}, threading.Lock()
MOST_WAITING = 8             # each waiting answer holds one server thread
PICTURES = ("png", "jpg", "jpeg", "webp", "gif")

S, N = {"type": "string"}, {"type": "number"}


def _fn(name, desc, props, need):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": props, "required": need}}}


TOOLS = [
    _fn("run_python", "Run a Python program that you write, in the person's browser, and see its output, errors and the files it makes. "
        "Use it to calculate, analyse data, draw (matplotlib, Pillow, numpy, tkinter Canvas), and edit photos, audio and documents. "
        "Libraries: numpy, scipy, pandas, matplotlib, PIL, cv2, sympy, openpyxl, docx, pptx. Attached files listed in file_ids are in "
        "the current folder under their own names. Every new file the program saves is given to the person. Open figures are saved "
        "automatically. tkinter here only takes pictures of Canvas, Label and Button. No internet inside. Audio: read WAV with the wave "
        "module and numpy. If it fails, read the error, fix the program and run it again. print() what you need to see.",
        {"purpose": {**S, "description": "One short line saying what this run does"}, "code": S,
         "file_ids": {"type": "array", "items": S}}, ["purpose", "code"]),
    _fn("run_kubara", "Write a MATLAB-style script and run it in Kubara Lab, the founder's own scientific computing app; see its output, errors and figures. "
        "Use it when the person asks for Kubara, MATLAB-style work, or circuit, signal, control or digital logic analysis. The person gets the script "
        "as a .m file that opens in Kubara Lab to edit, and the figures as pictures. It is not MATLAB: no Simulink, symbolic maths, classes or input(). "
        'Circuits: nl = {"VCC vc 0 dc 12", "R1 vc b 110e3", ".model q npn bf=150", "Q1 c b e q"}; op = kubara_dc(nl); op.node.b; '
        'ac = kubara_ac(nl, struct("freqs", logspace(0,6,60))); tr = kubara_tran(nl, struct("tEnd", 0.02, "steps", 4000)). '
        'These three have no 555, op-amp or logic gates: use simulate_netlist for those. '
        "If it fails, read the error, fix the script and run it again.",
        {"purpose": {**S, "description": "One short line saying what this run does"}, "code": S}, ["purpose", "code"]),
    _fn("edit_video", "Edit an attached video in the person's browser: cut, change speed, apply a look, add a caption, resize or mute. "
        "It plays the video while recording, so it takes as long as the result lasts (at most 90 seconds).",
        {"file_id": S, "start": N, "end": N, "speed": {**N, "description": "0.5 to 2"},
         "look": {**S, "enum": ["none", "grayscale", "sepia", "bright", "contrast", "warm"]},
         "caption": S, "width": {"type": "integer"}, "mute": {"type": "boolean"}}, ["file_id"]),
]
NAMES = {t["function"]["name"] for t in TOOLS}


def _file(owner, fid):
    f = db.one("SELECT id, name, mime, LENGTH(data) AS size FROM files WHERE id=? AND owner=?", str(fid), owner)
    if not f:
        raise ValueError("There is no attached file with that id.")
    return {"id": f["id"], "name": f["name"], "mime": f["mime"], "size": f["size"]}


def start(name, args, owner):
    """Returns (job id, what the page needs to do the work)."""
    with _lock:
        for k in [k for k, v in JOBS.items() if time.time() - v["at"] > 600]:
            del JOBS[k]
        if len(JOBS) >= MOST_WAITING:
            raise ValueError("Many people are running programs right now. Try again in a minute.")
    if name == "run_kubara":
        code = str(args["code"])
        if len(code) > 40_000:
            raise ValueError("The script is too long.")
        task = {"kind": "kubara", "code": code, "files": [], "purpose": str(args.get("purpose") or "Running in Kubara Lab")[:200]}
    elif name == "run_python":
        code = str(args["code"])
        if len(code) > 40_000:
            raise ValueError("The program is too long.")
        files = [_file(owner, i) for i in list(args.get("file_ids") or [])[:8]]
        task = {"kind": "python", "code": code, "files": files, "purpose": str(args.get("purpose") or "Running Python")[:200]}
    else:
        video = _file(owner, args["file_id"])
        if not video["mime"].startswith("video/"):
            raise ValueError("That file is not a video.")
        how = {k: args[k] for k in ("start", "end", "speed", "look", "caption", "width", "mute") if args.get(k) is not None}
        task = {"kind": "video", "files": [video], "how": how, "purpose": "Editing " + video["name"]}
    job = db.new_id()
    with _lock:
        JOBS[job] = {"owner": owner, "event": threading.Event(), "result": None, "at": time.time()}
    task["job"] = job
    return job, task


def wait(job, stopped, seconds=240):
    """Yields while waiting (so the connection stays alive) and returns the result, or None."""
    j, end = JOBS[job], time.time() + seconds
    try:
        n = 0
        while time.time() < end and not stopped():
            if j["event"].wait(0.5):
                return j["result"]
            n += 1
            if n % 10 == 0:
                yield
        return None
    finally:
        JOBS.pop(job, None)


def collect(result, ctx, save):
    """Keep the files the page made. Returns (text for the model, picture parts, record for the chat)."""
    if result is None:
        return "The page did not send a result. The program was not tested.", [], {"ok": False, "out": "No result came back."}
    out = str(result.get("out") or "")[:12000]
    made, pictures, problems = [], [], []
    for f in list(result.get("files") or [])[:8]:
        try:
            name = filemaker.clean_name(f["name"], "result.bin")
            data = base64.b64decode(f["b64"], validate=True)
            if not data or len(data) > 12_000_000:
                raise ValueError(f"{name} is empty or too large to keep.")
            try:
                text = filemaker.read_text(name, data)[:200_000]
            except ValueError:
                text = ""
            kept = save(ctx, name, data, text)
            made.append(f"{name} (id {kept['id']})")
            ext = filemaker.ext_of(name)
            if ext in PICTURES and len(pictures) < 3 and len(data) < 4_000_000:
                pictures.append({"type": "image_url", "image_url": {"url": f"data:{kept['mime']};base64,{f['b64']}"}})
        except (ValueError, KeyError, TypeError) as e:
            problems.append(str(e))
    ok = bool(result.get("ok"))
    said = ("The program finished." if ok else "The program FAILED.") + ("\nOutput:\n" + out if out.strip() else "\nIt printed nothing.")
    if made:
        said += "\nFiles the person now has: " + ", ".join(made)
    if problems:
        said += "\nNot kept: " + "; ".join(problems)[:600]
    return said, pictures, {"ok": ok, "out": out[:4000]}


@bp.post("/api/chat/ran")
def ran():
    j = G["body"]()
    job = JOBS.get(str(j.get("job")))
    if not job or job["owner"] != G["me"]():
        raise G["Problem"]("This program is no longer awaited.", 404)
    job["result"] = j
    job["event"].set()
    return jsonify(ok=True)


@bp.get("/lab/kubara")
def kubara_frame():
    r = G["static"]("kubara-run.html")
    r.headers["Content-Security-Policy"] = (
        "sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline' blob:; style-src 'unsafe-inline'; worker-src blob:; frame-ancestors 'self'")
    r.headers["Cache-Control"] = "no-cache"
    return r


@bp.get("/lab")
def frame():
    """The sealed frame where programs run: an empty origin with no cookies and no way to reach this site."""
    r = G["static"]("lab.html")
    r.headers["Content-Security-Policy"] = (
        "sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' blob: https://cdn.jsdelivr.net; "
        "worker-src blob:; connect-src https://cdn.jsdelivr.net https://pypi.org https://files.pythonhosted.org; frame-ancestors 'self'")
    r.headers["Cache-Control"] = "no-cache"
    return r
