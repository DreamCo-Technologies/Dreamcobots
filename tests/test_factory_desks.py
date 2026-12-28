import json
import unittest

from tools import build_factory_desks


class FactoryDesksTests(unittest.TestCase):
    def test_projection_matches_source_and_has_no_private_records(self):
        projection = build_factory_desks.build()
        self.assertEqual(projection, json.loads(build_factory_desks.OUTPUT.read_text()))
        self.assertEqual(projection["slot_count"], 500)
        self.assertFalse(projection["live_execution_verified"])
        self.assertEqual(projection["assignment_status"], "not_published")
        self.assertNotIn("models", projection)
        self.assertNotIn("assignments", projection)
        self.assertIn("Dreamcobots", projection["repositories"])
