import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import test, { after } from "node:test";

const databaseReady = Boolean(process.env.DATABASE_URL);
let closeDatabase: (() => Promise<void>) | undefined;

after(async () => {
  await closeDatabase?.();
});

test("conversation storage enforces owner isolation for list, get, messages and delete", {
  skip: !databaseReady && "DATABASE_URL is required for PostgreSQL integration coverage",
}, async () => {
  // Import database-backed modules only inside the non-skipped test so this file
  // remains safely discoverable on developer machines without DATABASE_URL.
  const [{ db, pool }, { storage }, { conversations, commandCenterRecords }, { eq }] = await Promise.all([
    import("../server/db"),
    import("../server/storage"),
    import("@shared/schema"),
    import("drizzle-orm"),
  ]);
  closeDatabase = () => pool.end();

  const ownerA = `conversation-owner-a-${randomUUID()}`;
  const ownerB = `conversation-owner-b-${randomUUID()}`;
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
    const [legacy] = await db.insert(conversations)
      .values({ title: legacyTitle, ownerId: null })
      .returning({ id: conversations.id });
    legacyConversation = legacy;
    assert.equal(await storage.getConversation(legacy.id, ownerA), undefined);
    assert.equal(await storage.getConversation(legacy.id, ownerB), undefined);
    assert.ok(!(await storage.listConversations(ownerA)).some((item) => item.id === legacy.id));
  } finally {
    await db.delete(commandCenterRecords).where(eq(commandCenterRecords.ownerId, ownerA));
    await db.delete(commandCenterRecords).where(eq(commandCenterRecords.ownerId, ownerB));
    if (conversationA) await storage.deleteConversation(conversationA.id, ownerA);
    if (conversationB) await storage.deleteConversation(conversationB.id, ownerB);
    if (legacyConversation) {
      await db.delete(conversations).where(eq(conversations.id, legacyConversation.id));
    }
  }
});


test("durable conversation turns deduplicate requests and persist terminal states", {
  skip: !databaseReady && "DATABASE_URL is required for PostgreSQL integration coverage",
}, async () => {
  const [{ pool }, { storage }] = await Promise.all([
    import("../server/db"),
    import("../server/storage"),
  ]);
  closeDatabase = () => pool.end();

  const ownerId = \`conversation-turn-owner-\${randomUUID()}\`;
  const requestId = randomUUID();
  const requestHash = "a".repeat(64);
  const conversation = await storage.createConversation("Durable turn integration", ownerId);

  try {
    const first = await storage.startConversationTurn(
      conversation.id, ownerId, requestId, requestHash, "hello Buddy",
    );
    assert.equal(first.created, true);
    assert.equal(first.turn.status, "streaming");
    assert.ok(first.userMessage?.id);

    const duplicate = await storage.startConversationTurn(
      conversation.id, ownerId, requestId, requestHash, "hello Buddy",
    );
    assert.equal(duplicate.created, false);
    assert.equal(duplicate.turn.id, first.turn.id);
    assert.equal(duplicate.userMessage?.id, first.userMessage?.id);
    assert.equal((await storage.getMessages(conversation.id, ownerId)).filter((m) => m.role === "user").length, 1);

    await assert.rejects(
      storage.startConversationTurn(conversation.id, ownerId, requestId, "b".repeat(64), "different content"),
      /IDEMPOTENCY_KEY_REUSED/,
    );

    const completed = await storage.completeConversationTurn(first.turn.id, ownerId, "Hello! How can I help?");
    assert.equal(completed.turn.status, "completed");
    assert.ok(completed.assistantMessage?.id);
    const repeatedCompletion = await storage.completeConversationTurn(first.turn.id, ownerId, "must not duplicate");
    assert.equal(repeatedCompletion.assistantMessage?.id, completed.assistantMessage?.id);
    assert.equal((await storage.getMessages(conversation.id, ownerId)).filter((m) => m.role === "assistant").length, 1);

    const cancelledStart = await storage.startConversationTurn(
      conversation.id, ownerId, randomUUID(), "c".repeat(64), "cancel me",
    );
    const cancelled = await storage.finishConversationTurn(cancelledStart.turn.id, ownerId, "cancelled", "client_disconnected");
    assert.equal(cancelled?.status, "cancelled");

    const failedStart = await storage.startConversationTurn(
      conversation.id, ownerId, randomUUID(), "d".repeat(64), "fail me",
    );
    const failed = await storage.finishConversationTurn(failedStart.turn.id, ownerId, "failed", "provider_unavailable");
    assert.equal(failed?.status, "failed");
  } finally {
    await storage.deleteConversation(conversation.id, ownerId);
  }
});
