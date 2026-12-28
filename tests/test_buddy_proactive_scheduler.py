from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from buddy.runtime.proactive_dot_daemon import DurableTaskQueue
from buddy.runtime.proactive_scheduler import PersistentProactiveScheduler


class PersistentSchedulerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.queue = DurableTaskQueue(root / "queue.sqlite3")
        self.scheduler = PersistentProactiveScheduler(root / "scheduler.sqlite3", self.queue)

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def allow(_capability, _payload):
        return "AUTO_ALLOW"

    def test_one_shot_schedule_survives_scheduler_recreation(self):
        schedule_id = self.scheduler.schedule_once(
            owner_id="owner-1", capability="research.read", payload={"topic": "public"},
            run_at=1000, priority=80,
        )
        reopened = PersistentProactiveScheduler(Path(self.temp.name) / "scheduler.sqlite3", self.queue)
        dispatched = reopened.dispatch_due(policy=self.allow, now=1001)
        self.assertEqual(len(dispatched), 1)
        self.assertEqual(dispatched[0]["schedule_id"], schedule_id)
        self.assertEqual(self.queue.claim("worker")["status"], "running")
        self.assertEqual(reopened.dispatch_due(policy=self.allow, now=2000), [])

    def test_interval_schedule_stops_at_max_runs(self):
        schedule_id = self.scheduler.schedule_interval(
            owner_id="owner-1", capability="research.read", payload={"topic": "daily"},
            first_run_at=1000, interval_seconds=60, max_runs=2,
        )
        first = self.scheduler.dispatch_due(policy=self.allow, now=1000)
        second = self.scheduler.dispatch_due(policy=self.allow, now=1060)
        third = self.scheduler.dispatch_due(policy=self.allow, now=1120)
        self.assertEqual([x["schedule_id"] for x in first + second], [schedule_id, schedule_id])
        self.assertEqual(third, [])

    def test_event_trigger_is_idempotent(self):
        first = self.scheduler.enqueue_event(
            owner_id="owner-1", event_type="github.workflow.failed", event_id="run-123",
            capability="repo.triage", payload={"run_id": 123}, policy=self.allow,
        )
        second = self.scheduler.enqueue_event(
            owner_id="owner-1", event_type="github.workflow.failed", event_id="run-123",
            capability="repo.triage", payload={"run_id": 123}, policy=self.allow,
        )
        self.assertEqual(first["task_id"], second["task_id"])


    def test_policy_block_disables_due_schedule_without_creating_task(self):
        schedule_id = self.scheduler.schedule_once(
            owner_id="owner-1", capability="research.read", payload={"topic": "blocked"},
            run_at=1000,
        )
        result = self.scheduler.dispatch_due(policy=lambda *_: "BLOCK", now=1001)
        self.assertEqual(result[0]["schedule_id"], schedule_id)
        self.assertEqual(result[0]["status"], "blocked")
        self.assertIsNone(self.queue.claim("worker"))
        self.assertEqual(self.scheduler.dispatch_due(policy=self.allow, now=2000), [])

    def test_owner_can_disable_only_their_schedule(self):
        schedule_id = self.scheduler.schedule_once(
            owner_id="owner-1", capability="research.read", payload={"topic": "x"}, run_at=1000,
        )
        with self.assertRaises(ValueError):
            self.scheduler.disable(schedule_id, owner_id="other")
        self.scheduler.disable(schedule_id, owner_id="owner-1")
        self.assertEqual(self.scheduler.dispatch_due(policy=self.allow, now=1001), [])


if __name__ == "__main__":
    unittest.main()
