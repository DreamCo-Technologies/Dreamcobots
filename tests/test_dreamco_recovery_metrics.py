import unittest
from unittest.mock import patch

from scripts.dreamco_recovery_metrics import (
    check_state,
    collect,
    summarize_business_evidence,
    summarize_model_evidence,
)


class FakeGitHub:
    def __init__(self, payload):
        self.payload = payload

    def get(self, path):
        if path.endswith("/status"):
            return {
                "state": self.payload.get("combined_state", "pending"),
                "statuses": self.payload.get("statuses", []),
            }
        return self.payload


class RecoveryCheckStateTests(unittest.TestCase):
    def test_missing_checks_are_not_passed(self):
        state, counts = check_state(FakeGitHub({"check_runs": []}), "owner/repo", "abc")
        self.assertEqual(state, "no_check_runs")
        self.assertEqual(counts, {})

    def test_pending_checks_remain_pending(self):
        state, _ = check_state(
            FakeGitHub({"check_runs": [{"status": "in_progress", "conclusion": None}]}),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_pending")

    def test_failed_check_is_failure(self):
        state, _ = check_state(
            FakeGitHub(
                {"check_runs": [{"status": "completed", "conclusion": "failure"}]}
            ),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_failing")

    def test_action_required_is_a_distinct_non_passing_check_state(self):
        state, counts = check_state(
            FakeGitHub(
                {
                    "check_runs": [
                        {"status": "completed", "conclusion": "success"},
                        {"status": "completed", "conclusion": "action_required"},
                    ]
                }
            ),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_action_required")
        self.assertEqual(counts, {"success": 1, "action_required": 1})

    def test_actual_failure_is_not_hidden_by_action_required(self):
        state, counts = check_state(
            FakeGitHub(
                {
                    "check_runs": [
                        {"status": "completed", "conclusion": "action_required"},
                        {"status": "completed", "conclusion": "failure"},
                    ]
                }
            ),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_failing")
        self.assertEqual(counts, {"action_required": 1, "failure": 1})

    def test_inventory_counts_prs_requiring_action_separately(self):
        class InventoryGitHub(FakeGitHub):
            def pages(self, path):
                if path.endswith("/pulls?state=open"):
                    return [
                        {
                            "number": 42,
                            "title": "Review branch",
                            "html_url": "https://github.com/owner/repo/pull/42",
                            "draft": False,
                            "head": {"sha": "abc", "ref": "review"},
                            "base": {"ref": "main"},
                            "updated_at": "2026-12-28T00:00:00Z",
                        }
                    ]
                return []

            def get(self, path):
                if path == "/repos/owner/repo":
                    return {
                        "default_branch": "main",
                        "private": False,
                        "visibility": "public",
                    }
                if "/actions/runs?" in path:
                    return {"workflow_runs": [], "total_count": 0}
                return super().get(path)

        api = InventoryGitHub(
            {"check_runs": [{"status": "completed", "conclusion": "action_required"}]}
        )
        with (
            patch("scripts.dreamco_recovery_metrics.REPOSITORIES", ("owner/repo",)),
            patch(
                "scripts.dreamco_recovery_metrics.read_repository_json", return_value={}
            ),
            patch(
                "scripts.dreamco_recovery_metrics.read_masterbot_architecture_approval",
                return_value={},
            ),
        ):
            report = collect(api)
        summary = report["summary"]
        coordination = report["coding_agent_coordination"]
        self.assertEqual(
            coordination["schema"], "dreamco.coding_agent_coordination_summary.v1"
        )
        self.assertEqual(coordination["source"], "local_owner_reviewed_ledger_only")
        self.assertFalse(coordination["live_github_verified"])
        self.assertFalse(coordination["execution_authorized"])
        self.assertNotIn("assignments", coordination)
        self.assertEqual(summary["checks_action_required"], 1)
        self.assertEqual(summary["checks_failing"], 0)
        self.assertEqual(summary["checks_completed_successfully_review_required"], 0)
        self.assertEqual(summary["merge_ready"], 0)
        self.assertEqual(
            report["repositories"][0]["pull_requests"][0]["readiness"],
            "checks_action_required",
        )

    def test_neutral_is_not_a_pass(self):
        state, _ = check_state(
            FakeGitHub(
                {"check_runs": [{"status": "completed", "conclusion": "neutral"}]}
            ),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_failing")

    def test_skipped_is_not_a_pass(self):
        state, _ = check_state(
            FakeGitHub(
                {"check_runs": [{"status": "completed", "conclusion": "skipped"}]}
            ),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_failing")

    def test_legacy_commit_status_failure_is_not_ignored(self):
        state, _ = check_state(
            FakeGitHub(
                {
                    "check_runs": [{"status": "completed", "conclusion": "success"}],
                    "combined_state": "failure",
                    "statuses": [{"state": "failure"}],
                }
            ),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_failing")

    def test_legacy_commit_status_success_is_counted(self):
        state, counts = check_state(
            FakeGitHub(
                {
                    "check_runs": [],
                    "combined_state": "success",
                    "statuses": [{"state": "success"}],
                }
            ),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_completed_successfully_review_required")
        self.assertEqual(counts["commit_status:success"], 1)

    def test_model_evidence_keeps_specs_separate_from_training(self):
        summary = summarize_model_evidence(
            {
                "masterbot_models": [
                    {
                        "model_status": "SPECIFIED_NOT_TRAINED",
                        "parameter_count_target": 54342144,
                        "artifacts": {
                            "status": "PLANNED_PATHS_NOT_CREATED",
                            "training_receipt": "training/training_receipt.json",
                        },
                    }
                ]
            },
            {
                "domains": [
                    {
                        "model_status": "SPECIFIED_NOT_TRAINED",
                        "parameter_count_target": 54342144,
                        "artifacts": {
                            "status": "PLANNED_PATHS_NOT_CREATED",
                            "training_receipt": "training/training_receipt.json",
                        },
                    }
                ]
            },
            {
                "status": "OWNER_APPROVED_CANONICAL_MASTERBOT_ARCHITECTURE",
                "parameter_count_target_currently_registered": 54342144,
                "training_execution_allowed": False,
            },
            {
                "summary": {
                    "trained_weight_artifacts": 0,
                    "production_ready_divisions": 0,
                },
                "global_gates": [{"passed": False}, {"passed": False}],
            },
            {"evidence": []},
            {
                "pr_number": 20057,
                "pr_state": "open",
                "resolution_status": "OWNER_APPROVED",
                "approved_parameter_target": 54342144,
                "training_authorized": False,
            },
        )
        self.assertEqual(summary["total_independent_targets"], 2)
        self.assertEqual(summary["specified_not_trained"], 2)
        self.assertEqual(summary["masterbot_parameter_targets"], {"54342144": 1})
        self.assertEqual(summary["domain_parameter_targets"], {"54342144": 1})
        self.assertEqual(summary["planned_artifact_roots_not_created"], 2)
        self.assertEqual(summary["trained_weight_artifacts"], 0)
        self.assertFalse(summary["training_execution_allowed"])
        self.assertEqual(summary["connection_evidence_records"], 0)
        self.assertEqual(summary["runtime_verified_connections"], 0)
        self.assertEqual(summary["sandbox_verified_connections"], 0)
        self.assertFalse(summary["architecture_registry_conflict"])
        self.assertEqual(summary["owner_approved_masterbot_parameter_target"], 54342144)
        self.assertEqual(summary["architecture_approval_pr_number"], 20057)

    def test_business_and_revenue_catalogs_are_not_live_revenue(self):
        summary = summarize_business_evidence(
            {
                "summary": {
                    "profiles_routed": 1051,
                    "referenced_resource_hosts": 1188,
                    "verified_live_resource_hosts": 0,
                    "model_benchmark_targets": 500,
                    "production_ready_divisions": 0,
                }
            },
            {
                "bots": [
                    {"state": "tests_in_progress", "live_checkout_allowed": False},
                    {"state": "tests_in_progress", "live_checkout_allowed": False},
                ]
            },
        )
        self.assertEqual(summary["revenue_readiness_bot_count"], 2)
        self.assertEqual(summary["live_enabled_revenue_bots"], 0)
        self.assertEqual(summary["verified_live_resource_hosts"], 0)
        self.assertIsNone(summary["event_runtime_evidence_records"])

    def _summary_for_registered_target(self, registered_target):
        return summarize_model_evidence(
            {
                "masterbot_models": [
                    {
                        "model_status": "SPECIFIED_NOT_TRAINED",
                        "parameter_count_target": registered_target,
                        "artifacts": {"status": "PLANNED_PATHS_NOT_CREATED"},
                    }
                ]
            },
            {"domains": []},
            {
                "status": "RESOLVED",
                "parameter_count_target": 54342144,
                "training_execution_allowed": False,
            },
            {"summary": {}, "global_gates": []},
            {"evidence": []},
            {
                "pr_number": None,
                "pr_state": "recorded_on_main",
                "decision_id": "APR-022",
                "resolution_status": "OWNER_APPROVED",
                "approved_parameter_target": 54342144,
                "training_authorized": False,
            },
        )

    def test_owner_approved_architecture_mismatch_is_visible(self):
        summary = self._summary_for_registered_target(45038208)
        self.assertTrue(summary["architecture_registry_conflict"])
        self.assertEqual(summary["owner_approved_masterbot_parameter_target"], 54342144)
        self.assertFalse(summary["architecture_approval_training_authorized"])

    def test_registry_matching_apr022_reports_no_conflict(self):
        summary = self._summary_for_registered_target(54342144)
        self.assertFalse(summary["architecture_registry_conflict"])
        self.assertEqual(summary["architecture_approval_pr_state"], "recorded_on_main")

    def test_success_still_requires_review(self):
        state, _ = check_state(
            FakeGitHub(
                {"check_runs": [{"status": "completed", "conclusion": "success"}]}
            ),
            "owner/repo",
            "abc",
        )
        self.assertEqual(state, "checks_completed_successfully_review_required")


if __name__ == "__main__":
    unittest.main()
