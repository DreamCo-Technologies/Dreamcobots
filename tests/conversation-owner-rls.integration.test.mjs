import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { randomBytes } from "node:crypto";
import test from "node:test";

const packageJson = JSON.parse(readFileSync(new URL("../package.json", import.meta.url), "utf8"));

test("OAuth login suite loads the TypeScript runtime for RLS integration imports", () => {
  assert.match(packageJson.scripts["test:oauth-login"], /node --import tsx --test/);
});

const databaseUrl = process.env.BUDDY_RLS_TEST_DATABASE_URL;
const adminDatabaseUrl = process.env.BUDDY_RLS_TEST_ADMIN_DATABASE_URL;
test("PostgreSQL RLS isolates Buddy conversations and messages for non-bypass OAuth owners", {
  skip: !databaseUrl || !adminDatabaseUrl,
}, async () => {
  const pg = await import("pg");
  const Pool = pg.Pool ?? pg.default?.Pool;
  assert.ok(Pool, "pg.Pool must be available for the RLS integration test");

  const suffix = randomBytes(6).toString("hex");
  const schemaName = `buddy_rls_${suffix}`;
  const appRoleName = `buddy_rls_app_${suffix}`;
  const bypassRoleName = `buddy_rls_bypass_${suffix}`;
  const appPassword = randomBytes(24).toString("hex");
  const bypassPassword = randomBytes(24).toString("hex");
  assert.notEqual(
    new URL(adminDatabaseUrl).username,
    new URL(databaseUrl).username,
    "RLS test provisioning must use a distinct administrator database role",
  );
  const admin = new Pool({ connectionString: adminDatabaseUrl, max: 1 });
  let app;
  let bypass;
  let schemaCreated = false;
  let appRoleCreated = false;
  let bypassRoleCreated = false;

  try {
    const database = await admin.query("SELECT current_database() AS name");
    const databaseName = database.rows[0].name;
    await admin.query(`CREATE ROLE "${appRoleName}" LOGIN PASSWORD '${appPassword}' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS`);
    appRoleCreated = true;
    await admin.query(`CREATE ROLE "${bypassRoleName}" LOGIN PASSWORD '${bypassPassword}' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT BYPASSRLS`);
    bypassRoleCreated = true;
    await admin.query(`CREATE SCHEMA "${schemaName}"`);
    schemaCreated = true;
    for (const role of [appRoleName, bypassRoleName]) {
      await admin.query(`GRANT CONNECT ON DATABASE "${databaseName}" TO "${role}"`);
      await admin.query(`GRANT USAGE ON SCHEMA "${schemaName}" TO "${role}"`);
    }
    await admin.query(`SET search_path TO "${schemaName}"`);

    await admin.query(`
      CREATE TABLE conversations (
        id SERIAL PRIMARY KEY,
        owner_id TEXT,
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
    await admin.query("INSERT INTO conversations (owner_id, title) VALUES (NULL, 'Legacy ownerless chat')");
    await admin.query("INSERT INTO messages (conversation_id, role, content) VALUES (1, 'assistant', 'Retained legacy message')");

    const migration = readFileSync(
      new URL("../migrations/0005_buddy_conversation_rls.sql", import.meta.url),
      "utf8",
    );
    await admin.query(migration);
    await admin.query(`GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA "${schemaName}" TO "${appRoleName}"`);
    await admin.query(`GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA "${schemaName}" TO "${appRoleName}"`);

    const options = `-c search_path=${schemaName}`;
    const appConnection = new URL(databaseUrl);
    appConnection.username = appRoleName;
    appConnection.password = appPassword;
    appConnection.searchParams.set("options", options);
    const bypassConnection = new URL(databaseUrl);
    bypassConnection.username = bypassRoleName;
    bypassConnection.password = bypassPassword;
    bypassConnection.searchParams.set("options", options);
    app = new Pool({ connectionString: appConnection.toString(), max: 1 });
    bypass = new Pool({ connectionString: bypassConnection.toString(), max: 1 });

    const role = await app.query("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user");
    assert.equal(role.rows[0].rolsuper, false);
    assert.equal(role.rows[0].rolbypassrls, false);
    const bypassRole = await bypass.query("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user");
    assert.equal(bypassRole.rows[0].rolsuper, false);
    assert.equal(bypassRole.rows[0].rolbypassrls, true);

    const ownerA = "oauth_" + "a".repeat(48);
    const ownerB = "oauth_" + "b".repeat(48);

    // Exercise the real application storage guard with a BYPASSRLS connection.
    // It must reject the role before attempting any transcript query.
    const previousDatabaseUrl = process.env.DATABASE_URL;
    process.env.DATABASE_URL = bypassConnection.toString();
    try {
      const [{ storage }, { pool: runtimePool }] = await Promise.all([
        import("../server/storage.ts"),
        import("../server/db.ts"),
      ]);
      try {
        await assert.rejects(
          storage.listConversations(ownerA),
          /buddy_conversation_rls_requires_non_bypass_database_role/,
        );
      } finally {
        await runtimePool.end();
      }
    } finally {
      if (previousDatabaseUrl === undefined) delete process.env.DATABASE_URL;
      else process.env.DATABASE_URL = previousDatabaseUrl;
    }
    const noContext = await app.query("SELECT count(*)::int AS count FROM conversations");
    assert.equal(noContext.rows[0].count, 0);

    const spoofConnection = await app.connect();
    try {
      await spoofConnection.query("BEGIN");
      await spoofConnection.query("SELECT set_config('app.owner_id', $1, true)", [ownerB]);
      await assert.rejects(
        spoofConnection.query(
          "INSERT INTO conversations (owner_id, title) VALUES ($1, 'spoofed owner A chat')",
          [ownerA],
        ),
        (error) => error.code === "42501",
      );
      await spoofConnection.query("ROLLBACK");
    } catch (error) {
      try { await spoofConnection.query("ROLLBACK"); } catch {}
      throw error;
    } finally {
      spoofConnection.release();
    }

    const ownerAConnection = await app.connect();
    let conversationId;
    try {
      await ownerAConnection.query("BEGIN");
      await ownerAConnection.query("SELECT set_config('app.owner_id', $1, true)", [ownerA]);
      const created = await ownerAConnection.query(
        "INSERT INTO conversations (owner_id, title) VALUES ($1, $2) RETURNING id",
        [ownerA, "Owner A private chat"],
      );
      conversationId = created.rows[0].id;
      await ownerAConnection.query(
        "INSERT INTO messages (conversation_id, role, content) VALUES ($1, 'user', 'private text')",
        [conversationId],
      );
      await ownerAConnection.query("COMMIT");
    } catch (error) {
      await ownerAConnection.query("ROLLBACK");
      throw error;
    } finally {
      ownerAConnection.release();
    }

    const ownerBConnection = await app.connect();
    try {
      await ownerBConnection.query("BEGIN");
      await ownerBConnection.query("SELECT set_config('app.owner_id', $1, true)", [ownerB]);
      const conversations = await ownerBConnection.query("SELECT id FROM conversations");
      const messages = await ownerBConnection.query("SELECT id FROM messages");
      assert.equal(conversations.rowCount, 0);
      assert.equal(messages.rowCount, 0);
      const legacy = await ownerBConnection.query(
        "SELECT id FROM conversations WHERE title = 'Legacy ownerless chat'",
      );
      assert.equal(legacy.rowCount, 0);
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
      const legacy = await ownerARead.query(
        "SELECT id FROM conversations WHERE title = 'Legacy ownerless chat'",
      );
      assert.equal(legacy.rowCount, 0);
      await ownerARead.query("COMMIT");
    } finally {
      ownerARead.release();
    }

    const retainedLegacy = await admin.query(
      `SELECT owner_id, title FROM "${schemaName}".conversations WHERE title = 'Legacy ownerless chat'`,
    );
    assert.equal(retainedLegacy.rowCount, 1);
    assert.equal(retainedLegacy.rows[0].owner_id, null);
  } finally {
    if (app) await app.end();
    if (bypass) await bypass.end();
    if (schemaCreated) await admin.query(`DROP SCHEMA "${schemaName}" CASCADE`);
    if (appRoleCreated) {
      await admin.query(`DROP OWNED BY "${appRoleName}"`);
      await admin.query(`DROP ROLE "${appRoleName}"`);
    }
    if (bypassRoleCreated) {
      await admin.query(`DROP OWNED BY "${bypassRoleName}"`);
      await admin.query(`DROP ROLE "${bypassRoleName}"`);
    }
    await admin.end();
  }
});
