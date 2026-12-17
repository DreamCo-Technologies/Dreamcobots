import assert from "node:assert/strict";
import fs from "node:fs";
import pg from "pg";

const connectionString = process.env.DATABASE_URL;
if (!connectionString) throw new Error("DATABASE_URL is required for the Gmail migration integration test");
const pool = new pg.Pool({ connectionString, max: 2 });
const ownerA = "oauth_" + "a".repeat(48);
const ownerB = "oauth_" + "b".repeat(48);

try {
  const client = await pool.connect();
  try {
    await client.query(fs.readFileSync("migrations/20261217_buddy_gmail_oauth_pubsub.sql", "utf8"));
    const rls = await client.query(
      "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = ANY($1::text[])",
      [["gmail_connections", "gmail_pubsub_events", "gmail_triage_results"]],
    );
    assert.equal(rls.rows.length, 3);
    for (const row of rls.rows) {
      assert.equal(row.relrowsecurity, true, row.relname);
      assert.equal(row.relforcerowsecurity, true, row.relname);
    }
    const policyRows = await client.query(
      "SELECT tablename, policyname FROM pg_policies WHERE tablename = ANY($1::text[])",
      [["gmail_connections", "gmail_pubsub_events", "gmail_triage_results"]],
    );
    assert.equal(policyRows.rows.length, 3);

    await client.query("DO $$ BEGIN CREATE ROLE gmail_migration_test; EXCEPTION WHEN duplicate_object THEN NULL; END $$");
    await client.query("GRANT USAGE ON SCHEMA public TO gmail_migration_test");
    await client.query("GRANT SELECT, INSERT, UPDATE, DELETE ON gmail_connections, gmail_pubsub_events, gmail_triage_results TO gmail_migration_test");
    await client.query("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO gmail_migration_test");

    await client.query("BEGIN");
    await client.query("SET LOCAL ROLE gmail_migration_test");
    await client.query("SELECT set_config('app.owner_id', $1, true)", [ownerA]);
    await client.query(
      "INSERT INTO gmail_connections (owner_id, gmail_email, refresh_token_ciphertext, refresh_token_iv, refresh_token_tag, granted_scopes, content_consent, status) VALUES ($1,$2,'cipher','iv','tag',ARRAY['https://www.googleapis.com/auth/gmail.readonly'],true,'connected')",
      [ownerA, "owner-a@example.test"],
    );
    const hidden = await client.query("SELECT owner_id FROM gmail_connections WHERE owner_id=$1", [ownerB]);
    assert.equal(hidden.rowCount, 0, "one owner must not read another owner's connection");
    await client.query("SAVEPOINT cross_owner_insert");
    let blocked = false;
    try {
      await client.query(
        "INSERT INTO gmail_connections (owner_id, gmail_email, refresh_token_ciphertext, refresh_token_iv, refresh_token_tag, granted_scopes, content_consent, status) VALUES ($1,$2,'cipher','iv','tag',ARRAY['https://www.googleapis.com/auth/gmail.readonly'],true,'connected')",
        [ownerB, "owner-b@example.test"],
      );
    } catch (error) {
      blocked = error.code === "42501";
      await client.query("ROLLBACK TO SAVEPOINT cross_owner_insert");
    }
    assert.equal(blocked, true, "RLS must reject cross-owner inserts");
    await client.query("COMMIT");

    await client.query("BEGIN");
    await client.query("SET LOCAL ROLE gmail_migration_test");
    await client.query("SELECT set_config('app.gmail_service_role', 'gmail_pubsub_ingress', true)");
    await client.query(
      "INSERT INTO gmail_pubsub_events (owner_id, message_id, gmail_email, history_id) VALUES ($1,'message_test_1','owner-a@example.test','123')",
      [ownerA],
    );
    await client.query("COMMIT");

    await client.query("BEGIN");
    await client.query("SET LOCAL ROLE gmail_migration_test");
    await client.query("SELECT set_config('app.gmail_service_role', 'gmail_worker', true)");
    await client.query(
      "INSERT INTO gmail_triage_results (owner_id, thread_id, latest_message_id, intent, triage_ciphertext, triage_iv, triage_tag, confidence, audit_sha256) VALUES ($1,'thread_1','message_1','Action-Required','cipher','iv','tag',0.5,$2)",
      [ownerA, "c".repeat(64)],
    );
    await client.query("COMMIT");
  } finally {
    client.release();
  }
  console.log("Gmail migration schema and owner/service RLS integration checks passed.");
} finally {
  await pool.end();
}
