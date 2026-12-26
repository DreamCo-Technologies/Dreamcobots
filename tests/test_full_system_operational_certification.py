import json
import unittest
from pathlib import Path

from tools.build_full_system_certification import (
    runtime_connection_evidence_valid,
    production_runtime_smoke_ready,
    work_platform_benchmarks_ready,
    supply_chain_sbom_valid,
    grype_scan_valid,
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

    def test_runtime_smoke_accepts_only_an_explicit_stripe_readiness_gap(self):
        core_ready_with_external_gap = {
            "passed": True, "health_status": 200, "readiness_status": 503,
            "application_ready": False,
            "route_runtime_initialized": True,
            "database_configured": True,
            "database_healthy": True,
            "external_configuration": {"stripe": False, "stripe_webhook": False, "openai": False},
        }
        self.assertTrue(production_runtime_smoke_ready(core_ready_with_external_gap))

        ready = dict(core_ready_with_external_gap, readiness_status=200, application_ready=True,
                     external_configuration={"stripe": True, "stripe_webhook": True, "openai": False})
        self.assertTrue(production_runtime_smoke_ready(ready))
        inconsistent_ready = dict(core_ready_with_external_gap, readiness_status=200, application_ready=True)
        self.assertFalse(production_runtime_smoke_ready(inconsistent_ready))

        failed_liveness = dict(ready, health_status=503)
        self.assertFalse(production_runtime_smoke_ready(failed_liveness))
        failed_routes = dict(ready, route_runtime_initialized=False)
        self.assertFalse(production_runtime_smoke_ready(failed_routes))
        failed_database = dict(ready, database_healthy=False)
        self.assertFalse(production_runtime_smoke_ready(failed_database))
        missing_db_config = dict(ready, database_configured=False)
        self.assertFalse(production_runtime_smoke_ready(missing_db_config))
        unexplained_503 = dict(core_ready_with_external_gap, external_configuration={
            "stripe": True, "stripe_webhook": True, "openai": False,
        })
        self.assertFalse(production_runtime_smoke_ready(unexplained_503))
        missing_external_evidence = dict(core_ready_with_external_gap)
        del missing_external_evidence["external_configuration"]
        self.assertFalse(production_runtime_smoke_ready(missing_external_evidence))
        unreachable_readiness = dict(ready, readiness_status=None)
        self.assertFalse(production_runtime_smoke_ready(unreachable_readiness))

    def test_supply_chain_sbom_is_bound_to_exact_checkout_and_pr_head(self):
        checkout = "a" * 40
        pr_head = "b" * 40
        digest = "c" * 64
        receipt = {
            "schema": "dreamco.ops_supply_chain_sbom_receipt.v1",
            "tested_commit_sha": checkout,
            "pr_head_sha": pr_head,
            "syft_version": "syft 1.58.0",
            "sbom_sha256": digest,
            "validation": {
                "status": "passed",
                "format": "CycloneDX",
                "component_count": 12,
                "tested_commit_sha": checkout,
            },
        }
        self.assertTrue(supply_chain_sbom_valid(receipt, checkout, pr_head))
        self.assertFalse(supply_chain_sbom_valid(receipt, "d" * 40, pr_head))
        self.assertFalse(supply_chain_sbom_valid(receipt, checkout, "e" * 40))
        invalid = dict(receipt, sbom_sha256="not-a-sha")
        self.assertFalse(supply_chain_sbom_valid(invalid, checkout, pr_head))

    def test_grype_scan_must_cover_the_same_sbom_and_block_high_severity(self):
        checkout = "a" * 40
        pr_head = "b" * 40
        digest = "c" * 64
        sbom = {
            "schema": "dreamco.ops_supply_chain_sbom_receipt.v1",
            "tested_commit_sha": checkout,
            "pr_head_sha": pr_head,
            "syft_version": "syft 1.58.0",
            "sbom_sha256": digest,
            "validation": {
                "status": "passed",
                "format": "CycloneDX",
                "component_count": 12,
                "tested_commit_sha": checkout,
            },
        }
        grype = {
            "schema": "dreamco.ops_supply_chain_grype_receipt.v1",
            "tested_commit_sha": checkout,
            "pr_head_sha": pr_head,
            "sbom_sha256": digest,
            "grype_version": "grype 0.124.0",
            "scan_threshold": "high",
            "grype_exit_code": 0,
            "result": "passed",
            "match_count": 1,
            "severity_counts": {"LOW": 1},
            "grype_report_sha256": "d" * 64,
        }
        self.assertTrue(grype_scan_valid(grype, sbom, checkout, pr_head))
        mismatched = dict(grype, sbom_sha256="e" * 64)
        self.assertFalse(grype_scan_valid(mismatched, sbom, checkout, pr_head))
        high = dict(grype, severity_counts={"HIGH": 1}, match_count=1)
        self.assertFalse(grype_scan_valid(high, sbom, checkout, pr_head))
        blocked = dict(grype, grype_exit_code=1, result="blocked")
        self.assertFalse(grype_scan_valid(blocked, sbom, checkout, pr_head))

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
