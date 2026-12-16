from __future__ import annotations

import unittest

from tools.branch_conflict_team import classify_pr, protected_path


class SafePRRefreshTests(unittest.TestCase):
    def setUp(self):
        self.pr = {
            "number": 7,
            "state": "open",
            "base": {"ref": "main", "repo": {"full_name": "DreamCo-Technologies/Dreamcobots"}},
            "head": {"ref": "feature/test", "sha": "a" * 40, "repo": {"full_name": "DreamCo-Technologies/Dreamcobots"}},
            "mergeable": True,
            "mergeable_state": "behind",
        }

    def test_safe_same_repo_behind_pr_is_eligible(self):
        self.assertEqual(classify_pr(self.pr, ["src/app.py"], 3)[0], "SAFE_TO_UPDATE_BRANCH")

    def test_fork_is_never_updated(self):
        pr = {**self.pr, "head": {**self.pr["head"], "repo": {"full_name": "someone/fork"}}}
        self.assertEqual(classify_pr(pr, ["src/app.py"], 3)[0], "SKIP_FORK")

    def test_protected_paths_require_human_review(self):
        self.assertEqual(classify_pr(self.pr, [".github/workflows/release.yml"], 3)[0], "SKIP_PROTECTED_PATH")
        self.assertTrue(protected_path("config/model-fleet-120-registry.json"))

    def test_conflict_or_unknown_mergeability_is_not_updated(self):
        pr = {**self.pr, "mergeable": False, "mergeable_state": "dirty"}
        self.assertEqual(classify_pr(pr, ["src/app.py"], 3)[0], "HUMAN_REVIEW_REQUIRED")

    def test_current_pr_is_not_updated(self):
        self.assertEqual(classify_pr(self.pr, ["src/app.py"], 0)[0], "CURRENT_WITH_MAIN")

    def test_non_main_base_is_not_updated(self):
        pr = {**self.pr, "base": {**self.pr["base"], "ref": "release"}}
        self.assertEqual(classify_pr(pr, ["src/app.py"], 3)[0], "SKIP_NON_MAIN_BASE")


if __name__ == "__main__":
    unittest.main()
