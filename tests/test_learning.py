"""Learning: teaching, ratings, approval, reinforcement, owner-only pages and backup."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.update(DB_PATH=os.path.join(tempfile.mkdtemp(), "t.db"), ADMIN_PASSWORD="owner-pass-1")
for k in ("DATABASE_URL", "LLM_API_KEY", "GEMINI_API_KEY", "ACCESS_CODE"):
    os.environ.pop(k, None)
import app  # noqa: E402
import learning  # noqa: E402

owner, visitor, other = app.app.test_client(), app.app.test_client(), app.app.test_client()
assert owner.post("/api/login", json={"password": "owner-pass-1"}).status_code == 200


def talk(c, text):
    ev = [json.loads(x.split("data: ", 1)[-1]) for x in c.post("/api/chat", json={"text": text}).get_data(as_text=True).splitlines() if x.strip().startswith(("data:", "{"))]
    said = "".join(e["v"] for e in ev if e.get("t") == "text")
    mid = next((e["message"]["id"] if isinstance(e.get("message"), dict) else e.get("id") for e in ev if e.get("t") in ("done", "end")), None)
    chat = next(e["chat_id"] for e in ev if e.get("t") == "start")
    rows = app.db.rows("SELECT id FROM messages WHERE chat_id=? AND role='assistant' ORDER BY created DESC", chat)
    return said, mid or rows[0]["id"]


for path, data in [("/api/learn", None), ("/api/learn/teach", {"question": "a", "answer": "b"}), ("/api/learn/x", {"action": "approve"}), ("/api/learn/export", None)]:
    r = visitor.post(path, json=data) if data else visitor.get(path)
    assert r.status_code == 403, path

assert owner.post("/api/learn/teach", json={"question": "Where is the ETE lab?", "answer": "Block A, room 4."}).status_code == 200
assert talk(visitor, "where is the ETE lab")[0] == "Block A, room 4."
assert talk(visitor, "wehre is the ETE lab?")[0] == "Block A, room 4."            # one typo
assert learning.answer("where is the library") is None

said, mid = talk(visitor, "what is the best fruit to eat before an exam")
assert other.post("/api/learn/rate", json={"message": mid, "good": False}).status_code == 404      # not their chat
assert visitor.post("/api/learn/rate", json={"message": mid, "good": False}).json["done"] == "sent"
assert visitor.post("/api/learn/rate", json={"message": mid, "good": False}).json["done"] == "already"
item = owner.get("/api/learn").json["waiting"][0]
assert item["answer"] == "" and learning.answer(item["question"]) is None          # not used before approval
assert owner.post(f"/api/learn/{item['id']}", json={"action": "approve", "answer": "A banana is a handy choice."}).status_code == 200
assert talk(visitor, "what is the best fruit to eat before an exam")[0] == "A banana is a handy choice."

said, mid = talk(visitor, "my email is a@b.com remember it")
assert visitor.post("/api/learn/rate", json={"message": mid, "good": True}).json["done"] == "private"

rid = learning.answer("where is the ETE lab")[0]
for n in range(3):
    said, mid = talk(visitor, "where is the ETE lab")
    assert visitor.post("/api/learn/rate", json={"message": mid, "good": False}).json["done"] == "sent"
assert learning.answer("where is the ETE lab") is None                              # reinforcement

assert owner.post("/api/learn/plan", json={"kind": "day", "task": "ask", "done": True}).status_code == 200
assert owner.get("/api/learn").json["plan"]["day"][0]["done"]
cal = owner.get("/api/learn/reminders.ics?at=19:00").get_data(as_text=True)
assert "DTSTART:" in cal and "T170000Z" in cal and cal.count("BEGIN:VEVENT") == 3     # 19:00 Kigali is 17:00 UTC
assert owner.get("/api/learn/reminders.ics?at=99:99").status_code == 400
assert "Block A" in owner.get("/api/learn/export").get_data(as_text=True)
saved = owner.get("/api/train/backup").json
assert saved["learning"]["examples"] and learning.restore(saved["learning"]) == 0
assert "supervised" in learning.answer("what are the types of machine learning?")[1]
assert "Could not" not in learning.answer("how do I unzip a file in termux")[1]
n = len(learning._approved())
learning.seed()
assert len(learning._approved()) == n
assert "unzip" not in owner.get("/api/learn/export").get_data(as_text=True)          # starter answers are not "yours"
print("learning: ok")
