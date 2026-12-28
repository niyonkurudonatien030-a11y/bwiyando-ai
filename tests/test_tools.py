"""Run with: python tests/test_tools.py   (every tool, with a pretend model and pretend compiler services)"""
import io
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
SEEN, RUNS = [], []


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def out(self, x):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(x).encode())

    def do_GET(self):
        if self.path == "/api/list.json":
            return self.out([{"name": "gcc-head-c", "language": "C", "display-name": "gcc", "version": "HEAD"},
                             {"name": "gcc-13.2.0-c", "language": "C", "display-name": "gcc", "version": "13.2.0"}])
        if self.path.startswith("/api/compilers/fortran"):
            return self.out([{"id": "g9", "name": "x86-64 gfortran 9.1", "supportsExecute": True}, {"id": "g14", "name": "x86-64 gfortran 14.2", "supportsExecute": True}])
        self.out([])

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "compile" in self.path:
            RUNS.append((self.path, req))
            if "godbolt" in self.path or "/compiler/" in self.path:
                return self.out({"code": 0, "didExecute": True, "stdout": [{"text": "Muraho"}, {"text": "55"}], "buildResult": {"code": 0}})
            if "broken" in req["code"]:
                return self.out({"status": "1", "compiler_error": "prog.c:1: error: broken"})
            return self.out({"status": "0", "program_output": "Muraho\n"})
        SEEN.append(req)
        last = req["messages"][-1]
        self.send_response(200)
        self.end_headers()
        send = lambda d: self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": d}]}).encode() + b"\n\n")
        if last["role"] == "user" and last["content"].startswith("TOOL "):
            _, name, args = last["content"].split(" ", 2)
            send({"tool_calls": [{"index": 0, "id": "c1", "type": "function", "function": {"name": name, "arguments": args}}]})
        else:
            send({"content": "Done."})
        self.wfile.write(b"data: [DONE]\n\n")


srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base, tmp = f"http://127.0.0.1:{srv.server_port}", tempfile.mkdtemp()
os.environ.update(DB_PATH=tmp + "/t.db", DATA_DIR=tmp + "/data", KIYANDO_DB=tmp + "/k/kiyando.db", LLM_BASE_URL=base, LLM_API_KEY="k", LLM_MODEL="m",
                  WANDBOX_URL=base, GODBOLT_URL=base, ADMIN_PASSWORD="pw", ACCESS_CODE="door", DAILY_LIMIT="500", SITE_DAILY_LIMIT="5000",
                  NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
os.environ.pop("DATABASE_URL", None)
import app as A  # noqa: E402
import hub  # noqa: E402
import tools as T  # noqa: E402


def use(c, name, **args):
    """Let the pretend model call a tool. Gives back what the model read, and the events the page got."""
    r = c.post("/api/chat", json={"text": f"TOOL {name} " + json.dumps(args)})
    assert r.status_code == 200, r.json
    ev = [json.loads(x[6:]) for x in r.get_data(as_text=True).split("\n\n") if x]
    return SEEN[-1]["messages"][-1]["content"], ev


def say(c, text):
    c.post("/api/chat", json={"text": text}).get_data()


def files(ev):
    return {e["v"]["name"]: e["v"]["id"] for e in ev if e["t"] == "file"}


def main():
    c, owner, stranger = A.app.test_client(), A.app.test_client(), A.app.test_client()

    # The access code also closes the tools.
    assert stranger.get("/apps/circuit/").status_code == 401 and stranger.get("/apps/kiyando/vocab").status_code == 401
    assert stranger.post("/apps/ingoma/api/demo", json={}).status_code == 401
    c.post("/api/login", json={"password": "door"})
    owner.post("/api/login", json={"password": "pw"})

    # Every tool opens, with its own policy, and can be shown inside the chat page only.
    for a in c.get("/api/apps").json:
        if a.get("site"):
            continue        # a website of its own
        r = c.get(f"/apps/{a['id']}/")
        assert r.status_code == 200 and "frame-ancestors 'self'" in r.headers["Content-Security-Policy"], a["id"]
    assert c.get("/apps/circuit").status_code == 302 and c.get("/apps/nothing/").status_code == 404
    assert c.get("/apps/indimi/..%2f..%2fapp.py").status_code == 404 and c.get("/apps/ingoma/server.py").status_code == 404
    assert "sandbox" in c.get("/apps/indimi/run-html.html").headers["Content-Security-Policy"]
    assert c.get("/apps/indimi/samples/html.html").headers["Content-Type"].startswith("text/plain")

    # The Android app can be downloaded by everyone, and the site vouches for it.
    r = stranger.get("/bwiyando-ai.apk")
    assert r.status_code == 200 and r.data[:2] == b"PK" and r.mimetype == "application/vnd.android.package-archive"
    assert stranger.get("/.well-known/assetlinks.json").json[0]["target"]["package_name"] == "com.onrender.bwiyandai.twa"

    # Calculator
    t, _ = use(c, "calculate", operation="integral", expression="x*e^x", lower="0", upper="1")
    assert "By parts" in t and "Answer: $=1$" in t and "gives 1: yes" in t, t
    t, ev = use(c, "calculate", operation="ode", expression="y'+2y=x", initial="1", upper="4")
    assert "graph.svg" in files(ev)
    t, _ = use(c, "calculate", operation="solve", expression="x^^2")
    assert "did not work" in t
    t, _ = use(c, "calculate", operation="program", expression="while 1 > 0\nx = 1\nend")
    assert "did not work" in t or "stopped" in t, t

    # Circuits: solved, drawn, and the file opens in the simulator
    t, ev = use(c, "solve_circuit", title="RC", netlist="V1 in 0 SIN 0 5 50\nR1 in out 1k\nC1 out 0 1u\n.tran 60m\n.ac 10 10k\n.probe in out")
    f = files(ev)
    assert "=== AC sweep ===" in t and {"RC.circuit", "RC transient.svg", "RC ac sweep.svg"} <= set(f), (t, f)
    text = c.get("/api/files/" + f["RC.circuit"]).get_data(as_text=True)
    assert text.startswith("@ dt=") and "NL " in text and "\nS " in text
    assert stranger.get("/api/files/" + f["RC.circuit"]).status_code in (401, 404)

    # Programs
    t, ev = use(c, "run_code", language="C", code="int main(){}", filename="muraho.c")
    assert "Output:\nMuraho" in t and RUNS[-1][1]["compiler"] == "gcc-13.2.0-c" and "muraho.c" in files(ev)
    assert "stopped at compiling" in use(c, "run_code", language="c", code="broken")[0]
    assert "gfortran 14.2" in use(c, "run_code", language="fortran", code="end")[0]
    assert "Languages:" in use(c, "run_code", language="klingon", code="x")[0]
    r = c.post("/apps/indimi/api/run", json={"language": "c", "code": "int main(){}"}).json
    assert r["ok"] and r["stdout"] == "Muraho\n" and c.get("/apps/indimi/api/versions?language=c").json["versions"][0]["id"] == "gcc-13.2.0-c"

    # Ikiyando
    assert "APPROVED Ikiyando: inyimirizi" in use(c, "ikiyando_lookup", words=["voltage"])[0]
    assert "use uyu" in use(c, "ikiyando_check", text="Iyi mwana arimo kwiga.")[0]
    assert "K2." in use(c, "ikiyando_guide", topic="K2")[0] and "v7.3" in use(c, "ikiyando_guide", topic="translation method")[0]
    say(c, "Translate voltage into Ikiyando")
    assert "voltage = inyimirizi" in SEEN[-1]["messages"][0]["content"]
    say(c, "What is voltage?")
    assert "inyimirizi" not in SEEN[-1]["messages"][0]["content"]

    # Music
    t, ev = use(c, "make_score", abc="X:1\nT:Mukungwa\nM:4/4\nL:1/4\nQ:1/4=120\nK:G\nG A B c | d2 B2 | [GBd]4 |]\nw: Mu- ku- ngwa ya- cu ni", instrument="inanga")
    f = files(ev)
    assert {"Mukungwa.svg", "Mukungwa.pdf", "Mukungwa.musicxml", "Mukungwa.wav"} == set(f), (t, f)
    import base64
    xml = c.get("/api/files/" + f["Mukungwa.musicxml"]).data
    r = c.post("/apps/inganzo/api/open", json={"name": "Mukungwa.musicxml", "data": base64.b64encode(xml).decode()}).json
    assert r["kind"] == "score" and r["score"]["title"] == "Mukungwa" and len(r["score"]["parts"][0]["measures"]) == 3
    t, ev = use(c, "make_beat", title="Impala", bpm=100, bars=2, repeats=2, drums={"kick": "X...x...x...x...", "hat": "x.x."}, bass="A1:4 F1:4", chords="[A3,C4,E4]:4", melody="A4:1 C5:1", chord_sound="inanga")
    f = files(ev)
    assert {"Impala.wav", "Impala.ingoma"} == set(f), t
    wav = c.get("/api/files/" + f["Impala.wav"]).data
    import numpy as np
    level = np.abs(np.frombuffer(wav[44:], "<i2")).max()
    assert wav[:4] == b"RIFF" and level > 3000, level
    song = c.get("/api/files/" + f["Impala.ingoma"]).json or json.loads(c.get("/api/files/" + f["Impala.ingoma"]).data)
    r = c.post("/apps/ingoma/api/render", json={"project": song}).json
    assert len(r["hash"]) == 64, r
    part = c.get("/apps/ingoma/obj/" + r["hash"], headers={"Range": "bytes=0-3"})
    assert part.status_code == 206 and part.data == b"RIFF"

    # Someone's upload can never become a page of this site.
    up = c.post("/apps/ingoma/api/upload?name=x.html&mime=text/html", data=b"<script>1</script>", content_type="application/octet-stream").json
    r = c.get("/apps/ingoma/obj/" + up["hash"])
    assert r.mimetype == "application/octet-stream" and r.headers["Content-Security-Policy"] == "sandbox"
    assert c.post("/apps/ingoma/api/backup", json={}).status_code == 403 and "file" in owner.post("/apps/ingoma/api/backup", json={}).json

    # Buttons, and what only the owner may read
    _, ev = use(c, "open_tool", tool="kiyando")
    assert [e["v"] for e in ev if e["t"] == "app"] == ["kiyando"] and ev[-1]["meta"]["apps"] == ["kiyando"]
    assert "Only the owner" in use(c, "read_my_code", project="p61")[0] and "engine.c" in use(owner, "read_my_code", project="p61")[0]
    names = lambda: [x["function"]["name"] for x in SEEN[-1]["tools"]]
    say(c, "hi")
    assert "read_my_code" not in names() and "calculate" in names()

    # Kiyando Teacher works under its own path, and its cookie is separate.
    r = c.get("/apps/kiyando/vocab?q=voltage")
    assert "inyimirizi" in r.get_data(as_text=True) and "/apps/kiyando/static/" in r.get_data(as_text=True)
    r = c.get("/apps/kiyando/practice")
    assert r.status_code == 302 and r.headers["Location"].startswith("/apps/kiyando/login?next=")
    assert "mwarimu" not in c.get("/apps/kiyando/login").get_data(as_text=True) and "mwarimu" in owner.get("/apps/kiyando/login").get_data(as_text=True)
    page = c.get("/apps/kiyando/register").get_data(as_text=True)
    import re
    csrf = re.search(r'name="csrf" value="(\w+)"', page).group(1)
    assert c.post("/apps/kiyando/demo/mwarimu", data={"csrf": csrf}).status_code == 404
    r = c.post("/apps/kiyando/register", data={"csrf": csrf, "username": "keza", "password": "secret1", "full_name": "Keza"})
    assert r.status_code == 302 and r.headers["Location"].startswith("/apps/kiyando/dashboard"), r.data
    page = c.get("/apps/kiyando/practice").get_data(as_text=True)
    csrf = re.search(r'name="csrf" value="(\w+)"', page).group(1)
    r = c.post("/apps/kiyando/practice", data={"csrf": csrf, "skill": "vocab"})
    where = r.headers["Location"]
    r = c.post(where.replace("/attempt/", "/api/attempt/") + "/answer", json={"n": 0, "given": 0}, headers={"X-CSRF": csrf})
    assert r.status_code == 200 and "verdict" in r.json
    assert not c.get("/api/me").json["admin"] and not c.get("/api/me").json["locked"]

    # Urubuga
    T.web_search = lambda q: [("Rwanda", "https://x.rw", "text")]
    T.download = lambda u: (u, "text/html", b"<title>T</title><article><p>" + b"Ikawa. " * 60 + b"</p></article>")
    assert c.post("/apps/urubuga/api/search", json={"q": "Rwanda"}).json[0]["title"] == "Rwanda"
    assert "Ikawa" in c.post("/apps/urubuga/api/read", json={"url": "x.rw"}).json["text"]
    assert c.get("/apps/urubuga/desktop").data.startswith(b'"""')

    # Inyandiko: a file of the chat opens, comes back changed, and can go to the chat again
    _, ev = use(c, "create_file", filename="Raporo.docx", content="# Raporo\n\nMuraho")
    fid = files(ev)["Raporo.docx"]
    j = c.post(f"/apps/inyandiko/api/open?id={fid}").json
    assert j["kind"] == "doc" and "Muraho" in j["html"]
    send = {"name": "Raporo/2.docx", "from": "Raporo.docx", "kind": "doc", "blocks": [{"k": 0, "same": True}, {"k": 1, "same": False, "tag": "p", "html": "Murakoze"}]}
    pack = lambda x: {"data": (io.BytesIO(json.dumps(x).encode()), "data.json")}
    r = c.post(f"/apps/inyandiko/api/save?id={fid}", data=pack(send))
    assert r.status_code == 200 and r.data[:2] == b"PK" and "attachment" in r.headers["Content-Disposition"], r.data[:200]
    new = c.post(f"/apps/inyandiko/api/save?chat=1&id={fid}", data=pack(send)).json
    assert new["name"].endswith(".docx") and "Murakoze" in c.get(f"/api/files/{new['id']}/text").json["text"]
    assert c.post("/apps/inyandiko/api/open", data={"file": (io.BytesIO(b"a,b\n1,2"), "x.csv")}).json["sheets"][0]["cells"]["B2"]["v"] == 2
    assert c.post("/apps/inyandiko/api/open", data={"file": (io.BytesIO(b"no"), "x.docx")}).status_code == 400
    assert c.post(f"/apps/inyandiko/api/save?id={fid}", data=pack({"name": "a.exe", "kind": "doc", "blocks": []})).status_code == 400
    assert c.post("/apps/inyandiko/api/open").status_code == 400
    other = A.app.test_client()
    assert other.post(f"/apps/inyandiko/api/open?id={fid}").status_code == 401, "the access code protects the new tools too"
    other.post("/api/login", json={"password": "door"})
    assert other.post(f"/apps/inyandiko/api/open?id={fid}").status_code == 404, "files stay private"
    for path in ("docs.py", "../docs.py", "server.py"):
        assert c.get("/apps/inyandiko/" + path).status_code == 404 and c.get("/apps/ifoto/" + path).status_code == 404
    assert "worker-src 'self'" in c.get("/apps/inyandiko/").headers["Content-Security-Policy"] and "javascript" in c.get("/apps/inyandiko/pdf/pdf.js").headers["Content-Type"]

    # Ifoto: paid pictures are for the owner, or for people with the studio password; a failed one is given back
    m = hub.load("ifoto", "ifoto")
    boat = {"mode": "new", "prompt": "a boat", "ratio": "1:1"}
    assert other.get("/apps/ifoto/api/status").json == {"ready": False, "in": False, "closed": True, "left": 30, "maker": "Google"}
    assert other.post("/apps/ifoto/api/image", json=boat).status_code == 401
    m.READY, m.DAILY, m.PASSWORD, answers = True, 2, "studio", []

    def ask(text, images, ratio):
        if answers.pop(0) is None:
            raise m.Problem("The image model did not answer.", 502)
        return {"mime": "image/png", "data": "x"}
    m.ask_model = ask
    assert other.post("/apps/ifoto/api/login", json={"password": "no"}).status_code == 403
    assert other.post("/apps/ifoto/api/login", json={"password": "studio"}).status_code == 200
    answers += [1, None, 1, 1]
    got = [other.post("/apps/ifoto/api/image", json=boat) for _ in range(4)]
    assert [r.status_code for r in got] == [200, 502, 200, 429] and got[2].json["left"] == 0, [r.data for r in got]
    assert owner.get("/apps/ifoto/api/status").json["in"], "the owner needs no second password"

    # Each promised file ending has one tool.
    ends = [e for a in hub.CATALOG for e in a["opens"]]
    assert len(ends) == len(set(ends))
    print("All tools work.")


main()
