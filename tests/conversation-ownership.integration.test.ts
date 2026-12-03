import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";
import { after, test } from "node:test";

import { pool } from "../server/db";
import { storage } from "../server/storage";
import { chatStorage } from "../server/provider_integrations/chat/storage";

after(async () => {
  await pool.end();
});

test("conversation reads, messages, and deletion are isolated by verified owner", async () => {
  const ownerA = `test_owner_${randomUUID()}`;
  const ownerB = `test_owner_${randomUUID()}`;
  const conversationA = await storage.createConversation("Private A", ownerA);
  const conversationB = await storage.createConversation("Private B", ownerB);
  const ownerC = `test_owner_${randomUUID()}`;
  const ownerD = `test_owner_${randomUUID()}`;
  const secondaryConversation = await chatStorage.createConversation("Secondary private C", ownerC);

  try {
    await storage.createMessage(conversationA.id, ownerA, "user", "private message A");
    await storage.createMessage(conversationB.id, ownerB, "user", "private message B");
    await chatStorage.createMessage(secondaryConversation.id, ownerC, "user", "secondary private message C");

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

    assert.deepEqual((await chatStorage.getAllConversations(ownerC)).map((item) => item.id), [secondaryConversation.id]);
    assert.equal(await chatStorage.getConversation(secondaryConversation.id, ownerD), undefined);
    assert.deepEqual(await chatStorage.getMessagesByConversation(secondaryConversation.id, ownerD), []);
    await assert.rejects(
      chatStorage.createMessage(secondaryConversation.id, ownerD, "user", "unauthorized secondary write"),
      /Conversation not found/,
    );
    await chatStorage.deleteConversation(secondaryConversation.id, ownerD);
    assert.ok(await chatStorage.getConversation(secondaryConversation.id, ownerC));
  } finally {
    await storage.deleteConversation(conversationA.id, ownerA);
    await storage.deleteConversation(conversationB.id, ownerB);
    await chatStorage.deleteConversation(secondaryConversation.id, ownerC);
  }
});
