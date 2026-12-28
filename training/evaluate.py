"""Give a model the multiple-choice part of the Ikiyando exam (320 questions), to compare models before you choose one.

    python training/evaluate.py              the model in your .env, 100 questions
    python training/evaluate.py 320 my-model another number of questions and another model name

It uses LLM_BASE_URL and LLM_API_KEY like the site. Free keys allow few requests a minute, so it waits when told to.
"""
import gzip
import json
import os
import re
import sys
import time
from collections import Counter

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.path.exists(os.path.join(ROOT, ".env")):
    for line in open(os.path.join(ROOT, ".env"), encoding="utf-8"):
        k, eq, v = line.strip().partition("=")
        if eq and not k.startswith("#") and v.strip():
            os.environ.setdefault(k.strip(), v.strip().strip("\"'"))
BASE = (os.environ.get("LLM_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta/openai").rstrip("/")
KEY, count = os.environ.get("LLM_API_KEY", ""), int(sys.argv[1]) if len(sys.argv) > 1 else 100
MODEL = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("LLM_MODEL") or "gemini-3.8-flash"

items = [json.loads(x) for x in gzip.open(os.path.join(ROOT, "training", "data", "ikiyando_eval.jsonl.gz"), "rt", encoding="utf-8")]
items = [x for x in items if x.get("type") == "mc"]
items = items[::max(1, len(items) // count)][:count]
right, asked = Counter(), Counter()
for n, q in enumerate(items, 1):
    text = q["question"] + "\n" + "\n".join(f"{'ABCDEFGH'[i]}. {c}" for i, c in enumerate(q["choices"])) + "\nAnswer with the letter only."
    for wait in (5, 20, 60, 0):
        r = requests.post(BASE + "/chat/completions", headers={"Authorization": f"Bearer {KEY}"} if KEY else {}, timeout=120,
                          json={"model": MODEL, "messages": [{"role": "user", "content": text}]})
        if r.status_code not in (429, 500, 502, 503) or not wait:
            break
        time.sleep(wait)
    if r.status_code != 200:
        print(f"Stopped at question {n}: the service answered {r.status_code}. {r.text[:200]}")
        break
    said = re.findall(r"\b([A-H])\b", (r.json()["choices"][0]["message"].get("content") or "").upper())
    asked[q["task"]] += 1
    right[q["task"]] += bool(said) and said[-1] == "ABCDEFGH"[q["answer_index"]]
total = sum(asked.values())
if total:
    print(f"{MODEL}: {sum(right.values())} of {total} right ({100 * sum(right.values()) / total:.0f}%). Guessing gives about 25%.")
    for t in sorted(asked):
        print(f"  {t.removeprefix('eval_'):14} {right[t]} of {asked[t]}")
