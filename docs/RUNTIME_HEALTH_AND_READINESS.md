# Runtime health and readiness

- `GET /api/health` is a liveness endpoint. It remains available when route registration fails, but reports `runtimeMode: health-only`, `routeRuntimeInitialized: false`, and a non-sensitive failure code.
- `runtimeMode: full` requires both a configured database URL and successful completion of route registration. A configured environment variable alone is not evidence that the API routes loaded.
- `GET /api/ready` is the readiness endpoint. It checks route registration, performs a live `SELECT 1` database probe, and requires the configured Stripe secret and webhook secret before returning ready.
- The readiness endpoint never returns raw initialization exceptions or secret values. Detailed exceptions remain in server logs.
- OpenAI configuration is reported as a capability check but is not required for core route readiness.

- Full System Certification distinguishes **core runtime smoke** from **external billing readiness**. A 503 from `/api/ready` is acceptable for the core smoke only when route registration and the live database probe both pass and the smoke receipt explicitly shows Stripe or Stripe-webhook configuration is missing. An unexplained 503, missing external-configuration evidence, route failure, or database failure remains blocked. This distinction never marks Stripe/OpenAI or another provider runtime-verified and does not by itself make the system production-ready.
- Public subscription checkout requires `PUBLIC_APP_URL` to be set to the canonical HTTPS production origin. The checkout API ignores caller-supplied redirect URLs, rate-limits requests, and accepts only active recurring prices attached to published paid tiers.
