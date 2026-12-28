-- Isolated prototype schema for DreamCo's existing foundry/local_rag retrieval owner.
-- This file is deliberately not in the production migration runner.
-- Initial embedding contract: 384 dimensions, model ID/version pinned per chunk.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS dreamco_knowledge_sources (
    source_id UUID PRIMARY KEY,
    owner_id TEXT NOT NULL,
    source_uri TEXT NOT NULL,
    source_kind TEXT NOT NULL,
    license_status TEXT NOT NULL CHECK (license_status IN ('approved', 'unknown_pending_review', 'blocked')),
    retrieval_permission BOOLEAN NOT NULL DEFAULT FALSE,
    training_permission BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (source_id, owner_id)
);

CREATE TABLE IF NOT EXISTS dreamco_knowledge_documents (
    document_id UUID PRIMARY KEY,
    source_id UUID NOT NULL,
    owner_id TEXT NOT NULL,
    document_version TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('draft', 'approved', 'blocked', 'stale')),
    content_hash CHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (document_id, source_id, owner_id, document_version),
    FOREIGN KEY (source_id, owner_id)
        REFERENCES dreamco_knowledge_sources (source_id, owner_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS dreamco_knowledge_chunks (
    chunk_id UUID PRIMARY KEY,
    document_id UUID NOT NULL,
    source_id UUID NOT NULL,
    owner_id TEXT NOT NULL,
    document_version TEXT NOT NULL,
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    content TEXT NOT NULL,
    content_hash CHAR(64) NOT NULL,
    embedding VECTOR(384),
    embedding_model_id TEXT,
    embedding_dimensions SMALLINT,
    classification TEXT NOT NULL DEFAULT 'internal'
        CHECK (classification IN ('public', 'internal', 'confidential', 'restricted')),
    search_vector TSVECTOR GENERATED ALWAYS AS (to_tsvector('simple', content)) STORED,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (document_id, document_version, chunk_index),
    FOREIGN KEY (document_id, source_id, owner_id, document_version)
        REFERENCES dreamco_knowledge_documents (document_id, source_id, owner_id, document_version)
        ON DELETE CASCADE,
    CHECK (
        (embedding IS NULL AND embedding_model_id IS NULL AND embedding_dimensions IS NULL)
        OR
        (embedding IS NOT NULL AND embedding_model_id IS NOT NULL AND embedding_dimensions = 384)
    )
);

CREATE INDEX IF NOT EXISTS dreamco_knowledge_chunks_owner_document_idx
    ON dreamco_knowledge_chunks (owner_id, document_id, document_version);
CREATE INDEX IF NOT EXISTS dreamco_knowledge_chunks_search_gin_idx
    ON dreamco_knowledge_chunks USING GIN (search_vector);
CREATE INDEX IF NOT EXISTS dreamco_knowledge_chunks_embedding_hnsw_idx
    ON dreamco_knowledge_chunks USING HNSW (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64)
    WHERE embedding IS NOT NULL;
CREATE INDEX IF NOT EXISTS dreamco_knowledge_sources_owner_idx
    ON dreamco_knowledge_sources (owner_id, source_id);

ALTER TABLE dreamco_knowledge_sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE dreamco_knowledge_sources FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS dreamco_knowledge_sources_owner_isolation ON dreamco_knowledge_sources;
CREATE POLICY dreamco_knowledge_sources_owner_isolation ON dreamco_knowledge_sources
    USING (owner_id = NULLIF(current_setting('app.owner_id', true), ''))
    WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), ''));

ALTER TABLE dreamco_knowledge_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE dreamco_knowledge_documents FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS dreamco_knowledge_documents_owner_isolation ON dreamco_knowledge_documents;
CREATE POLICY dreamco_knowledge_documents_owner_isolation ON dreamco_knowledge_documents
    USING (owner_id = NULLIF(current_setting('app.owner_id', true), ''))
    WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), ''));

ALTER TABLE dreamco_knowledge_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE dreamco_knowledge_chunks FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS dreamco_knowledge_chunks_owner_isolation ON dreamco_knowledge_chunks;
CREATE POLICY dreamco_knowledge_chunks_owner_isolation ON dreamco_knowledge_chunks
    USING (owner_id = NULLIF(current_setting('app.owner_id', true), ''))
    WITH CHECK (owner_id = NULLIF(current_setting('app.owner_id', true), ''));

COMMENT ON TABLE dreamco_knowledge_sources IS
    'Prototype only. Retrieval requires retrieval_permission and approved license status; training_permission is separate.';
COMMENT ON COLUMN dreamco_knowledge_chunks.embedding_model_id IS
    'Immutable embedding model/revision identifier; never mix vectors from different model revisions in one query.';
COMMENT ON COLUMN dreamco_knowledge_chunks.search_vector IS
    'Generated PostgreSQL full-text search vector for the lexical branch of hybrid retrieval.';
