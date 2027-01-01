"""The apps in the chat, the help for all apps, the dictionary, and answers without a language model."""
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
T = tempfile.mkdtemp()
os.environ.update(DATABASE_URL=os.environ.get("TEST_DATABASE_URL", ""), DB_PATH=T + "/h.db", DATA_DIR=T, LLM_API_KEY="", LLM_BASE_URL="", ADMIN_PASSWORD="pw", ACCESS_CODE="", AKERA_URL="", IMPANZI_URL="")
import app as A  # noqa: E402
import llm  # noqa: E402

c, owner = A.app.test_client(), A.app.test_client()
owner.post("/api/login", json={"password": "pw"})


def talk(text, who=c, **k):
    r = who.post("/api/chat", json={"text": text, **k})
    assert r.status_code == 200, r.json
    ev = [json.loads(x[6:]) for x in r.get_data(as_text=True).split("\n\n") if x]
    return "".join(e["v"] for e in ev if e["t"] == "text"), ev


# The order that the owner asked for: Ingazi, AmataShield and Akera first, then engineering, arts, Kiyando, others.
apps = c.get("/api/apps").json
assert [a["id"] for a in apps[:3]] == ["ingazi", "amatashield", "akera"]
assert [g for i, g in enumerate(a["group"] for a in apps) if i == 0 or g != apps[i - 1]["group"]] == ["Business and community", "Engineering", "Music and art", "Languages", "Other apps"]
index = open(os.path.join(HERE, "static", "index.html"), encoding="utf-8").read()
assert all(f'id="i-t-{a["id"]}"' in index and a["about_rw"] for a in apps)

# Without a model: open, explain, calculate, translate.
text, ev = talk("open the calculator")
assert any(e["t"] == "open" and e["v"] == "calculator" for e in ev) and "Engineering calculator" in text
text, ev = talk("fungura Ingazi")
assert [e["v"] for e in ev if e["t"] == "app"] == ["ingazi"] and not any(e["t"] == "open" for e in ev)
chat = ev[0]["chat_id"]
text, ev = talk("how do I sign up?", chat_id=chat)
assert "Create an account" in text and "https://inggazi.onrender.com/join" in text, text
assert "inyimirizi" in talk("How do you say voltage in Kinyarwanda?")[0]
assert "**84**" in talk("12*(3+4)")[0]
assert "Step 1" in talk("Integrate x^2*sin(x) and show every step")[0]
assert "without guessing" in talk("what is the capital of Mongolia")[0]

# The owner writes the address of an app that has none yet.
assert "do not have the website address" in talk("open akera")[0]
assert c.post("/api/apps/akera/url", json={"url": "https://x.onrender.com"}).status_code == 403
assert owner.post("/api/apps/akera/url", json={"url": "javascript:alert(1)"}).status_code == 400
assert owner.post("/api/apps/calculator/url", json={"url": "https://x.onrender.com"}).status_code == 404
assert owner.post("/api/apps/akera/url", json={"url": "https://akera-test.onrender.com/"}).json["url"] == "https://akera-test.onrender.com"
assert [e["v"] for e in talk("open akera")[1] if e["t"] == "app"] == ["akera"]

# The help for the other websites: open to them, without cookies.
r = c.options("/api/help")
assert r.status_code == 204 and r.headers["Access-Control-Allow-Origin"] == "*" and "Access-Control-Allow-Credentials" not in r.headers
fresh = A.app.test_client(use_cookies=False)
r = fresh.post("/api/help", json={"text": "I forgot my password", "app": "amatashield", "lang": "rw"})
assert r.json["sure"] and "banga" in r.json["text"] and "Set-Cookie" not in r.headers, r.json
r = fresh.get("/api/help?app=akera").json
assert r["name"] == "Akera" and len(r["qa"]) > 30 and r["contact"].startswith("https://akera-test.onrender.com/")
for p, _ in r["same"]:
    re.compile(p)
assert fresh.post("/api/help", json={"text": ""}).status_code == 400
assert fresh.post("/api/help", json={"text": "hello", "app": "../../etc"}).status_code == 200
assert "data-app=\"circuit\"" in c.get("/apps/circuit/").get_data(as_text=True) and c.get("/help.js").status_code == 200
assert "data-app=\"kiyando\"" in c.get("/apps/kiyando/").get_data(as_text=True)

# The dictionary.
r = c.get("/apps/inkoranya/api/search?q=water").json
assert r["rows"][0]["en"] == "water" and "amazi" in r["rows"][0]["rw"]
w = c.get(f"/apps/inkoranya/api/word?id={c.get('/apps/inkoranya/api/search?q=inyimirizi').json['rows'][0]['id']}").json
assert w["en"] == "voltage" and w["cls"] == 9 and w["sentences"]
assert c.get("/apps/inkoranya/api/search?only=1").json["total"] == c.get("/apps/inkoranya/api/about").json["approved"] > 700
assert len(c.get("/apps/inkoranya/api/book?part=rules").json) > 50 and c.get("/apps/inkoranya/api/book?part=proverbs&q=inka").json
assert c.get("/apps/inkoranya/api/search?q=%25_'\"").status_code == 200 and c.get("/apps/inkoranya/api/nothing").status_code == 404

# Kinyarwanda interface.
rw = json.load(open(os.path.join(HERE, "static", "rw.json"), encoding="utf-8"))
assert len(rw) > 1200 and all(k.count("#") == v.count("#") and k.count("*") == v.count("*") for k, v in rw.items() if "#" in k or "*" in k), [k for k, v in rw.items() if k.count("#") != v.count("#") or k.count("*") != v.count("*")]

# With a model: the public texts go to it, and when its free limit is used up the app answers by itself.
seen = {}


def stream(msgs, kit=None):
    seen["system"] = msgs[0]["content"]
    if "limit" in msgs[-1]["content"] or seen.get("busy"):
        raise llm.LLMError("The free limit of the model is used up for now.")
    yield "From the model."
    yield {"role": "assistant", "content": "From the model."}


llm.ready, real, llm.stream = (lambda: True), llm.stream, stream
assert talk("how do I become a deliverer in Ingazi?")[0] == "From the model." and "Verify your identity first" in seen["system"] and "Website: https://inggazi.onrender.com" in seen["system"]
assert "Engineering calculator" in talk("open the calculator")[0]
seen["busy"] = True
text, ev = talk("how do I become a deliverer in Ingazi?")
assert "Verify your identity" in text and not ev[-1]["meta"]["error"], ev[-1]
text, ev = talk("what is the capital of France")
assert not text and "free limit" in ev[-1]["meta"]["error"]
llm.stream = real
print("Apps, help and dictionary: all good.")
