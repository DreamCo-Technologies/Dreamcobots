import math
import os
import stat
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
            {("local-model", "rev-1"): ModelTokenPrice(0.20, 0.80, "test-price-v1")},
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

    def test_model_prices_must_be_finite_and_revision_scoped(self):
        for values in ((float("nan"),0.8,"p1"),(0.2,float("inf"),"p1"),(True,0.8,"p1")):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    ModelTokenPrice(*values)
        async def infer(_prompt):
            return InferenceOutput("answer",1,1)
        with self.assertRaisesRegex(ValueError,"model revision"):
            await self.runtime.run(
                actor=self.actor,prompt="How do I reset my account password?",
                model_id="local-model",model_revision="rev-2",prompt_version="p1",
                policy_version="policy1",context_fingerprint="ctx1",infer=infer,
                data_classification="public",
            )

    def test_usage_ledger_permissions_are_private(self):
        if os.name != "posix":
            self.skipTest("POSIX file permissions are not available")
        path=Path(self.temp.name)/"usage-private.sqlite"
        path.write_bytes(b"")
        path.chmod(0o644)
        CacheSavingsLedger(str(path))
        self.assertEqual(stat.S_IMODE(path.stat().st_mode),0o600)

    async def test_unknown_model_price_fails_closed(self):
        async def infer(_prompt):
            return InferenceOutput("answer", 1, 1)
        with self.assertRaises(ValueError):
            await self.runtime.run(
                actor=self.actor, prompt="How do I reset my account password?",
                model_id="unpriced", model_revision="r", prompt_version="p",
                policy_version="v", context_fingerprint="c", infer=infer,
            )

    async def test_semantic_hit_uses_injected_local_embedder_and_tokenizer(self):
        semantic_cache = IntelligentTokenCache(
            str(Path(self.temp.name) / "semantic.sqlite"),
            embed_fn=lambda _text: [1.0, 0.0],
        )
        runtime = BuddyCachedInference(
            semantic_cache, self.ledger,
            {("local-model", "rev-1"): ModelTokenPrice(0.20, 0.80, "test-price-v1")},
            embedding_model_id="local-onnx-embedder",
            embedding_model_revision="embed-sha-1",
            tokenizer_fn=lambda _prompt: 9,
        )
        async def infer(_prompt):
            return InferenceOutput("recovery steps", 10, 4)
        common = dict(
            actor=self.actor, model_id="local-model", model_revision="rev-1",
            prompt_version="p1", policy_version="policy1",
            context_fingerprint="ctx1", infer=infer,
            semantic_allowed=True, data_classification="public",
        )
        first = await runtime.run(prompt="reset account password help steps", **common)
        self.assertFalse(first["cached"])
        second = await runtime.run(prompt="reset account password assistance", **common)
        self.assertTrue(second["cached"])
        self.assertEqual(second["cache_layer"], "L2_SEMANTIC")
        self.assertEqual(second["tokens_saved"], 13)
        self.assertAlmostEqual(second["estimated_usd_saved"], 0.000005)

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
