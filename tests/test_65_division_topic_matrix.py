from __future__ import annotations

import json
import unittest
from pathlib import Path

from tools.build_65_division_topic_matrix import build_matrix

ROOT = Path(__file__).resolve().parents[1]


class DivisionTopicMatrixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = json.loads(
            (ROOT / "config/masterbot-65-registry.json").read_text()
        )
        cls.curriculum = json.loads(
            (ROOT / "config/dreamco-100-topic-curriculum.json").read_text()
        )
        cls.matrix = build_matrix(cls.registry, cls.curriculum)

    def test_exactly_65_canonical_divisions_and_100_topics(self):
        self.assertEqual(self.matrix["counts"]["masterbots"], 65)
        self.assertEqual(self.matrix["counts"]["topics"], 100)
        self.assertEqual(len(self.matrix["division_routes"]), 65)
        self.assertEqual(len(self.matrix["topic_routes"]), 100)

    def test_committed_matrix_matches_the_generator(self):
        path = ROOT / "config/generated/65-division-100-topic-matrix.json"
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), self.matrix)

    def test_all_divisions_receive_shared_core_topics(self):
        expected = list(range(1, 33)) + list(range(91, 101))
        for division in self.matrix["division_routes"]:
            self.assertEqual(division["shared_backbone_topic_ids"], expected)

    def test_specialist_topics_have_one_proposed_primary_owner(self):
        for topic in self.matrix["topic_routes"]:
            if topic["route_type"] == "division_specialist":
                self.assertGreater(topic["proposed_primary_masterbot"]["id"], 0)
                self.assertTrue(topic["review_status"] == "OWNER_REVIEW_REQUIRED")

    def test_shared_topics_have_no_false_primary_division_owner(self):
        for topic in self.matrix["topic_routes"]:
            if topic["route_type"] == "shared_backbone":
                self.assertIsNone(topic["proposed_primary_masterbot"])
                self.assertEqual(topic["proposed_collaborators"], [])
                self.assertEqual(len(topic["shared_recipient_masterbot_ids"]), 65)

    def test_no_route_is_training_approved(self):
        self.assertEqual(self.matrix["counts"]["training_approved_routes"], 0)
        for division in self.matrix["division_routes"]:
            self.assertFalse(division["training_approved"])
        for topic in self.matrix["topic_routes"]:
            self.assertFalse(topic["training_approved"])

    def test_invalid_division_registry_fails_closed(self):
        bad = dict(self.registry)
        bad["divisions"] = self.registry["divisions"][:-1]
        with self.assertRaises(ValueError):
            build_matrix(bad, self.curriculum)

    def test_duplicate_topic_ids_fail_closed(self):
        bad = json.loads(json.dumps(self.curriculum))
        bad["topics"][1]["topic_id"] = bad["topics"][0]["topic_id"]
        with self.assertRaises(ValueError):
            build_matrix(self.registry, bad)


if __name__ == "__main__":
    unittest.main()
