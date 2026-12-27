import tempfile
import unittest
from pathlib import Path

from buddy_cache_runtime import (
    BuddyCachedInference, CacheActor, CacheSavingsLedger, InferenceOutput,
    ModelTokenPrice,
)
from buddy_semantic_cache import IntelligentTokenCache


class CacheRuntimeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = str(Path(self.temp.name) / "cache.sqlite")
        self.cache = IntelligentTokenCache(self.db)
        self.ledger = CacheSavingsLedger(str(Path(self.temp.name) / "usage.sqlite"))
        self.actor = CacheActor("tenant-1", "user-1", "member", "support")
        self.runtime = BuddyCachedInference(
            self.cache, self.ledger,
            {"local-model": ModelTokenPrice(0.20, 0.80, "test-price-v1")},
        )

    async def test_exact_hit_records_user_and_division_dollar_savings(self):
        async def infer(_prompt):
            return InferenceOutput("answer", 1000, 500)
        args = dict(
            actor=self.actor, prompt="How do I reset my account password?",
            model_id="local-model", model_revision="rev-1", prompt_version="p1",
            policy_version="policy1", context_fingerprint="ctx1", infer=infer,
            data_classification="public",
        )
        first = await self.runtime.run(**args)
        self.assertFalse(first["cached"])
        second = await self.runtime.run(**args)
        self.assertTrue(second["cached"])
        self.assertAlmostEqual(second["estimated_usd_saved"], 0.0006)
        summary = self.runtime.usage(self.actor)
        self.assertEqual(summary["cache_hits"], 1)
        self.assertEqual(summary["total_tokens_saved"], 1500)
        other = CacheActor("tenant-1", "user-2", "member", "support")
        self.assertEqual(self.runtime.usage(other)["cache_hits"], 0)

    async def test_unknown_model_price_fails_closed(self):
        async def infer(_prompt):
            return InferenceOutput("answer", 1, 1)
        with self.assertRaises(ValueError):
            await self.runtime.run(
                actor=self.actor, prompt="How do I reset my account password?",
                model_id="unpriced", model_revision="r", prompt_version="p",
                policy_version="v", context_fingerprint="c", infer=infer,
            )

    async def test_live_data_bypasses_cache(self):
        calls = []
        async def infer(_prompt):
            calls.append(1)
            return InferenceOutput("fresh", 10, 5)
        args = dict(
            actor=self.actor, prompt="How do I reset my account password?",
            model_id="local-model", model_revision="rev-1", prompt_version="p1",
            policy_version="policy1", context_fingerprint="ctx1", infer=infer,
            data_classification="public", requires_live_data=True,
        )
        await self.runtime.run(**args)
        await self.runtime.run(**args)
        self.assertEqual(len(calls), 2)
        self.assertEqual(self.runtime.usage(self.actor)["cache_hits"], 0)


if __name__ == "__main__":
    unittest.main()
