from __future__ import annotations

import unittest

from scripts.buddy_fleet_reconciler import (
    assess_deletion,
    build_inventory,
    reconcile,
)


MAIN_SHA = "a" * 40
MERGED_SHA = "b" * 40


class FakeGitHubApi:
    token = "test-token"
    owner = "DreamCo-Technologies"
    name = "Dreamcobots"

    def __init__(self, *, ahead=0, status="behind", second_pull_set=None):
        self.ahead = ahead
        self.status = status
        self.deleted = []
        self.compare_calls = 0
        self.pull_calls = 0
        self.second_pull_set = second_pull_set
        self._branches = [
            {"name": "main", "protected": True, "commit": {"sha": MAIN_SHA}},
            {"name": "feature/open", "protected": False, "commit": {"sha": "c" * 40}},
            {"name": "feature/merged", "protected": False, "commit": {"sha": MERGED_SHA}},
            {"name": "feature/orphan", "protected": False, "commit": {"sha": "d" * 40}},
            {"name": "release/protected", "protected": True, "commit": {"sha": "e" * 40}},
        ]
        self._pulls = [
            {"number": 10, "title": "Open work", "state": "open", "merged_at": None,
             "head": {"ref": "feature/open", "sha": "c" * 40}, "base": {"ref": "main"},
             "mergeable": False, "mergeable_state": "dirty"},
            {"number": 11, "title": "Merged work", "state": "closed", "merged_at": "2026-12-01T00:00:00Z",
             "head": {"ref": "feature/merged", "sha": MERGED_SHA}, "base": {"ref": "main"}},
        ]

    def branch(self, name):
        return next(item for item in self._branches if item["name"] == name)

    def branches(self):
        return self._branches

    def pull_requests(self):
        self.pull_calls += 1
        if self.second_pull_set is not None and self.pull_calls > 1:
            return self.second_pull_set
        return self._pulls

    def compare(self, base_sha, head_sha):
        self.compare_calls += 1
        return {"ahead_by": self.ahead, "behind_by": 3, "status": self.status}

    def delete_branch(self, name):
        self.deleted.append(name)


class BuddyFleetReconcilerTests(unittest.TestCase):
    def setUp(self):
        self.api = FakeGitHubApi()
        self.report = build_inventory(self.api.branches(), self.api.pull_requests(), "main", MAIN_SHA)

    def test_inventory_classifies_branches_without_guessing_about_orphans(self):
        rows = {row["name"]: row for row in self.report["branches"]}
        self.assertEqual(rows["main"]["classification"], "default_branch")
        self.assertEqual(rows["feature/open"]["classification"], "open_pull_request")
        self.assertEqual(rows["feature/merged"]["classification"], "merged_pr_compare_required")
        self.assertEqual(rows["feature/orphan"]["classification"], "manual_review_required")
        self.assertEqual(rows["release/protected"]["classification"], "protected_branch")
        self.assertEqual(rows["feature/open"]["open_pull_requests"][0]["mergeable"], False)

    def test_only_merged_unprotected_branch_with_zero_ahead_commits_is_eligible(self):
        safe = assess_deletion(self.api, self.report, "feature/merged")
        self.assertTrue(safe["eligible"])
        self.assertEqual(safe["ahead_by"], 0)
        self.assertFalse(assess_deletion(self.api, self.report, "feature/open")["eligible"])
        self.assertFalse(assess_deletion(self.api, self.report, "feature/orphan")["eligible"])
        self.assertFalse(assess_deletion(self.api, self.report, "main")["eligible"])

    def test_unique_commits_block_deletion(self):
        api = FakeGitHubApi(ahead=2, status="diverged")
        report = build_inventory(api.branches(), api.pull_requests(), "main", MAIN_SHA)
        assessment = assess_deletion(api, report, "feature/merged")
        self.assertFalse(assessment["eligible"])
        self.assertEqual(assessment["reason"], "branch_contains_unique_or_unverified_commits")

    def test_default_reconcile_is_read_only(self):
        report = reconcile(self.api, "main")
        self.assertEqual(report["deletion_policy"]["mode"], "READ_ONLY")
        self.assertEqual(self.api.deleted, [])
        self.assertEqual(self.api.compare_calls, 0)

    def test_apply_requires_allowlist_and_exact_main_sha(self):
        with self.assertRaises(ValueError):
            reconcile(self.api, "main", apply=True, allow_delete=["feature/merged"],
                      confirm_main_sha="wrong-sha")

    def test_apply_deletes_only_explicitly_allowed_safe_branch(self):
        report = reconcile(
            self.api, "main", apply=True,
            allow_delete=["feature/merged"], confirm_main_sha=MAIN_SHA,
        )
        self.assertEqual(report["deleted_branches"], ["feature/merged"])
        self.assertEqual(self.api.deleted, ["feature/merged"])

    def test_new_open_pr_blocks_delete_at_final_recheck(self):
        new_open_prs = self.api._pulls + [{
            "number": 12, "state": "open",
            "head": {"ref": "feature/merged", "sha": MERGED_SHA},
            "base": {"ref": "main"},
        }]
        api = FakeGitHubApi(second_pull_set=new_open_prs)
        report = reconcile(
            api, "main", apply=True,
            allow_delete=["feature/merged"], confirm_main_sha=MAIN_SHA,
        )
        self.assertEqual(report["deleted_branches"], [])
        self.assertEqual(report["deletion_errors"][0]["reason"], "open_pr_appeared_before_delete")


if __name__ == "__main__":
    unittest.main()
