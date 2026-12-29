import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config" / "completion" / "chat-requirements-registry.json"


class CompletionRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(REGISTRY.read_text(encoding="utf-8"))

    def test_registry_has_twenty_unique_workstreams(self):
        rows = self.data["workstreams"]
        self.assertEqual(len(rows), 20)
        ids = [row["id"] for row in rows]
        self.assertEqual(len(ids), len(set(ids)))

    def test_all_workstreams_have_requirements_and_acceptance(self):
        for row in self.data["workstreams"]:
            with self.subTest(workstream=row["id"]):
                self.assertTrue(row["requirements"])
                self.assertTrue(row["acceptance"])
                self.assertIn(row["status"], {"not_certified", "in_progress", "blocked_missing_repositories", "verified"})

    def test_training_counts_and_division_split_are_preserved(self):
        rows = {row["id"]: row for row in self.data["workstreams"]}
        division = " ".join(rows["W03"]["requirements"])
        targets = " ".join(rows["W04"]["requirements"])
        kits = " ".join([rows["W05"]["name"], *rows["W05"]["requirements"], *rows["W05"]["acceptance"]])
        self.assertIn("45 domain divisions", division)
        self.assertIn("20 shared platform MasterBots", division)
        self.assertIn("65 MasterBot targets", targets)
        self.assertIn("55 separate domain-model targets", targets)
        self.assertIn("195", kits)

    def test_manual_merge_and_evidence_gates_are_mandatory(self):
        gov = self.data["governance"]
        self.assertTrue(gov["manual_merge_required"])
        self.assertTrue(gov["no_unverified_completion_claims"])
        self.assertTrue(gov["production_ready_requires_all_gates"])
        self.assertGreaterEqual(len(gov["evidence_required"]), 6)

    def test_engineering_and_specialist_repository_sets_are_distinct(self):
        engineering = [name for name in self.data["repositories"] if name.rsplit("/", 1)[-1].startswith("dreamco-")]
        specialists = self.data["required_specialist_repositories"]
        self.assertEqual(len(engineering), 14)
        self.assertEqual(len(specialists), 14)
        self.assertTrue(all(name not in self.data["repositories"] for name in specialists))
        self.assertIn("not show the 14 specialist assistant repositories", self.data["repository_inventory_note"])


if __name__ == "__main__":
    unittest.main()
