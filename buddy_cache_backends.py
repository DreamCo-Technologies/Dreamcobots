"""Optional async Redis exact cache + PostgreSQL/pgvector semantic adapter."""

from __future__ import annotations

import base64
import json
import math
import re
import time
from collections.abc import Callable

from buddy_semantic_cache import CacheResult, IntelligentTokenCache


def is_actor_scoped_policy(expression) -> bool:
    """Accept only PostgreSQL's exact conjunctive actor predicate."""
    if not isinstance(expression, str):
        return False
    # Whitespace and casts outside quoted setting names are presentation only.
    # Preserve the literals exactly; a different key is not the reviewed policy.
    parts = re.split(r"('(?:[^']|'')*')", expression)
    normalized = "".join(
        part if i % 2 else re.sub(r"[\s()]+", "", part.lower()).replace("::text", "")
        for i, part in enumerate(parts)
    )
    expected = (
        "tenant_id=current_setting('buddy.tenant_id',true)"
        "andprincipal_id=current_setting('buddy.principal_id',true)"
        "anddivision_id=current_setting('buddy.division_id',true)"
    )
    return normalized == expected.replace("(", "").replace(")", "")


def validate_pgvector_schema_state(schema_state, dimensions):
    """Reject missing schema, privilege, policy, typmod, or cosine-index evidence."""
    if not schema_state:
        raise RuntimeError("pgvector cache schema is unavailable")
    required = (
        "vector_extension",
        "rls_enabled",
        "rls_forced",
        "can_use_schema",
        "can_select",
        "can_insert",
        "can_update",
        "can_delete",
        "can_use_id_sequence",
        "vector_index_ready",
    )
    if (
        not all(schema_state.get(key) is True for key in required)
        or not is_actor_scoped_policy(schema_state.get("actor_policy_qual"))
        or not is_actor_scoped_policy(schema_state.get("actor_policy_check"))
        or schema_state.get("actor_policy_permissive") != "PERMISSIVE"
        or schema_state.get("actor_policy_command") != "ALL"
        or list(schema_state.get("actor_policy_roles") or []) != ["public"]
        or schema_state.get("policy_count") != 1
        or schema_state.get("required_column_count") != 12
        or schema_state.get("embedding_type") != f"vector({dimensions})"
    ):
        raise RuntimeError(
            "Apply the reviewed pgvector migration and verify RLS, grants and vector dimension"
        )


class RedisPgVectorCacheAdapter:
    """Shared multi-worker backend; clients/pool are injected and lifecycle-managed elsewhere.

    Redis handles exact cache hits. PostgreSQL/pgvector handles semantic candidates.
    Semantic vectors are persisted only for public-classification entries by default.
    """

    VOLATILE = IntelligentTokenCache.VOLATILE
    CODE_MATH = IntelligentTokenCache.CODE_MATH

    def __init__(
        self,
        redis_client,
        postgres_pool,
        *,
        embed_fn: Callable[[str], object],
        vector_dimensions: int,
        similarity_threshold: float = 0.94,
        default_ttl_seconds: int = 604800,
        key_prefix: str = "buddy:cache:v1",
        protect_fn=None,
        unprotect_fn=None,
        clock=time.time,
        close_clients: bool = False,
    ):
        if type(vector_dimensions) is not int or not 1 <= vector_dimensions <= 2000:
            raise ValueError(
                "vector_dimensions must be an integer from 1 to 2000 for pgvector HNSW"
            )
        if (
            isinstance(similarity_threshold, bool)
            or not isinstance(similarity_threshold, (int, float))
            or not math.isfinite(similarity_threshold)
            or not 0 <= similarity_threshold <= 1
            or isinstance(default_ttl_seconds, bool)
            or not isinstance(default_ttl_seconds, int)
            or default_ttl_seconds <= 0
        ):
            raise ValueError("invalid similarity threshold or TTL")
        if (protect_fn is None) != (unprotect_fn is None):
            raise ValueError("encryption callbacks must be paired")
        if not key_prefix or any(ch.isspace() for ch in key_prefix):
            raise ValueError("key_prefix must be a non-empty token")
        self.redis = redis_client
        self.pg = postgres_pool
        self.embed_fn = embed_fn
        self.dimensions = vector_dimensions
        self.threshold = similarity_threshold
        self.ttl = default_ttl_seconds
        self.prefix = key_prefix
        self.protect_fn = protect_fn
        self.unprotect_fn = unprotect_fn
        self.clock = clock
        self.close_clients = close_clients

    async def verify_runtime_role(self):
        """Reject superuser/BYPASSRLS connections before using the tenant cache."""
        async with self.pg.acquire() as conn:
            role = await conn.fetchrow(
                """SELECT
                runtime_role.rolsuper, runtime_role.rolbypassrls,
                (cache_table.relowner = runtime_role.oid
                 OR pg_has_role(runtime_role.oid, cache_table.relowner, 'MEMBER')) AS owns_cache_table
                FROM pg_roles AS runtime_role
                JOIN pg_class AS cache_table
                  ON cache_table.oid=to_regclass('buddy_semantic_cache')
                WHERE runtime_role.rolname=current_user"""
            )
        if (
            role is None
            or bool(role["rolsuper"])
            or bool(role["rolbypassrls"])
            or bool(role["owns_cache_table"])
        ):
            raise PermissionError(
                "pgvector cache runtime role must be non-superuser, non-owner, and without BYPASSRLS"
            )

    async def ensure_schema(self):
        """Explicit operator migration; never runs automatically during import."""
        async with self.pg.acquire() as conn:
            await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            await conn.execute(
                f"""CREATE TABLE IF NOT EXISTS buddy_semantic_cache (
                id BIGSERIAL PRIMARY KEY,
                scope_hash TEXT NOT NULL,
                exact_hash TEXT NOT NULL,
                tenant_id TEXT NOT NULL,
                principal_id TEXT NOT NULL,
                division_id TEXT NOT NULL,
                freshness_key TEXT NOT NULL,
                response_payload BYTEA NOT NULL,
                input_tokens INTEGER NOT NULL CHECK(input_tokens >= 0),
                output_tokens INTEGER NOT NULL CHECK(output_tokens >= 0),
                embedding vector({self.dimensions}) NOT NULL,
                expires_at TIMESTAMPTZ NOT NULL,
                UNIQUE(scope_hash, exact_hash)
            )"""
            )
            await conn.execute(
                """CREATE INDEX IF NOT EXISTS idx_buddy_semantic_scope_fresh
                ON buddy_semantic_cache(scope_hash, freshness_key, expires_at)"""
            )
            await conn.execute(
                """CREATE INDEX IF NOT EXISTS idx_buddy_semantic_vector
                ON buddy_semantic_cache USING hnsw (embedding vector_cosine_ops)"""
            )
            await conn.execute(
                "ALTER TABLE buddy_semantic_cache ENABLE ROW LEVEL SECURITY"
            )
            await conn.execute(
                "ALTER TABLE buddy_semantic_cache FORCE ROW LEVEL SECURITY"
            )
            await conn.execute(
                """DO $$ BEGIN
                IF NOT EXISTS (SELECT 1 FROM pg_policies
                    WHERE schemaname=current_schema()
                      AND tablename='buddy_semantic_cache'
                      AND policyname='buddy_semantic_cache_actor_scope') THEN
                    CREATE POLICY buddy_semantic_cache_actor_scope
                    ON buddy_semantic_cache
                    USING (tenant_id = current_setting('buddy.tenant_id', true)
                       AND principal_id = current_setting('buddy.principal_id', true)
                       AND division_id = current_setting('buddy.division_id', true))
                    WITH CHECK (tenant_id = current_setting('buddy.tenant_id', true)
                       AND principal_id = current_setting('buddy.principal_id', true)
                       AND division_id = current_setting('buddy.division_id', true));
                END IF;
            END $$"""
            )
            await conn.execute(
                """DO $$ BEGIN
                IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='buddy_cache_runtime') THEN
                    CREATE ROLE buddy_cache_runtime NOLOGIN NOSUPERUSER NOBYPASSRLS;
                ELSIF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='buddy_cache_runtime'
                    AND (rolsuper OR rolbypassrls OR rolcanlogin)) THEN
                    RAISE EXCEPTION 'buddy_cache_runtime must remain NOLOGIN, NOSUPERUSER and NOBYPASSRLS';
                END IF;
            END $$"""
            )
            await conn.execute(
                """DO $$ BEGIN
                EXECUTE format('GRANT USAGE ON SCHEMA %I TO buddy_cache_runtime', current_schema());
            END $$"""
            )
            await conn.execute(
                "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE buddy_semantic_cache TO buddy_cache_runtime"
            )
            await conn.execute(
                "GRANT USAGE ON SEQUENCE buddy_semantic_cache_id_seq TO buddy_cache_runtime"
            )

    @staticmethod
    def _freshness_hash(value: str) -> str:
        import hashlib

        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    def _redis_key(self, scope_hash: str, exact_hash: str, freshness_key: str) -> str:
        return f"{self.prefix}:exact:{scope_hash}:{exact_hash}:{self._freshness_hash(freshness_key)}"

    @staticmethod
    def _vector(prompt, embed_fn, dimensions):
        values = IntelligentTokenCache._vector(embed_fn, prompt)
        if len(values) != dimensions:
            raise ValueError("embedding dimension does not match pgvector schema")
        if any(not math.isfinite(value) for value in values):
            raise ValueError("embedding contains non-finite values")
        return values

    def _embedder_matches_scope(self, scope) -> bool:
        actual_id = getattr(self.embed_fn, "model_id", None)
        actual_revision = getattr(self.embed_fn, "model_revision", None)
        # Reject lambdas/unversioned embedders so vectors cannot cross model revisions.
        return (
            isinstance(actual_id, str)
            and bool(actual_id)
            and isinstance(actual_revision, str)
            and bool(actual_revision)
            and actual_id == scope.embedding_model_id
            and actual_revision == scope.embedding_model_revision
        )

    def _protect(self, value: bytes, private: bool) -> bytes | None:
        if private and self.protect_fn is None:
            return None
        return self.protect_fn(value) if self.protect_fn else value

    def _unprotect(self, value: bytes) -> bytes:
        return self.unprotect_fn(value) if self.unprotect_fn else value

    async def lookup(
        self,
        scope,
        prompt: str,
        *,
        namespace="default",
        bypass_cache=False,
        requires_live_data=False,
        non_deterministic=False,
        contains_secrets=False,
        tool_side_effects=False,
        semantic_allowed=False,
        data_classification="private",
        freshness_key="static",
        query_input_tokens=None,
    ) -> CacheResult:
        if data_classification not in {"public", "internal", "private", "sensitive"}:
            raise ValueError("invalid classification")
        if data_classification == "sensitive":
            return CacheResult(False, "BYPASS_SENSITIVE", None, 0)
        normalized = IntelligentTokenCache.normalize_prompt(prompt)
        if not IntelligentTokenCache._cacheable(
            self,
            normalized,
            bypass_cache,
            requires_live_data,
            non_deterministic,
            contains_secrets,
            tool_side_effects,
        ):
            return CacheResult(False, "BYPASS", None, 0)
        private = data_classification != "public"
        if private and self.protect_fn is None:
            return CacheResult(False, "BYPASS_UNPROTECTED_NONPUBLIC", None, 0)
        scope_hash = IntelligentTokenCache._scope_hash(
            scope, namespace, data_classification
        )
        exact_hash = IntelligentTokenCache._exact_hash(scope_hash, normalized)
        cached = await self.redis.get(
            self._redis_key(scope_hash, exact_hash, freshness_key)
        )
        if cached:
            payload = json.loads(
                cached.decode() if isinstance(cached, bytes) else cached
            )
            binding = IntelligentTokenCache._entry_binding(scope_hash, exact_hash)
            response = self._unprotect(base64.b64decode(payload["response"]))
            if not response.startswith(binding):
                return CacheResult(False, "BYPASS_SCOPE_BINDING_MISMATCH", None, 0)
            response = response[len(binding) :].decode("utf-8")
            await self._record_usage(
                scope, payload["input_tokens"], payload["output_tokens"]
            )
            return CacheResult(
                True,
                "L1_REDIS_EXACT",
                response,
                payload["input_tokens"] + payload["output_tokens"],
                1.0,
                payload["input_tokens"],
                payload["output_tokens"],
            )
        if not semantic_allowed or data_classification != "public":
            return CacheResult(False, "MISS", None, 0)
        if (
            scope.embedding_model_id == "none"
            or scope.embedding_model_revision == "none"
        ):
            return CacheResult(False, "BYPASS_EMBEDDING_VERSION_UNKNOWN", None, 0)
        if query_input_tokens is None:
            return CacheResult(False, "BYPASS_SEMANTIC_TOKEN_COUNT_UNKNOWN", None, 0)
        if type(query_input_tokens) is not int or query_input_tokens < 0:
            raise ValueError("query_input_tokens must be a non-negative integer")
        if IntelligentTokenCache.CODE_MATH.search(normalized):
            return CacheResult(False, "BYPASS_SEMANTIC_HIGH_RISK", None, 0)
        if not self._embedder_matches_scope(scope):
            return CacheResult(False, "BYPASS_EMBEDDING_VERSION_MISMATCH", None, 0)
        vector = self._vector(normalized, self.embed_fn, self.dimensions)
        vector_literal = "[" + ",".join(format(value, ".8g") for value in vector) + "]"
        async with self.pg.acquire() as conn, conn.transaction():
            await conn.execute(
                "SELECT set_config('buddy.tenant_id',$1,true), set_config('buddy.principal_id',$2,true), set_config('buddy.division_id',$3,true)",
                scope.tenant_id,
                scope.principal_id,
                scope.division_id,
            )
            row = await conn.fetchrow(
                """SELECT exact_hash,response_payload,input_tokens,output_tokens,
                1 - (embedding <=> $6::vector) AS similarity
                FROM buddy_semantic_cache
                WHERE scope_hash=$1 AND tenant_id=$2 AND principal_id=$3
                  AND division_id=$4 AND freshness_key=$5 AND expires_at > NOW()
                  AND 1 - (embedding <=> $6::vector) >= $7
                ORDER BY embedding <=> $6::vector LIMIT 1""",
                scope_hash,
                scope.tenant_id,
                scope.principal_id,
                scope.division_id,
                freshness_key,
                vector_literal,
                self.threshold,
            )
        if not row:
            return CacheResult(False, "MISS", None, 0)
        binding = IntelligentTokenCache._entry_binding(scope_hash, row["exact_hash"])
        response_payload = bytes(row["response_payload"])
        if not response_payload.startswith(binding):
            return CacheResult(False, "BYPASS_SCOPE_BINDING_MISMATCH", None, 0)
        response = response_payload[len(binding) :].decode("utf-8")
        await self._record_usage(scope, query_input_tokens, row["output_tokens"])
        return CacheResult(
            True,
            "L2_PGVECTOR_SEMANTIC",
            response,
            query_input_tokens + row["output_tokens"],
            float(row["similarity"]),
            query_input_tokens,
            row["output_tokens"],
        )

    async def store(
        self,
        scope,
        prompt: str,
        response: str,
        input_tokens: int,
        output_tokens: int,
        *,
        namespace="default",
        ttl_seconds=None,
        freshness_key="static",
        semantic_allowed=False,
        data_classification="private",
        bypass_cache=False,
        requires_live_data=False,
        non_deterministic=False,
        contains_secrets=False,
        tool_side_effects=False,
    ) -> bool:
        if (
            not isinstance(response, str)
            or type(input_tokens) is not int
            or type(output_tokens) is not int
            or input_tokens < 0
            or output_tokens < 0
        ):
            raise ValueError(
                "response must be text and token counts must be non-negative integers"
            )
        if data_classification not in {"public", "internal", "private", "sensitive"}:
            raise ValueError("invalid classification")
        if data_classification == "sensitive":
            return False
        normalized = IntelligentTokenCache.normalize_prompt(prompt)
        if not IntelligentTokenCache._cacheable(
            self,
            normalized,
            bypass_cache,
            requires_live_data,
            non_deterministic,
            contains_secrets,
            tool_side_effects,
        ):
            return False
        ttl = self.ttl if ttl_seconds is None else ttl_seconds
        if (
            isinstance(ttl, bool)
            or not isinstance(ttl, (int, float))
            or not math.isfinite(ttl)
            or ttl <= 0
        ):
            raise ValueError("ttl_seconds must be positive and finite")
        private = data_classification != "public"
        scope_hash = IntelligentTokenCache._scope_hash(
            scope, namespace, data_classification
        )
        exact_hash = IntelligentTokenCache._exact_hash(scope_hash, normalized)
        binding = IntelligentTokenCache._entry_binding(scope_hash, exact_hash)
        protected = self._protect(binding + response.encode("utf-8"), private)
        if protected is None:
            return False
        payload = json.dumps(
            {
                "response": base64.b64encode(protected).decode("ascii"),
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
            },
            separators=(",", ":"),
        )
        await self.redis.set(
            self._redis_key(scope_hash, exact_hash, freshness_key),
            payload,
            ex=max(1, int(ttl)),
        )
        # pgvector stores public semantic entries only. Embeddings of private content
        # are not persisted because encryption would make vector similarity impossible.
        if not semantic_allowed or data_classification != "public":
            return True
        if (
            scope.embedding_model_id == "none"
            or scope.embedding_model_revision == "none"
        ):
            return True
        if not self._embedder_matches_scope(scope):
            return True
        if IntelligentTokenCache.CODE_MATH.search(normalized):
            return True
        vector = self._vector(normalized, self.embed_fn, self.dimensions)
        vector_literal = "[" + ",".join(format(value, ".8g") for value in vector) + "]"
        async with self.pg.acquire() as conn, conn.transaction():
            await conn.execute(
                "SELECT set_config('buddy.tenant_id',$1,true), set_config('buddy.principal_id',$2,true), set_config('buddy.division_id',$3,true)",
                scope.tenant_id,
                scope.principal_id,
                scope.division_id,
            )
            await conn.execute(
                """INSERT INTO buddy_semantic_cache
                (scope_hash,exact_hash,tenant_id,principal_id,division_id,freshness_key,
                 response_payload,input_tokens,output_tokens,embedding,expires_at)
                VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10::vector,NOW()+($11 * INTERVAL '1 second'))
                ON CONFLICT(scope_hash,exact_hash) DO UPDATE SET
                  response_payload=EXCLUDED.response_payload,
                  input_tokens=EXCLUDED.input_tokens,output_tokens=EXCLUDED.output_tokens,
                  embedding=EXCLUDED.embedding,freshness_key=EXCLUDED.freshness_key,
                  expires_at=EXCLUDED.expires_at""",
                scope_hash,
                exact_hash,
                scope.tenant_id,
                scope.principal_id,
                scope.division_id,
                freshness_key,
                IntelligentTokenCache._entry_binding(scope_hash, exact_hash)
                + response.encode("utf-8"),
                input_tokens,
                output_tokens,
                vector_literal,
                float(ttl),
            )
        return True

    def _usage_key(self, scope) -> str:
        import hashlib
        import json

        raw = json.dumps(
            [scope.tenant_id, scope.principal_id, scope.division_id],
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        return f"{self.prefix}:usage:{hashlib.sha256(raw).hexdigest()}"

    async def _record_usage(self, scope, input_tokens: int, output_tokens: int) -> None:
        key = self._usage_key(scope)
        pipe = self.redis.pipeline(transaction=True)
        pipe.hincrby(key, "hits", 1)
        pipe.hincrby(key, "input_tokens_saved", input_tokens)
        pipe.hincrby(key, "output_tokens_saved", output_tokens)
        await pipe.execute()

    async def stats(self, scope) -> dict:
        async with self.pg.acquire() as conn, conn.transaction():
            await conn.execute(
                "SELECT set_config('buddy.tenant_id',$1,true), set_config('buddy.principal_id',$2,true), set_config('buddy.division_id',$3,true)",
                scope.tenant_id,
                scope.principal_id,
                scope.division_id,
            )
            entries = await conn.fetchval(
                """SELECT COUNT(*) FROM buddy_semantic_cache
                   WHERE tenant_id=$1 AND principal_id=$2 AND division_id=$3
                     AND expires_at > NOW()""",
                scope.tenant_id,
                scope.principal_id,
                scope.division_id,
            )
        raw = await self.redis.hgetall(self._usage_key(scope))
        values = {
            (key.decode() if isinstance(key, bytes) else str(key)): int(
                value.decode() if isinstance(value, bytes) else value
            )
            for key, value in raw.items()
        }
        input_saved = values.get("input_tokens_saved", 0)
        output_saved = values.get("output_tokens_saved", 0)
        return {
            "entries": int(entries or 0),
            "hits": values.get("hits", 0),
            "input_tokens_saved": input_saved,
            "output_tokens_saved": output_saved,
            "total_tokens_saved": input_saved + output_saved,
        }

    async def purge_expired(self, scope) -> int:
        """Purge only the caller's expired rows; never run an unscoped tenant sweep."""
        async with self.pg.acquire() as conn, conn.transaction():
            await conn.execute(
                "SELECT set_config('buddy.tenant_id',$1,true), set_config('buddy.principal_id',$2,true), set_config('buddy.division_id',$3,true)",
                scope.tenant_id,
                scope.principal_id,
                scope.division_id,
            )
            result = await conn.execute(
                """DELETE FROM buddy_semantic_cache
                   WHERE tenant_id=$1 AND principal_id=$2 AND division_id=$3
                     AND expires_at <= NOW()""",
                scope.tenant_id,
                scope.principal_id,
                scope.division_id,
            )
        try:
            return int(result.rsplit(" ", 1)[-1])
        except (AttributeError, ValueError):
            return 0

    async def close(self) -> None:
        """Close injected clients only when the adapter was explicitly given ownership."""
        if not self.close_clients:
            return
        close = getattr(self.pg, "close", None)
        if close is not None:
            result = close()
            if hasattr(result, "__await__"):
                await result
        redis_close = getattr(self.redis, "aclose", None) or getattr(
            self.redis, "close", None
        )
        if redis_close is not None:
            result = redis_close()
            if hasattr(result, "__await__"):
                await result
