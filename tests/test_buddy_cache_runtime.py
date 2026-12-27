from decimal import Decimal
import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException
from starlette.requests import Request

from buddy_cache_fastapi import (
    CachePricing, CacheSavingsLedger, VerifiedCacheIdentity,
    run_cached_inference,
)
from buddy_semantic_cache import CacheResult, CacheScope


def make_request(identity=None):
    request = Request({
        "type": "http", "method": "POST", "path": "/infer",
        "headers": [], "state": {},
    })
    if identity is not None:
        request.state.buddy_cache_identity = identity
    return request


def make_scope(identity):
    return CacheScope(
        tenant_id=identity.tenant_id, principal_id=identity.principal_id,
        role=identity.role, division_id=identity.division_id,
        model_id="local-model", model_revision="model-rev-1",
        prompt_version="prompt-v1", policy_version="policy-v1",
        context_fingerprint="context-v1",
    )


class FakeCache:
    def __init__(self, result):
        self.result = result
        self.stored = None
        self.lookup_calls = 0

    async def lookup(self, *_args, **_kwargs):
        self.lookup_calls += 1
        return self.result

    async def store(self, *args, **kwargs):
        self.stored = (args, kwargs)
        return True


class FastAPICacheIntegrationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.ledger = CacheSavingsLedger(Path(self.temp.name) / "savings.sqlite")
        self.identity = VerifiedCacheIdentity("tenant-a", "user-a", "member", "support")
        self.scope = make_scope(self.identity)
        self.pricing = CachePricing(
            "local-model", "model-rev-1", Decimal("0.20"), Decimal("0.80"), "price-v1",
        )

    async def test_missing_verified_identity_fails_closed(self):
        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        with self.assertRaises(HTTPException) as raised:
            await run_cached_inference(
                make_request(), cache=cache, scope=self.scope,
                prompt="How do I reset my account password?",
                inference=lambda: {"success": True, "response": "answer",
                                   "input_tokens": 10, "output_tokens": 5},
                pricing=self.pricing, ledger=self.ledger,
            )
        self.assertEqual(raised.exception.status_code, 503)
        self.assertEqual(cache.lookup_calls, 0)

    async def test_price_schedule_must_match_model_revision(self):
        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        wrong_price = CachePricing(
            "local-model", "model-rev-2", Decimal("0.20"), Decimal("0.80"), "price-v2",
        )
        with self.assertRaises(HTTPException) as raised:
            await run_cached_inference(
                make_request(self.identity), cache=cache, scope=self.scope,
                prompt="How do I reset my account password?",
                inference=lambda: {"success": True, "response": "answer",
                                   "input_tokens": 10, "output_tokens": 5},
                pricing=wrong_price, ledger=self.ledger,
            )
        self.assertEqual(raised.exception.status_code, 503)
        self.assertEqual(cache.lookup_calls, 0)

    async def test_scope_mismatch_is_forbidden(self):
        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        other = VerifiedCacheIdentity("tenant-a", "user-b", "member", "support")
        with self.assertRaises(HTTPException) as raised:
            await run_cached_inference(
                make_request(other), cache=cache, scope=self.scope,
                prompt="How do I reset my account password?",
                inference=lambda: {"success": True, "response": "answer",
                                   "input_tokens": 10, "output_tokens": 5},
                pricing=self.pricing, ledger=self.ledger,
            )
        self.assertEqual(raised.exception.status_code, 403)
        self.assertEqual(cache.lookup_calls, 0)

    async def test_cache_hit_records_only_this_principals_savings(self):
        cache = FakeCache(CacheResult(
            True, "L1_EXACT", "cached answer", 1500, 1.0, 1000, 500,
        ))
        result = await run_cached_inference(
            make_request(self.identity), cache=cache, scope=self.scope,
            prompt="How do I reset my account password?",
            inference=lambda: self.fail("inference must not run on cache hit"),
            pricing=self.pricing, ledger=self.ledger,
        )
        self.assertEqual(result, "cached answer")
        stats = await self.ledger.stats(self.identity)
        self.assertEqual(stats["hits"], 1)
        self.assertEqual(stats["total_tokens_saved"], 1500)
        self.assertAlmostEqual(stats["savings_usd"], 0.0006)
        other = VerifiedCacheIdentity("tenant-a", "user-b", "member", "support")
        self.assertEqual((await self.ledger.stats(other))["hits"], 0)

    async def test_small_token_savings_keep_fractional_microdollars(self):
        cache = FakeCache(CacheResult(True, "L1_EXACT", "answer", 1, 1.0, 1, 0))
        await run_cached_inference(
            make_request(self.identity), cache=cache, scope=self.scope,
            prompt="How do I reset my account password?",
            inference=lambda: self.fail("inference must not run on cache hit"),
            pricing=self.pricing, ledger=self.ledger,
        )
        stats = await self.ledger.stats(self.identity)
        self.assertAlmostEqual(stats["savings_usd"], 0.0000002)

    async def test_miss_stores_only_successful_measured_inference(self):
        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        async def inference():
            return {"success": True, "response": "fresh answer",
                    "input_tokens": 21, "output_tokens": 8}
        result = await run_cached_inference(
            make_request(self.identity), cache=cache, scope=self.scope,
            prompt="How do I reset my account password?", inference=inference,
            pricing=self.pricing, ledger=self.ledger,
        )
        self.assertEqual(result, "fresh answer")
        self.assertIsNotNone(cache.stored)
        args, _kwargs = cache.stored
        self.assertEqual(args[3:5], (21, 8))
        self.assertEqual((await self.ledger.stats(self.identity))["hits"], 0)

    async def test_failed_inference_is_never_cached(self):
        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        with self.assertRaises(HTTPException) as raised:
            await run_cached_inference(
                make_request(self.identity), cache=cache, scope=self.scope,
                prompt="How do I reset my account password?",
                inference=lambda: {"success": False, "response": "untrusted",
                                   "input_tokens": 10, "output_tokens": 5},
                pricing=self.pricing, ledger=self.ledger,
            )
        self.assertEqual(raised.exception.status_code, 502)
        self.assertIsNone(cache.stored)


if __name__ == "__main__":
    unittest.main()
