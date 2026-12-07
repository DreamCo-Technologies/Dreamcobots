import assert from "node:assert/strict";
import { randomBytes, randomUUID } from "node:crypto";
import test, { after } from "node:test";

const databaseReady = Boolean(process.env.DATABASE_ADMIN_URL && process.env.BUDDY_APP_DATABASE_URL);
const closeDatabases: Array<() => Promise<void>> = [];

after(async () => {
  await Promise.all(closeDatabases.map((close) => close()));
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
  const [{ db, pool }, { storage }, { conversations, conversationTurns, commandCenterRecords }, { eq, sql }] = await Promise.all([
    import("../server/db"),
    import("../server/storage"),
    import("@shared/schema"),
    import("drizzle-orm"),
  ]);
  closeDatabases.push(async () => { await pool.end(); await admin.end(); });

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

    const turnA = await storage.startConversationTurn(conversationA.id, ownerA, randomUUID(), "a".repeat(64), "owner A turn");
    const turnB = await storage.startConversationTurn(conversationB.id, ownerB, randomUUID(), "b".repeat(64), "owner B turn");
    await db.transaction(async (tx) => {
      await tx.execute(sql`select set_config('app.owner_id', ${ownerA}, true)`);
      const visibleTurns = await tx.select().from(conversationTurns);
      assert.ok(visibleTurns.some((turn) => turn.id === turnA.turn.id));
      assert.ok(!visibleTurns.some((turn) => turn.id === turnB.turn.id));
    });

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


test("durable conversation turns deduplicate requests and persist terminal states", {
  skip: !databaseReady && "DATABASE_ADMIN_URL and BUDDY_APP_DATABASE_URL are required for PostgreSQL integration coverage",
}, async () => {
  const [{ pool }, { storage }] = await Promise.all([
    import("../server/db"),
    import("../server/storage"),
  ]);
  closeDatabases.push(() => pool.end());

  process.env.DATABASE_URL = process.env.BUDDY_APP_DATABASE_URL!;
  const ownerId = `oauth_${randomBytes(24).toString("hex")}`;
  const otherOwnerId = `oauth_${randomBytes(24).toString("hex")}`;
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

    const concurrentRequestId = randomUUID();
    const concurrentHash = "e".repeat(64);
    const concurrent = await Promise.all([
      storage.startConversationTurn(conversation.id, ownerId, concurrentRequestId, concurrentHash, "same concurrent request"),
      storage.startConversationTurn(conversation.id, ownerId, concurrentRequestId, concurrentHash, "same concurrent request"),
    ]);
    assert.equal(concurrent.filter((result) => result.created).length, 1);
    assert.equal(concurrent[0].turn.id, concurrent[1].turn.id);
    assert.equal(concurrent[0].userMessage?.id, concurrent[1].userMessage?.id);
    assert.equal(await storage.getConversationTurn(conversation.id, otherOwnerId, requestId), undefined);
    await assert.rejects(storage.completeConversationTurn(first.turn.id, otherOwnerId, "cross-owner response"), /Conversation turn not found/);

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


test("Command Center backup restore is owner-bound, merge-only, and idempotent", {
  skip: !databaseReady && "DATABASE_URL is required for PostgreSQL integration coverage",
}, async () => {
  const [{ db, pool }, { commandCenterRecords }, { eq, sql }] = await Promise.all([
    import("../server/db"),
    import("@shared/schema"),
    import("drizzle-orm"),
  ]);
  closeDatabases.push(() => pool.end());

  const sourceOwner = `backup-source-${randomUUID()}`;
  const otherOwner = `backup-other-${randomUUID()}`;
  const targetOwner = `backup-target-${randomUUID()}`;
  const sharedKey = `backup-shared-${randomUUID()}`;
  const unrelatedKey = `backup-unrelated-${randomUUID()}`;

  try {
    await db.insert(commandCenterRecords).values([
      { ownerId: sourceOwner, recordType: "backup_test", recordKey: sharedKey, source: "integration", status: "implemented", payload: { privateValue: "source-owner", revision: 7 } },
      { ownerId: otherOwner, recordType: "backup_test", recordKey: sharedKey, source: "integration", status: "catalogued", payload: { privateValue: "other-owner", revision: 1 } },
      { ownerId: targetOwner, recordType: "backup_test", recordKey: sharedKey, source: "old-backup", status: "planned", payload: { privateValue: "target-before-restore", revision: 2 } },
      { ownerId: targetOwner, recordType: "backup_test", recordKey: unrelatedKey, source: "integration", status: "catalogued", payload: { privateValue: "keep-existing-record" } },
    ]);

    const sourceRows = await db.select().from(commandCenterRecords)
      .where(eq(commandCenterRecords.ownerId, sourceOwner));
    const backupRecords = sourceRows.map(({ id: _id, ownerId: _ownerId, ...record }) => record);
    assert.equal(backupRecords.length, 1);
    assert.ok(!("ownerId" in backupRecords[0]));
    assert.ok(!("id" in backupRecords[0]));

    // This is the same owner/type/key upsert used by the authenticated restore route.
    await db.transaction(async (tx) => {
      await tx.insert(commandCenterRecords).values(backupRecords.map((record) => ({
        ownerId: targetOwner,
        ...record,
      }))).onConflictDoUpdate({
        target: [commandCenterRecords.ownerId, commandCenterRecords.recordType, commandCenterRecords.recordKey],
        set: {
          source: sql`excluded.source`,
          status: sql`excluded.status`,
          payload: sql`excluded.payload`,
          updatedAt: new Date(),
        },
      });
    });

    const restoredRows = await db.select().from(commandCenterRecords)
      .where(eq(commandCenterRecords.ownerId, targetOwner));
    assert.equal(restoredRows.length, 2, "restore must preserve unrelated destination records");
    const restored = restoredRows.find((row) => row.recordKey === sharedKey)?.payload as Record<string, unknown>;
    const retained = restoredRows.find((row) => row.recordKey === unrelatedKey)?.payload as Record<string, unknown>;
    assert.equal(restored.privateValue, "source-owner");
    assert.equal(restored.revision, 7);
    assert.equal(retained.privateValue, "keep-existing-record");

    // Replaying a backup is safe and does not create duplicate rows.
    await db.transaction(async (tx) => {
      await tx.insert(commandCenterRecords).values(backupRecords.map((record) => ({
        ownerId: targetOwner,
        ...record,
      }))).onConflictDoUpdate({
        target: [commandCenterRecords.ownerId, commandCenterRecords.recordType, commandCenterRecords.recordKey],
        set: { payload: sql`excluded.payload`, updatedAt: new Date() },
      });
    });
    const replayedRows = await db.select().from(commandCenterRecords)
      .where(eq(commandCenterRecords.ownerId, targetOwner));
    assert.equal(replayedRows.length, 2);

    const unchangedOtherOwner = await db.select().from(commandCenterRecords)
      .where(eq(commandCenterRecords.ownerId, otherOwner));
    assert.equal((unchangedOtherOwner[0].payload as Record<string, unknown>).privateValue, "other-owner");
    const unchangedSourceOwner = await db.select().from(commandCenterRecords)
      .where(eq(commandCenterRecords.ownerId, sourceOwner));
    assert.equal((unchangedSourceOwner[0].payload as Record<string, unknown>).revision, 7);

    const memoryKey = `memory-owner-check-${randomUUID()}`;
    await db.insert(commandCenterRecords).values([
      { ownerId: sourceOwner, recordType: "buddy_memory", recordKey: memoryKey, source: "buddy-memory-api", status: "catalogued", payload: { value: "source memory" } },
      { ownerId: otherOwner, recordType: "buddy_memory", recordKey: memoryKey, source: "buddy-memory-api", status: "catalogued", payload: { value: "other memory" } },
    ]);
    const sourceMemory = await db.select().from(commandCenterRecords)
      .where(sql`owner_id = ${sourceOwner} AND record_type = 'buddy_memory'`);
    assert.equal(sourceMemory.length, 1);
    assert.equal((sourceMemory[0].payload as Record<string, unknown>).value, "source memory");
    await db.delete(commandCenterRecords)
      .where(sql`owner_id = ${sourceOwner} AND record_type = 'buddy_memory' AND record_key = ${memoryKey}`);
    const otherMemory = await db.select().from(commandCenterRecords)
      .where(sql`owner_id = ${otherOwner} AND record_type = 'buddy_memory'`);
    assert.equal(otherMemory.length, 1, "deleting one owner's memory must not delete another owner's entry");
    assert.equal((otherMemory[0].payload as Record<string, unknown>).value, "other memory");
  } finally {
    await db.delete(commandCenterRecords).where(eq(commandCenterRecords.ownerId, sourceOwner));
    await db.delete(commandCenterRecords).where(eq(commandCenterRecords.ownerId, otherOwner));
    await db.delete(commandCenterRecords).where(eq(commandCenterRecords.ownerId, targetOwner));
  }
});
