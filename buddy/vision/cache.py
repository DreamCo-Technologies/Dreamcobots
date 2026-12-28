"""Tenant- and session-scoped SQLite cache; raw media is never persisted."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any


class VisionCache:
    def __init__(
        self, path: str | Path = ":memory:", *, ttl_seconds: int = 300
    ) -> None:
        if ttl_seconds < 1:
            raise ValueError("ttl_seconds must be positive")
        self.ttl_seconds, self._lock = ttl_seconds, threading.RLock()
        cache_path = Path(path) if str(path) != ":memory:" else None
        if cache_path is not None:
            import stat

            cache_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            parent_mode = stat.S_IMODE(cache_path.parent.stat().st_mode)
            if parent_mode & 0o077:
                raise PermissionError(
                    "persistent vision cache directory must be owner-only (0700)"
                )
            if cache_path.is_symlink():
                raise PermissionError(
                    "persistent vision cache must not follow symbolic links"
                )
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        if cache_path is not None:
            # Observation summaries can contain sensitive visual context; keep
            # both the database and SQLite WAL/journal sidecars in a private dir.
            try:
                cache_path.chmod(0o600)
            except OSError as exc:
                self._db.close()
                raise PermissionError(
                    "persistent vision cache must be restricted to owner-only permissions"
                ) from exc
        self._db.execute("PRAGMA foreign_keys=ON")
        self._db.execute("PRAGMA secure_delete=ON")
        if str(path) != ":memory:":
            self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("""CREATE TABLE IF NOT EXISTS vision_observations (
            cache_key TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, session_id TEXT NOT NULL,
            expires_at REAL NOT NULL, payload_json TEXT NOT NULL)""")
        self._db.execute(
            "CREATE INDEX IF NOT EXISTS idx_vision_cache_scope ON vision_observations(tenant_id, session_id)"
        )
        self._db.commit()

    def get(
        self, cache_key: str, *, tenant_id: str, session_id: str
    ) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute(
                "SELECT payload_json, expires_at FROM vision_observations WHERE cache_key=? AND tenant_id=? AND session_id=?",
                (cache_key, tenant_id, session_id),
            ).fetchone()
            if row is None:
                return None
            if float(row[1]) <= time.time():
                self._db.execute(
                    "DELETE FROM vision_observations WHERE cache_key=?", (cache_key,)
                )
                self._db.commit()
                return None
            return json.loads(row[0])

    def put(
        self,
        cache_key: str,
        payload: dict[str, Any],
        *,
        tenant_id: str,
        session_id: str,
    ) -> None:
        encoded = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        with self._lock:
            self._db.execute(
                "INSERT OR REPLACE INTO vision_observations VALUES(?,?,?,?,?)",
                (
                    cache_key,
                    tenant_id,
                    session_id,
                    time.time() + self.ttl_seconds,
                    encoded,
                ),
            )
            self._db.commit()

    def revoke_session(self, *, tenant_id: str, session_id: str) -> int:
        with self._lock:
            cursor = self._db.execute(
                "DELETE FROM vision_observations WHERE tenant_id=? AND session_id=?",
                (tenant_id, session_id),
            )
            self._db.commit()
            return int(cursor.rowcount)

    def close(self) -> None:
        with self._lock:
            self._db.close()
