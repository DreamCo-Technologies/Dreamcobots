import importlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class RunEverythingNowTests(unittest.TestCase):
    def test_maximum_plan_includes_control_plane_and_dual_teacher_audits(self) -> None:
        module = importlib.import_module("tools.run_everything_now")
        steps = module.select_steps("maximum")
        commands = {name: command for name, command in steps}
        self.assertIn("control_plane_repository_and_actions_audit", commands)
        self.assertIn("dual_teacher_consent_and_receipt_tests", commands)
        self.assertIn(
            "tools/audit_dreamco_control_plane.py",
            commands["control_plane_repository_and_actions_audit"],
        )
        self.assertIn(
            "tests/test_dual_teacher_studio.py",
            commands["dual_teacher_consent_and_receipt_tests"],
        )

    def test_standard_plan_runs_certification_before_readiness_and_progress(
        self,
    ) -> None:
        module = importlib.import_module("tools.run_everything_now")
        steps = module.select_steps("standard")
        names = [name for name, _command in steps]
        required = [
            "actions_workflow_inventory",
            "actions_static_audit",
            "actions_live_audit",
            "bootcamp_coverage_audit",
            "bootcamp_contract_tests",
            "masterbot_division_readiness",
            "division_mastery_orchestrator_plan",
            "division_markdown_capability_compile",
            "division_contract_benchmark_plan",
            "training_recipe_120_generation",
            "training_recipe_120_contract_tests",
            "model_fleet_120_checkpoint_audit",
            "division_capability_contract_benchmarks",
            "production_verification",
            "full_certification",
            "live_user_readiness",
            "system_progress",
        ]
        for name in required:
            self.assertIn(name, names)
        self.assertIn("fleet_e2e", names)
        self.assertLess(names.index("bootcamp_contract_tests"), names.index("full_certification"))
        self.assertLess(names.index("training_recipe_120_generation"), names.index("training_recipe_120_contract_tests"))
        self.assertLess(names.index("training_recipe_120_contract_tests"), names.index("full_certification"))
        self.assertLess(
            names.index("production_verification"), names.index("fleet_e2e")
        )
        self.assertLess(names.index("fleet_e2e"), names.index("full_certification"))
        self.assertLess(
            names.index("full_certification"), names.index("live_user_readiness")
        )
        self.assertLess(
            names.index("live_user_readiness"), names.index("system_progress")
        )
        module.validate_plan(steps)

    def test_standard_and_maximum_modes_run_the_complete_pipeline(self) -> None:
        module = importlib.import_module("tools.run_everything_now")
        self.assertEqual(
            module.select_steps("standard"), module.select_steps("maximum")
        )

    def test_timeout_is_recorded_as_a_failure_without_aborting_the_audit(self) -> None:
        module = importlib.import_module("tools.run_everything_now")
        import subprocess

        with patch.object(
            module.subprocess, "run", side_effect=subprocess.TimeoutExpired(["slow"], 1)
        ):
            result = module.run("slow", ["slow"], timeout_seconds=1)
        self.assertEqual(result["exit_code"], 124)
        self.assertEqual(result["status"], "timed_out")
        self.assertTrue(result["timed_out"])

    def test_quick_mode_does_not_claim_full_certification(self) -> None:
        module = importlib.import_module("tools.run_everything_now")
        names = [name for name, _command in module.select_steps("quick")]
        self.assertNotIn("full_certification", names)
        self.assertNotIn("live_user_readiness", names)
        self.assertNotIn("system_progress", names)

    def test_maximum_mode_includes_every_declared_step_in_dependency_order(
        self,
    ) -> None:
        module = importlib.import_module("tools.run_everything_now")
        steps = module.select_steps("maximum")
        self.assertEqual(len(steps), len(module.MAX_STEPS))
        self.assertEqual(
            [name for name, _command in steps],
            [name for name, _command in module.MAX_STEPS],
        )
        module.validate_plan(steps)

    def test_writes_inflight_status_before_dependent_step(self) -> None:
        module = importlib.import_module("tools.run_everything_now")
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "config").mkdir()
            (root / "config" / "run-everything-now.json").write_text(
                json.dumps({"truth_rule": "test truth rule"}) + "\n",
                encoding="utf-8",
            )
            (root / "tools").mkdir()
            (root / "tools" / "noop.py").write_text("print('ok')\n", encoding="utf-8")
            (root / "tools" / "assert_snapshot.py").write_text(
                "import json\n"
                "from pathlib import Path\n"
                "status = json.loads(Path('config/generated/run-everything-now-latest.json').read_text())\n"
                "assert status['in_progress'] is True\n"
                "assert status['failed'] == 0\n"
                "assert status['completed_steps'] == 1\n"
                "assert status['pending_steps'] == 1\n"
                "assert status['results'][0]['name'] == 'first'\n"
                "print('snapshot ok')\n",
                encoding="utf-8",
            )
            steps = [
                ("first", [sys.executable, "tools/noop.py"]),
                ("second", [sys.executable, "tools/assert_snapshot.py"]),
            ]
            original = {
                "ROOT": module.ROOT,
                "CFG": module.CFG,
                "OUT": module.OUT,
                "REPORT": module.REPORT,
                "MAX_STEPS": module.MAX_STEPS,
            }
            try:
                module.ROOT = root
                module.CFG = {"truth_rule": "test truth rule"}
                module.OUT = (
                    root / "config" / "generated" / "run-everything-now-latest.json"
                )
                module.REPORT = root / "reports" / "RUN_EVERYTHING_NOW.md"
                module.MAX_STEPS = steps
                with patch.object(
                    sys, "argv", ["run_everything_now.py", "--mode", "maximum"]
                ):
                    self.assertEqual(module.main(), 0)
                final = json.loads(module.OUT.read_text(encoding="utf-8"))
                self.assertFalse(final["in_progress"])
                self.assertEqual(final["completed_steps"], 2)
                self.assertEqual(final["pending_steps"], 0)
                self.assertEqual(final["failed"], 0)
                self.assertEqual(final["passed"], 2)
            finally:
                module.ROOT = original["ROOT"]
                module.CFG = original["CFG"]
                module.OUT = original["OUT"]
                module.REPORT = original["REPORT"]
                module.MAX_STEPS = original["MAX_STEPS"]


if __name__ == "__main__":
    unittest.main()
