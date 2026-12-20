# Runtime health and readiness

- `GET /api/health` is a liveness endpoint. It remains available when route registration fails, but reports `runtimeMode: health-only`, `routeRuntimeInitialized: false`, and a non-sensitive failure code.
- `runtimeMode: full` requires both a configured database URL and successful completion of route registration. A configured environment variable alone is not evidence that the API routes loaded.
- `GET /api/ready` is the readiness endpoint. It checks route registration, performs a live `SELECT 1` database probe, and requires the configured Stripe secret and webhook secret before returning ready.
- The readiness endpoint never returns raw initialization exceptions or secret values. Detailed exceptions remain in server logs.
- OpenAI configuration is reported as a capability check but is not required for core route readiness.

- Full System Certification distinguishes **core runtime smoke** from **external billing readiness**. A 503 from `/api/ready` is acceptable for the core smoke only when route registration and the live database probe both pass and the smoke receipt explicitly shows Stripe or Stripe-webhook configuration is missing. An unexplained 503, missing external-configuration evidence, route failure, or database failure remains blocked. This distinction never marks Stripe/OpenAI or another provider runtime-verified and does not by itself make the system production-ready.

## Owner-only GitHub actions

- GitHub write endpoints require either the signed-in OAuth identity matching the host-configured `OWNER_EMAIL` or a separate `OWNER_ACTION_TOKEN` bearer token from a trusted service client, plus a same-origin request. They are rate-limited and fail closed when neither owner credential is valid.
- The workflow-dispatch endpoint is restricted to the read-only `dreamco-live-dashboard.yml` workflow and its declared `module` choices. Arbitrary workflow names are rejected.
- Keep `OWNER_ACTION_TOKEN` separate from `OWNER_BILLING_TOKEN`; store both only as host-side secrets. Never place either value in browser code, logs, source files, or chat.
- `BUDDY_GITHUB_SYNC_ENABLED` remains false by default. If an owner explicitly enables GitHub synchronization, the sync target must remain a non-default branch; automated writes to `main` and `master` are rejected.
- All non-public Buddy API mutations require the configured owner OAuth identity or owner action bearer token. Only anonymous complaints and signed mobile-bridge webhooks bypass that guard. Sensitive financial, deal, alert, debug, task, plugin, bot, and runtime-execution routes are owner-scoped and rate-limited.
- In-process JavaScript VM execution is disabled in production. A governed external sandbox executor must be integrated and independently tested before production code execution can be enabled. Buddy curriculum generation is explicitly reported as a draft; it does not update model weights or create checkpoints. Multi-step agent output is a model-generated proposal, not executed actions.
