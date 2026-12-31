"""Bwiyando PIE inside the app, with no model key. Run: python tests/test_pie.py"""
import json
import os
import sys
import tempfile

os.environ.update(DATA_DIR=tempfile.mkdtemp(), LLM_API_KEY="", GEMINI_API_KEY="", DATABASE_URL="")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app as A  # noqa: E402
import llm  # noqa: E402
import pie_app  # noqa: E402

llm.ready = lambda: False
c = A.app.test_client()
base = "/apps/pie/"
for page in ("", "app.js", "style.css"):
    assert c.get(base + page).status_code == 200, page
assert c.get(base + "api/v1/system/info").get_json()["execution"] is False
r = c.post(base + "api/v1/chat", json={"message": "write a python calculator", "run": True, "use_ai": True}).get_json()
assert r["solved"] and r["status"]["executed"] is None and r["provider"] == "built-in"
assert c.post(base + "api/v1/chat", data="message=x").status_code >= 400
assert c.post(base + "api/v1/progress/lesson", json={"lesson": "c-hello", "learner": "z" * 30}).status_code == 200
assert c.get(base + "api/v1/progress").get_json()["completed_lessons"] == ["c-hello"]
other = A.app.test_client()
assert other.get(base + "api/v1/progress?learner=" + "z" * 30).get_json()["completed_lessons"] == []


def say(text):
    return c.post("/api/chat", json={"text": text}).get_data(as_text=True)


assert "without an AI model" in say("Write a C program that calculates the average of five marks")
assert "totl" in say("fix this python code\n```python\nprint(totl)\n```")
assert "without an AI model" not in say("What is Kubara Lab?")
assert json.loads(pie_app.tool({"code": "x = (", "language": "python"}))["status"]["syntax_validated"] is False
assert any(a["id"] == "pie" for a in c.get("/api/apps").get_json())
print("Bwiyando PIE: OK")
