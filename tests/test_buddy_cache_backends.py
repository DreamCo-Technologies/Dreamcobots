import json
import tempfile
import unittest
from pathlib import Path

from buddy_cache_backends import RedisPgVectorCacheAdapter
from buddy_semantic_cache import CacheScope


class FakeRedis:
    def __init__(self):
        self.values = {}
    async def set(self, key, value, ex=None):
        self.values[key] = value
    async def get(self, key):
        return self.values.get(key)


class FakeTransaction:
    async def __aenter__(self):
        return self
    async def __aexit__(self, *_args):
        return False


class FakeConnection:
    def __init__(self):
        self.row = None
        self.calls = []
    def transaction(self):
        return FakeTransaction()
    async def execute(self, query, *args):
        self.calls.append((query, args))
        if "INSERT INTO buddy_semantic_cache" in query:
            self.row = {
                "response_payload": args[6],
                "input_tokens": args[7],
                "output_tokens": args[8],
                "similarity": 0.99,
            }
    async def fetchrow(self, query, *args):
        self.calls.append((query, args))
        return self.row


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
    values = dict(
        tenant_id="tenant-a", principal_id="user-a", role="member",
        division_id="support", model_id="model-a", model_revision="rev-1",
        prompt_version="p1", policy_version="policy1",
        context_fingerprint="ctx1", embedding_model_id="local-embed",
        embedding_model_revision="embed-rev-1",
    )
    values.update(changes)
    return CacheScope(**values)


class RedisPgVectorAdapterTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.redis = FakeRedis()
        self.pool = FakePool()
        self.adapter = RedisPgVectorCacheAdapter(
            self.redis, self.pool, embed_fn=lambda _text: [1.0, 0.0],
            vector_dimensions=2,
        )

    async def test_redis_exact_hit_is_scope_isolated(self):
        s = scope()
        self.assertTrue(await self.adapter.store(
            s, "How do I reset my account password?", "recovery steps", 12, 4,
            data_classification="public",
        ))
        hit = await self.adapter.lookup(
            s, "How do I reset my account password?", data_classification="public",
        )
        self.assertTrue(hit.hit)
        self.assertEqual(hit.layer, "L1_REDIS_EXACT")
        self.assertEqual(hit.input_tokens_saved, 12)
        other = scope(tenant_id="tenant-b")
        self.assertFalse((await self.adapter.lookup(
            other, "How do I reset my account password?", data_classification="public",
        )).hit)

    async def test_pgvector_semantic_hit_uses_actual_query_token_count(self):
        s = scope()
        await self.adapter.store(
            s, "reset account password help steps", "recovery steps", 10, 4,
            semantic_allowed=True, data_classification="public",
        )
        hit = await self.adapter.lookup(
            s, "reset account password assistance", semantic_allowed=True,
            data_classification="public", query_input_tokens=9,
        )
        self.assertTrue(hit.hit)
        self.assertEqual(hit.layer, "L2_PGVECTOR_SEMANTIC")
        self.assertEqual(hit.input_tokens_saved, 9)
        self.assertEqual(hit.output_tokens_saved, 4)

    async def test_nonpublic_semantic_vectors_are_not_persisted(self):
        s = scope()
        self.assertFalse(await self.adapter.store(
            s, "How do I reset my account password?", "private answer", 10, 4,
            semantic_allowed=True, data_classification="private",
        ))
        self.assertEqual(len(self.redis.values), 0)
        self.assertIsNone(self.pool.conn.row)

    async def test_private_exact_requires_encryption_callbacks(self):
        s = scope()
        self.assertFalse(await self.adapter.store(
            s, "How do I reset my account password?", "private answer", 10, 4,
            data_classification="private",
        ))


if __name__ == "__main__":
    unittest.main()
