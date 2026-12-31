import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ProductionReadinessWorkflowTests(unittest.TestCase):
    def test_pull_request_runs_inventory_but_not_strict_production_certification(self):
        workflow = (ROOT / ".github/workflows/production-readiness.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("  pull_request:", workflow)
        strict = workflow[
            workflow.index(
                "      - name: Run production contract strict gate"
            ) : workflow.index("      - name: Upload evidence report")
        ]
        self.assertIn("if: github.event_name != 'pull_request'", strict)
        self.assertIn("      - name: Explain report-only pull request result", strict)
        self.assertIn("if: github.event_name == 'pull_request'", strict)
        self.assertIn("read-only production-readiness inventory", strict)

    def test_push_and_scheduled_runs_remain_fail_closed(self):
        workflow = (ROOT / ".github/workflows/production-readiness.yml").read_text(
            encoding="utf-8"
        )
        strict = workflow[
            workflow.index(
                "      - name: Run production contract strict gate"
            ) : workflow.index("      - name: Explain report-only pull request result")
        ]
        self.assertIn("if: github.event_name != 'pull_request'", strict)
        self.assertIn("python3 tools/production_readiness_gate.py --strict", strict)
        self.assertIn("npm run production:certification", strict)

    def test_non_pr_runs_resolve_revision_bound_evidence_before_inventory(self):
        workflow = (ROOT / ".github/workflows/production-readiness.yml").read_text(
            encoding="utf-8"
        )
        resolver = workflow.index(
            "      - name: Build revision-bound production evidence manifest"
        )
        inventory = workflow.index("      - name: Run evidence inventory")
        self.assertLess(resolver, inventory)
        self.assertIn(
            "if: github.event_name != 'pull_request'", workflow[resolver:inventory]
        )
        self.assertIn("--wait-seconds 600", workflow[resolver:inventory])
        self.assertIn(
            "DREAMCO_PRODUCTION_EVIDENCE_MANIFEST=", workflow[resolver:inventory]
        )

    def test_evidence_resolver_files_trigger_push_and_pull_request_inventory(self):
        workflow = (ROOT / ".github/workflows/production-readiness.yml").read_text(
            encoding="utf-8"
        )
        push = workflow[workflow.index("  push:") : workflow.index("  pull_request:")]
        pull_request = workflow[
            workflow.index("  pull_request:") : workflow.index("  schedule:")
        ]
        for path in (
            "tools/build_production_readiness_evidence_manifest.py",
            "config/production-readiness-evidence-map.json",
            "tests/test_production_readiness_evidence_manifest.py",
            "tests/test_production_readiness_workflow.py",
        ):
            self.assertIn(path, push)
            self.assertIn(path, pull_request)

    def test_unavailable_manifest_is_uploaded_even_on_failure(self):
        workflow = (ROOT / ".github/workflows/production-readiness.yml").read_text(
            encoding="utf-8"
        )
        upload = workflow[workflow.index("      - name: Upload evidence report") :]
        self.assertIn("if: always()", upload)
        self.assertIn(
            "${{ runner.temp }}/production-readiness-area-evidence.json", upload
        )

    def test_live_api_base_url_is_a_non_secret_workflow_variable(self):
        workflow = (ROOT / ".github/workflows/production-readiness.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn(
            "DREAMCO_PRODUCTION_API_BASE_URL: ${{ vars.DREAMCO_PRODUCTION_API_BASE_URL }}",
            workflow,
        )
        self.assertIn('      - "server/index.ts"', workflow)
        self.assertIn('      - "server/openaiConfig.ts"', workflow)


if __name__ == "__main__":
    unittest.main()
