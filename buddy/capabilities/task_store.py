"""SQLite-backed, user-scoped task state and append-only audit events.

The authenticated host supplies the opaque owner ID. Never trust an HTTP
payload to choose an owner. This module records state only; it does not execute
external actions.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

STATUSES = {"proposed", "approved", "running", "verified", "needs_review", "rejected"}
_SECRET_FIELDS = {
    "apikey", "accesstoken", "authtoken", "bearertoken", "clientsecret",
    "credential", "credentials", "cookie", "password", "privatekey", "secret",
    "sessiontoken", "token",
}
_SECRET_PATTERNS = (
    ("aws_access_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("github_token", re.compile(r"(?i)\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("bearer_token", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{12,}")),
    ("service_key", re.compile(r"(?i)\bsk-[A-Za-z0-9_-]{16,}")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
)


def _reject_secrets(value, path="task"):
    if isinstance(value, dict):
        for key, item in value.items():
            normalized = re.sub(r"[^a-z]", "", str(key).casefold())
            if normalized in _SECRET_FIELDS:
                raise ValueError(f"{path}.{key}: credential fields must be stored in a secret manager")
            _reject_secrets(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _reject_secrets(item, f"{path}[{index}]")
    elif isinstance(value, str) and any(pattern.search(value) for _, pattern in _SECRET_PATTERNS):
        raise ValueError(f"{path}: credential-like value is not allowed in task state")


def credential_classes(value):
    """Return redacted credential classes using the same rules as task storage."""
    found = set()

    def visit(item):
        if isinstance(item, dict):
            for key, nested in item.items():
                normalized = re.sub(r"[^a-z]", "", str(key).casefold())
                if normalized in _SECRET_FIELDS:
                    found.add("credential_field")
                visit(nested)
        elif isinstance(item, list):
            for nested in item:
                visit(nested)
        elif isinstance(item, str):
            for label, pattern in _SECRET_PATTERNS:
                if pattern.search(item):
                    found.add(label)

    visit(value)
    return sorted(found)


class TaskStore:
    def __init__(self, path: str):
        self.path = str(Path(path).expanduser())
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS tasks (
                owner TEXT NOT NULL, id TEXT NOT NULL, payload TEXT NOT NULL,
                status TEXT NOT NULL, PRIMARY KEY(owner,id))""")
            db.execute("""CREATE TABLE IF NOT EXISTS events (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                owner TEXT NOT NULL, task_id TEXT NOT NULL, status TEXT NOT NULL,
                recorded_at TEXT NOT NULL)""")
        if self.path != ":memory:":
            os.chmod(self.path, 0o600)

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.execute("PRAGMA busy_timeout=10000")
        return db

    @staticmethod
    def _validate(owner, task_id):
        if not isinstance(owner, str) or not owner.strip() or owner != owner.strip() or len(owner) > 128:
            raise ValueError("opaque authenticated owner ID required")
        if not isinstance(task_id, str) or not task_id.strip() or task_id != task_id.strip() or len(task_id) > 128:
            raise ValueError("task ID required")

    def put(self, owner: str, packet: dict):
        if not isinstance(packet, dict):
            raise ValueError("task packet must be an object")
        _reject_secrets(packet)
        task_id = packet.get("task_id")
        self._validate(owner, task_id)
        if packet.get("status", "proposed") != "proposed":
            raise ValueError("new tasks must be proposed")
        serialized = json.dumps(packet, allow_nan=False, sort_keys=True)
        if len(serialized) > 50000:
            raise ValueError("task too large")
        with self._connect() as db:
            db.execute("INSERT INTO tasks(owner,id,payload,status) VALUES(?,?,?,?)",
                       (owner, task_id, serialized, "proposed"))
            self._event(db, owner, task_id, "proposed")

    def get(self, owner: str, task_id: str):
        self._validate(owner, task_id)
        with self._connect() as db:
            row = db.execute("SELECT payload,status FROM tasks WHERE owner=? AND id=?",
                             (owner, task_id)).fetchone()
        return None if row is None else {**json.loads(row[0]), "status": row[1]}

    def list(self, owner: str):
        self._validate(owner, "_")
        with self._connect() as db:
            rows = db.execute("SELECT id FROM tasks WHERE owner=? ORDER BY id", (owner,)).fetchall()
        return [self.get(owner, row[0]) for row in rows]

    def transition(self, owner: str, task_id: str, *, expected: str, target: str):
        self._validate(owner, task_id)
        allowed = {
            "proposed": {"approved", "rejected"},
            "approved": {"running", "rejected"},
            "running": {"verified", "needs_review"},
            "needs_review": {"approved", "rejected"},
        }
        if target not in STATUSES or target not in allowed.get(expected, set()):
            raise ValueError("invalid state transition")
        with self._connect() as db:
            changed = db.execute(
                "UPDATE tasks SET status=? WHERE owner=? AND id=? AND status=?",
                (target, owner, task_id, expected)).rowcount
            if changed != 1:
                raise ValueError("task not found or state changed")
            self._event(db, owner, task_id, target)

    @staticmethod
    def _event(db, owner, task_id, status):
        db.execute("INSERT INTO events(owner,task_id,status,recorded_at) VALUES(?,?,?,?)",
                   (owner, task_id, status, datetime.now(timezone.utc).isoformat()))

    def history(self, owner: str, task_id: str):
        self._validate(owner, task_id)
        with self._connect() as db:
            rows = db.execute(
                "SELECT status,recorded_at FROM events WHERE owner=? AND task_id=? ORDER BY sequence",
                (owner, task_id)).fetchall()
        return [{"status": status, "recorded_at": timestamp} for status, timestamp in rows]
