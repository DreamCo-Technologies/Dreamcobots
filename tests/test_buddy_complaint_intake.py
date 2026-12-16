import json
import unittest
from pathlib import Path

from tools.buddy_complaint_intake import build_report


class BuddyComplaintIntakeTests(unittest.TestCase):
    def issue(self, number, title, body="", **extra):
        return {
            "number": number, "state": "open", "title": title, "body": body,
            "html_url": f"https://github.com/DreamCo-Technologies/Dreamcobots/issues/{number}",
            **extra,
        }

    def test_detects_runtime_case_without_claiming_repair(self):
        report = build_report([self.issue(10, "[Bug] Buddy crashes", "App crashes at startup")],
                              "DreamCo-Technologies/Dreamcobots")
        self.assertTrue(report["generated_at"])
        self.assertEqual(report["bootcamp_learning_queue"]["schema"], "dreamco.buddy.portfolio_bootcamp_queue.v1")
        self.assertFalse(report["bootcamp_learning_queue"]["tasks"][0]["training_eligible"])
        self.assertIn("primary_masterbot_id", report["cases"][0])
        self.assertEqual(report["case_count"], 1)
        case = report["cases"][0]
        self.assertEqual(case["failure_family"], "runtime")
        self.assertEqual(case["priority"], "P1")
        self.assertEqual(case["lifecycle"], "detected")
        self.assertFalse(case["automatic_source_mutation_allowed"])
        self.assertFalse(case["issue_closure_allowed"])

    def test_engineering_index_uses_real_markdown_line_breaks(self):
        index = (Path(__file__).resolve().parents[1] / "BUDDY_ENGINEERING_INDEX.md").read_text(encoding="utf-8")
        self.assertNotIn("\\n", index)
        self.assertIn("| Portfolio scanner | tools/dreamco_portfolio_scan.py |", index)
        self.assertIn("## How to help efficiently", index)

    def test_deduplicates_equivalent_reports_and_keeps_all_source_links(self):
        report = build_report([
            self.issue(11, "Buddy is broken", "It does not work"),
            self.issue(12, "Buddy is broken!", "It does not work."),
        ], "DreamCo-Technologies/Dreamcobots")
        self.assertEqual(report["case_count"], 1)
        self.assertEqual(report["source_issue_count"], 2)
        self.assertEqual(report["deduplicated_count"], 1)
        self.assertEqual(report["cases"][0]["source_count"], 2)

    def test_redacts_sensitive_patterns_before_persisting(self):
        aws_sample = "AKIA" + "IOSFODNN7EXAMPLE"
        stripe_sample = "sk_" + "live_1234567890abcdefghijkl"
        slack_sample = "xoxb-" + "1234567890-abcdef"
        model_sample = "sk-" + "ant-" + "1234567890abcdefghijklmnop"
        huggingface_sample = "hf_" + "abcdefghijklmnopqrstuvwx"
        google_sample = "AIza" + "SyA1234567890abcdefghijklmnopqrstuv"
        jwt_sample = "eyJabcdefghij" + ".abcdefghij.abcdefghij"
        private_key_sample = "-----BEGIN " + "PRIVATE KEY-----" + "\\nprivate-material-not-real\\n-----END " + "PRIVATE KEY-----"
        report = build_report([
            self.issue(13, "API error",
                "api_key=supersecret123 user@example.com 555-123-4567 123-45-6789 "
                "{aws_sample} {stripe_sample} {slack_sample} {model_sample} {huggingface_sample} "
                "{google_sample} {jwt_sample} postgres://user:password@db.example.com:5432/private {private_key_sample}".format(
                    aws_sample=aws_sample, stripe_sample=stripe_sample, slack_sample=slack_sample,
                    model_sample=model_sample, huggingface_sample=huggingface_sample,
                    google_sample=google_sample, jwt_sample=jwt_sample, private_key_sample=private_key_sample,
                ))
        ], "DreamCo-Technologies/Dreamcobots")
        serialized = str(report)
        for secret in (
            "supersecret123", "user@example.com", "555-123-4567", "123-45-6789",
            aws_sample, stripe_sample, slack_sample, model_sample, huggingface_sample,
            google_sample, jwt_sample,
            "postgres://user:password@db.example.com:5432/private", "private-material-not-real",
        ):
            self.assertNotIn(secret, serialized)

    def test_all_complaint_families_route_to_the_expected_masterbots(self):
        expected = [
            (20, "GitHub Actions workflow failed", "CI workflow failed", "workflow", [41, 63]),
            (21, "API connector returns 401", "Provider authentication failed", "integration", [4, 41]),
            (22, "Security permission leak", "Unauthorized access detected", "security", [24, 56]),
            (23, "Buddy crashes on startup", "The application crashes", "runtime", [4, 19]),
            (24, "Data loss after migration", "Records were corrupted", "data", [7, 41]),
            (25, "Accessibility regression test failed", "Keyboard navigation regression", "quality", [63, 41]),
            (26, "Feature is broken", "The feature does not work", "product", [62, 41]),
            (27, "Unmapped observation", "Unexpected behavior reported", "unclassified", [62, 41]),
        ]
        for number, title, body, family, bots in expected:
            with self.subTest(family=family):
                report = build_report([self.issue(number, title, body)], "DreamCo-Technologies/Dreamcobots")
                case = report["cases"][0]
                self.assertEqual(case["failure_family"], family)
                self.assertEqual(case["primary_masterbot_id"], bots[0])
                self.assertEqual(case["collaborating_masterbot_ids"], bots[1:])

    def test_triggering_comment_is_classified_but_never_persisted(self):
        report = build_report([
            self.issue(17, "Follow-up", "Additional context", triggering_comment="API token api_key=hiddenvalue returned HTTP 401")
        ], "DreamCo-Technologies/Dreamcobots")
        serialized = json.dumps(report)
        baseline = build_report([
            self.issue(17, "Follow-up", "Additional context")
        ], "DreamCo-Technologies/Dreamcobots")
        self.assertEqual(report["cases"][0]["failure_family"], "integration")
        self.assertEqual(report["cases"][0]["case_id"], baseline["cases"][0]["case_id"])
        self.assertNotIn("hiddenvalue", serialized)
        self.assertNotIn("returned HTTP 401", serialized)

    def test_excludes_pull_requests_and_closed_issues(self):
        report = build_report([
            self.issue(14, "A bug", pull_request={"url": "https://api.github.com/pulls/14"}),
            self.issue(15, "Closed bug", state="closed"),
        ], "DreamCo-Technologies/Dreamcobots")
        self.assertEqual(report["case_count"], 0)

    def test_rejects_cross_repository_issue_url(self):
        with self.assertRaises(ValueError):
            build_report([{"number": 16, "state": "open", "title": "Bug",
                           "html_url": "https://github.com/other/repo/issues/16"}],
                         "DreamCo-Technologies/Dreamcobots")

    def test_rejects_noncanonical_issue_paths_and_url_fragments(self):
        for url in (
            "https://github.com/DreamCo-Technologies/Dreamcobots/issues/18/comments",
            "https://github.com/DreamCo-Technologies/Dreamcobots/issues/18?token=example",
            "https://github.com/DreamCo-Technologies/Dreamcobots/issues/18#discussion",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                build_report([
                    {"number": 18, "state": "open", "title": "Bug", "html_url": url}
                ], "DreamCo-Technologies/Dreamcobots")

    def test_malformed_comment_and_label_collections_fail_closed_without_crashing(self):
        issue = self.issue(28, "Unexpected behavior", "The feature behaves unexpectedly")
        issue["comments"] = None
        issue["labels"] = None
        report = build_report([issue], "DreamCo-Technologies/Dreamcobots")
        self.assertEqual(report["case_count"], 1)
        self.assertEqual(report["cases"][0]["source_issues"][0]["labels"], [])

    def test_rejects_oversized_issue_inventory(self):
        with self.assertRaises(ValueError):
            build_report([{}] * 5001, "DreamCo-Technologies/Dreamcobots")


if __name__ == "__main__":
    unittest.main()
