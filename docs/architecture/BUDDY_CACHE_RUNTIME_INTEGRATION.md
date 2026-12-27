# Buddy Cache Runtime Integration

**Status:** Implemented as an opt-in Python integration module on the review branch. Not mounted into the canonical chat service and not production-certified.

## Local ONNX semantic embeddings

- `buddy_local_embedder.py` loads a pre-downloaded Sentence-Transformers model with its ONNX backend, CPU execution and `local_files_only=True`.
- No model download, hosted embedding API, or paid embedding provider is used at runtime.
- The model ID and immutable revision are required and must match the `CacheScope` fields. Construct the runtime with `embedding_model_id=embedder.model_id`, `embedding_model_revision=embedder.revision`, and a model-specific `tokenizer_fn` to enable semantic matching.
- Semantic matching remains opt-in and should use a conservative similarity threshold plus exact scope, policy, model and freshness checks.
- The model must be downloaded and license-reviewed before the local feature is enabled. Missing model/dependencies fail closed.

## FastAPI inference wrapper and savings

- `buddy_cache_runtime.py` wraps a real inference callback, requires measured input/output token counts, and exposes a usage route factory.
- The route requires an injected dependency returning a server-verified `CacheActor`. Never derive tenant, principal, role or division from request JSON or headers that are not validated by the canonical auth system.
- The wrapper supports both synchronous SQLite and asynchronous Redis/pgvector cache adapters. The savings ledger stores no prompts or responses. It records tenant, principal, division, model, cache layer, saved token counts, configured price schedule ID, timestamp and estimated USD savings.
- Dollar savings are computed from server-configured per-model input/output prices. They are estimates against that price schedule, not provider invoices or guaranteed cash savings.
- Exact cache hits use the token counts stored with the original result. Semantic hits require an actual query token count from the model tokenizer. The current wrapper intentionally disables semantic lookup until a tokenizer adapter is injected; it never guesses token counts.
- Only cache-served requests record savings. A cache miss records zero savings.

## Redis + pgvector adapter

- `buddy_cache_backends.py` provides an optional async Redis exact-cache + PostgreSQL/pgvector semantic-cache adapter.
- Redis is used for shared exact entries across workers; pgvector is used for semantic candidates with an explicit tenant/principal/division scope hash, freshness key and expiry.
- The adapter is dependency-injected; it does not connect to a service or provision infrastructure during import. PostgreSQL uses explicit actor-scoped transaction settings plus forced row-level security policies; provision the app role as a non-superuser and verify policy behavior in integration tests.
- Public-classification entries only are eligible for pgvector semantic persistence by default. Non-public exact entries require authenticated encryption callbacks and stay in Redis. Sensitive, live-data, secret-bearing, non-deterministic and side-effecting requests bypass caching.
- Redis keys are namespaced and TTL-bound. PostgreSQL schema/index creation is an explicit operator action. Use database credentials with least privilege and enforce PostgreSQL row-level security in deployment.
- Redis/pgvector are optional scaling components. SQLite remains the local-first default.

## Runtime boundary

The existing repository contract identifies Express/TypeScript as the canonical chat runtime and says the Python FastAPI service is optional. The tenant-boundary contract also says a verified organization membership resolver is not yet implemented. Therefore this PR adds reusable, injectable components but does not mount them into production chat routes. Production wiring requires the canonical authenticated membership resolver, a reviewed model price schedule, a tokenizer adapter, migrations, encrypted persistence, dependency installation, and multi-worker integration tests.

## Required optional dependencies

Install only for the selected deployment:
- Local ONNX: `sentence-transformers[onnx]` and its supported ONNX Runtime dependencies.
- Distributed adapter: `redis` (async client), `asyncpg`, and PostgreSQL's `vector` extension.

No dependency is mandatory for SQLite-only local mode.
