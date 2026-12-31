# Runtime health and readiness

- `GET /api/health` is a liveness endpoint. It remains available when route registration fails, but reports `runtimeMode: health-only`, `routeRuntimeInitialized: false`, and a non-sensitive failure code.
- `runtimeMode: full` requires both a configured database URL and successful completion of route registration. A configured environment variable alone is not evidence that the API routes loaded.
- `GET /api/ready` is the readiness endpoint. It checks route registration, performs a live `SELECT 1` database probe, and requires the configured Stripe secret and webhook secret before returning ready.
- The readiness endpoint never returns raw initialization exceptions or secret values. Detailed exceptions remain in server logs.
- OpenAI configuration is reported as a capability check but is not required for core route readiness.

- Full System Certification distinguishes **core runtime smoke** from **external billing readiness**. A 503 from `/api/ready` is acceptable for the core smoke only when route registration and the live database probe both pass and the smoke receipt explicitly shows Stripe or Stripe-webhook configuration is missing. An unexplained 503, missing external-configuration evidence, route failure, or database failure remains blocked. This distinction never marks Stripe/OpenAI or another provider runtime-verified and does not by itself make the system production-ready.

- Subscription checkout requires an authenticated owner, canonical same-origin HTTPS `PUBLIC_APP_URL`, and exact comma-separated `BUDDY_STRIPE_CHECKOUT_PRICE_IDS`. Only active, paid monthly/yearly prices for approved DreamCo tiers are eligible. The server constructs redirects and rate-limits requests; a hosted session does not prove payment or entitlement. Real provider and owner-isolation verification are separate release requirements.
- `GET /api/stripe/checkout-availability` lists the configured prices that Stripe confirms are active and eligible, cached for five minutes. Every purchase button in the app stays hidden unless its exact price is on that list, so checkout is off until both settings are valid.
- Rate limits count each visitor separately. On Cloud Run the app trusts the one proxy in front of it; on any other host behind a proxy, set `TRUST_PROXY_HOPS` to the number of proxies (0 to 5), or all visitors share one limit.

## Owner-only GitHub actions

- GitHub write endpoints require either the signed-in OAuth identity matching the host-configured `OWNER_EMAIL` or a separate `OWNER_ACTION_TOKEN` bearer token from a trusted service client, plus a same-origin request. They are rate-limited and fail closed when neither owner credential is valid.
- The workflow-dispatch endpoint is restricted to the read-only `dreamco-live-dashboard.yml` workflow and its declared `module` choices. Arbitrary workflow names are rejected.
- Keep `OWNER_ACTION_TOKEN` separate from `OWNER_BILLING_TOKEN`; store both only as host-side secrets. Never place either value in browser code, logs, source files, or chat.
- `BUDDY_GITHUB_SYNC_ENABLED` remains false by default. If an owner explicitly enables GitHub synchronization, the sync target must remain a non-default branch; automated writes to `main` and `master` are rejected.
- Buddy routes that hold a person's own data (persona, memory, communication, devices, leads, model preferences) keep their per-user sign-in and same-origin checks; they do not require the owner. Owner access is required only for privileged actions: running code, repository writes, plugins, governance, and the financial, deal, alert, debug, task, bot and runtime-execution routes. Those are also rate-limited.
- Until the host sets `OWNER_EMAIL` (or `OWNER_ACTION_TOKEN`), every owner-only screen and route returns 401 by design.
- In-process JavaScript VM execution is disabled in production. A governed external sandbox executor must be integrated and independently tested before production code execution can be enabled. Buddy curriculum generation is explicitly reported as a draft; it does not update model weights or create checkpoints. Multi-step agent output is a model-generated proposal, not executed actions.
