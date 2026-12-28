"""Fail-closed FastAPI integration and per-principal cache savings telemetry."""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import json
import math
import os
import sqlite3
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from buddy_semantic_cache import CacheResult, CacheScope


@dataclass(frozen=True)
class VerifiedCacheIdentity:
    tenant_id: str
    principal_id: str
    role: str
    division_id: str
    can_view_division_metrics: bool = False

    def __post_init__(self):
        if any(
            not isinstance(value, str) or not value.strip()
            for value in (
                self.tenant_id,
                self.principal_id,
                self.role,
                self.division_id,
            )
        ):
            raise ValueError(
                "verified tenant, principal, role, and division are required"
            )
        if type(self.can_view_division_metrics) is not bool:
            raise ValueError(
                "division metrics authorization must be a verified boolean"
            )


@dataclass(frozen=True)
class CachePricing:
    model_id: str
    model_revision: str
    input_usd_per_million_tokens: Decimal
    output_usd_per_million_tokens: Decimal
    pricing_version: str

    def __post_init__(self):
        if (
            not isinstance(self.model_id, str)
            or not self.model_id.strip()
            or not isinstance(self.model_revision, str)
            or not self.model_revision.strip()
            or not isinstance(self.pricing_version, str)
            or not self.pricing_version.strip()
        ):
            raise ValueError(
                "model, immutable revision, and pricing version are required"
            )
        for value in (
            self.input_usd_per_million_tokens,
            self.output_usd_per_million_tokens,
        ):
            if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
                raise ValueError(
                    "token prices must be finite, non-negative Decimal values"
                )


def build_cache_scope(
    identity: VerifiedCacheIdentity,
    *,
    model_id: str,
    model_revision: str,
    prompt_version: str,
    policy_version: str,
    context_fingerprint: str,
    embedder=None,
) -> CacheScope:
    """Build a scope from verified identity and the active immutable model revisions."""
    if not isinstance(identity, VerifiedCacheIdentity):
        raise TypeError("verified cache identity is required")
    return CacheScope(
        tenant_id=identity.tenant_id,
        principal_id=identity.principal_id,
        role=identity.role,
        division_id=identity.division_id,
        model_id=model_id,
        model_revision=model_revision,
        prompt_version=prompt_version,
        policy_version=policy_version,
        context_fingerprint=context_fingerprint,
        embedding_model_id=getattr(embedder, "model_id", "none"),
        embedding_model_revision=getattr(embedder, "model_revision", "none"),
    )


def resolve_verified_identity(request: Request) -> VerifiedCacheIdentity | None:
    """Read identity only from trusted request.state set by host authentication middleware.

    No tenant/user/role/division HTTP headers, query parameters, or body fields are trusted.
    """
    principal = getattr(request.state, "authenticated_principal", None)
    if principal is None:
        return None
    try:
        return VerifiedCacheIdentity(
            tenant_id=principal.tenant_id,
            principal_id=getattr(principal, "user_id", None)
            or getattr(principal, "principal_id", None),
            role=request.state.authorized_role,
            division_id=request.state.authorized_division_id,
            can_view_division_metrics=getattr(
                request.state, "can_view_division_metrics", False
            )
            is True,
        )
    except (AttributeError, TypeError, ValueError):
        return None


class BuddyCacheIdentityMiddleware:
    """Capture verified identity after upstream auth; never infer it from request headers."""

    def __init__(
        self,
        app,
        identity_resolver: Callable[
            [Request], VerifiedCacheIdentity | None
        ] = resolve_verified_identity,
    ):
        self.app = app
        self.identity_resolver = identity_resolver

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        from starlette.requests import Request as StarletteRequest

        request = StarletteRequest(scope, receive=receive)
        identity = self.identity_resolver(request)
        state = scope.setdefault("state", {})
        state.pop("buddy_cache_identity", None)
        if identity is not None:
            state["buddy_cache_identity"] = identity
        await self.app(scope, receive, send)


class CacheSavingsLedger:
    """Atomic local SQLite ledger, or shared Redis hashes for multi-worker deployments."""

    def __init__(
        self,
        db_path: str | Path = "artifacts/telemetry/buddy_cache_savings.sqlite3",
        redis_client=None,
        key_prefix: str = "buddy:cache:savings:v1",
    ):
        self.db_path = str(db_path)
        self.redis = redis_client
        self.key_prefix = key_prefix.rstrip(":")
        if self.redis is None:
            path = Path(self.db_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
            with sqlite3.connect(self.db_path, timeout=15) as db:
                db.execute("PRAGMA journal_mode=WAL")
                db.execute(
                    """CREATE TABLE IF NOT EXISTS cache_savings (
                    tenant_id TEXT NOT NULL, principal_id TEXT NOT NULL, division_id TEXT NOT NULL,
                    hits INTEGER NOT NULL DEFAULT 0,
                    input_tokens_saved INTEGER NOT NULL DEFAULT 0,
                    output_tokens_saved INTEGER NOT NULL DEFAULT 0,
                    savings_nanos INTEGER NOT NULL DEFAULT 0,
                    pricing_versions TEXT NOT NULL DEFAULT '{}',
                    layer_counts TEXT NOT NULL DEFAULT '{}',
                    PRIMARY KEY(tenant_id, principal_id, division_id)
                )"""
                )
                db.execute(
                    """CREATE TABLE IF NOT EXISTS cache_savings_division (
                    tenant_id TEXT NOT NULL, division_id TEXT NOT NULL,
                    hits INTEGER NOT NULL DEFAULT 0,
                    input_tokens_saved INTEGER NOT NULL DEFAULT 0,
                    output_tokens_saved INTEGER NOT NULL DEFAULT 0,
                    savings_nanos INTEGER NOT NULL DEFAULT 0,
                    pricing_versions TEXT NOT NULL DEFAULT '{}',
                    layer_counts TEXT NOT NULL DEFAULT '{}',
                    PRIMARY KEY(tenant_id, division_id)
                )"""
                )
                columns = {
                    row[1] for row in db.execute("PRAGMA table_info(cache_savings)")
                }
                if "savings_nanos" not in columns:
                    db.execute(
                        "ALTER TABLE cache_savings ADD COLUMN savings_nanos INTEGER NOT NULL DEFAULT 0"
                    )
                    if "savings_micros" in columns:
                        db.execute(
                            "UPDATE cache_savings SET savings_nanos=savings_micros*1000"
                        )
                if "layer_counts" not in columns:
                    db.execute(
                        "ALTER TABLE cache_savings ADD COLUMN layer_counts TEXT NOT NULL DEFAULT '{}'"
                    )
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass

    def _key(self, identity: VerifiedCacheIdentity) -> str:
        encoded = json.dumps(
            [identity.tenant_id, identity.principal_id, identity.division_id],
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        return f"{self.key_prefix}:{hashlib.sha256(encoded).hexdigest()}"

    def _division_key(self, identity: VerifiedCacheIdentity) -> str:
        encoded = json.dumps(
            [identity.tenant_id, identity.division_id],
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        return f"{self.key_prefix}:division:{hashlib.sha256(encoded).hexdigest()}"

    @staticmethod
    def _nanos(tokens: int, rate: Decimal) -> int:
        # USD per 1M tokens converted to nano-USD, preserving very small cache hits.
        return int(
            (Decimal(tokens) * rate * 1000).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        )

    async def record(
        self,
        identity: VerifiedCacheIdentity,
        result: CacheResult,
        pricing: CachePricing,
    ) -> dict:
        if not isinstance(identity, VerifiedCacheIdentity) or not isinstance(
            pricing, CachePricing
        ):
            raise TypeError("verified identity and server pricing are required")
        if not isinstance(result, CacheResult):
            raise TypeError("cache result is required")
        if not result.hit:
            return {"recorded": False, "reason": "cache_miss"}
        input_tokens = result.input_tokens_saved
        output_tokens = result.output_tokens_saved
        if (
            type(input_tokens) is not int
            or type(output_tokens) is not int
            or min(input_tokens, output_tokens) < 0
            or type(result.tokens_saved) is not int
            or result.tokens_saved < 0
            or result.tokens_saved != input_tokens + output_tokens
            or not isinstance(result.layer, str)
            or not result.layer.strip()
        ):
            raise ValueError(
                "cache result must contain a layer and measured non-negative token counts"
            )
        input_nanos = self._nanos(input_tokens, pricing.input_usd_per_million_tokens)
        output_nanos = self._nanos(output_tokens, pricing.output_usd_per_million_tokens)
        total = input_nanos + output_nanos
        if self.redis is not None:
            key = self._key(identity)
            pipe = self.redis.pipeline(transaction=True)
            pipe.hincrby(key, "hits", 1)
            pipe.hincrby(key, "input_tokens_saved", input_tokens)
            pipe.hincrby(key, "output_tokens_saved", output_tokens)
            pipe.hincrby(key, "savings_nanos", total)
            pipe.hincrby(key, f"layer:{result.layer}", 1)
            division_key = self._division_key(identity)
            pipe.hincrby(division_key, "hits", 1)
            pipe.hincrby(division_key, "input_tokens_saved", input_tokens)
            pipe.hincrby(division_key, "output_tokens_saved", output_tokens)
            pipe.hincrby(division_key, "savings_nanos", total)
            pipe.hincrby(division_key, f"layer:{result.layer}", 1)
            pipe.hset(
                key,
                f"pricing:{pricing.model_id}@{pricing.model_revision}",
                pricing.pricing_version,
            )
            pipe.hset(
                division_key,
                f"pricing:{pricing.model_id}@{pricing.model_revision}",
                pricing.pricing_version,
            )
            pipeline_result = pipe.execute()
            if inspect.isawaitable(pipeline_result):
                await pipeline_result
        else:
            await asyncio.to_thread(
                self._record_sqlite,
                identity,
                input_tokens,
                output_tokens,
                total,
                f"{pricing.model_id}@{pricing.model_revision}",
                pricing.pricing_version,
                result.layer,
            )
        return {
            "recorded": True,
            "hits_added": 1,
            "input_tokens_saved": input_tokens,
            "output_tokens_saved": output_tokens,
            "savings_usd": total / 1_000_000_000,
            "pricing_version": pricing.pricing_version,
        }

    def _record_sqlite(
        self,
        identity,
        input_tokens,
        output_tokens,
        total,
        model_id,
        pricing_version,
        layer,
    ):
        with sqlite3.connect(self.db_path, timeout=15) as db:
            row = db.execute(
                "SELECT pricing_versions,layer_counts FROM cache_savings WHERE tenant_id=? AND principal_id=? AND division_id=?",
                (identity.tenant_id, identity.principal_id, identity.division_id),
            ).fetchone()
            versions = json.loads(row[0]) if row else {}
            layers = json.loads(row[1]) if row else {}
            versions[model_id] = pricing_version
            layers[layer] = layers.get(layer, 0) + 1
            db.execute(
                """INSERT INTO cache_savings
                (tenant_id,principal_id,division_id,hits,input_tokens_saved,
                 output_tokens_saved,savings_nanos,pricing_versions,layer_counts)
                VALUES(?,?,?,1,?,?,?,?,?)
                ON CONFLICT(tenant_id,principal_id,division_id) DO UPDATE SET
                  hits=hits+1,
                  input_tokens_saved=input_tokens_saved+excluded.input_tokens_saved,
                  output_tokens_saved=output_tokens_saved+excluded.output_tokens_saved,
                  savings_nanos=savings_nanos+excluded.savings_nanos,
                  pricing_versions=excluded.pricing_versions,
                  layer_counts=excluded.layer_counts""",
                (
                    identity.tenant_id,
                    identity.principal_id,
                    identity.division_id,
                    input_tokens,
                    output_tokens,
                    total,
                    json.dumps(versions),
                    json.dumps(layers),
                ),
            )
            division_row = db.execute(
                "SELECT pricing_versions,layer_counts FROM cache_savings_division WHERE tenant_id=? AND division_id=?",
                (identity.tenant_id, identity.division_id),
            ).fetchone()
            division_versions = json.loads(division_row[0]) if division_row else {}
            division_layers = json.loads(division_row[1]) if division_row else {}
            division_versions[model_id] = pricing_version
            division_layers[layer] = division_layers.get(layer, 0) + 1
            db.execute(
                """INSERT INTO cache_savings_division
                (tenant_id,division_id,hits,input_tokens_saved,output_tokens_saved,
                 savings_nanos,pricing_versions,layer_counts)
                VALUES(?,?,1,?,?,?,?,?)
                ON CONFLICT(tenant_id,division_id) DO UPDATE SET
                  hits=hits+1,
                  input_tokens_saved=input_tokens_saved+excluded.input_tokens_saved,
                  output_tokens_saved=output_tokens_saved+excluded.output_tokens_saved,
                  savings_nanos=savings_nanos+excluded.savings_nanos,
                  pricing_versions=excluded.pricing_versions,
                  layer_counts=excluded.layer_counts""",
                (
                    identity.tenant_id,
                    identity.division_id,
                    input_tokens,
                    output_tokens,
                    total,
                    json.dumps(division_versions),
                    json.dumps(division_layers),
                ),
            )

    def _stats_sqlite(self, identity):
        with sqlite3.connect(self.db_path, timeout=15) as db:
            db.row_factory = sqlite3.Row
            found = db.execute(
                """SELECT hits,input_tokens_saved,output_tokens_saved,
                savings_nanos,pricing_versions,layer_counts FROM cache_savings
                WHERE tenant_id=? AND principal_id=? AND division_id=?""",
                (identity.tenant_id, identity.principal_id, identity.division_id),
            ).fetchone()
        row = (
            dict(found)
            if found
            else {
                "hits": 0,
                "input_tokens_saved": 0,
                "output_tokens_saved": 0,
                "savings_nanos": 0,
                "pricing_versions": "{}",
                "layer_counts": "{}",
            }
        )
        row["pricing_versions"] = json.loads(row["pricing_versions"])
        row["layer_counts"] = json.loads(row["layer_counts"])
        return row

    async def division_stats(self, identity: VerifiedCacheIdentity) -> dict:
        if (
            not isinstance(identity, VerifiedCacheIdentity)
            or not identity.can_view_division_metrics
        ):
            raise PermissionError("verified division-metrics authorization is required")
        if self.redis is not None:
            raw = self.redis.hgetall(self._division_key(identity))
            if inspect.isawaitable(raw):
                raw = await raw
            values = {
                key.decode() if isinstance(key, bytes) else key: value
                for key, value in raw.items()
            }
            get_int = lambda name: int(values.get(name, 0))
            pricing = {
                key.split(":", 1)[1]: (
                    value.decode() if isinstance(value, bytes) else str(value)
                )
                for key, value in values.items()
                if key.startswith("pricing:")
            }
            layers = {
                key.split(":", 1)[1]: int(value)
                for key, value in values.items()
                if key.startswith("layer:")
            }
            row = {
                "hits": get_int("hits"),
                "input_tokens_saved": get_int("input_tokens_saved"),
                "output_tokens_saved": get_int("output_tokens_saved"),
                "savings_nanos": get_int("savings_nanos"),
                "pricing_versions": pricing,
                "layer_counts": layers,
            }
        else:

            def read():
                with sqlite3.connect(self.db_path, timeout=15) as db:
                    db.row_factory = sqlite3.Row
                    found = db.execute(
                        """SELECT hits,input_tokens_saved,output_tokens_saved,savings_nanos,
                                  pricing_versions,layer_counts
                           FROM cache_savings_division WHERE tenant_id=? AND division_id=?""",
                        (identity.tenant_id, identity.division_id),
                    ).fetchone()
                return (
                    dict(found)
                    if found
                    else {
                        "hits": 0,
                        "input_tokens_saved": 0,
                        "output_tokens_saved": 0,
                        "savings_nanos": 0,
                        "pricing_versions": "{}",
                        "layer_counts": "{}",
                    }
                )

            row = await asyncio.to_thread(read)
            row["pricing_versions"] = json.loads(row["pricing_versions"])
            row["layer_counts"] = json.loads(row["layer_counts"])
        return {
            "tenant_id": identity.tenant_id,
            "division_id": identity.division_id,
            "hits": int(row["hits"]),
            "input_tokens_saved": int(row["input_tokens_saved"]),
            "output_tokens_saved": int(row["output_tokens_saved"]),
            "total_tokens_saved": int(row["input_tokens_saved"])
            + int(row["output_tokens_saved"]),
            "savings_usd": int(row["savings_nanos"]) / 1_000_000_000,
            "pricing_versions": row["pricing_versions"],
            "hits_by_layer": row["layer_counts"],
        }

    async def stats(self, identity: VerifiedCacheIdentity) -> dict:
        if not isinstance(identity, VerifiedCacheIdentity):
            raise TypeError("verified identity is required")
        if self.redis is not None:
            raw = self.redis.hgetall(self._key(identity))
            if inspect.isawaitable(raw):
                raw = await raw
            values = {
                key.decode() if isinstance(key, bytes) else key: value
                for key, value in raw.items()
            }
            get_int = lambda name: int(values.get(name, 0))
            pricing = {
                key.split(":", 1)[1]: (
                    value.decode() if isinstance(value, bytes) else str(value)
                )
                for key, value in values.items()
                if key.startswith("pricing:")
            }
            row = {
                "hits": get_int("hits"),
                "input_tokens_saved": get_int("input_tokens_saved"),
                "output_tokens_saved": get_int("output_tokens_saved"),
                "savings_nanos": get_int("savings_nanos"),
                "pricing_versions": pricing,
                "layer_counts": {
                    key.split(":", 1)[1]: int(value)
                    for key, value in values.items()
                    if key.startswith("layer:")
                },
            }
        else:
            row = await asyncio.to_thread(self._stats_sqlite, identity)
        return {
            "tenant_id": identity.tenant_id,
            "principal_id": identity.principal_id,
            "division_id": identity.division_id,
            "hits": int(row["hits"]),
            "input_tokens_saved": int(row["input_tokens_saved"]),
            "output_tokens_saved": int(row["output_tokens_saved"]),
            "total_tokens_saved": int(row["input_tokens_saved"])
            + int(row["output_tokens_saved"]),
            "savings_usd": int(row["savings_nanos"]) / 1_000_000_000,
            "pricing_versions": row["pricing_versions"],
            "hits_by_layer": row["layer_counts"],
            "savings_are_measured_from_cache_hits": True,
        }


async def _invoke(callable_obj, *args, **kwargs):
    if inspect.iscoroutinefunction(callable_obj):
        return await callable_obj(*args, **kwargs)
    result = await asyncio.to_thread(callable_obj, *args, **kwargs)
    if inspect.isawaitable(result):
        return await result
    return result


async def run_cached_inference(
    request: Request,
    *,
    cache,
    scope: CacheScope,
    prompt: str,
    inference: Callable[[], Any | Awaitable[Any]],
    pricing: CachePricing,
    ledger: CacheSavingsLedger,
    input_token_count: int | None = None,
    namespace: str = "default",
    data_classification: str = "private",
    semantic_allowed: bool = False,
    freshness_key: str = "static",
    bypass_cache: bool = False,
    requires_live_data: bool = False,
    non_deterministic: bool = False,
    contains_secrets: bool = False,
    tool_side_effects: bool = False,
) -> str:
    """Wrap one inference call. Inference must return measured token usage and success."""
    identity = getattr(
        request.state, "buddy_cache_identity", None
    ) or resolve_verified_identity(request)
    if not isinstance(identity, VerifiedCacheIdentity):
        raise HTTPException(
            status_code=503,
            detail="Cache reuse is disabled: verified request identity is unavailable",
        )
    if not isinstance(scope, CacheScope) or not isinstance(pricing, CachePricing):
        raise HTTPException(
            status_code=503,
            detail="A validated cache scope and server pricing schedule are required",
        )
    if (scope.tenant_id, scope.principal_id, scope.role, scope.division_id) != (
        identity.tenant_id,
        identity.principal_id,
        identity.role,
        identity.division_id,
    ):
        raise HTTPException(
            status_code=403,
            detail="Cache scope does not match the verified request principal",
        )
    if (
        pricing.model_id != scope.model_id
        or pricing.model_revision != scope.model_revision
    ):
        raise HTTPException(
            status_code=503,
            detail="Cache pricing does not match the scoped model revision",
        )
    cache_unavailable = False
    try:
        lookup = await _invoke(
            cache.lookup,
            scope,
            prompt,
            namespace=namespace,
            data_classification=data_classification,
            semantic_allowed=semantic_allowed,
            freshness_key=freshness_key,
            query_input_tokens=input_token_count,
            bypass_cache=bypass_cache,
            requires_live_data=requires_live_data,
            non_deterministic=non_deterministic,
            contains_secrets=contains_secrets,
            tool_side_effects=tool_side_effects,
        )
    except Exception:  # noqa: BLE001
        # A backend outage becomes a miss, never an unverified reuse.
        cache_unavailable = True
        lookup = CacheResult(False, "CACHE_UNAVAILABLE", None, 0)
    if (
        not isinstance(lookup, CacheResult)
        or lookup.hit
        and (
            not isinstance(lookup.response, str)
            or not isinstance(lookup.layer, str)
            or not lookup.layer.strip()
            or type(lookup.tokens_saved) is not int
            or lookup.tokens_saved < 0
            or type(lookup.input_tokens_saved) is not int
            or type(lookup.output_tokens_saved) is not int
            or min(lookup.input_tokens_saved, lookup.output_tokens_saved) < 0
            or lookup.tokens_saved
            != lookup.input_tokens_saved + lookup.output_tokens_saved
        )
    ):
        lookup = CacheResult(False, "INVALID_CACHE_RESULT", None, 0)
    if lookup.hit:
        try:
            await ledger.record(identity, lookup, pricing)
            request.state.buddy_cache_savings_status = "RECORDED"
        except Exception:  # noqa: BLE001
            request.state.buddy_cache_savings_status = "UNAVAILABLE"
        request.state.buddy_cache_layer = lookup.layer
        return lookup.response
    generated = await _invoke(inference)
    if not isinstance(generated, dict) or generated.get("success") is not True:
        raise HTTPException(
            status_code=502,
            detail="Inference did not return a verified successful result",
        )
    response = generated.get("response")
    input_tokens = generated.get("input_tokens")
    output_tokens = generated.get("output_tokens")
    if (
        not isinstance(response, str)
        or type(input_tokens) is not int
        or type(output_tokens) is not int
        or input_tokens < 0
        or output_tokens < 0
    ):
        raise HTTPException(
            status_code=502, detail="Inference did not return measured token usage"
        )
    if generated.get("cache_store_allowed", True) is not True:
        request.state.buddy_cache_layer = "BYPASS_UNSTABLE_MODEL"
        return response
    try:
        stored = await _invoke(
            cache.store,
            scope,
            prompt,
            response,
            input_tokens,
            output_tokens,
            namespace=namespace,
            data_classification=data_classification,
            semantic_allowed=semantic_allowed,
            freshness_key=freshness_key,
            bypass_cache=bypass_cache,
            requires_live_data=requires_live_data,
            non_deterministic=non_deterministic,
            contains_secrets=contains_secrets,
            tool_side_effects=tool_side_effects,
        )
        if (
            bypass_cache
            or requires_live_data
            or non_deterministic
            or contains_secrets
            or tool_side_effects
        ):
            request.state.buddy_cache_layer = "BYPASS"
        elif stored is False:
            request.state.buddy_cache_layer = "STORE_SKIPPED"
        elif cache_unavailable:
            request.state.buddy_cache_layer = "CACHE_UNAVAILABLE"
        else:
            request.state.buddy_cache_layer = "MISS"
    except Exception:  # noqa: BLE001
        request.state.buddy_cache_layer = "STORE_UNAVAILABLE"
    return response


async def run_cached_provider_completion(
    request: Request,
    *,
    cache,
    scope: CacheScope,
    messages: list[dict[str, str]],
    provider_id: str,
    model_id: str,
    paid_approval_id: str,
    verify_paid_approval: Callable[[str, str, str], bool | Awaitable[bool]],
    pricing: CachePricing,
    ledger: CacheSavingsLedger,
    max_tokens: int = 512,
    timeout_seconds: int = 30,
    temperature: float | None = 0.0,
    input_token_count: int | None = None,
    namespace: str = "provider-chat",
    semantic_allowed: bool = False,
    freshness_key: str = "static",
    bypass_cache: bool = False,
    requires_live_data: bool = False,
    non_deterministic: bool = False,
    contains_secrets: bool = False,
    tool_side_effects: bool = False,
) -> str:
    """Cache an existing governed provider-runtime call without bypassing paid approval.

    Approval is revalidated before *every* lookup, including cache hits. The cache key
    is the canonical full message array, not a separately supplied user prompt.
    """
    if not callable(verify_paid_approval):
        raise HTTPException(
            status_code=503, detail="A trusted paid-approval verifier is required"
        )
    if not isinstance(scope, CacheScope) or scope.model_id != model_id:
        raise HTTPException(
            status_code=503, detail="Provider model does not match the cache scope"
        )
    from buddy.models.provider_runtime import MODEL_PATTERN, PROVIDERS, _approved_models

    provider = PROVIDERS.get(provider_id) if isinstance(provider_id, str) else None
    if (
        provider is None
        or not isinstance(model_id, str)
        or not MODEL_PATTERN.fullmatch(model_id)
        or model_id not in _approved_models(provider_id, provider)
    ):
        raise HTTPException(
            status_code=403, detail="Provider or model is not currently allowlisted"
        )
    if provider.paid and (
        not isinstance(paid_approval_id, str) or not paid_approval_id.strip()
    ):
        raise HTTPException(
            status_code=403, detail="Paid provider approval ID is required"
        )
    if (
        isinstance(max_tokens, bool)
        or not isinstance(max_tokens, int)
        or not 1 <= max_tokens <= 8192
        or isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, int)
        or not 1 <= timeout_seconds <= 120
    ):
        raise HTTPException(
            status_code=422, detail="Provider token or timeout limit is invalid"
        )
    if temperature is not None and (
        isinstance(temperature, bool)
        or not isinstance(temperature, (int, float))
        or not math.isfinite(temperature)
        or not 0 <= temperature <= 2
    ):
        raise HTTPException(status_code=422, detail="Provider temperature is invalid")
    if not isinstance(messages, list) or not 1 <= len(messages) <= 100:
        raise HTTPException(
            status_code=422, detail="Provider messages must contain 1 to 100 items"
        )
    clean_messages = []
    for item in messages:
        if not isinstance(item, dict) or item.get("role") not in {
            "system",
            "user",
            "assistant",
        }:
            raise HTTPException(
                status_code=422, detail="Provider message role or shape is invalid"
            )
        content = item.get("content")
        if not isinstance(content, str) or not content.strip() or len(content) > 100000:
            raise HTTPException(
                status_code=422, detail="Provider message content is invalid"
            )
        clean_messages.append({"role": item["role"], "content": content})
    if semantic_allowed and (
        type(input_token_count) is not int or input_token_count < 0
    ):
        raise HTTPException(
            status_code=422,
            detail="Semantic cache requires an exact input token count from the scoped model tokenizer",
        )
    try:
        approval = await _invoke(
            verify_paid_approval, provider_id, model_id, paid_approval_id
        )
    except Exception:  # noqa: BLE001
        raise HTTPException(
            status_code=503, detail="Paid-approval verification is unavailable"
        ) from None
    if approval is not True:
        raise HTTPException(
            status_code=403, detail="Paid provider use is not currently approved"
        )

    canonical_prompt = json.dumps(
        clean_messages,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    def invoke_provider():
        from buddy.models.provider_runtime import chat_completion

        result = chat_completion(
            provider_id,
            model_id,
            clean_messages,
            paid_approval_id=paid_approval_id,
            max_tokens=max_tokens,
            timeout_seconds=timeout_seconds,
            data_classification="public",
            temperature=temperature,
        )
        usage = result.get("usage") or {}
        input_tokens = usage.get("prompt_tokens")
        output_tokens = usage.get("completion_tokens")
        return {
            "success": result.get("status") == "COMPLETED",
            "response": result.get("response_text"),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cache_store_allowed": result.get("model") == model_id,
        }

    deterministic = temperature == 0.0 and not non_deterministic
    cache_namespace = f"{namespace}:{provider_id}:{model_id}:max={max_tokens}:temperature={temperature}"
    return await run_cached_inference(
        request,
        cache=cache,
        scope=scope,
        prompt=canonical_prompt,
        inference=invoke_provider,
        pricing=pricing,
        ledger=ledger,
        namespace=cache_namespace,
        data_classification="public",
        semantic_allowed=semantic_allowed,
        freshness_key=freshness_key,
        input_token_count=input_token_count,
        bypass_cache=bypass_cache or not deterministic,
        requires_live_data=requires_live_data,
        non_deterministic=non_deterministic or not deterministic,
        contains_secrets=contains_secrets,
        tool_side_effects=tool_side_effects,
    )


def create_cache_savings_router(
    ledger: CacheSavingsLedger,
    *,
    identity_resolver: Callable[
        [Request], VerifiedCacheIdentity | None
    ] = resolve_verified_identity,
) -> APIRouter:
    router = APIRouter(prefix="/api/cache", tags=["cache"])

    @router.get("/savings")
    async def get_cache_savings(request: Request):
        identity = getattr(
            request.state, "buddy_cache_identity", None
        ) or identity_resolver(request)
        if not isinstance(identity, VerifiedCacheIdentity):
            raise HTTPException(
                status_code=503,
                detail="Cache savings are unavailable without verified tenant/user/role/division identity",
            )
        user_stats = await ledger.stats(identity)
        division_stats = None
        if identity.can_view_division_metrics:
            division_stats = await ledger.division_stats(identity)
        return {"user": user_stats, "division": division_stats}

    return router
