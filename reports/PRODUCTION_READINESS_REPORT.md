# Production Readiness Report

- Commit: `0a496c5b1df05fbbe43614a2209ffd7a0c21bcfa`
- Generated: `2026-09-28T04:22:39.869925+00:00`
- Release status: `external_config_required`
- Runtime checks: external_config_required=1, pass=12

## Runtime Checks

| Check | Status | Evidence |
|---|---:|---|
| DATABASE_URL is documented for production Postgres | `pass` | `.env.example` |
| Stripe live secret and publishable keys are documented | `pass` | `.env.example` |
| Stripe webhook secret is documented and enforced | `pass` | `.env.example`, `server/webhookHandlers.ts` |
| Stripe supports deployment-friendly and live-key aliases | `pass` | `server/stripeClient.ts` |
| OpenAI provider accepts AI_INTEGRATIONS_OPENAI_API_KEY and OPENAI_API_KEY | `pass` | `server/openaiConfig.ts` |
| Health endpoint reports database and Stripe configuration | `pass` | `server/index.ts` |
| Readiness endpoint exposes production dependency status | `pass` | `server/index.ts`, `server/observability.ts` |
| API requests emit request IDs and structured logs | `pass` | `server/observability.ts` |
| GitHub/Vercel static site boundary is explicit | `pass` | `vercel.json`, `docs/DEPLOYMENT_COST_POLICY.md` |
| Build, typecheck, local app, Pages, and readiness scripts exist | `pass` | `package.json` |
| Local secret files are ignored while examples stay committable | `pass` | `.gitignore` |
| Production certification requires executable evidence | `pass` | `docs/PRODUCTION_READINESS_MASTER_PLAN.md` |
| Current runner has live production environment variables | `external_config_required` | runtime env |

## Certification Note

Partial/unknown is intentional until executable evidence is attached. This report is not a claim of production certification.

External production services still require live smoke tests on the actual deployment host before customers use the platform.

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/observability.test.ts](tests/observability.test.ts)
- [tests/openai-config.test.ts](tests/openai-config.test.ts)
- [tests/os-observability-tiles.test.mjs](tests/os-observability-tiles.test.mjs)
