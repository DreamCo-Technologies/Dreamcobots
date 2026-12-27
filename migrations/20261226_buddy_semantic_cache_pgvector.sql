-- Apply explicitly after provisioning pgvector. No extension or production migration is run by Buddy.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS buddy_semantic_cache_entries (
    id BIGSERIAL PRIMARY KEY,
    scope_hash TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    principal_id TEXT NOT NULL,
    division_id TEXT NOT NULL,
    exact_hash TEXT NOT NULL,
    freshness_key TEXT NOT NULL,
    prompt_payload BYTEA NOT NULL,
    response_payload BYTEA NOT NULL,
    embedding VECTOR NOT NULL,
    input_tokens INTEGER NOT NULL CHECK (input_tokens >= 0),
    output_tokens INTEGER NOT NULL CHECK (output_tokens >= 0),
    hit_count BIGINT NOT NULL DEFAULT 0,
    created_at DOUBLE PRECISION NOT NULL,
    expires_at DOUBLE PRECISION NOT NULL,
    UNIQUE (scope_hash, exact_hash)
);

CREATE INDEX IF NOT EXISTS idx_buddy_semantic_cache_scope_freshness
    ON buddy_semantic_cache_entries (scope_hash, freshness_key, expires_at);
CREATE INDEX IF NOT EXISTS idx_buddy_semantic_cache_owner_division
    ON buddy_semantic_cache_entries (tenant_id, principal_id, division_id);
CREATE INDEX IF NOT EXISTS idx_buddy_semantic_cache_embedding
    ON buddy_semantic_cache_entries USING hnsw (embedding vector_cosine_ops);
