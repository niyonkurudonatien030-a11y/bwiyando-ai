"""SQLite access. The database path comes from KIYANDO_DB (default: instance/kiyando.db)."""
import os, sqlite3, json
from flask import g

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get('KIYANDO_DB', os.path.join(BASE, 'instance', 'kiyando.db'))

CONTENT_SCHEMA = """
CREATE TABLE entries(id INTEGER PRIMARY KEY, en TEXT, en_lc TEXT, field TEXT, status TEXT, approved TEXT, ap_plural TEXT,
  ap_source TEXT, cls INTEGER, cls_all TEXT, cls_conf TEXT, plural TEXT);
CREATE INDEX ix_entries_en ON entries(en_lc);
CREATE INDEX ix_entries_status ON entries(status, field);
CREATE TABLE rw_words(entry_id INTEGER, word TEXT);
CREATE TABLE rn_words(entry_id INTEGER, word TEXT);
CREATE INDEX ix_rw ON rw_words(entry_id); CREATE INDEX ix_rn ON rn_words(entry_id);
CREATE TABLE alts(id INTEGER PRIMARY KEY, entry_id INTEGER, alt TEXT, word TEXT, plural TEXT, def TEXT, root TEXT, field TEXT);
CREATE INDEX ix_alts ON alts(entry_id);
CREATE TABLE word_index(word TEXT, kind TEXT, entry_id INTEGER, extra TEXT);
CREATE INDEX ix_word ON word_index(word);
CREATE TABLE superseded(word TEXT PRIMARY KEY, concept TEXT, now TEXT, date TEXT);
CREATE TABLE noun_classes(cls INTEGER PRIMARY KEY, plural INTEGER, prefixes TEXT, example TEXT, gloss TEXT, rw TEXT, rn TEXT);
CREATE TABLE rules(code TEXT PRIMARY KEY, part INTEGER, part_name TEXT, title TEXT, statement TEXT, statement_rw TEXT, notes TEXT,
  cols TEXT, rows TEXT, ord INTEGER, source TEXT);
CREATE TABLE sentences(id INTEGER PRIMARY KEY, field TEXT, level TEXT, rules TEXT, en TEXT, rw TEXT, rn TEXT, ky TEXT,
  source TEXT, rn_reviewed INTEGER, entry_id INTEGER, template TEXT);
CREATE INDEX ix_sent_field ON sentences(field, level); CREATE INDEX ix_sent_entry ON sentences(entry_id);
CREATE TABLE templates(id TEXT PRIMARY KEY, level TEXT, rule TEXT, en TEXT, rw TEXT, rn TEXT, needs TEXT);
CREATE TABLE check_rules(code TEXT PRIMARY KEY, kind TEXT, pattern TEXT, severity TEXT, rule_ref TEXT, msg_en TEXT, msg_rw TEXT, fix TEXT);
CREATE TABLE ui_strings(key TEXT, lang TEXT, text TEXT, PRIMARY KEY(key, lang));
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE proverbs(id INTEGER PRIMARY KEY, rw TEXT, en TEXT, rw_meaning TEXT, kind TEXT, source TEXT);
CREATE TABLE readings(code TEXT PRIMARY KEY, title TEXT, kind TEXT, author TEXT, intro_en TEXT, intro_rw TEXT, text TEXT);
CREATE TABLE sound_items(id INTEGER PRIMARY KEY, parts TEXT, right_form TEXT, wrong TEXT, rule TEXT, why TEXT);
CREATE TABLE verb_roots(root TEXT PRIMARY KEY);
CREATE TABLE sources(id INTEGER PRIMARY KEY, file TEXT, title TEXT, used_for TEXT);
"""
CONTENT_TABLES = ['entries', 'rw_words', 'rn_words', 'alts', 'word_index', 'superseded', 'noun_classes', 'rules',
                  'sentences', 'templates', 'check_rules', 'ui_strings', 'meta',
                  'proverbs', 'readings', 'sound_items', 'sources', 'verb_roots']

USER_SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, full_name TEXT, role TEXT, pw_hash TEXT,
  lang TEXT DEFAULT 'en', country TEXT, created TEXT, xp INTEGER DEFAULT 0, streak INTEGER DEFAULT 0, last_day TEXT, is_demo INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY, user_id INTEGER, kind TEXT, skill TEXT, level TEXT, field TEXT, rule TEXT,
  started TEXT, finished TEXT, score REAL, total INTEGER, deadline TEXT);
CREATE INDEX IF NOT EXISTS ix_att_user ON attempts(user_id);
CREATE TABLE IF NOT EXISTS attempt_items(id INTEGER PRIMARY KEY, attempt_id INTEGER, n INTEGER, item TEXT, given TEXT,
  is_correct INTEGER, credit REAL, skill TEXT, rule_ref TEXT, answered TEXT);
CREATE INDEX IF NOT EXISTS ix_items_att ON attempt_items(attempt_id, n);
CREATE TABLE IF NOT EXISTS mastery(user_id INTEGER, skill TEXT, correct REAL, total INTEGER, PRIMARY KEY(user_id, skill));
"""


def connect(path=None):
    p = path or DB_PATH
    os.makedirs(os.path.dirname(p), exist_ok=True)
    con = sqlite3.connect(p)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    return con


def get_db():
    if 'db' not in g:
        g.db = connect()
    return g.db


def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def jl(s, default=None):
    try:
        return json.loads(s) if s else default
    except Exception:
        return default
