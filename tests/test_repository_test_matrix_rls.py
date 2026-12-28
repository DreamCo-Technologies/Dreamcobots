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

    def test_static_workflow_contract_is_executed_in_ci(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn(
            "python -m unittest tests.test_repository_test_matrix_rls -v", text
        )


if __name__ == "__main__":
    unittest.main()
