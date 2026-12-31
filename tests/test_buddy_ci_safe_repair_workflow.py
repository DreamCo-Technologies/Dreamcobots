import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class BuddyCISafeRepairWorkflowTests(unittest.TestCase):
    def test_node_setup_and_npm_install_cover_every_fleet_generator_event(self):
        workflow = (ROOT / ".github/workflows/buddy-ci-safe-repair.yml").read_text(
            encoding="utf-8"
        )
        setup = workflow.index(
            "      - name: Install Node for canonical fleet regeneration"
        )
        install = workflow.index(
            "      - name: Install locked Node dependencies for fleet regeneration"
        )
        generator = workflow.index(
            "      - name: Regenerate canonical fleet end-to-end evidence after certification drift"
        )
        setup_block = workflow[setup:install]
        install_block = workflow[install:generator]
        self.assertIn("github.event_name == 'push'", setup_block)
        self.assertIn("github.event_name == 'push'", install_block)
        for workflow_name in (
            "Full System Certification",
            "DreamCo Live Dashboard",
            "Deploy Buddy Website",
        ):
            event = f"github.event.workflow_run.name == '{workflow_name}'"
            self.assertIn(event, setup_block)
            self.assertIn(event, install_block)
        self.assertIn("run: npm ci", install_block)

    def test_generator_events_match_dependency_install_events(self):
        workflow = (ROOT / ".github/workflows/buddy-ci-safe-repair.yml").read_text(
            encoding="utf-8"
        )
        generator = workflow[
            workflow.index(
                "      - name: Regenerate canonical fleet end-to-end evidence after certification drift"
            ) : workflow.index(
                "      - name: Verify repaired indexes and Buddy repair-learning tests"
            )
        ]
        self.assertIn("github.event_name == 'push'", generator)
        self.assertIn(
            "github.event.workflow_run.name == 'Full System Certification'", generator
        )

    def test_explicit_no_allowlist_block_does_not_abort_independent_safe_regeneration(
        self,
    ):
        workflow = (ROOT / ".github/workflows/buddy-ci-safe-repair.yml").read_text(
            encoding="utf-8"
        )
        repair = workflow.index(
            "      - name: Run exact allowlisted repair for a failed default-branch workflow"
        )
        continuation = workflow.index(
            "      - name: Continue only for an explicit no-allowlist block"
        )
        regenerate = workflow.index(
            "      - name: Regenerate allowlisted deterministic indexes"
        )
        repair_block = workflow[repair:continuation]
        continuation_block = workflow[continuation:regenerate]
        self.assertIn("id: safe_repair", repair_block)
        self.assertIn("continue-on-error: true", repair_block)
        self.assertIn("steps.safe_repair.outcome == 'failure'", continuation_block)
        self.assertIn(
            'result.get("status") != "NO_ALLOWLISTED_AUTOMATIC_REPAIR"',
            continuation_block,
        )
        self.assertIn('result.get("executed") is not False', continuation_block)
        self.assertLess(continuation, regenerate)

    def test_generated_audits_follow_their_final_source_inventories(self):
        workflow = (ROOT / ".github/workflows/buddy-ci-safe-repair.yml").read_text(
            encoding="utf-8"
        )
        fleet_e2e = workflow.index(
            "      - name: Regenerate canonical fleet end-to-end evidence after certification drift"
        )
        markdown_audit = workflow.index(
            "      - name: Regenerate Markdown implementation-gap audit after source inventories"
        )
        prospectus = workflow.index(
            "      - name: Regenerate file prospectus after all generated source inventories"
        )
        verify = workflow.index(
            "      - name: Verify repaired indexes and Buddy repair-learning tests"
        )
        self.assertLess(fleet_e2e, markdown_audit)
        self.assertLess(markdown_audit, prospectus)
        self.assertLess(prospectus, verify)
        self.assertIn(
            "run: python tools/audit_markdown_implementation_gaps.py --write",
            workflow[markdown_audit:prospectus],
        )
        self.assertIn(
            "run: python tools/build_file_prospectus.py", workflow[prospectus:verify]
        )

    def test_repair_runs_coalesce_by_exact_main_sha_without_changing_incident_history(
        self,
    ):
        workflow = (ROOT / ".github/workflows/buddy-ci-safe-repair.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "group: buddy-ci-safe-repair-${{ github.event.workflow_run.head_sha || github.sha }}-${{ github.event.workflow_run.name || inputs.complaint_issue_number || 'push' }}",
            workflow,
        )
        self.assertIn("cancel-in-progress: true", workflow)
        commit_step = workflow[
            workflow.index(
                "      - name: Commit and publish verified generated repairs"
            ) :
        ]
        self.assertIn("git branch --show-current", commit_step)
        self.assertNotIn('git switch -c "$REPAIR_BRANCH"', commit_step)
        incident = (
            ROOT / ".github/workflows/dreamco-ci-incident-triage.yml"
        ).read_text(encoding="utf-8")
        self.assertIn(
            "group: dreamco-ci-incident-${{ github.event.workflow_run.id || inputs.run_id }}",
            incident,
        )


if __name__ == "__main__":
    unittest.main()
