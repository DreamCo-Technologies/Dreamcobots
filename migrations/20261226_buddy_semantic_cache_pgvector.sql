-- Optional distributed cache schema. Apply only after provisioning pgvector.
-- The SQLite cache remains the local-first default; this migration is never run automatically.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS buddy_semantic_cache (
    id BIGSERIAL PRIMARY KEY,
    scope_hash TEXT NOT NULL,
    exact_hash TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    principal_id TEXT NOT NULL,
    division_id TEXT NOT NULL,
    freshness_key TEXT NOT NULL,
    response_payload BYTEA NOT NULL,
    input_tokens INTEGER NOT NULL CHECK (input_tokens >= 0),
    output_tokens INTEGER NOT NULL CHECK (output_tokens >= 0),
    embedding VECTOR NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    UNIQUE (scope_hash, exact_hash)
);

CREATE INDEX IF NOT EXISTS idx_buddy_semantic_scope_fresh
    ON buddy_semantic_cache (scope_hash, freshness_key, expires_at);
CREATE INDEX IF NOT EXISTS idx_buddy_semantic_vector
    ON buddy_semantic_cache USING hnsw (embedding vector_cosine_ops);

ALTER TABLE buddy_semantic_cache ENABLE ROW LEVEL SECURITY;
ALTER TABLE buddy_semantic_cache FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS buddy_semantic_cache_actor_scope ON buddy_semantic_cache;
CREATE POLICY buddy_semantic_cache_actor_scope ON buddy_semantic_cache
    USING (
        tenant_id = current_setting('buddy.tenant_id', true)
        AND principal_id = current_setting('buddy.principal_id', true)
        AND division_id = current_setting('buddy.division_id', true)
    )
    WITH CHECK (
        tenant_id = current_setting('buddy.tenant_id', true)
        AND principal_id = current_setting('buddy.principal_id', true)
        AND division_id = current_setting('buddy.division_id', true)
    );
