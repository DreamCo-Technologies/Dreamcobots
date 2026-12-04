import assert from "node:assert/strict";
import { randomBytes, randomUUID } from "node:crypto";
import test, { after } from "node:test";

const databaseReady = Boolean(
  process.env.DATABASE_ADMIN_URL && process.env.BUDDY_APP_DATABASE_URL,
);
let closeDatabase: (() => Promise<void>) | undefined;

after(async () => {
  await closeDatabase?.();
});

test("conversation storage enforces owner isolation for list, get, messages and delete", {
  skip: !databaseReady && "DATABASE_URL is required for PostgreSQL integration coverage",
}, async () => {
  // Use an admin connection only for ownerless legacy fixtures. All application
  // storage operations run through a separate NOSUPERUSER/NOBYPASSRLS role.
  const pg = await import("pg");
  const AdminPool = pg.Pool ?? pg.default?.Pool;
  assert.ok(AdminPool, "pg.Pool must be available for the admin fixture connection");
  const admin = new AdminPool({ connectionString: process.env.DATABASE_ADMIN_URL, max: 1 });
  process.env.DATABASE_URL = process.env.BUDDY_APP_DATABASE_URL!;
  const [{ pool }, { storage }] = await Promise.all([
    import("../server/db"),
    import("../server/storage"),
  ]);
  closeDatabase = async () => {
    await pool.end();
    await admin.end();
  };

  const ownerA = `oauth_${randomBytes(24).toString("hex")}`;
  const ownerB = `oauth_${randomBytes(24).toString("hex")}`;
  const legacyTitle = `legacy-ownerless-${randomUUID()}`;
  let conversationA: { id: number } | undefined;
  let conversationB: { id: number } | undefined;
  let legacyConversation: { id: number } | undefined;

  try {
    conversationA = await storage.createConversation("Owner A private chat", ownerA);
    conversationB = await storage.createConversation("Owner B private chat", ownerB);
    await storage.createMessage(conversationA.id, ownerA, "user", "private message for owner A");
    await storage.createMessage(conversationB.id, ownerB, "user", "private message for owner B");

    const listA = await storage.listConversations(ownerA);
    const listB = await storage.listConversations(ownerB);
    assert.ok(listA.some((item) => item.id === conversationA!.id));
    assert.ok(!listA.some((item) => item.id === conversationB!.id));
    assert.ok(listB.some((item) => item.id === conversationB!.id));
    assert.ok(!listB.some((item) => item.id === conversationA!.id));

    assert.equal(await storage.getConversation(conversationB.id, ownerA), undefined);
    assert.deepEqual(await storage.getMessages(conversationB.id, ownerA), []);
    await assert.rejects(
      storage.createMessage(conversationB.id, ownerA, "user", "cross-owner write attempt"),
      /Conversation not found/,
    );

    await storage.deleteConversation(conversationB.id, ownerA);
    assert.ok(await storage.getConversation(conversationB.id, ownerB));
    assert.equal((await storage.getMessages(conversationB.id, ownerB)).length, 1);

    // Legacy rows remain ownerless and invisible; no automatic ownership guess.
    const legacy = await admin.query(
      "INSERT INTO conversations (title, owner_id) VALUES ($1, NULL) RETURNING id",
      [legacyTitle],
    );
    legacyConversation = { id: legacy.rows[0].id };
    assert.equal(await storage.getConversation(legacy.id, ownerA), undefined);
    assert.equal(await storage.getConversation(legacy.id, ownerB), undefined);
    assert.ok(!(await storage.listConversations(ownerA)).some((item) => item.id === legacy.id));
  } finally {
    if (conversationA) await storage.deleteConversation(conversationA.id, ownerA);
    if (conversationB) await storage.deleteConversation(conversationB.id, ownerB);
    if (legacyConversation) {
      await admin.query("DELETE FROM conversations WHERE id = $1", [legacyConversation.id]);
    }
  }
});
