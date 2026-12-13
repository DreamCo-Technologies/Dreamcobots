import json
import unittest
from pathlib import Path

from tools.build_full_system_certification import (
    runtime_connection_evidence_valid,
    runtime_connections_fully_verified,
    ci_production_mode_runtime_smoke_ready,
    external_provider_configuration_ready,
    live_production_runtime_smoke_ready,
    production_runtime_smoke_ready,
    work_platform_benchmarks_ready,
)

ROOT = Path(__file__).resolve().parents[1]
PROGRAM = ROOT / "config" / "full-system-operational-certification.json"
BENCH = ROOT / "config" / "system-speed-accuracy-benchmarks.json"
EVIDENCE = ROOT / "config" / "runtime-connection-evidence.json"
WORKFLOW = ROOT / ".github" / "workflows" / "full-system-certification.yml"


class FullSystemOperationalCertificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program = json.loads(PROGRAM.read_text(encoding="utf-8"))
        cls.bench = json.loads(BENCH.read_text(encoding="utf-8"))
        cls.evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))

    def test_certification_covers_build_run_connections_speed_and_accuracy(self):
        dims = set(self.program["certification_dimensions"])
        for required in {
            "repository_structure", "types_and_syntax", "dependencies", "security", "governed_tests",
            "fleet_catalog", "fleet_e2e", "sandbox_coverage", "resource_connections", "model_routing",
            "data_storage", "public_site", "production_build", "deployment_smoke", "rollback_recovery",
            "observability", "speed", "accuracy"
        }:
            self.assertIn(required, dims)
        self.assertGreaterEqual(len(dims), 30)

    def test_full_certification_refreshes_fleet_catalog_before_verification_and_uploads_logs(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        refresh = workflow.index("node --import tsx tools/generate_bot_fleet_catalog.ts")
        repository_registry = workflow.index("python3 tools/generate_repository_test_registry.py")
        fleet_report = workflow.index("node --import tsx tools/run_bot_fleet_e2e.ts --write-only")
        verification = workflow.index("npx tsx tools/run_universal_verification.ts --production")
        self.assertLess(refresh, repository_registry)
        self.assertLess(repository_registry, fleet_report)
        self.assertLess(fleet_report, verification)
        self.assertIn("tmp/dreamco-verification/logs/**", workflow)
        fleet_script = (ROOT / "tools" / "run_bot_fleet_e2e.ts").read_text(encoding="utf-8")
        self.assertIn('process.argv.includes("--write-only")', fleet_script)
        self.assertIn("!writeOnly &&", fleet_script)

    def test_connection_claims_require_runtime_probe(self):
        self.assertIn("successful runtime probe", self.program["connection_rule"].lower())
        self.assertIn("runtime_verified", self.program["connection_truth_states"])
        self.assertIn("do not add runtime_verified", self.evidence["truth_rule"].lower())

    def test_accuracy_is_strict_for_deterministic_tests(self):
        self.assertIn("100% pass rate", self.program["accuracy_rule"])
        for row in self.bench["accuracy_benchmarks"]:
            self.assertEqual(row["minimum"], 1.0)

    def test_speed_has_explicit_hard_budgets(self):
        self.assertGreaterEqual(len(self.bench["speed_benchmarks"]), 8)
        for row in self.bench["speed_benchmarks"]:
            self.assertGreater(row["hard_budget_seconds"], 0)
        self.assertTrue(self.bench["regression_policy"]["fail_only_on_hard_budget"])

    def test_full_claim_is_environment_specific(self):
        truth = self.program["truth_rule"].lower()
        self.assertIn("commit- and environment-specific", truth)
        self.assertIn("must never claim", truth)
        self.assertIn("runtime evidence", truth)

    def test_external_api_accuracy_is_not_faked_by_local_tests(self):
        self.assertIn("external apis", self.bench["truth_rule"].lower())
        self.assertIn("their own runtime latency", self.bench["truth_rule"].lower())


    def test_runtime_connection_evidence_requires_consistent_counts_and_provenance(self):
        valid = {
            "connection_count": 1,
            "runtime_verified_count": 1,
            "all_declared_runtime_connections_verified": True,
            "connections": [{
                "connection_id": "provider-a",
                "state": "runtime_verified",
                "runtime_verified": True,
                "evidence_reference": "probe-run-123",
                "tested_at": "2026-11-25T12:00:00Z",
            }],
        }
        self.assertTrue(runtime_connection_evidence_valid(valid))
        missing_provenance = json.loads(json.dumps(valid))
        missing_provenance["connections"][0]["evidence_reference"] = None
        self.assertFalse(runtime_connection_evidence_valid(missing_provenance))
        inconsistent_count = json.loads(json.dumps(valid))
        inconsistent_count["runtime_verified_count"] = 0
        self.assertFalse(runtime_connection_evidence_valid(inconsistent_count))
        malformed_timestamp = json.loads(json.dumps(valid))
        malformed_timestamp["connections"][0]["tested_at"] = "yesterday"
        self.assertFalse(runtime_connection_evidence_valid(malformed_timestamp))
        naive_timestamp = json.loads(json.dumps(valid))
        naive_timestamp["connections"][0]["tested_at"] = "2026-11-25T12:00:00"
        self.assertFalse(runtime_connection_evidence_valid(naive_timestamp))
        whitespace_reference = json.loads(json.dumps(valid))
        whitespace_reference["connections"][0]["evidence_reference"] = "   "
        self.assertFalse(runtime_connection_evidence_valid(whitespace_reference))
        unknown_state = json.loads(json.dumps(valid))
        unknown_state["connections"][0]["state"] = "connected-ish"
        self.assertFalse(runtime_connection_evidence_valid(unknown_state))
        non_boolean_claim = json.loads(json.dumps(valid))
        non_boolean_claim["all_declared_runtime_connections_verified"] = 1
        self.assertFalse(runtime_connection_evidence_valid(non_boolean_claim))
        non_integer_count = json.loads(json.dumps(valid))
        non_integer_count["connection_count"] = True
        self.assertFalse(runtime_connection_evidence_valid(non_integer_count))
        mismatched_state_flag = json.loads(json.dumps(valid))
        mismatched_state_flag["connections"][0]["runtime_verified"] = False
        self.assertFalse(runtime_connection_evidence_valid(mismatched_state_flag))

    def test_runtime_smoke_requires_application_readiness(self):
        healthy_but_not_ready = {
            "passed": True, "health_status": 200, "readiness_status": 503,
            "application_ready": False,
        }
        self.assertFalse(production_runtime_smoke_ready(healthy_but_not_ready))
        ready = {
            "passed": True, "health_status": 200, "readiness_status": 200,
            "application_ready": True,
        }
        self.assertTrue(production_runtime_smoke_ready(ready))
        failed_liveness = dict(ready, health_status=503)
        self.assertFalse(production_runtime_smoke_ready(failed_liveness))

    def test_ci_production_mode_smoke_is_not_misreported_as_live_production_readiness(self):
        ci_smoke = {
            "smoke_scope": "isolated_ci_production_mode",
            "core_smoke_passed": True,
            "passed": True,
            "health_status": 200,
            "readiness_status": 503,
            "application_ready": False,
            "route_runtime_initialized": True,
            "database_configured": True,
            "database_healthy": True,
        }
        self.assertTrue(ci_production_mode_runtime_smoke_ready(ci_smoke))
        self.assertFalse(production_runtime_smoke_ready(ci_smoke))
        self.assertFalse(live_production_runtime_smoke_ready(ci_smoke))

    def test_external_provider_configuration_is_an_explicit_gate(self):
        self.assertFalse(external_provider_configuration_ready({}))
        self.assertFalse(external_provider_configuration_ready({
            "external_configuration": {"stripe": True, "stripe_webhook": False, "openai": True}
        }))
        self.assertTrue(external_provider_configuration_ready({
            "external_configuration": {"stripe": True, "stripe_webhook": True, "openai": True}
        }))

    def test_runtime_connection_truth_and_full_verification_are_separate_gates(self):
        partial = {
            "connection_count": 3,
            "runtime_verified_count": 0,
            "all_declared_runtime_connections_verified": False,
            "connections": [
                {"connection_id": "github", "state": "credentials_required", "runtime_verified": False},
                {"connection_id": "local_device", "state": "credentials_required", "runtime_verified": False},
                {"connection_id": "custom_app", "state": "adapter_ready", "runtime_verified": False},
            ],
        }
        self.assertTrue(runtime_connection_evidence_valid(partial))
        self.assertFalse(runtime_connections_fully_verified(partial))
        verified = {
            "connection_count": 1,
            "runtime_verified_count": 1,
            "all_declared_runtime_connections_verified": True,
            "connections": [{
                "connection_id": "provider-a", "state": "runtime_verified", "runtime_verified": True,
                "evidence_reference": "probe-run-123", "tested_at": "2026-12-13T12:00:00Z",
            }],
        }
        self.assertTrue(runtime_connections_fully_verified(verified))

    def test_universal_verification_report_has_narrow_scope_label(self):
        contract = (ROOT / "shared" / "universal-verification-contract.ts").read_text(encoding="utf-8")
        runner = (ROOT / "tools" / "run_universal_verification.ts").read_text(encoding="utf-8")
        self.assertIn("universal_verification_expectations_only", contract)
        self.assertIn("requiredProductionChecksPassed", runner)
        self.assertNotIn("productionReady, runPassed", runner)

    def test_work_platform_catalog_missing_or_empty_backlog_blocks_certification(self):
        self.assertFalse(work_platform_benchmarks_ready({
            "status": "work_catalog_missing", "task_count": 0,
            "benchmark_case_count": 0, "cases": [],
        }))
        self.assertFalse(work_platform_benchmarks_ready({
            "status": "generated", "task_count": 10,
            "benchmark_case_count": 0, "cases": [],
        }))
        self.assertTrue(work_platform_benchmarks_ready({
            "status": "generated", "task_count": 10,
            "benchmark_case_count": 2, "cases": [{}, {}],
        }))


if __name__ == "__main__":
    unittest.main()
