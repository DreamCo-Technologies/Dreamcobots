"""Validate the central specialist repository federation registry."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SPECIALIST_ASSET_IDS = {
    "repo_dreamco_game_simulation", "repo_dreamco_rust_runtime", "repo_dreamco_cpp_inference",
    "repo_dreamco_c_embedded", "repo_dreamco_swift_platform", "repo_dreamco_kotlin_android",
    "repo_dreamco_go_cloud", "repo_dreamco_data_science", "repo_dreamco_robotics",
    "repo_dreamco_gpu_compute", "repo_dreamco_devops_infrastructure",
    "repo_dreamco_security_engineering", "repo_dreamco_industrial_automation",
    "repo_dreamco_language_labs", "repo_dreamco_media_studio",
}


class SpecialistRepositoryRegistryTests(unittest.TestCase):
    def load(self, path: str) -> dict:
        return json.loads((ROOT / path).read_text(encoding="utf-8"))

    def test_registry_declares_fifteen_buddy_delegated_specialists(self):
        registry = self.load("config/specialist-repository-registry.json")
        rows = registry["specialist_repositories"]
        self.assertEqual(registry["schema"], "dreamco.specialist_repository_registry.v1")
        self.assertEqual(len(rows), 15)
        self.assertEqual(len({row["repository"] for row in rows}), 15)
        self.assertEqual({row["asset_id"] for row in rows}, EXPECTED_SPECIALIST_ASSET_IDS)
        self.assertEqual(registry["orchestration"]["owner"], "DreamCo-Technologies/Dreamcobots")
        self.assertTrue(registry["orchestration"]["single_orchestrator"])
        self.assertFalse(registry["orchestration"]["specialist_local_orchestration"])

        roster = set(registry["division_roster"])
        self.assertTrue(roster)
        for row in rows:
            with self.subTest(repository=row["repository"]):
                self.assertEqual(row["manifest_path"], ".dreamco/capability.json")
                self.assertTrue(row["asset_id"].startswith("repo_"))
                self.assertFalse(row["runtime_verified"])
                self.assertFalse(row["local_orchestration"])
                self.assertTrue(row["division_owners"])
                self.assertEqual(len(row["division_owners"]), len(set(row["division_owners"])))
                self.assertFalse(set(row["division_owners"]) - roster)
                self.assertIn(row["status"], {"catalogued", "implemented", "manifest_merged_unverified", "manifest_pr_open", "manifest_pr_closed_unmerged"})
                self.assertIn("to_production_verified", row["promotion_requirements"])
                self.assertIn(
                    "dispatch_receipt_sha256_verified",
                    row["promotion_requirements"]["to_production_verified"],
                )
                if row["repository"] == "dreamco-media-studio":
                    self.assertEqual(row["status"], "catalogued")
                    self.assertFalse(row["repository_exists"])
                    self.assertFalse(row["standalone_release_ready"])
                    self.assertNotIn("manifest_pr_url", row)
                else:
                    self.assertTrue(row["repository_exists"])
                    self.assertRegex(row["manifest_pr_url"], r"^https://github\.com/.+/pull/\d+$")
                    if row["status"] in {"manifest_pr_open", "manifest_pr_closed_unmerged", "manifest_merged_unverified"}:
                        self.assertFalse(row.get("standalone_release_ready", False))

    def test_merge_summary_and_website_projection_match_registry_records(self):
        registry = self.load("config/specialist-repository-registry.json")
        website = self.load("website/data/specialist-repository-registry.json")
        rows = registry["specialist_repositories"]
        summary = registry["summary"]
        open_count = sum(row["status"] == "manifest_pr_open" for row in rows)
        merged_count = sum(row["status"] == "manifest_merged_unverified" for row in rows)
        closed_unmerged_count = sum(row["status"] == "manifest_pr_closed_unmerged" for row in rows)
        runtime_verified_count = sum(row["runtime_verified"] is True for row in rows)

        self.assertEqual(website, registry)
        self.assertEqual(summary["specialist_repositories"], len(rows))
        self.assertEqual(summary["manifest_pull_requests_open"], open_count)
        self.assertEqual(summary["manifest_pull_requests_merged"], merged_count)
        self.assertEqual(summary["manifest_pull_requests_closed_unmerged"], closed_unmerged_count)
        self.assertEqual(summary["runtime_verified"], runtime_verified_count)
        self.assertEqual(open_count, 0)
        self.assertEqual(merged_count, 7)
        self.assertEqual(closed_unmerged_count, 7)
        self.assertIsInstance(summary["implementation_pull_requests_merged"], int)
        self.assertGreaterEqual(summary["implementation_pull_requests_merged"], 0)
        self.assertEqual(runtime_verified_count, 0)
        data_science = next(row for row in rows if row["repository"] == "dreamco-data-science")
        self.assertEqual(data_science["status"], "manifest_merged_unverified")
        self.assertEqual(data_science["manifest_pr_url"], "https://github.com/DreamCo-Technologies/dreamco-data-science/pull/8")
        self.assertFalse(data_science["runtime_verified"])
        self.assertIn("authenticated_task_execution_verified", data_science["promotion_requirements"]["to_sandbox_verified"])
        self.assertIn("persistent_nonce_store_verified", data_science["promotion_requirements"]["to_sandbox_verified"])
        self.assertIn("tenant_isolation_verified", data_science["promotion_requirements"]["to_production_verified"])

    def test_commandcore_manifest_does_not_duplicate_orchestration(self):
        manifest = self.load(".dreamco/capability.json")
        self.assertEqual(manifest["schema"], "dreamco.specialist_capability_manifest.v1")
        self.assertEqual(manifest["capability_id"], "dreamco.commandcore")
        self.assertFalse(manifest["integration"]["local_orchestration"])
        self.assertEqual(manifest["integration"]["orchestration_owner"], "Dreamcobots")
        self.assertFalse(manifest["verification"]["runtime_verified"])


class DataScienceSpecialistDispatchMappingTests(unittest.TestCase):
    def test_canonical_data_science_capability_maps_to_dedicated_repository(self):
        from buddy.integration.cross_repo_dispatcher import CrossRepoMCPDispatcher

        dispatcher = CrossRepoMCPDispatcher(allow_remote=False)
        self.assertEqual(
            dispatcher.resolve_target_repo("dreamco.data_science"),
            "DreamCo-Technologies/dreamco-data-science",
        )
        self.assertIsNone(dispatcher.resolve_target_repo("data_science.python.dataset_quality"))
        result = dispatcher.dispatch_workflow(
            "dreamco.data_science", "ds.test.1", "profile authorized synthetic data"
        )
        self.assertFalse(result["dispatched"])
        self.assertEqual(result["mode"], "adapter_host_integration_pending")


if __name__ == "__main__":
    unittest.main()
