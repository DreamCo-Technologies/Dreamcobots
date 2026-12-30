"""Deterministic role-archetype matching; never implies a live vacancy."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "money_os/config/earning_roles.catalog.json"
STOP = {
    "a",
    "an",
    "and",
    "or",
    "the",
    "to",
    "for",
    "with",
    "of",
    "in",
    "on",
    "by",
    "from",
    "at",
    "is",
    "are",
    "my",
    "your",
    "business",
    "work",
    "service",
}
SYNONYMS = {
    "build": {"builder"},
    "builder": {"build"},
    "llm": {"ai", "agent", "automation"},
    "chatbot": {"ai", "agent", "automation"},
    "chatbots": {"ai", "agent", "automation"},
    "workflow": {"automation", "operations"},
    "workflows": {"automation", "operations"},
    "itinerary": {"travel", "trip", "guide"},
    "itineraries": {"travel", "trip", "guide"},
    "vacation": {"travel", "trip"},
    "airfare": {"flight", "travel", "fare"},
    "hotel": {"travel", "lodging"},
    "seo": {"search", "optimization"},
    "copywriting": {"copywriter", "writing"},
    "bookkeeping": {"bookkeeper", "accounting"},
    "qa": {"testing", "quality"},
    "shorts": {"video", "editing"},
    "podcast": {"audio", "editing"},
    "dog": {"pet", "care"},
    "babysitting": {"childcare", "child", "care"},
    "rideshare": {"driver", "transport"},
    "courier": {"delivery", "driver"},
    "grant": {"funding", "non_dilutive"},
    "grants": {"funding", "non_dilutive"},
    "freelance": {"contractor", "gig"},
    "consulting": {"consultant", "advisory"},
    "translation": {"translator", "localization"},
    "dubbing": {"voice", "localization"},
}


def _tokens(value: str) -> set[str]:
    value = (
        unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower()
    )
    raw = set(re.findall(r"[a-z0-9]+", value))
    expanded = set(raw)
    for token in raw:
        expanded.update(SYNONYMS.get(token, set()))
    return expanded - STOP


def load_catalog() -> list[dict[str, Any]]:
    payload = json.loads(CATALOG.read_text(encoding="utf-8"))
    return payload.get("roles", [])


def match_roles(
    title: str, description: str = "", *, limit: int = 5
) -> list[dict[str, Any]]:
    title = title if isinstance(title, str) else ""
    description = description if isinstance(description, str) else ""
    query_tokens = _tokens((title + " ") * 3 + description[:8000])
    if not query_tokens:
        return []
    matches = []
    for role in load_catalog():
        title_tokens = _tokens(role.get("title", ""))
        id_tokens = _tokens(role.get("role_id", "").replace("_", " "))
        capability_tokens = _tokens(" ".join(role.get("capability_refs", [])))
        category_tokens = _tokens(role.get("category", ""))
        weighted = {}
        for token in title_tokens:
            weighted[token] = 3.0
        for token in id_tokens:
            weighted[token] = max(weighted.get(token, 0), 2.0)
        for token in capability_tokens:
            weighted[token] = max(weighted.get(token, 0), 1.25)
        for token in category_tokens:
            weighted[token] = max(weighted.get(token, 0), 0.5)
        overlap = query_tokens.intersection(weighted)
        if not overlap:
            continue
        raw_score = sum(weighted[token] for token in overlap)
        maximum = sum(weighted.values()) or 1
        query_coverage = len(overlap) / len(query_tokens)
        score = min(1.0, (raw_score / maximum * 0.65) + (query_coverage * 0.35))
        if score < 0.12:
            continue
        matches.append(
            {
                "role_id": role["role_id"],
                "title": role["title"],
                "category": role["category"],
                "earning_model": role["earning_model"],
                "autonomy_class": role["autonomy_class"],
                "similarity": round(score, 3),
                "matched_terms": sorted(overlap),
                "availability_status": role["availability_status"],
                "revenue_status": role["revenue_status"],
            }
        )
    matches.sort(key=lambda item: (-item["similarity"], item["role_id"]))
    return matches[: max(1, min(10, int(limit)))]
