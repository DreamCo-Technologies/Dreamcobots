# Buddy Tenant-Isolated Semantic and Exact Cache

**Status:** Implemented as opt-in components on an isolated review branch; not merged or production-certified. The FastAPI router factory is not mounted into the canonical chat service. No provider inference endpoint is silently intercepted; a host route must call `run_cached_inference` explicitly so identity, model pricing, token usage and policy remain visible.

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
- `run_cached_inference` verifies the cache scope against that identity, checks the model's server-side `CachePricing`, performs exact/semantic lookup, invokes inference only on a miss, and stores only a successful result with measured integer token usage.
- `CacheSavingsLedger` reports per-tenant, per-user and per-division hits, input/output tokens and estimated dollar savings using server-configured input/output USD-per-million rates tied to the exact model revision and pricing-version label. Savings are cost avoided at the supplied model rates, not revenue or provider-billed invoice reconciliation.
- `GET /api/cache/savings` exposes only the verified caller's own authorized division. Without a host-supplied verified identity, it returns 503. The current Buddy OS local app does not invent authentication.

## Redis and pgvector
- SQLite remains the default local backend.
- `RedisPgVectorCacheAdapter` is an async shared backend: Redis serves exact hits and shared usage counters; PostgreSQL/pgvector serves semantic candidates. The adapter applies tenant/principal/division row-level security and query scoping. Non-public entries require authenticated encryption for Redis exact payloads; semantic vectors are public-only.
- To opt into distributed mode, the host must inject an async Redis client, an asyncpg pool, the local embedder, and its vector dimension. Apply `migrations/20261226_buddy_semantic_cache_pgvector.sql` through the approved database migration process or call the adapter's explicit `ensure_schema` method before enabling traffic. App startup does not run schema migrations and no environment-variable auto-activation is implemented.
- Redis and PostgreSQL are optional. The savings ledger can use a host-supplied Redis client for shared telemetry while the response cache remains SQLite. These components are dependency-injected; they are not automatically activated from environment variables.

## Privacy and freshness
Non-public entries are not persisted unless authenticated encryption callbacks are supplied. Sensitive content, declared secrets, side effects, non-deterministic requests and live-data requests bypass cache. The caller must update context fingerprint and freshness key when permissions or source snapshots change. Keyword volatility detection is only an additional bypass, not a freshness guarantee.

## Performance claims
40–70% token reduction and sub-15ms lookup are targets, not measured outcomes. Benchmark hit/false-hit rates, p50/p95/p99 latency, embedding overhead, contention, token savings and answer quality against a no-cache baseline. No model training or inference quality improvement is implied.
