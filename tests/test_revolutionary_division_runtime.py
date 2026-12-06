import tempfile
import unittest
from pathlib import Path

from buddy.runtime.revolutionary_division import MissionRequest, RevolutionaryDivisionBase, verify_receipt_hash
from buddy.telemetry.evidence_ledger import BuddyEvidenceLedger
from buddy.integration.cross_repo_dispatcher import CrossRepoMCPDispatcher


class DemoDivision(RevolutionaryDivisionBase):
    division_number = 18
    division_id = "18_dream_robotics"
    division_name = "Dream Robotics"
    capabilities = ("robotics_planning",)

    def synthesize_deliverable(self, req, plan):
        return {"artifacts": [{"kind": "plan", "objective": req.objective}],
                "verification_checks": {"schema_valid": True, "sandbox_passed": True}}


class RuntimeTests(unittest.TestCase):
    def test_receipt_hash_and_quality(self):
        receipt = DemoDivision().run_mission(MissionRequest("task-1", "Plan a safe robot task", granted_permissions=("read:workspace", "execute:sandbox")))
        self.assertEqual(receipt.status, "VERIFIED")
        self.assertEqual(receipt.verification_scope, "STRUCTURAL_ONLY")
        self.assertGreaterEqual(receipt.quality_score, 0.85)
        self.assertTrue(verify_receipt_hash(receipt))
        self.assertEqual(len(receipt.receipt_sha256), 64)

    def test_permission_gate_fails_closed(self):
        with self.assertRaises(PermissionError):
            DemoDivision().run_mission(MissionRequest("task-2", "blocked", granted_permissions=()))

    def test_quality_failure_is_degraded_not_verified(self):
        class WeakDivision(DemoDivision):
            def synthesize_deliverable(self, req, plan):
                return {"artifacts": [], "verification_checks": {"schema_valid": False}}
        receipt = WeakDivision().run_mission(MissionRequest("task-3", "weak output", granted_permissions=("read:workspace", "execute:sandbox")))
        self.assertEqual(receipt.status, "DEGRADED")
        self.assertFalse(verify_receipt_hash({**receipt.__dict__, "quality_score": 0.99}))

    def test_ledger_is_append_only_and_returns_weak_trajectories(self):
        receipt = DemoDivision().run_mission(MissionRequest("task-4", "ledger test", granted_permissions=("read:workspace", "execute:sandbox")))
        with tempfile.TemporaryDirectory() as tmp:
            ledger = BuddyEvidenceLedger(Path(tmp) / "evidence.db")
            ledger.record_receipt(receipt)
            weak = ledger.fetch_weak_trajectories()
            self.assertEqual(len(weak), 1)
            self.assertEqual(weak[0]["verification_scope"], "STRUCTURAL_ONLY")
            import sqlite3
            with sqlite3.connect(Path(tmp) / "evidence.db") as conn:
                scope = conn.execute("SELECT verification_scope FROM execution_receipts").fetchone()[0]
            self.assertEqual(scope, "STRUCTURAL_ONLY")
            with self.assertRaises(Exception):
                ledger.record_receipt(receipt)


    def test_legacy_ledger_schema_migrates_with_structural_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "legacy.db"
            import sqlite3
            with sqlite3.connect(db) as conn:
                conn.execute("""CREATE TABLE execution_receipts (
                    receipt_sha256 TEXT PRIMARY KEY, task_id TEXT NOT NULL,
                    division_number INTEGER NOT NULL, division_id TEXT NOT NULL,
                    division_name TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('VERIFIED','DEGRADED','BLOCKED','FAILED')),
                    quality_score REAL NOT NULL, latency_ms REAL NOT NULL, target_repo TEXT,
                    dispatch_status TEXT NOT NULL DEFAULT 'NOT_REQUESTED',
                    request_json TEXT NOT NULL DEFAULT '{}', deliverable_json TEXT NOT NULL,
                    critique_json TEXT NOT NULL, timestamp_utc TEXT NOT NULL
                )""")
            BuddyEvidenceLedger(db)
            with sqlite3.connect(db) as conn:
                columns = {row[1] for row in conn.execute("PRAGMA table_info(execution_receipts)")}
            self.assertIn("verification_scope", columns)

    def test_transient_failure_retries_then_succeeds(self):
        class FlakyDivision(DemoDivision):
            def __init__(self):
                super().__init__()
                self.calls = 0
            def synthesize_deliverable(self, req, plan):
                self.calls += 1
                if self.calls == 1:
                    raise ConnectionError("temporary transport failure")
                return super().synthesize_deliverable(req, plan)
        engine = FlakyDivision()
        receipt = engine.run_mission(MissionRequest("task-retry", "retry safely", granted_permissions=("read:workspace", "execute:sandbox"), max_retries=1))
        self.assertEqual(engine.calls, 2)
        self.assertEqual(receipt.status, "VERIFIED")

    def test_repeated_transient_failures_open_circuit(self):
        class BrokenDivision(DemoDivision):
            def synthesize_deliverable(self, req, plan):
                raise TimeoutError("temporary timeout")
        engine = BrokenDivision(circuit_breaker_threshold=2)
        req = MissionRequest("task-breaker", "trip the breaker", granted_permissions=("read:workspace", "execute:sandbox"), max_retries=0)
        with self.assertRaises(TimeoutError):
            engine.run_mission(req)
        with self.assertRaises(RuntimeError):
            engine.run_mission(req)
        self.assertTrue(engine.circuit_open)
        with self.assertRaisesRegex(RuntimeError, "circuit breaker is OPEN"):
            engine.run_mission(req)

    def test_dispatch_is_dry_run_without_explicit_authorization(self):
        dispatcher = CrossRepoMCPDispatcher(github_token="not-used", allow_remote=False)
        result = dispatcher.dispatch_workflow("robotics.python.kinematics_simulation", "task-5", "test mission")
        self.assertFalse(result["dispatched"])
        self.assertEqual(result["mode"], "dry_run_not_authorized")
        self.assertEqual(result["target_repo"], "DreamCo-Technologies/dreamco-robotics")

    def test_dispatch_rejects_unknown_division_and_bad_task_id(self):
        dispatcher = CrossRepoMCPDispatcher()
        with self.assertRaises(ValueError):
            dispatcher.build_mission_payload("unknown.capability", "task", "objective")
        with self.assertRaises(ValueError):
            dispatcher.build_mission_payload("robotics.python.kinematics_simulation", "bad task id", "objective")


if __name__ == "__main__":
    unittest.main()
