import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.build_division_huggingface_taxonomy_map import build_map


class DivisionHuggingFaceTaxonomyMapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.masterbots = json.loads(
            (ROOT / "config/masterbot-65-registry.json").read_text()
        )
        cls.crosswalk = json.loads(
            (ROOT / "config/generated/masterbot-55-domain-crosswalk.json").read_text()
        )
        cls.platform_profiles = json.loads(
            (ROOT / "config/masterbot-platform-training-profiles.json").read_text()
        )
        cls.packs = json.loads(
            (ROOT / "config/hf-capability-download-map.json").read_text()
        )
        cls.taxonomy = json.loads(
            (ROOT / "config/huggingface-task-taxonomy.json").read_text()
        )
        cls.policy = json.loads(
            (ROOT / "config/buddy-dataset-routing-policy.json").read_text()
        )

    def build(self):
        return build_map(
            self.masterbots,
            self.crosswalk,
            self.packs,
            self.taxonomy,
            self.policy,
            {"fixture": "0" * 40},
            self.platform_profiles,
        )

    def test_every_masterbot_has_one_unique_discovery_lane(self):
        result = self.build()
        self.assertEqual(result["counts"]["masterbots"], 65)
        self.assertEqual(len(result["routes"]), 65)
        self.assertEqual(len({row["lane_id"] for row in result["routes"]}), 65)
        self.assertEqual(result["counts"]["platform_training_profiles"], 20)
        self.assertEqual(result["counts"]["training_lanes"], 65)
        self.assertEqual(
            {row["masterbot_id"] for row in result["routes"]},
            {row["id"] for row in self.masterbots["divisions"]},
        )

    def test_approved_primary_and_shared_platform_mappings_are_distinct(self):
        result = self.build()
        primary = [
            row
            for row in result["routes"]
            if row["domain_crosswalk"]["mapping_status"]
            == "approved_primary_domain_owner"
        ]
        shared = [
            row
            for row in result["routes"]
            if row["domain_crosswalk"]["mapping_status"]
            == "approved_shared_platform_service"
        ]
        self.assertEqual(len(primary), 45)
        self.assertEqual(len(shared), 20)
        self.assertTrue(all(row["domain_crosswalk"]["domain_id"] for row in primary))
        self.assertTrue(
            all(row["domain_crosswalk"]["owner_approval"] for row in primary)
        )
        self.assertTrue(
            all(row["domain_crosswalk"]["domain_id"] is None for row in shared)
        )
        self.assertTrue(
            all(row["domain_crosswalk"]["owner_approval"] for row in shared)
        )
        self.assertTrue(
            all(
                row["domain_crosswalk"]["owner_review_required"] is False
                for row in primary + shared
            )
        )
        self.assertEqual(result["counts"]["approved_primary_domain_mappings"], 45)
        self.assertEqual(result["counts"]["approved_collaborator_mappings"], 10)
        self.assertEqual(result["counts"]["approved_shared_platform_services"], 20)

    def test_shared_platform_masterbots_have_proposed_task_profiles_without_false_domain_crosswalk(
        self,
    ):
        result = self.build()
        platform = [row for row in result["routes"] if row["platform_profile"]]
        self.assertEqual(len(platform), 20)
        self.assertEqual({row["masterbot_id"] for row in platform}, set(range(46, 66)))
        self.assertTrue(
            all(
                row["domain_crosswalk"]["mapping_status"]
                == "approved_shared_platform_service"
                for row in platform
            )
        )
        self.assertTrue(
            all(row["domain_crosswalk"]["domain_id"] is None for row in platform)
        )
        self.assertTrue(
            all(row["platform_profile"]["owner_review_required"] for row in platform)
        )
        self.assertTrue(
            all(row["platform_profile"]["owner_approval"] is None for row in platform)
        )
        self.assertTrue(
            all(row["rights_status"] == "UNVERIFIED_DISCOVERY_ONLY" for row in platform)
        )
        self.assertTrue(all(row["training_approved"] is False for row in platform))

    def test_candidate_tags_are_known_and_training_never_auto_approved(self):
        result = self.build()
        task_ids = {task["id"] for task in self.taxonomy["task_families"]}
        pack_ids = {pack["id"] for pack in self.packs["packs"]}
        for row in result["routes"]:
            self.assertTrue(set(row["capability_pack_ids"]).issubset(pack_ids))
            self.assertTrue(set(row["candidate_pipeline_tags"]).issubset(task_ids))
            self.assertFalse(row["training_approved"])
            self.assertEqual(row["rights_status"], "UNVERIFIED_DISCOVERY_ONLY")

    def test_shared_foundation_packs_cover_all_lanes(self):
        result = self.build()
        required = {"pack.instruct", "pack.reason", "pack.safety"}
        self.assertTrue(
            all(
                required.issubset(row["capability_pack_ids"])
                for row in result["routes"]
            )
        )


if __name__ == "__main__":
    unittest.main()
