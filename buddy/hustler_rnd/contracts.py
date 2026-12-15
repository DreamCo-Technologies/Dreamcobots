"""Typed, side-effect-free contracts shared by Buddy Hustler & R&D agents."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from hashlib import sha256
import json
import math
from datetime import datetime
from typing import Any
from urllib.parse import parse_qsl, urlparse
from uuid import uuid4


class Mode(str, Enum):
    AUTONOMOUS_REVENUE = "autonomous_revenue"
    RND_INVENTION = "rnd_invention"


class WorkStatus(str, Enum):
    DISCOVERED = "DISCOVERED"
    NEEDS_EVIDENCE = "NEEDS_EVIDENCE"
    READY_FOR_REVIEW = "READY_FOR_REVIEW"
    APPROVED = "APPROVED"
    BLOCKED = "BLOCKED"


def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def stable_digest(value: Any) -> str:
    return sha256(canonical_json(value)).hexdigest()


@dataclass(frozen=True)
class EvidenceRef:
    source_id: str
    record_id: str
    url: str
    retrieved_at: str
    content_sha256: str
    rights_status: str = "REVIEW_REQUIRED"

    def validate(self) -> None:
        for name in ("source_id", "record_id", "url", "retrieved_at", "content_sha256", "rights_status"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip() or value != value.strip():
                raise ValueError(f"evidence {name} is required and must be trimmed")
        if self.rights_status not in {"REVIEW_REQUIRED", "VERIFIED", "APPROVED_FOR_RESEARCH",
                                      "APPROVED_FOR_COMMERCIAL_USE", "BLOCKED"}:
            raise ValueError("evidence rights_status is not a recognized authorization state")
        parsed = urlparse(self.url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("evidence URLs must be credential-free HTTPS URLs")
        sensitive_query_keys = {"api_key", "key", "token", "access_token", "secret", "password", "authorization"}
        if any(key.lower() in sensitive_query_keys for key, _ in parse_qsl(parsed.query, keep_blank_values=True)):
            raise ValueError("evidence URLs must not contain credential query parameters")
        if len(self.content_sha256) != 64 or any(ch not in "0123456789abcdef" for ch in self.content_sha256.lower()):
            raise ValueError("content_sha256 must be a 64-character hexadecimal digest")
        try:
            stamp = datetime.fromisoformat(self.retrieved_at.replace("Z", "+00:00"))
            if stamp.tzinfo is None or stamp.utcoffset() is None:
                raise ValueError
        except ValueError:
            raise ValueError("retrieved_at must be an ISO-8601 timestamp with timezone") from None


@dataclass
class Opportunity:
    title: str
    mode: Mode
    problem: str
    proposed_value: str
    evidence: list[EvidenceRef] = field(default_factory=list)
    demand_score: float = 0.0
    feasibility_score: float = 0.0
    novelty_score: float = 0.0
    confidence: float = 0.0
    status: WorkStatus = WorkStatus.DISCOVERED
    opportunity_id: str = field(default_factory=lambda: "opp-" + uuid4().hex)
    caveats: list[str] = field(default_factory=list)
    category: str = "general"
    controls: dict[str, Any] = field(default_factory=dict)
    economics: dict[str, Any] = field(default_factory=dict)
    budget_usd: float | None = 0.0
    findings: list[dict[str, Any]] = field(default_factory=list)

    def validate(self) -> None:
        if not isinstance(self.mode, Mode):
            raise ValueError("mode must be a Mode value")
        if not isinstance(self.status, WorkStatus):
            raise ValueError("status must be a WorkStatus value")
        for name in ("title", "problem", "proposed_value"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip() or len(value) > 2000:
                raise ValueError(f"{name} must be a non-empty string of at most 2000 characters")
        for name in ("demand_score", "feasibility_score", "novelty_score", "confidence"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)) or not 0 <= value <= 1:
                raise ValueError(f"{name} must be between 0 and 1")
        if len(self.evidence) > 100:
            raise ValueError("evidence limit exceeded")
        evidence_keys = set()
        for evidence_ref in self.evidence:
            if not isinstance(evidence_ref, EvidenceRef):
                raise ValueError("evidence entries must be EvidenceRef instances")
            evidence_ref.validate()
            key = (evidence_ref.source_id, evidence_ref.record_id)
            if key in evidence_keys:
                raise ValueError("duplicate source/record evidence references are not allowed")
            evidence_keys.add(key)
        if not isinstance(self.category, str) or not self.category.strip() or len(self.category) > 100:
            raise ValueError("category must be a non-empty string up to 100 characters")
        if not isinstance(self.controls, dict) or not isinstance(self.economics, dict):
            raise ValueError("controls and economics must be objects")
        try:
            canonical_json(self.controls)
            canonical_json(self.economics)
        except (TypeError, ValueError):
            raise ValueError("controls and economics must contain finite JSON-compatible values") from None
        if not isinstance(self.opportunity_id, str) or not self.opportunity_id.strip() or self.opportunity_id != self.opportunity_id.strip() or len(self.opportunity_id) > 128:
            raise ValueError("opportunity_id must be a non-empty string up to 128 characters")
        if not isinstance(self.caveats, list) or len(self.caveats) > 100 or any(
            not isinstance(item, str) or len(item) > 1000 for item in self.caveats
        ):
            raise ValueError("caveats must be a list of at most 100 bounded strings")
        if self.budget_usd is not None and (isinstance(self.budget_usd, bool) or not isinstance(self.budget_usd, (int, float)) or not math.isfinite(float(self.budget_usd)) or self.budget_usd < 0):
            raise ValueError("budget_usd must be null or a non-negative number")
        if not isinstance(self.findings, list) or len(self.findings) > 50:
            raise ValueError("findings must be a list of at most 50 items")
        if any(not isinstance(item, dict) for item in self.findings):
            raise ValueError("findings entries must be objects")
        try:
            canonical_json(self.findings)
        except (TypeError, ValueError):
            raise ValueError("findings must contain finite JSON-compatible values") from None

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        data = asdict(self)
        data["mode"] = self.mode.value
        data["status"] = self.status.value
        return data
