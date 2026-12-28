import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from buddy.learning import daily_distillation_measurements as measurements


class BuddyTrustedDailyDistillationWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workflow = Path(
            ".github/workflows/buddy-trusted-daily-distillation.yml"
        ).read_text(encoding="utf-8")

    def test_job_sets_repository_root_on_python_path(self):
        self.assertIn("PYTHONPATH: ${{ github.workspace }}", self.workflow)

    def test_project_modules_are_invoked_with_repository_root_on_python_path(self):
        for command in (
            "python -m tools.dreamco_portfolio_scan",
            "python -m tools.dreamco_portfolio_source_scan",
            "python -m buddy.bootcamp.portfolio_repair_intake",
            "python -m buddy.bootcamp.daily_learning_cycle",
            "python -m tools.buddy_connector_capability_audit",
            "python -m tools.dreamco_division_mastery_orchestrator",
            "python -m buddy.learning.daily_distillation_measurements",
            "python -m tools.render_buddy_training_readiness",
            "python -m buddy.bootcamp.daily_package_builder",
        ):
            with self.subTest(command=command):
                self.assertIn(command, self.workflow)

    def test_downstream_steps_do_not_cascade_after_missing_upstream_reports(self):
        self.assertIn("steps.metadata_scan.outcome == 'success'", self.workflow)
        self.assertIn("steps.source_scan.outcome == 'success'", self.workflow)
        self.assertIn("steps.package_builder_full.outcome == 'success'", self.workflow)

    def test_selected_package_request_runs_only_after_selected_package_build(self):
        selected = self.workflow.split("id: package_builder_selected", 1)[1].split(
            "id: package_run_request", 1
        )[0]
        request = self.workflow.split("id: package_run_request", 1)[1].split(
            "name: Publish daily repository", 1
        )[0]
        self.assertIn(
            "if: github.event_name == 'workflow_dispatch' && inputs.run_mode == 'prepare_package_run'",
            selected,
        )
        self.assertNotIn("steps.package_builder_selected.outcome", selected)
        self.assertIn("steps.package_builder_selected.outcome == 'success'", request)

    def test_readiness_report_waits_for_its_required_inputs(self):
        readiness = self.workflow.split("id: training_readiness_report", 1)[1].split(
            "id: package_builder_full", 1
        )[0]
        self.assertIn("steps.training_plan.outcome == 'success'", readiness)
        self.assertIn("steps.distillation_rollup.outcome == 'success'", readiness)

    def test_real_registry_has_distinct_parameter_targets_and_rejects_wrong_family(
        self,
    ):
        registry_path = Path("config/model-fleet-120-registry.json")
        targets = measurements.load_targets(registry_path)
        self.assertEqual(
            sum(row["parameter_count_target"] == 54_342_144 for row in targets), 65
        )
        self.assertEqual(
            sum(row["parameter_count_target"] == 45_038_208 for row in targets), 55
        )
        registry = json.loads(registry_path.read_text())
        registry["masterbot_models"][0]["parameter_count_target"] = 45_038_208
        with tempfile.TemporaryDirectory() as tmp:
            wrong = Path(tmp) / "fleet.json"
            wrong.write_text(json.dumps(registry))
            with self.assertRaisesRegex(ValueError, "family-specific"):
                measurements.load_targets(wrong)

    def test_rollup_dispatches_per_model_parameter_target_and_blocks_wrong_class(self):
        registry_path = Path("config/model-fleet-120-registry.json")
        targets = measurements.load_targets(registry_path)
        master = next(row for row in targets if row["model_class"] == "masterbot")
        domain = next(row for row in targets if row["model_class"] == "domain")
        events = [
            {
                "event_id": "master",
                "model_id": master["model_id"],
                "model_class": "masterbot",
                "category": "full_weight_update_completed",
            },
            {
                "event_id": "domain",
                "model_id": domain["model_id"],
                "model_class": "domain",
                "category": "full_weight_update_completed",
            },
            {
                "event_id": "wrong",
                "model_id": master["model_id"],
                "model_class": "domain",
                "category": "full_weight_update_completed",
            },
        ]
        with tempfile.TemporaryDirectory() as tmp:
            event_path = Path(tmp) / "events.json"
            event_path.write_text(
                json.dumps({"schema": measurements.SCHEMA, "events": events})
            )
            with patch.object(
                measurements, "_verify_event", wraps=measurements._verify_event
            ) as verify:
                report = measurements.build_report(
                    registry_path, event_path, Path(tmp), "2026-12-28", key=None
                )
            self.assertEqual(
                [call.args[-1] for call in verify.call_args_list],
                [54_342_144, 45_038_208],
            )
            summary = report["fleet"]["full_weight_update_completed"]
            self.assertEqual(summary["passed_targets"], 0)
            self.assertEqual(summary["blocked_targets"], 1)
            self.assertEqual(summary["failed_targets"], 1)

    def test_distillation_signing_key_remains_required_without_fallback(self):
        self.assertIn("BUDDY_DISTILLATION_EVIDENCE_HMAC_KEY", self.workflow)
        self.assertIn("no fallback key is generated", self.workflow)
        self.assertIn(
            'if [ -z "$BUDDY_DISTILLATION_EVIDENCE_HMAC_KEY" ]',
            self.workflow,
        )
        self.assertIn('DISTILLATION_OUTCOME" != "success"', self.workflow)


if __name__ == "__main__":
    unittest.main()
