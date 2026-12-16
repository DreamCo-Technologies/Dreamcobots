from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest

from foundry.postgres_hybrid_rag import (
    SCHEMA_PATH,
    VECTOR_DIMENSIONS,
    _validate_search_request,
    search_hybrid,
)

DSN = os.getenv("DREAMCO_PGVECTOR_TEST_DSN")


def _vector(values: list[float]) -> str:
    return "[" + ",".join(str(value) for value in values) + "]"


def test_search_request_validation_rejects_wrong_dimensions_and_model_mixing():
    vector = [0.0] * VECTOR_DIMENSIONS
    with pytest.raises(ValueError, match="exactly 384"):
        _validate_search_request("owner-a", "query", vector[:-1], "embed-v1", 5, 60, ("internal",))
    with pytest.raises(ValueError, match="embedding_model_id is required"):
        _validate_search_request("owner-a", "query", vector, None, 5, 60, ("internal",))
    with pytest.raises(ValueError, match="must be omitted"):
        _validate_search_request("owner-a", "query", None, "embed-v1", 5, 60, ("internal",))
    with pytest.raises(ValueError, match="confidential"):
        _validate_search_request("owner-a", "query", None, None, 5, 60, ("restricted",))


@pytest.fixture(scope="module")
def pgvector_database():
    psycopg = pytest.importorskip("psycopg")
    if not DSN:
        raise RuntimeError("DREAMCO_PGVECTOR_TEST_DSN must be set for the explicit integration test run")
    admin = psycopg.connect(DSN, autocommit=True)
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    admin.execute(schema)
    admin.execute(
        "CREATE ROLE dreamco_hybrid_test_app NOLOGIN NOSUPERUSER NOBYPASSRLS"
    )
    admin.execute(
        "GRANT USAGE ON SCHEMA public TO dreamco_hybrid_test_app"
    )
    admin.execute(
        """
        GRANT SELECT ON dreamco_knowledge_sources,
                        dreamco_knowledge_documents,
                        dreamco_knowledge_chunks
        TO dreamco_hybrid_test_app
        """
    )
    admin.execute(
        """
        TRUNCATE dreamco_knowledge_chunks,
                 dreamco_knowledge_documents,
                 dreamco_knowledge_sources CASCADE
        """
    )

    owners = ("owner-a", "owner-b")
    source_ids: dict[str, uuid.UUID] = {}
    document_ids: dict[str, uuid.UUID] = {}
    for owner in owners:
        source_id = uuid.uuid4()
        document_id = uuid.uuid4()
        source_ids[owner] = source_id
        document_ids[owner] = document_id
        admin.execute(
            """
            INSERT INTO dreamco_knowledge_sources
                (source_id, owner_id, source_uri, source_kind, license_status,
                 retrieval_permission, training_permission)
            VALUES (%s, %s, %s, 'owner_authored', 'approved', TRUE, FALSE)
            """,
            (source_id, owner, f"dreamco://{owner}/approved-source"),
        )
        admin.execute(
            """
            INSERT INTO dreamco_knowledge_documents
                (document_id, source_id, owner_id, document_version, title, status, content_hash)
            VALUES (%s, %s, %s, 'v1', 'Approved retrieval fixture', 'approved', %s)
            """,
            (document_id, source_id, owner, "a" * 64),
        )
        embedding = [1.0] + [0.0] * (VECTOR_DIMENSIONS - 1)
        admin.execute(
            """
            INSERT INTO dreamco_knowledge_chunks
                (chunk_id, document_id, source_id, owner_id, document_version,
                 chunk_index, content, content_hash, embedding, embedding_model_id, embedding_dimensions)
            VALUES (%s, %s, %s, %s, 'v1', 0, %s, %s, %s::vector, 'test-embed-v1', 384)
            """,
            (
                uuid.uuid4(),
                document_id,
                source_id,
                owner,
                f"pgvector hybrid retrieval and PostgreSQL full text indexing for {owner}",
                "b" * 64,
                _vector(embedding),
            ),
        )

    # A matching phrase with no retrieval permission must never appear.
    denied_source = uuid.uuid4()
    denied_document = uuid.uuid4()
    admin.execute(
        """
        INSERT INTO dreamco_knowledge_sources
            (source_id, owner_id, source_uri, source_kind, license_status,
             retrieval_permission, training_permission)
        VALUES (%s, 'owner-a', 'dreamco://owner-a/denied-source',
                'owner_authored', 'unknown_pending_review', FALSE, FALSE)
        """,
        (denied_source,),
    )
    admin.execute(
        """
        INSERT INTO dreamco_knowledge_documents
            (document_id, source_id, owner_id, document_version, title, status, content_hash)
        VALUES (%s, %s, 'owner-a', 'v1', 'Not approved', 'approved', %s)
        """,
        (denied_document, denied_source, "c" * 64),
    )
    admin.execute(
        """
        INSERT INTO dreamco_knowledge_chunks
            (chunk_id, document_id, source_id, owner_id, document_version,
             chunk_index, content, content_hash)
        VALUES (%s, %s, %s, 'owner-a', 'v1', 0,
                'pgvector hybrid retrieval secret denied content', %s)
        """,
        (uuid.uuid4(), denied_document, denied_source, "d" * 64),
    )
    admin.close()
    yield DSN
    cleanup = psycopg.connect(DSN, autocommit=True)
    cleanup.execute(
        "DROP TABLE IF EXISTS dreamco_knowledge_chunks, dreamco_knowledge_documents, dreamco_knowledge_sources CASCADE"
    )
    cleanup.execute("REVOKE USAGE ON SCHEMA public FROM dreamco_hybrid_test_app")
    cleanup.execute("DROP ROLE IF EXISTS dreamco_hybrid_test_app")
    cleanup.close()


def _app_connection(psycopg, dsn: str):
    connection = psycopg.connect(dsn, autocommit=True)
    connection.execute("SET ROLE dreamco_hybrid_test_app")
    return connection


def test_hybrid_search_fuses_lexical_and_vector_candidates_with_owner_rls(pgvector_database):
    psycopg = pytest.importorskip("psycopg")
    query_embedding = [1.0] + [0.0] * (VECTOR_DIMENSIONS - 1)
    with _app_connection(psycopg, pgvector_database) as connection:
        results = search_hybrid(
            connection,
            owner_id="owner-a",
            query_text="pgvector hybrid retrieval",
            query_embedding=query_embedding,
            embedding_model_id="test-embed-v1",
            limit=5,
        )
    assert len(results) == 1
    assert results[0]["source_uri"] == "dreamco://owner-a/approved-source"
    assert results[0]["lexical_score"] > 0
    assert results[0]["rrf_score"] > 0
    assert "version=v1" in results[0]["citation"]


def test_owner_scope_and_retrieval_permission_are_enforced_independently(pgvector_database):
    psycopg = pytest.importorskip("psycopg")
    with _app_connection(psycopg, pgvector_database) as connection:
        owner_b = search_hybrid(
            connection,
            owner_id="owner-b",
            query_text="pgvector hybrid retrieval",
            limit=5,
        )
    with _app_connection(psycopg, pgvector_database) as connection:
        owner_a = search_hybrid(
            connection,
            owner_id="owner-a",
            query_text="pgvector hybrid retrieval",
            limit=10,
        )
    assert len(owner_b) == 1
    assert owner_b[0]["source_uri"] == "dreamco://owner-b/approved-source"
    assert len(owner_a) == 1
    assert "denied" not in owner_a[0]["source_uri"]


def test_vector_search_requires_exact_embedding_model_revision(pgvector_database):
    psycopg = pytest.importorskip("psycopg")
    query_embedding = [1.0] + [0.0] * (VECTOR_DIMENSIONS - 1)
    with _app_connection(psycopg, pgvector_database) as connection:
        results = search_hybrid(
            connection,
            owner_id="owner-a",
            query_text="phrase with no lexical overlap",
            query_embedding=query_embedding,
            embedding_model_id="different-embedding-revision",
            limit=5,
        )
    assert results == []
