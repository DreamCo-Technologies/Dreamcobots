"""Provider-neutral local-first catalog for auctions, events and trade shows."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

KINDS = {
    "auction",
    "event",
    "trade_show",
    "conference",
    "convention",
    "meetup",
    "community",
    "venue",
    "procurement",
}


def _text(value: Any, limit: int = 500) -> str:
    return " ".join(str(value or "").split())[:limit]


def _https(value: str) -> bool:
    if not isinstance(value, str) or not value or len(value) > 2048:
        return False
    if any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in value):
        return False
    try:
        parsed = urlparse(value)
        return (
            parsed.scheme == "https"
            and bool(parsed.hostname)
            and parsed.username is None
            and parsed.password is None
            and (parsed.port is None or parsed.port > 0)
        )
    except ValueError:
        return False


def _timestamp(value: str) -> str:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("timestamps must include a timezone")
    return parsed.astimezone(UTC).isoformat()


@dataclass(frozen=True)
class Opportunity:
    opportunity_id: str
    kind: str
    title: str
    source_name: str
    source_url: str
    summary: str = ""
    location: str = ""
    state_code: str = ""
    starts_at: str = ""
    ends_at: str = ""
    closes_at: str = ""
    price_cents: int | None = None
    currency: str = "USD"
    status: str = "discovered"
    retrieved_at: str = ""
    verified_at: str = ""
    source_record_id: str = ""
    dedupe_key: str = ""
    metadata: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_opportunity(raw: dict[str, Any]) -> Opportunity:
    if not isinstance(raw, dict):
        raise TypeError("opportunity must be an object")
    kind, title = _text(raw.get("kind"), 40).lower(), _text(raw.get("title"), 300)
    source_name, source_url = (
        _text(raw.get("source_name"), 160),
        _text(raw.get("source_url"), 2048),
    )
    if kind not in KINDS:
        raise ValueError("unsupported opportunity kind")
    if not title or not source_name or not _https(source_url):
        raise ValueError("title, source_name and an HTTPS source_url are required")
    price = raw.get("price_cents")
    if price is not None and (
        isinstance(price, bool) or not isinstance(price, int) or price < 0
    ):
        raise ValueError("price_cents must be a non-negative integer")
    state = _text(raw.get("state_code"), 2).upper()
    if state and len(state) != 2:
        raise ValueError("state_code must be a two-letter code")
    metadata = raw.get("metadata") or {}
    if not isinstance(metadata, dict):
        raise TypeError("metadata must be an object")
    retrieved = (
        _timestamp(_text(raw["retrieved_at"], 64))
        if raw.get("retrieved_at")
        else datetime.now(UTC).isoformat()
    )
    verified = (
        _timestamp(_text(raw["verified_at"], 64)) if raw.get("verified_at") else ""
    )
    starts = _timestamp(_text(raw["starts_at"], 64)) if raw.get("starts_at") else ""
    ends = _timestamp(_text(raw["ends_at"], 64)) if raw.get("ends_at") else ""
    closes = _timestamp(_text(raw["closes_at"], 64)) if raw.get("closes_at") else ""
    identity = (
        _text(raw.get("opportunity_id"), 160)
        or hashlib.sha256(
            (kind + "|" + source_url + "|" + title.lower()).encode()
        ).hexdigest()
    )
    dedupe = (
        _text(raw.get("dedupe_key"), 300)
        or hashlib.sha256(
            (kind + "|" + source_url.rstrip("/").lower()).encode()
        ).hexdigest()
    )
    return Opportunity(
        identity,
        kind,
        title,
        source_name,
        source_url,
        _text(raw.get("summary"), 4000),
        _text(raw.get("location"), 300),
        state,
        starts,
        ends,
        closes,
        price,
        _text(raw.get("currency") or "USD", 3).upper(),
        _text(raw.get("status") or "discovered", 40).lower(),
        retrieved,
        verified,
        _text(raw.get("source_record_id"), 160),
        dedupe,
        metadata,
    )


def score_opportunity(
    item: Opportunity, *, now: datetime | None = None
) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    score, reasons = 0, []
    if item.verified_at:
        score += 30
        reasons.append("publisher verification timestamp present")
    else:
        reasons.append("publisher verification still required")
    if item.closes_at:
        days = (datetime.fromisoformat(item.closes_at) - now).total_seconds() / 86400
        if 0 <= days <= 7:
            score += 15
            reasons.append("closing within seven days")
    if item.location:
        score += 10
        reasons.append("location supplied")
    if item.price_cents is not None:
        score += 5
        reasons.append("price supplied; market value not established")
    if item.status in {"cancelled", "closed", "withdrawn"}:
        score, reasons = 0, reasons + ["inactive listing"]
    return {"score": score, "reasons": reasons, "is_deal_verified": False}


class OpportunityCatalog:
    """SQLite local cache; search and analysis require no network access."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS opportunities (
              opportunity_id TEXT PRIMARY KEY, dedupe_key TEXT NOT NULL, kind TEXT NOT NULL,
              state_code TEXT NOT NULL, title TEXT NOT NULL, retrieved_at TEXT NOT NULL, payload TEXT NOT NULL)"""
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_opportunity_kind_state ON opportunities(kind,state_code)"
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_opportunity_dedupe ON opportunities(dedupe_key)"
            )

    def _connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def upsert(self, raw: dict[str, Any] | Opportunity) -> dict[str, Any]:
        source = raw.to_dict() if isinstance(raw, Opportunity) else raw
        if (
            isinstance(raw, Opportunity)
            and not source.get("dedupe_key")
            and source.get("opportunity_id")
        ):
            source["dedupe_key"] = "object:" + source["opportunity_id"]
        item = normalize_opportunity(source)
        with self._connect() as db:
            found = db.execute(
                "SELECT opportunity_id FROM opportunities WHERE dedupe_key=? ORDER BY retrieved_at DESC LIMIT 1",
                (item.dedupe_key,),
            ).fetchone()
            identity = found["opportunity_id"] if found else item.opportunity_id
            payload_data = item.to_dict()
            payload_data["opportunity_id"] = identity
            payload = json.dumps(payload_data, sort_keys=True, separators=(",", ":"))
            db.execute(
                """INSERT INTO opportunities VALUES(?,?,?,?,?,?,?)
              ON CONFLICT(opportunity_id) DO UPDATE SET dedupe_key=excluded.dedupe_key,
              kind=excluded.kind,state_code=excluded.state_code,title=excluded.title,
              retrieved_at=excluded.retrieved_at,payload=excluded.payload""",
                (
                    identity,
                    item.dedupe_key,
                    item.kind,
                    item.state_code,
                    item.title,
                    item.retrieved_at,
                    payload,
                ),
            )
        return {
            "opportunity_id": identity,
            "deduplicated": identity != item.opportunity_id,
            "status": "stored_locally",
        }

    def search(
        self,
        *,
        query: str = "",
        kinds: Iterable[str] = (),
        state_code: str = "",
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        if isinstance(limit, bool) or not 1 <= limit <= 500:
            raise ValueError("limit must be between 1 and 500")
        clauses, args = [], []
        if query.strip():
            clauses.append("(lower(title) LIKE ? OR lower(payload) LIKE ?)")
            term = "%" + query.strip().lower() + "%"
            args.extend([term, term])
        selected = sorted(set(kinds))
        if selected:
            if not set(selected).issubset(KINDS):
                raise ValueError("unsupported kind filter")
            clauses.append("kind IN (" + ",".join("?" for _ in selected) + ")")
            args.extend(selected)
        if state_code:
            clauses.append("state_code=?")
            args.append(state_code.upper())
        sql = (
            "SELECT payload FROM opportunities"
            + ((" WHERE " + " AND ".join(clauses)) if clauses else "")
            + " ORDER BY retrieved_at DESC LIMIT ?"
        )
        args.append(limit)
        with self._connect() as db:
            rows = db.execute(sql, args).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def count(self) -> int:
        with self._connect() as db:
            return int(db.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0])
