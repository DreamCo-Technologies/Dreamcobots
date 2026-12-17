# Buddy model routing preferences: production integration

**Status:** Account-scoped preference persistence and authenticated API are implemented in this change. This does not claim universal provider dispatch integration or production model execution.

## User controls

The Model Lab supports seven strategies: automatic quality/efficiency, verified open-source only, open-weight/self-host discovery, frontier, Buddy-native, custom model/provider, and model council. Preferences include provider allowlist hints, exact catalogued model ID, tier, quality/cost/latency/privacy weights, minimum quality floor, per-request maximum cost ceiling, candidate count, and owner-only discovery. The verified open-source shortlist is empty unless the exact catalog entry has both openSource=true and licenseVerified=true; provider-family names never qualify. The current model catalog has no such signed license metadata.

A custom provider choice must match a registered provider source. A custom exact model ID must match a verified exactModelId in the model catalog; the current curated target catalog has no verified exact API IDs, so exact-ID custom routing correctly returns no candidate until those records are added. No arbitrary URL is contacted. Every candidate must separately pass connector, model allowlist, capability, privacy, quality, and paid-approval checks. Open-weight is not equivalent to open-source; license, commercial, redistribution, hosting, and data terms require exact-model verification.

## Persistence and security

- buddy_model_preferences stores only validated preference metadata, never API keys, credentials, arbitrary endpoints, or paid approval tokens.
- PostgreSQL row-level security is enabled and forced. Every storage operation sets transaction-local app.owner_id, validates the OAuth owner identifier, and rejects superuser/BYPASSRLS database roles.
- GET and PUT /api/buddy/models/preferences require a verified Buddy OAuth session. Writes additionally require same-origin requests and are rate-limited.
- POST /api/buddy/models/select now merges the signed-in owner's saved strategy, providers, exact model, tier, quality floor, budget ceiling, priorities, candidate count, and discovery preference into the server-side allowlist-filtered selection plan. Request-specific fields may override these preferences for that selection only.
- Preferences are isolated per authenticated owner. Paid-use approval is intentionally not persisted; it must be granted for each paid request.
- Discovery remains owner-only, and the route gate rejects discovery requests from ordinary users.
- If the backend is unavailable or the user is signed out, the Model Lab remains usable as a local shortlist; it clearly reports that preferences were not saved.
- The one-shot and streaming Buddy chat routes now invoke the loopback-only local adapter after validating the saved preference and backend model allowlist. This is a narrow local inference path, not a general provider dispatcher. It requires an explicit local model configuration and a minimum quality floor of zero when no benchmark evidence exists; choosing zero is an explicit acceptance of unbenchmarked quality.

## Cost and safety policy

The preference record and selection response are not execution authorizations. Runtime execution must independently enforce exact model identity, adapter readiness, task capability, benchmark quality floor, context fit, privacy/data classification, rights, per-request paid approval, verified input/output pricing against the cost ceiling, timeout, and fallback eligibility. A positive budget alone does not supply price evidence; paid candidates remain blocked while exact price evidence is unknown. Unknown prices or unknown quality are not treated as zero-cost or passing evidence. Automatic paid upgrades remain disabled.

## Remaining runtime integration gate

The repository has multiple provider execution surfaces, including OpenAI-compatible and native Anthropic/Gemini adapters plus Ollama in a specialized facade. The primary one-shot and streaming Buddy conversation routes previously called fixed OpenAI models directly. This change now loads the account's saved preferences and fails closed before any provider call rather than silently bypassing them. The local-only execution adapter is now wired into both routes and checks the exact loaded Ollama digest before inference. The universal policy-aware dispatcher is still not implemented; frontier, Buddy-native, and custom external provider routes remain unavailable. The browser Buddy page is not yet wired to these authenticated conversation APIs. Before describing routing as end-to-end production enabled:

1. Route every model invocation through one shared server-side policy/dispatch contract; direct adapter calls must be denied unless supplied a validated policy decision.
2. Bind the authenticated owner preference to the task envelope and propagate it to every provider adapter and all 120 independent model targets.
3. For local Ollama, the adapter now compares the exact loaded model name and SHA-256 digest from the live `/api/tags` inventory against the backend allowlist on each request. Remaining verification includes source/license, context, privacy/data residency, quality, reliability, and current pricing metadata for each external provider.
4. Record per-task token usage, attributable cost or explicit unknown, latency, retries, selected route, fallback reason, and acceptance score without logging raw private prompts by default.
5. Add adapter contract tests, user/tenant isolation tests, route-policy tests, fallback tests, no-auto-paid-upgrade tests, and a representative 120-target routing conformance suite.
6. Measure baseline versus optimized cost and tokens per accepted task on the same locked holdouts before publishing savings claims.

Apply migrations/20261217_buddy_model_preferences.sql before deploying this code, using the deployment's approved database migration identity: `psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/20261217_buddy_model_preferences.sql`. Verify the table exists and RLS is enabled/forced before releasing the application. Until the migration is applied, preference reads/writes and the chat routing guard return unavailable rather than silently falling back.

The local adapter performs inference only against a backend-host loopback endpoint. It reports zero provider API billing, but local compute/electricity cost remains unmeasured. Preference editing itself performs no provider call, paid request, model training, checkpoint change, or production deployment.


## Quality-floor enforcement update
- The server selection planner now marks every candidate blocked when the caller's configured minimum quality is above zero and no signed, task-specific benchmark evidence is present.
- Catalog metadata fit is not a quality score and cannot satisfy the floor. The default 0.85 floor therefore fails closed until benchmark evidence is attached to the exact model/version and task category.
- Custom model selection matches either an exact catalog display name or an exact provider model ID; it does not accept unregistered arbitrary identifiers.


## Legacy chat bypass closure
- One-shot and streaming conversation routes now load the signed-in owner's saved routing preferences before dispatch.
- The legacy fixed-model OpenAI path is disabled unconditionally until a shared dispatcher can enforce the same exact-model, signed-quality, privacy, budget, and per-request approval checks.
- Unsupported or unavailable routes return a structured error with `providerCallExecuted: false`; they do not silently fall back to a paid model.
- This closes an unsafe bypass but does not restore general chat inference. Production promotion requires a policy-aware dispatcher and verified local/provider adapters.
