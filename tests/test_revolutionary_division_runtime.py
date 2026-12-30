import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from buddy.integration.cross_repo_dispatcher import (
    CrossRepoMCPDispatcher,
    registry_dispatch_authorizer,
)
from buddy.runtime.revolutionary_division import (
    MissionRequest,
    RevolutionaryDivisionBase,
    verify_receipt_hash,
)
from buddy.telemetry.evidence_ledger import BuddyEvidenceLedger


class DemoDivision(RevolutionaryDivisionBase):
    division_number = 18
    division_id = "18_dream_robotics"
    division_name = "Dream Robotics"
    capabilities = ("robotics_planning",)

    def synthesize_deliverable(self, req, plan):
        return {
            "artifacts": [{"kind": "plan", "objective": req.objective}],
            "verification_checks": {"schema_valid": True, "sandbox_passed": True},
        }


class RuntimeTests(unittest.TestCase):
    def test_receipt_hash_and_quality(self):
        receipt = DemoDivision().run_mission(
            MissionRequest(
                "task-1",
                "Plan a safe robot task",
                granted_permissions=("read:workspace", "execute:sandbox"),
            )
        )
        self.assertEqual(receipt.status, "VERIFIED")
        self.assertEqual(receipt.verification_scope, "STRUCTURAL_ONLY")
        self.assertGreaterEqual(receipt.quality_score, 0.85)
        self.assertTrue(verify_receipt_hash(receipt))
        self.assertEqual(len(receipt.receipt_sha256), 64)

    def test_permission_gate_fails_closed(self):
        with self.assertRaises(PermissionError):
            DemoDivision().run_mission(
                MissionRequest("task-2", "blocked", granted_permissions=())
            )

    def test_quality_failure_is_degraded_not_verified(self):
        class WeakDivision(DemoDivision):
            def synthesize_deliverable(self, req, plan):
                return {"artifacts": [], "verification_checks": {"schema_valid": False}}

        receipt = WeakDivision().run_mission(
            MissionRequest(
                "task-3",
                "weak output",
                granted_permissions=("read:workspace", "execute:sandbox"),
            )
        )
        self.assertEqual(receipt.status, "DEGRADED")
        self.assertFalse(
            verify_receipt_hash({**receipt.__dict__, "quality_score": 0.99})
        )

    def test_ledger_is_append_only_and_returns_weak_trajectories(self):
        receipt = DemoDivision().run_mission(
            MissionRequest(
                "task-4",
                "ledger test",
                granted_permissions=("read:workspace", "execute:sandbox"),
            )
        )
        with tempfile.TemporaryDirectory() as tmp:
            ledger = BuddyEvidenceLedger(Path(tmp) / "evidence.db")
            ledger.record_receipt(receipt)
            weak = ledger.fetch_weak_trajectories()
            self.assertEqual(len(weak), 1)
            self.assertEqual(weak[0]["verification_scope"], "STRUCTURAL_ONLY")
            import sqlite3

            with sqlite3.connect(Path(tmp) / "evidence.db") as conn:
                scope = conn.execute(
                    "SELECT verification_scope FROM execution_receipts"
                ).fetchone()[0]
            self.assertEqual(scope, "STRUCTURAL_ONLY")
            with self.assertRaises(sqlite3.IntegrityError):
                ledger.record_receipt(receipt)

    def test_legacy_ledger_schema_migrates_with_structural_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "legacy.db"
            import sqlite3

            with sqlite3.connect(db) as conn:
                conn.execute(
                    """CREATE TABLE execution_receipts (
                    receipt_sha256 TEXT PRIMARY KEY, task_id TEXT NOT NULL,
                    division_number INTEGER NOT NULL, division_id TEXT NOT NULL,
                    division_name TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('VERIFIED','DEGRADED','BLOCKED','FAILED')),
                    quality_score REAL NOT NULL, latency_ms REAL NOT NULL, target_repo TEXT,
                    dispatch_status TEXT NOT NULL DEFAULT 'NOT_REQUESTED',
                    request_json TEXT NOT NULL DEFAULT '{}', deliverable_json TEXT NOT NULL,
                    critique_json TEXT NOT NULL, timestamp_utc TEXT NOT NULL
                )"""
                )
            BuddyEvidenceLedger(db)
            with sqlite3.connect(db) as conn:
                columns = {
                    row[1]
                    for row in conn.execute("PRAGMA table_info(execution_receipts)")
                }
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
        receipt = engine.run_mission(
            MissionRequest(
                "task-retry",
                "retry safely",
                granted_permissions=("read:workspace", "execute:sandbox"),
                max_retries=1,
            )
        )
        self.assertEqual(engine.calls, 2)
        self.assertEqual(receipt.status, "VERIFIED")

    def test_repeated_transient_failures_open_circuit(self):
        class BrokenDivision(DemoDivision):
            def synthesize_deliverable(self, req, plan):
                raise TimeoutError("temporary timeout")

        engine = BrokenDivision(circuit_breaker_threshold=2)
        req = MissionRequest(
            "task-breaker",
            "trip the breaker",
            granted_permissions=("read:workspace", "execute:sandbox"),
            max_retries=0,
        )
        with self.assertRaises(TimeoutError):
            engine.run_mission(req)
        with self.assertRaises(RuntimeError):
            engine.run_mission(req)
        self.assertTrue(engine.circuit_open)
        with self.assertRaisesRegex(RuntimeError, "circuit breaker is OPEN"):
            engine.run_mission(req)

    def test_dispatch_is_dry_run_without_explicit_authorization(self):
        dispatcher = CrossRepoMCPDispatcher(github_token="not-used", allow_remote=False)
        result = dispatcher.dispatch_workflow(
            "dreamco.robotics", "task-5", "test mission"
        )
        self.assertFalse(result["dispatched"])
        self.assertEqual(result["mode"], "dry_run_not_authorized")
        self.assertEqual(result["target_repo"], "DreamCo-Technologies/dreamco-robotics")
        self.assertEqual(result["execution_state"], "NOT_EXECUTED")
        self.assertEqual(result["payload"]["schema"], "dreamco.specialist_task.v1")

    def test_dispatch_rejects_unknown_division_and_bad_task_id(self):
        dispatcher = CrossRepoMCPDispatcher()
        with self.assertRaises(ValueError):
            dispatcher.build_mission_payload("unknown.capability", "task", "objective")
        with self.assertRaises(ValueError):
            dispatcher.build_mission_payload(
                "dreamco.robotics", "bad task id", "objective"
            )

    def test_dispatch_uses_all_canonical_specialist_capability_ids(self):
        dispatcher = CrossRepoMCPDispatcher()
        expected = {
            "dreamco.game_simulation": "dreamco-game-simulation",
            "dreamco.rust_runtime": "dreamco-rust-runtime",
            "dreamco.cpp_inference": "dreamco-cpp-inference",
            "dreamco.c_embedded": "dreamco-c-embedded",
            "dreamco.swift_platform": "dreamco-swift-platform",
            "dreamco.kotlin_android": "dreamco-kotlin-android",
            "dreamco.go_cloud": "dreamco-go-cloud",
            "dreamco.data_science": "dreamco-data-science",
            "dreamco.robotics": "dreamco-robotics",
            "dreamco.gpu_compute": "dreamco-gpu-compute",
            "dreamco.devops_infrastructure": "dreamco-devops-infrastructure",
            "dreamco.security_engineering": "dreamco-security-engineering",
            "dreamco.industrial_automation": "dreamco-industrial-automation",
            "dreamco.language_labs": "dreamco-language-labs",
        }
        for capability_id, repository_slug in expected.items():
            self.assertEqual(
                dispatcher.resolve_target_repo(capability_id),
                f"DreamCo-Technologies/{repository_slug}",
            )
        self.assertIsNone(
            dispatcher.resolve_target_repo("robotics.python.kinematics_simulation")
        )

    def test_dispatch_context_is_json_only_and_bounded(self):
        dispatcher = CrossRepoMCPDispatcher()
        with self.assertRaises(TypeError):
            dispatcher.build_mission_payload(
                "dreamco.robotics", "task-1", "objective", []
            )
        with self.assertRaises(ValueError):
            dispatcher.build_mission_payload(
                "dreamco.robotics", "task-1", "objective", {"bad": object()}
            )
        with self.assertRaises(ValueError):
            dispatcher.build_mission_payload(
                "dreamco.robotics", "task-1", "objective", {"bad": float("nan")}
            )
        with self.assertRaises(ValueError):
            dispatcher.build_mission_payload(
                "dreamco.robotics", "task-1", "objective", {"large": "x" * 40000}
            )

    def test_remote_dispatch_requires_verified_target_authorizer(self):
        dispatcher = CrossRepoMCPDispatcher(
            github_token="test-token",
            allow_remote=True,
        )
        result = dispatcher.dispatch_workflow(
            "dreamco.robotics", "task-verified", "safe simulation"
        )
        self.assertFalse(result["dispatched"])
        self.assertEqual(result["mode"], "blocked_unverified_target")
        self.assertEqual(result["execution_state"], "NOT_EXECUTED")

        denied = CrossRepoMCPDispatcher(
            github_token="test-token",
            allow_remote=True,
            dispatch_authorizer=lambda capability_id, repository: None,
        )
        denied_result = denied.dispatch_workflow(
            "dreamco.robotics", "task-denied", "safe simulation"
        )
        self.assertFalse(denied_result["dispatched"])
        self.assertEqual(denied_result["mode"], "blocked_unverified_target")

    def test_registry_authorizer_requires_production_state_and_pinned_commit(self):
        from buddy_os.assets.specialist_repository_registry import (
            SpecialistRepositoryRegistry,
        )

        with tempfile.TemporaryDirectory() as temp:
            state = Path(temp) / "state.json"
            registry = SpecialistRepositoryRegistry(
                state_path=state,
                evidence_verifier=lambda repository, gate, evidence: True,
            )
            asset_id = "repo_dreamco_robotics"
            asset = registry.assets[asset_id]
            authorize = registry_dispatch_authorizer(registry)
            repository = "DreamCo-Technologies/dreamco-robotics"
            commit = "a" * 40
            self.assertIsNone(authorize("dreamco.robotics", repository))
            for gate in set(
                asset.promotion_requirements["to_sandbox_verified"]
                + asset.promotion_requirements["to_production_verified"]
            ):
                registry.record_evidence(
                    asset_id,
                    gate,
                    {
                        "source_url": "https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/123",
                        "commit_sha": commit,
                        "artifact_sha256": "b" * 64,
                        "verified_by": "test-verifier",
                        "verified_at": "2026-12-02T12:00:00Z",
                        "result": "passed",
                        "approved": True,
                    },
                )
            for transition in (
                registry.mark_configured,
                registry.mark_connected,
                registry.mark_authorized,
                registry.mark_healthy,
                registry.mark_sandbox_verified,
            ):
                transition(asset_id, commit)
            self.assertIsNone(authorize("dreamco.robotics", repository))
            registry.promote_to_production(asset_id, commit)
            self.assertEqual(authorize("dreamco.robotics", repository), commit)
            self.assertIsNone(
                authorize("dreamco.robotics", "Attacker/dreamco-robotics")
            )
            registry.evidence_verifier = lambda repository, gate, evidence: False
            self.assertIsNone(authorize("dreamco.robotics", repository))
            registry.evidence_verifier = lambda repository, gate, evidence: True
            asset.evidence_log["ci_green"]["commit_sha"] = "c" * 40
            self.assertIsNone(authorize("dreamco.robotics", repository))

    def test_data_science_specialist_host_remains_blocked_even_with_pinned_authorizer(
        self,
    ):
        dispatcher = CrossRepoMCPDispatcher(
            github_token="test-token",
            allow_remote=True,
            dispatch_authorizer=lambda *_: "b" * 40,
        )
        with patch(
            "buddy.integration.cross_repo_dispatcher.urllib.request.build_opener"
        ) as transport:
            result = dispatcher.dispatch_workflow(
                "dreamco.data_science", "task-ds", "profile synthetic data"
            )
        transport.assert_not_called()
        self.assertEqual(result["mode"], "adapter_host_integration_pending")
        self.assertEqual(result["execution_state"], "NOT_EXECUTED")

    def test_remote_dispatch_pins_commit_and_never_claims_execution(self):
        commit = "b" * 40
        dispatcher = CrossRepoMCPDispatcher(
            github_token="test-token",
            allow_remote=True,
            dispatch_authorizer=lambda capability_id, repository: commit,
        )
        response = MagicMock()
        response.status = 204
        with patch(
            "buddy.integration.cross_repo_dispatcher.urllib.request.build_opener"
        ) as build_opener:
            open_url = build_opener.return_value.open
            open_url.return_value.__enter__.return_value = response
            result = dispatcher.dispatch_workflow(
                "dreamco.robotics",
                "task-pinned",
                "run safe simulation",
            )
        self.assertTrue(result["dispatched"])
        self.assertEqual(result["execution_state"], "NOT_EXECUTED")
        self.assertEqual(result["target_commit"], commit)
        self.assertIsNone(
            build_opener.call_args.args[0].redirect_request(
                None, None, 302, "redirect", {}, "https://example.invalid"
            )
        )
        request = open_url.call_args.args[0]
        self.assertEqual(
            json.loads(request.data)["client_payload"]["target_commit"],
            commit,
        )


if __name__ == "__main__":
    unittest.main()
