"""Run with: python tests/test_app.py   (uses a pretend model, so no key or internet is needed)

It uses a new SQLite file. To test PostgreSQL, give the address of an EMPTY database in TEST_DATABASE_URL."""
import base64
import json
import os
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SEEN = []


class Fake(BaseHTTPRequestHandler):
    """Speaks the same streaming language as Gemini or OpenAI."""

    def log_message(self, *a):
        pass

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append(req)
        last = req["messages"][-1]
        said = last["content"] if isinstance(last["content"], str) else last["content"][0]["text"]
        if req["model"] == "busy":
            self.send_response(429)
            self.end_headers()
            self.wfile.write(b'{"error":{"message":"quota"}}')
            return
        if said == "FAIL":
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'{"error":{"message":"broken"}}')
            return
        if said == "WAIT":
            time.sleep(0.4)
        self.send_response(200)
        self.end_headers()

        def send(delta):
            self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": delta}]}).encode() + b"\n\n")
            self.wfile.flush()

        if last["role"] == "user" and said.startswith("TOOL "):
            _, name, args = said.split(" ", 2)
            send({"content": "One moment."})
            send({"tool_calls": [{"index": 0, "id": "c1", "type": "function", "extra_content": {"google": {"thought_signature": "SIG"}},
                                  "function": {"name": name, "arguments": args[:9]}}]})
            send({"tool_calls": [{"index": 0, "function": {"arguments": args[9:]}}]})
        elif said == "SLOW":
            try:
                for i in range(60):
                    send({"content": f"w{i} "})
                    time.sleep(0.05)
            except OSError:
                return
        else:
            for p in ("Mura", "ho, ", "neza!"):
                send({"content": p})
        self.wfile.write(b"data: [DONE]\n\n")


srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
tmp = tempfile.mkdtemp()
os.environ.update(DB_PATH=tmp + "/t.db", LLM_BASE_URL=f"http://127.0.0.1:{srv.server_port}", LLM_API_KEY="k", LLM_MODEL="main",
                  LLM_FALLBACK_MODELS="spare", ADMIN_PASSWORD="pw", ACCESS_CODE="", DAILY_LIMIT="25", USER_STORAGE_MB="1", IP_DAILY_LIMIT="200", SITE_DAILY_LIMIT="5000", NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
os.environ.pop("DATABASE_URL", None)
if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
import app as A  # noqa: E402
import brain  # noqa: E402
import circuits  # noqa: E402
import db  # noqa: E402
import filemaker as F  # noqa: E402
import tools as T  # noqa: E402


def talk(c, text="", answer=None, **k):
    """Send a message. When a program is asked for, play the part of the page and send back `answer`."""
    r = c.post("/api/chat", json={"text": text, **k}, buffered=False)
    assert r.status_code == 200
    events, rest = [], ""
    for chunk in r.response:
        rest += chunk.decode()
        while "\n\n" in rest:
            line, rest = rest.split("\n\n", 1)
            e = json.loads(line[6:])
            events.append(e)
            if e["t"] == "run":
                sent = c.post("/api/chat/ran", json={"job": e["job"], **answer})
                assert sent.status_code == 200, sent.json
    return events


def of(events, t):
    return [e for e in events if e["t"] == t]


def account_tests():
    c, other = A.app.test_client(), A.app.test_client()
    talk(c, "Before the account")
    assert c.get("/api/me").json["user"] in (None, "")
    assert c.get("/api/memory").status_code == 401
    assert c.post("/api/account/register", json={"name": "Keza", "password": "short"}).status_code == 400
    assert c.post("/api/account/register", json={"name": "Keza", "password": "long enough 1"}).status_code == 200
    assert c.get("/api/me").json["user"] == "Keza"
    assert len(c.get("/api/chats").json) == 1, "the guest chat moves to the new account"
    assert db.one("SELECT pw FROM accounts")["pw"] != "long enough 1"
    assert other.post("/api/account/register", json={"name": "KEZA", "password": "long enough 2"}).status_code == 409
    assert c.post("/api/memory", json={"text": "I study electronics"}).status_code == 200
    mid = c.get("/api/memory").json[0]["id"]
    talk(c, "Hello")
    assert "I study electronics" in SEEN[-1]["messages"][0]["content"]
    talk(other, "Hello")
    assert "I study electronics" not in SEEN[-1]["messages"][0]["content"]
    talk(c, 'TOOL remember {"text": "My village is Bwiyando"}')
    assert any("Bwiyando" in m["text"] for m in c.get("/api/memory").json)
    assert other.post("/api/account/login", json={"name": "keza", "password": "wrong password"}).status_code == 403
    assert other.post("/api/account/login", json={"name": "keza", "password": "long enough 1"}).status_code == 200
    assert c.post("/api/account/password", json={"old": "long enough 1", "new": "another long 2"}).status_code == 200
    assert other.get("/api/memory").status_code == 401, "a new password signs other devices out"
    assert c.delete("/api/memory/" + mid).status_code == 200
    assert not any(m["id"] == mid for m in c.get("/api/memory").json)
    c.post("/api/account/logout", json={})
    assert c.get("/api/chats").json == []
    assert c.post("/api/account/login", json={"name": "Keza", "password": "another long 2"}).status_code == 200
    assert c.post("/api/account/delete", json={"password": "another long 2"}).status_code == 200
    for t in ("accounts", "memory"):
        assert db.one(f"SELECT COUNT(*) AS n FROM {t}")["n"] == 0, t


def run_tests():
    c = A.app.test_client()
    png = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 50).decode()
    ask = 'TOOL run_python {"purpose": "Add", "code": "print(2+2)"}'
    ev = talk(c, ask, lab=True, answer={"ok": True, "out": "4\n", "files": [{"name": "../figure_1.png", "b64": png}]})
    assert of(ev, "run")[0]["code"] == "print(2+2)" and of(ev, "ran")[0]["v"]["ok"]
    names = [f["name"] for f in of(ev, "done")[0]["meta"].get("files", [])]
    assert names and "/" not in names[0], names
    told = json.dumps(SEEN[-1]["messages"])
    assert "The program finished." in told and "image_url" in told
    cid = ev[0]["chat_id"]
    assert c.get(f"/api/chats/{cid}").json["messages"][-1]["meta"]["runs"][0]["out"] == "4\n"
    # A page that does not say it can run programs is offered no program tools.
    talk(c, "Hello")
    offered = [t["function"]["name"] for t in SEEN[-1].get("tools", [])]
    assert "run_python" not in offered and "edit_video" not in offered, offered
    # Only the person who was asked can answer.
    r = A.app.test_client().post("/api/chat/ran", json={"job": "nothing", "ok": True})
    assert r.status_code == 404
    ev = talk(c, 'TOOL run_kubara {"purpose": "Double", "code": "disp(2*21)"}', lab=True, answer={"ok": True, "out": "42\n", "files": []})
    assert of(ev, "run")[0]["kind"] == "kubara" and of(ev, "ran")[0]["v"]["ok"]
    k = c.get("/lab/kubara")
    assert k.status_code == 200 and "allow-same-origin" not in k.headers["Content-Security-Policy"]
    frame = c.get("/lab")
    assert frame.status_code == 200 and "sandbox allow-scripts;" in frame.headers["Content-Security-Policy"]
    assert "allow-same-origin" not in frame.headers["Content-Security-Policy"]


def circuit_tests():
    c = A.app.test_client()
    c.get("/api/me")
    net = "* rc\nV1 IN 0 DC 10\nR1 IN OUT 1k\nR2 OUT 0 1k\n.end"
    ev = talk(c, "TOOL simulate_netlist " + json.dumps({"netlist": net, "analysis": "dc"}))
    said = json.dumps(ev)
    assert "Simulating in Kubara Circuits" in said, said[:500]
    assert json.loads(circuits.tool({"netlist": net, "analysis": "dc"}))["node_voltages"]["OUT"] == 5
    base = "/apps/kubarac/"
    for page in ("", "engine-lab.html", "logic-lab.html", "model-library.html", "app.js"):
        assert c.get(base + page).status_code == 200, page
    assert c.get(base + "api/health").get_json()["engine"] == "kubara-native"
    assert len(c.get(base + "api/engine/examples").get_json()["examples"]) >= 9
    for model in ("1N4148", "DLED"):
        r = c.post(base + "api/simulate", json={"netlist": "V1 a 0 5\nR1 a b 1k\nD1 b 0 %s\n.end" % model, "analysis": "op"})
        assert r.status_code == 200, r.get_json()
    r = c.post(base + "api/engine/analyze", json={"netlist": ".include /etc/passwd\nR1 a 0 1\n.end", "analysis": "dc"})
    assert r.status_code >= 400 and "root:" not in r.get_data(as_text=True)


def harness_tests():
    """The Python that runs in the browser, run here with the ordinary Python."""
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "lab.html"), encoding="utf-8") as f:
        source = f.read().split('<script type="text/python" id="harness">')[1].split("</script>")[0]
    h = {}
    exec(source, h)
    work, lib = tempfile.mkdtemp(), tempfile.mkdtemp()
    ok, out, made = h["run"]("print(6*7)", work, lib)
    assert ok and out == "42\n" and not made
    ok, out, made = h["run"]("1/0", work, lib)
    assert not ok and "ZeroDivisionError" in out
    try:
        import matplotlib  # noqa: F401
        import PIL  # noqa: F401
    except ImportError:
        print("harness pictures: skipped (matplotlib or Pillow is not installed)")
        return
    ok, out, made = h["run"]("import matplotlib.pyplot as plt\nplt.plot([1,4,9])\nplt.show()", work, lib)
    assert ok and [n for n, _ in made] == ["figure_1.png"], (out, made)
    ok, out, made = h["run"]("import tkinter as tk\nr=tk.Tk()\nc=tk.Canvas(r,width=200,height=100,bg='white')\nc.pack()\n"
                             "c.create_oval(10,10,90,90,fill='red')\ntk.Label(r,text='Muraho').pack()\nr.mainloop()", work, lib)
    assert ok and [n for n, _ in made] == ["tkinter_screenshot_1.png"], (out, made)


account_tests()
run_tests()
harness_tests()
circuit_tests()
srv.shutdown()
print("Accounts, memory and programs: all checks passed.")
