import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.build_buddy_public_site import FORBIDDEN_PUBLIC_NAMES
from tools.generate_github_control_tower import (
    PUBLIC_REPOSITORIES,
    SCHEMA,
    main,
    public_projection,
    summarize_checks,
    summarize_reviews,
    summarize_status,
)


class ControlTowerSummaryTests(unittest.TestCase):
    def test_failure_is_not_ready(self):
        x = summarize_checks(
            [
                {"name": "unit", "status": "completed", "conclusion": "success"},
                {"name": "security", "status": "completed", "conclusion": "failure"},
            ]
        )
        self.assertEqual(x["readiness"], "checks_failing")
        self.assertEqual(x["failures"][0]["name"], "security")

    def test_pending_is_not_passing(self):
        x = summarize_checks(
            [{"name": "build", "status": "in_progress", "conclusion": None}]
        )
        self.assertEqual(x["readiness"], "checks_pending")

    def test_all_green_still_requires_review(self):
        x = summarize_checks(
            [
                {"name": "unit", "status": "completed", "conclusion": "success"},
                {"name": "lint", "status": "completed", "conclusion": "skipped"},
            ]
        )
        self.assertEqual(x["readiness"], "checks_passed_review_still_required")

    def test_no_checks_is_not_green(self):
        self.assertEqual(summarize_checks([])["readiness"], "no_check_runs")

    def test_review_summary_uses_latest_state_per_reviewer(self):
        summary = summarize_reviews(
            [
                {
                    "user": {"login": "reviewer"},
                    "state": "COMMENTED",
                    "submitted_at": "2026-01-01T00:00:00Z",
                },
                {
                    "user": {"login": "reviewer"},
                    "state": "APPROVED",
                    "submitted_at": "2026-01-02T00:00:00Z",
                },
                {
                    "user": {"login": "owner"},
                    "state": "CHANGES_REQUESTED",
                    "submitted_at": "2026-01-03T00:00:00Z",
                },
            ]
        )
        self.assertEqual(summary["reviewers"], 2)
        self.assertEqual(summary["counts"]["approved"], 1)
        self.assertEqual(summary["counts"]["changes_requested"], 1)

    def test_commit_status_contexts_are_kept(self):
        x = summarize_status(
            {
                "state": "failure",
                "statuses": [
                    {
                        "context": "build",
                        "state": "failure",
                        "target_url": "https://example.invalid",
                    }
                ],
            }
        )
        self.assertEqual(x["state"], "failure")
        self.assertEqual(x["contexts"][0]["context"], "build")

    def test_public_projection_keeps_failure_evidence_and_raw_report(self):
        legacy = "Re" + "plit"
        vendor = "I" + "BM"
        vendor_product = "Wat" + "son"
        pr_url = "https://github.com/DreamCo-Technologies/Dreamcobots/pull/21092"
        sha = "a" * 40
        raw = {
            "schema": SCHEMA,
            "summary": {"open_pull_requests": 1, "checks_failing": 1},
            "repositories": [
                {
                    "description": f"{vendor} example",
                    "pull_requests": [
                        {
                            "number": 21092,
                            "title": f"Record Buddy competitor parity and historical {legacy} recovery directive",
                            "html_url": pr_url,
                            "head_branch": f"archive/{legacy.lower()}",
                            "head_sha": sha,
                            "draft": True,
                            "checks": summarize_checks(
                                [
                                    {
                                        "name": f"{vendor_product} migration tests",
                                        "status": "completed",
                                        "conclusion": "failure",
                                    }
                                ]
                            ),
                            "commit_status": summarize_status(
                                {
                                    "state": "failure",
                                    "statuses": [
                                        {
                                            "context": f"{legacy} tests",
                                            "state": "failure",
                                            "target_url": f"https://{legacy.lower()}.invalid",
                                        }
                                    ],
                                }
                            ),
                            "detail_error": f"GET archive/{legacy.lower()}: permission denied",
                        }
                    ],
                    "workflow_runs": [
                        {
                            "id": 42,
                            "display_title": f"{legacy} recovery",
                            "conclusion": "failure",
                        }
                    ],
                }
            ],
        }
        original = copy.deepcopy(raw)
        projected = public_projection(raw)
        self.assertEqual(raw, original)
        self.assertNotRegex(json.dumps(projected), FORBIDDEN_PUBLIC_NAMES)
        self.assertEqual(projected["summary"], raw["summary"])
        self.assertEqual(len(projected["repositories"]), 1)
        row = projected["repositories"][0]["pull_requests"][0]
        self.assertEqual(
            (row["number"], row["html_url"], row["head_sha"], row["draft"]),
            (21092, pr_url, sha, True),
        )
        self.assertIn("[outside provider] recovery directive", row["title"])
        self.assertEqual(row["checks"]["readiness"], "checks_failing")
        self.assertEqual(row["checks"]["counts"], {"failure": 1})
        self.assertEqual(row["checks"]["failures"][0]["conclusion"], "failure")
        self.assertEqual(row["commit_status"]["state"], "failure")
        self.assertIsNone(row["commit_status"]["contexts"][0]["target_url"])
        self.assertIn("permission denied", row["detail_error"])
        self.assertEqual(projected["repositories"][0]["workflow_runs"][0]["id"], 42)
        self.assertEqual(
            projected["repositories"][0]["workflow_runs"][0]["conclusion"], "failure"
        )
        self.assertEqual(public_projection(projected), projected)

    def test_public_projection_does_not_silently_drop_disallowed_keys(self):
        with self.assertRaisesRegex(ValueError, "public metadata key"):
            public_projection({"Re" + "plit": 1})

    def test_writer_and_check_enforce_the_same_public_policy(self):
        raw = {
            "schema": SCHEMA,
            "summary": {"checks_failing": 1},
            "repositories": [
                {
                    "description": "History of " + "Re" + "plit",
                    "pull_requests": [
                        {
                            "number": 21092,
                            "checks": {"readiness": "checks_failing"},
                        }
                    ],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "status.json"
            with (
                patch(
                    "tools.generate_github_control_tower.build_report", return_value=raw
                ),
                patch.object(sys, "argv", ["control-tower", "--output", str(out)]),
            ):
                self.assertEqual(main(), 0)
            self.assertEqual(json.loads(out.read_text()), public_projection(raw))
            with patch.object(
                sys, "argv", ["control-tower", "--output", str(out), "--check"]
            ):
                self.assertEqual(main(), 0)
                out.write_text(json.dumps(raw), encoding="utf-8")
                self.assertEqual(main(), 1)

    def test_public_repository_allowlist_is_explicit(self):
        self.assertEqual(
            set(PUBLIC_REPOSITORIES),
            {
                "DreamCo-Technologies/Dreamcobots",
                "ireanjordan24/Dreamcobots-frontier-trust",
                "ireanjordan24/Dreamcobots-Grok-Revolutionary",
            },
        )


if __name__ == "__main__":
    unittest.main()
