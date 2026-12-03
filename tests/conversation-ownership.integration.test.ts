import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { after, test } from "node:test";

import { pool } from "../server/db";
import { storage } from "../server/storage";

after(async () => {
  await pool.end();
});

test("conversation reads, messages, and deletion are isolated by verified owner", async () => {
  const ownerA = `test_owner_${randomUUID()}`;
  const ownerB = `test_owner_${randomUUID()}`;
  const conversationA = await storage.createConversation("Private A", ownerA);
  const conversationB = await storage.createConversation("Private B", ownerB);

  try {
    await storage.createMessage(conversationA.id, ownerA, "user", "private message A");
    await storage.createMessage(conversationB.id, ownerB, "user", "private message B");

    assert.deepEqual((await storage.listConversations(ownerA)).map((item) => item.id), [conversationA.id]);
    assert.deepEqual((await storage.listConversations(ownerB)).map((item) => item.id), [conversationB.id]);
    assert.equal(await storage.getConversation(conversationA.id, ownerB), undefined);
    assert.deepEqual(await storage.getMessages(conversationA.id, ownerB), []);
    assert.equal((await storage.getMessages(conversationA.id, ownerA))[0]?.content, "private message A");

    await assert.rejects(
      storage.createMessage(conversationA.id, ownerB, "user", "unauthorized write"),
      /Conversation not found/,
    );

    await storage.deleteConversation(conversationA.id, ownerB);
    assert.ok(await storage.getConversation(conversationA.id, ownerA), "another owner cannot delete the conversation");
    await storage.deleteConversation(conversationA.id, ownerA);
    assert.equal(await storage.getConversation(conversationA.id, ownerA), undefined);
  } finally {
    await storage.deleteConversation(conversationA.id, ownerA);
    await storage.deleteConversation(conversationB.id, ownerB);
  }
});
