import hashlib
import hmac
import os
import sqlite3
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from buddy_semantic_cache import CacheScope, IntelligentTokenCache


def make_scope(**changes):
    values = {
        "tenant_id": "tenant-a",
        "principal_id": "user-a",
        "role": "member",
        "division_id": "support",
        "model_id": "local-350m",
        "model_revision": "sha-1",
        "prompt_version": "prompt-v1",
        "policy_version": "policy-v1",
        "context_fingerprint": "ctx-a",
        "embedding_model_id": "tiny-embedder",
        "embedding_model_revision": "tiny-v1",
    }
    values.update(changes)
    return CacheScope(**values)


def embed(text):
    words = set(text.lower().split())
    return [
        float("reset" in words),
        float("password" in words),
        float("account" in words),
        float("other" in words),
    ]


embed.model_id = "tiny-embedder"
embed.model_revision = "tiny-v1"


class SemanticCacheTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cache = IntelligentTokenCache(
            str(Path(self.temp.name) / "cache.sqlite"), embed_fn=embed
        )

    def test_placeholder_model_revision_is_rejected(self):
        with self.assertRaises(ValueError):
            make_scope(model_revision="unknown")

    def test_constructor_and_store_reject_invalid_numeric_limits(self):
        for kwargs in (
            {"similarity_threshold": True},
            {"similarity_threshold": float("nan")},
            {"default_ttl_seconds": True},
            {"max_candidates": True},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                IntelligentTokenCache(
                    str(Path(self.temp.name) / "invalid.sqlite"), **kwargs
                )
        with self.assertRaises(ValueError):
            self.cache.store(
                make_scope(),
                "How do I reset my account password?",
                "answer",
                1,
                1,
                ttl_seconds=True,
                data_classification="public",
            )

    def test_legacy_database_entries_are_quarantined_without_division_scope(self):
        path = Path(self.temp.name) / "legacy.sqlite"
        with sqlite3.connect(path) as db:
            db.execute(
                """CREATE TABLE llm_cache(
                id INTEGER PRIMARY KEY,scope_hash TEXT NOT NULL,tenant_id TEXT NOT NULL,
                principal_id TEXT NOT NULL,exact_hash TEXT NOT NULL,prompt_payload BLOB NOT NULL,
                response_payload BLOB NOT NULL,embedding_payload BLOB,input_tokens INTEGER NOT NULL,
                output_tokens INTEGER NOT NULL,hit_count INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL,expires_at REAL NOT NULL,freshness_key TEXT NOT NULL,
                UNIQUE(scope_hash,exact_hash))"""
            )
            db.execute(
                """CREATE TABLE cache_usage(
                tenant_id TEXT NOT NULL,principal_id TEXT NOT NULL,input_saved INTEGER NOT NULL,
                output_saved INTEGER NOT NULL,hits INTEGER NOT NULL,
                PRIMARY KEY(tenant_id,principal_id))"""
            )
            db.execute(
                "INSERT INTO cache_usage VALUES(?,?,?,?,?)",
                ("tenant-a", "user-a", 10, 5, 3),
            )
            db.execute(
                """INSERT INTO llm_cache
                (scope_hash,tenant_id,principal_id,exact_hash,prompt_payload,response_payload,
                 embedding_payload,input_tokens,output_tokens,created_at,expires_at,freshness_key)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    "legacy-scope",
                    "tenant-a",
                    "user-a",
                    "legacy-exact",
                    b"prompt",
                    b"answer",
                    None,
                    10,
                    5,
                    1.0,
                    9999999999.0,
                    "static",
                ),
            )
        migrated = IntelligentTokenCache(str(path))
        with sqlite3.connect(path) as db:
            row = db.execute("SELECT division_id FROM llm_cache").fetchone()
            usage = db.execute("SELECT division_id,hits FROM cache_usage").fetchone()
        self.assertEqual(row[0], "__legacy_unscoped__")
        self.assertEqual(usage, ("__legacy_unscoped__", 3))
        self.assertEqual(migrated.stats(make_scope()).hits, 0)

    def test_existing_database_permissions_are_hardened(self):
        path = Path(self.temp.name) / "preexisting.sqlite"
        path.write_bytes(b"")
        path.chmod(0o644)
        with patch("buddy_semantic_cache.os.chmod", wraps=os.chmod) as chmod:
            IntelligentTokenCache(str(path))
        chmod.assert_called_with(path, 0o600)
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_placeholder_context_fingerprint_is_rejected(self):
        with self.assertRaises(ValueError):
            make_scope(context_fingerprint="none")

    def test_exact_normalization_preserves_case_and_semantic_whitespace(self):
        self.assertEqual(
            IntelligentTokenCache.normalize_prompt("SELECT  a  FROM t"),
            "SELECT  a  FROM t",
        )
        self.assertNotEqual(
            IntelligentTokenCache.normalize_prompt("SELECT  a  FROM t"),
            IntelligentTokenCache.normalize_prompt("SELECT a FROM t"),
        )

    def test_exact_and_tenant_principal_role_model_context_isolation(self):
        s = make_scope()
        self.assertTrue(
            self.cache.store(
                s,
                "How do I reset my account password?",
                "Recovery steps",
                12,
                8,
                data_classification="public",
            )
        )
        self.assertEqual(
            self.cache.lookup(
                s, "How do I reset my account password?", data_classification="public"
            ).layer,
            "L1_EXACT",
        )
        for changed in (
            {"tenant_id": "tenant-b"},
            {"principal_id": "user-b"},
            {"role": "admin"},
            {"model_revision": "sha-2"},
            {"context_fingerprint": "ctx-b"},
        ):
            self.assertFalse(
                self.cache.lookup(
                    make_scope(**changed),
                    "How do I reset my account password?",
                    data_classification="public",
                ).hit
            )

    def test_scope_hash_preserves_identity_field_boundaries(self):
        # Delimiter-containing identity claims must never alias another tenant/principal pair.
        first = make_scope(tenant_id="tenant-a\x1fuser-b", principal_id="user-c")
        second = make_scope(tenant_id="tenant-a", principal_id="user-b\x1fuser-c")
        self.assertTrue(
            self.cache.store(
                first,
                "How do I reset my account password?",
                "tenant A answer",
                5,
                2,
                data_classification="public",
            )
        )
        self.assertFalse(
            self.cache.lookup(
                second,
                "How do I reset my account password?",
                data_classification="public",
            ).hit
        )

    def test_token_counts_must_be_non_negative_integers(self):
        s = make_scope()
        for bad in (-1, 1.5, True):
            with self.subTest(token_count=bad), self.assertRaises(ValueError):
                self.cache.store(
                    s,
                    "How do I reset my account password?",
                    "answer",
                    bad,
                    1,
                    data_classification="public",
                )
        with self.assertRaises(ValueError):
            self.cache.lookup(
                s,
                "How do I reset my account password?",
                semantic_allowed=True,
                data_classification="public",
                query_input_tokens=1.5,
            )

    def test_exact_matching_preserves_case(self):
        s = make_scope()
        self.cache.store(
            s,
            "Use UserID not userID in this code",
            "A",
            2,
            1,
            data_classification="public",
        )
        self.assertFalse(
            self.cache.lookup(
                s, "Use userID not UserID in this code", data_classification="public"
            ).hit
        )

    def test_classification_and_division_are_isolated(self):
        s = make_scope()
        self.cache.store(
            s,
            "How do I reset my account password?",
            "public answer",
            4,
            2,
            data_classification="public",
        )
        self.assertEqual(
            self.cache.lookup(
                s, "How do I reset my account password?", data_classification="internal"
            ).layer,
            "BYPASS_UNPROTECTED_NONPUBLIC",
        )
        self.assertEqual(
            self.cache.lookup(
                s, "How do I reset my account password?", data_classification="public"
            ).response,
            "public answer",
        )
        other = make_scope(division_id="engineering")
        self.cache.store(
            other,
            "How do I reset my account password?",
            "engineering answer",
            7,
            4,
            data_classification="public",
        )
        self.cache.lookup(
            other, "How do I reset my account password?", data_classification="public"
        )
        self.assertEqual(self.cache.stats(other).total_tokens_saved, 11)
        self.assertEqual(self.cache.stats(s).total_tokens_saved, 6)

    def test_semantic_is_opt_in_and_thresholded(self):
        s = make_scope()
        self.cache.store(
            s,
            "reset account password help steps",
            "Recovery steps",
            10,
            4,
            semantic_allowed=True,
            data_classification="public",
        )
        self.assertFalse(
            self.cache.lookup(
                s, "reset account password assistance", data_classification="public"
            ).hit
        )
        result = self.cache.lookup(
            s,
            "reset account password assistance",
            semantic_allowed=True,
            data_classification="public",
            query_input_tokens=11,
        )
        self.assertEqual(result.layer, "L2_SEMANTIC")
        self.assertEqual(result.tokens_saved, 15)
        below_threshold = self.cache.lookup(
            s,
            "other unrelated question words",
            semantic_allowed=True,
            data_classification="public",
            query_input_tokens=6,
        )
        self.assertFalse(below_threshold.hit)
        self.assertEqual(below_threshold.layer, "MISS")

    def test_exact_cache_still_works_without_semantic_embedder_revision(self):
        s = make_scope(embedding_model_id="none", embedding_model_revision="none")
        self.assertTrue(
            self.cache.store(
                s,
                "How do I reset my account password?",
                "exact answer",
                4,
                2,
                semantic_allowed=True,
                data_classification="public",
            )
        )
        hit = self.cache.lookup(
            s, "How do I reset my account password?", data_classification="public"
        )
        self.assertTrue(hit.hit)
        self.assertEqual(hit.response, "exact answer")

    def test_semantic_reuse_requires_embedding_revision(self):
        s = make_scope(embedding_model_id="none", embedding_model_revision="none")
        self.assertTrue(
            self.cache.store(
                s,
                "reset account password help steps",
                "answer",
                2,
                2,
                semantic_allowed=True,
                data_classification="public",
            )
        )
        result = self.cache.lookup(
            s,
            "reset account password assistance",
            semantic_allowed=True,
            data_classification="public",
        )
        self.assertEqual(result.layer, "BYPASS_EMBEDDING_VERSION_UNKNOWN")

    def test_semantic_embedder_must_match_declared_revision(self):
        class VersionedEmbedder:
            model_id = "actual-embedder"
            model_revision = "actual-revision"

            def __call__(self, _text):
                return [1.0, 0.0]

        cache = IntelligentTokenCache(
            str(Path(self.temp.name) / "versioned.sqlite"), embed_fn=VersionedEmbedder()
        )
        scope_mismatch = make_scope(
            embedding_model_id="other-embedder",
            embedding_model_revision="other-revision",
        )
        self.assertTrue(
            cache.store(
                scope_mismatch,
                "reset account password help steps",
                "answer",
                5,
                3,
                semantic_allowed=True,
                data_classification="public",
            )
        )
        result = cache.lookup(
            scope_mismatch,
            "reset account password assistance",
            semantic_allowed=True,
            data_classification="public",
            query_input_tokens=6,
        )
        self.assertEqual(result.layer, "BYPASS_EMBEDDING_VERSION_MISMATCH")

    def test_semantic_reuse_rejects_unversioned_embedder(self):
        cache = IntelligentTokenCache(
            str(Path(self.temp.name) / "unversioned.sqlite"),
            embed_fn=lambda _text: [1.0, 0.0],
        )
        scope = make_scope()
        cache.store(
            scope,
            "reset account password help steps",
            "answer",
            5,
            3,
            semantic_allowed=True,
            data_classification="public",
        )
        result = cache.lookup(
            scope,
            "reset account password assistance",
            semantic_allowed=True,
            data_classification="public",
            query_input_tokens=6,
        )
        self.assertEqual(result.layer, "BYPASS_EMBEDDING_VERSION_MISMATCH")

    def test_code_and_arithmetic_semantic_reuse_blocked(self):
        for prompt in (
            "def reset_account(user_id): return user_id",
            "What is 2 + 2?",
            "Solve x = 12",
        ):
            with self.subTest(prompt=prompt):
                result = self.cache.lookup(
                    make_scope(),
                    prompt,
                    semantic_allowed=True,
                    data_classification="public",
                    query_input_tokens=5,
                )
                self.assertEqual(result.layer, "BYPASS_SEMANTIC_HIGH_RISK")

    def test_private_requires_authenticated_encryption_callbacks(self):
        s = make_scope()
        self.assertFalse(
            self.cache.store(
                s, "How do I reset a private account?", "private answer", 3, 2
            )
        )
        self.assertEqual(
            self.cache.lookup(s, "How do I reset a private account?").layer,
            "BYPASS_UNPROTECTED_NONPUBLIC",
        )
        key = b"test-only-authentication-key"

        def protect(value):
            nonce = b"test-nonce"
            stream = hashlib.sha256(key + nonce).digest()
            ciphertext = bytes(
                byte ^ stream[i % len(stream)] for i, byte in enumerate(value)
            )
            tag = hmac.new(key, nonce + ciphertext, hashlib.sha256).digest()
            return nonce + tag + ciphertext

        def unprotect(value):
            nonce, tag, ciphertext = value[:10], value[10:42], value[42:]
            expected = hmac.new(key, nonce + ciphertext, hashlib.sha256).digest()
            if not hmac.compare_digest(tag, expected):
                raise ValueError("cache payload authentication failed")
            stream = hashlib.sha256(key + nonce).digest()
            return bytes(
                byte ^ stream[i % len(stream)] for i, byte in enumerate(ciphertext)
            )

        protected = IntelligentTokenCache(
            self.cache.db_path,
            embed_fn=embed,
            protect_fn=protect,
            unprotect_fn=unprotect,
        )
        self.assertTrue(
            protected.store(
                s, "How do I reset a private account?", "private answer", 3, 2
            )
        )
        self.assertEqual(
            protected.lookup(s, "How do I reset a private account?").response,
            "private answer",
        )
        self.assertTrue(
            protected.store(
                s,
                "How do I reset a different private account?",
                "other private answer",
                4,
                2,
            )
        )
        with protected._connect() as db:
            rows = db.execute(
                "SELECT id,response_payload FROM llm_cache ORDER BY id"
            ).fetchall()
            original = rows[0]["response_payload"]
            db.execute(
                "UPDATE llm_cache SET response_payload=? WHERE id=?",
                (rows[1]["response_payload"], rows[0]["id"]),
            )
        with self.assertRaisesRegex(ValueError, "scope binding mismatch"):
            protected.lookup(s, "How do I reset a private account?")
        with protected._connect() as db:
            db.execute(
                "UPDATE llm_cache SET response_payload=? WHERE id=?",
                (original, rows[0]["id"]),
            )
            tampered = bytearray(original)
            tampered[-1] ^= 1
            db.execute(
                "UPDATE llm_cache SET response_payload=? WHERE id=?",
                (bytes(tampered), rows[0]["id"]),
            )
        with self.assertRaisesRegex(ValueError, "authentication failed"):
            protected.lookup(s, "How do I reset a private account?")

    def test_volatile_sensitive_and_side_effect_requests_bypass(self):
        s = make_scope()
        self.assertFalse(
            self.cache.store(
                s,
                "What is the latest account status?",
                "stale",
                2,
                2,
                data_classification="public",
            )
        )
        self.assertEqual(
            self.cache.lookup(
                s, "What is the latest account status?", data_classification="public"
            ).layer,
            "BYPASS",
        )
        self.assertFalse(
            self.cache.store(
                s,
                "How do I reset my account password?",
                "secret",
                2,
                2,
                data_classification="sensitive",
            )
        )
        self.assertFalse(
            self.cache.store(
                s,
                "How do I reset my account password?",
                "answer",
                2,
                2,
                data_classification="public",
                tool_side_effects=True,
            )
        )

    def test_invalid_prompts_raise_value_error(self):
        s = make_scope()
        for bad in (None, 42, "   "):
            with self.subTest(prompt=bad):
                with self.assertRaises(ValueError):
                    self.cache.lookup(s, bad, data_classification="public")
                with self.assertRaises(ValueError):
                    self.cache.store(
                        s, bad, "answer", 1, 1, data_classification="public"
                    )

    def test_expired_entries_are_not_reused(self):
        now = [100.0]
        cache = IntelligentTokenCache(
            str(Path(self.temp.name) / "ttl.sqlite"), clock=lambda: now[0]
        )
        s = make_scope()
        self.assertTrue(
            cache.store(
                s,
                "How do I reset my account password?",
                "answer",
                3,
                2,
                ttl_seconds=5,
                data_classification="public",
            )
        )
        now[0] = 106.0
        self.assertFalse(
            cache.lookup(
                s, "How do I reset my account password?", data_classification="public"
            ).hit
        )
        self.assertEqual(cache.purge_expired(), 1)

    def test_freshness_key_invalidates(self):
        s = make_scope()
        self.cache.store(
            s,
            "How do I reset my account password?",
            "old",
            4,
            4,
            data_classification="public",
            freshness_key="docs-v1",
        )
        self.assertFalse(
            self.cache.lookup(
                s,
                "How do I reset my account password?",
                data_classification="public",
                freshness_key="docs-v2",
            ).hit
        )

    def test_usage_stats_are_scoped_and_count_hits(self):
        s = make_scope()
        self.cache.store(
            s,
            "How do I reset my account password?",
            "answer",
            11,
            7,
            data_classification="public",
        )
        self.cache.lookup(
            s, "How do I reset my account password?", data_classification="public"
        )
        self.assertEqual(self.cache.stats(s).total_tokens_saved, 18)
        self.assertEqual(
            self.cache.stats(make_scope(tenant_id="tenant-b")).total_tokens_saved, 0
        )


if __name__ == "__main__":
    unittest.main()
