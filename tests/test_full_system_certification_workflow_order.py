import unittest
from pathlib import Path


class FullSystemCertificationWorkflowOrderTests(unittest.TestCase):
    def test_evidence_producers_run_before_production_verification(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/full-system-certification.yml").read_text(
            encoding="utf-8"
        )
        steps = [
            "Re-verify fleet E2E and inherit canonical sandbox evidence",
            "Run speed and accuracy benchmarks",
            "Smoke-test built production runtime",
            "Run full production verification",
        ]
        positions = [workflow.index(f"- name: {step}") for step in steps]
        self.assertEqual(positions, sorted(positions))

    def test_ops_supply_chain_gate_binds_sbom_and_grype_to_exact_checkout(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/full-system-certification.yml").read_text(
            encoding="utf-8"
        )
        install = workflow.split(
            "- name: Install pinned Syft and Grype scanners", 1
        )[1].split("- name: Generate and validate exact-checkout CycloneDX SBOM", 1)[0]
        sbom = workflow.split(
            "- name: Generate and validate exact-checkout CycloneDX SBOM", 1
        )[1].split("- name: Scan exact-checkout SBOM with Grype", 1)[0]
        grype = workflow.split(
            "- name: Scan exact-checkout SBOM with Grype", 1
        )[1].split("- name: Smoke-test built production runtime", 1)[0]
        upload = workflow.split("- name: Upload certification evidence", 1)[1]
        job_environment = workflow.split("jobs:", 1)[1].split("steps:", 1)[0]
        self.assertIn("PR_HEAD_SHA:", job_environment)
        self.assertIn("if: always()", install)
        self.assertIn("if: always()", sbom)
        self.assertIn("if: always()", grype)
        go_setup = workflow.split(
            "- uses: actions/setup-go@v6", 1
        )[1].split("- name: Install pinned Syft and Grype scanners", 1)[0]
        self.assertIn('go-version: "1.26.8"', go_setup)
        self.assertIn("syft@v1.58.0", install)
        self.assertIn("grype@v0.124.0", install)
        self.assertIn("dreamco:tested_commit_sha", sbom)
        self.assertIn("validate_sbom(sbom, checkout_sha)", sbom)
        self.assertIn("dreamco:pr_head_sha", sbom)
        self.assertNotIn("--fail-on high", grype)
        self.assertIn("blocking_count = high_count + critical_count", grype)
        self.assertIn('if result.get("result") != "passed":', grype)
        self.assertIn("grype-summary.json", grype)
        self.assertIn('"sbom_sha256": sha256_file(sbom_path)', grype)
        self.assertIn("artifacts/ops-supply-chain/**", upload)
        self.assertLess(
            workflow.index("- name: Supply-chain vulnerability gate"),
            workflow.index("- name: Smoke-test built production runtime"),
        )

    def test_fleet_e2e_generation_precedes_fleet_report_verification(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/full-system-certification.yml").read_text(
            encoding="utf-8"
        )
        self.assertLess(
            workflow.index("npm run buddy:fleet:e2e"),
            workflow.index("Run full production verification"),
        )

    def test_fleet_e2e_generator_precedes_read_only_fleet_check(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/full-system-certification.yml").read_text(
            encoding="utf-8"
        )
        generator_step = workflow.index(
            "- name: Regenerate canonical fleet end-to-end evidence"
        )
        fleet_check_step = workflow.index(
            "- name: Re-verify fleet E2E and inherit canonical sandbox evidence"
        )
        production_step = workflow.index("- name: Run full production verification")
        generator_block = workflow[generator_step:fleet_check_step]
        fleet_check_command = workflow.index(
            "npm run buddy:fleet:e2e", fleet_check_step
        )
        self.assertIn(
            "run: node --import tsx tools/run_bot_fleet_e2e.ts", generator_block
        )
        self.assertLess(generator_step, fleet_check_step)
        self.assertLess(fleet_check_command, production_step)

    def test_exact_head_receipt_is_enforced_after_receipt_generation(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/full-system-certification.yml").read_text(
            encoding="utf-8"
        )
        build = workflow.index("- name: Build full certification receipt")
        enforce = workflow.index("- name: Enforce exact-head full system certification")
        summary = workflow.index("- name: Build live-user readiness", enforce)
        build_block = workflow[build:enforce]
        enforce_block = workflow[enforce:summary]
        self.assertIn("if: always()", build_block)
        self.assertIn(
            "continue-on-error: ${{ github.event_name == 'pull_request' }}",
            build_block,
        )
        self.assertIn('receipt.get("status") == "certified"', enforce_block)
        self.assertIn(
            'receipt.get("all_declared_runtime_connections_verified") is True',
            enforce_block,
        )
        self.assertIn(
            'receipt.get("fully_operational_and_connected_claim_allowed") is True',
            enforce_block,
        )
        self.assertLess(build, enforce)
        self.assertLess(enforce, summary)

    def test_model_foundry_policy_tests_install_pyyaml(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/full-system-certification.yml").read_text(
            encoding="utf-8"
        )
        install = workflow.split("- name: Clean locked dependency install", 1)[1].split(
            "- name: Refresh generated verification contracts", 1
        )[0]
        self.assertIn(
            (
                "pip install --disable-pip-version-check "
                "-r requirements/ci-model-foundry.txt"
            ),
            install,
        )
        requirements = (root / "requirements/ci-model-foundry.txt").read_text(
            encoding="utf-8"
        )
        self.assertIn("PyYAML==6.0.4", requirements)
        self.assertIn(
            (
                "pip install --disable-pip-version-check "
                "-r requirements-reverse-engineer.txt"
            ),
            install,
        )
        reverse_requirements = (root / "requirements-reverse-engineer.txt").read_text(
            encoding="utf-8"
        )
        self.assertIn("pytest>=8,<10", reverse_requirements)
        self.assertIn(
            "python3 -m pytest -q tests/test_reverse_engineer.py",
            workflow,
        )
        self.assertLess(
            workflow.index("requirements-reverse-engineer.txt"),
            workflow.index("python3 -m pytest -q tests/test_reverse_engineer.py"),
        )

        makefile = (root / "Makefile").read_text(encoding="utf-8")
        reverse_target = makefile.split("test-reverse-engineer:", 1)[1].split(
            "\ncompile:", 1
        )[0]
        self.assertIn(
            "$(PYTHON) -m pip install -r requirements-reverse-engineer.txt",
            reverse_target,
        )

    def test_fleet_catalog_is_refreshed_after_legacy_recovery(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/full-system-certification.yml").read_text(
            encoding="utf-8"
        )
        recovery = workflow.index("- name: Recover and unify legacy bot system")
        refresh = workflow.index(
            "- name: Refresh fleet catalog after legacy bot recovery"
        )
        fleet_e2e = workflow.index(
            "- name: Regenerate canonical fleet end-to-end evidence"
        )
        production = workflow.index("- name: Run full production verification")
        block = workflow[refresh:fleet_e2e]
        self.assertIn("node --import tsx tools/generate_bot_fleet_catalog.ts", block)
        self.assertLess(recovery, refresh)
        self.assertLess(refresh, fleet_e2e)
        self.assertLess(fleet_e2e, production)

    def test_change_impact_policy_changes_trigger_full_certification(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/full-system-certification.yml").read_text(
            encoding="utf-8"
        )
        pull_request_paths = workflow.split("  pull_request:", 1)[1].split(
            "  workflow_dispatch:", 1
        )[0]
        push_paths = workflow.split("  push:", 1)[1].split("\npermissions:", 1)[0]
        required = (
            "config/change-impact-test-policy.json",
            "tests/test_change_impact_test_policy.py",
        )
        for path in required:
            self.assertIn(f'"{path}"', pull_request_paths)
            self.assertIn(f'"{path}"', push_paths)

    def test_ephemeral_database_schema_bootstrap_precedes_runtime_smoke(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/full-system-certification.yml").read_text(
            encoding="utf-8"
        )
        bootstrap = workflow.index("- name: Bootstrap ephemeral CI database schema")
        smoke = workflow.index("- name: Smoke-test built production runtime")
        block = workflow[bootstrap:smoke]
        self.assertIn("npm run db:push", block)
        self.assertIn("POSTGRES_DB: dreamco_ci", workflow)
        self.assertIn(
            (
                "DATABASE_URL: postgresql://dreamco_ci:dreamco_ci_only@localhost:5432/"
                "dreamco_ci"
            ),
            workflow,
        )
        self.assertLess(bootstrap, smoke)

    def test_certification_paths_cover_model_policy_benchmarks_and_trust(
        self,
    ):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/full-system-certification.yml").read_text(
            encoding="utf-8"
        )
        pull_request_paths = workflow.split("  pull_request:", 1)[1].split(
            "  workflow_dispatch:", 1
        )[0]
        push_paths = workflow.split("  push:", 1)[1].split("\npermissions:", 1)[0]
        required = (
            "config/system-speed-accuracy-benchmarks.json",
            "tools/run_system_speed_accuracy_benchmarks.py",
            "tests/test_system_speed_accuracy_benchmarks.py",
            "tests/buddy-model-policy.test.ts",
            "reverse_engineer/**",
            "scripts/re_inspect.py",
            "tests/test_reverse_engineer.py",
            "tests/test_re_inspect.py",
            "tests/conversation-owner-isolation.test.mjs",
            "tools/audit_trusted_code_delivery.py",
            "tests/test_trusted_code_delivery.py",
            "Makefile",
            "requirements-reverse-engineer.txt",
        )
        for path in required:
            with self.subTest(path=path):
                self.assertIn(f'"{path}"', pull_request_paths)
                self.assertIn(f'"{path}"', push_paths)


if __name__ == "__main__":
    unittest.main()
