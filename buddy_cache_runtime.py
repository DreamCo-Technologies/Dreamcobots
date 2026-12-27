"""Verified-identity inference wrapper and per-user/division savings ledger."""
from __future__ import annotations

import inspect
import math
import os
import sqlite3
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Optional

from fastapi import APIRouter, Depends, HTTPException

from buddy_semantic_cache import CacheScope, CacheResult, IntelligentTokenCache


@dataclass(frozen=True)
class CacheActor:
    """Must be created by the application's authenticated membership resolver."""
    tenant_id: str
    principal_id: str
    role: str
    division_id: str

    def __post_init__(self):
        if any(not isinstance(value, str) or not value.strip()
               for value in (self.tenant_id, self.principal_id, self.role, self.division_id)):
            raise ValueError("verified actor identity fields must be non-empty")


@dataclass(frozen=True)
class ModelTokenPrice:
    """Server-controlled USD price per million tokens for a specific model revision."""
    input_usd_per_million: float
    output_usd_per_million: float
    price_schedule_id: str

    def __post_init__(self):
        prices=(self.input_usd_per_million,self.output_usd_per_million)
        if (any(isinstance(value,bool) or not isinstance(value,(int,float))
                or not math.isfinite(value) or value < 0 for value in prices)
                or not isinstance(self.price_schedule_id,str) or not self.price_schedule_id.strip()):
            raise ValueError("invalid model token price")


@dataclass(frozen=True)
class InferenceOutput:
    text: str
    input_tokens: int
    output_tokens: int

    def __post_init__(self):
        if not isinstance(self.text, str):
            raise ValueError("inference output text is required")
        if (type(self.input_tokens) is not int or type(self.output_tokens) is not int
                or self.input_tokens < 0 or self.output_tokens < 0):
            raise ValueError("inference token counts must be non-negative integers")


class CacheSavingsLedger:
    """Append-only, prompt-free local ledger; one record per cache-served request."""

    def __init__(self, path: str, *, clock=time.time):
        self.path = str(path)
        self.clock = clock
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS cache_savings_events (
                request_id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                principal_id TEXT NOT NULL,
                division_id TEXT NOT NULL,
                model_id TEXT NOT NULL,
                cache_layer TEXT NOT NULL,
                input_tokens_saved INTEGER NOT NULL CHECK(input_tokens_saved >= 0),
                output_tokens_saved INTEGER NOT NULL CHECK(output_tokens_saved >= 0),
                estimated_usd_saved REAL NOT NULL CHECK(estimated_usd_saved >= 0),
                price_schedule_id TEXT NOT NULL,
                created_at REAL NOT NULL
            )""")
            db.execute("""CREATE INDEX IF NOT EXISTS idx_cache_savings_owner
                ON cache_savings_events(tenant_id, principal_id, division_id, created_at)""")
        try:
            os.chmod(self.path,0o600)
        except OSError:
            pass

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=15000")
        return db

    def record(self, *, actor: CacheActor, model_id: str, cache_layer: str,
               input_tokens_saved: int, output_tokens_saved: int,
               estimated_usd_saved: float, price_schedule_id: str,
               request_id: Optional[str] = None) -> str:
        if (not isinstance(actor,CacheActor) or type(input_tokens_saved) is not int
                or type(output_tokens_saved) is not int or input_tokens_saved < 0
                or output_tokens_saved < 0 or isinstance(estimated_usd_saved,bool)
                or not isinstance(estimated_usd_saved,(int,float))
                or not math.isfinite(estimated_usd_saved) or estimated_usd_saved < 0
                or not isinstance(model_id,str) or not model_id.strip()
                or not isinstance(cache_layer,str) or not cache_layer.strip()
                or not isinstance(price_schedule_id,str) or not price_schedule_id.strip()):
            raise ValueError("invalid cache savings accounting")
        event_id = request_id or str(uuid.uuid4())
        with self._connect() as db:
            db.execute("""INSERT INTO cache_savings_events VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (event_id, actor.tenant_id, actor.principal_id, actor.division_id,
                 model_id, cache_layer, input_tokens_saved, output_tokens_saved,
                 float(estimated_usd_saved), price_schedule_id, self.clock()))
        return event_id

    def summary(self, actor: CacheActor) -> dict:
        with self._connect() as db:
            row = db.execute("""SELECT COUNT(*) AS cache_hits,
                COALESCE(SUM(input_tokens_saved),0) AS input_tokens_saved,
                COALESCE(SUM(output_tokens_saved),0) AS output_tokens_saved,
                COALESCE(SUM(estimated_usd_saved),0) AS estimated_usd_saved
                FROM cache_savings_events
                WHERE tenant_id=? AND principal_id=? AND division_id=?""",
                (actor.tenant_id, actor.principal_id, actor.division_id)).fetchone()
        return {
            "cache_hits": row["cache_hits"],
            "input_tokens_saved": row["input_tokens_saved"],
            "output_tokens_saved": row["output_tokens_saved"],
            "total_tokens_saved": row["input_tokens_saved"] + row["output_tokens_saved"],
            "estimated_usd_saved": round(row["estimated_usd_saved"], 8),
            "currency": "USD",
            "accounting": "estimated_from_server_configured_token_price_schedule",
        }


class BuddyCachedInference:
    """Cache-aside wrapper for a real model call; identity and prices are server supplied."""

    def __init__(self, cache, ledger: CacheSavingsLedger,
                 prices: Mapping[tuple[str,str], ModelTokenPrice], *,
                 embedding_model_id: str = "none",
                 embedding_model_revision: str = "none",
                 tokenizer_fn: Optional[Callable[[str], int]] = None):
        self.cache = cache
        self.ledger = ledger
        self.prices = dict(prices)
        if any(not isinstance(key,tuple) or len(key)!=2
               or any(not isinstance(part,str) or not part.strip() for part in key)
               or not isinstance(value,ModelTokenPrice)
               for key,value in self.prices.items()):
            raise ValueError("prices must be keyed by (model_id, immutable_model_revision)")
        self.embedding_model_id = embedding_model_id
        self.embedding_model_revision = embedding_model_revision
        self.tokenizer_fn = tokenizer_fn

    async def run(self, *, actor: CacheActor, prompt: str, model_id: str,
                  model_revision: str, prompt_version: str, policy_version: str,
                  context_fingerprint: str, infer: Callable[[str], object],
                  semantic_allowed: bool = False,
                  data_classification: str = "private",
                  freshness_key: str = "static",
                  requires_live_data: bool = False,
                  non_deterministic: bool = False,
                  contains_secrets: bool = False,
                  tool_side_effects: bool = False,
                  bypass_cache: bool = False) -> dict:
        if not isinstance(actor, CacheActor):
            raise ValueError("inference requires a server-verified CacheActor")
        price_key=(model_id,model_revision)
        if price_key not in self.prices:
            raise ValueError("no server-side token price schedule is configured for this model revision")
        scope = CacheScope(
            tenant_id=actor.tenant_id, principal_id=actor.principal_id,
            role=actor.role, division_id=actor.division_id, model_id=model_id,
            model_revision=model_revision, prompt_version=prompt_version,
            policy_version=policy_version, context_fingerprint=context_fingerprint,
            embedding_model_id=self.embedding_model_id,
            embedding_model_revision=self.embedding_model_revision,
        )
        lookup_result = self.cache.lookup(
            scope, prompt, semantic_allowed=semantic_allowed,
            data_classification=data_classification, freshness_key=freshness_key,
            requires_live_data=requires_live_data, non_deterministic=non_deterministic,
            contains_secrets=contains_secrets, tool_side_effects=tool_side_effects,
            bypass_cache=bypass_cache,
            query_input_tokens=(self._count_tokens(prompt) if semantic_allowed and self.tokenizer_fn else None),
        )
        lookup: CacheResult = await lookup_result if inspect.isawaitable(lookup_result) else lookup_result
        if lookup.hit:
            input_saved = lookup.input_tokens_saved
            output_saved = lookup.output_tokens_saved
            price = self.prices[price_key]
            dollars = (input_saved * price.input_usd_per_million
                       + output_saved * price.output_usd_per_million) / 1_000_000
            event_id = self.ledger.record(
                actor=actor, model_id=model_id, cache_layer=lookup.layer,
                input_tokens_saved=input_saved, output_tokens_saved=output_saved,
                estimated_usd_saved=dollars, price_schedule_id=price.price_schedule_id,
            )
            return {
                "text": lookup.response, "cached": True, "cache_layer": lookup.layer,
                "tokens_saved": input_saved + output_saved,
                "estimated_usd_saved": round(dollars, 8), "usage_event_id": event_id,
            }

        output = infer(prompt)
        if inspect.isawaitable(output):
            output = await output
        if not isinstance(output, InferenceOutput):
            raise TypeError("infer callback must return InferenceOutput with measured token counts")
        store_result = self.cache.store(
            scope, prompt, output.text, output.input_tokens, output.output_tokens,
            semantic_allowed=semantic_allowed, data_classification=data_classification,
            freshness_key=freshness_key, requires_live_data=requires_live_data,
            non_deterministic=non_deterministic, contains_secrets=contains_secrets,
            tool_side_effects=tool_side_effects, bypass_cache=bypass_cache,
        )
        if inspect.isawaitable(store_result):
            await store_result
        return {
            "text": output.text, "cached": False, "cache_layer": "MISS",
            "input_tokens": output.input_tokens, "output_tokens": output.output_tokens,
            "estimated_usd_saved": 0.0,
        }

    def _count_tokens(self, prompt: str) -> int:
        count = self.tokenizer_fn(prompt)
        if type(count) is not int or count < 0:
            raise ValueError("tokenizer must return a non-negative integer")
        return count

    def usage(self, actor: CacheActor) -> dict:
        if not isinstance(actor, CacheActor):
            raise ValueError("usage requires a server-verified CacheActor")
        return self.ledger.summary(actor)


def create_cache_usage_router(service: BuddyCachedInference,
                              authenticated_actor_dependency: Callable) -> APIRouter:
    """Create a usage route whose dependency MUST resolve a server-verified actor.

    Do not pass a client-provided tenant, principal, role, or division as authority.
    """
    if not callable(authenticated_actor_dependency):
        raise ValueError("authenticated actor dependency is required")
    router = APIRouter(prefix="/api/v1/buddy/cache", tags=["Buddy Cache"])

    @router.get("/usage")
    def cache_usage(actor: CacheActor = Depends(authenticated_actor_dependency)):
        if not isinstance(actor, CacheActor):
            raise HTTPException(status_code=403, detail="Verified cache actor context required")
        return service.usage(actor)

    return router
