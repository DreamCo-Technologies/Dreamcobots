import assert from "node:assert/strict";
import { createHash, randomBytes, randomUUID } from "node:crypto";
import test, { after } from "node:test";

const databaseReady = Boolean(process.env.DATABASE_ADMIN_URL && process.env.BUDDY_APP_DATABASE_URL);
let closeDatabase: (() => Promise<void>) | undefined;

after(async () => {
  await closeDatabase?.();
});

test("durable conversation turns deduplicate retries and enforce owner scope", {
  skip: !databaseReady && "DATABASE_ADMIN_URL and BUDDY_APP_DATABASE_URL are required for PostgreSQL turn integration coverage",
}, async () => {
  // Use the least-privilege role: storage refuses roles that bypass row-level security.
  process.env.DATABASE_URL = process.env.BUDDY_APP_DATABASE_URL!;
  const [{ pool }, { storage, withBuddyConversationOwner }, { conversationTurns }, { eq }] = await Promise.all([
    import("../server/db"),
    import("../server/storage"),
    import("@shared/schema"),
    import("drizzle-orm"),
  ]);
  closeDatabase = () => pool.end();

  const ownerA = `oauth_${randomBytes(24).toString("hex")}`;
  const ownerB = `oauth_${randomBytes(24).toString("hex")}`;
  const conversation = await storage.createConversation("Durable turn integration", ownerA);
  const key = randomUUID();
  const content = "Create one durable turn";
  const requestHash = createHash("sha256").update(JSON.stringify({
    content,
    botSlug: null,
    mode: "build",
  })).digest("hex");

  try {
    const input = {
      conversationId: conversation.id,
      ownerId: ownerA,
      idempotencyKey: key,
      requestHash,
      content,
    };

    const first = await storage.beginConversationTurn(input);
    assert.equal(first.kind, "created");
    if (first.kind !== "created") throw new Error("Expected first turn to be created");
    assert.equal(first.turn.status, "processing");
    assert.equal(first.turn.attemptCount, 1);

    const duplicate = await storage.beginConversationTurn(input);
    assert.equal(duplicate.kind, "in_progress");
    if (duplicate.kind !== "in_progress") throw new Error("Expected duplicate to return in-progress");
    assert.equal(duplicate.turn.id, first.turn.id);
    assert.equal(duplicate.userMessage?.id, first.userMessage.id);

    const concurrent = await storage.beginConversationTurn({
      ...input,
      idempotencyKey: randomUUID(),
      content: "A second message must wait",
      requestHash: createHash("sha256").update("A second message must wait").digest("hex"),
    });
    assert.equal(concurrent.kind, "busy");
    if (concurrent.kind !== "busy") throw new Error("Expected a different turn to wait");
    assert.equal(concurrent.turn.id, first.turn.id);

    const mismatched = await storage.beginConversationTurn({
      ...input,
      requestHash: createHash("sha256").update("different payload").digest("hex"),
    });
    assert.equal(mismatched.kind, "conflict");

    await storage.markConversationTurnFailed(first.turn.id, ownerA, first.turn.attemptCount, "test_provider_failure");
    const reclaimed = await storage.beginConversationTurn(input);
    assert.equal(reclaimed.kind, "claimed");
    if (reclaimed.kind !== "claimed") throw new Error("Expected failed turn to be reclaimed");
    assert.equal(reclaimed.turn.id, first.turn.id);
    assert.equal(reclaimed.turn.attemptCount, 2);
    assert.equal(reclaimed.userMessage.id, first.userMessage.id);
    await storage.markConversationTurnFailed(first.turn.id, ownerA, first.turn.attemptCount, "stale_failure");
    await storage.markConversationTurnCancelled(first.turn.id, ownerA, first.turn.attemptCount, "stale_cancel");
    const afterStaleTransitions = await storage.getConversationTurn(first.turn.id, conversation.id, ownerA);
    assert.equal(afterStaleTransitions?.turn.status, "processing");

    const staleCompletion = await storage.completeConversationTurn(first.turn.id, ownerA, first.turn.attemptCount, "stale reply from previous attempt");
    assert.equal(staleCompletion, undefined);

    const completed = await storage.completeConversationTurn(first.turn.id, ownerA, reclaimed.turn.attemptCount, "One assistant reply");
    assert.ok(completed);
    assert.equal(completed.turn.status, "completed");

    const replay = await storage.beginConversationTurn(input);
    assert.equal(replay.kind, "replay");
    if (replay.kind !== "replay") throw new Error("Expected completed turn to replay");
    assert.equal(replay.turn.id, first.turn.id);
    assert.equal(replay.userMessage.id, first.userMessage.id);
    assert.equal(replay.assistantMessage.id, completed.assistantMessage.id);
    assert.equal((await storage.getMessages(conversation.id, ownerA)).length, 2);

    assert.equal(await storage.getConversationTurn(first.turn.id, conversation.id, ownerB), undefined);
    const crossOwnerBegin = await storage.beginConversationTurn({ ...input, ownerId: ownerB });
    assert.equal(crossOwnerBegin.kind, "not_found");

    const leaseKey = randomUUID();
    const leaseInput = {
      ...input,
      idempotencyKey: leaseKey,
      content: "Recover an expired processing lease",
      requestHash: createHash("sha256").update("Recover an expired processing lease").digest("hex"),
    };
    const leaseFirst = await storage.beginConversationTurn(leaseInput);
    assert.equal(leaseFirst.kind, "created");
    if (leaseFirst.kind !== "created") throw new Error("Expected lease turn to be created");
    const hidden = await pool.query("SELECT count(*)::int AS n FROM conversation_turns");
    assert.equal(hidden.rows[0].n, 0, "turns must be invisible without an owner context");
    await withBuddyConversationOwner(ownerA, (tx) => tx.update(conversationTurns)
      .set({ leaseExpiresAt: new Date(Date.now() - 1000) })
      .where(eq(conversationTurns.id, leaseFirst.turn.id)));

    const leaseReclaimed = await storage.beginConversationTurn(leaseInput);
    assert.equal(leaseReclaimed.kind, "claimed");
    if (leaseReclaimed.kind !== "claimed") throw new Error("Expected expired lease to be reclaimed");
    assert.equal(leaseReclaimed.turn.id, leaseFirst.turn.id);
    assert.equal(leaseReclaimed.turn.attemptCount, 2);
    assert.equal(leaseReclaimed.userMessage.id, leaseFirst.userMessage.id);
    assert.equal((await storage.getMessages(conversation.id, ownerA)).length, 3);
    await storage.markConversationTurnCancelled(leaseFirst.turn.id, ownerA, leaseReclaimed.turn.attemptCount, "test_cleanup");
  } finally {
    await storage.deleteConversation(conversation.id, ownerA);
  }
});
