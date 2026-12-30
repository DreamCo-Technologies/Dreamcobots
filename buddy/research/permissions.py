"""Cryptographically scoped, expiring approvals for external web research."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from collections.abc import Iterable
from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass(frozen=True)
class ScopedResearchPermit:
    permit_id: str
    approved_by: str
    topics: tuple[str, ...]
    allowed_domains: tuple[str, ...]
    issued_at: int
    expires_at: int
    max_queries: int
    signature_hmac_sha256: str

    def unsigned_payload(self) -> dict:
        return {
            "permit_id": self.permit_id,
            "approved_by": self.approved_by,
            "topics": list(self.topics),
            "allowed_domains": list(self.allowed_domains),
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "max_queries": self.max_queries,
        }

    def verify(self, signing_key: str, *, now: int | None = None) -> bool:
        if not signing_key or self.expires_at <= (
            int(time.time()) if now is None else now
        ):
            return False
        if (
            self.issued_at > (int(time.time()) if now is None else now)
            or self.max_queries < 1
        ):
            return False
        payload = json.dumps(
            self.unsigned_payload(), sort_keys=True, separators=(",", ":")
        ).encode()
        expected = hmac.new(signing_key.encode(), payload, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, self.signature_hmac_sha256)

    def authorizes(self, query: str, *, now: int | None = None) -> bool:
        if not isinstance(query, str) or not query.strip() or len(query) > 500:
            return False
        normalized = query.casefold()
        return any(topic.casefold() in normalized for topic in self.topics)


def mint_research_permit(
    *,
    approved_by: str,
    topics: Iterable[str],
    allowed_domains: Iterable[str],
    signing_key: str,
    max_queries: int = 5,
    valid_minutes: int = 30,
    now: int | None = None,
) -> ScopedResearchPermit:
    current = int(time.time()) if now is None else now
    clean_topics = tuple(sorted({str(v).strip() for v in topics if str(v).strip()}))
    clean_domains = tuple(
        sorted(
            {
                str(v).strip().lower().lstrip(".")
                for v in allowed_domains
                if str(v).strip()
            }
        )
    )
    if (
        not approved_by.strip()
        or not clean_topics
        or not clean_domains
        or not signing_key
    ):
        raise ValueError(
            "Approver, topics, allowed domains, and signing key are required."
        )
    if not 1 <= max_queries <= 25 or not 1 <= valid_minutes <= 120:
        raise ValueError("Permit query count or lifetime is outside the allowed range.")
    for domain in clean_domains:
        if "/" in domain or ":" in domain or "." not in domain:
            raise ValueError("Allowed domains must be bare hostnames.")
    payload = {
        "permit_id": f"research-{current}-{hashlib.sha256((approved_by + str(current)).encode()).hexdigest()[:12]}",
        "approved_by": approved_by,
        "topics": list(clean_topics),
        "allowed_domains": list(clean_domains),
        "issued_at": current,
        "expires_at": current + valid_minutes * 60,
        "max_queries": max_queries,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    signature = hmac.new(signing_key.encode(), raw, hashlib.sha256).hexdigest()
    return ScopedResearchPermit(
        permit_id=payload["permit_id"],
        approved_by=approved_by,
        topics=clean_topics,
        allowed_domains=clean_domains,
        issued_at=current,
        expires_at=payload["expires_at"],
        max_queries=max_queries,
        signature_hmac_sha256=signature,
    )


def domain_allowed(url: str, allowed_domains: Iterable[str]) -> bool:
    try:
        parsed = urlparse(url)
        host = (parsed.hostname or "").casefold().rstrip(".")
    except ValueError:
        return False
    return (
        parsed.scheme == "https"
        and not parsed.username
        and not parsed.password
        and bool(host)
        and any(host == d or host.endswith("." + d) for d in allowed_domains)
    )
