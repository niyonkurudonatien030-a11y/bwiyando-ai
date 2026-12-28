"""Ifoto Studio: asks an image model of Google to make or change pictures.

The editor itself works in the browser. This file keeps the secret key and passes the work to Google. hub.py checks who
may use it and counts the pictures of the day. It uses the same settings as create_image in the chat.
"""
import base64
import binascii
import os
import threading

import requests

import llm

env = os.environ.get
GOOGLE = "https://generativelanguage.googleapis.com/v1beta"
KEY, MODEL = llm.IMAGE_KEY, llm.IMAGE_MODEL
SIZE = env("IMAGE_SIZE") or "1K"
PASSWORD = env("STUDIO_PASSWORD", "")
DAILY = int(env("DAILY_PICTURES") or 30)
READY = bool(KEY and MODEL and "googleapis.com" in llm.IMAGE_BASE)
RATIOS = {"1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"}
MAX_IMAGE = 9_000_000

STYLES = {
    "photo": "A realistic photograph with natural light and true colours.",
    "portrait": "A studio portrait photograph with soft light and a simple background.",
    "paint": "An oil painting with visible brush strokes.",
    "water": "A watercolour painting on textured paper.",
    "draw": "A detailed pencil drawing on white paper.",
    "flat": "A flat illustration with clear shapes and few colours.",
    "poster": "A bold poster with a strong composition and room for a title.",
    "three": "A polished 3D render with soft shadows.",
    "product": "A product photograph on a clean background with soft shadows.",
}
RULES = ("Rules: no sexual or nude content, and nothing that humiliates a person. Never make anyone who may be under 18 look older or "
         "less dressed. When a real person is in the photo, keep the face and body as they are.")
TASKS = {
    "new": "Make one picture. {prompt} {style}",
    "edit": "Change this photo as asked, and keep everything else exactly as it is: the same framing, people, objects and light. The change: {prompt}",
    "fill": "The first image is a photo. The second image is its mask. Change only the part that is white in the mask, so that it shows: {prompt}. "
            "Match the light, perspective, grain and colours around it. Keep the black part exactly the same, with the same framing. Return the whole photo without the mask.",
    "expand": "The first image is a photo with plain grey around it. The second image is a mask: white marks the grey part. Continue the photo naturally "
              "into the white part. {prompt} Keep the black part exactly the same, with the same framing. Return the whole picture without any grey.",
    "mask": "Make a mask of this photo with the same framing. Paint the main subject pure white, with exact edges, and everything else pure black. No grey, no text.",
}
IMAGES = {"new": 0, "edit": 1, "mask": 1, "fill": 2, "expand": 2}

_busy = threading.Semaphore(3)


class Problem(Exception):
    def __init__(self, text, code=400):
        self.text, self.code = text, code


def read_image(x):
    try:
        data = base64.b64decode(str(x["data"]), validate=True)
    except (KeyError, TypeError, ValueError, binascii.Error):
        raise Problem("The picture did not arrive properly.")
    mime = "image/png" if data[:8] == b"\x89PNG\r\n\x1a\n" else "image/jpeg" if data[:3] == b"\xff\xd8\xff" else ""
    if not mime or len(data) > MAX_IMAGE:
        raise Problem("The picture must be a JPEG or PNG of at most 9 MB.")
    return {"mime": mime, "data": x["data"]}


def find_image(x):
    """The first picture anywhere in the answer. Google returns it in slightly different places for each method."""
    if isinstance(x, dict):
        mime = x.get("mime_type") or x.get("mimeType") or ""
        if isinstance(x.get("data"), str) and len(x["data"]) > 100 and (mime.startswith("image/") or x.get("type") == "image") and not x.get("thought"):
            return {"mime": mime or "image/png", "data": x["data"]}
        x = list(x.values())
    if isinstance(x, list):
        for y in x:
            found = find_image(y)
            if found:
                return found
    return None


def explain(r):
    try:
        text = str(r.json()["error"]["message"])[:300]
    except Exception:
        text = ""
    if r.status_code in (401, 403) or "api key" in text.lower():
        return "Google refused the API key. Check IMAGE_API_KEY (or LLM_API_KEY)."
    if r.status_code == 429:
        return "Google's limit is reached. Image models need a project with billing turned on. Check it in Google AI Studio, or wait a little."
    if r.status_code == 404:
        return f"Google does not know the model {MODEL}. Check IMAGE_MODEL."
    if r.status_code >= 500:
        return "The image model is overloaded. Try again in a moment."
    return "The image model answered with an error: " + (text or str(r.status_code))


def ask_model(text, images, ratio):
    """Interactions is Google's current method. If it refuses the form of the request, the older generateContent is tried once."""
    head = {"x-goog-api-key": KEY}
    new = {"model": MODEL, "store": False,
           "input": [{"type": "text", "text": text}] + [{"type": "image", "mime_type": i["mime"], "data": i["data"]} for i in images],
           "response_format": {"type": "image", "aspect_ratio": ratio, "image_size": SIZE}}
    old = {"contents": [{"role": "user", "parts": [{"text": text}] + [{"inline_data": {"mime_type": i["mime"], "data": i["data"]}} for i in images]}],
           "generationConfig": {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": ratio, "imageSize": SIZE}}}
    r = None
    for path, data in (("/interactions", new), (f"/models/{MODEL}:generateContent", old)):
        try:
            r = requests.post(GOOGLE + path, json=data, headers=head, timeout=(15, 150))
        except requests.RequestException:
            raise Problem("The image model did not answer. Try again.", 502)
        if r.status_code not in (400, 404):
            break
    if r.status_code != 200:
        raise Problem(explain(r), 502)
    found = find_image(r.json())
    if not found:
        raise Problem("The model made no picture. It may have refused the request. Describe it in another way.", 422)
    return found


def work(j, count):
    """j is what the editor sent. count(1) takes one picture of the day, count(-1) gives it back when the model failed."""
    if not READY:
        raise Problem("The owner has not set up the image model yet.", 503)
    mode, prompt, ratio = j.get("mode"), " ".join(str(j.get("prompt") or "").split())[:2000], j.get("ratio")
    if mode not in TASKS:
        raise Problem("This kind of work is not known.")
    if ratio not in RATIOS:
        raise Problem("This shape is not known.")
    if not prompt and mode in ("new", "edit", "fill"):
        raise Problem("Write what you want first.")
    given = j.get("images") or []
    if not isinstance(given, list) or len(given) != IMAGES[mode]:
        raise Problem("The picture did not arrive properly.")
    images = [read_image(x) for x in given]
    text = TASKS[mode].replace("{style}", STYLES.get(j.get("style"), "")).replace("{prompt}", prompt) + "\n" + RULES
    count(1)
    if not _busy.acquire(timeout=25):
        count(-1)
        raise Problem("Many pictures are being made now. Try again in a moment.", 503)
    try:
        found = ask_model(text, images, ratio)
    except Exception:
        count(-1)
        raise
    finally:
        _busy.release()
    return found
