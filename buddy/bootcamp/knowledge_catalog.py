"""Fail-closed validation for DreamCo Bootcamp knowledge resource manifests.

This module validates catalog metadata only. It does not fetch source material,
copy copyrighted works, create datasets, or authorize model-weight training.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable
from urllib.parse import urlparse
import re

SCHEMA_VERSION = "dreamco.bootcamp_knowledge_resource.v1"
RIGHTS_ALLOWED_FOR_CONTENT = {"public_domain", "permissive_commercial", "permission_granted", "first_party"}
LEARNING_MODES = {"human", "ai", "human_ai"}
SOURCE_TYPES = {"textbook", "encyclopedia", "course", "documentation", "code_repository", "research", "video", "webpage", "user_document", "dataset"}
RIGHTS_STATUSES = {"unknown", "metadata_only", "public_domain", "permissive_commercial", "permission_granted", "first_party", "blocked"}
ACCESS_MODES = {"metadata_only", "link_only", "authorized_copy", "user_private"}
CONTENT_STATUSES = {"discovered", "rights_review", "authorized", "ingested", "summarized", "assessed", "archived", "revoked"}
SHA256_RE = re.compile(r"^[a-f0-9]{64}$")


@dataclass(frozen=True)
class CatalogFinding:
    resource_id: str
    code: str
    message: str


def _is_url(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return parsed.scheme in {"https", "http"} and bool(parsed.netloc)


def validate_resource(row: dict[str, Any]) -> list[CatalogFinding]:
    """Return all manifest findings; unknown rights always fail closed."""
    rid = str(row.get("resource_id", "<missing>"))
    findings: list[CatalogFinding] = []

    def require(condition: bool, code: str, message: str) -> None:
        if not condition:
            findings.append(CatalogFinding(rid, code, message))

    require(row.get("schema_version") == SCHEMA_VERSION, "schema_version", "Unsupported or missing schema version.")
    require(bool(str(row.get("title", "")).strip()), "title", "A non-empty title is required.")
    require(row.get("source_type") in SOURCE_TYPES, "source_type", "Unknown source type.")
    require(_is_url(row.get("canonical_url")), "canonical_url", "A canonical HTTP(S) URL is required.")
    require(bool(str(row.get("language", "")).strip()), "language", "A language identifier is required.")
    subjects = row.get("subjects")
    require(isinstance(subjects, list) and bool(subjects) and all(isinstance(x, str) and x.strip() for x in subjects), "subjects", "At least one non-empty subject is required.")
    targets = row.get("masterbot_targets")
    require(isinstance(targets, list) and all(type(x) is int and 1 <= x <= 65 for x in targets), "masterbot_targets", "Targets must be MasterBot IDs from 1 through 65.")
    rights = row.get("rights_status")
    require(rights in RIGHTS_STATUSES, "rights_status", "Unknown rights status.")
    access = row.get("access_mode")
    require(access in ACCESS_MODES, "access_mode", "Unknown access mode.")
    modes = row.get("learning_modes")
    require(isinstance(modes, list) and bool(modes) and set(modes).issubset(LEARNING_MODES), "learning_modes", "At least one supported learning mode is required.")
    status = row.get("content_status")
    require(status in CONTENT_STATUSES, "content_status", "Unknown content status.")

    if rights not in RIGHTS_ALLOWED_FOR_CONTENT:
        require(access in {"metadata_only", "link_only"}, "rights_access_block", "Unknown, metadata-only, or blocked rights permit metadata/link records only.")
        require(status not in {"authorized", "ingested", "summarized", "assessed"}, "rights_content_block", "Content processing is blocked until item-level rights are approved.")
        require(row.get("training_eligible") is not True, "rights_training_block", "Training eligibility cannot be true without approved item-level rights.")
    if rights in RIGHTS_ALLOWED_FOR_CONTENT and access in {"authorized_copy", "user_private"}:
        require(status in {"authorized", "ingested", "summarized", "assessed", "revoked"}, "authorization_status", "Authorized copies require an explicit authorized lifecycle state.")
    if row.get("privacy_scope") == "owner_private":
        require(row.get("revocable") is True, "private_revocation", "Owner-private learning records must be revocable.")
        require(access == "user_private", "private_access", "Owner-private resources must use user_private access.")
    if row.get("training_eligible") is True:
        require(rights in RIGHTS_ALLOWED_FOR_CONTENT, "training_rights", "Training requires item-level approved rights.")
        require(bool(str(row.get("license_id", "")).strip()) or rights in {"permission_granted", "first_party", "public_domain"}, "training_license", "Training requires a recorded license or explicit permission basis.")

    provenance = row.get("provenance")
    require(isinstance(provenance, dict), "provenance", "Provenance is required.")
    if isinstance(provenance, dict):
        require(bool(str(provenance.get("source_version", "")).strip()), "source_version", "Pin a source version, edition, or retrieval snapshot.")
        stamp = provenance.get("retrieved_at")
        try:
            datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
        except ValueError:
            findings.append(CatalogFinding(rid, "retrieved_at", "retrieved_at must be an ISO-8601 timestamp."))
        digest = provenance.get("content_sha256")
        if digest is not None:
            require(isinstance(digest, str) and bool(SHA256_RE.fullmatch(digest)), "content_sha256", "Content digest must be a lowercase SHA-256 hex value.")
    return findings


def validate_catalog(rows: Iterable[dict[str, Any]]) -> list[CatalogFinding]:
    """Validate a catalog and reject duplicate stable resource IDs."""
    findings: list[CatalogFinding] = []
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            findings.append(CatalogFinding("<unknown>", "row_type", "Each catalog entry must be an object."))
            continue
        rid = str(row.get("resource_id", "<missing>"))
        if rid in seen:
            findings.append(CatalogFinding(rid, "duplicate_resource_id", "Resource IDs must be unique."))
        seen.add(rid)
        findings.extend(validate_resource(row))
    return findings


def content_processing_allowed(row: dict[str, Any]) -> bool:
    """True only for item-level approved rights and a compatible access mode."""
    if row.get("rights_status") not in RIGHTS_ALLOWED_FOR_CONTENT:
        return False
    if row.get("access_mode") not in {"authorized_copy", "user_private"}:
        return False
    if row.get("content_status") not in {"authorized", "ingested", "summarized", "assessed"}:
        return False
    if row.get("privacy_scope") == "owner_private" and row.get("revocable") is not True:
        return False
    return True


def model_training_allowed(row: dict[str, Any]) -> bool:
    """Metadata/link access never authorizes weight training."""
    return content_processing_allowed(row) and row.get("training_eligible") is True
