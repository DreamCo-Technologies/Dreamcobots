export type CheckoutProduct = {
  active?: boolean;
  deleted?: boolean;
  metadata?: Record<string, string>;
};

export type CheckoutPrice = {
  active?: boolean;
  recurring?: { interval?: string } | null;
  unit_amount?: number | null;
  product?: CheckoutProduct | string | null;
};

/** Only active, paid recurring prices attached to known paid DreamCo tiers may be checked out. */
export function isEligibleSubscriptionPrice(
  price: CheckoutPrice,
  product: CheckoutProduct | null,
): boolean {
  const tier = product?.metadata?.tier;
  return (
    price.active === true &&
    (price.recurring?.interval === "month" || price.recurring?.interval === "year") &&
    Number.isInteger(price.unit_amount) &&
    Number(price.unit_amount) > 0 &&
    product?.active === true &&
    product.deleted !== true &&
    ["pro", "enterprise", "elite"].includes(tier ?? "")
  );
}

export type CheckoutReturnUrls = {
  successUrl: string;
  cancelUrl: string;
};

/**
 * Production redirects must use the configured HTTPS public origin.
 * Request-derived fallback is allowed only for local development.
 */
export function buildCheckoutReturnUrls(
  configuredPublicUrl: string | undefined,
  nodeEnv: string | undefined,
  developmentFallbackOrigin?: string,
): CheckoutReturnUrls | null {
  const isDevelopment = nodeEnv === "development" || nodeEnv === "test";
  const candidate = configuredPublicUrl ?? (isDevelopment ? developmentFallbackOrigin : undefined);
  if (!candidate) return null;

  try {
    const url = new URL(candidate);
    if (
      (!isDevelopment && url.protocol !== "https:") ||
      !url.host ||
      url.username ||
      url.password ||
      url.pathname !== "/" ||
      url.search ||
      url.hash
    ) {
      return null;
    }
    return {
      successUrl: `${url.origin}/pricing?success=true&session_id={CHECKOUT_SESSION_ID}`,
      cancelUrl: `${url.origin}/pricing?canceled=true`,
    };
  } catch {
    return null;
  }
}
