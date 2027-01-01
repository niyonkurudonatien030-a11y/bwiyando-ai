"""Storage. SQLite by default; PostgreSQL when DATABASE_URL is set."""
import os
import sqlite3
import threading
import time
import uuid

URL = os.environ.get("DATABASE_URL", "").strip()
PG = URL.startswith(("postgres://", "postgresql://"))
PATH = os.environ.get("DB_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "bwiyando.db"))
_local = threading.local()

SCHEMA = [
    "CREATE TABLE IF NOT EXISTS settings (k TEXT PRIMARY KEY, v TEXT)",
    "CREATE TABLE IF NOT EXISTS chats (id TEXT PRIMARY KEY, owner TEXT, title TEXT, created DOUBLE PRECISION, updated DOUBLE PRECISION)",
    "CREATE INDEX IF NOT EXISTS chats_owner ON chats(owner, updated)",
    "CREATE TABLE IF NOT EXISTS messages (id TEXT PRIMARY KEY, chat_id TEXT, role TEXT, content TEXT, meta TEXT, created DOUBLE PRECISION)",
    "CREATE INDEX IF NOT EXISTS messages_chat ON messages(chat_id, created)",
    "CREATE TABLE IF NOT EXISTS files (id TEXT PRIMARY KEY, owner TEXT, chat_id TEXT, name TEXT, mime TEXT, data BLOB, text TEXT, created DOUBLE PRECISION)",
    "CREATE INDEX IF NOT EXISTS files_owner ON files(owner)",
    "CREATE INDEX IF NOT EXISTS files_chat ON files(chat_id, created)",
    "CREATE TABLE IF NOT EXISTS shares (id TEXT PRIMARY KEY, chat_id TEXT, owner TEXT, title TEXT, body TEXT, created DOUBLE PRECISION)",
    "CREATE INDEX IF NOT EXISTS shares_chat ON shares(chat_id)",
    "CREATE TABLE IF NOT EXISTS sources (id TEXT PRIMARY KEY, kind TEXT, title TEXT, status TEXT, detail TEXT, n INTEGER, created DOUBLE PRECISION)",
    "CREATE TABLE IF NOT EXISTS chunks (id TEXT PRIMARY KEY, source_id TEXT, pos INTEGER, title TEXT, body TEXT)",
    "CREATE INDEX IF NOT EXISTS chunks_source ON chunks(source_id, pos)",
    "CREATE TABLE IF NOT EXISTS accounts (id TEXT PRIMARY KEY, name TEXT, low TEXT UNIQUE, pw TEXT, created DOUBLE PRECISION)",
    "CREATE TABLE IF NOT EXISTS memory (id TEXT PRIMARY KEY, owner TEXT, kind TEXT, text TEXT, created DOUBLE PRECISION)",
    "CREATE INDEX IF NOT EXISTS memory_owner ON memory(owner, created)",
    "CREATE TABLE IF NOT EXISTS problems (id TEXT PRIMARY KEY, tool TEXT, message TEXT, created DOUBLE PRECISION)",
    "CREATE TABLE IF NOT EXISTS kept (path TEXT PRIMARY KEY, data BLOB, created DOUBLE PRECISION)",
    "CREATE TABLE IF NOT EXISTS examples (id TEXT PRIMARY KEY, question TEXT, answer TEXT, bad TEXT, origin TEXT, status TEXT, up INTEGER, down INTEGER, source TEXT, created DOUBLE PRECISION)",
    "CREATE INDEX IF NOT EXISTS examples_status ON examples(status, created)",
    "CREATE TABLE IF NOT EXISTS plan_done (k TEXT PRIMARY KEY)",
    "CREATE TABLE IF NOT EXISTS usage_log (day TEXT, who TEXT, n INTEGER, PRIMARY KEY (day, who))",
]


def _connect():
    if PG:
        import psycopg
        return psycopg.connect(URL, autocommit=True)
    c = sqlite3.connect(PATH, timeout=30, isolation_level=None)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=NORMAL")
    return c


def _conn():
    if getattr(_local, "c", None) is None:
        _local.c = _connect()
    return _local.c


def _sql(s):
    return s.replace("?", "%s") if PG else s


def _run(sql, args):
    """Run once; if a PostgreSQL connection went stale, reconnect and retry."""
    try:
        cur = _conn().cursor()
        cur.execute(_sql(sql), args)
        return cur
    except Exception as e:
        if not PG or type(e).__name__ not in ("OperationalError", "InterfaceError", "AdminShutdown"):
            raise
        close()
        cur = _conn().cursor()
        cur.execute(_sql(sql), args)
        return cur


def run(sql, *args):
    return _run(sql, args).rowcount


def rows(sql, *args):
    cur = _run(sql, args)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def one(sql, *args):
    r = rows(sql, *args)
    return r[0] if r else None


def many(sql, data):
    """Insert many rows in one transaction."""
    run("BEGIN")
    try:
        _conn().cursor().executemany(_sql(sql), data)
        run("COMMIT")
    except Exception:
        run("ROLLBACK")
        raise


def together(steps):
    """Run several statements [(sql, args)] as one: all of them happen, or none."""
    run("BEGIN")
    try:
        cur = _conn().cursor()
        for sql, args in steps:
            cur.execute(_sql(sql), args)
        run("COMMIT")
    except Exception:
        run("ROLLBACK")
        raise


def stored(owner):
    """Bytes of files kept for one visitor."""
    size = "OCTET_LENGTH" if PG else "LENGTH"
    return int(one(f"SELECT COALESCE(SUM({size}(data)), 0) AS n FROM files WHERE owner=?", owner)["n"])


def clean_files(hours=24):
    """Delete uploads that were never sent with a message."""
    return run("DELETE FROM files WHERE chat_id='' AND created<?", now() - hours * 3600)


def close():
    c = getattr(_local, "c", None)
    _local.c = None
    if c is not None:
        try:
            c.close()
        except Exception:
            pass


def new_id():
    return uuid.uuid4().hex


def now():
    return time.time()


def get(k, default=""):
    r = one("SELECT v FROM settings WHERE k=?", k)
    return r["v"] if r else default


def put(k, v):
    run("INSERT INTO settings (k, v) VALUES (?, ?) ON CONFLICT (k) DO UPDATE SET v=excluded.v", k, v)


def count_use(day, who):
    run("INSERT INTO usage_log (day, who, n) VALUES (?, ?, 1) "
        "ON CONFLICT (day, who) DO UPDATE SET n=usage_log.n+1", day, who)
    return one("SELECT n FROM usage_log WHERE day=? AND who=?", day, who)["n"]


def init():
    for s in SCHEMA:
        run(s.replace("BLOB", "BYTEA") if PG else s)
    # Work that was running when the server stopped cannot be resumed.
    run("UPDATE sources SET status='failed', detail='The server restarted while reading this. Add it again.' WHERE status='reading'")
