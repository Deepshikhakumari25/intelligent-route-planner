"""Lightweight SQLite persistence for routing events (traffic changes,
closures). Uses stdlib sqlite3; the DB file lives under backend/data/.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

DB_PATH = Path(__file__).resolve().parents[2] / "data" / "irp_events.db"


class EventLog:
    def __init__(self, path: Path = DB_PATH):
        self._lock = threading.Lock()
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS events(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts REAL NOT NULL,
                    kind TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    state_version INTEGER
                )"""
            )

    def _conn(self):
        conn = sqlite3.connect(str(self.path), timeout=10)
        conn.row_factory = sqlite3.Row
        return conn

    def record(self, kind: str, payload: dict, state_version: int | None = None):
        with self._lock:
            with self._conn() as conn:
                conn.execute(
                    "INSERT INTO events(ts, kind, payload, state_version) VALUES(?,?,?,?)",
                    (time.time(), kind, json.dumps(payload), state_version),
                )
