import json
import unittest
from pathlib import Path

from tools.build_buddy_university_curriculum import build, division_profiles

ROOT = Path(__file__).resolve().parents[1]


class Buddy65ModelLaneCurriculumTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.curriculum = json.loads((ROOT / "config/buddy-university-curriculum.json").read_text(encoding="utf-8"))
        cls.registry = json.loads((ROOT / "config/masterbot-65-registry.json").read_text(encoding="utf-8"))
        cls.profiles = division_profiles((ROOT / "shared/division-production-contract.ts").read_text(encoding="utf-8"))

    def test_all_65_registry_lanes_have_exactly_one_learning_route(self):
        routes = self.curriculum["model_lane_learning_map"]["lanes"]
        self.assertEqual(self.curriculum["model_lane_learning_map"]["registry_count"], 65)
        self.assertEqual(len(routes), 65)
        self.assertEqual(
            {(row["id"], row["name"]) for row in self.registry["divisions"]},
            {(row["registry_id"], row["division_name"]) for row in routes},
        )
        self.assertEqual(len({row["division_name"] for row in routes}), 65)
        self.assertTrue(all(row["primary_domains"] for row in routes))
        self.assertTrue(all(row["capability_focus"] for row in routes))
        self.assertTrue(all(row["onet_task_focus"] for row in routes))

    def test_all_model_routes_use_known_domains_and_eleven_governed_source_families(self):
        domain_ids = {row["id"] for row in self.curriculum["knowledge_domains"]}
        source_ids = {row["id"] for row in self.curriculum["source_families"]}
        self.assertEqual(len(source_ids), 11)
        self.assertIn("dreamco-verified-project-history", source_ids)
        self.assertIn("dreamco-sandbox-experiment-results", source_ids)
        for lane in self.curriculum["model_lane_learning_map"]["lanes"]:
            self.assertTrue(set(lane["primary_domains"] + lane["supporting_domains"]).issubset(domain_ids))
            self.assertTrue(set(lane["eligible_source_family_ids"]).issubset(source_ids))
            self.assertEqual(lane["training_status"], "curriculum_route_defined_not_training_evidence")

    def test_human_ai_robot_task_map_has_distinct_roles_and_collaboration_patterns(self):
        taxonomy = self.curriculum["human_ai_robot_capability_taxonomy"]
        self.assertEqual({row["id"] for row in taxonomy["actors"]}, {"human", "ai", "robot"})
        self.assertGreaterEqual(len(taxonomy["collaboration_patterns"]), 3)
        self.assertTrue(taxonomy["assignment_rules"])
        human = next(row for row in taxonomy["actors"] if row["id"] == "human")
        self.assertTrue(any("accountability" in item for item in human["strengths"]))

    def test_generated_learning_map_preserves_65_lanes_and_human_ai_robot_taxonomy(self):
        result = build(
            self.profiles,
            {},
            {},
            {"occupations": [], "inventory": {}},
            {},
            self.curriculum,
            {},
            {},
            {},
        )
        self.assertEqual(result["coverage"]["model_lanes"], 65)
        self.assertEqual(result["coverage"]["human_ai_robot_actor_categories"], 3)
        self.assertEqual(len(result["model_lane_learning_map"]["lanes"]), 65)
        self.assertEqual(
            result["university_curriculum"]["human_ai_robot_capability_taxonomy"]["schema"],
            "dreamco.human_ai_robot_work_map.v1",
        )
        self.assertEqual(
            result["university_curriculum"]["model_lane_learning_map"]["schema"],
            "dreamco.masterbot_65_learning_map.v1",
        )


if __name__ == "__main__":
    unittest.main()
