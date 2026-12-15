"""Fail-closed asset-specific Buddy voice/likeness consent ledger.

Identity verification is delegated to the authenticated Buddy identity service.
HMAC signatures provide tamper evidence, not non-repudiation; production deployments
must inject a KMS-backed signing/verifying implementation and canonical DB connection.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import sqlite3
import time
import uuid
from dataclasses import dataclass
from typing import Callable, Literal

from .signing import LocalHmacSigner, SignerProtocol, canonical_payload_digest

AssetType = Literal["voice", "likeness", "combined"]
LicenseTier = Literal["synthetic_original", "peer_shared", "creator_monetized",
                      "commercial_broadcast", "theatrical_film"]
VALID_TIERS = ("synthetic_original", "peer_shared", "creator_monetized",
               "commercial_broadcast", "theatrical_film")
TIER_RANK = {name: index for index, name in enumerate(VALID_TIERS)}


@dataclass(frozen=True)
class LicenseTerms:
    tier: LicenseTier
    purposes: tuple[str, ...]
    channels: tuple[str, ...]
    territory: str
    expires_at: float
    royalty_bps: int = 0
    price_cents: int = 0
    attribution_required: bool = True
    allow_sublicensing: bool = False
    allowed_transformations: tuple[str, ...] = ()
    synthetic_disclosure_required: bool = True


@dataclass(frozen=True)
class LicenseRecord:
    license_id: str
    asset_id: str
    owner_buddy_uid: str
    grantee_buddy_uid: str
    status: str
    signature: str
    signing_key_id: str = "local-test-only"


class MutualConsentVault:
    """Use the existing Dream Brain connection and authenticated identity verifier."""

    def __init__(self, connection: sqlite3.Connection, signing_key: bytes | None = None,
                 identity_verifier: Callable[[str], bool] | None = None,
                 asset_rights_verifier: Callable[[str, str, dict, bool], bool] | None = None,
                 *, signer: SignerProtocol | None = None,
                 commercial_identity_verifier: Callable[[str], bool] | None = None):
        if signer is None:
            if os.environ.get("BUDDY_SIGNING_MODE", "kms").strip().lower() != "local_test":
                raise RuntimeError("FAIL-CLOSED: production rights signing requires an injected KMS/HSM signer.")
            if not signing_key or len(signing_key) < 32:
                raise ValueError("A 256-bit local test key is required in explicit local_test mode.")
            signer = LocalHmacSigner(signing_key)
        elif signing_key is not None:
            raise ValueError("Provide either signer or signing_key, not both.")
        if identity_verifier is None or asset_rights_verifier is None:
            raise ValueError("Authenticated identity and independent asset-rights verifiers are required.")
        self.conn = connection
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.signer = signer
        self.signing_key = signing_key  # local-test compatibility; never populated for KMS mode
        self.identity_verifier = identity_verifier
        self.asset_rights_verifier = asset_rights_verifier
        self.commercial_identity_verifier = commercial_identity_verifier
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.executescript("""
        CREATE TABLE IF NOT EXISTS buddy_rights_assets (
            asset_id TEXT PRIMARY KEY,
            owner_buddy_uid TEXT NOT NULL,
            asset_type TEXT NOT NULL CHECK(asset_type IN ('voice','likeness','combined')),
            asset_sha256 TEXT NOT NULL CHECK(length(asset_sha256)=64),
            is_synthetic INTEGER NOT NULL DEFAULT 0,
            provenance_json TEXT NOT NULL,
            created_at REAL NOT NULL,
            asset_signature TEXT NOT NULL,
            signing_key_id TEXT NOT NULL,
            revoked_at REAL
        );
        CREATE TABLE IF NOT EXISTS buddy_asset_licenses (
            license_id TEXT PRIMARY KEY,
            asset_id TEXT NOT NULL REFERENCES buddy_rights_assets(asset_id),
            owner_buddy_uid TEXT NOT NULL,
            grantee_buddy_uid TEXT NOT NULL,
            tier TEXT NOT NULL,
            purposes_json TEXT NOT NULL,
            channels_json TEXT NOT NULL,
            territory TEXT NOT NULL,
            expires_at REAL NOT NULL,
            royalty_bps INTEGER NOT NULL CHECK(royalty_bps BETWEEN 0 AND 10000),
            price_cents INTEGER NOT NULL CHECK(price_cents >= 0),
            attribution_required INTEGER NOT NULL,
            allow_sublicensing INTEGER NOT NULL,
            transformations_json TEXT NOT NULL,
            synthetic_disclosure_required INTEGER NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('PENDING_ACCEPTANCE','ACTIVE','REJECTED','REVOKED','EXPIRED')),
            created_at REAL NOT NULL,
            accepted_at REAL,
            signature TEXT NOT NULL,
            signing_key_id TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS buddy_rights_audit (
            event_id TEXT PRIMARY KEY,
            license_id TEXT,
            asset_id TEXT NOT NULL,
            actor_buddy_uid TEXT NOT NULL,
            event_type TEXT NOT NULL,
            occurred_at REAL NOT NULL,
            details_json TEXT NOT NULL
        );
        """)
        asset_columns = {row[1] for row in self.conn.execute("PRAGMA table_info(buddy_rights_assets)")}
        if "asset_signature" not in asset_columns:
            self.conn.execute("ALTER TABLE buddy_rights_assets ADD COLUMN asset_signature TEXT NOT NULL DEFAULT ''")
        if "signing_key_id" not in asset_columns:
            self.conn.execute("ALTER TABLE buddy_rights_assets ADD COLUMN signing_key_id TEXT NOT NULL DEFAULT 'legacy-unverified'")
            self.conn.execute("UPDATE buddy_rights_assets SET revoked_at=COALESCE(revoked_at, ?) WHERE asset_signature=''", (time.time(),))
        license_columns = {row[1] for row in self.conn.execute("PRAGMA table_info(buddy_asset_licenses)")}
        if "signing_key_id" not in license_columns:
            self.conn.execute("ALTER TABLE buddy_asset_licenses ADD COLUMN signing_key_id TEXT NOT NULL DEFAULT 'legacy-unverified'")
            self.conn.execute("UPDATE buddy_asset_licenses SET status='REVOKED' WHERE status IN ('PENDING_ACCEPTANCE','ACTIVE')")
        self.conn.commit()

    def _verify_account(self, buddy_uid: str) -> None:
        if not buddy_uid or not self.identity_verifier(buddy_uid):
            raise PermissionError("BLOCKED: Buddy account identity is not verified.")

    @staticmethod
    def _canonical(payload: dict) -> bytes:
        return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()

    def _sign(self, payload: dict) -> str:
        return self.signer.sign_digest(canonical_payload_digest(payload))

    def _verify_signature(self, payload: dict, signature: str) -> bool:
        if payload.get("signing_key_id") != self.signer.key_id:
            return False
        return self.signer.verify_digest(canonical_payload_digest(payload), signature)

    def _audit(self, asset_id: str, actor: str, event_type: str,
               license_id: str | None = None, details: dict | None = None) -> None:
        self.conn.execute(
            "INSERT INTO buddy_rights_audit VALUES (?,?,?,?,?,?,?)",
            (uuid.uuid4().hex, license_id, asset_id, actor, event_type, time.time(),
             json.dumps(details or {}, sort_keys=True)))

    def register_asset(self, owner_buddy_uid: str, asset_type: AssetType,
                       asset_sha256: str, *, is_synthetic: bool = False,
                       provenance: dict | None = None) -> str:
        self._verify_account(owner_buddy_uid)
        if asset_type not in ("voice", "likeness", "combined"):
            raise ValueError("Unsupported asset type.")
        if len(asset_sha256) != 64 or any(c not in "0123456789abcdef" for c in asset_sha256.lower()):
            raise ValueError("Asset content SHA-256 is required.")
        if not isinstance(provenance, dict) or not provenance:
            raise ValueError("Asset provenance/rights attestation is required.")
        if not self.asset_rights_verifier(owner_buddy_uid, asset_sha256.lower(), provenance, is_synthetic):
            raise PermissionError("BLOCKED: asset ownership/rights provenance is not verified.")
        asset_id = "asset_" + uuid.uuid4().hex
        created_at = time.time()
        asset_payload = {
            "asset_id": asset_id, "owner_buddy_uid": owner_buddy_uid,
            "asset_type": asset_type, "asset_sha256": asset_sha256.lower(),
            "is_synthetic": bool(is_synthetic), "provenance": provenance,
            "created_at": created_at, "signing_key_id": self.signer.key_id,
        }
        asset_signature = self._sign(asset_payload)
        with self.conn:
            self.conn.execute(
                """INSERT INTO buddy_rights_assets
                (asset_id,owner_buddy_uid,asset_type,asset_sha256,is_synthetic,provenance_json,
                 created_at,asset_signature,signing_key_id,revoked_at)
                VALUES (?,?,?,?,?,?,?,?,?,NULL)""",
                (asset_id, owner_buddy_uid, asset_type, asset_sha256.lower(),
                 int(is_synthetic), json.dumps(provenance, sort_keys=True), created_at,
                 asset_signature, self.signer.key_id))
            self._audit(asset_id, owner_buddy_uid, "ASSET_REGISTERED",
                        details={"is_synthetic": bool(is_synthetic), "signing_key_id": self.signer.key_id})
        return asset_id

    def send_or_sell_license(self, *, asset_id: str, owner_buddy_uid: str,
                             grantee_buddy_uid: str, terms: LicenseTerms) -> LicenseRecord:
        self._verify_account(owner_buddy_uid)
        self._verify_account(grantee_buddy_uid)
        is_commercial = terms.tier in ("creator_monetized", "commercial_broadcast", "theatrical_film") or terms.price_cents > 0
        if is_commercial:
            if os.environ.get("COMMERCIAL_LICENSING_ENABLED", "false").strip().lower() != "true":
                raise PermissionError("BLOCKED: COMMERCIAL_LICENSING_ENABLED is false.")
            if self.commercial_identity_verifier is None:
                raise PermissionError("BLOCKED: commercial KYC verifier is not configured.")
            if not self.commercial_identity_verifier(owner_buddy_uid) or not self.commercial_identity_verifier(grantee_buddy_uid):
                raise PermissionError("BLOCKED: both license parties require commercial KYC clearance.")
        if owner_buddy_uid == grantee_buddy_uid:
            raise ValueError("A two-party license requires distinct Buddy accounts.")
        if terms.tier not in VALID_TIERS or terms.tier == "synthetic_original":
            raise ValueError("Synthetic-original assets do not require a third-party license.")
        if not terms.purposes or not terms.channels or not terms.territory:
            raise ValueError("Purpose, channel, and territory scopes are mandatory.")
        if terms.expires_at <= time.time():
            raise ValueError("License must have a future expiry.")
        if not 0 <= terms.royalty_bps <= 10000 or terms.price_cents < 0:
            raise ValueError("Invalid royalty or price.")
        asset = self.conn.execute(
            "SELECT * FROM buddy_rights_assets WHERE asset_id=? AND owner_buddy_uid=? AND revoked_at IS NULL",
            (asset_id, owner_buddy_uid)).fetchone()
        if asset is None:
            raise PermissionError("BLOCKED: sender does not own an active asset.")
        if not self._verify_signature(self._asset_payload(asset), asset["asset_signature"]):
            raise PermissionError("BLOCKED: asset registration signature or key identity is invalid.")
        license_id, now = "lic_" + uuid.uuid4().hex, time.time()
        payload = {
            "license_id": license_id, "asset_id": asset_id,
            "asset_sha256": asset["asset_sha256"], "owner": owner_buddy_uid,
            "grantee": grantee_buddy_uid, "tier": terms.tier,
            "purposes": sorted(set(terms.purposes)), "channels": sorted(set(terms.channels)),
            "territory": terms.territory, "expires_at": terms.expires_at,
            "royalty_bps": terms.royalty_bps, "price_cents": terms.price_cents,
            "attribution_required": terms.attribution_required,
            "allow_sublicensing": terms.allow_sublicensing,
            "transformations": sorted(set(terms.allowed_transformations)),
            "synthetic_disclosure_required": terms.synthetic_disclosure_required,
            "signing_key_id": self.signer.key_id,
            "created_at": now,
        }
        signature = self._sign(payload)
        with self.conn:
            self.conn.execute("""INSERT INTO buddy_asset_licenses
                (license_id,asset_id,owner_buddy_uid,grantee_buddy_uid,tier,purposes_json,
                 channels_json,territory,expires_at,royalty_bps,price_cents,attribution_required,
                 allow_sublicensing,transformations_json,synthetic_disclosure_required,status,
                 created_at,accepted_at,signature,signing_key_id)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (license_id, asset_id, owner_buddy_uid, grantee_buddy_uid, terms.tier,
                 json.dumps(payload["purposes"]), json.dumps(payload["channels"]), terms.territory,
                 terms.expires_at, terms.royalty_bps, terms.price_cents,
                 int(terms.attribution_required), int(terms.allow_sublicensing),
                 json.dumps(payload["transformations"]), int(terms.synthetic_disclosure_required),
                 "PENDING_ACCEPTANCE", now, None, signature, self.signer.key_id))
            self._audit(asset_id, owner_buddy_uid, "LICENSE_OFFERED", license_id,
                        {"tier": terms.tier, "grantee": grantee_buddy_uid})
        return LicenseRecord(license_id, asset_id, owner_buddy_uid, grantee_buddy_uid,
                             "PENDING_ACCEPTANCE", signature, self.signer.key_id)

    def _asset_payload(self, row: sqlite3.Row) -> dict:
        return {
            "asset_id": row["asset_id"], "owner_buddy_uid": row["owner_buddy_uid"],
            "asset_type": row["asset_type"], "asset_sha256": row["asset_sha256"],
            "is_synthetic": bool(row["is_synthetic"]),
            "provenance": json.loads(row["provenance_json"]),
            "created_at": row["created_at"], "signing_key_id": row["signing_key_id"],
        }

    def _license_payload(self, row: sqlite3.Row) -> dict:
        asset = self.conn.execute("SELECT asset_sha256 FROM buddy_rights_assets WHERE asset_id=?",
                                  (row["asset_id"],)).fetchone()
        return {
            "license_id": row["license_id"], "asset_id": row["asset_id"],
            "asset_sha256": asset["asset_sha256"], "owner": row["owner_buddy_uid"],
            "grantee": row["grantee_buddy_uid"], "tier": row["tier"],
            "purposes": json.loads(row["purposes_json"]), "channels": json.loads(row["channels_json"]),
            "territory": row["territory"], "expires_at": row["expires_at"],
            "royalty_bps": row["royalty_bps"], "price_cents": row["price_cents"],
            "attribution_required": bool(row["attribution_required"]),
            "allow_sublicensing": bool(row["allow_sublicensing"]),
            "transformations": json.loads(row["transformations_json"]),
            "synthetic_disclosure_required": bool(row["synthetic_disclosure_required"]),
            "signing_key_id": row["signing_key_id"],
            "created_at": row["created_at"],
        }

    def accept_license(self, license_id: str, grantee_buddy_uid: str) -> None:
        self._verify_account(grantee_buddy_uid)
        row = self.conn.execute("SELECT * FROM buddy_asset_licenses WHERE license_id=?",
                                (license_id,)).fetchone()
        if row is None or row["grantee_buddy_uid"] != grantee_buddy_uid:
            raise PermissionError("BLOCKED: no offer for this Buddy account.")
        if row["status"] != "PENDING_ACCEPTANCE":
            raise PermissionError("BLOCKED: offer is not pending.")
        if row["expires_at"] <= time.time():
            raise PermissionError("BLOCKED: offer expired.")
        payload = self._license_payload(row)
        if not self._verify_signature(payload, row["signature"]):
            raise PermissionError("BLOCKED: license signature or terms were altered.")
        with self.conn:
            cur = self.conn.execute("""UPDATE buddy_asset_licenses SET status='ACTIVE',accepted_at=?
                WHERE license_id=? AND grantee_buddy_uid=? AND status='PENDING_ACCEPTANCE'""",
                (time.time(), license_id, grantee_buddy_uid))
            if cur.rowcount != 1:
                raise PermissionError("BLOCKED: offer was concurrently changed.")
            self._audit(row["asset_id"], grantee_buddy_uid, "LICENSE_ACCEPTED", license_id)

    def reject_license(self, license_id: str, grantee_buddy_uid: str) -> None:
        self._verify_account(grantee_buddy_uid)
        with self.conn:
            cur = self.conn.execute("""UPDATE buddy_asset_licenses SET status='REJECTED'
                WHERE license_id=? AND grantee_buddy_uid=? AND status='PENDING_ACCEPTANCE'""",
                (license_id, grantee_buddy_uid))
            if cur.rowcount != 1:
                raise PermissionError("BLOCKED: no pending offer for this Buddy account.")

    def revoke_license(self, license_id: str, actor_buddy_uid: str) -> None:
        self._verify_account(actor_buddy_uid)
        row = self.conn.execute("SELECT * FROM buddy_asset_licenses WHERE license_id=?",
                                (license_id,)).fetchone()
        if row is None or actor_buddy_uid not in (row["owner_buddy_uid"], row["grantee_buddy_uid"]):
            raise PermissionError("BLOCKED: only a license party may revoke it.")
        with self.conn:
            self.conn.execute("UPDATE buddy_asset_licenses SET status='REVOKED' WHERE license_id=?",
                              (license_id,))
            self._audit(row["asset_id"], actor_buddy_uid, "LICENSE_REVOKED", license_id)

    def assert_generation_authorized(self, *, requester_buddy_uid: str, asset_id: str,
                                     required_tier: LicenseTier, purpose: str,
                                     channel: str, territory: str,
                                     asset_sha256: str) -> dict:
        self._verify_account(requester_buddy_uid)
        if required_tier not in VALID_TIERS:
            raise PermissionError("BLOCKED: unknown license tier.")
        asset = self.conn.execute("SELECT * FROM buddy_rights_assets WHERE asset_id=?",
                                  (asset_id,)).fetchone()
        if asset is None or asset["revoked_at"] is not None:
            raise PermissionError("BLOCKED: unknown or revoked asset.")
        if not self._verify_signature(self._asset_payload(asset), asset["asset_signature"]):
            raise PermissionError("BLOCKED: asset registration signature or key identity is invalid.")
        if not hmac.compare_digest(asset["asset_sha256"], asset_sha256.lower()):
            raise PermissionError("BLOCKED: asset version/hash changed.")
        if asset["owner_buddy_uid"] == requester_buddy_uid:
            return {"authorized": True, "mode": "SELF_OWNED", "asset_id": asset_id}
        rows = self.conn.execute("""SELECT * FROM buddy_asset_licenses
            WHERE asset_id=? AND grantee_buddy_uid=? AND status='ACTIVE'""",
            (asset_id, requester_buddy_uid)).fetchall()
        for row in rows:
            payload = self._license_payload(row)
            if not self._verify_signature(payload, row["signature"]):
                continue
            if row["expires_at"] <= time.time():
                continue
            if TIER_RANK[row["tier"]] < TIER_RANK[required_tier]:
                continue
            if purpose not in json.loads(row["purposes_json"]):
                continue
            if channel not in json.loads(row["channels_json"]):
                continue
            if row["territory"] not in (territory, "WORLDWIDE"):
                continue
            return {"authorized": True, "mode": "LICENSED",
                    "license_id": row["license_id"], "tier": row["tier"],
                    "certificate_hash": row["signature"], "royalty_bps": row["royalty_bps"],
                    "attribution_required": bool(row["attribution_required"]),
                    "synthetic_disclosure_required": bool(row["synthetic_disclosure_required"])}
        raise PermissionError("BLOCKED: no valid accepted license covers this use.")
