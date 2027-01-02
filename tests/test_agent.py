"""Run with: python tests/test_agent.py   (pretend model; no key or internet needed)"""
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SEEN, SCRIPT = [], []


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append(req)
        step = SCRIPT.pop(0) if SCRIPT else "Done."
        if callable(step):
            step = step()
        self.send_response(200)
        self.end_headers()
        delta = {"content": step} if isinstance(step, str) else {"tool_calls": [{"index": 0, "id": f"c{len(SEEN)}", "type": "function",
                 "function": {"name": step[0], "arguments": json.dumps(step[1])}}]}
        self.wfile.write(b"data: " + json.dumps({"choices": [{"delta": delta}]}).encode() + b"\n\ndata: [DONE]\n\n")


srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=srv.serve_forever, daemon=True).start()
tmp = tempfile.mkdtemp()
os.environ.update(DB_PATH=tmp + "/t.db", LLM_BASE_URL=f"http://127.0.0.1:{srv.server_port}", LLM_API_KEY="k", LLM_MODEL="main",
                  ADMIN_PASSWORD="pw", ACCESS_CODE="", KEEP_FILES="1", NO_PROXY="127.0.0.1", no_proxy="127.0.0.1")
os.environ.pop("DATABASE_URL", None)
import app as A  # noqa: E402
import designer  # noqa: E402
import keep  # noqa: E402
import toolbox  # noqa: E402

NETLIST = "V1 in 0 PULSE(0 5 0 1u 1u 5m 10m)\nR1 in out 1k\nC1 out 0 1u"
c = A.app.test_client()


def ask(text, turn="t1", client=c):
    r = client.post("/api/chat", json={"text": text, "turn": turn})
    assert r.status_code == 200, r.data
    return [json.loads(x[6:]) for x in r.data.decode().split("\n\n") if x.startswith("data: ")]


# plan, design with a check, work log
SCRIPT[:] = [("plan", {"understanding": "An RC filter.", "steps": [{"text": "Simulate", "state": "doing"}]}),
             ("design_circuit", {"title": "RC filter", "netlist": NETLIST, "analysis": "tran", "expect": [{"node": "out", "measure": "max", "target": "5", "tolerance_pct": 3}]}),
             "The check passed."]
events = ask("design an RC filter")
kinds = [e["t"] for e in events]
assert "plan" in kinds and "work" in kinds, kinds
names = [e["v"]["name"] for e in events if e["t"] == "file"]
assert {"RC-filter-schematic.svg", "RC-filter-waveforms.svg", "RC-filter-pcb.svg", "RC-filter-gerbers.zip", "RC-filter-report.md"} <= set(names), names
done = events[-1]["meta"]
assert done["plan"]["steps"][0]["state"] == "doing" and done["work"][0]["tool"] == "design_circuit"
assert '"pass": true' in done["work"][0]["output"], done["work"][0]["output"]
print("plan, circuit design, files and work log: ok")

# a correction typed while it works is given to the model before its next step
def correct():
    assert A.app.test_client().post("/api/chat/note", json={"turn": "other", "text": "x"}).status_code == 200
    with c.session_transaction() as s:
        cookie = dict(s)
    other = A.app.test_client()
    with other.session_transaction() as s:
        s.update(cookie)
    assert other.post("/api/chat/note", json={"turn": "t2", "text": "Use 2k instead"}).status_code == 200
    return ("study", {"query": "RC low pass filter"})


SCRIPT[:] = [correct, "Changed to 2k."]
SEEN.clear()
events = ask("design a filter", "t2")
assert any("Use 2k instead" in str(m.get("content")) for m in SEEN[1]["messages"]), "note did not reach the model"
assert any(e["t"] == "step" and "Use 2k" in e["v"] for e in events)
assert "tau" in events[-1]["meta"]["work"][0]["output"]
print("correction while working, theory: ok")

# helper
SCRIPT[:] = [("ask_helper", {"role": "reviewer", "task": "check 1k and 1u"}), ("study", {"query": "filters"}), "fc is 159 Hz.", "Reviewed."]
events = ask("review it", "t3")
assert [w["tool"] for w in events[-1]["meta"]["work"]] == ["helper: study", "ask_helper"]
print("helper: ok")

# source code: owner only, secrets hidden, not kept in the work log
SCRIPT[:] = [("read_code", {"search": "def design("}), "ok"]
SEEN.clear()
events = ask("show me the code", "t4")
assert "Only the owner" in SEEN[1]["messages"][-1]["content"]
assert not any(t["function"]["name"] == "read_code" for t in SEEN[0]["tools"])
assert "designer.py" in toolbox.read_code(search="def design(")
assert not any(f.endswith((".db", ".env", ".keystore")) for f in toolbox.source_files())
assert "AIza" not in toolbox.TOKEN.sub("[hidden]", "k=AIza" + "x" * 30)
try:
    toolbox.read_code("../../etc/passwd")
    raise AssertionError("path escaped")
except ValueError:
    pass
assert "Kubara Circuits" in toolbox.manual("kubarac") and "Recent failures" not in toolbox.manual("kubarac")
print("self-knowledge and its limits: ok")

# memory can be changed by its own person only
assert c.post("/api/account/register", json={"name": "tester", "password": "a-long-password-1"}).status_code == 200
assert c.post("/api/memory", json={"text": "likes blue"}).status_code == 200
mid = c.get("/api/memory").json[0]["id"]
assert c.put(f"/api/memory/{mid}", json={"text": "likes green"}).status_code == 200 and c.get("/api/memory").json[0]["text"] == "likes green"
assert A.app.test_client().put(f"/api/memory/{mid}", json={"text": "x"}).status_code >= 400
print("edit memory: ok")

# drawing: every kind of part, ground aliases, continuation lines
svg = designer.schematic("V1 a gnd 5\nQ1 c b 0 m\nM1 d g 0 0 m\nR1 a b\n+ 1k\nL1 a c 1m\nI1 0 d 1m\nD1 g 0 m")
assert svg.startswith("<svg") and "GND" in svg
assert designer.value("4.7k") == 4700 and designer.value("2meg") == 2e6 and abs(designer.value("5m") - 0.005) < 1e-12
print("schematic: ok")

import agent  # noqa: E402
import circuits  # noqa: E402
told = json.loads(agent.design({"netlist": NETLIST, "analysis": "tran", "stop": "200 ms", "pcb": False}, {"owner": "t", "chat_id": "x", "files": [], "apps": [], "admin": True}))
assert told["simulated_time"].startswith("0 to 200 ms"), told["simulated_time"]
print("end time under another name: ok")

# PCB, HDL, automation and project labs answer
for path in ("pcb/health", "hdl/examples", "automation/models", "project/examples"):
    assert c.get("/apps/kubarac/api/" + path).status_code == 200, path
r = c.post("/apps/kubarac/api/pcb/fabfiles", json={"netlist": "* b\nVCC v 0 DC 10\nRB v b 470k\nRC v c 1k\nQ1 c b 0 M\n.model M NPN(BF=200)\n.end"})
assert r.status_code == 200 and r.json["audit"]["ok"] and not r.json["drc_errors"], r.json
assert c.post("/apps/kubarac/api/pcb/layout", json={"netlist": "x" * 20, "width_mil": 1}).status_code == 422
for page in ("pcb-lab", "hdl-lab", "automation-lab", "project-lab", "physics-lab", "em-lab"):
    assert c.get(f"/apps/kubarac/{page}.html").status_code == 200
print("Kubara 0.15 labs: ok")

# the assistant reaches every lab, AC is physical, and a failed design is flagged under the answer
assert c.get("/apps/kubarac/api/physics/health").status_code == 200 and c.get("/apps/kubarac/api/em/health").status_code == 200
ctx = {"owner": "t", "chat_id": "x", "files": [], "apps": [], "admin": True}
listing = agent.use("kubara_lab", {"path": ""}, ctx)
assert "physics/noise" in listing and "em/antenna" in listing and "automation/study" in listing, listing[:500]
assert "311" in agent.use("kubara_lab", {"path": "physics/heat", "body": {}}, ctx)
CE = ("VCC vcc 0 DC 12\nVIN in 0 DC 0 AC 1m\nCIN in b 10u\nR1 vcc b 47k\nR2 b 0 10k\nQ1 c b e QN\nRC vcc c 2.2k\nRE e 0 1.3k\n"
      ".model QN NPN(IS=1e-14 BF=150 VAF=100)")
status, body = circuits.lab_call("engine/analyze", {"netlist": CE, "analysis": "ac", "settings": {"start": 1000, "stop": 10000, "points": 2}})
assert status == 200 and body["data"]["magnitudes"]["V(e)"][0] < 0.0011 and body["data"]["magnitudes"]["V(c)"][0] < 0.002, body
agent.design({"netlist": CE.replace("R1 vcc b 47k", "R1 vcc b 470meg"), "analysis": "ac", "pcb": False, "title": "Dead"}, ctx)
assert "Engine check: FAILED" in agent.failures(ctx) and "Q1 is off" in agent.failures(ctx), agent.failures(ctx)
good = json.loads(agent.design({"netlist": CE, "analysis": "ac", "pcb": False, "title": "Dead",
                                "expect": [{"node": "c", "measure": "max", "target": "1.65m", "tolerance_pct": 10}]}, ctx))
assert good["verdict"] == "PASS" and not agent.failures(ctx), good
print("labs for the assistant, AC fix, honest verdicts: ok")

# songs and learners survive an erased disk
songs = tmp + "/songs"
os.makedirs(songs + "/projects")
open(songs + "/projects/a.json", "w").write('{"id": "a"}')
keep.folder("ingoma", songs)
keep.save()
shutil.rmtree(songs)
keep._folders.clear()
keep._seen.clear()
keep.folder("ingoma", songs)
assert open(songs + "/projects/a.json").read() == '{"id": "a"}'
path = tmp + "/k.db"


def build(names):
    con = sqlite3.connect(path)
    for t in keep.TABLES:
        con.execute(f"CREATE TABLE {t} (id INTEGER PRIMARY KEY, name TEXT)")
    con.executemany("INSERT INTO users (name) VALUES (?)", [(n,) for n in names])
    con.commit()
    con.close()


build(["demo", "learner"])
keep.tables("kiyando-learners", path)
keep.save()
os.remove(path)
os.remove(path + ".kept")
keep._tables.clear()
keep._seen.clear()
build(["demo"])
keep.tables("kiyando-learners", path)
assert [r[0] for r in sqlite3.connect(path).execute("SELECT name FROM users ORDER BY id")] == ["demo", "learner"]
print("restore after restart: ok")

# no model: a pasted netlist is still solved
os.environ["LLM_BASE_URL"] = ""
A.llm.KEY = ""
if not A.llm.ready():
    events = ask("please solve\nV1 a 0 DC 10\nR1 a b 1k\nR2 b 0 1k", "t9")
    assert "V(b) = 5 V" in "".join(e.get("v", "") for e in events if e["t"] == "text"), events
    print("netlist without a model: ok")
else:
    raise AssertionError("could not switch the model off")
shutil.rmtree(tmp, ignore_errors=True)
keep._tables.clear()
keep._folders.clear()
srv.shutdown()

# the bookshelf and the new programs answer without a model
import bookshelf  # noqa: E402
import pie_app  # noqa: E402
assert "Karnaugh" in bookshelf.offline("explain karnaugh maps") and bookshelf.offline("how are you") is None
assert "Observer" in pie_app.offline("write python code for the observer pattern")
assert "Josephus" in pie_app.offline("write a C program that solves the Josephus problem")
assert "Observer" in agent.use("study", {"query": "observer pattern"}, {"owner": "t", "files": [], "apps": []})
from pie.builtin import library  # noqa: E402
assert len([e for e in library.examples() if e["id"].startswith("artofc-")]) == 180
assert "debounce" in bookshelf.offline("how do I debounce a button in embedded C")
assert "bounce" in pie_app.offline("write a C program to debounce a button").lower()
assert "Adapter" in pie_app.offline("write python code for the adapter pattern")
assert "Rc" in bookshelf.offline("how do I design a common emitter amplifier")
assert "common emitter" in pie_app.offline("write python code to design a common emitter amplifier").lower()
print("bookshelf and program library: ok")

# the 555 really oscillates, with no .model line, and its frequency matches the formula
import circuits as _c555
for r1, r2, want, stop, step in (("15k", "20k", 262, "14m", "10u"), ("4.3k", "5k", 1002, "5m", "2u")):
    nl = f"V1 vcc 0 DC 9\nR1 vcc dis {r1}\nR2 dis th {r2}\nC1 th 0 100n\nC2 ctl 0 10n\nY1 0 th out vcc ctl th dis vcc NE555\nR3 out 0 10k"
    status, body = _c555.run("analyze", {"netlist": _c555._with_models(nl),
                                         "analysis": "tran", "settings": {"tstop": stop, "tstep": step}})
    assert status == 200, body
    t, v = body["data"]["time"], body["data"]["series"]["V(out)"]
    up = [t[i] for i in range(1, len(t)) if v[i - 1] < 4 <= v[i]]
    assert abs(1 / (up[-1] - up[-2]) - want) < want * 0.02, up
assert ".model NE555 TIMER555()" in _c555._with_models("Y1 0 a b c d a e c NE555")
assert "262" in _c555.tool({"netlist": "V1 a 0 DC 262\nR1 a 0 1k", "analysis": "dc"})
print("555 astable: ok")
