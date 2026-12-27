"""Run with: python tests/test_app.py   (uses a pretend model, so no key or internet is needed)"""
import io
import json
import os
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
                  LLM_FALLBACK_MODELS="spare", ADMIN_PASSWORD="pw", ACCESS_CODE="", DAILY_LIMIT="25", NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
os.environ.pop("DATABASE_URL", None)
import app as A  # noqa: E402
import brain  # noqa: E402
import filemaker as F  # noqa: E402
import tools as T  # noqa: E402


def talk(c, text="", **k):
    r = c.post("/api/chat", json={"text": text, **k})
    assert r.status_code == 200, r.json
    return [json.loads(x[6:]) for x in r.get_data(as_text=True).split("\n\n") if x]


def last(ev, t):
    return [e for e in ev if e["t"] == t][-1]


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
