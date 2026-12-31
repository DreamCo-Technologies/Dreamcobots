import unittest
from pathlib import Path
from unittest.mock import patch

from tools import branch_audit


class BranchAuditTests(unittest.TestCase):
    def test_scheduled_workflow_starts_a_fresh_cycle_after_completion(self):
        workflow = (
            Path(__file__).resolve().parents[1]
            / ".github"
            / "workflows"
            / "production-readiness-registry.yml"
        ).read_text(encoding="utf-8")
        self.assertIn("d.get('completed_full_cycle') is True", workflow)
        self.assertIn("branch_audit_state_completed_", workflow)
        self.assertIn("--new-cycle", workflow)

    def test_batch_progress_and_statuses(self):
        state = {
            "branch_names": ["a", "b"],
            "branch_heads": {"a": "a" * 40, "b": "b" * 40},
            "default_branch_sha": "c" * 40,
            "inventory_complete": True,
            "results": {},
        }
        responses = [
            (
                {
                    "ahead_by": 0,
                    "behind_by": 600,
                    "head_commit": {"sha": "a" * 40},
                    "merge_base_commit": {"sha": "base"},
                },
                {},
            ),
            ({"ahead_by": 3, "behind_by": 7, "head_commit": {"sha": "b" * 40}}, {}),
        ]
        with patch.object(branch_audit, "request", side_effect=responses):
            out = branch_audit.run_batch(
                "x/y", "token", state, 2, api="https://api.test"
            )
        self.assertTrue(out["completed_full_cycle"])
        self.assertEqual(out["results"]["a"]["status"], "BEHIND_ONLY_NO_UNIQUE_COMMITS")
        self.assertEqual(out["results"]["b"]["status"], "DIVERGED_WITH_UNIQUE_WORK")
        self.assertEqual(out["pending_count"], 0)

    def test_initial_state_pins_exact_heads_and_excludes_default_branch(self):
        branches = [
            {"name": "main", "commit": {"sha": "a" * 40}},
            {"name": "feature/a", "commit": {"sha": "b" * 40}},
        ]
        state = branch_audit.initial_state("owner/repo", "c" * 40, branches, "main")
        self.assertEqual(state["schema_version"], "1.1")
        self.assertEqual(state["default_branch_sha"], "c" * 40)
        self.assertEqual(state["branch_names"], ["feature/a"])
        self.assertEqual(state["branch_heads"], {"feature/a": "b" * 40})

    def test_initial_state_rejects_duplicate_branch_names(self):
        with self.assertRaisesRegex(ValueError, "duplicate branch name"):
            branch_audit.initial_state(
                "owner/repo",
                "a" * 40,
                [
                    {"name": "feature/a", "commit": {"sha": "b" * 40}},
                    {"name": "feature/a", "commit": {"sha": "c" * 40}},
                ],
                "main",
            )

    def test_initial_state_rejects_branch_without_exact_head_sha(self):
        with self.assertRaises(ValueError):
            branch_audit.initial_state(
                "owner/repo",
                "c" * 40,
                [{"name": "feature/a", "commit": {"sha": "short"}}],
                "main",
            )

    def test_compare_uses_pinned_base_and_branch_shas(self):
        state = {
            "branch_names": ["feature/a"],
            "branch_heads": {"feature/a": "b" * 40},
            "default_branch_sha": "c" * 40,
            "results": {},
        }
        with patch.object(
            branch_audit,
            "request",
            return_value=(
                {
                    "ahead_by": 0,
                    "behind_by": 10,
                    "base_commit": {"sha": "c" * 40},
                    "head_commit": {"sha": "b" * 40},
                    "merge_base_commit": {"sha": "d" * 40},
                },
                {},
            ),
        ) as mocked:
            out = branch_audit.run_batch(
                "owner/repo", "token", state, 1, api="https://api.test"
            )
        self.assertIn("c" * 40 + "..." + "b" * 40, mocked.call_args.args[0])
        self.assertEqual(out["results"]["feature/a"]["head_sha"], "b" * 40)

    def test_capture_initial_state_requires_two_identical_branch_snapshots(self):
        branches = [
            {"name": "main", "commit": {"sha": "a" * 40}},
            {"name": "feature/a", "commit": {"sha": "b" * 40}},
        ]
        ref = {"object": {"sha": "a" * 40}}
        with (
            patch.object(branch_audit, "request", return_value=(ref, {})),
            patch.object(branch_audit, "paginate", side_effect=[branches, branches]),
        ):
            state = branch_audit.capture_initial_state(
                "owner/repo", "main", "token", api="https://api.test"
            )
        self.assertEqual(state["branch_heads"], {"feature/a": "b" * 40})

    def test_capture_initial_state_rejects_branch_inventory_drift(self):
        first = [{"name": "feature/a", "commit": {"sha": "b" * 40}}]
        second = [{"name": "feature/a", "commit": {"sha": "c" * 40}}]
        ref = {"object": {"sha": "a" * 40}}
        with (  # noqa: SIM117
            patch.object(branch_audit, "request", return_value=(ref, {})),
            patch.object(branch_audit, "paginate", side_effect=[first, second]),
        ):
            with self.assertRaisesRegex(
                RuntimeError, "changed during inventory capture"
            ):
                branch_audit.capture_initial_state(
                    "owner/repo", "main", "token", api="https://api.test"
                )

    def test_capture_initial_state_rejects_default_branch_movement(self):
        branches = [{"name": "feature/a", "commit": {"sha": "b" * 40}}]
        refs = [
            ({"object": {"sha": "a" * 40}}, {}),
            ({"object": {"sha": "d" * 40}}, {}),
            ({"object": {"sha": "d" * 40}}, {}),
        ]
        with (  # noqa: SIM117
            patch.object(branch_audit, "request", side_effect=refs),
            patch.object(branch_audit, "paginate", side_effect=[branches, branches]),
        ):
            with self.assertRaisesRegex(RuntimeError, "Default branch moved"):
                branch_audit.capture_initial_state(
                    "owner/repo", "main", "token", api="https://api.test"
                )

    def test_rate_limit_pauses_batch_without_marking_unseen_branches_failed(self):
        state = {
            "branch_names": ["a", "b", "c"],
            "branch_heads": {"a": "a" * 40, "b": "b" * 40, "c": "c" * 40},
            "default_branch_sha": "d" * 40,
            "results": {},
        }
        error = branch_audit.GitHubRateLimitError(
            "rate limited", retry_after="60", reset_at="12345"
        )
        with patch.object(branch_audit, "request", side_effect=error):
            out = branch_audit.run_batch(
                "x/y", "token", state, 3, api="https://api.test"
            )
        self.assertFalse(out["completed_full_cycle"])
        self.assertEqual(out["pending_count"], 3)
        self.assertEqual(out["processed_this_run"], 1)
        self.assertEqual(out["rate_limit_pause"]["retry_after"], "60")
        self.assertEqual(out["results"], {})

    def test_errors_remain_pending_and_never_complete(self):
        state = {
            "branch_names": ["a"],
            "branch_heads": {"a": "a" * 40},
            "default_branch_sha": "b" * 40,
            "results": {},
        }
        with patch.object(
            branch_audit, "request", side_effect=RuntimeError("rate limited")
        ):
            out = branch_audit.run_batch(
                "x/y", "token", state, 1, api="https://api.test"
            )
        self.assertFalse(out["completed_full_cycle"])
        self.assertEqual(out["pending_count"], 1)
        self.assertEqual(out["results"]["a"]["status"], "RETRY_REQUIRED")


if __name__ == "__main__":
    unittest.main()
