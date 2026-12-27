-- Explicit operator migration for Redis + pgvector deployments.
-- dreamco:requires-extension vector
-- This checked-in migration targets the default 384-dimensional local embedder.
-- Provision pgvector and review backup/retention policy before applying.
-- A non-login privilege role is created below. Create the application's login role
-- through your secret manager, then grant buddy_cache_runtime membership to it.
-- The login role must not own this table, be a superuser, or have BYPASSRLS.
-- Do not grant table or sequence privileges to PUBLIC.
-- The HNSW cosine index requires a fixed vector dimension; keep this aligned with BUDDY_CACHE_EMBEDDING_DIMENSIONS.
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
    embedding VECTOR(384) NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    UNIQUE (scope_hash, exact_hash)
);

CREATE INDEX IF NOT EXISTS idx_buddy_semantic_scope_fresh
    ON buddy_semantic_cache (scope_hash, freshness_key, expires_at);
CREATE INDEX IF NOT EXISTS idx_buddy_semantic_vector
    ON buddy_semantic_cache USING hnsw (embedding vector_cosine_ops);

ALTER TABLE buddy_semantic_cache ENABLE ROW LEVEL SECURITY;
ALTER TABLE buddy_semantic_cache FORCE ROW LEVEL SECURITY;

DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname=current_schema()
          AND tablename='buddy_semantic_cache'
          AND policyname='buddy_semantic_cache_actor_scope'
    ) THEN
        CREATE POLICY buddy_semantic_cache_actor_scope
        ON buddy_semantic_cache
        USING (tenant_id=current_setting('buddy.tenant_id', true)
           AND principal_id=current_setting('buddy.principal_id', true)
           AND division_id=current_setting('buddy.division_id', true))
        WITH CHECK (tenant_id=current_setting('buddy.tenant_id', true)
           AND principal_id=current_setting('buddy.principal_id', true)
           AND division_id=current_setting('buddy.division_id', true));
    END IF;
END $$;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='buddy_cache_runtime') THEN
        CREATE ROLE buddy_cache_runtime NOLOGIN NOSUPERUSER NOBYPASSRLS;
    ELSIF EXISTS (
        SELECT 1 FROM pg_roles
        WHERE rolname='buddy_cache_runtime'
          AND (rolsuper OR rolbypassrls OR rolcanlogin)
    ) THEN
        RAISE EXCEPTION 'buddy_cache_runtime must remain NOLOGIN, NOSUPERUSER and NOBYPASSRLS';
    END IF;
END $$;

DO $$ BEGIN
    EXECUTE format('GRANT USAGE ON SCHEMA %I TO buddy_cache_runtime', current_schema());
END $$;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE buddy_semantic_cache TO buddy_cache_runtime;
GRANT USAGE ON SEQUENCE buddy_semantic_cache_id_seq TO buddy_cache_runtime;
