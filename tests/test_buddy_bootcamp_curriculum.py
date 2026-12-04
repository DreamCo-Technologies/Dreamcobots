import json
import unittest
from pathlib import Path

from tools.build_buddy_bootcamp_curriculum import build_curriculum, validate_curriculum

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class BuddyBootcampCurriculumTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.masterbots = load("config/masterbot-65-registry.json")
        cls.taxonomy = load("config/dreamco-universal-capability-taxonomy.json")
        cls.division_manifest = load("config/dreamco-division-curricula-manifest.json")
        cls.crosswalk = load("config/generated/masterbot-55-domain-crosswalk.json")
        cls.mastery_contract = load("config/dreamco-universal-division-mastery-contract.json")
        cls.serving = load("config/buddy-model-serving-policy.json")
        cls.source_registry = load("config/dreamco-training-source-registry.json")
        cls.course_track_registry = load("config/buddy-course-track-registry.json")

    def build(self, **overrides):
        args = {
            "masterbots": self.masterbots,
            "taxonomy": self.taxonomy,
            "division_manifest": self.division_manifest,
            "crosswalk": self.crosswalk,
            "mastery_contract": self.mastery_contract,
            "serving": self.serving,
            "source_registry": self.source_registry,
            "course_track_registry": self.course_track_registry,
            "source_hashes": {"fixture": "0" * 64},
        }
        args.update(overrides)
        return build_curriculum(**args)

    def test_curriculum_covers_65_lanes_55_domains_and_20_shared_platform_lanes(self):
        payload = self.build()
        validate_curriculum(payload)
        self.assertEqual(payload["coverage"]["learning_lanes"], 65)
        self.assertEqual(payload["coverage"]["domain_divisions"], 55)
        self.assertEqual(payload["coverage"]["shared_platform_lanes"], 20)
        self.assertEqual(len(payload["lanes"]), 65)
        self.assertEqual(payload["coverage"]["capability_domains"], 12)
        self.assertEqual(payload["coverage"]["universal_curriculum_modules"], 6)

    def test_proposed_and_unresolved_domain_mappings_remain_unapproved(self):
        payload = self.build()
        self.assertEqual(payload["coverage"]["proposed_domain_matches"], 45)
        self.assertEqual(payload["coverage"]["unresolved_domain_divisions"], 10)
        self.assertEqual(payload["coverage"]["owner_approved_domain_matches"], 0)
        proposed = [lane for lane in payload["lanes"] if lane["domain_mapping"]["mapping_status"] == "proposed_exact_name_match"]
        self.assertEqual(len(proposed), 45)
        self.assertTrue(all(lane["domain_mapping"]["owner_approval"] is None for lane in proposed))
        self.assertTrue(all(lane["domain_mapping"]["owner_review_required"] for lane in proposed))

    def test_shared_platform_lanes_receive_foundation_only(self):
        payload = self.build()
        shared = [lane for lane in payload["lanes"] if lane["lane_type"] == "shared_platform"]
        self.assertEqual(len(shared), 20)
        self.assertTrue(all(lane["domain_mapping"]["mapping_status"] == "shared_foundation_only" for lane in shared))
        self.assertTrue(all(lane["curriculum"]["domain_curriculum"]["status"] == "SHARED_FOUNDATION_ONLY" for lane in shared))

    def test_missing_300_capability_registry_is_explicit_and_never_fabricated(self):
        payload = self.build()
        catalog = payload["capability_catalog"]
        self.assertEqual(catalog["expected_count"], 300)
        self.assertEqual(catalog["verified_count"], 0)
        self.assertEqual(catalog["status"], "BLOCKED_MISSING_SOURCE")
        self.assertEqual(catalog["capability_ids"], [])
        self.assertFalse(payload["training_authorization"]["authorized"])

    def test_each_lane_has_a_45m_model_specification_but_no_training_claim(self):
        payload = self.build()
        self.assertEqual(payload["status"], "CURRICULUM_SPECIFIED_NOT_TRAINED")
        self.assertIn("NOT_A_CLAIM", payload["teacher_model_role"]["status"])
        for lane in payload["lanes"]:
            self.assertEqual(lane["model"]["target_parameter_count"], 45_000_000)
            self.assertEqual(lane["model"]["status"], "SPECIFIED_NOT_TRAINED")
            self.assertTrue(lane["model"]["model_name"].startswith("dreamco/"))

    def test_external_provider_taxonomies_are_not_in_canonical_lane_records(self):
        payload = self.build()
        for lane in payload["lanes"]:
            rendered = json.dumps(lane).casefold()
            self.assertNotIn("huggingface", rendered)
            self.assertNotIn("freecodecamp", rendered)
        optional = payload["training_resource_catalog"]["optional_reference_sources"]
        self.assertEqual({row["source_name"] for row in optional}, {"Hugging Face", "freeCodeCamp"})
        self.assertTrue(all(row["not_a_course_track"] is True for row in optional))
        self.assertTrue(all(row["not_a_curriculum_dependency"] is True for row in optional))

    def test_daily_visual_distillation_is_a_planned_evidence_loop_not_a_fake_execution(self):
        payload = self.build()
        daily = payload["daily_visual_distillation"]
        self.assertEqual(daily["status"], "PLANNED_NOT_EXECUTED")
        self.assertEqual(daily["cadence"], "daily")
        self.assertIn("visual-explainer.svg", daily["expected_outputs"])
        self.assertFalse(daily["training_weight_updates_authorized"])

    def test_all_nine_governed_source_families_are_required(self):
        payload = self.build()
        self.assertEqual(payload["coverage"]["training_source_families"], 9)
        self.assertEqual(len(payload["training_resource_catalog"]["source_families"]), 9)

    def test_missing_source_family_is_rejected(self):
        sources = json.loads(json.dumps(self.source_registry))
        sources["source_families"] = [row for row in sources["source_families"] if row["id"] != "teacher_outputs"]
        with self.assertRaisesRegex(ValueError, "all nine unique governed source families"):
            self.build(source_registry=sources)

    def test_external_parser_cannot_be_added_to_canonical_course_registry(self):
        tracks = json.loads(json.dumps(self.course_track_registry))
        tracks["tracks"].append({"id": "bad", "parser": "huggingface"})
        with self.assertRaisesRegex(ValueError, "external provider parsers"):
            self.build(course_track_registry=tracks)


if __name__ == "__main__":
    unittest.main()
