# Runtime health and readiness

- `GET /api/health` is a liveness endpoint. It remains available when route registration fails, but reports `runtimeMode: health-only`, `routeRuntimeInitialized: false`, and a non-sensitive failure code.
- `runtimeMode: full` requires both a configured database URL and successful completion of route registration. A configured environment variable alone is not evidence that the API routes loaded.
- `GET /api/ready` is the readiness endpoint. It checks route registration, performs a live `SELECT 1` database probe, and requires the configured Stripe secret and webhook secret before returning ready.
- The readiness endpoint never returns raw initialization exceptions or secret values. Detailed exceptions remain in server logs.
- OpenAI configuration is reported as a capability check but is not required for core route readiness.
