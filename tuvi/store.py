"""Hàng đợi video và lịch sử đăng (SQLite)."""
import datetime as dt
import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT UNIQUE,
    kind TEXT, title TEXT, caption TEXT, hashtags TEXT, path TEXT,
    duration REAL, priority INTEGER DEFAULT 5,
    created_at TEXT, not_before TEXT, expires_at TEXT,
    status TEXT DEFAULT 'ready',      -- ready | posting | posted | failed | expired
    attempts INTEGER DEFAULT 0, posted_at TEXT, error TEXT
);
CREATE TABLE IF NOT EXISTS slots (
    day TEXT, time TEXT, status TEXT, video_id INTEGER, note TEXT,
    PRIMARY KEY (day, time)
);
CREATE TABLE IF NOT EXISTS runs (day TEXT PRIMARY KEY, produced_at TEXT, report TEXT);
"""


def now():
    return dt.datetime.now().replace(microsecond=0)


class Store:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def has_key(self, key):
        return self.db.execute("SELECT 1 FROM videos WHERE key=?", (key,)).fetchone() is not None

    def add_video(self, script, path, duration, not_before, expires_at, priority=5):
        self.db.execute(
            "INSERT OR REPLACE INTO videos (key, kind, title, caption, hashtags, path, duration, priority, created_at,"
            " not_before, expires_at, status) VALUES (?,?,?,?,?,?,?,?,?,?,?, 'ready')",
            (script["key"], script["kind"], script["title"], script["caption"], json.dumps(script["hashtags"]),
             str(path), duration, priority, now().isoformat(), not_before.isoformat(), expires_at.isoformat()))
        self.db.commit()

    def next_ready(self, at=None):
        at = (at or now()).isoformat()
        self.db.execute("UPDATE videos SET status='expired' WHERE status='ready' AND expires_at < ?", (at,))
        self.db.commit()
        return self.db.execute(
            "SELECT * FROM videos WHERE status='ready' AND not_before <= ? AND expires_at >= ? "
            "ORDER BY priority ASC, not_before ASC, id ASC LIMIT 1", (at, at)).fetchone()

    def get(self, vid):
        return self.db.execute("SELECT * FROM videos WHERE id=?", (vid,)).fetchone()

    def mark(self, vid, status, error=None):
        if status == "posted":
            self.db.execute("UPDATE videos SET status=?, posted_at=?, error=NULL WHERE id=?",
                            (status, now().isoformat(), vid))
        else:
            self.db.execute("UPDATE videos SET status=?, error=?, attempts=attempts+1 WHERE id=?", (status, error, vid))
        self.db.commit()

    def slot_done(self, day, time):
        return self.db.execute("SELECT 1 FROM slots WHERE day=? AND time=?", (day, time)).fetchone() is not None

    def mark_slot(self, day, time, status, video_id=None, note=None):
        self.db.execute("INSERT OR REPLACE INTO slots VALUES (?,?,?,?,?)", (day, time, status, video_id, note))
        self.db.commit()

    def produced(self, day):
        return self.db.execute("SELECT 1 FROM runs WHERE day=?", (day,)).fetchone() is not None

    def mark_produced(self, day, report):
        self.db.execute("INSERT OR REPLACE INTO runs VALUES (?,?,?)",
                        (day, now().isoformat(), json.dumps(report, ensure_ascii=False, default=str)[:20000]))
        self.db.commit()

    def listing(self, limit=30):
        return self.db.execute("SELECT id, kind, title, status, not_before, expires_at, posted_at, error "
                               "FROM videos ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
