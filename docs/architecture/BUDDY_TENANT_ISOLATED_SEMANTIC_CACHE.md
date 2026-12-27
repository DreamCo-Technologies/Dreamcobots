# Buddy Tenant-Isolated Semantic and Exact Cache

**Status:** Initial implementation on an isolated review branch; not merged or runtime-certified.

## Architecture
- L1 exact: SHA-256 over tenant, principal, role, division, model revision, prompt/policy versions, context fingerprint and a case-preserving Unicode-normalized prompt.
- L2 semantic: injected local embedder with an immutable embedding model ID/revision, explicit opt-in, same complete scope and freshness key, default cosine threshold 0.94. Code/math-like prompts are blocked from semantic response reuse; unknown embedder revisions fail closed. Semantic lookup also requires the current prompt token count so savings accounting does not reuse the stored prompt's token estimate.
- L3 prefix optimization is a separate runtime/provider integration. Stable system/tool prefixes should precede dynamic inputs. Provider prompt caching and KV reuse are provider-specific, not guaranteed by this SQLite module.

## Privacy and freshness
Non-public entries (internal and private) are not persisted unless authenticated encryption callbacks are supplied. The callbacks must use managed keys and authenticated encryption; the included test callback is test-only. Sensitive content, declared secrets, side effects, non-deterministic requests and live-data requests bypass cache. The caller must update context fingerprint and freshness key when permissions or source snapshots change. Keyword volatility detection is only an additional bypass, not a freshness guarantee.

SQLite is local-first and restricts file permissions where supported. Production also needs encrypted storage/backups and vetted key management. Usage accounting is scoped to tenant, principal and division; no global usage-statistics API is exposed.

## Performance claims
40–70% token reduction and sub-15ms lookup are targets, not measured outcomes. Benchmark hit/false-hit rates, p50/p95/p99 latency, embedding overhead, contention, token savings and answer quality against a no-cache baseline.

## Scaling
SQLite remains the default. Redis/pgvector adapters may be added when measured concurrency or corpus size requires them, preserving scope, freshness, encryption and policy. Cloud services are not mandatory for local Buddy.
