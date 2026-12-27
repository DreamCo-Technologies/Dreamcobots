# Buddy Cache Runtime Integration

**Status:** Implemented as an opt-in Python integration module on the review branch. Not mounted into the canonical chat service and not production-certified.

## Local ONNX semantic embeddings

- `buddy_cache_embeddings.py` provides a direct ONNX Runtime adapter and a Sentence-Transformers adapter, both restricted to pre-downloaded local model snapshots and CPU execution.
- No model download, hosted embedding API, or paid embedding provider is used at runtime.
- `LocalONNXEmbedder` and `LocalSentenceTransformerEmbedder` load an existing local snapshot, force CPU execution, hash the model and tokenizer assets for revision identity, and do not fetch from a model hub. Use the model's own tokenizer for `input_token_count` before enabling semantic reuse.
- Semantic matching remains opt-in and should use a conservative similarity threshold plus exact scope, policy, model and freshness checks.
- The model must be downloaded and license-reviewed before the local feature is enabled. Missing model/dependencies fail closed.

## FastAPI inference wrapper and savings

- `buddy_cache_fastapi.py` provides identity middleware, a fail-closed `run_cached_inference` wrapper, and an authenticated `/api/cache/savings` route.
- The middleware reads only `request.state.authenticated_principal`, `authorized_role`, and `authorized_division_id` populated by the host's verified authentication and membership middleware. It never derives tenant, principal, role or division from client headers, query parameters or request bodies. Install it after the host authentication and authorization middleware.
- The wrapper supports synchronous SQLite and asynchronous Redis/pgvector cache adapters. The savings ledger supports local SQLite or shared Redis hashes, uses async-safe operations, stores no prompts or responses, and records tenant, principal, division, model, cache layer, saved token counts, pricing version and USD savings.
- Dollar savings are computed from server-configured per-model-revision input/output prices using integer nano-USD accounting. They are measured from successful cache hits against the configured price schedule, not provider invoices or guaranteed cash savings.
- Exact cache hits use the token counts stored with the original result. Semantic hits require an actual query token count from the model tokenizer. The wrapper defaults request classification to private and semantic lookup to disabled. Enabling semantic reuse requires an actual query token count from the model tokenizer; it never guesses token counts.
- Only cache-served requests record savings. A cache miss records zero savings.

## Redis + pgvector adapter

- `buddy_cache_backends.py` provides an optional async Redis exact-cache + PostgreSQL/pgvector semantic-cache adapter.
- Redis is used for shared exact entries across workers; pgvector is used for semantic candidates with an explicit tenant/principal/division scope hash, freshness key and expiry.
- The adapter is dependency-injected; it does not connect to a service or provision infrastructure during import. PostgreSQL uses explicit actor-scoped transaction settings plus forced row-level security policies; provision the app role as a non-superuser and verify policy behavior in integration tests.
- Public-classification entries only are eligible for pgvector semantic persistence by default. Non-public exact entries require authenticated encryption callbacks and stay in Redis. Sensitive, live-data, secret-bearing, non-deterministic and side-effecting requests bypass caching. The FastAPI wrapper defaults classification to private; callers must explicitly classify a request as public before unencrypted public caching is allowed.
- Redis keys are namespaced and TTL-bound. PostgreSQL schema/index creation is an explicit operator action. Use database credentials with least privilege and enforce PostgreSQL row-level security in deployment.
- Redis/pgvector are optional scaling components. SQLite remains the local-first default.

## Runtime boundary

The existing repository contract identifies Express/TypeScript as the canonical chat runtime and says the Python FastAPI service is optional. The savings router is mounted in Buddy OS, but no canonical provider inference endpoint calls run_cached_inference yet. The organization-membership resolver is not yet established end-to-end for the Python provider runtime, so cache reuse remains unavailable until verified tenant/principal/role/division claims are passed through. Production chat wiring requires the canonical authenticated membership resolver, a reviewed model-revision price schedule, a model tokenizer, explicit migration application, encryption key management for non-public entries, dependency installation, and multi-worker integration tests.

## Required optional dependencies

Install only for the selected deployment:
- Local ONNX: `onnxruntime`, `transformers`, `numpy`, and optionally `sentence-transformers`.
- Distributed adapter: `redis` (async client), `asyncpg`, and PostgreSQL's `vector` extension.

No dependency is mandatory for SQLite-only local mode.
