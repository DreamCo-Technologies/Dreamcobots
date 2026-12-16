# Runtime health and readiness

- `GET /api/health` is a liveness endpoint. It remains available when route registration fails, but reports `runtimeMode: health-only`, `routeRuntimeInitialized: false`, and a non-sensitive failure code.
- `runtimeMode: full` requires both a configured database URL and successful completion of route registration. A configured environment variable alone is not evidence that the API routes loaded.
- `GET /api/ready` is the readiness endpoint. It checks route registration, performs a live `SELECT 1` database probe, and requires the configured Stripe secret and webhook secret before returning ready.
- The readiness endpoint never returns raw initialization exceptions or secret values. Detailed exceptions remain in server logs.
- OpenAI configuration is reported as a capability check but is not required for core route readiness.

- The Full System Certification runtime smoke is deliberately narrower than `/api/ready`: it proves that the full route runtime initialized and a live database `SELECT 1` succeeded. A 503 from `/api/ready` caused only by missing Stripe billing credentials does not invalidate that core-runtime smoke; Stripe, webhook, OpenAI, and other external connections remain separately gated by exact, timestamped runtime-connection evidence. This distinction never upgrades an external connection to `runtime_verified` and never permits a fully-operational-and-connected claim by itself.
