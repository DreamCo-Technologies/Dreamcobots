import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

process.env.DATABASE_URL ||= "postgres://placeholder:placeholder@127.0.0.1:1/placeholder";
const { buddyModelPreferencesSchema } = await import("../server/buddy-model-preferences");

test("model preferences default to low-cost automatic routing without authorizing paid use", () => {
  const parsed = buddyModelPreferencesSchema.parse({});
  assert.equal(parsed.strategy, "auto");
  assert.equal(parsed.preferredTier, "free");
  assert.equal(parsed.priorities.cost, 0.9);
  assert.equal(parsed.maximumCostUsd, 0);
  assert.equal(parsed.allowDiscovery, false);
});

test("users can select all supported routing strategies and preference dimensions", () => {
  for (const strategy of ["auto", "open_source", "open_weight", "frontier", "buddy", "custom", "council"] as const) {
    const parsed = buddyModelPreferencesSchema.parse({
      strategy,
      preferredProviders: ["Ollama", "Mistral AI"],
      exactModelId: "GPT-4o",
      preferredTier: "any",
      priorities: { quality: 0.9, cost: 1, latency: 0.4, privacy: 0.8 },
      minimumQuality: 0.85,
      maximumCostUsd: 0,
      maxCandidates: 12,
    });
    assert.equal(parsed.strategy, strategy);
  }
});

test("custom routing cannot be saved without an exact model or provider", () => {
  assert.throws(() => buddyModelPreferencesSchema.parse({ strategy: "custom" }));
  assert.throws(() => buddyModelPreferencesSchema.parse({ strategy: "custom", exactModelId: "unregistered-model" }));
  assert.throws(() => buddyModelPreferencesSchema.parse({ preferredProviders: ["made-up-provider"] }));
});

test("preferences reject unsafe or unbounded values and unknown fields", () => {
  assert.throws(() => buddyModelPreferencesSchema.parse({ maximumCostUsd: -1 }));
  assert.throws(() => buddyModelPreferencesSchema.parse({ minimumQuality: 2 }));
  assert.throws(() => buddyModelPreferencesSchema.parse({ preferredProviders: Array(13).fill("provider") }));
  assert.throws(() => buddyModelPreferencesSchema.parse({ providerApiKey: "must-never-be-stored" }));
});

test("model preference migration enforces owner-scoped PostgreSQL row security", () => {
  const migration = readFileSync("migrations/20261217_buddy_model_preferences.sql", "utf8");
  assert.match(migration, /CREATE TABLE IF NOT EXISTS buddy_model_preferences/);
  assert.match(migration, /owner_id TEXT PRIMARY KEY/);
  assert.match(migration, /ALTER TABLE buddy_model_preferences ENABLE ROW LEVEL SECURITY/);
  assert.match(migration, /ALTER TABLE buddy_model_preferences FORCE ROW LEVEL SECURITY/);
  assert.match(migration, /current_setting\('app\.owner_id', true\)/);
  assert.match(migration, /WITH CHECK \(owner_id = NULLIF/);
});
