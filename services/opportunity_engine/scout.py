"""Read-only opportunity signal ingestion via explicitly supplied adapters.

Adapters must expose discover() and return source-backed records. No scraper,
credential, email, or external action is enabled implicitly by this module.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


def _http_url(value: Any) -> bool:
    try:
        parsed = urlparse(str(value))
        return (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and not parsed.username
            and not parsed.password
            and parsed.port in (None, 443)
        )
    except (TypeError, ValueError):
        return False


def scout_opportunities(
    adapters: Iterable[Any], *, detected_at: datetime | None = None
) -> list[dict[str, Any]]:
    """Collect and normalize signals; isolate adapter errors and never infer demand."""
    stamp = (detected_at or datetime.now(UTC)).astimezone(UTC).isoformat()
    results: list[dict[str, Any]] = []
    for adapter in adapters:
        source_id = str(getattr(adapter, "source_id", adapter.__class__.__name__))
        discover = getattr(adapter, "discover", None)
        if not callable(discover):
            continue
        try:
            records = discover()
            if not isinstance(records, (list, tuple)):
                continue
            for raw in records:
                if not isinstance(raw, dict) or not _http_url(
                    raw.get("source_evidence_url") or raw.get("url")
                ):
                    continue
                title = str(raw.get("title") or "").strip()
                if not title:
                    continue
                results.append(
                    {
                        "idea_id": str(
                            raw.get("idea_id")
                            or f"{source_id}:{raw.get('external_id') or raw.get('url')}"
                        ),
                        "title": title[:300],
                        "category": str(raw.get("category") or "unclassified"),
                        "source_evidence_url": raw.get("source_evidence_url")
                        or raw.get("url"),
                        "detected_at": stamp,
                        "signal_payload": raw,
                        "status": "signal",
                        "autonomy_level": "supervised",
                    }
                )
        except Exception:
            logger.warning("Skipped a source adapter that failed", exc_info=True)
            # A broken source must not suppress other independent source adapters.
            continue
    unique: dict[str, dict[str, Any]] = {}
    for item in results:
        unique[item["idea_id"]] = item
    return list(unique.values())
