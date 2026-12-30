import importlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class RunEverythingNowTests(unittest.TestCase):
    def test_standard_plan_runs_certification_before_readiness_and_progress(
        self,
    ) -> None:
        module = importlib.import_module("tools.run_everything_now")
        steps = module.select_steps("standard")
        names = [name for name, _command in steps]
        required = [
            "production_verification",
            "full_certification",
            "live_user_readiness",
            "system_progress",
        ]
        for name in required:
            self.assertIn(name, names)
        self.assertLess(
            names.index("production_verification"), names.index("full_certification")
        )
        self.assertLess(
            names.index("full_certification"), names.index("live_user_readiness")
        )
        self.assertLess(
            names.index("live_user_readiness"), names.index("system_progress")
        )
        module.validate_plan(steps)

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
        self.assertEqual(
            [name for name, _command in steps],
            [name for name, _command in module.MAX_STEPS],
        )
        module.validate_plan(steps)

    def test_daily_mode_runs_catalog_github_scan_and_readiness_dependencies(
        self,
    ) -> None:
        module = importlib.import_module("tools.run_everything_now")
        steps = module.select_steps("daily")
        names = [name for name, _command in steps]
        self.assertEqual(names, module.CFG["daily_steps"])
        for required in (
            "engineering_scan_catalog",
            "daily_reconciliation",
            "branch_health_inventory",
            "pr_continuity_audit",
            "bot_accounting",
            "connection_truth",
            "repository_connections",
            "trusted_code",
            "maximum_sandbox",
            "maximum_sandbox_runtime",
            "speed_accuracy",
            "production_verification",
            "production_smoke",
            "full_certification",
            "live_user_readiness",
            "system_progress",
        ):
            self.assertIn(required, names)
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
                "assert status['step_count'] == 2\n"
                "assert status['total_planned_steps'] == 2\n"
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
                self.assertEqual(final["step_count"], 2)
                self.assertIn("commit_sha", final)
                self.assertIn("workflow_run_id", final)
                self.assertIn("repository", final)
                self.assertEqual(final["total_planned_steps"], 2)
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

    def test_run_records_timeout_without_aborting_the_pipeline(self):
        module = importlib.import_module("tools.run_everything_now")
        with patch.object(
            module.subprocess,
            "run",
            side_effect=subprocess.TimeoutExpired(["slow"], 1, output=b"partial"),
        ):
            result = module.run("slow", ["slow"], timeout_seconds=1)
        self.assertEqual(result["exit_code"], 124)
        self.assertEqual(result["status"], "timed_out")
        self.assertTrue(result["timed_out"])
        self.assertEqual(result["timeout_seconds"], 1)
        self.assertIn("Timed out", result["stderr_tail"])

    def test_run_output_redacts_common_credentials_before_reporting(self):
        module = importlib.import_module("tools.run_everything_now")
        secrets = [
            "ghp_" + "A" * 36,
            "github_pat_" + "B" * 30,
            "AKIA" + "C" * 16,
            "sk_live_" + "D" * 24,
            "sk-" + "E" * 32,
            "Bearer " + "F" * 32,
            "PRIVATE_SENTINEL_MATERIAL",
            "G" * 40,
        ]
        # Assembled at run time so the repository secret scan does not match this fixture.
        rsa_label = "RSA PRIVATE KEY"
        source = (
            "GITHUB_TOKEN=" + secrets[0] + "\n"
            "GH_TOKEN=" + secrets[1] + "\n"
            "AWS_ACCESS_KEY_ID=" + secrets[2] + "\n"
            "STRIPE_SECRET=" + secrets[3] + "\n"
            "OPENAI_API_KEY=" + secrets[4] + "\n"
            "Authorization: " + secrets[5] + "\n"
            "AWS_SECRET_ACCESS_KEY=" + secrets[7] + "\n"
            f"-----BEGIN {rsa_label}-----\n"
            + secrets[6]
            + f"\n-----END {rsa_label}-----\n"
        )
        redacted = module.redact_output(source)
        for secret in secrets:
            self.assertNotIn(secret, redacted)
        self.assertIn("[REDACTED]", redacted)

    def test_run_redacts_captured_stdout_and_stderr(self):
        module = importlib.import_module("tools.run_everything_now")
        secret = "ghp_" + "Z" * 36
        completed = subprocess.CompletedProcess(
            ["synthetic-command"],
            0,
            stdout="GITHUB_TOKEN=" + secret,
            stderr="Authorization: Bearer " + "Y" * 32,
        )
        with patch.object(module.subprocess, "run", return_value=completed):
            result = module.run("synthetic", ["synthetic"])
        self.assertEqual(result["status"], "passed")
        self.assertNotIn(secret, result["stdout_tail"])
        self.assertNotIn("Y" * 32, result["stderr_tail"])


if __name__ == "__main__":
    unittest.main()
