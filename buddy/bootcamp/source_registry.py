"""User-selectable, rights-aware source registry for Bootcamp training.
The registry is provider-neutral and standard-library-only. Public access never grants training rights.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from enum import Enum
from hashlib import sha256
import re
from typing import Any, Iterable
from urllib.parse import urlparse

class SourceKind(str, Enum):
    BOOTCAMP = "dreamco_bootcamp"
    HUGGING_FACE = "hugging_face"
    GOOGLE = "google"
    WIKIPEDIA = "wikipedia"
    OTHER = "other"

class SourceUse(str, Enum):
    DISCOVERY_ONLY = "discovery_only"
    TRAINING_CANDIDATE = "training_candidate"
    TRAINING_APPROVED = "training_approved"
    BLOCKED = "blocked"

@dataclass(frozen=True)
class SourceRecord:
    source_id: str
    kind: SourceKind
    title: str
    uri: str
    license_id: str
    rights_basis: str
    commercial_use: bool
    redistribution_allowed: bool
    attribution_text: str = ""
    share_alike_required: bool = False
    permission_evidence: str = ""
    content_sha256: str = ""
    retrieved_at: str = ""
    owner_or_author: str = ""
    terms_reviewed_at: str = ""
    revision_id: str = ""
    access_gated: bool = False
    gated_access_approved: bool = False
    share_alike_review_evidence: str = ""
    user_selected: bool = True

@dataclass(frozen=True)
class PolicyDecision:
    source_id: str
    use: SourceUse
    reasons: tuple[str, ...]
    obligations: tuple[str, ...]
    def to_dict(self) -> dict[str, Any]:
        return {"source_id": self.source_id, "use": self.use.value,
                "reasons": list(self.reasons), "obligations": list(self.obligations)}

def _valid_http_uri(uri: str) -> bool:
    parsed = urlparse(str(uri or ""))
    return parsed.scheme == "https" and bool(parsed.netloc)


def _timestamp(value: str) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def _license_key(value: str) -> str:
    key = " ".join(str(value or "").strip().lower().replace("_", "-").split())
    aliases = {
        "cc by 4.0": "cc-by-4.0",
        "cc-by 4.0": "cc-by-4.0",
        "cc by-sa 4.0": "cc-by-sa-4.0",
        "cc-by-sa 4.0": "cc-by-sa-4.0",
        "cc by 3.0": "cc-by-3.0",
        "cc by-sa 3.0": "cc-by-sa-3.0",
        "cc by-nc 4.0": "cc-by-nc-4.0",
        "cc by-nc-sa 4.0": "cc-by-nc-sa-4.0",
        "cc by-nc 3.0": "cc-by-nc-3.0",
        "cc by-nc-sa 3.0": "cc-by-nc-sa-3.0",
        "public domain": "public-domain",
    }
    return aliases.get(key, key)


# Keep this commercial auto-eligibility set aligned with
# buddy/datasets/license_policy.py::ALLOWLIST. Share-alike and NC licenses
# remain candidates, never automatic DatasetHub training approvals.
COMMERCIAL_TRAINING_LICENSES = {
    "mit", "apache-2.0", "bsd-2-clause", "bsd-3-clause",
    "unlicense", "0bsd", "cc0-1.0", "cc-by-4.0", "cc-by-3.0",
}
NONCOMMERCIAL_TRAINING_LICENSES = {
    "cc-by-nc-4.0", "cc-by-nc-sa-4.0", "cc-by-nc-3.0", "cc-by-nc-sa-3.0",
}
SHARE_ALIKE_LICENSES = {
    "cc-by-sa-4.0", "cc-by-sa-3.0", "cc-by-nc-sa-4.0", "cc-by-nc-sa-3.0",
}

ATTRIBUTION_REQUIRED_LICENSES = {
    "mit", "apache-2.0", "bsd-2-clause", "bsd-3-clause", "isc",
    "cc-by-4.0", "cc-by-sa-4.0", "cc-by-3.0", "cc-by-sa-3.0",
    "cc-by-nc-4.0", "cc-by-nc-sa-4.0", "cc-by-nc-3.0", "cc-by-nc-sa-3.0",
}


def _evidence_reference(value: str) -> bool:
    value = str(value or "").strip()
    return _valid_http_uri(value) or any(
        value.startswith(prefix) and len(value) > len(prefix)
        for prefix in ("rights-review:", "dreamco-authorship:", "inbound-license:")
    )


def evaluate_source(record: SourceRecord, *, commercial_training: bool = True) -> PolicyDecision:
    """Fail closed; only allowlisted licenses and reviewed, revision-bound evidence qualify."""
    if not isinstance(commercial_training, bool):
        return PolicyDecision("", SourceUse.BLOCKED, ("invalid_training_use_flag",), ())
    source_id = str(record.source_id or "").strip()
    if not isinstance(record.source_id, str) or not source_id:
        return PolicyDecision("", SourceUse.BLOCKED, ("source_id_missing",), ())
    if not isinstance(record.kind, SourceKind):
        return PolicyDecision(source_id, SourceUse.BLOCKED, ("invalid_source_kind",), ())
    if not isinstance(record.user_selected, bool):
        return PolicyDecision(source_id, SourceUse.BLOCKED, ("invalid_user_selection_flag",), ())
    if not record.user_selected:
        return PolicyDecision(source_id, SourceUse.BLOCKED, ("source_not_selected_by_user",), ())
    if not _valid_http_uri(record.uri):
        return PolicyDecision(source_id, SourceUse.BLOCKED, ("invalid_https_source_uri",), ())
    if not isinstance(record.commercial_use, bool) or not isinstance(record.redistribution_allowed, bool):
        return PolicyDecision(source_id, SourceUse.BLOCKED, ("invalid_license_permission_flags",), ())
    if (not isinstance(record.access_gated, bool) or not isinstance(record.gated_access_approved, bool)
            or not isinstance(record.share_alike_required, bool)):
        return PolicyDecision(source_id, SourceUse.BLOCKED, ("invalid_access_or_share_alike_flags",), ())

    license_key = _license_key(record.license_id)
    first_party_proprietary = (
        record.kind is SourceKind.BOOTCAMP
        and license_key in {"proprietary", "all rights reserved", "dreamco-internal-owned"}
        and bool(str(record.owner_or_author or "").strip())
        and str(record.permission_evidence or "").strip().startswith(("dreamco-authorship:", "inbound-license:"))
    )
    if record.kind is SourceKind.GOOGLE:
        return PolicyDecision(record.source_id, SourceUse.DISCOVERY_ONLY,
            ("search_results_are_discovery_not_training_grants",
             "fetch_and_review_the_original_source_and_its_license"), ())
    if not first_party_proprietary:
        allowed = license_key in COMMERCIAL_TRAINING_LICENSES
        noncommercial_only = license_key in NONCOMMERCIAL_TRAINING_LICENSES
        share_alike = license_key in SHARE_ALIKE_LICENSES
        if not allowed and not share_alike and not (not commercial_training and noncommercial_only):
            return PolicyDecision(record.source_id, SourceUse.BLOCKED,
                                  ("license_not_permitted_for_selected_training_use",), ())
    if commercial_training and (license_key in NONCOMMERCIAL_TRAINING_LICENSES or not record.commercial_use):
        return PolicyDecision(record.source_id, SourceUse.BLOCKED,
                              ("commercial_training_not_permitted_by_recorded_rights",), ())

    reasons: list[str] = []
    obligations: list[str] = []
    if not str(record.title or "").strip():
        reasons.append("missing_title")
    if not str(record.rights_basis or "").strip():
        reasons.append("missing_rights_basis")
    if license_key in ATTRIBUTION_REQUIRED_LICENSES and not str(record.attribution_text or "").strip():
        reasons.append("required_license_attribution_or_notice_missing")
    if not _evidence_reference(record.permission_evidence):
        reasons.append("missing_verifiable_permission_evidence_reference")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", str(record.content_sha256 or "")):
        reasons.append("missing_or_invalid_content_sha256")
    retrieved = _timestamp(record.retrieved_at)
    reviewed = _timestamp(record.terms_reviewed_at)
    now = datetime.now(timezone.utc)
    if retrieved is None or retrieved > now + timedelta(minutes=5):
        reasons.append("missing_or_invalid_retrieval_timestamp")
    if reviewed is None or reviewed > now + timedelta(minutes=5):
        reasons.append("source_terms_not_reviewed_with_valid_timestamp")
    elif reviewed < now - timedelta(days=365):
        reasons.append("source_terms_review_is_stale")
    if commercial_training and not record.commercial_use:
        reasons.append("commercial_training_not_permitted")
    if reasons:
        return PolicyDecision(record.source_id, SourceUse.TRAINING_CANDIDATE, tuple(reasons), ())

    if first_party_proprietary:
        obligations.append("retain_dreamco_authorship_or_inbound_license_evidence")
    if license_key in ATTRIBUTION_REQUIRED_LICENSES:
        obligations.append("preserve_license_notices_and_required_attribution")
    if license_key in NONCOMMERCIAL_TRAINING_LICENSES:
        obligations.extend(("noncommercial_training_only",
            "do_not_use_in_commercial_models_or_commercial_releases"))
    if license_key in SHARE_ALIKE_LICENSES:
        if not record.share_alike_required:
            reasons.append("share_alike_obligation_not_recorded")
        if not str(record.share_alike_review_evidence or "").startswith("rights-review:"):
            reasons.append("share_alike_legal_review_missing")
        if reasons:
            return PolicyDecision(record.source_id, SourceUse.TRAINING_CANDIDATE, tuple(reasons), ())
        obligations.append("preserve_share_alike_obligations_for_adapted_material")
    if record.kind is SourceKind.WIKIPEDIA:
        if license_key not in {"cc-by-sa-4.0", "cc-by-sa-3.0"}:
            return PolicyDecision(record.source_id, SourceUse.BLOCKED,
                                  ("wikipedia_content_requires_cc_by_sa_terms",), ())
        if not str(record.attribution_text or "").strip():
            reasons.append("wikipedia_attribution_missing")
        if not str(record.revision_id or "").strip():
            reasons.append("wikipedia_revision_id_missing")
        if reasons:
            return PolicyDecision(record.source_id, SourceUse.TRAINING_CANDIDATE, tuple(reasons), ())
        obligations.extend(("retain_author_and_source_attribution",
            "preserve_cc_by_sa_share_alike_obligations_for_adapted_material",
            "record_article_revision_and_license_version"))
    if record.kind is SourceKind.HUGGING_FACE:
        if not re.fullmatch(r"[0-9a-fA-F]{40}", str(record.revision_id or "")):
            reasons.append("hugging_face_exact_revision_sha_missing")
        if record.access_gated and not record.gated_access_approved:
            reasons.append("hugging_face_gated_access_not_approved")
        if reasons:
            return PolicyDecision(record.source_id, SourceUse.TRAINING_CANDIDATE, tuple(reasons), ())
        obligations.extend(("verify_license_for_each_dataset_or_model_revision_not_the_platform",
            "record_dataset_card_model_card_revision_and_any_gated_access_terms"))
    if record.kind is SourceKind.BOOTCAMP:
        obligations.append("verify_dreamco_authorship_or_documented_inbound_license")
    if license_key in SHARE_ALIKE_LICENSES:
        return PolicyDecision(record.source_id, SourceUse.TRAINING_CANDIDATE,
            ("share_alike_license_requires_separate_dataset_policy_approval",), tuple(obligations))
    if license_key in NONCOMMERCIAL_TRAINING_LICENSES:
        return PolicyDecision(record.source_id, SourceUse.TRAINING_CANDIDATE,
            ("noncommercial_license_not_auto_eligible_for_shared_bootcamp_training",), tuple(obligations))
    if record.kind is SourceKind.OTHER:
        obligations.append("retain_original_publisher_license_and_permission_evidence")
    if not record.redistribution_allowed:
        obligations.append("training_use_only_do_not_redistribute_source_material")
    return PolicyDecision(record.source_id, SourceUse.TRAINING_APPROVED,
        ("explicit_allowlisted_rights_evidence_and_required_metadata_present",), tuple(obligations))

def build_source_plan(records: Iterable[SourceRecord], *, commercial_training: bool = True) -> dict[str, Any]:
    """Create an auditable plan; it does not download data or start training."""
    decisions = [evaluate_source(item, commercial_training=commercial_training) for item in records]
    ids = [item.source_id for item in decisions]
    if any(not isinstance(source_id, str) or not source_id.strip() for source_id in ids):
        raise ValueError("source_id values must be non-empty strings")
    if len(ids) != len(set(ids)):
        raise ValueError("source_id values must be unique")
    return {"schema": "dreamco.bootcamp.source_plan.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "provider_independence": "providers_are_optional; local_execution_is_canonical",
        "source_count": len(decisions),
        "approved_for_training": sum(x.use is SourceUse.TRAINING_APPROVED for x in decisions),
        "discovery_only": sum(x.use is SourceUse.DISCOVERY_ONLY for x in decisions),
        "blocked_or_candidate": sum(x.use in {SourceUse.BLOCKED, SourceUse.TRAINING_CANDIDATE} for x in decisions),
        "decisions": [x.to_dict() for x in decisions], "training_started": False}

def verify_content_hash(content: bytes, expected_sha256: str) -> bool:
    return sha256(content).hexdigest().lower() == expected_sha256.strip().lower()
