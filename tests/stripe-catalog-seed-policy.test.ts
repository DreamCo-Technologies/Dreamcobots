import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runExplicitTestCatalogSeed } from "../server/stripe-catalog-seed-policy";

test("startup has no product seeding import or call", () => {
  const source = readFileSync("server/index.ts", "utf8");
  assert.doesNotMatch(source, /seedStripeProducts|seed-stripe-products|initStripe\(/);
});

test("no explicit confirmation or malformed flags never invokes seed", async () => {
  let calls = 0;
  for (const args of [[], ["--yes"], ["--confirm-test-catalog", "--other"]]) {
    await assert.rejects(runExplicitTestCatalogSeed(args, { STRIPE_SECRET_KEY: "sk_test_fixture" }, async () => { calls++; }));
  }
  assert.equal(calls, 0);
});

test("production, live key, missing or ambiguous credentials never invoke seed", async () => {
  let calls = 0;
  for (const env of [{}, { STRIPE_SECRET_KEY: "sk_live_fixture" }, { STRIPE_SECRET_KEY: "sk_test_fixture", NODE_ENV: "production" }, { STRIPE_SECRET_KEY: "sk_test_fixture", STRIPE_LIVE_SECRET_KEY: "sk_live_fixture" }]) {
    await assert.rejects(runExplicitTestCatalogSeed(["--confirm-test-catalog"], env, async () => { calls++; }));
  }
  assert.equal(calls, 0);
});

test("explicit nonproduction test-catalog confirmation calls adapter once", async () => {
  let calls = 0;
  await runExplicitTestCatalogSeed(["--confirm-test-catalog"], { NODE_ENV: "test", STRIPE_SECRET_KEY: "sk_test_fixture" }, async () => { calls++; });
  assert.equal(calls, 1);
});

test("adapter failures propagate, not reported as success", async () => {
  await assert.rejects(runExplicitTestCatalogSeed(["--confirm-test-catalog"], { NODE_ENV: "test", STRIPE_SECRET_KEY: "sk_test_fixture" }, async () => { throw Error("fixture failure"); }), /fixture failure/);
});
