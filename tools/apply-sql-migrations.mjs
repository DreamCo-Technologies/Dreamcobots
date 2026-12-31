import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import pg from "pg";
import { optionalCacheExtension, shouldSkipOptionalCacheMigration } from "./sql-migration-extension-policy.mjs";

async function main() {
  if (!process.env.DATABASE_URL) {
    console.log("DATABASE_URL is not configured; SQL migrations were not run.");
    return;
  }

  const pool = new pg.Pool({ connectionString: process.env.DATABASE_URL });
  const migrationsDir = resolve(process.cwd(), "migrations");
  const files = readdirSync(migrationsDir)
    .filter((name) => /^\d+_[a-z0-9_-]+\.sql$/i.test(name))
    .sort();

  const client = await pool.connect();
  try {
    await client.query("SELECT pg_advisory_lock(20261128, 3)");
    await client.query(`
      CREATE TABLE IF NOT EXISTS dreamco_schema_migrations (
        name TEXT PRIMARY KEY,
        checksum TEXT NOT NULL,
        applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
      )
    `);

    for (const name of files) {
      const contents = readFileSync(join(migrationsDir, name), "utf8");
      const checksum = createHash("sha256").update(contents).digest("hex");
      const existing = await client.query(
        "SELECT checksum FROM dreamco_schema_migrations WHERE name = $1",
        [name],
      );
      if (existing.rows[0]) {
        if (existing.rows[0].checksum !== checksum) {
          throw new Error(`Applied migration checksum changed: ${name}`);
        }
        continue;
      }

      const extensionMarker = optionalCacheExtension(name, contents);
      if (extensionMarker) {
        const availability = await client.query(
          "SELECT EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = $1) AS available",
          [extensionMarker],
        );
        if (shouldSkipOptionalCacheMigration(availability.rows[0]?.available, process.env.BUDDY_CACHE_POSTGRES_DSN)) {
          console.log(`Skipped optional SQL migration (requires unavailable extension "vector"): ${name}`);
          continue;
        }
      }

      await client.query("BEGIN");
      try {
        await client.query(contents);
        await client.query(
          "INSERT INTO dreamco_schema_migrations (name, checksum) VALUES ($1, $2)",
          [name, checksum],
        );
        await client.query("COMMIT");
        console.log(`Applied SQL migration: ${name}`);
      } catch (error) {
        await client.query("ROLLBACK").catch(() => undefined);
        throw error;
      }
    }
  } finally {
    await client.query("SELECT pg_advisory_unlock(20261128, 3)").catch(() => undefined);
    client.release();
    await pool.end();
  }
}

main().catch((error) => {
  console.error("SQL migration runner failed:", error instanceof Error ? error.message : "unknown error");
  process.exitCode = 1;
});
