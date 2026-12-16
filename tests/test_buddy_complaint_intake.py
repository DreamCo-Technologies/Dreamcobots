import unittest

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
        self.assertTrue(report["generated_at"])\n        self.assertEqual(report["bootcamp_learning_queue"]["schema"], "dreamco.buddy.portfolio_bootcamp_queue.v1")\n        self.assertFalse(report["bootcamp_learning_queue"]["tasks"][0]["training_eligible"])\n        self.assertIn("primary_masterbot_id", report["cases"][0])\n        self.assertEqual(report["case_count"], 1)
        case = report["cases"][0]
        self.assertEqual(case["failure_family"], "runtime")
        self.assertEqual(case["priority"], "P1")
        self.assertEqual(case["lifecycle"], "detected")
        self.assertFalse(case["automatic_source_mutation_allowed"])
        self.assertFalse(case["issue_closure_allowed"])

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
        report = build_report([
            self.issue(13, "API error", "api_key=supersecret123 user@example.com 555-123-4567 123-45-6789")
        ], "DreamCo-Technologies/Dreamcobots")
        serialized = str(report)
        for secret in ("supersecret123", "user@example.com", "555-123-4567", "123-45-6789"):
            self.assertNotIn(secret, serialized)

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

    def test_rejects_oversized_issue_inventory(self):
        with self.assertRaises(ValueError):
            build_report([{}] * 5001, "DreamCo-Technologies/Dreamcobots")


if __name__ == "__main__":
    unittest.main()
