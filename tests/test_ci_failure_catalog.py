import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config" / "ci_failure_catalog_2026-12-15.json"


class CIFailureCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads(CATALOG.read_text(encoding="utf-8"))

    def test_catalog_schema_and_incomplete_coverage_are_explicit(self):
        self.assertEqual(self.catalog["schema"], "dreamco.ci_failure_catalog.v1")
        self.assertFalse(self.catalog["coverage"]["gmail"]["historical_reconciliation_complete"])
        self.assertFalse(self.catalog["coverage"]["DreamCo-Technologies/Dreamcobots"]["historical_reconciliation_complete"])
        self.assertFalse(self.catalog["coverage"]["ireanjordan24/Dreamcobots-frontier-trust"]["historical_reconciliation_complete"])

    def test_open_pr_inventory_covers_both_repositories_without_duplicate_numbers(self):
        inventory = self.catalog["open_pull_requests"]
        expected = {
            "DreamCo-Technologies/Dreamcobots": 78,
            "ireanjordan24/Dreamcobots-frontier-trust": 2,
        }
        for repository, count in expected.items():
            rows = inventory[repository]
            self.assertEqual(len(rows), count)
            numbers = [row["number"] for row in rows]
            self.assertEqual(len(numbers), len(set(numbers)))
            for row in rows:
                self.assertEqual(row["state"], "open")
                self.assertTrue(row["title"])
                self.assertTrue(row["url"].startswith("https://github.com/"))
                self.assertIn("draft", row)

    def test_incident_evidence_uses_exact_commit_sha_when_available(self):
        for incident in self.catalog["incidents"]:
            if "head_sha" in incident:
                self.assertRegex(incident["head_sha"], r"^[0-9a-f]{40}$")
            if "run_id" in incident:
                self.assertGreater(incident["run_id"], 0)

    def test_resolution_never_auto_merges_or_deploys_or_suppresses_security(self):
        policy = self.catalog["resolution_policy"]
        self.assertFalse(policy["auto_merge"])
        self.assertFalse(policy["auto_deploy"])
        self.assertFalse(policy["allow_security_gate_suppression"])
        self.assertTrue(policy["requires_exact_repaired_sha"])
        self.assertTrue(policy["requires_post_merge_verification"])

    def test_candidate_repairs_do_not_claim_pending_checks_as_passed(self):
        repairs = self.catalog["candidate_repairs"]
        dreamco = repairs["DreamCo-Technologies/Dreamcobots#19526"]
        frontier = repairs["ireanjordan24/Dreamcobots-frontier-trust#7"]
        self.assertEqual(dreamco["checks"]["success"], 0)
        self.assertEqual(frontier["checks"]["success"], 0)
        self.assertEqual(dreamco["verification"], "pending_exact_head_checks")
        self.assertEqual(frontier["verification"], "pending_exact_head_checks")

    def test_older_frontier_pr_is_not_closed_without_supersession_verification(self):
        older = self.catalog["candidate_repairs"]["ireanjordan24/Dreamcobots-frontier-trust#6"]
        self.assertEqual(older["state"], "candidate_superseded_not_closed")
        self.assertEqual(older["superseded_by_candidate_pr"], 7)


if __name__ == "__main__":
    unittest.main()
