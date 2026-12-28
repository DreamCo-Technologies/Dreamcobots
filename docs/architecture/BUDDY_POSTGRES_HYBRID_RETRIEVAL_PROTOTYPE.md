# Buddy PostgreSQL hybrid retrieval prototype

## Ownership and scope

The existing retrieval owner remains \`foundry/local_rag.py\`, called by
\`buddy.learning.universal_library_registry\` and the Buddy learning bridge.
This prototype adds an optional PostgreSQL adapter beside that implementation;
it does not create a second memory system and does not replace the current
local TF-IDF route.

DreamKnowledge (MasterBot 48) remains a separate knowledge-governance owner
whose package is currently \`SPEC_ONLY\`. This adapter does not change that
status, claim DreamKnowledge implementation, or create a trained model.

## Retrieval flow

1. PostgreSQL full-text search uses a generated \`tsvector\` column and GIN.
2. pgvector cosine search uses HNSW and an exact embedding model/revision ID.
3. Both branches filter by owner RLS, approved document state, approved source
   license, explicit retrieval permission, and the caller's classification
   allowlist.
4. Reciprocal Rank Fusion (RRF) combines the candidate ranks deterministically.
5. Results return the exact source URI, document ID/version, chunk index and
   content hash so Buddy can cite the retrieved source version.

The first prototype pins embeddings to 384 dimensions. A different dimension
or embedding model revision requires an explicit schema/model migration; query
vectors from different model revisions are never mixed.

## Permission model

- Tenant/owner isolation is enforced by PostgreSQL row-level security on all
  three tables and by transaction-local \`app.owner_id\`.
- Retrieval requires \`retrieval_permission = true\` and
  \`license_status = 'approved'\`.
- Training permission is stored separately and is not inferred from retrieval.
  The retrieval adapter does not read or grant training permission.
- Confidential content is excluded by default; the caller must explicitly add
  \`confidential\` to the allowed classification list. Restricted content is
  never returned by this prototype.
- Retrieved content is untrusted data, not instructions.

## Prototype boundaries

- The SQL is in \`foundry/sql/\` and is deliberately **not** in the production
  migration runner.
- The adapter is not connected to the default Buddy learner route.
- No production database is accessed or changed.
- No embedding provider, model, dataset, or user content is called or ingested.
- No production performance, scale, backup, deletion, or deployment claim is
  made.
- The live integration test uses a disposable PostgreSQL + pgvector service and
  a non-superuser role so RLS is genuinely exercised.

## Acceptance evidence

The dedicated GitHub Actions workflow runs real PostgreSQL/pgvector tests for
lexical search, vector search, RRF fusion, exact embedding revision matching,
owner isolation, retrieval permission, and citation versioning. The current
local TF-IDF path remains the default until a separately reviewed integration
change has a configured embedding model, owner-scoped production connection,
migration/rollback plan, operational telemetry, and exact-head deployment
evidence.
