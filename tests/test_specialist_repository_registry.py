"""Validate the central specialist repository federation registry."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SpecialistRepositoryRegistryTests(unittest.TestCase):
    def test_registry_declares_fourteen_buddy_delegated_specialists(self):
        registry = json.loads((ROOT / "config/specialist-repository-registry.json").read_text(encoding="utf-8"))
        rows = registry["specialist_repositories"]
        self.assertEqual(registry["schema"], "dreamco.specialist_repository_registry.v1")
        self.assertEqual(len(rows), 14)
        self.assertEqual(len({row["repository"] for row in rows}), 14)
        self.assertEqual(registry["orchestration"]["owner"], "DreamCo-Technologies/Dreamcobots")
        self.assertTrue(registry["orchestration"]["single_orchestrator"])
        self.assertFalse(registry["orchestration"]["specialist_local_orchestration"])
        for row in rows:
            with self.subTest(repository=row["repository"]):
                self.assertEqual(row["manifest_path"], ".dreamco/capability.json")
                self.assertEqual(row["status"], "manifest_pr_open")
                self.assertFalse(row["runtime_verified"])
                self.assertFalse(row["local_orchestration"])
                self.assertIn("/pull/", row["manifest_pr_url"])

    def test_commandcore_manifest_does_not_duplicate_orchestration(self):
        manifest = json.loads((ROOT / ".dreamco/capability.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema"], "dreamco.specialist_capability_manifest.v1")
        self.assertEqual(manifest["capability_id"], "dreamco.commandcore")
        self.assertFalse(manifest["integration"]["local_orchestration"])
        self.assertEqual(manifest["integration"]["orchestration_owner"], "Dreamcobots")
        self.assertFalse(manifest["verification"]["runtime_verified"])


if __name__ == "__main__":
    unittest.main()
