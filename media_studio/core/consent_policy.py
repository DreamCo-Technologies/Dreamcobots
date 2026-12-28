"""Fail-closed, tenant-scoped consent policy and encrypted identity-asset store.

The caller MUST pass authenticated subject IDs from the server's authentication
layer. Client-supplied user IDs are not authentication. Collaborator enrollment
also requires independently verified identity/liveness attestations; this
module deliberately has no permissive default verifier.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterable

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from media_studio.rights.signing import LocalHmacSigner, SignerProtocol, canonical_payload_digest

PURPOSES = frozenset({"movies", "commercials", "music", "social", "persona",
                      "creator_video", "creator_music", "theatrical_film", "commercial_broadcast"})
OPERATIONS = frozenset({"enroll", "generate", "train", "share", "export",
                        "publish", "transform", "broadcast", "monetize", "sublicense", "renew"})
MODALITIES = frozenset({"voice", "likeness", "character", "combined"})


class ConsentPolicyError(PermissionError):
    """Raised whenever identity authorization cannot be proven."""


class ConsentIntegrityError(RuntimeError):
    """Raised when an encrypted asset or audit record fails integrity checks."""


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


class ConsentPolicyStore:
    """SQLite consent ledger, HMAC invite tokens, AES-GCM asset encryption.

    consent_verifier(subject_id, attestation, context) and
    liveness_verifier(subject_id, attestation, context) must be supplied by
    trusted server integrations. If either is absent, collaborator acceptance
    fails closed. These callbacks must validate authenticated, identity-bound
    proofs; a boolean posted by a browser is not a valid attestation.
    """

    def __init__(
        self,
        db_path: str | os.PathLike[str],
        master_key: bytes,
        *,
        consent_verifier: Callable[[str, str, dict], bool] | None = None,
        liveness_verifier: Callable[[str, str, dict], bool] | None = None,
        clock: Callable[[], float] = time.time,
        signer: SignerProtocol | None = None,
    ) -> None:
        if not isinstance(master_key, bytes) or len(master_key) != 32:
            raise ValueError("master_key must be exactly 32 random bytes; no fallback key is permitted")
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        # Fail closed if the identity vault cannot enforce private directory permissions.
        os.chmod(self.db_path.parent, 0o700)
        self._enc_key = hmac.new(master_key, b"dreamco-media-identity-encryption-v1", hashlib.sha256).digest()
        self._invite_key = hmac.new(master_key, b"dreamco-media-invite-signing-v1", hashlib.sha256).digest()
        self._audit_key = hmac.new(master_key, b"dreamco-media-audit-signing-v1", hashlib.sha256).digest()
        if signer is None:
            if os.environ.get("BUDDY_SIGNING_MODE", "kms").strip().lower() != "local_test":
                raise RuntimeError("FAIL-CLOSED: production ConsentPolicyStore requires an injected KMS/HSM signer.")
            signer = LocalHmacSigner(master_key)
        self.signer = signer
        self._consent_verifier = consent_verifier
        self._liveness_verifier = liveness_verifier
        self._clock = clock
        self._init_db()
        # Fail closed if the database file cannot be restricted to its owner.
        os.chmod(self.db_path, 0o600)

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.db_path, timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=15000")
        try:
            yield db
        finally:
            db.close()

    def _tenant_encryption_key(self, tenant_id: str) -> bytes:
        return hmac.new(self._enc_key, tenant_id.encode("utf-8"), hashlib.sha256).digest()

    def _init_db(self) -> None:
        with self._connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS media_invites (
              invite_id TEXT PRIMARY KEY,
              nonce_sha256 TEXT NOT NULL,
              tenant_id TEXT NOT NULL,
              inviter_id TEXT NOT NULL,
              requested_purposes TEXT NOT NULL,
              requested_operations TEXT NOT NULL,
              commercial_requested INTEGER NOT NULL,
              expires_at REAL NOT NULL,
              consumed_at REAL,
              consumed_by TEXT,
              requested_channels TEXT NOT NULL DEFAULT '[]',
              requested_territories TEXT NOT NULL DEFAULT '[]',
              allowed_transformations TEXT NOT NULL DEFAULT '[]',
              attribution_required INTEGER NOT NULL DEFAULT 1,
              allow_sublicensing INTEGER NOT NULL DEFAULT 0,
              synthetic_disclosure_required INTEGER NOT NULL DEFAULT 1,
              asset_id TEXT NOT NULL DEFAULT '',
              intended_subject_id TEXT NOT NULL DEFAULT '',
              requested_modality TEXT NOT NULL DEFAULT '',
              tier TEXT NOT NULL DEFAULT 'peer_shared',
              royalty_bps INTEGER NOT NULL DEFAULT 0,
              price_cents INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS media_consents (
              consent_id TEXT PRIMARY KEY,
              tenant_id TEXT NOT NULL,
              asset_id TEXT NOT NULL,
              modality TEXT NOT NULL,
              owner_id TEXT NOT NULL,
              permitted_user_ids TEXT NOT NULL,
              allowed_purposes TEXT NOT NULL,
              allowed_operations TEXT NOT NULL,
              commercial_permitted INTEGER NOT NULL,
              created_at REAL NOT NULL,
              expires_at REAL,
              revoked_at REAL,
              deleted_at REAL,
              attestation_sha256 TEXT NOT NULL,
              record_hmac TEXT NOT NULL,
              record_key_id TEXT NOT NULL DEFAULT 'legacy-hmac',
              record_key_version TEXT NOT NULL DEFAULT 'legacy',
              record_signature_algorithm TEXT NOT NULL DEFAULT 'HMAC-SHA256',
              record_signing_context TEXT NOT NULL DEFAULT 'legacy',
              allowed_channels TEXT NOT NULL DEFAULT '[]',
              allowed_territories TEXT NOT NULL DEFAULT '[]',
              allowed_transformations TEXT NOT NULL DEFAULT '[]',
              attribution_required INTEGER NOT NULL DEFAULT 1,
              allow_sublicensing INTEGER NOT NULL DEFAULT 0,
              synthetic_disclosure_required INTEGER NOT NULL DEFAULT 1,
              asset_sha256 TEXT NOT NULL DEFAULT '',
              asset_name TEXT NOT NULL DEFAULT '',
              tier TEXT NOT NULL DEFAULT 'peer_shared',
              royalty_bps INTEGER NOT NULL DEFAULT 0,
              price_cents INTEGER NOT NULL DEFAULT 0,
              UNIQUE(tenant_id, asset_id)
            );
            CREATE TABLE IF NOT EXISTS media_identity_assets (
              tenant_id TEXT NOT NULL,
              asset_id TEXT NOT NULL,
              asset_name TEXT NOT NULL,
              nonce BLOB NOT NULL,
              ciphertext BLOB NOT NULL,
              plaintext_sha256 TEXT NOT NULL,
              created_at REAL NOT NULL,
              PRIMARY KEY(tenant_id, asset_id, asset_name),
              FOREIGN KEY(tenant_id, asset_id) REFERENCES media_consents(tenant_id, asset_id)
            );
            CREATE TABLE IF NOT EXISTS media_audit (
              sequence INTEGER PRIMARY KEY,
              timestamp REAL NOT NULL,
              tenant_id TEXT NOT NULL,
              actor_id TEXT NOT NULL,
              event TEXT NOT NULL,
              asset_id TEXT NOT NULL,
              outcome TEXT NOT NULL,
              detail_sha256 TEXT NOT NULL,
              previous_hash TEXT NOT NULL,
              entry_hash TEXT NOT NULL
            );
            """)
            columns = {row[1] for row in db.execute("PRAGMA table_info(media_consents)")}
            migrations = {
                "record_key_id": "TEXT NOT NULL DEFAULT 'legacy-hmac'",
                "record_key_version": "TEXT NOT NULL DEFAULT 'legacy'",
                "record_signature_algorithm": "TEXT NOT NULL DEFAULT 'HMAC-SHA256'",
                "record_signing_context": "TEXT NOT NULL DEFAULT 'legacy'",
            }
            for column, definition in migrations.items():
                if column not in columns:
                    db.execute(f"ALTER TABLE media_consents ADD COLUMN {column} {definition}")
            consent_scope_migrations = {
                "allowed_channels": "TEXT NOT NULL DEFAULT '[]'",
                "allowed_territories": "TEXT NOT NULL DEFAULT '[]'",
                "allowed_transformations": "TEXT NOT NULL DEFAULT '[]'",
                "attribution_required": "INTEGER NOT NULL DEFAULT 1",
                "allow_sublicensing": "INTEGER NOT NULL DEFAULT 0",
                "synthetic_disclosure_required": "INTEGER NOT NULL DEFAULT 1",
                "asset_sha256": "TEXT NOT NULL DEFAULT ''",
                "asset_name": "TEXT NOT NULL DEFAULT ''",
                "tier": "TEXT NOT NULL DEFAULT 'peer_shared'",
                "royalty_bps": "INTEGER NOT NULL DEFAULT 0",
                "price_cents": "INTEGER NOT NULL DEFAULT 0",
            }
            for column, definition in consent_scope_migrations.items():
                if column not in columns:
                    db.execute(f"ALTER TABLE media_consents ADD COLUMN {column} {definition}")
            invite_columns = {row[1] for row in db.execute("PRAGMA table_info(media_invites)")}
            invite_migrations = {
                "requested_channels": "TEXT NOT NULL DEFAULT '[]'",
                "requested_territories": "TEXT NOT NULL DEFAULT '[]'",
                "allowed_transformations": "TEXT NOT NULL DEFAULT '[]'",
                "attribution_required": "INTEGER NOT NULL DEFAULT 1",
                "allow_sublicensing": "INTEGER NOT NULL DEFAULT 0",
                "synthetic_disclosure_required": "INTEGER NOT NULL DEFAULT 1",
                "asset_id": "TEXT NOT NULL DEFAULT ''",
                "intended_subject_id": "TEXT NOT NULL DEFAULT ''",
                "requested_modality": "TEXT NOT NULL DEFAULT ''",
                "tier": "TEXT NOT NULL DEFAULT 'peer_shared'",
                "royalty_bps": "INTEGER NOT NULL DEFAULT 0",
                "price_cents": "INTEGER NOT NULL DEFAULT 0",
                "signing_key_id": "TEXT NOT NULL DEFAULT 'legacy-hmac'",
                "signing_key_version": "TEXT NOT NULL DEFAULT 'legacy'",
                "signing_algorithm": "TEXT NOT NULL DEFAULT 'HMAC-SHA256'",
                "signing_context": "TEXT NOT NULL DEFAULT 'legacy'",
            }
            for column, definition in invite_migrations.items():
                if column not in invite_columns:
                    db.execute(f"ALTER TABLE media_invites ADD COLUMN {column} {definition}")

    def _audit(self, db: sqlite3.Connection, tenant_id: str, actor_id: str,
               event: str, asset_id: str, outcome: str, detail: str = "") -> None:
        previous = db.execute("SELECT entry_hash FROM media_audit ORDER BY sequence DESC LIMIT 1").fetchone()
        prev_hash = previous["entry_hash"] if previous else "0" * 64
        row = {
            "sequence": (db.execute("SELECT COALESCE(MAX(sequence), 0) + 1 AS n FROM media_audit").fetchone()["n"]),
            "timestamp": self._clock(), "tenant_id": tenant_id, "actor_id": actor_id,
            "event": event, "asset_id": asset_id, "outcome": outcome,
            "detail_sha256": hashlib.sha256(detail.encode("utf-8")).hexdigest(),
            "previous_hash": prev_hash,
        }
        digest = hmac.new(self._audit_key, _canonical(row), hashlib.sha256).hexdigest()
        db.execute(
            "INSERT INTO media_audit VALUES (?,?,?,?,?,?,?,?,?,?)",
            (row["sequence"], row["timestamp"], tenant_id, actor_id, event, asset_id,
             outcome, row["detail_sha256"], prev_hash, digest),
        )

    @staticmethod
    def _consent_record_payload(row: sqlite3.Row) -> dict:
        """Canonical authenticated consent fields, including lifecycle state."""
        return {
            "consent_id": row["consent_id"], "tenant_id": row["tenant_id"],
            "asset_id": row["asset_id"], "modality": row["modality"], "owner_id": row["owner_id"],
            "permitted_user_ids": json.loads(row["permitted_user_ids"]),
            "purposes": json.loads(row["allowed_purposes"]),
            "operations": json.loads(row["allowed_operations"]),
            "commercial": bool(row["commercial_permitted"]), "created_at": row["created_at"],
            "expires_at": row["expires_at"], "attestation_sha256": row["attestation_sha256"],
            "revoked_at": row["revoked_at"], "deleted_at": row["deleted_at"],
            "record_key_id": row["record_key_id"],
            "record_key_version": row["record_key_version"],
            "record_signature_algorithm": row["record_signature_algorithm"],
            "record_signing_context": row["record_signing_context"],
            "allowed_channels": json.loads(row["allowed_channels"]),
            "allowed_territories": json.loads(row["allowed_territories"]),
            "allowed_transformations": json.loads(row["allowed_transformations"]),
            "attribution_required": bool(row["attribution_required"]),
            "allow_sublicensing": bool(row["allow_sublicensing"]),
            "synthetic_disclosure_required": bool(row["synthetic_disclosure_required"]),
            "asset_sha256": row["asset_sha256"], "asset_name": row["asset_name"],
            "tier": row["tier"], "royalty_bps": row["royalty_bps"],
            "price_cents": row["price_cents"],
        }

    @staticmethod
    def _legacy_consent_record_payload(row: sqlite3.Row) -> dict:
        """Pre-lifecycle-HMAC format used only for safe active-record migration."""
        payload = ConsentPolicyStore._consent_record_payload(row)
        payload.pop("revoked_at")
        payload.pop("deleted_at")
        payload.pop("record_key_id")
        payload.pop("record_key_version")
        payload.pop("record_signature_algorithm")
        payload.pop("record_signing_context")
        for key in (
            "allowed_channels", "allowed_territories", "allowed_transformations",
            "attribution_required", "allow_sublicensing", "synthetic_disclosure_required",
            "asset_sha256", "asset_name", "tier", "royalty_bps", "price_cents",
        ):
            payload.pop(key)
        return payload

    def _refresh_consent_record_hmac(self, db: sqlite3.Connection, tenant_id: str, asset_id: str) -> None:
        row = db.execute(
            "SELECT * FROM media_consents WHERE tenant_id=? AND asset_id=?", (tenant_id, asset_id)
        ).fetchone()
        if row is None:
            raise KeyError(asset_id)
        metadata = self._signing_metadata()
        db.execute(
            """UPDATE media_consents SET record_key_id=?, record_key_version=?,
               record_signature_algorithm=?, record_signing_context=?
               WHERE tenant_id=? AND asset_id=?""",
            (metadata["record_key_id"], metadata["record_key_version"],
             metadata["record_signature_algorithm"], metadata["record_signing_context"],
             tenant_id, asset_id),
        )
        row = db.execute(
            "SELECT * FROM media_consents WHERE tenant_id=? AND asset_id=?", (tenant_id, asset_id)
        ).fetchone()
        signature = self.signer.sign_digest(canonical_payload_digest(self._consent_record_payload(row)))
        db.execute(
            "UPDATE media_consents SET record_hmac=? WHERE tenant_id=? AND asset_id=?",
            (signature, tenant_id, asset_id),
        )

    def _signing_metadata(self) -> dict:
        return {
            "record_key_id": self.signer.key_id,
            "record_key_version": self.signer.key_version,
            "record_signature_algorithm": self.signer.algorithm,
            "record_signing_context": self.signer.signing_context,
        }

    def _verify_consent_record(self, row: sqlite3.Row, payload: dict) -> bool:
        metadata = self._signing_metadata()
        if any(row[key] != value for key, value in metadata.items()):
            return False
        return self.signer.verify_digest(
            canonical_payload_digest(payload), row["record_hmac"]
        )

    def _authorize_in_transaction(
        self, db: sqlite3.Connection, *, tenant_id: str, authenticated_requester_id: str,
        asset_id: str, purpose: str, operation: str, require_commercial: bool = False,
        channel: str | None = None, territory: str | None = None,
        asset_sha256: str | None = None, asset_name: str | None = None,
        required_transformations: Iterable[str] = (),
        synthetic_disclosure_provided: bool = False, attribution_included: bool = False,
        sublicense: bool = False, required_tier: str | None = None,
        defer_output_controls: bool = False,
    ) -> tuple[dict | None, Exception | None]:
        """Authorize and audit using the caller's serialized write transaction."""
        row = db.execute(
            "SELECT * FROM media_consents WHERE tenant_id=? AND asset_id=?", (tenant_id, asset_id)
        ).fetchone()
        if row is None:
            self._audit(db, tenant_id, authenticated_requester_id, "AUTHORIZATION_CHECK", asset_id, "DENY", "missing")
            return None, ConsentPolicyError("no consent exists for this identity asset")

        payload = self._consent_record_payload(row)
        if not self._verify_consent_record(row, payload):
            legacy = self._legacy_consent_record_payload(row)
            legacy_expected = hmac.new(self._audit_key, _canonical(legacy), hashlib.sha256).hexdigest()
            if row["revoked_at"] is None and row["deleted_at"] is None and hmac.compare_digest(
                legacy_expected, row["record_hmac"]
            ):
                self._refresh_consent_record_hmac(db, tenant_id, asset_id)
                row = db.execute(
                    "SELECT * FROM media_consents WHERE tenant_id=? AND asset_id=?", (tenant_id, asset_id)
                ).fetchone()
                if row is None or not self._verify_consent_record(row, self._consent_record_payload(row)):
                    return None, ConsentIntegrityError("legacy consent migration failed signature verification")
            else:
                self._audit(db, tenant_id, authenticated_requester_id, "AUTHORIZATION_CHECK",
                            asset_id, "DENY", "consent record integrity failure")
                return None, ConsentIntegrityError("consent record integrity check failed")

        reasons = []
        now = self._clock()
        if row["revoked_at"] is not None: reasons.append("consent revoked")
        if row["deleted_at"] is not None: reasons.append("identity asset deleted")
        if row["expires_at"] is not None and row["expires_at"] <= now: reasons.append("consent expired")
        if authenticated_requester_id not in json.loads(row["permitted_user_ids"]): reasons.append("requester not permitted")
        if purpose not in json.loads(row["allowed_purposes"]): reasons.append("purpose not permitted")
        if operation not in json.loads(row["allowed_operations"]): reasons.append("operation not permitted")
        if (require_commercial or purpose in {"commercials", "commercial_broadcast", "theatrical_film"}) and not row["commercial_permitted"]:
            reasons.append("commercial use not permitted")
        if channel is not None and channel not in json.loads(row["allowed_channels"]):
            reasons.append("channel not permitted")
        if territory is not None and territory not in json.loads(row["allowed_territories"]):
            reasons.append("territory not permitted")
        requested_transformations = set(required_transformations)
        if not requested_transformations <= set(json.loads(row["allowed_transformations"])):
            reasons.append("transformation not permitted")
        if not defer_output_controls and operation in {"generate", "publish", "broadcast"} and row["synthetic_disclosure_required"] and not synthetic_disclosure_provided:
            reasons.append("synthetic-media disclosure missing")
        if not defer_output_controls and operation in {"generate", "publish", "broadcast"} and row["attribution_required"] and not attribution_included:
            reasons.append("required attribution missing")
        if sublicense and not row["allow_sublicensing"]:
            reasons.append("sublicensing not permitted")
        if required_tier is not None:
            tier_rank = {"synthetic_original": 1, "peer_shared": 1, "creator_monetized": 2,
                         "commercial_broadcast": 3, "theatrical_film": 4}
            if tier_rank.get(row["tier"], 0) < tier_rank.get(required_tier, 99):
                reasons.append("license tier insufficient")
        if asset_sha256 is not None:
            if not asset_name or not hmac.compare_digest(str(row["asset_sha256"]), asset_sha256.lower()):
                reasons.append("asset SHA-256 does not match signed consent")
            else:
                stored = db.execute(
                    "SELECT plaintext_sha256 FROM media_identity_assets WHERE tenant_id=? AND asset_id=? AND asset_name=?",
                    (tenant_id, asset_id, asset_name),
                ).fetchone()
                if stored is None or not hmac.compare_digest(stored["plaintext_sha256"], asset_sha256.lower()):
                    reasons.append("stored identity asset version does not match signed consent")
        if reasons:
            self._audit(db, tenant_id, authenticated_requester_id, "AUTHORIZATION_CHECK",
                        asset_id, "DENY", ";".join(reasons))
            return None, ConsentPolicyError("authorization denied: " + "; ".join(reasons))
        audit_detail = f"binding:{purpose}:{operation}" if defer_output_controls else purpose + ":" + operation
        self._audit(db, tenant_id, authenticated_requester_id, "AUTHORIZATION_CHECK",
                    asset_id, "ALLOW", audit_detail)
        return dict(row), None

    def verify_audit_chain(self) -> bool:
        with self._connect() as db:
            rows = db.execute("SELECT * FROM media_audit ORDER BY sequence").fetchall()
        previous = "0" * 64
        for expected_sequence, row in enumerate(rows, start=1):
            payload = {
                "sequence": row["sequence"], "timestamp": row["timestamp"],
                "tenant_id": row["tenant_id"], "actor_id": row["actor_id"],
                "event": row["event"], "asset_id": row["asset_id"],
                "outcome": row["outcome"], "detail_sha256": row["detail_sha256"],
                "previous_hash": row["previous_hash"],
            }
            if row["sequence"] != expected_sequence or row["previous_hash"] != previous:
                return False
            expected = hmac.new(self._audit_key, _canonical(payload), hashlib.sha256).hexdigest()
            if not hmac.compare_digest(expected, row["entry_hash"]):
                return False
            previous = row["entry_hash"]
        return True

    def create_invite(
        self, *, tenant_id: str, inviter_id: str,
        requested_purposes: Iterable[str], requested_operations: Iterable[str] = ("enroll", "generate"),
        commercial_requested: bool = False, ttl_seconds: int = 86400,
        asset_id: str = "", intended_subject_id: str = "", requested_modality: str = "",
        requested_channels: Iterable[str] = (), requested_territories: Iterable[str] = (),
        allowed_transformations: Iterable[str] = (), attribution_required: bool = True,
        allow_sublicensing: bool = False, synthetic_disclosure_required: bool = True,
        tier: str = "peer_shared", royalty_bps: int = 0, price_cents: int = 0,
    ) -> str:
        purposes = sorted(set(requested_purposes))
        operations = sorted(set(requested_operations))
        channels = sorted(set(requested_channels))
        territories = sorted(set(requested_territories))
        transformations = sorted(set(allowed_transformations))
        tiers = {"synthetic_original", "peer_shared", "creator_monetized",
                 "commercial_broadcast", "theatrical_film"}
        if not tenant_id or not inviter_id or not purposes or not set(purposes) <= PURPOSES:
            raise ValueError("tenant, inviter, and valid requested purposes are required")
        if not operations or not set(operations) <= OPERATIONS:
            raise ValueError("requested operations are invalid")
        if not 60 <= ttl_seconds <= 7 * 86400:
            raise ValueError("invite TTL must be between 60 seconds and 7 days")
        if tier not in tiers or not 0 <= royalty_bps <= 9000 or price_cents < 0:
            raise ValueError("license tier, royalty, or price is invalid")
        if requested_modality and requested_modality not in MODALITIES:
            raise ValueError("requested modality is invalid")
        if asset_id and (not requested_modality or not intended_subject_id):
            raise ValueError("asset-specific invitations require a modality and intended identity owner")
        is_commercial = tier in {"creator_monetized", "commercial_broadcast", "theatrical_film"} or price_cents > 0
        if is_commercial and not commercial_requested:
            raise ConsentPolicyError("commercial tier or price requires an explicit commercial request")
        if (commercial_requested or asset_id) and (not channels or not territories):
            raise ConsentPolicyError("asset and commercial invitations require explicit channels and territories")
        if any(not isinstance(value, str) or not value or len(value) > 64 for value in channels + territories + transformations):
            raise ValueError("scope values must be non-empty strings of at most 64 characters")
        invite_id = "inv_" + uuid.uuid4().hex
        nonce = secrets.token_bytes(32)
        expires = self._clock() + ttl_seconds
        signing = {
            "signing_key_id": self.signer.key_id,
            "signing_key_version": self.signer.key_version,
            "signing_algorithm": self.signer.algorithm,
            "signing_context": self.signer.signing_context,
        }
        signed_fields = {
            "invite_id": invite_id, "nonce": _b64(nonce), "tenant_id": tenant_id,
            "inviter_id": inviter_id, "purposes": purposes, "operations": operations,
            "commercial": bool(commercial_requested), "expires_at": expires,
            "asset_id": asset_id, "intended_subject_id": intended_subject_id,
            "requested_modality": requested_modality, "channels": channels,
            "territories": territories, "transformations": transformations,
            "attribution_required": bool(attribution_required),
            "allow_sublicensing": bool(allow_sublicensing),
            "synthetic_disclosure_required": bool(synthetic_disclosure_required),
            "tier": tier, "royalty_bps": royalty_bps, "price_cents": price_cents,
            **signing,
        }
        signature_bytes = base64.b64decode(
            self.signer.sign_digest(canonical_payload_digest(signed_fields)), validate=True
        )
        token = ".".join((invite_id, _b64(nonce), _b64(signature_bytes)))
        columns = (
            "invite_id,nonce_sha256,tenant_id,inviter_id,requested_purposes,requested_operations,"
            "commercial_requested,expires_at,consumed_at,consumed_by,requested_channels,"
            "requested_territories,allowed_transformations,attribution_required,allow_sublicensing,"
            "synthetic_disclosure_required,asset_id,intended_subject_id,requested_modality,tier,"
            "royalty_bps,price_cents,signing_key_id,signing_key_version,signing_algorithm,signing_context"
        )
        placeholders = ",".join("?" for _ in range(26))
        values = (
            invite_id, hashlib.sha256(nonce).hexdigest(), tenant_id, inviter_id,
            json.dumps(purposes), json.dumps(operations), int(commercial_requested), expires,
            None, None, json.dumps(channels), json.dumps(territories), json.dumps(transformations),
            int(attribution_required), int(allow_sublicensing), int(synthetic_disclosure_required),
            asset_id, intended_subject_id, requested_modality, tier, royalty_bps, price_cents,
            signing["signing_key_id"], signing["signing_key_version"],
            signing["signing_algorithm"], signing["signing_context"],
        )
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute(f"INSERT INTO media_invites ({columns}) VALUES ({placeholders})", values)
                self._audit(db, tenant_id, inviter_id, "INVITE_CREATED", invite_id, "PENDING")
                db.execute("COMMIT")
            except Exception:
                db.execute("ROLLBACK")
                raise
        return token

    def preview_invite(self, token: str) -> dict:
        """Verify a signed invite and return its exact terms without consuming it."""
        try:
            invite_id, nonce_text, signature_text = token.split(".")
            nonce, signature = _unb64(nonce_text), _unb64(signature_text)
        except Exception as exc:
            raise ConsentPolicyError("invalid invite token") from exc
        with self._connect() as db:
            invite = db.execute("SELECT * FROM media_invites WHERE invite_id=?", (invite_id,)).fetchone()
        if invite is None or invite["consumed_at"] is not None or invite["expires_at"] <= self._clock():
            raise ConsentPolicyError("invite is unknown, consumed, or expired")
        if not hmac.compare_digest(hashlib.sha256(nonce).hexdigest(), invite["nonce_sha256"]):
            raise ConsentPolicyError("invite nonce mismatch")
        channels = json.loads(invite["requested_channels"])
        territories = json.loads(invite["requested_territories"])
        transformations = json.loads(invite["allowed_transformations"])
        signing = {
            "signing_key_id": invite["signing_key_id"],
            "signing_key_version": invite["signing_key_version"],
            "signing_algorithm": invite["signing_algorithm"],
            "signing_context": invite["signing_context"],
        }
        signed_fields = {
            "invite_id": invite_id, "nonce": nonce_text, "tenant_id": invite["tenant_id"],
            "inviter_id": invite["inviter_id"], "purposes": json.loads(invite["requested_purposes"]),
            "operations": json.loads(invite["requested_operations"]),
            "commercial": bool(invite["commercial_requested"]), "expires_at": invite["expires_at"],
            "asset_id": invite["asset_id"], "intended_subject_id": invite["intended_subject_id"],
            "requested_modality": invite["requested_modality"], "channels": channels,
            "territories": territories, "transformations": transformations,
            "attribution_required": bool(invite["attribution_required"]),
            "allow_sublicensing": bool(invite["allow_sublicensing"]),
            "synthetic_disclosure_required": bool(invite["synthetic_disclosure_required"]),
            "tier": invite["tier"], "royalty_bps": invite["royalty_bps"],
            "price_cents": invite["price_cents"], **signing,
        }
        signature_valid = False
        if signing["signing_key_id"] == self.signer.key_id and signing["signing_key_version"] == self.signer.key_version and signing["signing_algorithm"] == self.signer.algorithm and signing["signing_context"] == self.signer.signing_context:
            signature_valid = self.signer.verify_digest(
                canonical_payload_digest(signed_fields), base64.b64encode(signature).decode("ascii")
            )
        if not signature_valid and signing["signing_key_id"] == "legacy-hmac" and not invite["asset_id"] and not channels and not territories:
            legacy_fields = {
                "invite_id": invite_id, "nonce": nonce_text, "tenant_id": invite["tenant_id"],
                "inviter_id": invite["inviter_id"], "purposes": json.loads(invite["requested_purposes"]),
                "operations": json.loads(invite["requested_operations"]),
                "commercial": bool(invite["commercial_requested"]), "expires_at": invite["expires_at"],
            }
            legacy_expected = hmac.new(self._invite_key, _canonical(legacy_fields), hashlib.sha256).digest()
            signature_valid = hmac.compare_digest(legacy_expected, signature)
        if not signature_valid:
            raise ConsentPolicyError("invite signature or signing-key metadata is invalid")
        return {
            "invite_id": invite_id, "tenant_id": invite["tenant_id"],
            "inviter_id": invite["inviter_id"], "intended_subject_id": invite["intended_subject_id"],
            "asset_id": invite["asset_id"], "modality": invite["requested_modality"],
            "purposes": json.loads(invite["requested_purposes"]),
            "operations": json.loads(invite["requested_operations"]),
            "commercial": bool(invite["commercial_requested"]),
            "channels": channels, "territories": territories,
            "transformations": transformations,
            "attribution_required": bool(invite["attribution_required"]),
            "allow_sublicensing": bool(invite["allow_sublicensing"]),
            "synthetic_disclosure_required": bool(invite["synthetic_disclosure_required"]),
            "tier": invite["tier"], "royalty_bps": invite["royalty_bps"],
            "price_cents": invite["price_cents"], "expires_at": invite["expires_at"],
            **signing,
        }

    def accept_invite(
        self, token: str, *, authenticated_subject_id: str, modality: str, asset_id: str,
        approved_purposes: Iterable[str], approved_operations: Iterable[str],
        commercial_approved: bool, consent_attestation: str, liveness_attestation: str,
        ttl_seconds: int | None = None, asset_sha256: str = "", asset_name: str = "",
        approved_channels: Iterable[str] | None = None,
        approved_territories: Iterable[str] | None = None,
        approved_transformations: Iterable[str] | None = None,
    ) -> str:
        if not authenticated_subject_id or not asset_id or modality not in MODALITIES:
            raise ConsentPolicyError("authenticated subject, asset ID, and valid modality are required")
        if not consent_attestation or not liveness_attestation:
            raise ConsentPolicyError("identity-bound consent and liveness attestations are required")
        if self._consent_verifier is None or self._liveness_verifier is None:
            raise ConsentPolicyError("trusted consent and liveness verifiers are not configured")
        try:
            invite_id, nonce_text, signature_text = token.split(".")
            nonce, signature = _unb64(nonce_text), _unb64(signature_text)
        except Exception as exc:
            raise ConsentPolicyError("invalid invite token") from exc
        purposes, operations = sorted(set(approved_purposes)), sorted(set(approved_operations))
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                invite = db.execute("SELECT * FROM media_invites WHERE invite_id=?", (invite_id,)).fetchone()
                if invite is None:
                    raise ConsentPolicyError("unknown invite")
                if invite["consumed_at"] is not None:
                    raise ConsentPolicyError("invite has already been consumed")
                if invite["expires_at"] <= self._clock():
                    raise ConsentPolicyError("invite has expired")
                if not hmac.compare_digest(hashlib.sha256(nonce).hexdigest(), invite["nonce_sha256"]):
                    raise ConsentPolicyError("invite nonce mismatch")
                requested_purposes = json.loads(invite["requested_purposes"])
                requested_operations = json.loads(invite["requested_operations"])
                requested_channels = json.loads(invite["requested_channels"])
                requested_territories = json.loads(invite["requested_territories"])
                requested_transformations = json.loads(invite["allowed_transformations"])
                signing = {
                    "signing_key_id": invite["signing_key_id"],
                    "signing_key_version": invite["signing_key_version"],
                    "signing_algorithm": invite["signing_algorithm"],
                    "signing_context": invite["signing_context"],
                }
                signed_fields = {
                    "invite_id": invite_id, "nonce": nonce_text, "tenant_id": invite["tenant_id"],
                    "inviter_id": invite["inviter_id"], "purposes": requested_purposes,
                    "operations": requested_operations, "commercial": bool(invite["commercial_requested"]),
                    "expires_at": invite["expires_at"], "asset_id": invite["asset_id"],
                    "intended_subject_id": invite["intended_subject_id"],
                    "requested_modality": invite["requested_modality"],
                    "channels": requested_channels, "territories": requested_territories,
                    "transformations": requested_transformations,
                    "attribution_required": bool(invite["attribution_required"]),
                    "allow_sublicensing": bool(invite["allow_sublicensing"]),
                    "synthetic_disclosure_required": bool(invite["synthetic_disclosure_required"]),
                    "tier": invite["tier"], "royalty_bps": invite["royalty_bps"],
                    "price_cents": invite["price_cents"], **signing,
                }
                signature_valid = False
                if signing["signing_key_id"] == self.signer.key_id and signing["signing_key_version"] == self.signer.key_version and signing["signing_algorithm"] == self.signer.algorithm and signing["signing_context"] == self.signer.signing_context:
                    signature_valid = self.signer.verify_digest(
                        canonical_payload_digest(signed_fields), base64.b64encode(signature).decode("ascii")
                    )
                if not signature_valid and signing["signing_key_id"] == "legacy-hmac" and not invite["asset_id"] and not requested_channels and not requested_territories:
                    legacy_fields = {
                        "invite_id": invite_id, "nonce": nonce_text, "tenant_id": invite["tenant_id"],
                        "inviter_id": invite["inviter_id"], "purposes": requested_purposes,
                        "operations": requested_operations, "commercial": bool(invite["commercial_requested"]),
                        "expires_at": invite["expires_at"],
                    }
                    legacy_expected = hmac.new(self._invite_key, _canonical(legacy_fields), hashlib.sha256).digest()
                    signature_valid = hmac.compare_digest(legacy_expected, signature)
                if not signature_valid:
                    raise ConsentPolicyError("invite signature or signing-key metadata is invalid")
                if invite["intended_subject_id"] and invite["intended_subject_id"] != authenticated_subject_id:
                    raise ConsentPolicyError("invite is bound to a different identity owner")
                if invite["asset_id"] and invite["asset_id"] != asset_id:
                    raise ConsentPolicyError("invite is bound to a different asset")
                if invite["requested_modality"] and invite["requested_modality"] != modality:
                    raise ConsentPolicyError("invite is bound to a different biometric modality")
                if not purposes or not set(purposes) <= set(requested_purposes):
                    raise ConsentPolicyError("approved purposes exceed the invite request")
                if not operations or not set(operations) <= set(requested_operations):
                    raise ConsentPolicyError("approved operations exceed the invite request")
                channels = sorted(set(approved_channels if approved_channels is not None else requested_channels))
                territories = sorted(set(approved_territories if approved_territories is not None else requested_territories))
                transformations = sorted(set(approved_transformations if approved_transformations is not None else requested_transformations))
                if requested_channels and (not channels or not set(channels) <= set(requested_channels)):
                    raise ConsentPolicyError("approved channels exceed the invite request")
                if requested_territories and (not territories or not set(territories) <= set(requested_territories)):
                    raise ConsentPolicyError("approved territories exceed the invite request")
                if not set(transformations) <= set(requested_transformations):
                    raise ConsentPolicyError("approved transformations exceed the invite request")
                if commercial_approved and not invite["commercial_requested"]:
                    raise ConsentPolicyError("commercial permission was not requested")
                if (invite["tier"] in {"creator_monetized", "commercial_broadcast", "theatrical_film"} or invite["price_cents"] > 0) and not commercial_approved:
                    raise ConsentPolicyError("commercial license terms must be explicitly accepted")
                if invite["asset_id"] and (
                    not re.fullmatch(r"[0-9a-fA-F]{64}", asset_sha256)
                    or not asset_name or "/" in asset_name or "\\" in asset_name
                ):
                    raise ConsentPolicyError("asset-specific acceptance requires its SHA-256 and a safe asset name")
                context = {
                    "tenant_id": invite["tenant_id"], "asset_id": asset_id, "modality": modality,
                    "purposes": purposes, "operations": operations,
                    "commercial": bool(commercial_approved), "invite_id": invite_id,
                    "channels": channels, "territories": territories,
                    "transformations": transformations, "tier": invite["tier"],
                    "royalty_bps": invite["royalty_bps"], "price_cents": invite["price_cents"],
                }
                if not self._consent_verifier(authenticated_subject_id, consent_attestation, context):
                    raise ConsentPolicyError("identity-bound consent attestation failed verification")
                if not self._liveness_verifier(authenticated_subject_id, liveness_attestation, context):
                    raise ConsentPolicyError("liveness attestation failed verification")
                now = self._clock()
                expires_at = now + ttl_seconds if ttl_seconds is not None else None
                if ttl_seconds is not None and not 60 <= ttl_seconds <= 365 * 86400:
                    raise ValueError("consent TTL must be between 60 seconds and one year")
                consent_id = "cns_" + uuid.uuid4().hex
                permitted = sorted({invite["inviter_id"], authenticated_subject_id})
                consent_body = {
                    "consent_id": consent_id, "tenant_id": invite["tenant_id"], "asset_id": asset_id,
                    "modality": modality, "owner_id": authenticated_subject_id,
                    "permitted_user_ids": permitted, "purposes": purposes, "operations": operations,
                    "commercial": bool(commercial_approved), "created_at": now, "expires_at": expires_at,
                    "attestation_sha256": hashlib.sha256(consent_attestation.encode()).hexdigest(),
                    "revoked_at": None, "deleted_at": None,
                    "allowed_channels": channels, "allowed_territories": territories,
                    "allowed_transformations": transformations,
                    "attribution_required": bool(invite["attribution_required"]),
                    "allow_sublicensing": bool(invite["allow_sublicensing"]),
                    "synthetic_disclosure_required": bool(invite["synthetic_disclosure_required"]),
                    "asset_sha256": asset_sha256.lower(), "asset_name": asset_name,
                    "tier": invite["tier"], "royalty_bps": invite["royalty_bps"],
                    "price_cents": invite["price_cents"], **self._signing_metadata(),
                }
                record_signature = self.signer.sign_digest(canonical_payload_digest(consent_body))
                db.execute(
                    """INSERT INTO media_consents
                    (consent_id,tenant_id,asset_id,modality,owner_id,permitted_user_ids,
                     allowed_purposes,allowed_operations,commercial_permitted,created_at,expires_at,
                     revoked_at,deleted_at,attestation_sha256,record_hmac,record_key_id,
                     record_key_version,record_signature_algorithm,record_signing_context,
                     allowed_channels,allowed_territories,allowed_transformations,attribution_required,
                     allow_sublicensing,synthetic_disclosure_required,asset_sha256,asset_name,tier,
                     royalty_bps,price_cents)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (consent_id, invite["tenant_id"], asset_id, modality, authenticated_subject_id,
                     json.dumps(permitted), json.dumps(purposes), json.dumps(operations),
                     int(commercial_approved), now, expires_at, None, None,
                     consent_body["attestation_sha256"], record_signature,
                     consent_body["record_key_id"], consent_body["record_key_version"],
                     consent_body["record_signature_algorithm"], consent_body["record_signing_context"],
                     json.dumps(channels), json.dumps(territories), json.dumps(transformations),
                     int(invite["attribution_required"]), int(invite["allow_sublicensing"]),
                     int(invite["synthetic_disclosure_required"]), asset_sha256.lower(), asset_name,
                     invite["tier"], invite["royalty_bps"], invite["price_cents"]),
                )
                changed = db.execute(
                    "UPDATE media_invites SET consumed_at=?, consumed_by=? WHERE invite_id=? AND consumed_at IS NULL",
                    (now, authenticated_subject_id, invite_id),
                )
                if changed.rowcount != 1:
                    raise ConsentPolicyError("invite was concurrently consumed")
                self._audit(db, invite["tenant_id"], authenticated_subject_id, "CONSENT_GRANTED", asset_id, "ALLOW")
                db.execute("COMMIT")
                return consent_id
            except Exception:
                db.execute("ROLLBACK")
                raise

    def create_self_consent(
        self, *, tenant_id: str, authenticated_subject_id: str, asset_id: str, modality: str,
        allowed_purposes: Iterable[str], allowed_operations: Iterable[str],
        commercial_permitted: bool, consent_attestation: str, ttl_seconds: int | None = None,
        allowed_channels: Iterable[str] = (), allowed_territories: Iterable[str] = (),
        allowed_transformations: Iterable[str] = (), attribution_required: bool = True,
        allow_sublicensing: bool = False, synthetic_disclosure_required: bool = True,
        asset_sha256: str = "", asset_name: str = "", tier: str = "peer_shared",
        royalty_bps: int = 0, price_cents: int = 0,
    ) -> str:
        if not self._consent_verifier or not consent_attestation:
            raise ConsentPolicyError("trusted consent verifier and signed consent attestation are required")
        purposes, operations = sorted(set(allowed_purposes)), sorted(set(allowed_operations))
        channels, territories = sorted(set(allowed_channels)), sorted(set(allowed_territories))
        transformations = sorted(set(allowed_transformations))
        if modality not in MODALITIES or not tenant_id or not authenticated_subject_id or not asset_id:
            raise ValueError("valid tenant, authenticated subject, asset ID, and modality are required")
        if not purposes or not set(purposes) <= PURPOSES or not operations or not set(operations) <= OPERATIONS:
            raise ValueError("invalid purpose or operation scope")
        if bool(channels) != bool(territories):
            raise ValueError("channel and territory restrictions must be supplied together")
        if asset_sha256 and (not re.fullmatch(r"[0-9a-fA-F]{64}", asset_sha256) or not asset_name):
            raise ValueError("asset hash requires a valid SHA-256 and asset name")
        if not 0 <= royalty_bps <= 9000 or price_cents < 0:
            raise ValueError("royalty or price is invalid")
        if tier in {"creator_monetized", "commercial_broadcast", "theatrical_film"} or price_cents > 0:
            if not commercial_permitted or not channels or not territories:
                raise ConsentPolicyError("commercial consent requires explicit commercial permission, channels, and territories")
        if ttl_seconds is not None and not 60 <= ttl_seconds <= 365 * 86400:
            raise ValueError("consent TTL must be between 60 seconds and one year")
        context = {"tenant_id": tenant_id, "asset_id": asset_id, "modality": modality,
                   "purposes": purposes, "operations": operations, "commercial": bool(commercial_permitted),
                   "channels": channels, "territories": territories, "transformations": transformations,
                   "tier": tier, "royalty_bps": royalty_bps, "price_cents": price_cents}
        if not self._consent_verifier(authenticated_subject_id, consent_attestation, context):
            raise ConsentPolicyError("identity-bound consent attestation failed verification")
        now = self._clock()
        consent_id = "cns_" + uuid.uuid4().hex
        expires = now + ttl_seconds if ttl_seconds is not None else None
        body = {
            "consent_id": consent_id, "tenant_id": tenant_id, "asset_id": asset_id,
            "modality": modality, "owner_id": authenticated_subject_id,
            "permitted_user_ids": [authenticated_subject_id], "purposes": purposes,
            "operations": operations, "commercial": bool(commercial_permitted),
            "created_at": now, "expires_at": expires,
            "attestation_sha256": hashlib.sha256(consent_attestation.encode()).hexdigest(),
            "revoked_at": None, "deleted_at": None,
            "allowed_channels": channels, "allowed_territories": territories,
            "allowed_transformations": transformations,
            "attribution_required": bool(attribution_required),
            "allow_sublicensing": bool(allow_sublicensing),
            "synthetic_disclosure_required": bool(synthetic_disclosure_required),
            "asset_sha256": asset_sha256.lower(), "asset_name": asset_name,
            "tier": tier, "royalty_bps": royalty_bps, "price_cents": price_cents,
            **self._signing_metadata(),
        }
        signature = self.signer.sign_digest(canonical_payload_digest(body))
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                db.execute(
                    """INSERT INTO media_consents
                    (consent_id,tenant_id,asset_id,modality,owner_id,permitted_user_ids,
                     allowed_purposes,allowed_operations,commercial_permitted,created_at,expires_at,
                     revoked_at,deleted_at,attestation_sha256,record_hmac,record_key_id,
                     record_key_version,record_signature_algorithm,record_signing_context,
                     allowed_channels,allowed_territories,allowed_transformations,attribution_required,
                     allow_sublicensing,synthetic_disclosure_required,asset_sha256,asset_name,tier,
                     royalty_bps,price_cents)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (consent_id, tenant_id, asset_id, modality, authenticated_subject_id,
                     json.dumps([authenticated_subject_id]), json.dumps(purposes), json.dumps(operations),
                     int(commercial_permitted), now, expires, None, None, body["attestation_sha256"], signature,
                     body["record_key_id"], body["record_key_version"],
                     body["record_signature_algorithm"], body["record_signing_context"],
                     json.dumps(channels), json.dumps(territories), json.dumps(transformations),
                     int(attribution_required), int(allow_sublicensing), int(synthetic_disclosure_required),
                     asset_sha256.lower(), asset_name, tier, royalty_bps, price_cents),
                )
                self._audit(db, tenant_id, authenticated_subject_id, "SELF_CONSENT_GRANTED", asset_id, "ALLOW")
                db.execute("COMMIT")
            except Exception:
                db.execute("ROLLBACK")
                raise
        return consent_id

    def authorize(
        self, *, tenant_id: str, authenticated_requester_id: str, asset_id: str,
        purpose: str, operation: str, require_commercial: bool = False,
        channel: str | None = None, territory: str | None = None,
        asset_sha256: str | None = None, asset_name: str | None = None,
        required_transformations: Iterable[str] = (),
        synthetic_disclosure_provided: bool = False, attribution_included: bool = False,
        sublicense: bool = False, required_tier: str | None = None,
    ) -> dict:
        result = None
        error = None
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                result, error = self._authorize_in_transaction(
                    db, tenant_id=tenant_id, authenticated_requester_id=authenticated_requester_id,
                    asset_id=asset_id, purpose=purpose, operation=operation,
                    require_commercial=require_commercial, channel=channel, territory=territory,
                    asset_sha256=asset_sha256, asset_name=asset_name,
                    required_transformations=required_transformations,
                    synthetic_disclosure_provided=synthetic_disclosure_provided,
                    attribution_included=attribution_included, sublicense=sublicense,
                    required_tier=required_tier,
                )
                db.execute("COMMIT")
            except Exception:
                if db.in_transaction: db.execute("ROLLBACK")
                raise
        if error is not None: raise error
        assert result is not None
        return result

    def authorize_for_binding(
        self, *, tenant_id: str, authenticated_requester_id: str, asset_id: str,
        purpose: str, operation: str,
    ) -> dict:
        """Verify consent scope for storing an asset reference, not for generation.

        Output-time synthetic disclosure and attribution checks are deliberately
        deferred here. Actual generation must call authorize() with the real
        disclosure/attribution state; this method never authorizes media output.
        """
        if operation != "generate":
            raise ValueError("persona asset binding must verify a generate grant")
        result = None
        error = None
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                result, error = self._authorize_in_transaction(
                    db, tenant_id=tenant_id,
                    authenticated_requester_id=authenticated_requester_id,
                    asset_id=asset_id, purpose=purpose, operation=operation,
                    defer_output_controls=True,
                )
                db.execute("COMMIT")
            except Exception:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise
        if error is not None:
            raise error
        assert result is not None
        return result

    def store_encrypted_asset(
        self, *, tenant_id: str, authenticated_owner_id: str, asset_id: str,
        asset_name: str, plaintext: bytes, purpose: str,
    ) -> str:
        if not asset_name or "/" in asset_name or "\\" in asset_name or not isinstance(plaintext, bytes):
            raise ValueError("asset_name must be a simple name and plaintext must be bytes")
        nonce = secrets.token_bytes(12)
        aad = _canonical({"tenant_id": tenant_id, "asset_id": asset_id, "asset_name": asset_name})
        ciphertext = AESGCM(self._tenant_encryption_key(tenant_id)).encrypt(nonce, plaintext, aad)
        digest = hashlib.sha256(plaintext).hexdigest()
        error = None
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                consent_row, error = self._authorize_in_transaction(
                    db, tenant_id=tenant_id, authenticated_requester_id=authenticated_owner_id,
                    asset_id=asset_id, purpose=purpose, operation="enroll",
                )
                if error is None and consent_row is not None:
                    if not consent_row["asset_sha256"] and os.environ.get("BUDDY_SIGNING_MODE", "kms").strip().lower() != "local_test":
                        error = ConsentPolicyError("production identity assets must be hash-bound in signed consent before storage")
                    if consent_row["asset_name"] and consent_row["asset_name"] != asset_name:
                        error = ConsentPolicyError("asset name does not match the signed consent")
                    if consent_row["asset_sha256"] and not hmac.compare_digest(consent_row["asset_sha256"], digest):
                        error = ConsentPolicyError("asset bytes do not match the SHA-256 bound into consent")
                if error is None:
                    db.execute(
                        "INSERT INTO media_identity_assets VALUES (?,?,?,?,?,?,?)",
                        (tenant_id, asset_id, asset_name, nonce, ciphertext, digest, self._clock()),
                    )
                    self._audit(db, tenant_id, authenticated_owner_id,
                                "IDENTITY_ASSET_STORED", asset_id, "ALLOW", asset_name)
                db.execute("COMMIT")
            except Exception:
                if db.in_transaction: db.execute("ROLLBACK")
                raise
        if error is not None: raise error
        return digest

    def load_encrypted_asset(
        self, *, tenant_id: str, authenticated_requester_id: str, asset_id: str,
        asset_name: str, purpose: str, operation: str = "generate",
        channel: str | None = None, territory: str | None = None,
        required_transformations: Iterable[str] = (),
        synthetic_disclosure_provided: bool = False, attribution_included: bool = False,
        required_tier: str | None = None,
    ) -> bytes:
        error = None
        row = None
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                consent_row = db.execute(
                    "SELECT asset_sha256,asset_name FROM media_consents WHERE tenant_id=? AND asset_id=?",
                    (tenant_id, asset_id),
                ).fetchone()
                if consent_row is not None and consent_row["asset_name"] and consent_row["asset_name"] != asset_name:
                    error = ConsentPolicyError("requested asset name does not match signed consent")
                else:
                    _, error = self._authorize_in_transaction(
                        db, tenant_id=tenant_id, authenticated_requester_id=authenticated_requester_id,
                        asset_id=asset_id, purpose=purpose, operation=operation,
                        channel=channel, territory=territory,
                        asset_sha256=(consent_row["asset_sha256"] if consent_row and consent_row["asset_sha256"] else None),
                        asset_name=asset_name,
                        required_transformations=required_transformations,
                        synthetic_disclosure_provided=synthetic_disclosure_provided,
                        attribution_included=attribution_included, required_tier=required_tier,
                    )
                if error is None:
                    row = db.execute(
                        "SELECT nonce,ciphertext,plaintext_sha256 FROM media_identity_assets "
                        "WHERE tenant_id=? AND asset_id=? AND asset_name=?",
                        (tenant_id, asset_id, asset_name),
                    ).fetchone()
                db.execute("COMMIT")
            except Exception:
                if db.in_transaction: db.execute("ROLLBACK")
                raise
        if error is not None: raise error
        if row is None: raise KeyError(asset_name)
        aad = _canonical({"tenant_id": tenant_id, "asset_id": asset_id, "asset_name": asset_name})
        try:
            plaintext = AESGCM(self._tenant_encryption_key(tenant_id)).decrypt(
                row["nonce"], row["ciphertext"], aad
            )
        except Exception as exc:
            raise ConsentIntegrityError("encrypted identity asset failed AES-GCM authentication") from exc
        if not hmac.compare_digest(hashlib.sha256(plaintext).hexdigest(), row["plaintext_sha256"]):
            raise ConsentIntegrityError("identity asset plaintext hash mismatch")
        return plaintext

    def revoke(self, *, tenant_id: str, authenticated_actor_id: str, asset_id: str) -> None:
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                row = db.execute(
                    "SELECT * FROM media_consents WHERE tenant_id=? AND asset_id=?",
                    (tenant_id, asset_id),
                ).fetchone()
                if row is None: raise KeyError(asset_id)
                if row["owner_id"] != authenticated_actor_id:
                    raise ConsentPolicyError("only the identity owner may revoke this consent")
                if row["revoked_at"] is None:
                    db.execute("UPDATE media_consents SET revoked_at=? WHERE tenant_id=? AND asset_id=?",
                               (self._clock(), tenant_id, asset_id))
                    self._refresh_consent_record_hmac(db, tenant_id, asset_id)
                self._audit(db, tenant_id, authenticated_actor_id, "CONSENT_REVOKED", asset_id, "REVOKED")
                db.execute("COMMIT")
            except Exception:
                db.execute("ROLLBACK")
                raise

    def delete_identity(self, *, tenant_id: str, authenticated_actor_id: str, asset_id: str) -> None:
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                row = db.execute(
                    "SELECT * FROM media_consents WHERE tenant_id=? AND asset_id=?",
                    (tenant_id, asset_id),
                ).fetchone()
                if row is None: raise KeyError(asset_id)
                if row["owner_id"] != authenticated_actor_id:
                    raise ConsentPolicyError("only the identity owner may delete this asset")
                db.execute("DELETE FROM media_identity_assets WHERE tenant_id=? AND asset_id=?", (tenant_id, asset_id))
                db.execute("UPDATE media_consents SET revoked_at=COALESCE(revoked_at,?), deleted_at=? WHERE tenant_id=? AND asset_id=?",
                           (self._clock(), self._clock(), tenant_id, asset_id))
                self._refresh_consent_record_hmac(db, tenant_id, asset_id)
                self._audit(db, tenant_id, authenticated_actor_id, "IDENTITY_DELETED", asset_id, "DELETED")
                db.execute("COMMIT")
            except Exception:
                db.execute("ROLLBACK")
                raise
