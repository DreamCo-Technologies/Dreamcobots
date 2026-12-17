from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from buddy.runtime.proactive_dot_daemon import (
    DurableTaskQueue, ProactiveDotDaemon, TaskEnvelope, TaskBlocked
)
from buddy.runtime.proactive_scheduler import PersistentProactiveScheduler
from buddy.orchestrator.bot_swarm_room import BotSpec, BotSwarmRoom, SwarmBlocked
from buddy.local.model_router import LocalModelEndpoint, LocalModelRouter, LocalModelUnavailable
from buddy.desktop.skydive_engine import BuddyDesktopEngine, DesktopAction, DesktopBlocked


class FakeDesktop:
    def __init__(self):
        self.calls = []
        self.window = {"window_id": "window-1", "width": 800, "height": 600}

    def active_window(self):
        return dict(self.window)

    def capture_active_window(self):
        return b"private-frame-bytes"

    def perform(self, action):
        self.calls.append(dict(action))
        return {"action_id": len(self.calls), "completed": True}

    def verify(self, action, result):
        return result.get("completed") is True and bool(action)


class RuntimeQueueTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.queue = DurableTaskQueue(Path(self.temp.name) / "tasks.sqlite", lease_seconds=5)

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def allow(_capability, _payload):
        return "AUTO_ALLOW"

    def envelope(self, **kwargs):
        values = {"owner_id": "owner-1", "capability": "research.read",
                  "payload": {"query": "public facts"}, "idempotency_key": "same-request"}
        values.update(kwargs)
        return TaskEnvelope(**values)

    def test_in_memory_database_is_rejected_for_durable_queue(self):
        with self.assertRaises(ValueError):
            DurableTaskQueue(":memory:")

    def test_enqueue_is_idempotent_per_owner(self):
        first = self.queue.enqueue(self.envelope(), policy=self.allow)
        second = self.queue.enqueue(self.envelope(), policy=self.allow)
        self.assertEqual(first["task_id"], second["task_id"])

    def test_idempotency_key_cannot_be_reused_for_different_payload(self):
        self.queue.enqueue(self.envelope(), policy=self.allow)
        with self.assertRaises(TaskBlocked):
            self.queue.enqueue(
                self.envelope(payload={"query": "different request"}),
                policy=self.allow,
            )

    def test_reused_request_can_only_become_more_restrictive(self):
        first = self.queue.enqueue(self.envelope(), policy=self.allow)
        second = self.queue.enqueue(
            self.envelope(requires_approval=True), policy=self.allow
        )
        self.assertEqual(first["task_id"], second["task_id"])
        self.assertEqual(second["status"], "awaiting_approval")
        self.assertIsNone(self.queue.claim("worker-before-approval"))

    def test_blocked_policy_never_queues(self):
        with self.assertRaises(TaskBlocked):
            self.queue.enqueue(self.envelope(), policy=lambda *_: "BLOCK")

    def test_approval_gate_prevents_claim_until_owner_approves(self):
        task = self.queue.enqueue(self.envelope(), policy=lambda *_: "REQUIRE_APPROVAL")
        self.assertEqual(task["status"], "awaiting_approval")
        self.assertIsNone(self.queue.claim("worker-1"))
        self.queue.approve(task["task_id"], owner_id="owner-1")
        self.assertEqual(self.queue.claim("worker-1")["status"], "running")

    def test_worker_lease_is_bound_to_worker(self):
        task = self.queue.enqueue(self.envelope(), policy=self.allow)
        claimed = self.queue.claim("worker-1")
        with self.assertRaises(TaskBlocked):
            self.queue.finish(task["task_id"], "worker-2", {"ok": True})
        self.queue.finish(task["task_id"], "worker-1", {"ok": True})
        self.assertEqual(claimed["task_id"], task["task_id"])

    def test_run_once_rechecks_policy_and_persists_result(self):
        self.queue.enqueue(self.envelope(), policy=self.allow)
        result = self.queue.run_once("worker-1", {"research.read": lambda p: {"query": p["query"], "verified": True}},
                                     policy=self.allow)
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(result["result"]["verified"], True)


    def test_policy_upgrade_to_approval_pauses_before_handler_execution(self):
        self.queue.enqueue(self.envelope(), policy=self.allow)
        calls = []
        result = self.queue.run_once(
            "worker-approval", {"research.read": lambda payload: calls.append(payload) or {"ok": True}},
            policy=lambda *_: "REQUIRE_APPROVAL",
        )
        self.assertEqual(result["status"], "awaiting_approval")
        self.assertEqual(calls, [])
        claimed = self.queue.claim("worker-approval")
        self.assertIsNone(claimed)

    def test_policy_block_at_dispatch_is_terminal_and_never_runs_handler(self):
        self.queue.enqueue(self.envelope(), policy=self.allow)
        calls = []
        result = self.queue.run_once(
            "worker-block", {"research.read": lambda payload: calls.append(payload) or {"ok": True}},
            policy=lambda *_: "BLOCK",
        )
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(calls, [])
        self.assertIsNone(self.queue.claim("another-worker"))

    def test_handler_receives_idempotency_metadata(self):
        self.queue.enqueue(self.envelope(), policy=self.allow)
        result = self.queue.run_once(
            "worker-meta",
            {"research.read": lambda payload: {"idempotency_key": payload["_buddy_execution"]["idempotency_key"]}},
            policy=self.allow,
        )
        self.assertEqual(result["result"]["idempotency_key"], "same-request")


    def test_daemon_dispatches_due_schedules_before_claiming_work(self):
        scheduler = PersistentProactiveScheduler(Path(self.temp.name) / "schedules.sqlite3", self.queue)
        scheduler.schedule_once(owner_id="owner-1", capability="research.read",
                                payload={"query": "scheduled"}, run_at=1000)
        daemon = ProactiveDotDaemon(
            self.queue,
            {"research.read": lambda payload: {"query": payload["query"]}},
            policy=self.allow,
            worker_id="scheduled-daemon",
            poll_interval_seconds=0.05,
            scheduler=scheduler,
        )
        totals = daemon.run_forever(max_cycles=1)
        self.assertEqual(totals["scheduled"], 1)
        self.assertEqual(totals["succeeded"], 1)
        self.assertEqual(totals["scheduler_errors"], 0)


    def test_long_running_handler_renews_worker_lease(self):
        self.queue.enqueue(self.envelope(), policy=self.allow)
        result = self.queue.run_once(
            "slow-worker",
            {"research.read": lambda _payload: (time.sleep(5.3) or {"ok": True})},
            policy=self.allow,
        )
        self.assertEqual(result["status"], "succeeded")
        self.assertIsNone(self.queue.claim("second-worker"))

    def test_wrong_owner_cannot_cancel_or_approve(self):
        task = self.queue.enqueue(self.envelope(), policy=lambda *_: "REQUIRE_APPROVAL")
        with self.assertRaises(TaskBlocked):
            self.queue.approve(task["task_id"], owner_id="other-owner")
        with self.assertRaises(TaskBlocked):
            self.queue.cancel(task["task_id"], owner_id="other-owner")


    def test_daemon_drains_queued_task_and_reports_work(self):
        self.queue.enqueue(self.envelope(), policy=self.allow)
        daemon = ProactiveDotDaemon(
            self.queue,
            {"research.read": lambda payload: {"answer": payload["query"]}},
            policy=self.allow,
            worker_id="daemon-test",
            poll_interval_seconds=0.05,
        )
        totals = daemon.run_forever(max_cycles=1)
        self.assertEqual(totals, {
            "cycles": 1, "succeeded": 1, "failed_attempts": 0,
            "awaiting_approval": 0, "blocked": 0, "idle": 0,
            "scheduled": 0, "scheduler_errors": 0
        })
        self.assertIsNone(self.queue.claim("another-worker"))


    def test_running_task_cannot_be_cancelled_out_from_under_handler(self):
        task = self.queue.enqueue(self.envelope(), policy=self.allow)
        self.queue.claim("worker-1")
        with self.assertRaises(TaskBlocked):
            self.queue.cancel(task["task_id"], owner_id="owner-1")
        self.queue.finish(task["task_id"], "worker-1", {"completed": True})
        self.assertIsNone(self.queue.claim("worker-2"))


class SwarmTests(unittest.TestCase):
    def setUp(self):
        bots = {
            "chief-of-staff": BotSpec("chief-of-staff", frozenset({"delegate"})),
            "code-fixer": BotSpec("code-fixer", frozenset({"code.review", "code.fix"})),
            "qa": BotSpec("qa", frozenset({"test.run"})),
        }
        self.room = BotSwarmRoom(bots, artifact_verifier=lambda ref, artifact: ref.startswith("sha256:") and artifact.get("passed") is True)
        self.owner = "owner-1"
        self.created = self.room.create_room(self.owner, "Fix and verify a regression")

    def test_verified_artifact_handoff(self):
        handoff = self.room.delegate(self.created["room_id"], owner_id=self.owner,
                                     from_bot="chief-of-staff", to_bot="code-fixer",
                                     capability="code.fix", task={"issue": 42})
        self.room.claim_handoff(self.created["room_id"], handoff["handoff_id"],
                                owner_id=self.owner, bot_id="code-fixer")
        result = self.room.complete_handoff(self.created["room_id"], handoff["handoff_id"],
                                            owner_id=self.owner, bot_id="code-fixer",
                                            artifact={"passed": True},
                                            evidence_ref="sha256:" + "a" * 64)
        self.assertEqual(result["status"], "verified")
        self.assertEqual(len(result["artifact"]["sha256"]), 64)

    def test_invalid_artifact_cannot_complete_handoff(self):
        handoff = self.room.delegate(self.created["room_id"], owner_id=self.owner,
                                     from_bot="chief-of-staff", to_bot="qa",
                                     capability="test.run", task={"suite": "unit"})
        self.room.claim_handoff(self.created["room_id"], handoff["handoff_id"],
                                owner_id=self.owner, bot_id="qa")
        with self.assertRaises(SwarmBlocked):
            self.room.complete_handoff(self.created["room_id"], handoff["handoff_id"],
                                       owner_id=self.owner, bot_id="qa",
                                       artifact={"passed": False}, evidence_ref="untrusted")
        self.assertEqual(self.room.inspect(self.created["room_id"], owner_id=self.owner)["handoffs"][0]["status"], "rejected")


    def test_per_bot_concurrency_limit_and_failure_release(self):
        room_id = self.created["room_id"]
        first = self.room.delegate(room_id, owner_id=self.owner, from_bot="chief-of-staff",
                                   to_bot="qa", capability="test.run", task={"suite": "one"})
        second = self.room.delegate(room_id, owner_id=self.owner, from_bot="chief-of-staff",
                                    to_bot="qa", capability="test.run", task={"suite": "two"})
        self.room.claim_handoff(room_id, first["handoff_id"], owner_id=self.owner, bot_id="qa")
        with self.assertRaises(SwarmBlocked):
            self.room.claim_handoff(room_id, second["handoff_id"], owner_id=self.owner, bot_id="qa")
        self.room.fail_handoff(room_id, first["handoff_id"], owner_id=self.owner,
                               bot_id="qa", error_code="test_failed")
        claimed = self.room.claim_handoff(room_id, second["handoff_id"], owner_id=self.owner, bot_id="qa")
        self.assertEqual(claimed["status"], "claimed")

    def test_cannot_delegate_unknown_capability_or_cross_tenant(self):
        with self.assertRaises(SwarmBlocked):
            self.room.delegate(self.created["room_id"], owner_id=self.owner,
                               from_bot="chief-of-staff", to_bot="qa",
                               capability="payments.send", task={})
        with self.assertRaises(SwarmBlocked):
            self.room.inspect(self.created["room_id"], owner_id="attacker")


class LocalRouterTests(unittest.TestCase):
    def test_non_loopback_endpoint_is_rejected(self):
        with self.assertRaises(ValueError):
            LocalModelEndpoint("ollama", "http://example.com:11434", "model").validate()

    def test_hostname_endpoint_is_rejected_to_prevent_dns_rebinding(self):
        with self.assertRaises(ValueError):
            LocalModelEndpoint("ollama", "http://localhost:11434", "model").validate()

    def test_loopback_redirect_is_not_followed(self):
        redirected = {"calls": 0}

        class TargetHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                redirected["calls"] += 1
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"message":{"content":"must not be reached"}}')

            def log_message(self, *_):
                pass

        target = ThreadingHTTPServer(("127.0.0.1", 0), TargetHandler)
        target_thread = threading.Thread(target=target.serve_forever, daemon=True)
        target_thread.start()

        class RedirectHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{target.server_port}/capture")
                self.end_headers()

            def log_message(self, *_):
                pass

        redirector = ThreadingHTTPServer(("127.0.0.1", 0), RedirectHandler)
        redirect_thread = threading.Thread(target=redirector.serve_forever, daemon=True)
        redirect_thread.start()
        try:
            endpoint = LocalModelEndpoint(
                "ollama", f"http://127.0.0.1:{redirector.server_port}", "qwen-test"
            )
            with self.assertRaises(LocalModelUnavailable):
                LocalModelRouter([endpoint]).generate([{"role": "user", "content": "private prompt"}])
            self.assertEqual(redirected["calls"], 0)
        finally:
            redirector.shutdown()
            redirector.server_close()
            redirect_thread.join(timeout=2)
            target.shutdown()
            target.server_close()
            target_thread.join(timeout=2)

    def test_ollama_response_is_parsed_from_local_server(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers["Content-Length"])
                body = json.loads(self.rfile.read(length))
                self.server.seen = body
                payload = json.dumps({"message": {"content": "local answer"}}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *_):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            endpoint = LocalModelEndpoint("ollama", f"http://127.0.0.1:{server.server_port}", "qwen-test")
            result = LocalModelRouter([endpoint]).generate([{"role": "user", "content": "hello"}])
            self.assertEqual(result["content"], "local answer")
            self.assertEqual(result["cost_usd"], 0.0)
            self.assertEqual(server.seen["model"], "qwen-test")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_empty_endpoint_list_fails_without_cloud_fallback(self):
        with self.assertRaises(LocalModelUnavailable):
            LocalModelRouter([]).generate([{"role": "user", "content": "private"}])


class FakeGovernedEngine:
    def __init__(self, status="VERIFIED"):
        self.status = status
        self.calls = []

    def run(self, objective, inputs, *, approval_record=None):
        self.calls.append((objective, dict(inputs), approval_record))
        return {"status": self.status, "receipt_sha256": "a" * 64, "receipt_signature": "signed-test-receipt"}


class DesktopEngineTests(unittest.TestCase):
    def setUp(self):
        self.backend = FakeDesktop()
        self.governed = FakeGovernedEngine()
        self.engine = BuddyDesktopEngine(self.backend, policy=lambda *_: "AUTO_ALLOW",
                                         governed_engine=self.governed)

    def test_single_window_capture_is_scoped_and_not_persisted(self):
        observed = self.engine.observe()
        self.assertEqual(observed["privacy_scope"], "active_window_only")
        self.assertEqual(observed["frame"], b"private-frame-bytes")
        self.assertNotIn("frame", observed.get("metadata", {}))

    def test_dry_run_never_executes(self):
        self.engine.observe()
        result = self.engine.execute(DesktopAction("click", x=10, y=10), dry_run=True)
        self.assertFalse(result["executed"])
        self.assertEqual(self.backend.calls, [])

    def test_verified_click_requires_fresh_active_window(self):
        self.engine.observe()
        result = self.engine.execute(DesktopAction("click", x=10, y=10), dry_run=False)
        self.assertEqual(result["status"], "verified")
        self.assertEqual(len(self.backend.calls), 0)
        self.assertEqual(len(self.governed.calls), 1)
        self.assertEqual(self.governed.calls[0][0], "desktop:click")


    def test_desktop_learning_trace_requires_opt_in_and_independent_evidence(self):
        import tempfile
        from pathlib import Path
        from buddy.learning.engineering_action_trace import build_training_examples, list_traces

        with tempfile.TemporaryDirectory() as temp:
            database = str(Path(temp) / "traces.sqlite3")
            engine = BuddyDesktopEngine(
                self.backend, policy=lambda *_: "AUTO_ALLOW",
                governed_engine=self.governed, learning_database=database,
                learning_evidence_verifier=lambda context, receipt:
                    context.get("permission_approved") is True
                    and context.get("source_rights_verified") is True
                    and context.get("privacy_reviewed") is True
                    and receipt.get("status") == "VERIFIED",
            )
            engine.observe()
            context = {
                "event_id": "desktop-trace-0001",
                "repository": "DreamCo-Technologies/Dreamcobots",
                "branch": "feat/buddy-unified-autonomy-runtime-20261216",
                "commit_sha": "a" * 40,
                "evidence_refs": ["https://github.com/DreamCo-Technologies/Dreamcobots/pull/19664"],
                "curriculum_refs": ["desktop-computer-use"],
                "split": "train",
                "permission_approved": True,
                "source_rights_verified": True,
                "privacy_reviewed": True,
                "independent_holdout_id": "desktop-holdout-001",
                "reviewer_label": "correct",
            }
            no_opt_in = engine.execute(DesktopAction("click", x=10, y=10), dry_run=False)
            self.assertEqual(no_opt_in["learning_trace_status"], "not_requested")
            self.assertEqual(list_traces(database), [])
            recorded = engine.execute(DesktopAction("click", x=10, y=10), dry_run=False,
                                      learning_opt_in=True, learning_context=context)
            self.assertEqual(recorded["learning_trace_status"], "recorded")
            traces = list_traces(database)
            self.assertEqual(len(traces), 1)
            self.assertEqual(traces[0]["status"], "VERIFIED")
            self.assertNotIn("frame", str(traces[0]["input_summary"]))
            self.assertFalse(traces[0]["input_summary"]["typed_text_persisted"])
            self.assertIn("sha256:" + "a" * 64, traces[0]["evidence_refs"])
            examples = build_training_examples(database, "DreamCo-Technologies/Dreamcobots")
            self.assertEqual(len(examples), 1)
            self.assertEqual(examples[0]["task"]["action_type"], "verified_desktop_action")


    def test_screen_frames_are_blocked_from_unverified_remote_planner(self):
        planner = lambda _frame, _instruction: DesktopAction("click", x=5, y=5)
        remote = BuddyDesktopEngine(self.backend, policy=lambda *_: "AUTO_ALLOW",
                                    governed_engine=self.governed, deep_planner=planner)
        with self.assertRaises(DesktopBlocked):
            remote.plan("click the continue button")
        unverified = BuddyDesktopEngine(
            self.backend, policy=lambda *_: "AUTO_ALLOW",
            governed_engine=self.governed, deep_planner=planner,
            local_planner_verifier=lambda _candidate: False,
        )
        with self.assertRaises(DesktopBlocked):
            unverified.plan("click the continue button")
        local = BuddyDesktopEngine(
            self.backend, policy=lambda *_: "AUTO_ALLOW",
            governed_engine=self.governed, deep_planner=planner,
            local_planner_verifier=lambda candidate: candidate is planner,
        )
        action, brain = local.plan("click the continue button")
        self.assertEqual(action.kind, "click")
        self.assertEqual(brain, "deep_vision")


    def test_desktop_require_approval_needs_signed_record(self):
        engine = BuddyDesktopEngine(self.backend, policy=lambda *_: "REQUIRE_APPROVAL",
                                    governed_engine=self.governed)
        engine.observe()
        with self.assertRaises(DesktopBlocked):
            engine.execute(DesktopAction("click", x=10, y=10), dry_run=False)
        result = engine.execute(DesktopAction("click", x=10, y=10), dry_run=False,
                                approval_record={"signed": "approval"})
        self.assertEqual(result["status"], "verified")

    def test_live_action_requires_canonical_governed_engine(self):
        engine = BuddyDesktopEngine(self.backend, policy=lambda *_: "AUTO_ALLOW")
        engine.observe()
        with self.assertRaises(DesktopBlocked):
            engine.execute(DesktopAction("click", x=10, y=10), dry_run=False)

    def test_unverified_governed_execution_is_rejected(self):
        engine = BuddyDesktopEngine(self.backend, policy=lambda *_: "AUTO_ALLOW",
                                    governed_engine=FakeGovernedEngine(status="FAILED"))
        engine.observe()
        with self.assertRaises(DesktopBlocked):
            engine.execute(DesktopAction("click", x=10, y=10), dry_run=False)

    def test_out_of_bounds_click_is_blocked(self):
        self.engine.observe()
        with self.assertRaises(DesktopBlocked):
            self.engine.execute(DesktopAction("click", x=900, y=10))

    def test_interrupt_blocks_action(self):
        self.engine.observe()
        self.engine.interrupt()
        with self.assertRaises(DesktopBlocked):
            self.engine.execute(DesktopAction("click", x=10, y=10))

    def test_missing_native_backend_fails_closed(self):
        engine = BuddyDesktopEngine(None, policy=lambda *_: "AUTO_ALLOW")
        with self.assertRaises(DesktopBlocked):
            engine.observe()


if __name__ == "__main__":
    unittest.main()
