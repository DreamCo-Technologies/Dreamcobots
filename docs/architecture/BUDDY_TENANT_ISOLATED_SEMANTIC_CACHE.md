# Buddy Tenant-Isolated Semantic and Exact Cache

**Status:** Implemented as opt-in components on an isolated review branch; not merged or production-certified. The savings router is mounted in the optional Buddy OS FastAPI app, but the inference wrapper is not wired into the canonical Express chat or provider routes. No provider inference endpoint is silently intercepted; a host route must call `run_cached_inference` explicitly so identity, model pricing, token usage and policy remain visible.

## Three cache tiers
- **L1 exact:** SHA-256 over tenant, principal, role, division, model revision, prompt/policy versions, context fingerprint, embedding model revision, classification and a case-preserving Unicode-normalized prompt.
- **L2 semantic:** local injected embedder with immutable model ID/revision, explicit opt-in, same complete scope and freshness key, default cosine threshold 0.94. Code/math-like prompts are blocked; unknown embedder revisions and unknown semantic query token counts fail closed.
- **L3 prefix optimization:** separate provider/runtime integration. Stable system/tool prefixes should precede dynamic inputs. Provider prompt caching and KV reuse are provider-specific; this module does not claim provider discounts or KV reuse.

## Local embeddings
- `LocalONNXEmbedder` runs an existing local ONNX graph with a local tokenizer, CPU provider, masked mean pooling and L2 normalization.
- `LocalSentenceTransformerEmbedder` loads an existing local Sentence-Transformers snapshot in ONNX or CPU torch mode.
- Both use local-only loading and never download models. Set `BUDDY_CACHE_EMBEDDING_MODEL_DIR`; optionally set `BUDDY_CACHE_EMBEDDER_BACKEND=onnx|sentence-transformers`. Install `requirements-cache-optional.txt` only when enabling embeddings.

## FastAPI and measured savings
- `BuddyCacheIdentityMiddleware` reads only trusted `request.state` populated by host authentication middleware. It never trusts tenant/user/role/division headers or request payload claims.
- `run_cached_inference` verifies the cache scope against that identity, checks the model's server-side `CachePricing`, performs exact/semantic lookup, invokes inference only on a miss, and stores only a successful result with measured integer token usage. `run_cached_provider_completion` wraps the existing `buddy.models.provider_runtime.chat_completion` adapter; it revalidates the paid-use approval before every lookup (including hits), keys on the canonical full message array, and only stores responses with measured prompt/completion token usage. The Buddy OS app exposes this helper through `app.state.buddy_run_cached_provider_completion` for authenticated host routes to call.
- `CacheSavingsLedger` reports per-tenant, per-user and per-division hits, input/output tokens and estimated dollar savings using server-configured input/output USD-per-million rates tied to the exact model revision and pricing-version label. Savings are cost avoided at the supplied model rates, not revenue or provider-billed invoice reconciliation.
- `GET /api/cache/savings` always returns the verified caller's own user-level totals. It returns a tenant-and-division aggregate only when upstream authentication middleware sets the trusted boolean `request.state.can_view_division_metrics = True`; ordinary members do not receive cross-user division totals. Without a host-supplied verified identity, it returns 503. The current Buddy OS local app does not invent authentication; until its host authentication middleware populates the required trusted request state, the savings route remains unavailable.

## Redis and pgvector
- SQLite remains the default local backend.
- `RedisPgVectorCacheAdapter` is an async shared backend: Redis serves exact hits and shared usage counters; PostgreSQL/pgvector serves semantic candidates. The adapter applies tenant/principal/division row-level security and query scoping. Startup verifies the installed policy predicates and rejects PostgreSQL superuser or BYPASSRLS runtime roles. Non-public entries require authenticated encryption for Redis exact payloads; semantic vectors are public-only.
- The Buddy OS local app supports explicit environment configuration: `BUDDY_CACHE_EMBEDDING_MODEL_DIR`, `BUDDY_CACHE_EMBEDDER_BACKEND`, `BUDDY_CACHE_SQLITE_PATH`, `BUDDY_CACHE_SAVINGS_DB`, `BUDDY_CACHE_REDIS_URL`, `BUDDY_CACHE_POSTGRES_DSN`, `BUDDY_CACHE_EMBEDDING_DIMENSIONS`, and `BUDDY_CACHE_POSTGRES_POOL_MAX`. A Redis URL alone shares savings telemetry while the response cache remains SQLite. A PostgreSQL DSN activates distributed mode and requires Redis, a preinstalled local embedder, and an explicit vector dimension. App startup does not run schema migrations: apply `migrations/20261226_buddy_semantic_cache_pgvector.sql` through the approved migration process before traffic. Startup verifies the pgvector extension, forced RLS, actor policy predicates, and non-superuser/non-BYPASSRLS app role before activating the distributed backend.
- Redis and PostgreSQL remain optional. Partial distributed configuration fails startup rather than silently falling back. The Buddy OS app closes only the Redis and PostgreSQL clients it creates. The local SQLite mode remains the default and requires no extra dependencies.

## Privacy and freshness
Non-public entries are not persisted unless authenticated encryption callbacks are supplied. Sensitive content, declared secrets, side effects, non-deterministic requests and live-data requests bypass cache. The caller must update context fingerprint and freshness key when permissions or source snapshots change. Keyword volatility detection is only an additional bypass, not a freshness guarantee.

## Performance claims
40–70% token reduction and sub-15ms lookup are targets, not measured outcomes. Benchmark hit/false-hit rates, p50/p95/p99 latency, embedding overhead, contention, token savings and answer quality against a no-cache baseline. No model training or inference quality improvement is implied.
