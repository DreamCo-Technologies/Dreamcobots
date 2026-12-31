"""Exercise the actual daily rollup summary shell step with large reports."""

import json
import os
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path


class DailySummaryWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.workflow = Path(
            ".github/workflows/buddy-trusted-daily-distillation.yml"
        ).read_text(encoding="utf-8")

    def test_daily_summary_is_bounded_and_keeps_full_artifacts(self):
        step = self.workflow.split("- name: Publish daily repository", 1)[1].split(
            "- name: Upload trusted daily distillation", 1
        )[0]
        script = textwrap.dedent(step.split("run: |\n", 1)[1])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reports = (
                "reports/DREAMCO_PORTFOLIO_HEALTH.md",
                "reports/DREAMCO_PORTFOLIO_SOURCE_FINDINGS.md",
                "reports/BUDDY_CONNECTOR_CAPABILITY_AUDIT.md",
                "reports/BUDDY_120_TRAINING_READINESS.md",
                "reports/BUDDY_DAILY_LEARNING_CYCLE.md",
                "artifacts/buddy-daily-bootcamp/BUDDY_DAILY_BOOTCAMP.md",
            )
            before = {}
            for i, name in enumerate(reports):
                if i == 3:
                    continue  # readiness report genuinely unavailable
                file = root / name
                file.parent.mkdir(parents=True, exist_ok=True)
                raw = (
                    f"# Report {i}\n" + "α" * 180_000 + "\nEND OF FULL EVIDENCE\n"
                ).encode()
                file.write_bytes(raw)
                before[file] = raw
            fleet = {
                stream: {
                    "passed_targets": 1,
                    "denominator": 120,
                    "failed_targets": 2,
                    "blocked_targets": 3,
                    "unknown_targets": 114,
                }
                for stream in (
                    "study_learning_completed",
                    "coding_exercise_completed",
                    "full_weight_update_completed",
                    "image_distillation_completed",
                )
            }
            (root / "artifacts/daily-distillation-report.json").write_text(
                json.dumps({"fleet": fleet}), encoding="utf-8"
            )
            summary = root / "summary.md"
            subprocess.run(
                ["bash", "-e", "-c", script],
                cwd=root,
                env={
                    **os.environ,
                    "PYTHONPATH": str(Path.cwd()),
                    "GITHUB_STEP_SUMMARY": str(summary),
                },
                check=True,
                timeout=10,
            )
            output = summary.read_bytes()
            self.assertLess(len(output), 1024 * 1024)
            text = output.decode("utf-8")
            self.assertIn("Full report retained in workflow artifact", text)
            self.assertIn("not produced", text)
            for stream in fleet:
                self.assertIn(
                    f"{stream}: passed 1/120; failed 2; blocked 3; unknown 114", text
                )
            for file, raw in before.items():
                self.assertEqual(file.read_bytes(), raw)


if __name__ == "__main__":
    unittest.main()
