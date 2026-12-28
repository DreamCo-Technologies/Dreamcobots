import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import {
  authorizeCheckoutRequest,
  buildCheckoutReturnUrls,
  createAuthorizedCheckout,
  publishedPriceIds,
} from "../server/stripe-checkout-policy.ts";

const ownerId = "oauth_" + "a".repeat(48);
const priceId = "price_SyntheticApproved";
const origin = "https://example.invalid";
const request = {
  ownerId,
  body: { priceId },
  sameOrigin: true,
  requestOrigin: origin,
  configuredPublicUrl: origin,
  nodeEnv: "production",
  configuredPriceIds: priceId,
};
const goodPrice = {
  id: priceId,
  active: true,
  recurring: { interval: "month" },
  unit_amount: 1000,
  product: { active: true, metadata: { tier: "pro" } },
};
function approved() {
  const decision = authorizeCheckoutRequest(request);
  assert.equal(decision.ok, true);
  if (!decision.ok) throw new Error("fixture request rejected");
  return decision;
}

test("requires exact configured price, signed-in owner, same-origin configured origin", () => {
  assert.equal(approved().priceId, priceId);
  for (const [overrides, status] of [
    [{ ownerId: undefined }, 401],
    [{ ownerId: "other" }, 401],
    [{ sameOrigin: false }, 403],
    [{ requestOrigin: "https://other.invalid" }, 403],
    [{ configuredPublicUrl: undefined }, 503],
    [{ configuredPriceIds: undefined }, 503],
    [{ configuredPriceIds: "*" }, 503],
    [{ body: { priceId: "price_Unapproved" } }, 400],
    [{ body: { priceId, ownerId: "other" } }, 400],
    [{ body: { priceId, successUrl: "https://other.invalid" } }, 400],
    [{ body: { priceId, cancelUrl: "https://other.invalid" } }, 400],
  ] as const) {
    const decision = authorizeCheckoutRequest({ ...request, ...overrides });
    assert.equal(decision.ok, false);
    if (!decision.ok) assert.equal(decision.status, status);
  }
  assert.equal(publishedPriceIds("price_One,price_Two")?.size, 2);
  assert.equal(publishedPriceIds("price_One,"), null);
});

test("return URLs use canonical HTTPS only; development fallback is loopback-only", () => {
  assert.deepEqual(buildCheckoutReturnUrls(origin, "production"), {
    origin,
    successUrl: origin + "/pricing?success=true&session_id={CHECKOUT_SESSION_ID}",
    cancelUrl: origin + "/pricing?canceled=true",
  });
  for (const value of ["http://example.invalid", "ftp://example.invalid", "https://u:p@example.invalid", origin + "/other", origin + "?x=1", origin + "#x"]) {
    assert.equal(buildCheckoutReturnUrls(value, "production"), null);
  }
  assert.equal(buildCheckoutReturnUrls(undefined, "production", origin), null);
  assert.equal(buildCheckoutReturnUrls(undefined, "development", origin), null);
  assert.equal(buildCheckoutReturnUrls("ftp://localhost", "development"), null);
  assert.equal(buildCheckoutReturnUrls(undefined, "test", "http://127.0.0.1:5000")?.origin, "http://127.0.0.1:5000");
});

test("mock provider receives only approved fixed-price owner-bound subscription session", async () => {
  let created: unknown;
  const result = await createAuthorizedCheckout(approved(), {
    retrievePrice: async (id) => { assert.equal(id, priceId); return goodPrice; },
    retrieveProduct: async () => { throw new Error("not required for expanded product"); },
    createSession: async (input) => { created = input; return { url: "https://checkout.stripe.com/synthetic" }; },
  });
  assert.deepEqual(result, { url: "https://checkout.stripe.com/synthetic" });
  assert.deepEqual(created, {
    payment_method_types: ["card"],
    line_items: [{ price: priceId, quantity: 1 }],
    mode: "subscription",
    success_url: origin + "/pricing?success=true&session_id={CHECKOUT_SESSION_ID}",
    cancel_url: origin + "/pricing?canceled=true",
    client_reference_id: ownerId,
  });
});

test("mock provider cannot create sessions for inactive, free, wrong ID, wrong interval or unpublished product", async () => {
  for (const price of [
    { ...goodPrice, id: "price_Other" },
    { ...goodPrice, active: false },
    { ...goodPrice, unit_amount: 0 },
    { ...goodPrice, unit_amount: 0.5 },
    { ...goodPrice, recurring: null },
    { ...goodPrice, recurring: { interval: "week" } },
    { ...goodPrice, product: { active: false, metadata: { tier: "pro" } } },
    { ...goodPrice, product: { active: true, deleted: true, metadata: { tier: "pro" } } },
    { ...goodPrice, product: { active: true, metadata: { tier: "internal" } } },
    { ...goodPrice, product: null },
  ]) {
    const result = await createAuthorizedCheckout(approved(), {
      retrievePrice: async () => price,
      retrieveProduct: async () => { throw new Error("not called"); },
      createSession: async () => { throw new Error("unsafe session creation"); },
    });
    assert.equal(result, null);
  }
});

test("provider response URL is restricted to hosted Stripe HTTPS, not a caller redirect", async () => {
  for (const url of [null, "https://checkout.stripe.com.other.invalid/x", "http://checkout.stripe.com/x", "https://u:p@checkout.stripe.com/x", "https://checkout.stripe.com:444/x"]) {
    await assert.rejects(createAuthorizedCheckout(approved(), {
      retrievePrice: async () => goodPrice,
      retrieveProduct: async () => { throw new Error("not called"); },
      createSession: async () => ({ url }),
    }));
  }
});

test("canonical Express route gates provider access and clients cannot supply redirects", () => {
  const routes = readFileSync("server/routes.ts", "utf8");
  const start = routes.indexOf('app.post("/api/stripe/checkout"');
  assert.ok(start >= 0);
  const route = routes.slice(start, routes.indexOf('app.get("/api/stripe/subscription-status"', start));
  assert.match(routes, /const stripeCheckoutRateLimit = rateLimit\(\{\s*windowMs: 60_000,\s*limit: 5,/);
  assert.match(route, /stripeCheckoutRateLimit/);
  assert.match(route, /getAuthenticatedOAuthIdentity\(req\)/);
  assert.match(route, /isSameOriginRequest\(req\)/);
  assert.match(route, /BUDDY_STRIPE_CHECKOUT_PRICE_IDS/);
  assert.ok(route.indexOf("if (!decision.ok)") < route.indexOf("getUncachableStripeClient"));
  assert.match(route, /createAuthorizedCheckout\(decision/);
  assert.doesNotMatch(route, /req\.body\.(successUrl|cancelUrl|ownerId)/);
  const client = readFileSync("client/src/pages/ChatIndexPage.tsx", "utf8");
  assert.match(client, /apiRequest\("POST", "\/api\/stripe\/checkout", \{ priceId \}\)/);
  assert.doesNotMatch(client, /successUrl:.*checkout=success|cancelUrl:.*checkout=canceled/);
});
