# Runtime health and readiness

- `GET /api/health` is a liveness endpoint. It remains available when route registration fails, but reports `runtimeMode: health-only`, `routeRuntimeInitialized: false`, and a non-sensitive failure code.
- `runtimeMode: full` requires both a configured database URL and successful completion of route registration. A configured environment variable alone is not evidence that the API routes loaded.
- `GET /api/ready` is the readiness endpoint. It checks route registration, performs a live `SELECT 1` database probe, and requires the configured Stripe secret and webhook secret before returning ready.
- The readiness endpoint never returns raw initialization exceptions or secret values. Detailed exceptions remain in server logs.
- OpenAI configuration is reported as a capability check but is not required for core route readiness.

- Full System Certification distinguishes **core runtime smoke** from **external billing readiness**. A 503 from `/api/ready` is acceptable for the core smoke only when route registration and the live database probe both pass and the smoke receipt explicitly shows Stripe or Stripe-webhook configuration is missing. An unexplained 503, missing external-configuration evidence, route failure, or database failure remains blocked. This distinction never marks Stripe/OpenAI or another provider runtime-verified and does not by itself make the system production-ready.

- Subscription checkout requires an authenticated owner, canonical same-origin HTTPS `PUBLIC_APP_URL`, and exact comma-separated `BUDDY_STRIPE_CHECKOUT_PRICE_IDS`. Only active, paid monthly/yearly prices for approved DreamCo tiers are eligible. The server constructs redirects and rate-limits requests; a hosted session does not prove payment or entitlement. Real provider and owner-isolation verification are separate release requirements.
- `GET /api/stripe/checkout-availability` lists the configured prices that Stripe confirms are active and eligible, cached for five minutes. Every purchase button in the app stays hidden unless its exact price is on that list, so checkout is off until both settings are valid.
