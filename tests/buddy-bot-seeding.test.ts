import assert from "node:assert/strict";
import test from "node:test";

import { BUDDY_BOT } from "../server/seed-buddy-bot.ts";
import { upsertBuddyBot, type BuddyBotSeedStorage } from "../server/buddy-bot-seeding.ts";

function fakeStorage(existing?: { id: number }) {
  const calls: Array<{ method: string; args: unknown[] }> = [];
  let current = existing;
  const storage: BuddyBotSeedStorage = {
    async getBotProfileBySlug(slug) {
      calls.push({ method: "get", args: [slug] });
      return current;
    },
    async createBotProfile(profile) {
      calls.push({ method: "create", args: [profile] });
      current = { id: 10 };
      return current;
    },
    async updateBotProfile(id, updates) {
      calls.push({ method: "update", args: [id, updates] });
      return { id };
    },
  };
  return { storage, calls, setCurrent: (value?: { id: number }) => { current = value; } };
}

test("updates the existing Buddy Bot without attempting a duplicate insert", async () => {
  const fake = fakeStorage({ id: 7 });
  const result = await upsertBuddyBot(fake.storage, BUDDY_BOT);
  assert.equal(result, "updated");
  assert.deepEqual(fake.calls.map(call => call.method), ["get", "update"]);
  assert.equal(fake.calls[1].args[0], 7);
});

test("creates Buddy Bot when no canonical slug exists", async () => {
  const fake = fakeStorage();
  const result = await upsertBuddyBot(fake.storage, BUDDY_BOT);
  assert.equal(result, "created");
  assert.deepEqual(fake.calls.map(call => call.method), ["get", "create"]);
});

test("recovers a concurrent unique-slug insert by re-reading and updating the winner", async () => {
  const fake = fakeStorage();
  const uniqueViolation = Object.assign(new Error("duplicate slug"), { code: "23505" });
  let reads = 0;
  fake.storage.getBotProfileBySlug = async slug => {
    fake.calls.push({ method: "get", args: [slug] });
    reads += 1;
    return reads === 1 ? undefined : { id: 42 };
  };
  fake.storage.createBotProfile = async profile => {
    fake.calls.push({ method: "create", args: [profile] });
    throw uniqueViolation;
  };
  const result = await upsertBuddyBot(fake.storage, BUDDY_BOT);
  assert.equal(result, "updated_after_concurrent_insert");
  assert.deepEqual(fake.calls.map(call => call.method), ["get", "create", "get", "update"]);
  assert.equal(fake.calls[3].args[0], 42);
});

test("rethrows a unique violation when no concurrent Buddy Bot row can be read", async () => {
  const fake = fakeStorage();
  const uniqueViolation = Object.assign(new Error("duplicate slug"), { code: "23505" });
  fake.storage.createBotProfile = async () => { throw uniqueViolation; };
  await assert.rejects(upsertBuddyBot(fake.storage, BUDDY_BOT), error => error === uniqueViolation);
});

test("does not hide non-unique database errors", async () => {
  const fake = fakeStorage();
  const databaseError = Object.assign(new Error("database unavailable"), { code: "08006" });
  fake.storage.createBotProfile = async () => { throw databaseError; };
  await assert.rejects(upsertBuddyBot(fake.storage, BUDDY_BOT), error => error === databaseError);
});
