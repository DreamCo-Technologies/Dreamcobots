"""Offline lexical case discovery over user-supplied research material.

No network, filing, storage, legal conclusions or citation verification.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from urllib.parse import urlsplit

_STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "to",
        "was",
        "were",
        "with",
    ]
)


def _terms(value: str) -> set[str]:
    return set(re.findall(r"[^\W_]+", value.casefold())) - _STOP


def _text(value: str, field: str, maximum: int) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f"Invalid {field}")
    return value.strip()


@dataclass(frozen=True)
class CaseRecord:
    citation: str
    jurisdiction: str
    court: str
    decision_date: str
    procedural_posture: str
    source_url: str
    excerpt: str

    def __post_init__(self) -> None:
        for field, maximum in (
            ("citation", 300),
            ("jurisdiction", 200),
            ("court", 200),
            ("decision_date", 10),
            ("procedural_posture", 500),
            ("source_url", 1000),
            ("excerpt", 20000),
        ):
            _text(getattr(self, field), field, maximum)
        if date.fromisoformat(self.decision_date).isoformat() != self.decision_date:
            raise ValueError("Invalid decision date")
        parsed = urlsplit(self.source_url)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or any(ch.isspace() for ch in self.source_url)
        ):
            raise ValueError("Source locator must be a credential-free HTTPS URL")


def search_cases(
    query: str,
    records: Sequence[CaseRecord],
    *,
    jurisdiction: str | None = None,
    limit: int = 10,
) -> dict:
    """Return transparent search candidates, never a finding of precedent."""
    words = _terms(_text(query, "query", 2000))
    if not words:
        raise ValueError("Query must contain searchable terms")
    if type(limit) is not int or not 1 <= limit <= 50:
        raise ValueError("Limit must be between 1 and 50")
    if not isinstance(records, (tuple, list)) or len(records) > 1000:
        raise ValueError("Supply at most 1000 case records")
    scope = (
        _text(jurisdiction, "jurisdiction", 200).casefold()
        if jurisdiction is not None
        else None
    )
    candidates = []
    seen = set()
    for record in records:
        if not isinstance(record, CaseRecord):
            raise TypeError("Invalid case record")
        key = (
            record.jurisdiction.strip().casefold(),
            record.citation.strip().casefold(),
        )
        if key in seen:
            raise ValueError("Duplicate citation in jurisdiction")
        seen.add(key)
        if scope is not None and key[0] != scope:
            continue
        matched = words & _terms(record.excerpt + " " + record.procedural_posture)
        if not matched:
            continue
        candidates.append(
            {
                "citation": record.citation,
                "court": record.court,
                "jurisdiction": record.jurisdiction,
                "decision_date": record.decision_date,
                "procedural_posture": record.procedural_posture,
                "source_url_unverified": record.source_url,
                "supplied_excerpt": record.excerpt,
                "excerpt_sha256": hashlib.sha256(
                    record.excerpt.encode("utf-8")
                ).hexdigest(),
                "matched_terms": sorted(matched),
                "unmatched_query_terms": sorted(words - matched),
                "lexical_overlap": len(matched),
                "source_verified": False,
                "subsequent_treatment": "unknown",
                "precedential_authority": "not_assessed",
            }
        )
    candidates.sort(
        key=lambda row: (
            -row["lexical_overlap"],
            row["jurisdiction"].casefold(),
            row["citation"].casefold(),
        )
    )
    return {
        "status": "unverified_candidates" if candidates else "no_matching_candidates",
        "matches": candidates[:limit],
        "total_matches": len(candidates),
        "external_action_performed": False,
        "legal_conclusion": None,
        "attorney_review_required": True,
        "notice": (
            "Keyword overlap is not legal similarity, authority, or proof of relief. "
            "Check original opinions, adverse authority, subsequent treatment, "
            "jurisdiction, procedural posture, deadlines and facts with qualified counsel. "
            "No source, citation or current law has been independently verified."
        ),
    }
