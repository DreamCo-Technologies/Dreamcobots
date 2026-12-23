from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "migrations" / "20261222_buddy_profiles_alert_rules.sql"


class BuddyPlatformSchemaMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = MIGRATION.read_text(encoding="utf-8")

    def test_creates_bot_profiles_with_drizzle_columns(self):
        self.assertIn("CREATE TABLE IF NOT EXISTS bot_profiles", self.sql)
        for column in (
            "id SERIAL PRIMARY KEY",
            "slug TEXT NOT NULL UNIQUE",
            "display_name TEXT NOT NULL",
            "system_prompt TEXT NOT NULL",
            "traits JSONB NOT NULL",
            "capabilities JSONB NOT NULL",
            "bot_status TEXT NOT NULL",
            "operational_mode TEXT NOT NULL",
        ):
            with self.subTest(column=column):
                self.assertIn(column, self.sql)

    def test_creates_alert_rules_with_drizzle_columns(self):
        self.assertIn("CREATE TABLE IF NOT EXISTS alert_rules", self.sql)
        for column in (
            "name TEXT NOT NULL",
            '"trigger" TEXT NOT NULL',
            '"action" TEXT NOT NULL',
            "threshold INTEGER NOT NULL",
            "enabled BOOLEAN NOT NULL",
            "created_at TIMESTAMP NOT NULL",
        ):
            with self.subTest(column=column):
                self.assertIn(column, self.sql)

    def test_defaults_match_the_shared_drizzle_schema(self):
        for fragment in (
            "traits JSONB NOT NULL DEFAULT '{}'::jsonb",
            "is_default BOOLEAN NOT NULL DEFAULT FALSE",
            "division TEXT NOT NULL DEFAULT 'CommandCore'",
            "category TEXT NOT NULL DEFAULT 'general'",
            "tier TEXT NOT NULL DEFAULT 'free'",
            "capabilities JSONB NOT NULL DEFAULT '[]'::jsonb",
            "bot_status TEXT NOT NULL DEFAULT 'active'",
            "operational_mode TEXT NOT NULL DEFAULT 'sandbox'",
            "threshold INTEGER NOT NULL DEFAULT 5",
            "enabled BOOLEAN NOT NULL DEFAULT TRUE",
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, self.sql)
        schema = (ROOT / "shared" / "schema.ts").read_text(encoding="utf-8")
        self.assertIn('pgTable("bot_profiles"', schema)
        self.assertIn('pgTable("alert_rules"', schema)

    def test_migration_is_discovered_by_runtime_sql_migration_runner(self):
        self.assertRegex(MIGRATION.name, r"^\\d+_[a-z0-9_-]+\\.sql$")
        runner = (ROOT / "tools/apply-sql-migrations.mjs").read_text(encoding="utf-8")
        package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertIn("migrationsDir", runner)
        self.assertIn("dreamco_schema_migrations", runner)
        self.assertEqual(
            package["scripts"]["db:migrate"],
            "node tools/apply-sql-migrations.mjs",
        )

    def test_migration_uses_idempotent_table_and_index_creation(self):
        self.assertEqual(self.sql.count("CREATE TABLE IF NOT EXISTS"), 2)
        self.assertEqual(self.sql.count("CREATE INDEX IF NOT EXISTS"), 2)

    def test_indexes_support_platform_lookup_and_enabled_alerts(self):
        self.assertIn("bot_profiles_division_status_idx", self.sql)
        self.assertIn("alert_rules_enabled_idx", self.sql)


if __name__ == "__main__":
    unittest.main()
