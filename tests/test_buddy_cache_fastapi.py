import asyncio
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from fastapi import HTTPException
from starlette.requests import Request

from buddy_cache_fastapi import (
    BuddyCacheIdentityMiddleware,
    CachePricing,
    CacheSavingsLedger,
    VerifiedCacheIdentity,
    build_cache_scope,
    resolve_verified_identity,
    run_cached_inference,
    run_cached_provider_completion,
)
from buddy_semantic_cache import CacheResult, CacheScope


def make_request(identity=None):
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/inference",
        "headers": [],
        "query_string": b"",
        "scheme": "http",
        "server": ("test", 80),
        "client": ("test", 123),
        "state": {},
    }
    request = Request(scope)
    if identity is not None:
        request.state.buddy_cache_identity = identity
    return request


def make_scope(model_id="local-350m"):
    return CacheScope(
        tenant_id="tenant-a",
        principal_id="user-a",
        role="member",
        division_id="support",
        model_id=model_id,
        model_revision="sha-model",
        prompt_version="prompt-v1",
        policy_version="policy-v1",
        context_fingerprint="context-v1",
    )


class FakeRedisPipeline:
    def __init__(self, redis):
        self.redis = redis
        self.ops = []

    def hincrby(self, key, field, value):
        self.ops.append(("incr", key, field, value))

    def hset(self, key, field, value):
        self.ops.append(("set", key, field, value))

    async def execute(self):
        for op, key, field, value in self.ops:
            bucket = self.redis.values.setdefault(key, {})
            if op == "incr":
                bucket[field] = int(bucket.get(field, 0)) + value
            else:
                bucket[field] = value


class FakeRedis:
    def __init__(self):
        self.values = {}

    def pipeline(self, transaction=True):
        return FakeRedisPipeline(self)

    async def hgetall(self, key):
        return self.values.get(key, {})


class FakeCache:
    def __init__(self, result):
        self.result = result
        self.stored = []
        self.lookup_kwargs = None
        self.lookup_calls = 0

    def lookup(self, *args, **kwargs):
        self.lookup_calls += 1
        self.lookup_kwargs = kwargs
        return self.result

    def store(self, *args, **kwargs):
        self.stored.append((args, kwargs))
        return True


class CacheFastAPITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.ledger = CacheSavingsLedger(Path(self.temp.name) / "savings.sqlite")
        self.identity = VerifiedCacheIdentity("tenant-a", "user-a", "member", "support")
        self.pricing = CachePricing(
            "local-350m",
            "sha-model",
            Decimal("2.00"),
            Decimal("8.00"),
            "prices-2026-12",
        )
        self.provider_scope = make_scope("gpt-5.4-mini")
        self.provider_pricing = CachePricing(
            "gpt-5.4-mini",
            "sha-model",
            Decimal("2.00"),
            Decimal("8.00"),
            "prices-2026-12",
        )

    def test_scope_builder_binds_verified_actor_and_local_embedder_revision(self):
        embedder = type(
            "Embedder",
            (),
            {
                "model_id": "local-onnx",
                "model_revision": "sha256:embedder",
            },
        )()
        scope = build_cache_scope(
            self.identity,
            model_id="local-350m",
            model_revision="sha256:model",
            prompt_version="prompt-v1",
            policy_version="policy-v1",
            context_fingerprint="ctx-v1",
            embedder=embedder,
        )
        self.assertEqual(scope.tenant_id, self.identity.tenant_id)
        self.assertEqual(scope.principal_id, self.identity.principal_id)
        self.assertEqual(scope.embedding_model_id, "local-onnx")
        self.assertEqual(scope.embedding_model_revision, "sha256:embedder")

    def test_legacy_microdollar_ledger_is_migrated_to_nanodollars(self):
        path = Path(self.temp.name) / "legacy-savings.sqlite"
        import sqlite3

        with sqlite3.connect(path) as db:
            db.execute(
                """CREATE TABLE cache_savings(
                tenant_id TEXT NOT NULL,principal_id TEXT NOT NULL,division_id TEXT NOT NULL,
                hits INTEGER NOT NULL,input_tokens_saved INTEGER NOT NULL,
                output_tokens_saved INTEGER NOT NULL,savings_micros INTEGER NOT NULL,
                pricing_versions TEXT NOT NULL DEFAULT '{}',
                PRIMARY KEY(tenant_id,principal_id,division_id))"""
            )
            db.execute(
                "INSERT INTO cache_savings VALUES(?,?,?,?,?,?,?,?)",
                ("tenant-a", "user-a", "support", 2, 10, 20, 123, "{}"),
            )
        ledger = CacheSavingsLedger(path)
        stats = asyncio.run(ledger.stats(self.identity))
        self.assertAlmostEqual(stats["savings_usd"], 0.000123)
        self.assertEqual(stats["hits"], 2)

    def test_live_savings_are_measured_and_scoped_by_tenant_user_division(self):
        result = CacheResult(True, "L1_EXACT", "cached answer", 30, 1.0, 10, 20)
        recorded = asyncio.run(self.ledger.record(self.identity, result, self.pricing))
        self.assertTrue(recorded["recorded"])
        # 10 * $2/M + 20 * $8/M = 180,000 nano-USD.
        stats = asyncio.run(self.ledger.stats(self.identity))
        self.assertEqual(stats["hits"], 1)
        self.assertEqual(stats["total_tokens_saved"], 30)
        self.assertAlmostEqual(stats["savings_usd"], 0.00018)
        self.assertEqual(stats["hits_by_layer"], {"L1_EXACT": 1})
        other = VerifiedCacheIdentity("tenant-a", "user-b", "member", "support")
        self.assertEqual(asyncio.run(self.ledger.stats(other))["hits"], 0)
        other_division = VerifiedCacheIdentity(
            "tenant-a", "user-a", "member", "engineering"
        )
        self.assertEqual(asyncio.run(self.ledger.stats(other_division))["hits"], 0)

    def test_division_rollup_requires_explicit_verified_authorization(self):
        result = CacheResult(True, "L1_EXACT", "cached answer", 30, 1.0, 10, 20)
        asyncio.run(self.ledger.record(self.identity, result, self.pricing))
        second_user = VerifiedCacheIdentity("tenant-a", "user-b", "member", "support")
        asyncio.run(self.ledger.record(second_user, result, self.pricing))
        with self.assertRaises(PermissionError):
            asyncio.run(self.ledger.division_stats(self.identity))
        division_reader = VerifiedCacheIdentity(
            "tenant-a",
            "manager-a",
            "manager",
            "support",
            can_view_division_metrics=True,
        )
        stats = asyncio.run(self.ledger.division_stats(division_reader))
        self.assertEqual(stats["hits"], 2)
        self.assertEqual(stats["total_tokens_saved"], 60)
        self.assertAlmostEqual(stats["savings_usd"], 0.00036)

    def test_async_redis_ledger_tracks_user_and_division_savings(self):
        ledger = CacheSavingsLedger(redis_client=FakeRedis())
        result = CacheResult(True, "L2_PGVECTOR_SEMANTIC", "answer", 30, 0.98, 10, 20)

        async def exercise():
            await ledger.record(self.identity, result, self.pricing)
            return await ledger.stats(self.identity)

        stats = asyncio.run(exercise())
        self.assertEqual(stats["hits"], 1)
        self.assertEqual(stats["total_tokens_saved"], 30)
        self.assertAlmostEqual(stats["savings_usd"], 0.00018)
        division_reader = VerifiedCacheIdentity(
            "tenant-a",
            "manager-a",
            "manager",
            "support",
            can_view_division_metrics=True,
        )
        division = asyncio.run(ledger.division_stats(division_reader))
        self.assertEqual(division["hits"], 1)
        self.assertEqual(division["total_tokens_saved"], 30)
        other = VerifiedCacheIdentity("tenant-a", "user-b", "member", "support")
        self.assertEqual(asyncio.run(ledger.stats(other))["hits"], 0)

    def test_identity_resolver_ignores_client_identity_headers(self):
        from types import SimpleNamespace

        request = Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/",
                "headers": [(b"x-tenant-id", b"attacker"), (b"x-user-id", b"attacker")],
                "state": {},
            }
        )
        self.assertIsNone(resolve_verified_identity(request))
        request.state.authenticated_principal = SimpleNamespace(
            tenant_id="tenant-a",
            user_id="user-a",
        )
        request.state.authorized_role = "member"
        request.state.authorized_division_id = "support"
        self.assertEqual(resolve_verified_identity(request), self.identity)
        request.state.can_view_division_metrics = True
        self.assertTrue(resolve_verified_identity(request).can_view_division_metrics)

    def test_identity_middleware_discards_prepopulated_untrusted_cache_identity(self):
        forged = VerifiedCacheIdentity("tenant-evil", "attacker", "admin", "finance")
        observed = {}

        async def downstream(scope, receive, send):
            observed.update(scope.get("state", {}))

        middleware = BuddyCacheIdentityMiddleware(downstream)
        scope = {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [(b"x-tenant-id", b"tenant-evil")],
            "state": {"buddy_cache_identity": forged},
        }

        async def exercise():
            await middleware(scope, None, None)

        asyncio.run(exercise())
        self.assertNotIn("buddy_cache_identity", observed)

    def test_identity_middleware_sets_only_authenticated_actor_state(self):
        from types import SimpleNamespace

        observed = {}

        async def downstream(scope, receive, send):
            observed.update(scope.get("state", {}))

        middleware = BuddyCacheIdentityMiddleware(downstream)
        scope = {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [(b"x-tenant-id", b"attacker")],
            "state": {
                "authenticated_principal": SimpleNamespace(
                    tenant_id="tenant-a", user_id="user-a"
                ),
                "authorized_role": "member",
                "authorized_division_id": "support",
                "buddy_cache_identity": VerifiedCacheIdentity(
                    "tenant-evil", "attacker", "admin", "finance"
                ),
            },
        }

        async def exercise():
            await middleware(scope, None, None)

        asyncio.run(exercise())
        self.assertEqual(
            observed.get("buddy_cache_identity"),
            VerifiedCacheIdentity("tenant-a", "user-a", "member", "support"),
        )

    def test_verified_identity_is_required(self):
        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        request = make_request()

        async def invoke():
            return await run_cached_inference(
                request,
                cache=cache,
                scope=make_scope(),
                prompt="A sufficiently long prompt",
                inference=lambda: {
                    "success": True,
                    "response": "answer",
                    "input_tokens": 1,
                    "output_tokens": 1,
                },
                pricing=self.pricing,
                ledger=self.ledger,
            )

        with self.assertRaises(HTTPException) as raised:
            asyncio.run(invoke())
        self.assertEqual(raised.exception.status_code, 503)

    def test_scope_must_match_verified_principal_and_division(self):
        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        request = make_request(self.identity)
        wrong_scope = CacheScope(
            tenant_id="tenant-b",
            principal_id="user-a",
            role="member",
            division_id="support",
            model_id="local-350m",
            model_revision="sha-model",
            prompt_version="prompt-v1",
            policy_version="policy-v1",
            context_fingerprint="context-v1",
        )

        async def invoke():
            return await run_cached_inference(
                request,
                cache=cache,
                scope=wrong_scope,
                prompt="A sufficiently long prompt",
                inference=lambda: self.fail("must not call inference"),
                pricing=self.pricing,
                ledger=self.ledger,
            )

        with self.assertRaises(HTTPException) as raised:
            asyncio.run(invoke())
        self.assertEqual(raised.exception.status_code, 403)

    def test_cache_hit_skips_inference_and_records_dollars(self):
        cache = FakeCache(
            CacheResult(True, "L1_EXACT", "cached response", 30, 1.0, 10, 20)
        )
        request = make_request(self.identity)

        async def invoke():
            return await run_cached_inference(
                request,
                cache=cache,
                scope=make_scope(),
                prompt="A sufficiently long prompt",
                inference=lambda: self.fail("cache hit must not invoke model"),
                pricing=self.pricing,
                ledger=self.ledger,
            )

        self.assertEqual(asyncio.run(invoke()), "cached response")
        self.assertEqual(asyncio.run(self.ledger.stats(self.identity))["hits"], 1)
        self.assertEqual(request.state.buddy_cache_layer, "L1_EXACT")

    def test_invalid_scope_type_fails_closed_without_attribute_error(self):
        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        request = make_request(self.identity)

        async def invoke():
            return await run_cached_inference(
                request,
                cache=cache,
                scope=None,
                prompt="A sufficiently long prompt",
                inference=lambda: self.fail("invalid scope must not call inference"),
                pricing=self.pricing,
                ledger=self.ledger,
            )

        with self.assertRaises(HTTPException) as raised:
            asyncio.run(invoke())
        self.assertEqual(raised.exception.status_code, 503)
        self.assertEqual(cache.lookup_calls, 0)

    def test_model_revision_pricing_mismatch_fails_before_lookup(self):
        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        wrong_price = CachePricing(
            "local-350m",
            "different-model-revision",
            Decimal("2.00"),
            Decimal("8.00"),
            "prices-2026-12",
        )
        request = make_request(self.identity)

        async def invoke():
            return await run_cached_inference(
                request,
                cache=cache,
                scope=make_scope(),
                prompt="A sufficiently long prompt",
                inference=lambda: self.fail("must not call inference"),
                pricing=wrong_price,
                ledger=self.ledger,
            )

        with self.assertRaises(HTTPException) as raised:
            asyncio.run(invoke())
        self.assertEqual(raised.exception.status_code, 503)
        self.assertEqual(cache.lookup_calls, 0)

    def test_successful_miss_stores_only_measured_success(self):
        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        request = make_request(self.identity)

        async def invoke():
            return await run_cached_inference(
                request,
                cache=cache,
                scope=make_scope(),
                prompt="A sufficiently long prompt",
                inference=lambda: {
                    "success": True,
                    "response": "generated response",
                    "input_tokens": 17,
                    "output_tokens": 23,
                },
                pricing=self.pricing,
                ledger=self.ledger,
            )

        self.assertEqual(asyncio.run(invoke()), "generated response")
        self.assertEqual(cache.lookup_kwargs["data_classification"], "private")
        self.assertEqual(len(cache.stored), 1)
        self.assertEqual(request.state.buddy_cache_layer, "MISS")

    def test_cache_backend_outage_falls_back_to_inference_and_is_reported(self):
        class BrokenCache:
            def lookup(self, *args, **kwargs):
                raise ConnectionError("cache unavailable")

            def store(self, *args, **kwargs):
                raise ConnectionError("cache unavailable")

        request = make_request(self.identity)

        async def invoke():
            return await run_cached_inference(
                request,
                cache=BrokenCache(),
                scope=make_scope(),
                prompt="A sufficiently long prompt",
                inference=lambda: {
                    "success": True,
                    "response": "fresh answer",
                    "input_tokens": 10,
                    "output_tokens": 5,
                },
                pricing=self.pricing,
                ledger=self.ledger,
            )

        self.assertEqual(asyncio.run(invoke()), "fresh answer")
        self.assertEqual(request.state.buddy_cache_layer, "STORE_UNAVAILABLE")

    def test_malformed_cache_hit_is_not_served_or_counted(self):
        cache = FakeCache(CacheResult(True, "L1_EXACT", None, 0, 1.0, 0, 0))
        request = make_request(self.identity)

        async def invoke():
            return await run_cached_inference(
                request,
                cache=cache,
                scope=make_scope(),
                prompt="A sufficiently long prompt",
                inference=lambda: {
                    "success": True,
                    "response": "fresh answer",
                    "input_tokens": 12,
                    "output_tokens": 4,
                },
                pricing=self.pricing,
                ledger=self.ledger,
            )

        self.assertEqual(asyncio.run(invoke()), "fresh answer")
        self.assertEqual(asyncio.run(self.ledger.stats(self.identity))["hits"], 0)

    def test_provider_cache_revalidates_paid_approval_before_cache_hit(self):
        from unittest.mock import patch

        cache = FakeCache(
            CacheResult(True, "L1_EXACT", "cached provider answer", 30, 1.0, 10, 20)
        )
        request = make_request(self.identity)
        approvals = []

        async def invoke():
            return await run_cached_provider_completion(
                request,
                cache=cache,
                scope=self.provider_scope,
                messages=[{"role": "user", "content": "public question"}],
                provider_id="openai",
                model_id="gpt-5.4-mini",
                paid_approval_id="approval-1",
                verify_paid_approval=lambda *args: approvals.append(args) or True,
                pricing=self.provider_pricing,
                ledger=self.ledger,
            )

        with patch(
            "buddy.models.provider_runtime.chat_completion",
            side_effect=AssertionError("cache hit must skip provider"),
        ):
            self.assertEqual(asyncio.run(invoke()), "cached provider answer")
        self.assertEqual(approvals, [("openai", "gpt-5.4-mini", "approval-1")])
        self.assertEqual(cache.lookup_calls, 1)

    def test_provider_cache_rejects_model_removed_from_allowlist_before_lookup(self):
        cache = FakeCache(CacheResult(True, "L1_EXACT", "stale answer", 1, 1.0, 1, 0))
        request = make_request(self.identity)

        async def invoke():
            return await run_cached_provider_completion(
                request,
                cache=cache,
                scope=make_scope("retired-model"),
                messages=[{"role": "user", "content": "public question"}],
                provider_id="openai",
                model_id="retired-model",
                paid_approval_id="approval-1",
                verify_paid_approval=lambda *_args: True,
                pricing=self.provider_pricing,
                ledger=self.ledger,
            )

        with self.assertRaises(HTTPException) as raised:
            asyncio.run(invoke())
        self.assertEqual(raised.exception.status_code, 403)
        self.assertEqual(cache.lookup_calls, 0)

    def test_provider_cache_validates_messages_before_cache_hit(self):
        cache = FakeCache(CacheResult(True, "L1_EXACT", "stale answer", 1, 1.0, 1, 0))
        request = make_request(self.identity)

        async def invoke():
            return await run_cached_provider_completion(
                request,
                cache=cache,
                scope=self.provider_scope,
                messages=[{"role": "tool", "content": "not an allowed provider role"}],
                provider_id="openai",
                model_id="gpt-5.4-mini",
                paid_approval_id="approval-1",
                verify_paid_approval=lambda *_args: True,
                pricing=self.provider_pricing,
                ledger=self.ledger,
            )

        with self.assertRaises(HTTPException) as raised:
            asyncio.run(invoke())
        self.assertEqual(raised.exception.status_code, 422)
        self.assertEqual(cache.lookup_calls, 0)

    def test_provider_cache_blocks_unapproved_call_before_lookup(self):
        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        request = make_request(self.identity)

        async def invoke():
            return await run_cached_provider_completion(
                request,
                cache=cache,
                scope=self.provider_scope,
                messages=[{"role": "user", "content": "public question"}],
                provider_id="openai",
                model_id="gpt-5.4-mini",
                paid_approval_id="approval-1",
                verify_paid_approval=lambda *_args: False,
                pricing=self.provider_pricing,
                ledger=self.ledger,
            )

        with self.assertRaises(HTTPException) as raised:
            asyncio.run(invoke())
        self.assertEqual(raised.exception.status_code, 403)
        self.assertEqual(cache.lookup_calls, 0)

    def test_provider_semantic_cache_requires_and_passes_exact_token_count(self):
        from unittest.mock import patch

        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        request = make_request(self.identity)
        provider_result = {
            "status": "COMPLETED",
            "model": "gpt-5.4-mini",
            "response_text": "answer",
            "usage": {"prompt_tokens": 13, "completion_tokens": 7, "total_tokens": 20},
        }

        async def invoke():
            return await run_cached_provider_completion(
                request,
                cache=cache,
                scope=self.provider_scope,
                messages=[{"role": "user", "content": "public question"}],
                provider_id="openai",
                model_id="gpt-5.4-mini",
                paid_approval_id="approval-1",
                verify_paid_approval=lambda *_args: True,
                pricing=self.provider_pricing,
                ledger=self.ledger,
                semantic_allowed=True,
                input_token_count=11,
            )

        with patch(
            "buddy.models.provider_runtime.chat_completion",
            return_value=provider_result,
        ):
            self.assertEqual(asyncio.run(invoke()), "answer")
        self.assertEqual(cache.lookup_kwargs["query_input_tokens"], 11)

    def test_provider_semantic_cache_rejects_missing_token_count_before_lookup(self):
        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        request = make_request(self.identity)

        async def invoke():
            return await run_cached_provider_completion(
                request,
                cache=cache,
                scope=self.provider_scope,
                messages=[{"role": "user", "content": "public question"}],
                provider_id="openai",
                model_id="gpt-5.4-mini",
                paid_approval_id="approval-1",
                verify_paid_approval=lambda *_args: True,
                pricing=self.provider_pricing,
                ledger=self.ledger,
                semantic_allowed=True,
            )

        with self.assertRaises(HTTPException) as raised:
            asyncio.run(invoke())
        self.assertEqual(raised.exception.status_code, 422)
        self.assertEqual(cache.lookup_calls, 0)

    def test_provider_model_alias_mismatch_returns_answer_without_caching(self):
        from unittest.mock import patch

        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        request = make_request(self.identity)
        provider_result = {
            "status": "COMPLETED",
            "model": "different-routed-model",
            "response_text": "valid but differently routed answer",
            "usage": {"prompt_tokens": 13, "completion_tokens": 7, "total_tokens": 20},
        }

        async def invoke():
            return await run_cached_provider_completion(
                request,
                cache=cache,
                scope=self.provider_scope,
                messages=[{"role": "user", "content": "public question"}],
                provider_id="openai",
                model_id="gpt-5.4-mini",
                paid_approval_id="approval-1",
                verify_paid_approval=lambda *_args: True,
                pricing=self.provider_pricing,
                ledger=self.ledger,
            )

        with patch(
            "buddy.models.provider_runtime.chat_completion",
            return_value=provider_result,
        ):
            self.assertEqual(
                asyncio.run(invoke()), "valid but differently routed answer"
            )
        self.assertEqual(cache.stored, [])
        self.assertEqual(request.state.buddy_cache_layer, "BYPASS_UNSTABLE_MODEL")

    def test_nonzero_temperature_disables_provider_cache_reuse(self):
        from unittest.mock import patch

        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        request = make_request(self.identity)
        provider_result = {
            "status": "COMPLETED",
            "model": "gpt-5.4-mini",
            "response_text": "answer",
            "usage": {"prompt_tokens": 13, "completion_tokens": 7, "total_tokens": 20},
        }

        async def invoke():
            return await run_cached_provider_completion(
                request,
                cache=cache,
                scope=self.provider_scope,
                messages=[{"role": "user", "content": "public question"}],
                provider_id="openai",
                model_id="gpt-5.4-mini",
                paid_approval_id="approval-1",
                verify_paid_approval=lambda *_args: True,
                pricing=self.provider_pricing,
                ledger=self.ledger,
                temperature=0.7,
            )

        with patch(
            "buddy.models.provider_runtime.chat_completion",
            return_value=provider_result,
        ):
            self.assertEqual(asyncio.run(invoke()), "answer")
        self.assertTrue(cache.lookup_kwargs["bypass_cache"])
        self.assertTrue(cache.stored[0][1]["bypass_cache"])

    def test_provider_cache_stores_only_measured_provider_usage(self):
        from unittest.mock import patch

        cache = FakeCache(CacheResult(False, "MISS", None, 0))
        request = make_request(self.identity)
        provider_result = {
            "status": "COMPLETED",
            "model": "gpt-5.4-mini",
            "response_text": "provider answer",
            "usage": {"prompt_tokens": 13, "completion_tokens": 7, "total_tokens": 20},
        }

        async def invoke():
            return await run_cached_provider_completion(
                request,
                cache=cache,
                scope=self.provider_scope,
                messages=[{"role": "user", "content": "public question"}],
                provider_id="openai",
                model_id="gpt-5.4-mini",
                paid_approval_id="approval-1",
                verify_paid_approval=lambda *_args: True,
                pricing=self.provider_pricing,
                ledger=self.ledger,
            )

        with patch(
            "buddy.models.provider_runtime.chat_completion",
            return_value=provider_result,
        ):
            self.assertEqual(asyncio.run(invoke()), "provider answer")
        self.assertEqual(len(cache.stored), 1)
        self.assertEqual(cache.stored[0][0][3:], (13, 7))
        self.assertEqual(cache.stored[0][1]["data_classification"], "public")

    def test_failed_or_unmeasured_inference_is_never_cached(self):
        for payload in (
            {
                "success": False,
                "response": "untrusted",
                "input_tokens": 2,
                "output_tokens": 2,
            },
            {"success": True, "response": "missing usage"},
        ):
            cache = FakeCache(CacheResult(False, "MISS", None, 0))
            request = make_request(self.identity)

            async def invoke(request=request, cache=cache, payload=payload):
                return await run_cached_inference(
                    request,
                    cache=cache,
                    scope=self.provider_scope,
                    prompt="A sufficiently long prompt",
                    inference=lambda: payload,
                    pricing=self.provider_pricing,
                    ledger=self.ledger,
                )

            with self.assertRaises(HTTPException):
                asyncio.run(invoke())
            self.assertEqual(cache.stored, [])


if __name__ == "__main__":
    unittest.main()
