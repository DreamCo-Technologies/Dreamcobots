import assert from "node:assert/strict";
import { test } from "node:test";

import {
  buildCheckoutReturnUrls,
  isEligibleSubscriptionPrice,
} from "../server/stripe-checkout-policy.ts";

test("checkout accepts only active paid recurring prices for published paid tiers", () => {
  const price = { active: true, recurring: { interval: "month" }, unit_amount: 2900 };
  const product = { active: true, metadata: { tier: "pro" } };
  assert.equal(isEligibleSubscriptionPrice(price, product), true);
  assert.equal(isEligibleSubscriptionPrice({ ...price, active: false }, product), false);
  assert.equal(isEligibleSubscriptionPrice({ ...price, recurring: null }, product), false);
  assert.equal(isEligibleSubscriptionPrice({ ...price, recurring: { interval: "week" } }, product), false);
  assert.equal(isEligibleSubscriptionPrice({ ...price, unit_amount: 0 }, product), false);
  assert.equal(
    isEligibleSubscriptionPrice(price, { active: true, metadata: { tier: "internal" } }),
    false,
  );
  assert.equal(
    isEligibleSubscriptionPrice(price, { active: false, metadata: { tier: "pro" } }),
    false,
  );
  assert.equal(
    isEligibleSubscriptionPrice(price, { active: true, deleted: true, metadata: { tier: "pro" } }),
    false,
  );
});

test("production checkout redirects require the configured HTTPS public origin", () => {
  const configured = buildCheckoutReturnUrls("https://dreamco.example", "production");
  assert.deepEqual(configured, {
    successUrl: "https://dreamco.example/pricing?success=true&session_id={CHECKOUT_SESSION_ID}",
    cancelUrl: "https://dreamco.example/pricing?canceled=true",
  });
  assert.equal(buildCheckoutReturnUrls(undefined, "production", "https://attacker.example"), null);
  assert.equal(buildCheckoutReturnUrls(undefined, undefined, "https://attacker.example"), null);
  assert.equal(buildCheckoutReturnUrls("http://dreamco.example", "production"), null);
  assert.equal(buildCheckoutReturnUrls("https://dreamco.example/evil", "production"), null);
  assert.equal(buildCheckoutReturnUrls("https://user:pass@dreamco.example", "production"), null);
});

test("development checkout may use the local request origin only when no public URL is configured", () => {
  const urls = buildCheckoutReturnUrls(undefined, "development", "http://localhost:5000");
  assert.equal(urls?.successUrl, "http://localhost:5000/pricing?success=true&session_id={CHECKOUT_SESSION_ID}");
  assert.equal(buildCheckoutReturnUrls("https://dreamco.example", "development", "http://localhost:5000")?.cancelUrl,
    "https://dreamco.example/pricing?canceled=true");
});
