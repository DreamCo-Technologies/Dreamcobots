"""Guardrails against launching every expensive workflow on every repository change."""

import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"


def workflow(name: str) -> str:
    return (WORKFLOWS / name).read_text(encoding="utf-8")


def trigger_block(name: str) -> str:
    return workflow(name).split("jobs:", 1)[0]


class CIWorkflowFanoutPolicyTests(unittest.TestCase):
    def test_expensive_inventory_and_maintenance_jobs_are_opt_in_or_scheduled(self):
        for name in (
            "benchmark-tracker.yml",
            "parallel-benchmark-gap-builders.yml",
            "buddy-actions-test-lab.yml",
            "keep-green.yml",
            "buddy-preventive-engineering.yml",
            "repository-system-watch.yml",
        ):
            block = trigger_block(name)
            self.assertNotIn("\n  push:", block, name)
            self.assertNotIn("\n  pull_request:", block, name)

    def test_preventive_secret_scan_is_fail_closed_and_never_prints_matches(self):
        body = (
            workflow("buddy-preventive-engineering.yml")
            .split("      - name: Detect accidental secret-like strings", 1)[1]
            .split("      - name:", 1)[0]
        )
        script = textwrap.dedent(body.split("        run: |\n", 1)[1])

        def scan(directory: Path):
            return subprocess.run(
                ["bash", "-e", "-o", "pipefail", "-c", script],
                cwd=directory,
                check=False,
                capture_output=True,
                text=True,
            )

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            # Outside a repository, a failed scan must never pass as clean.
            broken = scan(root)
            self.assertNotEqual(broken.returncode, 0)
            self.assertIn("Secret scan failed to complete", broken.stdout)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            safe = root / "tracked.txt"
            safe.write_text("ordinary content\n", encoding="utf-8")
            subprocess.run(["git", "add", safe.name], cwd=root, check=True)
            self.assertEqual(scan(root).returncode, 0)
            for fixture in (
                "sk-" + "A" * 24,
                "ghp_" + "B" * 24,
                "BEGIN " + "RSA" + " PRIVATE KEY",
            ):
                with self.subTest(pattern_family=fixture[:3]):
                    safe.write_text(fixture + "\n", encoding="utf-8")
                    result = scan(root)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("Potential secret material detected", result.stdout)
                    self.assertNotIn(fixture, result.stdout + result.stderr)
                    self.assertNotIn(safe.name, result.stdout + result.stderr)

    def test_run_everything_is_not_a_default_push_fanout(self):
        block = trigger_block("run-everything-now.yml")
        self.assertNotIn("\n  push:", block)
        self.assertNotIn("\n  pull_request:", block)
        # Owner-dispatched only; tests/test_run_everything_now_workflow_security.py pins the same contract.
        self.assertNotIn("schedule:", block)
        self.assertIn('default: "maximum"', block)

    def test_superbot_inventory_uses_domain_specific_paths(self):
        block = trigger_block("superbot-inventory.yml")
        self.assertNotIn("- '**'", block)
        self.assertIn("App_bots/**", block)
        self.assertIn("config/masterbot-65-registry.json", block)

    def test_500_model_workflow_is_bounded_and_benchmark_scoped(self):
        text = workflow("dreamco-unified-system.yml")
        block = trigger_block("dreamco-unified-system.yml")
        self.assertIn("cancel-in-progress: true", text)
        self.assertIn("timeout-minutes: 60", text)
        for broad in ("'config/**'", "'tools/**'", "'tests/**'", "'docs/**'"):
            self.assertNotIn(broad, block)
        self.assertIn("tools/run_500_model_benchmarks.py", block)

    def test_full_system_certification_is_limited_to_core_and_governance_changes(self):
        block = trigger_block("full-system-certification.yml")
        for broad in (
            '"tools/**"',
            '"tests/**"',
            '"config/**"',
            '"docs/**"',
            '"website/**"',
        ):
            self.assertNotIn(broad, block)
        self.assertIn("config/full-system-operational-certification.json", block)
        self.assertIn("tools/build_full_system_certification.py", block)
        self.assertNotIn(".github/workflows/full-system-certification.yml", block)

    def test_site_deployment_does_not_run_for_arbitrary_test_or_tool_changes(self):
        block = trigger_block("deploy-buddy-pages.yml")
        for broad in ('"tests/**"', '"tools/**"', '"config/**"'):
            self.assertNotIn(broad, block)
        self.assertIn('"website/**"', block)
        self.assertIn('"command-center/**"', block)

    def test_command_center_contract_is_scoped_to_command_center_sources(self):
        block = trigger_block("documentation-catalog.yml")
        self.assertNotIn("\n  pull_request:", trigger_block("command-center-index.yml"))
        self.assertIn("command-center/data/**", block)
        self.assertIn("tools/generate_command_center_data.py", block)
        self.assertNotIn('"config/**"', block)
        self.assertNotIn('".github/workflows/**"', block)

    def test_production_readiness_runs_on_governance_changes_not_every_push(self):
        block = trigger_block("production-readiness.yml")
        self.assertIn("paths:", block)
        self.assertIn('"governance/**"', block)
        self.assertIn('"config/production-readiness-contract.json"', block)

    def test_production_master_list_schedule_is_not_every_fifteen_minutes(self):
        block = trigger_block("dreamco-production-readiness.yml")
        self.assertNotIn('cron: "*/15 * * * *"', block)
        self.assertIn('cron: "17 */6 * * *"', block)

    def test_bot_readiness_builder_never_pushes_directly_to_main(self):
        text = workflow("bot-production-readiness.yml")
        self.assertIn("peter-evans/create-pull-request@v7", text)
        self.assertNotIn("git push", text)
        self.assertNotIn("git commit", text)
        self.assertIn("pull-requests: write", text)
        self.assertIn("default: review", text)

    def test_builder_issue_reconciler_never_closes_issues_automatically(self):
        script = (ROOT / "tools" / "reconcile_builder_issues.mjs").read_text(
            encoding="utf-8"
        )
        self.assertNotIn('state: "closed"', script)
        self.assertIn("This bot never closes issues", script)
        self.assertIn("linked PR is merged", script)
        self.assertIn("post-merge verification is confirmed", script)


if __name__ == "__main__":
    unittest.main()
