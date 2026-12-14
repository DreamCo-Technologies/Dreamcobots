"""The generated-data repair workflow publishes review-only, deterministic artifact PRs."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/refresh-generated-data-repair.yml"


class GeneratedDataRepairWorkflowTests(unittest.TestCase):
    def test_workflow_is_manual_and_refreshes_from_current_main(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("workflow_dispatch:", text)
        self.assertNotIn("    push:", text)
        self.assertIn("ref: main", text)

    def test_canonical_generators_run_before_deterministic_checks(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        for command in (
            'npx tsx tools/generate_bot_fleet_catalog.ts',
            'python3 tools/generate_buddy_bot_calculators.py',
            'node --import tsx tools/generate_buddy_fleet_quality_program.ts',
            'npx tsx tools/generate_buddy_success_program.ts',
            'python3 tools/generate_buddy_bot_calculators.py --check',
            'node --import tsx tools/generate_buddy_fleet_quality_program.ts --check',
            'npx tsx tools/generate_buddy_success_program.ts --check',
        ):
            self.assertIn(command, text)

    def test_only_review_pr_is_created_and_no_merge_or_deploy_occurs(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn('gh pr create --base main', text)
        self.assertIn('Actions token cannot create pull requests', text)
        self.assertIn('Generated review branch:', text)
        self.assertIn('Updated existing review PR', text)
        self.assertNotIn('gh pr merge', text)
        self.assertNotIn('gh workflow run', text)
        self.assertIn('never auto-merge', text)

    def test_generated_output_paths_are_staged_explicitly(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        for path in (
            'config/generated/buddy_fleet_quality_program.json',
            'config/generated/buddy_fleet_quality_program',
            'config/generated/bot_calculators.json',
            'website/data/buddy-fleet-quality-program.js',
            'reports/BUDDY_FLEET_QUALITY_PROGRAM.md',
            'config/generated/buddy_success_program.json',
            'website/data/buddy-success-program.js',
            'reports/BUDDY_SUCCESS_PROGRAM.md',
        ):
            self.assertIn(path, text)


if __name__ == "__main__":
    unittest.main()
