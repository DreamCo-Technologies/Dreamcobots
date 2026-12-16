from __future__ import annotations

import unittest

from tools.build_live_user_testing_readiness import build_readiness_payload


class SandboxReadinessTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "rollout_stages": [{"id": "internal_only", "max_users": 0, "purpose": "engineering/sandbox"}],
            "success_metrics": ["task completion rate"],
            "automatic_pause_conditions": ["owner pause"],
            "truth_rule": "Sandbox readiness is not live-user readiness.",
        }
        self.cert = {
            "core_operational_certified": False,
            "checks": {
                "production_verification": True,
                "production_runtime_smoke": False,
                "speed_accuracy": True,
                "bot_accounting": True,
            },
        }
        self.sandbox = {"worker_count": 20863, "minimum_test_dimensions_per_applicable_case": 64}
        self.sandbox_runtime = {
            "all_canonical_workers_have_runtime_evidence": True,
            "canonical_worker_runtime_coverage_percent": 100.0,
        }
        self.smoke = {
            "passed": True,
            "route_runtime_initialized": True,
            "database_healthy": True,
            "application_ready": False,
            "external_configuration": {"stripe": False, "stripe_webhook": False, "openai": False},
        }
        self.trust = {"release_blockers": []}

    def test_internal_sandbox_can_be_ready_while_live_user_gate_stays_closed(self):
        payload = build_readiness_payload(
            self.cert, self.sandbox, self.sandbox_runtime, self.smoke, self.trust, self.config
        )
        self.assertFalse(payload["ready"])
        self.assertEqual(payload["recommended_stage"], "internal_only")
        self.assertTrue(payload["sandbox"]["ready"])
        self.assertEqual(payload["sandbox"]["recommended_stage"], "internal_only")
        self.assertEqual(payload["sandbox"]["max_users"], 0)
        self.assertEqual(payload["sandbox"]["blockers"], [])
        self.assertFalse(payload["sandbox"]["runtime_smoke"]["application_ready"])

    def test_missing_canonical_runtime_evidence_blocks_sandbox_readiness(self):
        runtime = dict(self.sandbox_runtime)
        runtime["canonical_worker_runtime_coverage_percent"] = 99.9
        payload = build_readiness_payload(
            self.cert, self.sandbox, runtime, self.smoke, self.trust, self.config
        )
        self.assertFalse(payload["sandbox"]["ready"])
        self.assertIn("canonical_sandbox_runtime_evidence", payload["sandbox"]["blockers"])

    def test_failed_route_or_database_smoke_blocks_sandbox_readiness(self):
        smoke = dict(self.smoke)
        smoke["database_healthy"] = False
        payload = build_readiness_payload(
            self.cert, self.sandbox, self.sandbox_runtime, smoke, self.trust, self.config
        )
        self.assertFalse(payload["sandbox"]["ready"])
        self.assertIn("runtime_routes_and_database_smoke", payload["sandbox"]["blockers"])


if __name__ == "__main__":
    unittest.main()
