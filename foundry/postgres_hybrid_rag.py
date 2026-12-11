"""Optional PostgreSQL FTS + pgvector hybrid retrieval adapter.

This is an isolated prototype adapter for the existing foundry/local_rag.py
retrieval owner. It is not selected by the default Buddy route and it never
creates schemas, ingests documents, calls an embedding provider, or trains.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Sequence

VECTOR_DIMENSIONS = 384
ALLOWED_CLASSIFICATIONS = frozenset({"public", "internal", "confidential"})
DEFAULT_CLASSIFICATIONS = ("public", "internal")
SCHEMA_PATH = Path(__file__).resolve().parent / "sql" / "pgvector_hybrid_retrieval_prototype.sql"

_HYBRID_SEARCH_SQL = """
WITH lexical_candidates AS (
    SELECT
        c.chunk_id,
        c.source_id,
        c.document_id,
        c.document_version,
        c.chunk_index,
        c.content,
        c.content_hash,
        s.source_uri,
        ts_rank_cd(c.search_vector, websearch_to_tsquery('simple', %(query_text)s)) AS lexical_score,
        row_number() OVER (
            ORDER BY
                ts_rank_cd(c.search_vector, websearch_to_tsquery('simple', %(query_text)s)) DESC,
                c.chunk_id
        ) AS lexical_rank
    FROM dreamco_knowledge_chunks AS c
    JOIN dreamco_knowledge_documents AS d
      ON d.document_id = c.document_id
     AND d.source_id = c.source_id
     AND d.owner_id = c.owner_id
     AND d.document_version = c.document_version
    JOIN dreamco_knowledge_sources AS s
      ON s.source_id = c.source_id
     AND s.owner_id = c.owner_id
    WHERE c.owner_id = %(owner_id)s
      AND d.status = 'approved'
      AND s.license_status = 'approved'
      AND s.retrieval_permission IS TRUE
      AND c.classification = ANY(%(allowed_classifications)s)
      AND c.search_vector @@ websearch_to_tsquery('simple', %(query_text)s)
    ORDER BY lexical_score DESC, c.chunk_id
    LIMIT %(candidate_limit)s
),
semantic_candidates AS (
    SELECT
        c.chunk_id,
        c.source_id,
        c.document_id,
        c.document_version,
        c.chunk_index,
        c.content,
        c.content_hash,
        s.source_uri,
        c.embedding <=> CAST(%(query_vector)s AS vector) AS cosine_distance,
        row_number() OVER (
            ORDER BY c.embedding <=> CAST(%(query_vector)s AS vector), c.chunk_id
        ) AS semantic_rank
    FROM dreamco_knowledge_chunks AS c
    JOIN dreamco_knowledge_documents AS d
      ON d.document_id = c.document_id
     AND d.source_id = c.source_id
     AND d.owner_id = c.owner_id
     AND d.document_version = c.document_version
    JOIN dreamco_knowledge_sources AS s
      ON s.source_id = c.source_id
     AND s.owner_id = c.owner_id
    WHERE CAST(%(query_vector)s AS vector) IS NOT NULL
      AND c.owner_id = %(owner_id)s
      AND d.status = 'approved'
      AND s.license_status = 'approved'
      AND s.retrieval_permission IS TRUE
      AND c.classification = ANY(%(allowed_classifications)s)
      AND c.embedding IS NOT NULL
      AND c.embedding_model_id = %(embedding_model_id)s
      AND c.embedding_dimensions = %(embedding_dimensions)s
    ORDER BY cosine_distance ASC, c.chunk_id
    LIMIT %(candidate_limit)s
),
fused AS (
    SELECT
        COALESCE(l.chunk_id, v.chunk_id) AS chunk_id,
        COALESCE(l.source_id, v.source_id) AS source_id,
        COALESCE(l.document_id, v.document_id) AS document_id,
        COALESCE(l.document_version, v.document_version) AS document_version,
        COALESCE(l.chunk_index, v.chunk_index) AS chunk_index,
        COALESCE(l.content, v.content) AS content,
        COALESCE(l.content_hash, v.content_hash) AS content_hash,
        COALESCE(l.source_uri, v.source_uri) AS source_uri,
        COALESCE(l.lexical_score, 0.0) AS lexical_score,
        COALESCE(v.cosine_distance, 1.0) AS cosine_distance,
        COALESCE(1.0 / (%(rrf_k)s + l.lexical_rank), 0.0)
          + COALESCE(1.0 / (%(rrf_k)s + v.semantic_rank), 0.0) AS rrf_score
    FROM lexical_candidates AS l
    FULL OUTER JOIN semantic_candidates AS v USING (chunk_id)
)
SELECT
    chunk_id,
    source_id,
    document_id,
    document_version,
    chunk_index,
    content,
    content_hash,
    source_uri,
    lexical_score,
    cosine_distance,
    rrf_score
FROM fused
ORDER BY rrf_score DESC, chunk_id ASC
LIMIT %(limit)s
"""


def _validate_search_request(
    owner_id: str,
    query_text: str,
    query_embedding: Sequence[float] | None,
    embedding_model_id: str | None,
    limit: int,
    rrf_k: int,
    allowed_classifications: Sequence[str],
) -> tuple[str, str, str | None, str | None, int, int, tuple[str, ...]]:
    if not isinstance(owner_id, str) or not owner_id.strip() or len(owner_id) > 256:
        raise ValueError("owner_id must contain 1..256 characters")
    if not isinstance(query_text, str) or not query_text.strip() or len(query_text) > 2_000:
        raise ValueError("query_text must contain 1..2000 characters")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
        raise ValueError("limit must be an integer between 1 and 50")
    if isinstance(rrf_k, bool) or not isinstance(rrf_k, int) or not 1 <= rrf_k <= 1_000:
        raise ValueError("rrf_k must be an integer between 1 and 1000")

    classifications = tuple(dict.fromkeys(allowed_classifications))
    if not classifications or any(value not in ALLOWED_CLASSIFICATIONS for value in classifications):
        raise ValueError("allowed_classifications must be a non-empty subset of public, internal, confidential")

    vector_literal = None
    if query_embedding is not None:
        values = list(query_embedding)
        if len(values) != VECTOR_DIMENSIONS:
            raise ValueError(f"query_embedding must contain exactly {VECTOR_DIMENSIONS} dimensions")
        if any(isinstance(value, bool) for value in values):
            raise ValueError("query_embedding values must be finite numbers")
        try:
            numeric = [float(value) for value in values]
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("query_embedding values must be finite numbers") from exc
        if any(not math.isfinite(value) for value in numeric):
            raise ValueError("query_embedding values must be finite numbers")
        if not isinstance(embedding_model_id, str) or not embedding_model_id.strip() or len(embedding_model_id) > 128:
            raise ValueError("embedding_model_id is required when query_embedding is supplied")
        vector_literal = "[" + ",".join(format(value, ".9g") for value in numeric) + "]"
    elif embedding_model_id is not None:
        raise ValueError("embedding_model_id must be omitted when query_embedding is absent")

    return (
        owner_id.strip(),
        query_text.strip(),
        vector_literal,
        embedding_model_id,
        limit,
        rrf_k,
        classifications,
    )


def connect_from_dsn(dsn: str):
    """Open an optional psycopg 3 connection without making it a core dependency."""
    if not isinstance(dsn, str) or not dsn.strip():
        raise ValueError("a PostgreSQL DSN is required")
    try:
        import psycopg
    except ImportError as exc:
        raise RuntimeError("install psycopg[binary] to use PostgreSQL hybrid retrieval") from exc
    return psycopg.connect(dsn)


def search_hybrid(
    connection: Any,
    *,
    owner_id: str,
    query_text: str,
    query_embedding: Sequence[float] | None = None,
    embedding_model_id: str | None = None,
    limit: int = 10,
    rrf_k: int = 60,
    allowed_classifications: Sequence[str] = DEFAULT_CLASSIFICATIONS,
) -> list[dict[str, Any]]:
    """Search approved, retrieval-authorized chunks with lexical/vector RRF.

    RLS is set transaction-locally for every call. Retrieval permission and
    training permission are separate: this function checks only retrieval
    permission and never grants or implies training permission.
    """
    (
        normalized_owner,
        normalized_query,
        vector_literal,
        model_id,
        normalized_limit,
        normalized_rrf_k,
        classifications,
    ) = _validate_search_request(
        owner_id,
        query_text,
        query_embedding,
        embedding_model_id,
        limit,
        rrf_k,
        allowed_classifications,
    )
    candidate_limit = min(200, max(normalized_limit * 4, normalized_limit))
    params = {
        "owner_id": normalized_owner,
        "query_text": normalized_query,
        "query_vector": vector_literal,
        "embedding_model_id": model_id,
        "embedding_dimensions": VECTOR_DIMENSIONS,
        "allowed_classifications": list(classifications),
        "candidate_limit": candidate_limit,
        "rrf_k": normalized_rrf_k,
        "limit": normalized_limit,
    }

    with connection.transaction():
        connection.execute(
            "SELECT set_config('app.owner_id', %(owner_id)s, true)",
            {"owner_id": normalized_owner},
        )
        connection.execute("SELECT set_config('hnsw.ef_search', '100', true)")
        cursor = connection.execute(_HYBRID_SEARCH_SQL, params)
        columns = [column.name for column in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]

    for row in results:
        row["citation"] = (
            f"{row['source_uri']}#document={row['document_id']}"
            f"&version={row['document_version']}&chunk={row['chunk_index']}"
        )
    return results
