"""store.py - content-addressed storage for audio and video, projects with history, forks
and a feed. The same folder layout as cpp/core/store.cpp:

  objects/ab/cdef...        media, named by SHA-256 of the bytes (stored once)
  objects/meta.json         hash -> {name, mime, size, info}  (the library)
  projects/<id>.json        current version;  history/<id>/<n>.json  every version
  feed.json                 published songs, newest first
"""
import hashlib
import json
import os
import secrets
import time


class Store:
    def __init__(self, root):
        self.root = root
        os.makedirs(os.path.join(root, "objects"), exist_ok=True)
        os.makedirs(os.path.join(root, "projects"), exist_ok=True)

    # ---------------------------------------------------------------- media
    def _path(self, h):
        return os.path.join(self.root, "objects", h[:2], h[2:])

    def put(self, data: bytes, name="", mime="application/octet-stream", info=None):
        h = hashlib.sha256(data).hexdigest()
        if not os.path.exists(self._path(h)):
            self._write(self._path(h), data)
        meta = self.meta()
        entry = meta.get(h, {"name": name, "mime": mime, "size": len(data), "added": time.time()})
        if info:
            entry["info"] = info
        if name and not entry.get("name"):
            entry["name"] = name
        meta[h] = entry
        self._write(self._meta_path(), json.dumps(meta).encode())
        return h

    def get(self, h) -> bytes:
        with open(self._path(h), "rb") as f:
            return f.read()

    def has(self, h):
        return len(h) == 64 and os.path.exists(self._path(h))

    def _meta_path(self):
        return os.path.join(self.root, "objects", "meta.json")

    def meta(self):
        try:
            with open(self._meta_path()) as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def set_info(self, h, info):
        meta = self.meta()
        if h in meta:
            meta[h]["info"] = info
            self._write(self._meta_path(), json.dumps(meta).encode())

    def object_count(self):
        n = 0
        for d, _, files in os.walk(os.path.join(self.root, "objects")):
            n += sum(1 for f in files if f != "meta.json" and not f.endswith(".tmp"))
        return n

    # ---------------------------------------------------------------- projects
    def save_project(self, p):
        p = dict(p)
        if not p.get("id"):
            p["id"] = secrets.token_hex(5)
        pid = str(p["id"])
        if not pid.replace("_", "").isalnum():          # the id becomes a file name: letters and digits only
            raise ValueError("bad project id")
        n = self.versions(pid) + 1
        p["version"] = n
        p["saved"] = time.time()
        text = json.dumps(p, ensure_ascii=False).encode("utf-8")
        self._write(os.path.join(self.root, "history", pid, f"{n}.json"), text)
        self._write(os.path.join(self.root, "projects", pid + ".json"), text)
        return pid

    def load_project(self, pid):
        if not pid.replace("_", "").isalnum():
            raise ValueError("bad project id")
        with open(os.path.join(self.root, "projects", pid + ".json"), encoding="utf-8") as f:
            return json.load(f)

    def versions(self, pid):
        d = os.path.join(self.root, "history", pid)
        return len([f for f in os.listdir(d) if f.endswith(".json")]) if os.path.isdir(d) else 0

    def list_projects(self):
        out = []
        for f in os.listdir(os.path.join(self.root, "projects")):
            if f.endswith(".json"):
                p = self.load_project(f[:-5])
                out.append({"id": p["id"], "title": p.get("title", ""), "owner": p.get("owner", ""), "parent": p.get("parent", ""),
                            "version": p.get("version", 1), "saved": p.get("saved", 0)})
        return sorted(out, key=lambda x: -x["saved"])

    def fork(self, pid, owner):
        p = self.load_project(pid)
        p.update(parent=pid, owner=owner, title=p.get("title", "Untitled") + " (remix)", id="")
        return self.save_project(p)                        # only JSON is written; audio hashes are shared

    def publish(self, pid, caption, render_hash=""):
        p = self.load_project(pid)
        feed = self.feed()
        feed.insert(0, {"project": pid, "title": p.get("title", ""), "owner": p.get("owner", ""), "caption": caption,
                        "audio": render_hash, "parent": p.get("parent", ""), "time": time.time()})
        self._write(os.path.join(self.root, "feed.json"), json.dumps(feed, ensure_ascii=False).encode("utf-8"))

    def feed(self):
        try:
            with open(os.path.join(self.root, "feed.json"), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return []

    @staticmethod
    def _write(path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, path)                              # write, then rename: never a half-written file
