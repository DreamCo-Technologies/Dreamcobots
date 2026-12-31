"""Tenant-isolated SQLite exact and semantic response cache for Buddy."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
import struct
import time
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class CacheScope:
    tenant_id: str
    principal_id: str
    role: str
    division_id: str
    model_id: str
    model_revision: str
    prompt_version: str
    policy_version: str
    context_fingerprint: str
    embedding_model_id: str = "none"
    embedding_model_revision: str = "none"

    def __post_init__(self):
        if any(not isinstance(v, str) or not v.strip() for v in self.__dict__.values()):
            raise ValueError("all cache scope fields must be non-empty strings")
        required_scope = (
            self.tenant_id,
            self.principal_id,
            self.role,
            self.division_id,
            self.model_id,
            self.model_revision,
            self.prompt_version,
            self.policy_version,
            self.context_fingerprint,
        )
        if any(
            value.strip().lower() in {"none", "unknown", "null"}
            for value in required_scope
        ):
            raise ValueError(
                "tenant, principal, role, division, model/policy versions and context must be real values"
            )


@dataclass(frozen=True)
class CacheResult:
    hit: bool
    layer: str
    response: str | None
    tokens_saved: int
    similarity: float = 1.0
    input_tokens_saved: int = 0
    output_tokens_saved: int = 0


@dataclass(frozen=True)
class CacheStats:
    entries: int
    hits: int
    input_tokens_saved: int
    output_tokens_saved: int

    @property
    def total_tokens_saved(self):
        return self.input_tokens_saved + self.output_tokens_saved


EmbedFn = Callable[[str], Sequence[float]]
ProtectFn = Callable[[bytes], bytes]


class IntelligentTokenCache:
    """Private entries require caller-supplied authenticated encryption callbacks."""

    VOLATILE = re.compile(
        r"\b(today|tonight|now|currently|current|latest|live|price|weather|stock|exchange rate|status|commit|sha|log|recent|this week)\b",
        re.IGNORECASE,
    )
    CODE_MATH = re.compile(
        r"\b(def|class|function|const|let|var|SELECT|INSERT|UPDATE|DELETE)\b|(?:\d+(?:\.\d+)?\s*[-+*/^]\s*\d+(?:\.\d+)?)|(?:\b[A-Za-z_]\w*\s*=\s*(?:[-+]?\d|[A-Za-z_(]))|[=<>]{2,}|\\(?:frac|sum|int|sqrt|cdot|times)\b",
        re.IGNORECASE,
    )

    def __init__(
        self,
        db_path="buddy_token_cache.sqlite3",
        embed_fn=None,
        similarity_threshold=0.94,
        default_ttl_seconds=604800,
        max_candidates=500,
        protect_fn=None,
        unprotect_fn=None,
        clock=time.time,
    ):
        if (
            isinstance(similarity_threshold, bool)
            or not isinstance(similarity_threshold, (int, float))
            or not math.isfinite(similarity_threshold)
            or not 0 <= similarity_threshold <= 1
        ):
            raise ValueError("invalid similarity threshold")
        if (
            isinstance(default_ttl_seconds, bool)
            or not isinstance(default_ttl_seconds, int)
            or default_ttl_seconds <= 0
            or isinstance(max_candidates, bool)
            or not isinstance(max_candidates, int)
            or max_candidates < 1
        ):
            raise ValueError("invalid TTL or candidate limit")
        if (protect_fn is None) != (unprotect_fn is None):
            raise ValueError("encryption callbacks must be paired")
        self.db_path, self.embed_fn = str(db_path), embed_fn
        self.threshold, self.ttl, self.max_candidates = (
            similarity_threshold,
            default_ttl_seconds,
            max_candidates,
        )
        self.protect_fn, self.unprotect_fn, self.clock = protect_fn, unprotect_fn, clock
        self._init_db()

    def _connect(self):
        db = sqlite3.connect(self.db_path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA busy_timeout=15000")
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def _init_db(self):
        path = Path(self.db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass  # The file may not exist yet; it is restricted again after creation.
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=FULL")
            db.execute(
                """CREATE TABLE IF NOT EXISTS llm_cache(
              id INTEGER PRIMARY KEY,scope_hash TEXT NOT NULL,tenant_id TEXT NOT NULL,
              principal_id TEXT NOT NULL,division_id TEXT NOT NULL,exact_hash TEXT NOT NULL,prompt_payload BLOB NOT NULL,
              response_payload BLOB NOT NULL,embedding_payload BLOB,
              input_tokens INTEGER NOT NULL CHECK(input_tokens>=0),
              output_tokens INTEGER NOT NULL CHECK(output_tokens>=0),
              hit_count INTEGER NOT NULL DEFAULT 0,created_at REAL NOT NULL,
              expires_at REAL NOT NULL,freshness_key TEXT NOT NULL,UNIQUE(scope_hash,exact_hash))"""
            )
            cache_columns = {
                row[1] for row in db.execute("PRAGMA table_info(llm_cache)")
            }
            if "division_id" not in cache_columns:
                # Legacy entries are quarantined; no current tenant/division can match this sentinel.
                db.execute(
                    "ALTER TABLE llm_cache ADD COLUMN division_id TEXT NOT NULL DEFAULT '__legacy_unscoped__'"
                )
            if "freshness_key" not in cache_columns:
                db.execute(
                    "ALTER TABLE llm_cache ADD COLUMN freshness_key TEXT NOT NULL DEFAULT 'legacy'"
                )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_cache_scope ON llm_cache(scope_hash,expires_at)"
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_cache_owner_division ON llm_cache(tenant_id,principal_id,division_id)"
            )
            db.execute(
                """CREATE TABLE IF NOT EXISTS cache_usage(
              tenant_id TEXT NOT NULL,principal_id TEXT NOT NULL,division_id TEXT NOT NULL,input_saved INTEGER NOT NULL DEFAULT 0,
              output_saved INTEGER NOT NULL DEFAULT 0,hits INTEGER NOT NULL DEFAULT 0,
              PRIMARY KEY(tenant_id,principal_id,division_id))"""
            )
            usage_info = list(db.execute("PRAGMA table_info(cache_usage)"))
            usage_columns = {row[1] for row in usage_info}
            usage_pk = tuple(
                row[1]
                for row in sorted(usage_info, key=lambda row: row[5] or 999)
                if row[5]
            )
            if "division_id" not in usage_columns or usage_pk != (
                "tenant_id",
                "principal_id",
                "division_id",
            ):
                db.execute("ALTER TABLE cache_usage RENAME TO cache_usage_legacy_v1")
                db.execute(
                    """CREATE TABLE cache_usage(
                  tenant_id TEXT NOT NULL,principal_id TEXT NOT NULL,division_id TEXT NOT NULL,
                  input_saved INTEGER NOT NULL DEFAULT 0,output_saved INTEGER NOT NULL DEFAULT 0,
                  hits INTEGER NOT NULL DEFAULT 0,
                  PRIMARY KEY(tenant_id,principal_id,division_id))"""
                )
                legacy_columns = {
                    row[1]
                    for row in db.execute("PRAGMA table_info(cache_usage_legacy_v1)")
                }
                required = {
                    "tenant_id",
                    "principal_id",
                    "input_saved",
                    "output_saved",
                    "hits",
                }
                if not required.issubset(legacy_columns):
                    raise RuntimeError(
                        "unsupported legacy cache_usage schema; preserve the database and migrate it manually"
                    )
                division_expr = (
                    "division_id"
                    if "division_id" in legacy_columns
                    else "'__legacy_unscoped__'"
                )
                db.execute(
                    f"""INSERT INTO cache_usage
                  (tenant_id,principal_id,division_id,input_saved,output_saved,hits)
                  SELECT tenant_id,principal_id,{division_expr},input_saved,output_saved,hits
                  FROM cache_usage_legacy_v1"""
                )
                db.execute("DROP TABLE cache_usage_legacy_v1")
        # Harden both newly created and pre-existing database files.
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass  # Some filesystems have no owner-only mode; the cache still works.

    @staticmethod
    def normalize_prompt(prompt):
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must be non-empty")
        return unicodedata.normalize("NFC", prompt)

    @staticmethod
    def _scope_hash(scope, namespace, data_classification):
        fields = (
            scope.tenant_id,
            scope.principal_id,
            scope.role,
            scope.division_id,
            scope.model_id,
            scope.model_revision,
            scope.prompt_version,
            scope.policy_version,
            scope.context_fingerprint,
            scope.embedding_model_id,
            scope.embedding_model_revision,
            namespace,
            data_classification,
        )
        # JSON array encoding preserves field boundaries even if an identity contains separators.
        payload = json.dumps(fields, ensure_ascii=False, separators=(",", ":")).encode(
            "utf-8"
        )
        return hashlib.sha256(payload).hexdigest()

    @staticmethod
    def _exact_hash(scope_hash, prompt):
        return hashlib.sha256((scope_hash + "\x1f" + prompt).encode()).hexdigest()

    @staticmethod
    def _entry_binding(scope_hash, exact_hash):
        return (
            b"BUDDY-CACHE-ENTRY-V1:"
            + scope_hash.encode("ascii")
            + b":"
            + exact_hash.encode("ascii")
            + b":"
        )

    def _unprotect_bound(self, payload, binding):
        decoded = self._unprotect(payload)
        if not decoded.startswith(binding):
            raise ValueError("cache payload scope binding mismatch")
        return decoded[len(binding) :]

    def _cacheable(
        self,
        prompt,
        bypass_cache,
        requires_live_data,
        non_deterministic,
        contains_secrets,
        tool_side_effects,
    ):
        return not (
            bypass_cache
            or requires_live_data
            or non_deterministic
            or contains_secrets
            or tool_side_effects
            or len(prompt.strip()) < 12
            or self.VOLATILE.search(prompt)
        )

    @staticmethod
    def _vector(embed_fn, prompt):
        values = tuple(float(x) for x in embed_fn(prompt))
        if not values or any(not math.isfinite(x) for x in values):
            raise ValueError("invalid embedding")
        norm = math.sqrt(sum(x * x for x in values))
        if norm == 0:
            raise ValueError("zero embedding")
        return tuple(x / norm for x in values)

    def _embedder_matches_scope(self, scope):
        if self.embed_fn is None:
            return False
        actual_id = getattr(self.embed_fn, "model_id", None)
        actual_revision = getattr(self.embed_fn, "model_revision", None)
        # Semantic reuse is permitted only for a versioned, identifiable embedder.
        return (
            isinstance(actual_id, str)
            and bool(actual_id)
            and isinstance(actual_revision, str)
            and bool(actual_revision)
            and actual_id == scope.embedding_model_id
            and actual_revision == scope.embedding_model_revision
        )

    def _protect(self, value, private):
        if private and self.protect_fn is None:
            return None
        return self.protect_fn(value) if self.protect_fn else value

    def _unprotect(self, value):
        return self.unprotect_fn(value) if self.unprotect_fn else value

    def lookup(
        self,
        scope,
        prompt,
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
    ):
        if data_classification not in {"public", "internal", "private", "sensitive"}:
            raise ValueError("invalid classification")
        if data_classification == "sensitive":
            return CacheResult(False, "BYPASS_SENSITIVE", None, 0)
        normalized = self.normalize_prompt(prompt)
        if not self._cacheable(
            normalized,
            bypass_cache,
            requires_live_data,
            non_deterministic,
            contains_secrets,
            tool_side_effects,
        ):
            return CacheResult(False, "BYPASS", None, 0)
        if data_classification != "public" and self.protect_fn is None:
            return CacheResult(False, "BYPASS_UNPROTECTED_NONPUBLIC", None, 0)
        sh = self._scope_hash(scope, namespace, data_classification)
        eh = self._exact_hash(sh, normalized)
        now = self.clock()
        with self._connect() as db:
            row = db.execute(
                """SELECT id,response_payload,input_tokens,output_tokens FROM llm_cache
              WHERE scope_hash=? AND exact_hash=? AND freshness_key=? AND expires_at>?""",
                (sh, eh, freshness_key, now),
            ).fetchone()
            if row:
                binding = self._entry_binding(sh, eh)
                answer = self._unprotect_bound(
                    row["response_payload"], binding
                ).decode()
                self._record_hit(db, scope, row)
                return CacheResult(
                    True,
                    "L1_EXACT",
                    answer,
                    row["input_tokens"] + row["output_tokens"],
                    1.0,
                    row["input_tokens"],
                    row["output_tokens"],
                )
            if not semantic_allowed or self.embed_fn is None:
                return CacheResult(False, "MISS", None, 0)
            if self.CODE_MATH.search(prompt):
                return CacheResult(False, "BYPASS_SEMANTIC_HIGH_RISK", None, 0)
            if (
                scope.embedding_model_id == "none"
                or scope.embedding_model_revision == "none"
            ):
                return CacheResult(False, "BYPASS_EMBEDDING_VERSION_UNKNOWN", None, 0)
            if not self._embedder_matches_scope(scope):
                return CacheResult(False, "BYPASS_EMBEDDING_VERSION_MISMATCH", None, 0)
            if query_input_tokens is None:
                return CacheResult(
                    False, "BYPASS_SEMANTIC_TOKEN_COUNT_UNKNOWN", None, 0
                )
            if type(query_input_tokens) is not int or query_input_tokens < 0:
                raise ValueError("query_input_tokens must be a non-negative integer")
            query = self._vector(self.embed_fn, normalized)
            rows = db.execute(
                """SELECT id,exact_hash,response_payload,embedding_payload,input_tokens,output_tokens
              FROM llm_cache WHERE scope_hash=? AND freshness_key=? AND expires_at>?
              AND embedding_payload IS NOT NULL ORDER BY hit_count DESC LIMIT ?""",
                (sh, freshness_key, now, self.max_candidates),
            ).fetchall()
            best = None
            for item in rows:
                binding = self._entry_binding(sh, item["exact_hash"])
                try:
                    raw = self._unprotect_bound(item["embedding_payload"], binding)
                except ValueError:
                    continue
                if len(raw) % 4:
                    continue
                vec = struct.unpack("<" + "f" * (len(raw) // 4), raw)
                if len(vec) != len(query):
                    continue
                score = sum(a * b for a, b in zip(query, vec))
                if best is None or score > best[0]:
                    best = (score, item)
            if best and best[0] >= self.threshold:
                score, item = best
                binding = self._entry_binding(sh, item["exact_hash"])
                answer = self._unprotect_bound(
                    item["response_payload"], binding
                ).decode()
                self._record_hit(db, scope, item, query_input_tokens)
                return CacheResult(
                    True,
                    "L2_SEMANTIC",
                    answer,
                    query_input_tokens + item["output_tokens"],
                    round(score, 4),
                    query_input_tokens,
                    item["output_tokens"],
                )
        return CacheResult(False, "MISS", None, 0)

    def _record_hit(self, db, scope, row, input_tokens_override=None):
        db.execute(
            "UPDATE llm_cache SET hit_count=hit_count+1 WHERE id=?", (row["id"],)
        )
        db.execute(
            """INSERT INTO cache_usage VALUES(?,?,?,?,?,1) ON CONFLICT(tenant_id,principal_id,division_id)
          DO UPDATE SET input_saved=input_saved+excluded.input_saved,
          output_saved=output_saved+excluded.output_saved,hits=hits+1""",
            (
                scope.tenant_id,
                scope.principal_id,
                scope.division_id,
                (
                    row["input_tokens"]
                    if input_tokens_override is None
                    else input_tokens_override
                ),
                row["output_tokens"],
            ),
        )

    def store(
        self,
        scope,
        prompt,
        response,
        input_tokens,
        output_tokens,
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
    ):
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
        if data_classification == "sensitive" or (
            data_classification != "public" and self.protect_fn is None
        ):
            return False
        normalized = self.normalize_prompt(prompt)
        if not self._cacheable(
            normalized,
            bypass_cache,
            requires_live_data,
            non_deterministic,
            contains_secrets,
            tool_side_effects,
        ):
            return False
        ttl = self.ttl if ttl_seconds is None else ttl_seconds
        if isinstance(ttl, bool) or not isinstance(ttl, int) or ttl <= 0:
            raise ValueError("ttl_seconds must be a positive integer")
        sh = self._scope_hash(scope, namespace, data_classification)
        eh = self._exact_hash(sh, normalized)
        binding = self._entry_binding(sh, eh)
        protected = data_classification != "public"
        pp = self._protect(binding + normalized.encode(), protected)
        rp = self._protect(binding + response.encode(), protected)
        if pp is None or rp is None:
            return False
        ep = None
        if (
            semantic_allowed
            and self.embed_fn
            and scope.embedding_model_id != "none"
            and scope.embedding_model_revision != "none"
            and self._embedder_matches_scope(scope)
            and not self.CODE_MATH.search(prompt)
        ):
            vec = self._vector(self.embed_fn, normalized)
            ep = self._protect(
                binding + struct.pack("<" + "f" * len(vec), *vec), protected
            )
            if ep is None:
                return False
        now = self.clock()
        with self._connect() as db:
            db.execute(
                """INSERT INTO llm_cache(scope_hash,tenant_id,principal_id,division_id,exact_hash,prompt_payload,
              response_payload,embedding_payload,input_tokens,output_tokens,created_at,expires_at,freshness_key)
              VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(scope_hash,exact_hash) DO UPDATE SET
              prompt_payload=excluded.prompt_payload,response_payload=excluded.response_payload,
              embedding_payload=excluded.embedding_payload,input_tokens=excluded.input_tokens,
              output_tokens=excluded.output_tokens,created_at=excluded.created_at,
              expires_at=excluded.expires_at,freshness_key=excluded.freshness_key,hit_count=0""",
                (
                    sh,
                    scope.tenant_id,
                    scope.principal_id,
                    scope.division_id,
                    eh,
                    pp,
                    rp,
                    ep,
                    input_tokens,
                    output_tokens,
                    now,
                    now + ttl,
                    freshness_key,
                ),
            )
        return True

    def stats(self, scope):
        with self._connect() as db:
            entries = db.execute(
                "SELECT COUNT(*) FROM llm_cache WHERE tenant_id=? AND principal_id=? AND division_id=? AND expires_at>?",
                (scope.tenant_id, scope.principal_id, scope.division_id, self.clock()),
            ).fetchone()[0]
            row = db.execute(
                "SELECT hits,input_saved,output_saved FROM cache_usage WHERE tenant_id=? AND principal_id=? AND division_id=?",
                (scope.tenant_id, scope.principal_id, scope.division_id),
            ).fetchone()
        return CacheStats(
            entries,
            row["hits"] if row else 0,
            row["input_saved"] if row else 0,
            row["output_saved"] if row else 0,
        )

    def purge_expired(self):
        with self._connect() as db:
            return db.execute(
                "DELETE FROM llm_cache WHERE expires_at<=?", (self.clock(),)
            ).rowcount
