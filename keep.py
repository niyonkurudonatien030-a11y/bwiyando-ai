"""Keeps the work that Kiyando Teacher and Ingoma Studio write to disk, so that a restart does not erase it.

A free Render instance forgets its disk. With PostgreSQL (DATABASE_URL) the learners' accounts and results
and the songs are copied into the database about every 30 seconds and put back after a restart. Work done
in the last half minute before a restart can still be lost."""
import atexit
import hashlib
import json
import logging
import os
import sqlite3
import threading
import time

import db

ON = db.PG or os.environ.get("KEEP_FILES") == "1"
FILE_MAX, TOTAL_MAX = 20 * 1024 * 1024, 200 * 1024 * 1024
TABLES = ("users", "attempts", "attempt_items", "mastery")
log = logging.getLogger("keep")
_lock = threading.Lock()
_folders, _tables, _seen = {}, {}, {}
_thread = None


def _put(path, data):
    db.run("DELETE FROM kept WHERE path=?", path)
    db.run("INSERT INTO kept (path, data, created) VALUES (?,?,?)", path, data, db.now())


def folder(name, root):
    """Put back the files that are missing under root, then watch it."""
    if not ON or name in _folders:
        return
    try:
        os.makedirs(root, exist_ok=True)
        base = os.path.realpath(root)
        for row in db.rows("SELECT path FROM kept WHERE path LIKE ?", name + "/%"):
            rel = row["path"][len(name) + 1:]
            target = os.path.realpath(os.path.join(base, rel))
            if not target.startswith(base + os.sep) or os.path.exists(target):
                continue
            data = db.one("SELECT data FROM kept WHERE path=?", row["path"])["data"]
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as f:
                f.write(bytes(data))
        _folders[name] = root      # only watched after a full restore, so a failure cannot erase the copy
        _start()
    except Exception:
        log.exception("restore %s", name)


def tables(name, path):
    """Put the learners' tables back into a freshly built SQLite file, then watch them."""
    if not ON or name in _tables:
        return
    try:
        marker = path + ".kept"
        row = db.one("SELECT data FROM kept WHERE path=?", name)
        if row and not os.path.exists(marker):
            saved = json.loads(bytes(row["data"]).decode())
            con = sqlite3.connect(path, timeout=30)
            try:
                with con:
                    for t in TABLES:
                        have = {c[1] for c in con.execute(f"PRAGMA table_info({t})")}
                        if t not in saved or not have:
                            continue
                        con.execute(f"DELETE FROM {t}")
                        cols = [c for c in saved[t]["columns"] if c in have]
                        where = [saved[t]["columns"].index(c) for c in cols]
                        con.executemany(f"INSERT INTO {t} ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                                        [[r[i] for i in where] for r in saved[t]["rows"]])
            finally:
                con.close()
        open(marker, "w").close()
        _tables[name] = path
        _start()
    except Exception:
        log.exception("restore %s", name)


def save():
    """Copy what changed. Safe to call at any time."""
    with _lock:
        for name, path in list(_tables.items()):
            try:
                con = sqlite3.connect(path, timeout=30)
                try:
                    out = {}
                    for t in TABLES:
                        cur = con.execute(f"SELECT * FROM {t}")
                        out[t] = {"columns": [c[0] for c in cur.description], "rows": cur.fetchall()}
                finally:
                    con.close()
                data = json.dumps(out).encode()
                mark = hashlib.sha256(data).hexdigest()
                if _seen.get(name) != mark:
                    _put(name, data)
                    _seen[name] = mark
            except Exception:
                log.exception("save %s", name)
        for name, root in list(_folders.items()):
            try:
                _save_folder(name, root)
            except Exception:
                log.exception("save %s", name)


def _save_folder(name, root):
    present, total = set(), 0
    for where, _, files in os.walk(root):
        for f in files:
            full = os.path.join(where, f)
            if f.endswith(".tmp") or os.path.islink(full):
                continue
            key = f"{name}/{os.path.relpath(full, root).replace(os.sep, '/')}"
            st = os.stat(full)
            present.add(key)
            total += st.st_size
            if st.st_size > FILE_MAX or total > TOTAL_MAX or _seen.get(key) == (st.st_mtime_ns, st.st_size):
                continue
            with open(full, "rb") as h:
                _put(key, h.read())
            _seen[key] = (st.st_mtime_ns, st.st_size)
    # Delete only what this process saw on disk and has since gone.
    for key in [k for k in _seen if k.startswith(name + "/") and k not in present]:
        db.run("DELETE FROM kept WHERE path=?", key)
        del _seen[key]


def _loop():
    while True:
        time.sleep(30)
        save()


def _start():
    global _thread
    if not _thread:
        _thread = threading.Thread(target=_loop, daemon=True)
        _thread.start()
        atexit.register(save)
