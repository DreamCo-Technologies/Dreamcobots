import unittest

from buddy_cache_backends import (
    RedisPgVectorCacheAdapter,
    is_actor_scoped_policy,
    validate_pgvector_schema_state,
)
from buddy_semantic_cache import CacheScope


class FakePipeline:
    def __init__(self, redis):
        self.redis = redis
        self.operations = []

    def hincrby(self, key, field, amount):
        self.operations.append((key, field, amount))

    async def execute(self):
        for key, field, amount in self.operations:
            self.redis.hashes.setdefault(key, {})
            self.redis.hashes[key][field] = (
                int(self.redis.hashes[key].get(field, 0)) + amount
            )


class FakeRedis:
    def __init__(self):
        self.values = {}
        self.hashes = {}

    async def set(self, key, value, ex=None):
        self.values[key] = value

    async def get(self, key):
        return self.values.get(key)

    def pipeline(self, transaction=True):
        return FakePipeline(self)

    async def hgetall(self, key):
        return self.hashes.get(key, {})


class FakeTransaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False


class FakeConnection:
    def __init__(self):
        self.row = None
        self.runtime_role = {
            "rolsuper": False,
            "rolbypassrls": False,
            "owns_cache_table": False,
        }
        self.calls = []

    def transaction(self):
        return FakeTransaction()

    async def execute(self, query, *args):
        self.calls.append((query, args))
        if "INSERT INTO buddy_semantic_cache" in query:
            self.row = {
                "exact_hash": args[1],
                "response_payload": args[6],
                "input_tokens": args[7],
                "output_tokens": args[8],
                "similarity": 0.99,
            }

    async def fetchrow(self, query, *args):
        self.calls.append((query, args))
        if "pg_roles" in query:
            return self.runtime_role
        return self.row

    async def fetchval(self, query, *args):
        self.calls.append((query, args))
        return 1


class FakeAcquire:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *_args):
        return False


class FakePool:
    def __init__(self):
        self.conn = FakeConnection()

    def acquire(self):
        return FakeAcquire(self.conn)


def scope(**changes):
    values = {
        "tenant_id": "tenant-a",
        "principal_id": "user-a",
        "role": "member",
        "division_id": "support",
        "model_id": "model-a",
        "model_revision": "rev-1",
        "prompt_version": "p1",
        "policy_version": "policy1",
        "context_fingerprint": "ctx1",
        "embedding_model_id": "local-embed",
        "embedding_model_revision": "embed-rev-1",
    }
    values.update(changes)
    return CacheScope(**values)


class RedisPgVectorAdapterTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.redis = FakeRedis()
        self.pool = FakePool()

        class TestEmbedder:
            model_id = "local-embed"
            model_revision = "embed-rev-1"

            def __call__(self, _text):
                return [1.0, 0.0]

        self.adapter = RedisPgVectorCacheAdapter(
            self.redis,
            self.pool,
            embed_fn=TestEmbedder(),
            vector_dimensions=2,
        )

    async def test_redis_exact_hit_is_scope_isolated(self):
        s = scope()
        self.assertTrue(
            await self.adapter.store(
                s,
                "How do I reset my account password?",
                "recovery steps",
                12,
                4,
                data_classification="public",
            )
        )
        hit = await self.adapter.lookup(
            s,
            "How do I reset my account password?",
            data_classification="public",
        )
        self.assertTrue(hit.hit)
        self.assertEqual(hit.layer, "L1_REDIS_EXACT")
        self.assertEqual(hit.input_tokens_saved, 12)
        summary = await self.adapter.stats(s)
        self.assertEqual(summary["hits"], 1)
        self.assertEqual(summary["total_tokens_saved"], 16)
        other = scope(tenant_id="tenant-b")
        self.assertFalse(
            (
                await self.adapter.lookup(
                    other,
                    "How do I reset my account password?",
                    data_classification="public",
                )
            ).hit
        )

    async def test_pgvector_semantic_hit_uses_actual_query_token_count(self):
        s = scope()
        await self.adapter.store(
            s,
            "reset account password help steps",
            "recovery steps",
            10,
            4,
            semantic_allowed=True,
            data_classification="public",
        )
        hit = await self.adapter.lookup(
            s,
            "reset account password assistance",
            semantic_allowed=True,
            data_classification="public",
            query_input_tokens=9,
        )
        self.assertTrue(hit.hit)
        self.assertEqual(hit.layer, "L2_PGVECTOR_SEMANTIC")
        self.assertEqual(hit.input_tokens_saved, 9)
        self.assertEqual(hit.output_tokens_saved, 4)

    async def test_nonpublic_semantic_vectors_are_not_persisted(self):
        s = scope()
        self.assertFalse(
            await self.adapter.store(
                s,
                "How do I reset my account password?",
                "private answer",
                10,
                4,
                semantic_allowed=True,
                data_classification="private",
            )
        )
        self.assertEqual(len(self.redis.values), 0)
        self.assertIsNone(self.pool.conn.row)

    async def test_private_redis_payload_cannot_be_swapped_between_prompts(self):
        import base64

        from buddy_cache_crypto import build_aesgcm_callbacks

        key = base64.b64encode(bytes(range(32))).decode("ascii")
        protect, unprotect = build_aesgcm_callbacks(key)
        adapter = RedisPgVectorCacheAdapter(
            self.redis,
            self.pool,
            embed_fn=self.adapter.embed_fn,
            vector_dimensions=2,
            protect_fn=protect,
            unprotect_fn=unprotect,
        )
        s = scope()
        await adapter.store(
            s,
            "How do I reset private account one?",
            "answer one",
            5,
            3,
            data_classification="private",
        )
        await adapter.store(
            s,
            "How do I reset private account two?",
            "answer two",
            5,
            3,
            data_classification="private",
        )
        keys = list(self.redis.values)
        self.redis.values[keys[0]], self.redis.values[keys[1]] = (
            self.redis.values[keys[1]],
            self.redis.values[keys[0]],
        )
        result = await adapter.lookup(
            s,
            "How do I reset private account one?",
            data_classification="private",
        )
        self.assertEqual(result.layer, "BYPASS_SCOPE_BINDING_MISMATCH")

    async def test_semantic_embedder_identity_mismatch_fails_closed(self):
        class VersionedEmbedder:
            model_id = "actual-model"
            model_revision = "actual-revision"

            def __call__(self, _text):
                return [1.0, 0.0]

        adapter = RedisPgVectorCacheAdapter(
            self.redis,
            self.pool,
            embed_fn=VersionedEmbedder(),
            vector_dimensions=2,
        )
        s = scope(
            embedding_model_id="declared-model",
            embedding_model_revision="declared-revision",
        )
        self.assertTrue(
            await adapter.store(
                s,
                "reset account password help steps",
                "answer",
                10,
                4,
                semantic_allowed=True,
                data_classification="public",
            )
        )
        self.assertEqual(len(self.redis.values), 1)
        self.assertIsNone(self.pool.conn.row)
        result = await adapter.lookup(
            s,
            "reset account password assistance",
            semantic_allowed=True,
            data_classification="public",
            query_input_tokens=8,
        )
        self.assertEqual(result.layer, "BYPASS_EMBEDDING_VERSION_MISMATCH")

    async def test_unversioned_embedder_cannot_write_or_match_pgvector(self):
        adapter = RedisPgVectorCacheAdapter(
            self.redis,
            self.pool,
            embed_fn=lambda _text: [1.0, 0.0],
            vector_dimensions=2,
        )
        s = scope()
        stored = await adapter.store(
            s,
            "reset account password help steps",
            "answer",
            5,
            3,
            semantic_allowed=True,
            data_classification="public",
        )
        self.assertTrue(stored)  # exact Redis remains available
        result = await adapter.lookup(
            s,
            "reset account password assistance",
            semantic_allowed=True,
            data_classification="public",
            query_input_tokens=6,
        )
        self.assertEqual(result.layer, "BYPASS_EMBEDDING_VERSION_MISMATCH")
        self.assertIsNone(self.pool.conn.row)

    def test_schema_state_requires_exact_actor_policy_privileges_and_cosine_dimension(
        self,
    ):
        policy = "((tenant_id = current_setting('buddy.tenant_id'::text, true)) AND (principal_id = current_setting('buddy.principal_id'::text, true)) AND (division_id = current_setting('buddy.division_id'::text, true)))"
        state = {
            key: True
            for key in (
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
        }
        state.update(
            actor_policy_qual=policy,
            actor_policy_check=policy,
            actor_policy_permissive="PERMISSIVE",
            actor_policy_command="ALL",
            actor_policy_roles=["public"],
            policy_count=1,
            required_column_count=12,
            embedding_type="vector(2)",
        )
        validate_pgvector_schema_state(state, 2)
        self.assertFalse(
            is_actor_scoped_policy(policy.replace("buddy.tenant_id", "BUDDY.TENANT_ID"))
        )
        self.assertFalse(is_actor_scoped_policy(policy + " OR TRUE"))
        for key, value in (
            ("rls_forced", False),
            ("can_use_id_sequence", False),
            ("policy_count", 2),
            ("embedding_type", "vector"),
            ("vector_index_ready", False),
            ("actor_policy_qual", policy + " OR TRUE"),
        ):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                validate_pgvector_schema_state({**state, key: value}, 2)

    def test_rls_predicate_rejects_or_based_bypasses(self):
        safe = """((tenant_id = current_setting('buddy.tenant_id'::text, true))
            AND (principal_id = current_setting('buddy.principal_id'::text, true))
            AND (division_id = current_setting('buddy.division_id'::text, true)))"""
        unsafe = """tenant_id = current_setting('buddy.tenant_id', true)
            OR principal_id = current_setting('buddy.principal_id', true)
            OR TRUE"""
        self.assertTrue(is_actor_scoped_policy(safe))
        self.assertFalse(is_actor_scoped_policy(unsafe))
        self.assertFalse(is_actor_scoped_policy(None))

    async def test_runtime_role_cannot_bypass_row_level_security(self):
        await self.adapter.verify_runtime_role()
        self.pool.conn.runtime_role = {
            "rolsuper": True,
            "rolbypassrls": False,
            "owns_cache_table": False,
        }
        with self.assertRaises(PermissionError):
            await self.adapter.verify_runtime_role()
        self.pool.conn.runtime_role = {
            "rolsuper": False,
            "rolbypassrls": True,
            "owns_cache_table": False,
        }
        with self.assertRaises(PermissionError):
            await self.adapter.verify_runtime_role()
        self.pool.conn.runtime_role = {
            "rolsuper": False,
            "rolbypassrls": False,
            "owns_cache_table": True,
        }
        with self.assertRaises(PermissionError):
            await self.adapter.verify_runtime_role()

    async def test_schema_installer_enforces_actor_scoped_rls(self):
        await self.adapter.ensure_schema()
        sql = "\n".join(query for query, _args in self.pool.conn.calls)
        self.assertIn("ENABLE ROW LEVEL SECURITY", sql)
        self.assertIn("FORCE ROW LEVEL SECURITY", sql)
        self.assertIn("buddy_semantic_cache_actor_scope", sql)
        self.assertIn("buddy_cache_runtime", sql)
        self.assertIn("embedding vector(2) NOT NULL", sql)
        self.assertIn("GRANT SELECT, INSERT, UPDATE, DELETE", sql)
        self.assertIn("GRANT USAGE ON SEQUENCE", sql)
        self.assertIn("DO $$ BEGIN", sql)

    async def test_pgvector_hnsw_dimension_limit_is_enforced(self):
        with self.assertRaises(ValueError):
            RedisPgVectorCacheAdapter(
                self.redis,
                self.pool,
                embed_fn=lambda _text: [0.0] * 2001,
                vector_dimensions=2001,
            )

    async def test_private_exact_requires_encryption_callbacks(self):
        s = scope()
        self.assertFalse(
            await self.adapter.store(
                s,
                "How do I reset my account password?",
                "private answer",
                10,
                4,
                data_classification="private",
            )
        )


if __name__ == "__main__":
    unittest.main()
