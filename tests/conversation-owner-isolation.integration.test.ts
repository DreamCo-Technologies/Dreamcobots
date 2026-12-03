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
  const [{ db, pool }, { storage }, { conversations }, { eq }] = await Promise.all([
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

    // Legacy rows remain ownerless and invisible; no automatic ownership guess.
    const [legacy] = await db.insert(conversations)
      .values({ title: legacyTitle, ownerId: null })
      .returning({ id: conversations.id });
    legacyConversation = legacy;
    assert.equal(await storage.getConversation(legacy.id, ownerA), undefined);
    assert.equal(await storage.getConversation(legacy.id, ownerB), undefined);
    assert.ok(!(await storage.listConversations(ownerA)).some((item) => item.id === legacy.id));
  } finally {
    if (conversationA) await storage.deleteConversation(conversationA.id, ownerA);
    if (conversationB) await storage.deleteConversation(conversationB.id, ownerB);
    if (legacyConversation) {
      await db.delete(conversations).where(eq(conversations.id, legacyConversation.id));
    }
  }
});
