"""
SQLite-backed storage for captured HTTP flows.

One row per request/response pair. Bodies are stored as-is (bytes) so
binary responses (images, etc.) round-trip correctly; the UI decides how
to render them.
"""
from __future__ import annotations

import sqlite3
import threading
import time
from typing import Optional, Sequence

SCHEMA = """
CREATE TABLE IF NOT EXISTS flows (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp REAL NOT NULL,
    method TEXT NOT NULL,
    scheme TEXT NOT NULL,
    host TEXT NOT NULL,
    port INTEGER NOT NULL,
    path TEXT NOT NULL,
    status_code INTEGER,
    request_headers TEXT,
    request_body BLOB,
    response_headers TEXT,
    response_body BLOB,
    duration_ms REAL,
    tags TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_flows_host ON flows(host);
CREATE INDEX IF NOT EXISTS idx_flows_status ON flows(status_code);
CREATE INDEX IF NOT EXISTS idx_flows_method ON flows(method);
"""


class Storage:
    """Thread-safe-ish SQLite wrapper: one connection per thread.

    mitmproxy's capture runs on a background asyncio thread while the GTK
    UI reads on the main thread, so each thread gets its own connection
    rather than sharing one (sqlite3 connections aren't safe to share
    across threads without care).
    """

    def __init__(self, path: str):
        self.path = path
        self._local = threading.local()
        self._init_schema()

    def _init_schema(self) -> None:
        conn = sqlite3.connect(self.path)
        conn.executescript(SCHEMA)
        conn.commit()
        conn.close()

    def _conn(self) -> sqlite3.Connection:
        if not hasattr(self._local, "conn"):
            conn = sqlite3.connect(self.path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self._local.conn = conn
        return self._local.conn

    def save_flow(
        self,
        method: str,
        scheme: str,
        host: str,
        port: int,
        path: str,
        status_code: Optional[int],
        request_headers: str,
        request_body: bytes,
        response_headers: str,
        response_body: bytes,
        duration_ms: Optional[float],
    ) -> int:
        conn = self._conn()
        cur = conn.execute(
            """INSERT INTO flows
               (timestamp, method, scheme, host, port, path, status_code,
                request_headers, request_body, response_headers, response_body,
                duration_ms)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                time.time(), method, scheme, host, port, path, status_code,
                request_headers, request_body, response_headers, response_body,
                duration_ms,
            ),
        )
        conn.commit()
        return cur.lastrowid

    def query(self, where_sql: str = "1=1", params: Sequence = ()) -> list[sqlite3.Row]:
        conn = self._conn()
        return conn.execute(
            f"SELECT id, timestamp, method, scheme, host, port, path, "
            f"status_code, duration_ms, tags FROM flows "
            f"WHERE {where_sql} ORDER BY id DESC LIMIT 2000",
            params,
        ).fetchall()

    def get(self, flow_id: int) -> Optional[sqlite3.Row]:
        conn = self._conn()
        return conn.execute("SELECT * FROM flows WHERE id = ?", (flow_id,)).fetchone()
