import tempfile
import unittest
from pathlib import Path

from tools.masterbot_routing_audit import classify, load


class RoutingAuditTests(unittest.TestCase):
    def setUp(self):
        self.names = load()

    def classify_payload(self, payload, relative="bots/sample.json"):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.json"
            path.write_text(payload)
            return classify(path, Path(relative), self.names)

    def test_unknown_owner_is_not_routable_even_with_matching_path(self):
        row = self.classify_payload(
            '{"division":"invalid"}', "bots/DreamFinance/sample.json"
        )
        self.assertEqual(row["status"], "review")
        self.assertIsNone(row["explicit_division"])

    def test_valid_owner_is_routable(self):
        row = self.classify_payload('{"division":"DreamFinance"}')
        self.assertEqual(row["status"], "routable")
        self.assertEqual(row["explicit_division"], "DreamFinance")

    def test_inconsistent_explicit_or_path_hints_require_review(self):
        self.assertEqual(
            self.classify_payload(
                '{"division":"DreamFinance","masterBot":"DreamScience"}'
            )["status"],
            "review",
        )
        self.assertEqual(
            self.classify_payload(
                '{"division":"DreamFinance"}', "bots/DreamScience/sample.json"
            )["status"],
            "review",
        )

    def test_invalid_duplicate_and_unknown_are_not_positive_evidence(self):
        for payload in (
            "{",
            '{"division":"DreamFinance","division":"DreamScience"}',
            '{"division":42}',
        ):
            self.assertEqual(self.classify_payload(payload)["status"], "review")
        self.assertEqual(self.classify_payload("{}")["status"], "unclassified")

    def test_hint_is_candidate_only_without_explicit_evidence(self):
        row = self.classify_payload("{}", "bots/DreamFinance/sample.json")
        self.assertEqual(row["status"], "routable")
        self.assertIsNone(row["explicit_division"])
