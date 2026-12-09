"""Authorized, provenance-preserving ingestion boundary for Watchtower sources.

Adapters are injected by the host application. This module does not perform network
requests itself and never treats catalog presence as user consent or source verification.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from typing import Any, Callable, Iterable, Mapping
from urllib.parse import urlparse

from .opportunity_engine import OpportunityLedger, SUPPORTED_LANES


@dataclass(frozen=True)
class SourceDefinition:
    source_id: str
    lane: str
    title: str
    url: str
    authoritative: bool
    purpose: str


@dataclass(frozen=True)
class IngestionResult:
    source_id: str
    lane: str
    scanned: int
    accepted: int
    rejected: int
    duplicate: int
    receipt_ids: tuple[str, ...]
    status: str
    error: str | None = None


Adapter = Callable[[SourceDefinition], Iterable[Mapping[str, Any]]]


def _https_host(url: str) -> str:
    parsed = urlparse(url if isinstance(url, str) else "")
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Source and evidence URLs must be credential-free HTTPS URLs")
    return parsed.hostname.lower().rstrip(".")


class AuthorizedSourceIngestor:
    """Runs only explicitly authorized, registered adapters against curated sources."""

    def __init__(self, catalog: Mapping[str, Any], ledger: OpportunityLedger,
                 adapters: Mapping[str, Adapter] | None = None):
        if catalog.get("schema") != "dreamco.civic_opportunity_sources.v1":
            raise ValueError("Unsupported source catalog schema")
        self.ledger = ledger
        self.adapters = dict(adapters or {})
        self.sources: dict[str, SourceDefinition] = {}
        catalog_sources = catalog.get("sources")
        if not isinstance(catalog_sources, list):
            raise ValueError("Source catalog sources must be a list")
        for item in catalog_sources:
            if not isinstance(item, dict):
                raise ValueError("Each source definition must be an object")
            source_id = item.get("source_id")
            lane = item.get("lane")
            if not isinstance(source_id, str) or not source_id.strip() or source_id in self.sources:
                raise ValueError("Source IDs must be unique and non-empty")
            if lane not in SUPPORTED_LANES:
                raise ValueError(f"Unsupported Watchtower lane: {lane}")
            _https_host(item.get("url", ""))
            if not item.get("title") or not item.get("purpose"):
                raise ValueError("Source title and purpose are required")
            self.sources[source_id] = SourceDefinition(
                source_id=source_id, lane=lane, title=item["title"],
                url=item["url"], authoritative=item.get("authoritative") is True,
                purpose=item["purpose"],
            )

    def ingest(self, source_id: str, *, authorized_source_ids: set[str],
               now: datetime | None = None) -> IngestionResult:
        """Fetch and record one selected source. Selection alone never authorizes it."""
        if source_id not in self.sources:
            raise KeyError(f"Unknown source: {source_id}")
        source = self.sources[source_id]
        if source_id not in authorized_source_ids:
            return IngestionResult(source_id, source.lane, 0, 0, 0, 0, (), "not_authorized")
        adapter = self.adapters.get(source_id)
        if adapter is None:
            return IngestionResult(source_id, source.lane, 0, 0, 0, 0, (), "adapter_unavailable")

        checked_at = now or datetime.now(timezone.utc)
        if checked_at.tzinfo is None or checked_at.utcoffset() is None:
            raise ValueError("source check time must include a timezone")
        checked_at = checked_at.astimezone(timezone.utc).isoformat()
        source_host = _https_host(source.url)
        accepted = rejected = duplicate = scanned = 0
        receipts: list[str] = []
        try:
            for raw in adapter(source):
                scanned += 1
                try:
                    record = self._normalize_record(raw, source, source_host, checked_at)
                except (TypeError, ValueError, KeyError):
                    rejected += 1
                    continue
                identity = (record["source_id"], record["external_id"], record["evidence_url"], record["title"])
                prior = self.ledger.list_receipts(source.lane, limit=1000)
                if any((row["payload"]["payload"].get("source_id"),
                        row["payload"]["payload"].get("external_id"),
                        row["payload"]["payload"].get("evidence_url"),
                        row["payload"]["payload"].get("title")) == identity
                       for row in prior):
                    duplicate += 1
                    continue
                receipt = self.ledger.record_receipt(source.lane, record, record["source_checked_at"])
                receipts.append(receipt)
                accepted += 1
        except Exception:
            return IngestionResult(source_id, source.lane, scanned, accepted, rejected, duplicate,
                                   tuple(receipts), "adapter_failed",
                                   "Adapter raised an exception; details withheld.")
        return IngestionResult(
            source_id, source.lane, scanned, accepted, rejected, duplicate,
            tuple(receipts), "completed",
        )

    @staticmethod
    def _normalize_record(raw: Mapping[str, Any], source: SourceDefinition,
                          source_host: str, checked_at: str) -> dict[str, Any]:
        if not isinstance(raw, Mapping):
            raise TypeError("Adapter records must be mappings")
        title = raw.get("title")
        summary = raw.get("summary", "")
        evidence_url = raw.get("url", source.url)
        if not isinstance(title, str) or not title.strip() or len(title) > 300:
            raise ValueError("Record title is required and limited to 300 characters")
        if not isinstance(summary, str) or len(summary) > 5000:
            raise ValueError("Record summary must be text up to 5000 characters")
        evidence_host = _https_host(evidence_url)
        if evidence_host != source_host and not evidence_host.endswith("." + source_host):
            raise ValueError("Evidence URL host is outside the curated source domain")
        external_id = raw.get("external_id")
        if external_id is not None and (not isinstance(external_id, str) or len(external_id) > 200):
            raise ValueError("external_id must be a string up to 200 characters")
        payload = {
            "schema": "dreamco.watchtower.source_observation.v1",
            "source_id": source.source_id,
            "source_title": source.title,
            "source_url": source.url,
            "evidence_url": evidence_url,
            "source_checked_at": checked_at,
            "title": title.strip(),
            "summary": summary.strip(),
            "external_id": external_id,
            "authoritative_source": source.authoritative,
            "source_verified": False,
            "eligibility_determined": False,
            "award_or_income_guaranteed": False,
            "requires_human_review": True,
        }
        digest_input = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        payload["observation_sha256"] = hashlib.sha256(digest_input.encode("utf-8")).hexdigest()
        return payload
