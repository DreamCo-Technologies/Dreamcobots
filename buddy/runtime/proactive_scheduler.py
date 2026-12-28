"""Persistent scheduled and event-triggered task dispatch for Buddy.

This scheduler stores schedule definitions in SQLite and dispatches due work
into DurableTaskQueue. It is a local scheduler component, not a 24/7 hosting
claim; the service manager must keep its worker process alive.
"""
from __future__ import annotations

import json
import math
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path
from typing import Any, Callable, Mapping

from buddy.runtime.proactive_dot_daemon import DurableTaskQueue, TaskEnvelope, TaskBlocked


class SchedulerError(ValueError):
    pass


class PersistentProactiveScheduler:
    def __init__(self, database: str | Path, queue: DurableTaskQueue) -> None:
        self.database = str(database)
        self.queue = queue
        Path(self.database).parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS buddy_schedules (
                    schedule_id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    capability TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    priority INTEGER NOT NULL,
                    requires_approval INTEGER NOT NULL CHECK(requires_approval IN (0,1)),
                    next_run_at REAL NOT NULL,
                    interval_seconds INTEGER,
                    max_runs INTEGER,
                    runs INTEGER NOT NULL DEFAULT 0,
                    enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
                    created_at REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_buddy_schedules_due
                  ON buddy_schedules(enabled,next_run_at);
            """)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.database, timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA busy_timeout=15000")
        return db

    def schedule_once(self, *, owner_id: str, capability: str, payload: Mapping[str, Any],
                      run_at: float, priority: int = 50, requires_approval: bool = False) -> str:
        return self._create(owner_id, capability, payload, run_at, None, 1, priority, requires_approval)

    def schedule_interval(self, *, owner_id: str, capability: str, payload: Mapping[str, Any],
                          first_run_at: float, interval_seconds: int,
                          max_runs: int | None = None, priority: int = 50,
                          requires_approval: bool = False) -> str:
        if type(interval_seconds) is not int or not 60 <= interval_seconds <= 31_536_000:
            raise SchedulerError("interval_seconds must be an integer between 60 and 31536000")
        if max_runs is not None and (type(max_runs) is not int or not 1 <= max_runs <= 100_000):
            raise SchedulerError("max_runs must be between 1 and 100000")
        return self._create(owner_id, capability, payload, first_run_at, interval_seconds,
                            max_runs, priority, requires_approval)

    def _create(self, owner_id: str, capability: str, payload: Mapping[str, Any],
                run_at: float, interval: int | None, max_runs: int | None,
                priority: int, requires_approval: bool) -> str:
        if not isinstance(owner_id, str) or not owner_id.strip() or not isinstance(capability, str) or not capability.strip():
            raise SchedulerError("owner_id and capability are required")
        if not isinstance(payload, Mapping):
            raise SchedulerError("payload must be a mapping")
        serialized = json.dumps(dict(payload), sort_keys=True, allow_nan=False)
        scheduled = float(run_at)
        if not math.isfinite(scheduled) or scheduled <= 0:
            raise SchedulerError("run_at must be a finite positive Unix timestamp")
        if type(priority) is not int or not -100 <= priority <= 100:
            raise SchedulerError("priority must be an integer between -100 and 100")
        if type(requires_approval) is not bool:
            raise SchedulerError("requires_approval must be a boolean")
        if type(priority) is not int or not -100 <= priority <= 100:
            raise SchedulerError("priority must be an integer between -100 and 100")
        schedule_id, now = str(uuid.uuid4()), time.time()
        with closing(self._connect()) as db:
            db.execute("""
                INSERT INTO buddy_schedules(schedule_id,owner_id,capability,payload_json,priority,
                  requires_approval,next_run_at,interval_seconds,max_runs,runs,enabled,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,0,1,?)
            """, (schedule_id, owner_id, capability, serialized, priority,
                  int(requires_approval), scheduled, interval, max_runs, now))
        return schedule_id

    def disable(self, schedule_id: str, *, owner_id: str) -> None:
        with closing(self._connect()) as db:
            cur = db.execute("UPDATE buddy_schedules SET enabled=0 WHERE schedule_id=? AND owner_id=?",
                             (schedule_id, owner_id))
            if cur.rowcount != 1:
                raise SchedulerError("schedule_not_found_or_wrong_owner")

    def enqueue_event(self, *, owner_id: str, event_type: str, event_id: str,
                      capability: str, payload: Mapping[str, Any],
                      policy: Callable[[str, Mapping[str, Any]], str],
                      requires_approval: bool = False, priority: int = 50) -> dict[str, Any]:
        if (not isinstance(event_type, str) or not event_type.strip() or len(event_type) > 100
                or not isinstance(event_id, str) or not event_id.strip() or len(event_id) > 200):
            raise SchedulerError("event_type and event_id are required and must be bounded strings")
        envelope = TaskEnvelope(
            owner_id=owner_id, capability=capability, payload=payload,
            idempotency_key=f"event:{event_type}:{event_id}",
            priority=priority, requires_approval=requires_approval,
        )
        return self.queue.enqueue(envelope, policy=policy)

    def dispatch_due(self, *, policy: Callable[[str, Mapping[str, Any]], str],
                     now: float | None = None, limit: int = 100) -> list[dict[str, Any]]:
        timestamp = time.time() if now is None else float(now)
        if not math.isfinite(timestamp):
            raise SchedulerError("now must be a finite timestamp")
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise SchedulerError("limit must be between 1 and 1000")
        with closing(self._connect()) as db:
            rows = db.execute("""
                SELECT * FROM buddy_schedules WHERE enabled=1 AND next_run_at<=?
                ORDER BY next_run_at ASC LIMIT ?
            """, (timestamp, limit)).fetchall()
        dispatched = []
        for row in rows:
            scheduled_at = float(row["next_run_at"])
            envelope = TaskEnvelope(
                owner_id=row["owner_id"],
                capability=row["capability"],
                payload=json.loads(row["payload_json"]),
                idempotency_key=f"schedule:{row['schedule_id']}:{int(scheduled_at * 1000)}",
                priority=row["priority"],
                requires_approval=bool(row["requires_approval"]),
            )
            try:
                task = self.queue.enqueue(envelope, policy=policy)
            except TaskBlocked:
                with closing(self._connect()) as db:
                    db.execute("UPDATE buddy_schedules SET enabled=0 WHERE schedule_id=? AND next_run_at=?",
                               (row["schedule_id"], scheduled_at))
                dispatched.append({"schedule_id": row["schedule_id"], "status": "blocked",
                                   "scheduled_at": scheduled_at})
                continue
            runs = int(row["runs"]) + 1
            interval = row["interval_seconds"]
            max_runs = row["max_runs"]
            enabled = int(interval is not None and (max_runs is None or runs < int(max_runs)))
            next_run = scheduled_at + int(interval) if enabled else scheduled_at
            with closing(self._connect()) as db:
                db.execute("""
                    UPDATE buddy_schedules SET runs=?,next_run_at=?,enabled=?
                    WHERE schedule_id=? AND next_run_at=? AND runs=?
                """, (runs, next_run, enabled, row["schedule_id"], scheduled_at, row["runs"]))
            dispatched.append({"schedule_id": row["schedule_id"], "task_id": task["task_id"],
                               "scheduled_at": scheduled_at, "runs": runs})
        return dispatched
