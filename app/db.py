"""Histórico local (SQLite) das leituras de cota e dos valores manuais."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from typing import Any

from .config import DB_PATH

_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quota_id TEXT NOT NULL,
    collected_at REAL NOT NULL,
    ok INTEGER NOT NULL,
    used REAL,
    limit_value REAL,
    percent REAL,
    reset_text TEXT,
    detail TEXT,
    error TEXT
);
CREATE INDEX IF NOT EXISTS idx_snapshots_quota ON snapshots(quota_id, collected_at);
CREATE TABLE IF NOT EXISTS manual_values (
    quota_id TEXT PRIMARY KEY,
    used REAL,
    limit_value REAL,
    percent REAL,
    reset_text TEXT,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS kv (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at REAL NOT NULL
);
"""


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


_conn: sqlite3.Connection | None = None


def db() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = connect()
        _conn.executescript(SCHEMA)
        _conn.commit()
    return _conn


def save_snapshot(quota_id: str, result: dict[str, Any]) -> None:
    with _lock:
        db().execute(
            "INSERT INTO snapshots(quota_id, collected_at, ok, used, limit_value, percent,"
            " reset_text, detail, error) VALUES (?,?,?,?,?,?,?,?,?)",
            (
                quota_id,
                time.time(),
                1 if result.get("ok") else 0,
                result.get("used"),
                result.get("limit"),
                result.get("percent"),
                result.get("reset_text"),
                json.dumps(result.get("detail") or {}, ensure_ascii=False),
                result.get("error"),
            ),
        )
        # Guarda 90 dias de histórico.
        db().execute("DELETE FROM snapshots WHERE collected_at < ?", (time.time() - 90 * 86400,))
        db().commit()


def latest_snapshot(quota_id: str) -> dict[str, Any] | None:
    """Última leitura e, se ela falhou, a última leitura boa."""
    with _lock:
        last = db().execute(
            "SELECT * FROM snapshots WHERE quota_id=? ORDER BY collected_at DESC LIMIT 1",
            (quota_id,),
        ).fetchone()
        good = db().execute(
            "SELECT * FROM snapshots WHERE quota_id=? AND ok=1 ORDER BY collected_at DESC LIMIT 1",
            (quota_id,),
        ).fetchone()
    if last is None:
        return None
    out = dict(good or last)
    out["limit"] = out.pop("limit_value", None)
    out["detail"] = json.loads(out.get("detail") or "{}")
    out["last_ok"] = bool(last["ok"])
    out["last_error"] = last["error"]
    out["last_attempt_at"] = last["collected_at"]
    return out


def set_manual(quota_id: str, used=None, limit=None, percent=None, reset_text=None) -> None:
    with _lock:
        db().execute(
            "INSERT INTO manual_values(quota_id, used, limit_value, percent, reset_text, updated_at)"
            " VALUES (?,?,?,?,?,?) ON CONFLICT(quota_id) DO UPDATE SET used=excluded.used,"
            " limit_value=excluded.limit_value, percent=excluded.percent,"
            " reset_text=excluded.reset_text, updated_at=excluded.updated_at",
            (quota_id, used, limit, percent, reset_text, time.time()),
        )
        db().commit()


def get_manual(quota_id: str) -> dict[str, Any] | None:
    with _lock:
        row = db().execute("SELECT * FROM manual_values WHERE quota_id=?", (quota_id,)).fetchone()
    return dict(row) if row else None


def set_kv(key: str, value: Any) -> None:
    with _lock:
        db().execute(
            "INSERT INTO kv(key, value, updated_at) VALUES (?,?,?) ON CONFLICT(key) DO UPDATE"
            " SET value=excluded.value, updated_at=excluded.updated_at",
            (key, json.dumps(value, ensure_ascii=False), time.time()),
        )
        db().commit()


def get_kv(key: str) -> tuple[Any, float] | None:
    with _lock:
        row = db().execute("SELECT value, updated_at FROM kv WHERE key=?", (key,)).fetchone()
    return (json.loads(row["value"]), row["updated_at"]) if row else None
