"""Run with: python tests/test_app.py   (uses a pretend model, so no key or internet is needed)

It uses a new SQLite file. To test PostgreSQL, give the address of an EMPTY database in TEST_DATABASE_URL."""
import io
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
import db  # noqa: E402
import filemaker as F  # noqa: E402
import tools as T  # noqa: E402


def talk(c, text="", **k):
    r = c.post("/api/chat", json={"text": text, **k})
    assert r.status_code == 200, r.json
    return [json.loads(x[6:]) for x in r.get_data(as_text=True).split("\n\n") if x]


def last(ev, t):
    return [e for e in ev if e["t"] == t][-1]


def words(c, cid):
    return [m["content"] for m in c.get(f"/api/chats/{cid}").json["messages"]]


def redo_tests():
    """The old answer stays until a new one with content is saved."""
    c = A.app.test_client()
    ev = talk(c, "One")
    cid, first = ev[0]["chat_id"], ev[0]["user_id"]
    talk(c, "Two", chat_id=cid)
    old = c.get(f"/api/chats/{cid}").json["messages"]
    assert len(old) == 4

    # The model fails with nothing: every old message is still there, with its old id, and nothing new.
    ev = talk(c, "FAIL", chat_id=cid, redo_from=first)
    assert last(ev, "done")["kept"] and "broken" in last(ev, "done")["meta"]["error"]
    assert c.get(f"/api/chats/{cid}").json["messages"] == old

    # Meanwhile the old messages are not shown to the model.
    talk(c, "WAIT", chat_id=cid, redo_from=old[2]["id"])
    assert [m["content"] for m in SEEN[-1]["messages"][1:]] == ["One", "Muraho, neza!", "WAIT"]
    assert words(c, cid) == ["One", "Muraho, neza!", "WAIT", "Muraho, neza!"]

    def stopped(keep, pieces):
        """Answer again, read some pieces, then press Stop."""
        q = c.get(f"/api/chats/{cid}").json["messages"][2]["id"]
        r = c.post("/api/chat", json={"text": "SLOW", "chat_id": cid, "redo_from": q, "turn": "t1"}, buffered=False)
        it = iter(r.response)
        for _ in range(1 + pieces):
            next(it)
        if keep is not None:
            assert c.post("/api/chat/stop", json={"turn": "t1", "keep": keep}).status_code == 200
            rest = [json.loads(x[6:]) for x in b"".join(it).decode().split("\n\n") if x]
            assert rest[-1]["kept"] is (not keep) and len(rest) < 8
        r.close()
        assert not A._stops

    # Stop before the person saw anything: the old answer comes back, even when the first word was already on its way.
    before = c.get(f"/api/chats/{cid}").json["messages"]
    stopped(False, 1)
    assert c.get(f"/api/chats/{cid}").json["messages"] == before
    # The connection breaks before the first word: the same.
    stopped(None, 0)
    assert c.get(f"/api/chats/{cid}").json["messages"] == before
    # Stop after some text: the new answer stays.
    stopped(True, 3)
    now = words(c, cid)
    assert now[:3] == ["One", "Muraho, neza!", "SLOW"] and now[3].startswith("w0") and len(now) == 4
    # The connection breaks after some text: the same.
    stopped(None, 3)
    assert words(c, cid)[3].startswith("w0")

    # Files that only a replaced answer showed go away. A file that is asked about again stays.
    up = c.post("/api/files", data={"file": (io.BytesIO(b"abc"), "a.txt")}).json
    ev = talk(c, "Read", chat_id=cid, files=[up["id"]])
    made = last(talk(c, 'TOOL create_file {"filename":"b.txt","content":"b"}', chat_id=cid), "file")["v"]["id"]
    talk(c, "Again", chat_id=cid, files=[up["id"]], redo_from=ev[0]["user_id"])
    assert c.get("/api/files/" + up["id"]).status_code == 200 and c.get("/api/files/" + made).status_code == 404

    # If saving breaks halfway, nothing is lost.
    before, real = c.get(f"/api/chats/{cid}").json["messages"], db.together
    db.together = lambda steps: real(steps[:2] + [("INSERT INTO no_such_table VALUES (1)", ())])
    A.app.logger.disabled = True
    ev = talk(c, "Broken save", chat_id=cid, redo_from=before[0]["id"])
    db.together, A.app.logger.disabled = real, False
    assert last(ev, "done")["kept"] and c.get(f"/api/chats/{cid}").json["messages"] == before


def storage_tests():
    c, owner = A.app.test_client(), A.app.test_client()
    owner.post("/api/login", json={"password": "pw"})
    send = lambda who, kb: who.post("/api/files", data={"file": (io.BytesIO(b"x" * kb * 1024), "a.txt")})
    a = send(c, 600).json
    r = send(c, 600)
    assert r.status_code == 400 and "storage is full" in r.json["error"] and "1 MB" in r.json["error"]
    # Files that the assistant makes count too, and the model is told why it did not work.
    assert send(c, 380).status_code == 200
    talk(c, "TOOL create_file " + json.dumps({"filename": "big.txt", "content": "y" * 60_000}))
    assert "storage is full" in SEEN[-1]["messages"][-1]["content"]
    assert send(owner, 700).status_code == 200 and send(owner, 700).status_code == 200

    # A file that was never sent goes after 24 hours; a sent one stays.
    ev = talk(c, "Keep this", files=[a["id"]])
    b = send(c, 10).json
    db.run("UPDATE files SET created=? WHERE id IN (?, ?)", db.now() - 25 * 3600, a["id"], b["id"])
    A._cleaned[0] = time.time()
    send(c, 1)
    assert c.get("/api/files/" + b["id"]).status_code == 200, "at most one cleaning an hour"
    A._cleaned[0] -= 3601
    send(c, 1)
    assert c.get("/api/files/" + b["id"]).status_code == 404 and c.get("/api/files/" + a["id"]).status_code == 200
    # Deleting the chat gives the space back.
    c.delete("/api/chats/" + ev[0]["chat_id"])
    assert send(c, 600).status_code == 200


def address_tests():
    hello = lambda ip, **h: A.app.test_client().post("/api/chat", json={"text": "hi"}, headers={"X-Forwarded-For": ip, **h}).status_code
    A.IP_DAILY = 3
    try:
        # Every call is a new visitor without a cookie.
        assert [hello("41.186.1.1") for _ in range(4)] == [200, 200, 200, 429]
        assert hello("41.186.1.2") == 200, "another address is free"
        assert [hello(f"2c0f:eb68:1:2::{n}") for n in range(1, 5)] == [200, 200, 200, 429], "one IPv6 network counts as one"
        owner = A.app.test_client()
        owner.post("/api/login", json={"password": "pw"}, headers={"X-Forwarded-For": "41.186.1.1"})
        assert owner.post("/api/chat", json={"text": "hi"}, headers={"X-Forwarded-For": "41.186.1.1"}).status_code == 200
        # On Render the last address is a proxy that everybody shares, so the address from Cloudflare counts.
        os.environ["RENDER"] = "true"
        A.app.config["SESSION_COOKIE_SECURE"] = False
        assert [hello("10.1.1.1", **{"CF-Connecting-IP": f"41.186.2.{n}"}) for n in range(5)] == [200] * 5
        assert [hello(f"6.6.6.{n}", **{"CF-Connecting-IP": "41.186.3.1"}) for n in range(4)] == [200, 200, 200, 429]
    finally:
        os.environ.pop("RENDER", None)
        A.IP_DAILY = 200
    who = [r["who"] for r in db.rows("SELECT who FROM usage_log")]
    assert not any("41.186" in w or "2c0f" in w for w in who) and sum(w.startswith("ip:") for w in who) >= 4


def share_tests():
    c, other = A.app.test_client(), A.app.test_client()
    up = c.post("/api/files", data={"file": (io.BytesIO(b"secret file"), "secret-name.txt")}).json
    ev = talk(c, "Look", files=[up["id"]])
    cid = ev[0]["chat_id"]
    assert other.post(f"/api/chats/{cid}/shares").status_code == 404, "only my own chats"
    sid = c.post(f"/api/chats/{cid}/shares").json["id"]
    two = c.post(f"/api/chats/{cid}/shares").json["id"]
    assert len(sid) >= 32 and sid != two and cid not in sid
    r = other.get("/api/shares/" + sid)
    assert [m["content"] for m in r.json["messages"]] == ["Look", "Muraho, neza!"]
    text = r.get_data(as_text=True)
    assert "secret" not in text and up["id"] not in text and cid not in text and set(r.json["messages"][0]) == {"role", "content"}
    assert other.get("/s/" + sid).status_code == 200 and other.get("/s/" + sid).headers["X-Robots-Tag"] == "noindex"
    # Normal links stay private, and the copy does not change.
    assert other.get(f"/api/chats/{cid}").status_code == 404 and other.get(f"/api/chats/{cid}/shares").status_code == 404
    assert other.get("/api/shares/" + cid).status_code == 404 and other.get("/api/files/" + up["id"]).status_code == 404
    talk(c, "Later", chat_id=cid)
    assert len(other.get("/api/shares/" + sid).json["messages"]) == 2
    # Only the person who made the link removes it.
    assert other.delete("/api/shares/" + sid).status_code == 404 and c.delete("/api/shares/" + sid).status_code == 200
    assert other.get("/api/shares/" + sid).status_code == 404 and other.get("/api/shares/" + two).status_code == 200
    assert [s["id"] for s in c.get(f"/api/chats/{cid}/shares").json] == [two]
    # With an access code, the link alone is not enough.
    A.ACCESS = "door"
    try:
        assert other.get("/api/shares/" + two).status_code == 401
        other.post("/api/login", json={"password": "door"})
        assert other.get("/api/shares/" + two).status_code == 200
    finally:
        A.ACCESS = ""
    c.delete("/api/chats/" + cid)
    assert other.get("/api/shares/" + two).status_code == 404
    # The owner is warned when the server forgets everything.
    A.TEMPORARY = True
    assert not c.get("/api/me").json["temporary"]
    c.post("/api/login", json={"password": "pw"})
    assert c.get("/api/me").json["temporary"]
    A.TEMPORARY = False


class Site(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        ASKED.append((self.headers["Host"], self.path))
        self.send_response(302 if self.path.startswith("/go") else 200)
        if self.path.startswith("/go"):
            self.send_header("Location", self.path[4:])
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(b"<p>the real page</p>")


ASKED = []


def pinning_tests():
    """A name that points to a public address during the check and to the server itself a moment later."""
    import requests
    import urllib3
    plain = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=plain.serve_forever, daemon=True).start()
    public, looked, dialled = "93.184.216.34", [], []
    real_look, real_dial, real_ca = socket.getaddrinfo, urllib3.util.connection.create_connection, requests.adapters.DEFAULT_CA_BUNDLE_PATH
    target = {"port": plain.server_port}

    def look(host, port, *a, **k):
        if not str(host).endswith(".test"):
            return real_look(host, port, *a, **k)
        looked.append(host)
        ip = "10.0.0.5" if host == "inside.test" else public if looked.count(host) == 1 else "127.0.0.1"
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port))]

    def dial(address, *a, **k):
        dialled.append(address[0])
        if address[0] == "93.184.216.35":
            raise OSError("no route")
        return real_dial(("127.0.0.1", target["port"]), *a, **k)

    def fails(url, part):
        try:
            T.download(url)
        except ValueError as e:
            assert part in str(e), e
        else:
            raise SystemExit("opened " + url)

    socket.getaddrinfo, urllib3.util.connection.create_connection = look, dial
    try:
        # The connection goes to the approved address, with the real name in the Host header.
        assert b"real page" in T.download("http://good.test:8080/a?b=1")[2]
        assert dialled == [public] and looked == ["good.test"] and ASKED[-1] == ("good.test:8080", "/a?b=1")
        # A redirect is checked and pinned again; one to the inside is refused before anything is dialled.
        dialled.clear(), looked.clear()
        assert T.download("http://one.test/go?http://two.test/end")[0] == "http://two.test/end"
        assert dialled == [public] * 2 and looked == ["one.test", "two.test"] and ASKED[-1] == ("two.test", "/end")
        dialled.clear(), looked.clear()
        fails("http://three.test/go?http://inside.test/", "private")
        fails("http://three2.test/go?http://127.0.0.1/", "private")
        assert dialled == [public] * 2
        # The next approved address is tried when the first one does not answer.
        real_check = T.check_url
        T.check_url = lambda u: ["93.184.216.35", public]
        assert b"real page" in T.download("http://four.test/")[2]
        T.check_url = real_check

        # HTTPS: the certificate is checked against the name, never against the number.
        if not shutil.which("openssl"):
            print("Not tested: HTTPS certificates (the program openssl is missing).")
            return
        def certificate(name):
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=" + name, "-addext", "subjectAltName=DNS:" + name,
                            "-keyout", f"{tmp}/{name}.key", "-out", f"{tmp}/{name}.pem"], check=True, capture_output=True)
            return f"{tmp}/{name}.pem"
        pem, names = certificate("safe.test"), []
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(pem, pem[:-3] + "key")
        ctx.sni_callback = lambda sock, name, c: names.append(name)
        secure = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        secure.handle_error = lambda *a: None
        secure.socket = ctx.wrap_socket(secure.socket, server_side=True)
        threading.Thread(target=secure.serve_forever, daemon=True).start()
        target["port"] = secure.server_port
        dialled.clear(), looked.clear()
        fails("https://safe.test/", "certificate")      # nobody vouches for this certificate yet
        requests.adapters.DEFAULT_CA_BUNDLE_PATH = pem
        looked.clear()
        assert b"real page" in T.download("https://safe.test/x")[2]
        assert names[-1] == "safe.test" and ASKED[-1] == ("safe.test", "/x") and set(dialled) == {public}
        fails("https://wrong.test/", "certificate")     # a trusted certificate, but for another name
        # The checks must not be asleep: with the number itself as the name it fails too.
        fails(f"https://{public}/", "certificate")
    finally:
        socket.getaddrinfo, urllib3.util.connection.create_connection = real_look, real_dial
        requests.adapters.DEFAULT_CA_BUNDLE_PATH = real_ca


def main():
    c, other = A.app.test_client(), A.app.test_client()
    assert c.get("/").status_code == 200 and not c.get("/api/me").json["admin"]

    ev = talk(c, "Hello")
    cid, first = ev[0]["chat_id"], ev[0]["user_id"]
    assert "".join(e["v"] for e in ev if e["t"] == "text") == "Muraho, neza!"
    assert other.get(f"/api/chats/{cid}").status_code == 404, "chats are private"

    # A tool call arrives in pieces; its unknown fields go back to the model.
    ev = talk(c, 'TOOL create_file {"filename":"../notes.docx","content":"# Hi\\n- a\\n- **b**"}', chat_id=cid)
    f = last(ev, "file")["v"]
    assert f["name"] == "notes.docx"
    sent = [m for m in SEEN[-1]["messages"] if m.get("tool_calls")][0]
    assert sent["tool_calls"][0]["extra_content"]["google"]["thought_signature"] == "SIG"
    d = c.get(f"/api/files/{f['id']}")
    assert d.data[:2] == b"PK" and "attachment" in d.headers["Content-Disposition"]
    assert other.get(f"/api/files/{f['id']}").status_code == 404
    assert "Hi" in F.read_text("n.docx", d.data)
    msgs = c.get(f"/api/chats/{cid}").json["messages"]
    assert msgs[-1]["content"] == "One moment.\n\nMuraho, neza!" and msgs[-1]["meta"]["files"][0]["id"] == f["id"]

    # A broken tool call is reported to the model, not to the person.
    talk(c, 'TOOL create_file {"filename":"a.mp4","content":"x"}', chat_id=cid)
    assert "cannot write .mp4" in SEEN[-1]["messages"][-1]["content"]
    talk(c, 'TOOL create_file {"filename":"a.txt"}', chat_id=cid)
    assert "'content' is missing" in SEEN[-1]["messages"][-1]["content"]

    ev = talk(c, "Changed", chat_id=cid, redo_from=first)
    msgs = c.get(f"/api/chats/{cid}").json["messages"]
    assert [m["content"] for m in msgs] == ["Changed", "Muraho, neza!"]

    # Attachments reach the model.
    up = c.post("/api/files", data={"file": (io.BytesIO(b"secret word: inyenzi"), "a.txt")}).json
    pic = c.post("/api/files", data={"file": (io.BytesIO(b"\x89PNG123"), "p.png")}).json
    talk(c, "Read", files=[up["id"], pic["id"]])
    content = SEEN[-1]["messages"][-1]["content"]
    assert "inyenzi" in content[0]["text"] and content[1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert c.post("/api/files", data={"file": (io.BytesIO(b"\0\0"), "x.bin")}).status_code == 400
    assert other.post("/api/chat", json={"text": "x", "files": [up["id"]]}).status_code == 404

    # Stop: the unfinished answer is kept.
    r = c.post("/api/chat", json={"text": "SLOW"}, buffered=False)
    it = iter(r.response)
    start = json.loads(next(it)[6:])
    for _ in range(3):
        next(it)
    r.close()
    m = c.get(f"/api/chats/{start['chat_id']}").json["messages"]
    assert m[-1]["role"] == "assistant" and m[-1]["content"].startswith("w0")

    # Training
    assert c.post("/api/train/lesson", json={"question": "a", "answer": "b"}).status_code == 403
    assert c.post("/api/login", json={"password": "no"}).status_code == 403
    assert c.post("/api/login", json={"password": "pw"}).status_code == 200
    c.post("/api/train/lesson", json={"question": "Who built you?", "answer": "The man from Bwiyando."})
    assert c.post("/api/train/words", json={"title": "W", "text": "diode = diyode\ncapacitor, umubikamuriro\n\nbad line"}).json["added"] == 2
    talk(c, "What are diodes in Kinyarwanda?")
    assert "diyode" in SEEN[-1]["messages"][0]["content"] and "learn" in str(SEEN[-1]["tools"])
    talk(other, "hello", web=False)
    names = [t["function"]["name"] for t in SEEN[-1]["tools"]]
    assert "learn" not in names and "web_search" not in names
    talk(c, 'TOOL learn {"question":"river","answer":"Mukungwa"}')
    assert brain.search("river")[0]["body"] == "Mukungwa"
    talk(other, 'TOOL learn {"question":"evil","answer":"evil"}')
    assert not brain.search("evil")

    pdf = F.make_pdf("# Signals\n" + "The Laplace transform of a unit step is one over s. " * 120)
    c.post("/api/train/file", data={"file": (io.BytesIO(pdf), "signals.pdf")})
    for _ in range(100):
        s = c.get("/api/train").json["sources"][0]
        if s["status"] != "reading":
            break
        time.sleep(0.05)
    assert s["status"] == "ready" and s["n"] > 3, s
    assert "Laplace" in brain.search("laplace unit step")[0]["body"]

    backup = c.get("/api/train/backup").data
    for s in c.get("/api/train").json["sources"]:
        c.delete("/api/train/source/" + s["id"])
    assert not brain.search("diode")
    assert c.post("/api/train/restore", data={"file": (io.BytesIO(backup), "b.json")}).json["added"] == 4
    assert c.post("/api/train/restore", data={"file": (io.BytesIO(backup), "b.json")}).json["added"] == 0
    assert brain.search("diode") and len(c.get("/api/train/finetune").data.splitlines()) == 4

    # A busy model hands over to the spare one.
    c.post("/api/train/model", json={"model": "busy"})
    talk(c, "Hello")
    assert [x["model"] for x in SEEN[-2:]] == ["busy", "spare"]
    c.post("/api/train/model", json={"model": ""})

    # Files
    assert F.read_text("a.xlsx", F.make("a.xlsx", '## Sheet: One\nItem,Cost\n"Flour, white",1200\n## Sheet: Two\nx,1')).count("Sheet") == 2
    import openpyxl
    ws = openpyxl.load_workbook(io.BytesIO(F.make("a.xlsx", "a,b\n1,2.5\n0788123456,=A2+B2"))).active
    assert ws["B2"].value == 2.5 and ws["A3"].value == "0788123456" and ws["B3"].value == "=A2+B2"
    assert "Slide 2" in F.read_text("a.pptx", F.make("a.pptx", "# T\nSub\n## One\n- a\n- b\n\n| x | y |\n|---|---|\n| 1 | 2 |\n\nNotes: hi"))
    z = zipfile.ZipFile(io.BytesIO(F.make_zip([{"path": "../../a/index.html", "content": "<p>"}, {"path": "r.docx", "content": "# x"}])))
    assert z.namelist() == ["a/index.html", "r.docx"]
    midi, wav = F.make_music(120, [{"notes": "C4:1 F#4:.5 Bb3:0.5 R:1 [C4,E4,G4]:2"}, {"notes": "C3:5", "instrument": 40}])
    assert midi[:4] == b"MThd" and wav[:4] == b"RIFF" and F.parse_notes("Bb3:0.5") == [([58], 0.5)]

    redo_tests()
    storage_tests()
    address_tests()
    share_tests()
    pinning_tests()

    # The server's own network stays closed.
    for bad in ("http://127.0.0.1/", "http://169.254.169.254/x", "http://[::1]/", "http://10.0.0.1/", "file:///etc/passwd", "http://localhost:5000"):
        try:
            T.check_url(bad)
            raise SystemExit("opened " + bad)
        except ValueError:
            pass

    # Reading an article
    T.download = lambda u: (u, "text/html; charset=utf-8", "<title>T</title><nav>menu</nav><article><h1>Head</h1><p>{}</p><li>one</li></article><script>x</script>".format("Ikawa y’u Rwanda. " * 30).encode())
    title, text = T.page_text("https://x.rw")
    assert title == "T" and text.startswith("## Head\nIkawa y’u") and "menu" not in text

    # Daily limit for visitors
    codes = [other.post("/api/chat", json={"text": "hi"}).status_code for _ in range(26)]
    assert codes[-1] == 429
    assert c.delete(f"/api/chats/{cid}").status_code == 200 and c.get(f"/api/files/{f['id']}").status_code == 404
    print("All checks passed.")


main()
