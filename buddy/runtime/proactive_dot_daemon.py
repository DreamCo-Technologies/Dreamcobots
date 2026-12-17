"""Durable, tenant-scoped background task runtime for Buddy.

This module is an application runtime, not a GitHub Actions scheduler. It uses
SQLite transactions, leases, idempotency keys and explicit policy decisions.
External effects are never authorized by queue state alone.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import closing
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping


class TaskBlocked(PermissionError):
    pass


@dataclass(frozen=True)
class TaskEnvelope:
    owner_id: str
    capability: str
    payload: Mapping[str, Any]
    idempotency_key: str
    priority: int = 50
    requires_approval: bool = False
    max_attempts: int = 3
    timeout_seconds: int = 300

    def validate(self) -> None:
        if not isinstance(self.owner_id, str) or not self.owner_id.strip() or not isinstance(self.capability, str) or not self.capability.strip():
            raise ValueError("owner_id and capability are required")
        if not isinstance(self.idempotency_key, str) or not self.idempotency_key.strip() or len(self.idempotency_key) > 240:
            raise ValueError("idempotency_key must contain 1-240 characters")
        if type(self.max_attempts) is not int or not 1 <= self.max_attempts <= 10:
            raise ValueError("max_attempts must be an integer between 1 and 10")
        if type(self.timeout_seconds) is not int or not 1 <= self.timeout_seconds <= 86400:
            raise ValueError("timeout_seconds must be an integer between 1 and 86400")
        if type(self.priority) is not int or not -100 <= self.priority <= 100:
            raise ValueError("priority must be an integer between -100 and 100")
        if type(self.requires_approval) is not bool:
            raise ValueError("requires_approval must be a boolean")
        if "_buddy_execution" in self.payload:
            raise ValueError("_buddy_execution is reserved for runtime metadata")
        json.dumps(dict(self.payload), sort_keys=True, allow_nan=False)


class DurableTaskQueue:
    """SQLite-backed queue with atomic claims and expiring worker leases."""

    def __init__(self, db_path: str | Path, *, lease_seconds: int = 120) -> None:
        if lease_seconds < 5:
            raise ValueError("lease_seconds must be at least 5")
        self.db_path = str(db_path)
        if self.db_path == ":memory:":
            raise ValueError("DurableTaskQueue requires a file-backed SQLite database")
        self.lease_seconds = lease_seconds
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS buddy_tasks (
                    task_id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    capability TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL,
                    priority INTEGER NOT NULL,
                    status TEXT NOT NULL CHECK(status IN
                      ('queued','running','awaiting_approval','succeeded','failed','cancelled')),
                    attempts INTEGER NOT NULL,
                    max_attempts INTEGER NOT NULL,
                    timeout_seconds INTEGER NOT NULL,
                    worker_id TEXT,
                    lease_until REAL,
                    result_json TEXT,
                    error_code TEXT,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    UNIQUE(owner_id, idempotency_key)
                );
                CREATE INDEX IF NOT EXISTS idx_buddy_tasks_claim
                  ON buddy_tasks(status, priority DESC, created_at ASC);
                CREATE INDEX IF NOT EXISTS idx_buddy_tasks_lease
                  ON buddy_tasks(status, lease_until);
                CREATE TABLE IF NOT EXISTS buddy_task_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL REFERENCES buddy_tasks(task_id),
                    event_type TEXT NOT NULL,
                    detail_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
            """)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.db_path, timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=15000")
        return db

    @staticmethod
    def _event(db: sqlite3.Connection, task_id: str, event: str,
               detail: Mapping[str, Any], now: float) -> None:
        db.execute(
            "INSERT INTO buddy_task_events(task_id,event_type,detail_json,created_at) VALUES(?,?,?,?)",
            (task_id, event, json.dumps(dict(detail), sort_keys=True, allow_nan=False), now),
        )

    def enqueue(self, envelope: TaskEnvelope, *, policy: Callable[[str, Mapping[str, Any]], str]) -> dict[str, Any]:
        envelope.validate()
        decision = policy(envelope.capability, envelope.payload)
        if decision not in {"AUTO_ALLOW", "REQUIRE_APPROVAL", "BLOCK"}:
            raise ValueError("policy must return AUTO_ALLOW, REQUIRE_APPROVAL, or BLOCK")
        if decision == "BLOCK":
            raise TaskBlocked("capability_blocked_by_policy")
        status = "awaiting_approval" if decision == "REQUIRE_APPROVAL" or envelope.requires_approval else "queued"
        serialized_payload = json.dumps(dict(envelope.payload), sort_keys=True, allow_nan=False)
        now, task_id = time.time(), str(uuid.uuid4())
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute(
                "SELECT * FROM buddy_tasks WHERE owner_id=? AND idempotency_key=?",
                (envelope.owner_id, envelope.idempotency_key),
            ).fetchone()
            if existing:
                same_request = (
                    existing["capability"] == envelope.capability
                    and existing["payload_json"] == serialized_payload
                    and existing["priority"] == envelope.priority
                    and existing["max_attempts"] == envelope.max_attempts
                    and existing["timeout_seconds"] == envelope.timeout_seconds
                )
                if not same_request:
                    db.rollback()
                    raise TaskBlocked("idempotency_key_reused_with_different_task")
                if status == "awaiting_approval" and existing["status"] == "queued":
                    db.execute(
                        "UPDATE buddy_tasks SET status='awaiting_approval',updated_at=? WHERE task_id=?",
                        (now, existing["task_id"]),
                    )
                    self._event(db, existing["task_id"], "approval_required",
                                {"reason": "policy_or_envelope_requires_approval"}, now)
                    existing = db.execute(
                        "SELECT * FROM buddy_tasks WHERE task_id=?", (existing["task_id"],)
                    ).fetchone()
                db.commit()
                return dict(existing)
            db.execute("""
                INSERT INTO buddy_tasks(task_id,owner_id,capability,payload_json,idempotency_key,
                  priority,status,attempts,max_attempts,timeout_seconds,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
            """, (task_id, envelope.owner_id, envelope.capability,
                  serialized_payload, envelope.idempotency_key, envelope.priority, status, 0,
                  envelope.max_attempts, envelope.timeout_seconds, now, now))
            self._event(db, task_id, "enqueued", {"policy": decision, "status": status}, now)
            row = db.execute("SELECT * FROM buddy_tasks WHERE task_id=?", (task_id,)).fetchone()
            db.commit()
            return dict(row)

    def approve(self, task_id: str, *, owner_id: str) -> dict[str, Any]:
        now = time.time()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            cur = db.execute("""
                UPDATE buddy_tasks SET status='queued',updated_at=?
                WHERE task_id=? AND owner_id=? AND status='awaiting_approval'
            """, (now, task_id, owner_id))
            if cur.rowcount != 1:
                db.rollback()
                raise TaskBlocked("approval_not_applicable_or_wrong_owner")
            self._event(db, task_id, "owner_approved", {"owner_id": owner_id}, now)
            row = db.execute("SELECT * FROM buddy_tasks WHERE task_id=?", (task_id,)).fetchone()
            db.commit()
            return dict(row)

    def claim(self, worker_id: str) -> dict[str, Any] | None:
        if not worker_id.strip():
            raise ValueError("worker_id is required")
        now = time.time()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            # Expired leases are retried or dead-lettered before new work is claimed.
            expired = db.execute("""
                SELECT task_id,attempts,max_attempts FROM buddy_tasks
                WHERE status='running' AND lease_until < ?
            """, (now,)).fetchall()
            for row in expired:
                next_status = "queued" if row["attempts"] < row["max_attempts"] else "failed"
                db.execute("""
                    UPDATE buddy_tasks SET status=?,worker_id=NULL,lease_until=NULL,
                      error_code='worker_lease_expired',updated_at=? WHERE task_id=?
                """, (next_status, now, row["task_id"]))
                self._event(db, row["task_id"], "lease_expired", {"next_status": next_status}, now)
            row = db.execute("""
                SELECT * FROM buddy_tasks WHERE status='queued' AND attempts < max_attempts
                ORDER BY priority DESC,created_at ASC LIMIT 1
            """).fetchone()
            if row is None:
                db.commit()
                return None
            db.execute("""
                UPDATE buddy_tasks SET status='running',worker_id=?,lease_until=?,
                  attempts=attempts+1,updated_at=? WHERE task_id=? AND status='queued'
            """, (worker_id, now + self.lease_seconds, now, row["task_id"]))
            self._event(db, row["task_id"], "claimed", {"worker_id": worker_id}, now)
            claimed = db.execute("SELECT * FROM buddy_tasks WHERE task_id=?", (row["task_id"],)).fetchone()
            db.commit()
            return dict(claimed)

    def heartbeat(self, task_id: str, worker_id: str) -> None:
        now = time.time()
        with closing(self._connect()) as db:
            cur = db.execute("""
                UPDATE buddy_tasks SET lease_until=?,updated_at=?
                WHERE task_id=? AND worker_id=? AND status='running'
            """, (now + self.lease_seconds, now, task_id, worker_id))
            if cur.rowcount != 1:
                raise TaskBlocked("worker_does_not_own_active_lease")

    def finish(self, task_id: str, worker_id: str, result: Mapping[str, Any]) -> None:
        serialized = json.dumps(dict(result), sort_keys=True, allow_nan=False)
        now = time.time()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            cur = db.execute("""
                UPDATE buddy_tasks SET status='succeeded',result_json=?,worker_id=NULL,
                  lease_until=NULL,updated_at=?
                WHERE task_id=? AND worker_id=? AND status='running'
            """, (serialized, now, task_id, worker_id))
            if cur.rowcount != 1:
                db.rollback()
                raise TaskBlocked("worker_does_not_own_active_lease")
            self._event(db, task_id, "succeeded", {"result_keys": sorted(str(key) for key in result)}, now)
            db.commit()

    def fail(self, task_id: str, worker_id: str, error_code: str) -> None:
        now = time.time()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT attempts,max_attempts FROM buddy_tasks WHERE task_id=? AND worker_id=? AND status='running'",
                             (task_id, worker_id)).fetchone()
            if row is None:
                db.rollback()
                raise TaskBlocked("worker_does_not_own_active_lease")
            status = "queued" if row["attempts"] < row["max_attempts"] else "failed"
            db.execute("""
                UPDATE buddy_tasks SET status=?,error_code=?,worker_id=NULL,lease_until=NULL,updated_at=?
                WHERE task_id=?
            """, (status, error_code[:128], now, task_id))
            self._event(db, task_id, "failed_attempt", {"error_code": error_code[:128], "next_status": status}, now)
            db.commit()

    def cancel(self, task_id: str, *, owner_id: str) -> None:
        """Cancel work before claim; running handlers require cooperative cancellation."""
        now = time.time()
        with closing(self._connect()) as db:
            cur = db.execute("""
                UPDATE buddy_tasks SET status='cancelled',worker_id=NULL,lease_until=NULL,updated_at=?
                WHERE task_id=? AND owner_id=? AND status IN ('queued','awaiting_approval')
            """, (now, task_id, owner_id))
            if cur.rowcount != 1:
                raise TaskBlocked("task_not_cancellable_or_wrong_owner")
            self._event(db, task_id, "cancelled", {"owner_id": owner_id}, now)


    def await_approval(self, task_id: str, worker_id: str, reason: str) -> None:
        now = time.time()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            cur = db.execute("""
                UPDATE buddy_tasks SET status='awaiting_approval',worker_id=NULL,
                  lease_until=NULL,error_code=?,updated_at=?
                WHERE task_id=? AND worker_id=? AND status='running'
            """, (reason[:128], now, task_id, worker_id))
            if cur.rowcount != 1:
                db.rollback()
                raise TaskBlocked("worker_does_not_own_active_lease")
            self._event(db, task_id, "approval_required_at_execution", {"reason": reason[:128]}, now)
            db.commit()

    def block(self, task_id: str, worker_id: str, reason: str) -> None:
        now = time.time()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            cur = db.execute("""
                UPDATE buddy_tasks SET status='failed',worker_id=NULL,lease_until=NULL,
                  error_code=?,updated_at=?
                WHERE task_id=? AND worker_id=? AND status='running'
            """, (reason[:128], now, task_id, worker_id))
            if cur.rowcount != 1:
                db.rollback()
                raise TaskBlocked("worker_does_not_own_active_lease")
            self._event(db, task_id, "blocked_at_execution", {"reason": reason[:128]}, now)
            db.commit()

    def run_once(self, worker_id: str, handlers: Mapping[str, Callable[[Mapping[str, Any]], Mapping[str, Any]]],
                 *, policy: Callable[[str, Mapping[str, Any]], str]) -> dict[str, Any] | None:
        task = self.claim(worker_id)
        if task is None:
            return None
        payload = json.loads(task["payload_json"])
        try:
            decision = policy(task["capability"], payload)
            if decision == "REQUIRE_APPROVAL":
                self.await_approval(task["task_id"], worker_id, "execution_policy_changed_after_enqueue")
                return {"task_id": task["task_id"], "status": "awaiting_approval"}
            if decision == "BLOCK":
                self.block(task["task_id"], worker_id, "execution_policy_blocked_at_dispatch")
                return {"task_id": task["task_id"], "status": "blocked"}
            if decision != "AUTO_ALLOW":
                self.block(task["task_id"], worker_id, "invalid_execution_policy_decision")
                return {"task_id": task["task_id"], "status": "blocked"}
            handler = handlers.get(task["capability"])
            if handler is None:
                raise TaskBlocked("no_handler_registered_for_capability")
            execution_payload = dict(payload)
            execution_payload["_buddy_execution"] = {
                "task_id": task["task_id"],
                "owner_id": task["owner_id"],
                "idempotency_key": task["idempotency_key"],
                "attempt": task["attempts"],
            }
            heartbeat_stop = threading.Event()
            heartbeat_errors: list[str] = []

            def maintain_lease() -> None:
                interval = max(1.0, self.lease_seconds / 3)
                while not heartbeat_stop.wait(interval):
                    try:
                        self.heartbeat(task["task_id"], worker_id)
                    except Exception as heartbeat_error:
                        heartbeat_errors.append(type(heartbeat_error).__name__)
                        return

            heartbeat_thread = threading.Thread(target=maintain_lease, daemon=True)
            heartbeat_thread.start()
            try:
                result = handler(execution_payload)
            finally:
                heartbeat_stop.set()
                heartbeat_thread.join(timeout=max(1.0, self.lease_seconds / 3 + 0.5))
            if heartbeat_errors:
                raise TaskBlocked("worker_lease_heartbeat_lost")
            if not isinstance(result, Mapping):
                raise TypeError("handler_result_must_be_mapping")
            self.finish(task["task_id"], worker_id, result)
            return {"task_id": task["task_id"], "status": "succeeded", "result": dict(result)}
        except Exception as exc:
            self.fail(task["task_id"], worker_id, type(exc).__name__)
            return {"task_id": task["task_id"], "status": "failed_attempt", "error_code": type(exc).__name__}


class ProactiveDotDaemon:
    """Supervised polling worker for the durable queue.

    Run this inside a service manager (launchd, systemd, or Windows Service
    wrapper) so process restarts and host-level health checks remain external
    to the application. The loop itself is stoppable and bounded between jobs.
    """

    def __init__(
        self,
        queue: DurableTaskQueue,
        handlers: Mapping[str, Callable[[Mapping[str, Any]], Mapping[str, Any]]],
        *,
        policy: Callable[[str, Mapping[str, Any]], str],
        worker_id: str,
        poll_interval_seconds: float = 1.0,
        scheduler: Any | None = None,
    ) -> None:
        if not worker_id.strip():
            raise ValueError("worker_id is required")
        if not 0.05 <= poll_interval_seconds <= 60:
            raise ValueError("poll_interval_seconds must be between 0.05 and 60")
        self.queue = queue
        self.handlers = dict(handlers)
        self.policy = policy
        self.worker_id = worker_id
        self.poll_interval_seconds = poll_interval_seconds
        self.scheduler = scheduler
        if scheduler is not None and not callable(getattr(scheduler, "dispatch_due", None)):
            raise ValueError("scheduler must expose dispatch_due")
        self._stop = threading.Event()

    def stop(self) -> None:
        """Request a graceful stop; an active handler must return before exit."""
        self._stop.set()

    def run_forever(self, *, max_cycles: int | None = None) -> dict[str, int]:
        """Poll until stopped; max_cycles is provided for deterministic tests."""
        if max_cycles is not None and max_cycles < 1:
            raise ValueError("max_cycles must be positive when provided")
        totals = {"cycles": 0, "succeeded": 0, "failed_attempts": 0,
                  "awaiting_approval": 0, "blocked": 0, "idle": 0,
                  "scheduled": 0, "scheduler_errors": 0}
        while not self._stop.is_set():
            if max_cycles is not None and totals["cycles"] >= max_cycles:
                break
            if self.scheduler is not None:
                try:
                    totals["scheduled"] += len(self.scheduler.dispatch_due(policy=self.policy))
                except Exception:
                    totals["scheduler_errors"] += 1
            result = self.queue.run_once(
                self.worker_id, self.handlers, policy=self.policy
            )
            totals["cycles"] += 1
            if result is None:
                totals["idle"] += 1
                self._stop.wait(self.poll_interval_seconds)
            elif result["status"] == "succeeded":
                totals["succeeded"] += 1
            elif result["status"] == "awaiting_approval":
                totals["awaiting_approval"] += 1
            elif result["status"] == "blocked":
                totals["blocked"] += 1
            else:
                totals["failed_attempts"] += 1
        return totals
