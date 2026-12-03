import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { randomBytes } from "node:crypto";
import test from "node:test";

const databaseUrl = process.env.BUDDY_RLS_TEST_DATABASE_URL;

test("PostgreSQL RLS isolates conversations and messages across non-bypass OAuth owners", {
  skip: !databaseUrl,
}, async () => {
  const pg = await import("pg");
  const Pool = pg.Pool ?? pg.default?.Pool;
  assert.ok(Pool, "pg.Pool must be available to run the PostgreSQL integration test");
  const schemaName = `buddy_rls_${randomBytes(6).toString("hex")}`;
  const roleName = `buddy_rls_app_${randomBytes(6).toString("hex")}`;
  const password = randomBytes(24).toString("hex");
  const admin = new Pool({ connectionString: databaseUrl, max: 1 });
  let app;
  let roleCreated = false;
  let schemaCreated = false;

  try {
    const database = await admin.query("SELECT current_database() AS name");
    const databaseName = database.rows[0].name;
    await admin.query(`CREATE ROLE "${roleName}" LOGIN PASSWORD '${password}' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS`);
    roleCreated = true;
    await admin.query(`CREATE SCHEMA "${schemaName}"`);
    schemaCreated = true;
    await admin.query(`GRANT CONNECT ON DATABASE "${databaseName}" TO "${roleName}"`);
    await admin.query(`GRANT USAGE ON SCHEMA "${schemaName}" TO "${roleName}"`);
    await admin.query(`SET search_path TO "${schemaName}"`);

    await admin.query(`
      CREATE TABLE conversations (
        id SERIAL PRIMARY KEY,
        owner_id TEXT NOT NULL,
        title TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
      )
    `);
    await admin.query(`
      CREATE TABLE messages (
        id SERIAL PRIMARY KEY,
        conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
      )
    `);
    await admin.query("INSERT INTO conversations (owner_id, title) VALUES ('legacy_unowned', 'Legacy chat')");
    await admin.query("INSERT INTO messages (conversation_id, role, content) VALUES (1, 'assistant', 'Retained legacy message')");

    const migration = readFileSync(
      new URL("../migrations/20261203_buddy_conversation_owner_isolation.sql", import.meta.url),
      "utf8",
    );
    await admin.query(migration);
    await admin.query(`GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA "${schemaName}" TO "${roleName}"`);
    await admin.query(`GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA "${schemaName}" TO "${roleName}"`);

    app = new Pool({
      connectionString: databaseUrl,
      user: roleName,
      password,
      options: `-c search_path=${schemaName}`,
      max: 1,
    });

    const role = await app.query("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user");
    assert.equal(role.rows[0].rolsuper, false);
    assert.equal(role.rows[0].rolbypassrls, false);

    const noOwnerContext = await app.query("SELECT count(*)::int AS count FROM conversations");
    assert.equal(noOwnerContext.rows[0].count, 0);

    const ownerA = "oauth_" + "a".repeat(48);
    const ownerB = "oauth_" + "b".repeat(48);
    const ownerAConversation = await app.connect();
    let conversationId;
    try {
      await ownerAConversation.query("BEGIN");
      await ownerAConversation.query("SELECT set_config('app.owner_id', $1, true)", [ownerA]);
      const created = await ownerAConversation.query(
        "INSERT INTO conversations (owner_id, title) VALUES ($1, $2) RETURNING id",
        [ownerA, "Owner A private chat"],
      );
      conversationId = created.rows[0].id;
      await ownerAConversation.query(
        "INSERT INTO messages (conversation_id, role, content) VALUES ($1, 'user', 'private text')",
        [conversationId],
      );
      await ownerAConversation.query("COMMIT");
    } catch (error) {
      await ownerAConversation.query("ROLLBACK");
      throw error;
    } finally {
      ownerAConversation.release();
    }

    const ownerBConnection = await app.connect();
    try {
      await ownerBConnection.query("BEGIN");
      await ownerBConnection.query("SELECT set_config('app.owner_id', $1, true)", [ownerB]);
      const conversations = await ownerBConnection.query("SELECT id FROM conversations");
      const messages = await ownerBConnection.query("SELECT id FROM messages");
      assert.equal(conversations.rowCount, 0);
      assert.equal(messages.rowCount, 0);

      const deleted = await ownerBConnection.query(
        "DELETE FROM conversations WHERE id = $1 RETURNING id",
        [conversationId],
      );
      assert.equal(deleted.rowCount, 0);

      await assert.rejects(
        ownerBConnection.query(
          "INSERT INTO messages (conversation_id, role, content) VALUES ($1, 'user', 'cross-owner write')",
          [conversationId],
        ),
        (error) => error.code === "42501",
      );
      await ownerBConnection.query("ROLLBACK");
    } catch (error) {
      try { await ownerBConnection.query("ROLLBACK"); } catch {}
      throw error;
    } finally {
      ownerBConnection.release();
    }

    const ownerARead = await app.connect();
    try {
      await ownerARead.query("BEGIN");
      await ownerARead.query("SELECT set_config('app.owner_id', $1, true)", [ownerA]);
      const ownedMessages = await ownerARead.query(
        "SELECT content FROM messages WHERE conversation_id = $1",
        [conversationId],
      );
      assert.deepEqual(ownedMessages.rows.map((row) => row.content), ["private text"]);
      await ownerARead.query("COMMIT");
    } finally {
      ownerARead.release();
    }

    const legacy = await admin.query(
      `SELECT owner_id, title FROM "${schemaName}".conversations WHERE title = 'Legacy chat'`,
    );
    assert.equal(legacy.rowCount, 1);
    assert.equal(legacy.rows[0].owner_id, "legacy_unowned");
  } finally {
    if (app) await app.end();
    if (schemaCreated) await admin.query(`DROP SCHEMA "${schemaName}" CASCADE`);
    if (roleCreated) {
      await admin.query(`DROP OWNED BY "${roleName}"`);
      await admin.query(`DROP ROLE "${roleName}"`);
    }
    await admin.end();
  }
});
