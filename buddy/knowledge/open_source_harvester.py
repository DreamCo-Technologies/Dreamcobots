"""Metadata-only open-source catalog with a fail-closed license and rights gate."""

from __future__ import annotations

import hashlib
import json
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

REUSE_CANDIDATE_SPDX = frozenset(
    {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "Unlicense", "CC0-1.0"}
)
ATTRIBUTION_REVIEW_SPDX = frozenset({"CC-BY-4.0"})
REFERENCE_ONLY_SPDX = frozenset(
    {
        "GPL-2.0-only",
        "GPL-2.0-or-later",
        "GPL-3.0-only",
        "GPL-3.0-or-later",
        "AGPL-3.0-only",
        "AGPL-3.0-or-later",
        "LGPL-2.1-only",
        "LGPL-2.1-or-later",
        "LGPL-3.0-only",
        "LGPL-3.0-or-later",
        "CC-BY-SA-4.0",
        "MPL-2.0",
    }
)


@dataclass(frozen=True)
class OpenSourceResource:
    resource_id: str
    ecosystem: str
    name: str
    url: str
    spdx_license: str
    division: str
    summary: str
    capabilities: tuple[str, ...] = ()
    license_evidence_url: str = ""
    attribution: str = ""
    version_or_commit: str = ""
    content_sha256: str = ""
    license_evidence_verified: bool = False
    rights_review_passed: bool = False
    training_consent: bool = False


class OpenSourceKnowledgeVault:
    """Stores source metadata only; it never downloads or executes repository contents."""

    def __init__(
        self, vault_path: Path = Path("build/knowledge/open_source_vault.json")
    ):
        self.vault_path = Path(vault_path)
        self.entries: dict[str, dict[str, Any]] = {}

    @staticmethod
    def _https_url(value: str) -> bool:
        try:
            parsed = urlparse(value)
            return (
                parsed.scheme == "https"
                and bool(parsed.hostname)
                and not parsed.username
                and not parsed.password
            )
        except ValueError:
            return False

    def classify_license(self, spdx_license: str) -> tuple[str, bool]:
        license_id = spdx_license.strip()
        if license_id in REUSE_CANDIDATE_SPDX:
            return "permissive_reuse_candidate", True
        if license_id in ATTRIBUTION_REVIEW_SPDX:
            return "attribution_required_manual_review", False
        if license_id in REFERENCE_ONLY_SPDX:
            return "copyleft_reference_only_no_copy", False
        return "unverified_or_proprietary_blocked", False

    def ingest_resource(self, resource: OpenSourceResource) -> dict[str, Any]:
        if not self._https_url(resource.url) or not self._https_url(
            resource.license_evidence_url
        ):
            raise PermissionError(
                "Source and license evidence must use verified HTTPS URLs."
            )
        # Owner/name identifiers such as "github:example/repo" are allowed. Every
        # segment must start with a letter or digit, so "..", "//" and a leading
        # or trailing slash are rejected.
        if not 2 <= len(resource.resource_id) <= 120 or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.:-]*(?:/[A-Za-z0-9][A-Za-z0-9_.:-]*)*",
            resource.resource_id,
        ):
            raise ValueError("resource_id is invalid.")
        if (
            not resource.name.strip()
            or len(resource.summary) > 2000
            or len(resource.division) > 120
        ):
            raise ValueError(
                "Resource metadata is incomplete or exceeds supported bounds."
            )
        if any(
            not isinstance(value, str) or len(value) > 120
            for value in resource.capabilities
        ):
            raise ValueError("Capabilities must be short strings.")
        for flag_name, flag_value in (
            ("license_evidence_verified", resource.license_evidence_verified),
            ("rights_review_passed", resource.rights_review_passed),
            ("training_consent", resource.training_consent),
        ):
            if type(flag_value) is not bool:
                raise ValueError(
                    f"{flag_name} must be an explicit boolean attestation."
                )
        if resource.content_sha256 and not re.fullmatch(
            r"[A-Fa-f0-9]{64}", resource.content_sha256
        ):
            raise ValueError("content_sha256 must be a 64-character SHA-256 digest.")
        tier, candidate = self.classify_license(resource.spdx_license)
        if tier == "unverified_or_proprietary_blocked":
            raise PermissionError(
                f"Fail-closed license gate blocked {resource.name!r} ({resource.spdx_license!r})."
            )
        if (
            resource.spdx_license in ATTRIBUTION_REVIEW_SPDX
            and not resource.attribution.strip()
        ):
            raise PermissionError("Attribution text is required for this license.")
        training_eligible = bool(
            candidate
            and resource.license_evidence_verified
            and resource.rights_review_passed
            and resource.training_consent
        )
        record = {
            "resource_id": resource.resource_id,
            "ecosystem": resource.ecosystem.casefold(),
            "name": resource.name,
            "url": resource.url,
            "spdx_license": resource.spdx_license,
            "division": resource.division,
            "summary": resource.summary,
            "capabilities": list(resource.capabilities),
            "license_evidence_url": resource.license_evidence_url,
            "attribution": resource.attribution,
            "version_or_commit": resource.version_or_commit,
            "content_sha256": resource.content_sha256,
            "policy_tier": tier,
            "reuse_candidate": candidate,
            "training_eligible": training_eligible,
            "license_evidence_verified": resource.license_evidence_verified,
            "rights_review_passed": resource.rights_review_passed,
            "training_consent": resource.training_consent,
            "raw_source_content_stored": False,
            "source_code_executed": False,
            "indexed_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        record["metadata_sha256"] = hashlib.sha256(
            json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        self.entries[resource.resource_id] = record
        return record

    def query_knowledge(
        self, keyword: str, ecosystem: str | None = None, division: str | None = None
    ) -> list[dict[str, Any]]:
        term = keyword.casefold().strip()
        return [
            entry
            for entry in self.entries.values()
            if (not ecosystem or entry["ecosystem"] == ecosystem.casefold())
            and (not division or entry["division"] == division)
            and term
            in (
                entry["name"]
                + " "
                + entry["summary"]
                + " "
                + " ".join(entry["capabilities"])
            ).casefold()
        ]

    def save(self) -> Path:
        self.vault_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": "dreamco.open_source_metadata_vault.v1",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "total_indexed_resources": len(self.entries),
            "resources": self.entries,
        }
        # Atomic replacement prevents a partial JSON file if the process stops mid-write.
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=self.vault_path.parent, delete=False
        ) as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            temp_path = Path(handle.name)
        temp_path.replace(self.vault_path)
        return self.vault_path
