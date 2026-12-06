import assert from "node:assert/strict";
import { randomBytes, randomUUID } from "node:crypto";
import test, { after } from "node:test";

const databaseReady = Boolean(process.env.DATABASE_ADMIN_URL && process.env.BUDDY_APP_DATABASE_URL);
let closeDatabase: (() => Promise<void>) | undefined;

after(async () => {
  await closeDatabase?.();
});

test("conversation storage enforces owner isolation for list, get, messages and delete", {
  skip: !databaseReady && "DATABASE_ADMIN_URL and BUDDY_APP_DATABASE_URL are required for PostgreSQL integration coverage",
}, async () => {
  // Import database-backed modules only inside the non-skipped test so this file
  // remains safely discoverable on developer machines without DATABASE_URL.
  const pg = await import("pg");
  const AdminPool = pg.Pool ?? pg.default?.Pool;
  assert.ok(AdminPool, "pg.Pool must be available for the admin fixture connection");
  const admin = new AdminPool({ connectionString: process.env.DATABASE_ADMIN_URL, max: 1 });
  process.env.DATABASE_URL = process.env.BUDDY_APP_DATABASE_URL!;
  const [{ db, pool }, { storage }, { conversations, commandCenterRecords }, { eq }] = await Promise.all([
    import("../server/db"),
    import("../server/storage"),
    import("@shared/schema"),
    import("drizzle-orm"),
  ]);
  closeDatabase = async () => { await pool.end(); await admin.end(); };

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

    // Command Center records use the same strict owner boundary. Identical
    // record keys are allowed across owners, but upserts never cross that boundary.
    const sharedRecordKey = `catalog-record-${randomUUID()}`;
    await db.insert(commandCenterRecords).values([
      { ownerId: ownerA, recordType: "integration_test", recordKey: sharedRecordKey, source: "test", status: "catalogued", payload: { privateValue: "owner-a", revision: 1 } },
      { ownerId: ownerB, recordType: "integration_test", recordKey: sharedRecordKey, source: "test", status: "catalogued", payload: { privateValue: "owner-b", revision: 1 } },
    ]);
    const commandCenterRowsA = await db.select().from(commandCenterRecords).where(eq(commandCenterRecords.ownerId, ownerA));
    const commandCenterRowsB = await db.select().from(commandCenterRecords).where(eq(commandCenterRecords.ownerId, ownerB));
    const commandCenterRowA = commandCenterRowsA.find((row) => row.recordKey === sharedRecordKey);
    const commandCenterRowB = commandCenterRowsB.find((row) => row.recordKey === sharedRecordKey);
    const commandCenterPayloadA = commandCenterRowA?.payload as Record<string, unknown> | undefined;
    const commandCenterPayloadB = commandCenterRowB?.payload as Record<string, unknown> | undefined;
    assert.equal(commandCenterPayloadA?.privateValue, "owner-a");
    assert.equal(commandCenterPayloadB?.privateValue, "owner-b");
    await db.insert(commandCenterRecords).values({
      ownerId: ownerA,
      recordType: "integration_test",
      recordKey: sharedRecordKey,
      source: "test",
      status: "implemented",
      payload: { privateValue: "owner-a-updated", revision: 2 },
    }).onConflictDoUpdate({
      target: [commandCenterRecords.ownerId, commandCenterRecords.recordType, commandCenterRecords.recordKey],
      set: { status: "implemented", payload: { privateValue: "owner-a-updated", revision: 2 }, updatedAt: new Date() },
    });
    const refreshedRowsB = await db.select().from(commandCenterRecords).where(eq(commandCenterRecords.ownerId, ownerB));
    const refreshedPayloadB = refreshedRowsB.find((row) => row.recordKey === sharedRecordKey)?.payload as Record<string, unknown> | undefined;
    assert.equal(refreshedPayloadB?.privateValue, "owner-b");
    assert.equal(refreshedPayloadB?.revision, 1);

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
    await db.delete(commandCenterRecords).where(eq(commandCenterRecords.ownerId, ownerA));
    await db.delete(commandCenterRecords).where(eq(commandCenterRecords.ownerId, ownerB));
    if (conversationA) await storage.deleteConversation(conversationA.id, ownerA);
    if (conversationB) await storage.deleteConversation(conversationB.id, ownerB);
    if (legacyConversation) {
      await admin.query("DELETE FROM conversations WHERE id = $1", [legacyConversation.id]);
    }
  }
});
