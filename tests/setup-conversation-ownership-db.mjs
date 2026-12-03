import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import pg from "pg";

const connectionString = process.env.DATABASE_URL;
if (!connectionString) throw new Error("DATABASE_URL is required for the conversation ownership integration test");

const pool = new pg.Pool({ connectionString });
const client = await pool.connect();
try {
  await client.query("BEGIN");
  await client.query(`
    CREATE TABLE IF NOT EXISTS conversations (
      id SERIAL PRIMARY KEY,
      title TEXT NOT NULL,
      created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
  `);
  await client.query(`
    CREATE TABLE IF NOT EXISTS messages (
      id SERIAL PRIMARY KEY,
      conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
      role TEXT NOT NULL,
      content TEXT NOT NULL,
      created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
  `);

  const legacy = await client.query(
    "INSERT INTO conversations (title) VALUES ($1) RETURNING id",
    ["legacy conversation migration fixture"],
  );
  const migration = await readFile(new URL("../migrations/0004_conversation_ownership.sql", import.meta.url), "utf8");
  await client.query(migration);

  const migrated = await client.query(
    "SELECT owner_id FROM conversations WHERE id = $1",
    [legacy.rows[0].id],
  );
  assert.equal(migrated.rows[0]?.owner_id, "legacy_quarantine", "legacy ownerless data must be quarantined");
  await client.query("COMMIT");
  console.log("Conversation schema provisioned; legacy ownerless row quarantined by migration 0004.");
} catch (error) {
  await client.query("ROLLBACK").catch(() => undefined);
  throw error;
} finally {
  client.release();
  await pool.end();
}
