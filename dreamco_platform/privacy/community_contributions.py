"""Consent-gated local staging for user-selected open-source contributions.

This ledger never uploads or publishes data. Publication is a separate,
authorized operation after owner confirmation and independent human review.
"""
from __future__ import annotations
import hashlib
import json
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ALLOWED_LICENSES = {"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "MIT", "Apache-2.0", "ODbL-1.0"}
ALLOWED_CONTENT_FORMS = {"aggregate_pattern", "verified_procedure", "public_dataset", "open_source_tool"}
CONSENT_POLICY_VERSION = "buddy-community-sharing-v1"
BLOCKED_KEYS = {
    "user_id", "owner_id", "account_id", "conversation_id", "email", "phone",
    "address", "street_address", "ip_address", "device_id", "access_token",
    "refresh_token", "password", "secret", "api_key", "credential",
    "government_id", "date_of_birth", "child_name",
}
EMAIL_RE = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
SECRET_RE = re.compile(r"(?i)\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b")
PHONE_RE = re.compile(r"(?<!\w)(?:\+?1[ .-]?)?(?:\(?\d{3}\)?[ .-]?)\d{3}[ .-]?\d{4}(?!\w)")


class CommunityContributionError(ValueError):
    """Raised when consent, rights, or privacy requirements are not met."""


@dataclass(frozen=True)
class CommunityContributionRequest:
    owner_user_id: str
    source_id: str
    encrypted_payload_reference: str
    content_form: str
    title: str
    payload: dict[str, Any]
    license_id: str
    explicit_opt_in: bool
    community_consent_receipt_reference: str
    cross_user_sharing_opt_in: bool
    cross_user_consent_receipt_reference: str
    source_rights_verified: bool
    rights_evidence_reference: str
    provenance_reference: str
    privacy_review_passed: bool
    contains_sensitive_data: bool = False
    contains_third_party_personal_data: bool = False
    contains_minor_data: bool = False
    contains_credentials: bool = False
    raw_transcript: bool = False
    cohort_size: int = 0


def _scan(value: Any, path: str = "$") -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = re.sub(r"[^a-z0-9]+", "_", str(key).lower()).strip("_")
            if normalized in BLOCKED_KEYS or any(x in normalized for x in ("password", "credential", "access_token", "secret")):
                raise CommunityContributionError(f"Prohibited personal or secret field at {path}.{key}.")
            _scan(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _scan(child, f"{path}[{index}]")
    elif isinstance(value, str):
        if EMAIL_RE.search(value):
            raise CommunityContributionError(f"Possible email address detected at {path}.")
        if SECRET_RE.search(value):
            raise CommunityContributionError(f"Possible credential detected at {path}.")
        if PHONE_RE.search(value):
            raise CommunityContributionError(f"Possible phone number detected at {path}.")


def _valid_ref(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9_.:/-]{2,127}", value or ""))


def _canonical_payload(payload: dict[str, Any]) -> tuple[str, str]:
    if not isinstance(payload, dict) or not payload:
        raise CommunityContributionError("A non-empty structured payload is required.")
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    if len(encoded.encode("utf-8")) > 1_000_000:
        raise CommunityContributionError("Contribution payload exceeds the 1 MB staging limit.")
    _scan(payload)
    return encoded, hashlib.sha256(encoded.encode("utf-8")).hexdigest()


class CommunityContributionLedger:
    """Owner-scoped SQLite ledger for locally staged contribution packages."""

    def __init__(self, database_path: str | Path):
        self.path = Path(database_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS community_contributions (
                contribution_id TEXT PRIMARY KEY,
                owner_user_id TEXT NOT NULL,
                source_id TEXT NOT NULL,
                content_form TEXT NOT NULL,
                title TEXT NOT NULL,
                payload_reference_fingerprint TEXT NOT NULL,
                payload_sha256 TEXT NOT NULL,
                license_id TEXT NOT NULL,
                community_consent_fingerprint TEXT NOT NULL,
                cross_user_consent_fingerprint TEXT NOT NULL,
                consent_policy_version TEXT NOT NULL,
                provenance_fingerprint TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at REAL NOT NULL,
                reviewed_at REAL,
                reviewer_reference TEXT,
                publication_receipt TEXT,
                revoked_at REAL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_community_owner ON community_contributions(owner_user_id, created_at)")

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def prepare(self, request: CommunityContributionRequest) -> dict[str, Any]:
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{2,80}", request.owner_user_id or ""):
            raise CommunityContributionError("A valid owner scope is required.")
        if not re.fullmatch(r"[a-z][a-z0-9-]{2,63}", request.source_id or ""):
            raise CommunityContributionError("A stable source identifier is required.")
        if not request.encrypted_payload_reference.startswith("vault://") or not _valid_ref(request.encrypted_payload_reference):
            raise CommunityContributionError("Contribution content must remain in the user's encrypted vault.")
        if not request.explicit_opt_in:
            raise CommunityContributionError("Explicit opt-in to stage this contribution for community review is required.")
        if not request.cross_user_sharing_opt_in:
            raise CommunityContributionError("Cross-user community sharing must be separately enabled.")
        if (not _valid_ref(request.community_consent_receipt_reference)
                or not _valid_ref(request.cross_user_consent_receipt_reference)
                or request.community_consent_receipt_reference == request.cross_user_consent_receipt_reference):
            raise CommunityContributionError("Separate, distinct consent receipt references are required for community publication and cross-user sharing.")
        if request.content_form not in ALLOWED_CONTENT_FORMS:
            raise CommunityContributionError("This content form is not approved for community contribution.")
        if request.license_id not in ALLOWED_LICENSES:
            raise CommunityContributionError("Choose an approved, explicit open license.")
        if not request.source_rights_verified or not _valid_ref(request.rights_evidence_reference):
            raise CommunityContributionError("Verified source rights and an evidence reference are required.")
        if not _valid_ref(request.provenance_reference):
            raise CommunityContributionError("A provenance evidence reference is required.")
        if not request.privacy_review_passed:
            raise CommunityContributionError("A privacy review must pass before staging.")
        if any((request.contains_sensitive_data, request.contains_third_party_personal_data,
                request.contains_minor_data, request.contains_credentials, request.raw_transcript)):
            raise CommunityContributionError("Sensitive, third-party personal, minor, credential, or raw transcript data cannot be contributed.")
        if request.content_form == "aggregate_pattern" and request.cohort_size < 20:
            raise CommunityContributionError("Aggregate patterns require a minimum cohort of 20.")
        _, payload_hash = _canonical_payload(request.payload)
        if len(request.title.strip()) < 3 or len(request.title) > 160:
            raise CommunityContributionError("Contribution title must contain 3–160 characters.")
        if EMAIL_RE.search(request.title) or SECRET_RE.search(request.title) or PHONE_RE.search(request.title):
            raise CommunityContributionError("Contribution title contains possible personal or secret data.")
        contribution_id = f"community-{uuid.uuid4().hex}"
        payload_reference_fingerprint = hashlib.sha256(request.encrypted_payload_reference.encode("utf-8")).hexdigest()
        provenance_hash = hashlib.sha256(request.provenance_reference.encode("utf-8")).hexdigest()
        community_consent_hash = hashlib.sha256(request.community_consent_receipt_reference.encode("utf-8")).hexdigest()
        cross_user_consent_hash = hashlib.sha256(request.cross_user_consent_receipt_reference.encode("utf-8")).hexdigest()
        with self._connect() as db:
            db.execute("""INSERT INTO community_contributions
                (contribution_id, owner_user_id, source_id, content_form, title, payload_reference_fingerprint,
                 payload_sha256, license_id, community_consent_fingerprint, cross_user_consent_fingerprint,
                 consent_policy_version, provenance_fingerprint, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING_REVIEW', ?)""",
                (contribution_id, request.owner_user_id, request.source_id, request.content_form,
                 request.title.strip(), payload_reference_fingerprint, payload_hash, request.license_id,
                 community_consent_hash, cross_user_consent_hash, CONSENT_POLICY_VERSION,
                 provenance_hash, time.time()))
        return {"schema": "dreamco.community_contribution_receipt.v1",
                "contribution_id": contribution_id, "status": "PENDING_REVIEW",
                "payload_sha256": payload_hash, "license_id": request.license_id,
                "consent_policy_version": CONSENT_POLICY_VERSION,
                "network_transfer_performed": False, "public_release_performed": False}

    def approve(self, contribution_id: str, *, reviewer_reference: str, human_review_passed: bool) -> dict[str, Any]:
        if not human_review_passed or not _valid_ref(reviewer_reference):
            raise CommunityContributionError("A passing human review and reviewer evidence reference are required.")
        with self._connect() as db:
            result = db.execute("""UPDATE community_contributions
                SET status='REVIEWED', reviewed_at=?, reviewer_reference=?
                WHERE contribution_id=? AND status='PENDING_REVIEW' AND revoked_at IS NULL""",
                (time.time(), reviewer_reference, contribution_id))
            if result.rowcount != 1:
                raise CommunityContributionError("Only an active pending contribution can be approved.")
        return {"contribution_id": contribution_id, "status": "REVIEWED", "published": False}

    def preview_package(self, contribution_id: str, *, owner_user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self._connect() as db:
            row = db.execute("""SELECT * FROM community_contributions
                WHERE contribution_id=? AND owner_user_id=? AND status='REVIEWED' AND revoked_at IS NULL""",
                (contribution_id, owner_user_id)).fetchone()
        if row is None:
            raise CommunityContributionError("An owner-scoped, reviewed, active contribution is required.")
        _, payload_hash = _canonical_payload(payload)
        if payload_hash != row["payload_sha256"]:
            raise CommunityContributionError("Preview content does not match the staged encrypted-vault content hash.")
        return {"schema": "dreamco.open_source_community_preview.v1",
                "contribution_id": row["contribution_id"], "content_form": row["content_form"],
                "title": row["title"], "license": row["license_id"], "payload": payload,
                "payload_sha256": row["payload_sha256"],
                "publication_requires_separate_confirmation": True,
                "network_transfer_performed": False}

    def confirm_publication(self, contribution_id: str, *, owner_user_id: str,
                            confirmed_payload_sha256: str, explicit_confirmation: bool) -> dict[str, Any]:
        if not explicit_confirmation:
            raise CommunityContributionError("The owner must explicitly confirm publication after reviewing the exact preview.")
        with self._connect() as db:
            row = db.execute("""SELECT payload_sha256 FROM community_contributions
                WHERE contribution_id=? AND owner_user_id=? AND status='REVIEWED' AND revoked_at IS NULL""",
                (contribution_id, owner_user_id)).fetchone()
            if row is None or row["payload_sha256"] != confirmed_payload_sha256:
                raise CommunityContributionError("The preview hash does not match an active reviewed contribution owned by this user.")
            db.execute("""UPDATE community_contributions SET status='APPROVED'
                WHERE contribution_id=? AND owner_user_id=? AND status='REVIEWED' AND revoked_at IS NULL""",
                (contribution_id, owner_user_id))
        return {"contribution_id": contribution_id, "status": "APPROVED",
                "confirmed_payload_sha256": confirmed_payload_sha256, "published": False}

    def export_package(self, contribution_id: str, *, owner_user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self._connect() as db:
            row = db.execute("""SELECT * FROM community_contributions
                WHERE contribution_id=? AND owner_user_id=? AND status='APPROVED' AND revoked_at IS NULL""",
                (contribution_id, owner_user_id)).fetchone()
        if row is None:
            raise CommunityContributionError("An owner-scoped, approved, active contribution is required.")
        _, payload_hash = _canonical_payload(payload)
        if payload_hash != row["payload_sha256"]:
            raise CommunityContributionError("Export content does not match the staged encrypted-vault content hash.")
        return {"schema": "dreamco.open_source_community_package.v1",
                "contribution_id": row["contribution_id"], "content_form": row["content_form"],
                "title": row["title"], "license": row["license_id"], "payload": payload,
                "payload_sha256": row["payload_sha256"],
                "provenance_fingerprint": row["provenance_fingerprint"],
                "owner_identity_included": False, "private_source_reference_included": False,
                "publication_requires_separate_action": True}

    def record_publication(self, contribution_id: str, *, publication_receipt: str) -> dict[str, Any]:
        if not _valid_ref(publication_receipt):
            raise CommunityContributionError("A verifiable publication receipt is required.")
        with self._connect() as db:
            result = db.execute("""UPDATE community_contributions SET status='PUBLISHED', publication_receipt=?
                WHERE contribution_id=? AND status='APPROVED' AND revoked_at IS NULL""",
                (publication_receipt, contribution_id))
            if result.rowcount != 1:
                raise CommunityContributionError("Only an approved active contribution can be marked published.")
        return {"contribution_id": contribution_id, "status": "PUBLISHED",
                "publication_receipt": publication_receipt}

    def revoke(self, contribution_id: str, *, owner_user_id: str) -> dict[str, Any]:
        with self._connect() as db:
            row = db.execute("SELECT status FROM community_contributions WHERE contribution_id=? AND owner_user_id=?",
                             (contribution_id, owner_user_id)).fetchone()
            if row is None:
                raise CommunityContributionError("Contribution not found for this owner.")
            db.execute("""UPDATE community_contributions SET status='REVOKED', revoked_at=?
                WHERE contribution_id=? AND owner_user_id=?""",
                (time.time(), contribution_id, owner_user_id))
        published = row["status"] == "PUBLISHED"
        return {"contribution_id": contribution_id, "status": "REVOKED",
                "future_distribution_stopped": True,
                "external_takedown_request_required": published,
                "copies_already_downloaded_or_forked_may_persist": published}
