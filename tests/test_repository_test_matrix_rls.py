"""Repository Test Matrix provisions the non-bypass role before PostgreSQL RLS tests."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/repository-test-matrix.yml"


class RepositoryTestMatrixRlsTests(unittest.TestCase):
    def test_governed_local_tests_use_separate_admin_and_non_bypass_app_urls(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        job = text.split("  governed-local-tests:\n", 1)[1].split(
            "  conversation-owner-isolation:\n", 1
        )[0]
        self.assertIn(
            "BUDDY_RLS_TEST_ADMIN_DATABASE_URL: postgresql://postgres:postgres@", job
        )
        self.assertIn(
            "BUDDY_RLS_TEST_DATABASE_URL: postgresql://buddy_app:buddy_app@", job
        )
        self.assertNotIn(
            "BUDDY_RLS_TEST_DATABASE_URL: postgresql://postgres:postgres@", job
        )

    def test_schema_and_role_are_provisioned_before_rls_integration_tests(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        job = text.split("  governed-local-tests:\n", 1)[1].split(
            "  conversation-owner-isolation:\n", 1
        )[0]
        provision = job.index("Provision schema and least-privilege RLS test role")
        test = job.index("run: npm run test:oauth-login")
        self.assertLess(provision, test)
        self.assertIn("npm run db:push", job)
        self.assertIn("CREATE ROLE buddy_app", job)
        self.assertIn("NOBYPASSRLS", job)
        self.assertIn(
            "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO buddy_app",
            job,
        )

    def test_oauth_integration_has_local_fixture_urls_and_not_production_secrets(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        step = text.split(
            "      - name: Verify Buddy conversation RLS on PostgreSQL\n", 1
        )[1].split("      - name:", 1)[0]
        self.assertIn(
            "DATABASE_ADMIN_URL: ${{ env.BUDDY_RLS_TEST_ADMIN_DATABASE_URL }}", step
        )
        self.assertIn(
            "BUDDY_APP_DATABASE_URL: ${{ env.BUDDY_RLS_TEST_DATABASE_URL }}", step
        )
        self.assertNotIn("secrets.", step)
        self.assertNotIn("continue-on-error", step)

    def test_existing_schedule_and_manual_use_full_without_pr_fanout(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        step = text.split(
            "      - name: Run DreamCo Universal Verification Engine\n", 1
        )[1].split("      - name:", 1)[0]
        self.assertIn("VERIFY_EVENT: ${{ github.event_name }}", step)
        self.assertIn(
            'if [[ "$VERIFY_EVENT" == schedule || "$VERIFY_EVENT" == workflow_dispatch ]]',
            step,
        )
        self.assertIn(
            "node --import tsx tools/run_universal_verification.ts --full", step
        )
        self.assertIn(
            "else\n            node --import tsx tools/run_universal_verification.ts\n",
            step,
        )
        self.assertIn("tmp/dreamco-verification/", text)

    def test_owner_isolation_migrations_use_pgvector_capable_postgres(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        job = text.split("  conversation-owner-isolation:\n", 1)[1]
        self.assertIn("image: pgvector/pgvector:pg16", job)
        self.assertTrue(
            (ROOT / "migrations/20261226_buddy_semantic_cache_pgvector.sql").is_file()
        )

    def test_optional_pgvector_migration_is_skipped_when_extension_is_unavailable(self):
        runner = (ROOT / "tools/apply-sql-migrations.mjs").read_text(encoding="utf-8")
        migration = (
            ROOT / "migrations/20261226_buddy_semantic_cache_pgvector.sql"
        ).read_text(encoding="utf-8")
        self.assertIn("-- dreamco:requires-extension vector", migration)
        self.assertIn("pg_available_extensions", runner)
        self.assertIn("BUDDY_CACHE_POSTGRES_DSN", runner)
        self.assertIn("optionalCacheExtension", runner)
        policy = (ROOT / "tools/sql-migration-extension-policy.mjs").read_text(
            encoding="utf-8"
        )
        self.assertIn("Unreviewed optional migration extension", policy)
        self.assertIn("Skipped optional SQL migration", runner)
        self.assertIn("VECTOR(384) NOT NULL", migration)

    def test_cache_contracts_run_after_vetted_crypto_dependency_install(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        install = text.index("Install declared Buddy OS and learning test dependencies")
        cache = text.index("Verify tenant-isolated cache and encryption contracts")
        self.assertLess(install, cache)
        install_step = text[install:cache]
        self.assertIn("-r requirements-buddy-os.txt", install_step)
        requirements = (ROOT / "requirements-buddy-os.txt").read_text(encoding="utf-8")
        self.assertIn("cryptography>=50.0.0,<51", requirements)
        step = text[cache:].split("      - name:", 1)[0]
        for module in (
            "tests.test_buddy_semantic_cache",
            "tests.test_buddy_cache_crypto",
            "tests.test_buddy_cache_backends",
            "tests.test_buddy_cache_fastapi",
            "tests.test_buddy_cache_embeddings",
            "tests.test_buddy_model_provider_runtime",
        ):
            self.assertIn(module, step)
        self.assertNotIn("continue-on-error", step)
        self.assertNotIn("if:", step)

    def test_static_workflow_contract_is_executed_in_ci(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn(
            "python -m unittest tests.test_repository_test_matrix_rls -v", text
        )


if __name__ == "__main__":
    unittest.main()
