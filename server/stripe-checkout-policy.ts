import type { CheckoutAvailability } from "../shared/checkout-availability";

export type CheckoutProduct = {
  active?: boolean;
  deleted?: boolean | void;
  metadata?: Record<string, string>;
};

export type CheckoutPrice = {
  id?: string;
  active?: boolean;
  recurring?: { interval?: string } | null;
  unit_amount?: number | null;
  product?: CheckoutProduct | string | null;
};

const PRICE_ID = /^price_[A-Za-z0-9]{1,128}$/;
const OWNER_ID = /^oauth_[a-f0-9]{48}$/;

export function publishedPriceIds(configured: string | undefined): ReadonlySet<string> | null {
  if (!configured || configured.length > 8192) return null;
  const ids = configured.split(",").map((value) => value.trim());
  if (ids.length > 100 || ids.some((value) => !PRICE_ID.test(value))) return null;
  return new Set(ids);
}

/** Both the exact server-owned price ID and active recurring paid tier must match. */
export function isEligibleSubscriptionPrice(
  price: CheckoutPrice,
  product: CheckoutProduct | null,
  requestedPriceId: string,
  allowedPriceIds: ReadonlySet<string>,
): boolean {
  const tier = product?.metadata?.tier;
  return (
    PRICE_ID.test(requestedPriceId) &&
    allowedPriceIds.has(requestedPriceId) &&
    price.id === requestedPriceId &&
    price.active === true &&
    (price.recurring?.interval === "month" || price.recurring?.interval === "year") &&
    Number.isSafeInteger(price.unit_amount) &&
    Number(price.unit_amount) > 0 &&
    product?.active === true &&
    (product.deleted === undefined || product.deleted === false) &&
    ["pro", "enterprise", "elite"].includes(tier ?? "")
  );
}

export type CheckoutReturnUrls = {
  origin: string;
  successUrl: string;
  cancelUrl: string;
};

/** Never trust a caller-provided redirect or production request host. */
export function buildCheckoutReturnUrls(
  configuredPublicUrl: string | undefined,
  nodeEnv: string | undefined,
  developmentFallbackOrigin?: string,
): CheckoutReturnUrls | null {
  const isDevelopment = nodeEnv === "development" || nodeEnv === "test";
  const candidate = configuredPublicUrl ?? (isDevelopment ? developmentFallbackOrigin : undefined);
  if (!candidate || candidate.length > 2048 || candidate.trim() !== candidate) return null;
  try {
    const url = new URL(candidate);
    const loopback = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
    if (
      (url.protocol !== "https:" && !(isDevelopment && loopback && url.protocol === "http:")) ||
      (!configuredPublicUrl && !loopback) ||
      !url.host || url.username || url.password ||
      url.pathname !== "/" || url.search || url.hash
    ) return null;
    return {
      origin: url.origin,
      successUrl: `${url.origin}/pricing?success=true&session_id={CHECKOUT_SESSION_ID}`,
      cancelUrl: `${url.origin}/pricing?canceled=true`,
    };
  } catch {
    return null;
  }
}

export type CheckoutDecision =
  | { ok: true; priceId: string; ownerId: string; allowedPriceIds: ReadonlySet<string>; urls: CheckoutReturnUrls }
  | { ok: false; status: number; code: string };

export function authorizeCheckoutRequest(input: {
  body: unknown;
  ownerId?: string;
  sameOrigin: boolean;
  requestOrigin?: string;
  configuredPublicUrl?: string;
  nodeEnv?: string;
  developmentFallbackOrigin?: string;
  configuredPriceIds?: string;
}): CheckoutDecision {
  if (!input.ownerId || !OWNER_ID.test(input.ownerId)) return { ok: false, status: 401, code: "checkout_authentication_required" };
  if (!input.sameOrigin) return { ok: false, status: 403, code: "checkout_origin_rejected" };
  const urls = buildCheckoutReturnUrls(input.configuredPublicUrl, input.nodeEnv, input.developmentFallbackOrigin);
  const allowedPriceIds = publishedPriceIds(input.configuredPriceIds);
  if (!urls || !allowedPriceIds) return { ok: false, status: 503, code: "checkout_configuration_required" };
  if (input.requestOrigin !== urls.origin) return { ok: false, status: 403, code: "checkout_origin_rejected" };
  const body = input.body;
  if (!body || typeof body !== "object" || Array.isArray(body) || Object.keys(body).length !== 1 || !("priceId" in body) || typeof body.priceId !== "string" || !PRICE_ID.test(body.priceId) || !allowedPriceIds.has(body.priceId)) {
    return { ok: false, status: 400, code: "checkout_price_rejected" };
  }
  return { ok: true, priceId: body.priceId, ownerId: input.ownerId, allowedPriceIds, urls };
}

/** Which configured prices can really be bought: both settings valid and Stripe confirms each price. */
export async function resolveCheckoutAvailability(
  config: { configuredPublicUrl?: string; nodeEnv?: string; developmentFallbackOrigin?: string; configuredPriceIds?: string },
  retrievePrice: (priceId: string) => Promise<CheckoutPrice>,
): Promise<CheckoutAvailability> {
  const allowed = publishedPriceIds(config.configuredPriceIds);
  if (!allowed || !buildCheckoutReturnUrls(config.configuredPublicUrl, config.nodeEnv, config.developmentFallbackOrigin)) {
    return { available: false, priceIds: [] };
  }
  const checked = await Promise.all([...allowed].map(async (priceId) => {
    try {
      const price = await retrievePrice(priceId);
      const product = typeof price.product === "object" ? price.product : null;
      return isEligibleSubscriptionPrice(price, product, priceId, allowed) ? priceId : null;
    } catch {
      return null;
    }
  }));
  const priceIds = checked.filter((priceId): priceId is string => priceId !== null);
  return { available: priceIds.length > 0, priceIds };
}

type SessionInput = {
  payment_method_types: ["card"];
  line_items: [{ price: string; quantity: 1 }];
  mode: "subscription";
  success_url: string;
  cancel_url: string;
  client_reference_id: string;
};

export async function createAuthorizedCheckout(
  decision: Extract<CheckoutDecision, { ok: true }>,
  provider: {
    retrievePrice: (priceId: string) => Promise<CheckoutPrice>;
    retrieveProduct: (productId: string) => Promise<CheckoutProduct>;
    createSession: (input: SessionInput) => Promise<{ url: string | null }>;
  },
): Promise<{ url: string } | null> {
  const price = await provider.retrievePrice(decision.priceId);
  const product = typeof price.product === "string"
    ? await provider.retrieveProduct(price.product)
    : price.product ?? null;
  if (!isEligibleSubscriptionPrice(price, product, decision.priceId, decision.allowedPriceIds)) return null;
  // A hosted Checkout session is not a charge or entitlement grant. The signed-in
  // owner must still confirm payment at Stripe; webhook ownership remains separate.
  const session = await provider.createSession({
    payment_method_types: ["card"],
    line_items: [{ price: decision.priceId, quantity: 1 }],
    mode: "subscription",
    success_url: decision.urls.successUrl,
    cancel_url: decision.urls.cancelUrl,
    client_reference_id: decision.ownerId,
  });
  if (!session.url) throw new Error("checkout provider did not return a URL");
  const url = new URL(session.url);
  if (url.protocol !== "https:" || url.hostname !== "checkout.stripe.com" || url.port || url.username || url.password) throw new Error("checkout provider returned an unexpected URL");
  return { url: session.url };
}
