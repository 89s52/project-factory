"""SQLite 存储适配器：只用标准库。"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

from ..errors import NotFoundError


class SqliteStore:
    """把对象存在 SQLite 的 blobs 表里。"""

    def __init__(self, path: Path) -> None:
        self._path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS blobs (key TEXT PRIMARY KEY, data BLOB NOT NULL)"
            )
            conn.commit()

    def put(self, key: str, data: bytes) -> None:
        with closing(sqlite3.connect(self._path)) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO blobs (key, data) VALUES (?, ?)",
                (key, data),
            )
            conn.commit()

    def get(self, key: str) -> bytes:
        with closing(sqlite3.connect(self._path)) as conn:
            row = conn.execute("SELECT data FROM blobs WHERE key = ?", (key,)).fetchone()
        if row is None:
            raise NotFoundError("blob", key)
        return bytes(row[0])

    def exists(self, key: str) -> bool:
        with closing(sqlite3.connect(self._path)) as conn:
            row = conn.execute("SELECT 1 FROM blobs WHERE key = ?", (key,)).fetchone()
        return row is not None

    def delete(self, key: str) -> None:
        with closing(sqlite3.connect(self._path)) as conn:
            cursor = conn.execute("DELETE FROM blobs WHERE key = ?", (key,))
            conn.commit()
        if cursor.rowcount == 0:
            raise NotFoundError("blob", key)

    def list(self, prefix: str = "") -> list[str]:
        with closing(sqlite3.connect(self._path)) as conn:
            rows = conn.execute(
                "SELECT key FROM blobs WHERE key LIKE ? ORDER BY key",
                (prefix + "%",),
            ).fetchall()
        return [str(row[0]) for row in rows]
