"""Validate the central specialist repository federation registry."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


VALID_DREAMCO_DIVISIONS = {
    "CommandCore", "DreamAIInfra", "DreamAgents", "DreamAutomation", "DreamCodeLab",
    "DreamData", "DreamMarket", "DreamGlobal", "DreamEmpire", "DreamOps", "DreamResearch",
    "DreamBenchmark", "DreamKnowledge", "DreamEvolution", "DreamReason", "DreamDiscovery",
    "DreamFuture", "DreamAdmin", "DreamBizLaunch", "DreamFinance", "DreamEntFinance",
    "DreamLoans", "DreamPayments", "DreamSalesPro", "DreamAffiliate", "DreamAgency",
    "DreamFranchise", "DreamSaaS", "DreamProServices", "DreamTrade", "DreamRetail",
    "DreamProduction", "DreamTransport", "DreamFood", "DreamProtection", "DreamMilitary",
    "DreamRobotics", "DreamEducation", "DreamScience", "DreamHealth", "DreamPersonalCare",
    "DreamLegal", "DreamArts", "DreamContent", "DreamInfluence", "DreamSocial", "GameTitan",
}

class SpecialistRepositoryRegistryTests(unittest.TestCase):
    def test_registry_declares_fifteen_buddy_delegated_specialists(self):
        registry = json.loads((ROOT / "config/specialist-repository-registry.json").read_text(encoding="utf-8"))
        rows = registry["specialist_repositories"]
        self.assertEqual(registry["schema"], "dreamco.specialist_repository_registry.v1")
        self.assertEqual(len(rows), 15)
        self.assertEqual(len({row["repository"] for row in rows}), 15)
        self.assertEqual(registry["orchestration"]["owner"], "DreamCo-Technologies/Dreamcobots")
        self.assertTrue(registry["orchestration"]["single_orchestrator"])
        self.assertFalse(registry["orchestration"]["specialist_local_orchestration"])
        self.assertEqual(set(registry["division_roster"]), VALID_DREAMCO_DIVISIONS)
        for row in rows:
            with self.subTest(repository=row["repository"]):
                self.assertEqual(row["manifest_path"], ".dreamco/capability.json")
                self.assertEqual(row["current_state"], "discovered")
                self.assertFalse(row["runtime_verified"])
                self.assertFalse(row["local_orchestration"])
                self.assertTrue(row["division_owners"])
                self.assertEqual(len(row["division_owners"]), len(set(row["division_owners"])))
                self.assertFalse(set(row["division_owners"]) - VALID_DREAMCO_DIVISIONS)
                if row["repository"] == "dreamco-media-studio":
                    self.assertEqual(row["status"], "catalogued")
                    self.assertFalse(row["repository_exists"])
                    self.assertFalse(row["standalone_release_ready"])
                    self.assertNotIn("manifest_pr_url", row)
                else:
                    self.assertEqual(row["status"], "manifest_pr_open")
                    self.assertIn("/pull/", row["manifest_pr_url"])
                self.assertIn("to_production_verified", row["promotion_requirements"])
                self.assertIn("dispatch_receipt_sha256_verified", row["promotion_requirements"]["to_production_verified"])

    def test_commandcore_manifest_does_not_duplicate_orchestration(self):
        manifest = json.loads((ROOT / ".dreamco/capability.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema"], "dreamco.specialist_capability_manifest.v1")
        self.assertEqual(manifest["capability_id"], "dreamco.commandcore")
        self.assertFalse(manifest["integration"]["local_orchestration"])
        self.assertEqual(manifest["integration"]["orchestration_owner"], "Dreamcobots")
        self.assertFalse(manifest["verification"]["runtime_verified"])


if __name__ == "__main__":
    unittest.main()
