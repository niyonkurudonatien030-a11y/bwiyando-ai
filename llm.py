"""Talks to any OpenAI-compatible model: Gemini, Groq, OpenRouter, Ollama, or your own."""
import json
import os

import requests

import db

BASE = (os.environ.get("LLM_BASE_URL") or "https://generativelanguage.googleapis.com/v1beta/openai").rstrip("/")
KEY = os.environ.get("LLM_API_KEY", "").strip()
MODEL = os.environ.get("LLM_MODEL") or "gemini-3.8-flash"
FALLBACKS = os.environ.get("LLM_FALLBACK_MODELS", "gemini-3.6-flash,gemini-3.5-flash-lite" if "googleapis" in BASE else "")
IMAGE_MODEL = os.environ.get("IMAGE_MODEL", "").strip()
IMAGE_BASE = (os.environ.get("IMAGE_BASE_URL") or BASE).rstrip("/")
IMAGE_KEY = (os.environ.get("IMAGE_API_KEY") or KEY).strip()


class LLMError(Exception):
    pass


def ready():
    return bool(KEY) or bool(os.environ.get("LLM_BASE_URL"))


def headers(key=None):
    k = KEY if key is None else key
    return {"Authorization": f"Bearer {k}"} if k else {}


def current_model():
    return db.get("model") or MODEL


def models():
    r = requests.get(BASE + "/models", headers=headers(), timeout=20)
    r.raise_for_status()
    return sorted(m["id"].removeprefix("models/") for m in r.json().get("data", []))


def _explain(status, body):
    try:
        j = json.loads(body)
        j = j[0] if isinstance(j, list) else j
        detail = j.get("error", j)
        detail = detail.get("message", "") if isinstance(detail, dict) else str(detail)
    except Exception:
        detail = body
    detail = str(detail)[:300]
    if status in (401, 403) or "api key" in detail.lower():
        return "The model service refused the API key. Check LLM_API_KEY."
    if status == 429:
        return "The free limit of the model is used up for now. Wait a minute, or try again tomorrow."
    if status == 404:
        return f"The model service does not know this model. Choose another one under Train > Model. ({detail})"
    if status >= 500:
        return "The model service is overloaded. Try again in a moment."
    return f"The model service answered with an error: {detail}"


def _open(messages, tools):
    names = []
    for m in [current_model()] + FALLBACKS.split(","):
        if m.strip() and m.strip() not in names:
            names.append(m.strip())
    err = "No model is set."
    for name in names:
        body = {"model": name, "messages": messages, "stream": True}
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"
        try:
            r = requests.post(BASE + "/chat/completions", json=body, headers=headers(), stream=True, timeout=(15, 150))
        except requests.RequestException:
            err = "Could not reach the model service. Check the internet connection and LLM_BASE_URL."
            continue
        if r.status_code == 200:
            return r
        err = _explain(r.status_code, r.text)
        r.close()
        # Another model may still work when this one is busy, missing or out of quota.
        if r.status_code not in (404, 429) and r.status_code < 500:
            break
    raise LLMError(err)


def stream(messages, tools=None):
    """Yield text pieces, then one final dict: the complete assistant message."""
    r = _open(messages, tools)
    text, calls = [], []
    try:
        for raw in r.iter_lines(chunk_size=None):
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                ev = json.loads(data)
            except ValueError:
                continue
            if ev.get("error"):
                raise LLMError(_explain(500, json.dumps(ev)))
            for ch in ev.get("choices") or []:
                d = ch.get("delta") or {}
                if d.get("content"):
                    text.append(d["content"])
                    yield d["content"]
                for tc in d.get("tool_calls") or []:
                    _merge(calls, tc)
    except requests.RequestException:
        raise LLMError("The connection to the model broke. Try again.")
    finally:
        r.close()
    msg = {"role": "assistant", "content": "".join(text)}
    if calls:
        for i, c in enumerate(calls):
            c.pop("index", None)
            c["id"] = c.get("id") or f"call_{i}_{db.new_id()[:8]}"
            c["type"] = "function"
        msg["tool_calls"] = calls
    yield msg


def _merge(calls, tc):
    """Join streamed pieces of a tool call. Unknown fields (such as Gemini's
    extra_content, which carries its thought signature) are kept, because the
    service may want them back."""
    f = tc.get("function") or {}
    target = None
    for c in calls:
        same_id = tc.get("id") and c.get("id") == tc["id"]
        same_slot = not tc.get("id") and c.get("index") == tc.get("index")
        if same_id or same_slot:
            target = c
    if target is None and calls and not f.get("name"):
        target = calls[-1]
    if target is None:
        c = dict(tc)
        c["function"] = {"name": f.get("name") or "", "arguments": f.get("arguments") or ""}
        calls.append(c)
        return
    target["function"]["arguments"] += f.get("arguments") or ""
    for k, v in tc.items():
        if k not in ("function", "id", "index", "type") and v:
            target[k] = v


def image(prompt):
    """PNG/JPEG bytes from an OpenAI-style image endpoint."""
    r = requests.post(IMAGE_BASE + "/images/generations", headers=headers(IMAGE_KEY), timeout=150,
                      json={"model": IMAGE_MODEL, "prompt": prompt, "n": 1, "response_format": "b64_json"})
    if r.status_code != 200:
        raise LLMError(_explain(r.status_code, r.text))
    import base64
    return base64.b64decode(r.json()["data"][0]["b64_json"])
