// This is a one-shot operator command, never an HTTP route or startup hook.
export async function runExplicitTestCatalogSeed(
  args: readonly string[],
  env: Readonly<Record<string, string | undefined>>,
  seed: () => Promise<void>,
): Promise<void> {
  if (args.length !== 1 || args[0] !== "--confirm-test-catalog") {
    throw new Error("Explicit test-catalog confirmation required.");
  }
  if (env.NODE_ENV === "production" || env.STRIPE_LIVE_SECRET_KEY ||
      !env.STRIPE_SECRET_KEY?.startsWith("sk_test_")) {
    throw new Error("A non-production Stripe test secret is required.");
  }
  await seed();
}
