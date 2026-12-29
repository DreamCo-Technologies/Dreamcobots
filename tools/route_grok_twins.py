#!/usr/bin/env python3
"""Select a local Grok twin profile. Never authorize or invoke a provider."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TWINS = ROOT / "config" / "generated" / "grok-bot-twins.json"
OUT = ROOT / "config" / "generated" / "grok-twin-route.json"
MODEL = "xai/grok-best-available"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*", re.ASCII)
MAX_CATALOG_BYTES = 8 * 1024 * 1024
MAX_TWINS = 10_000
TRUTH = (
    "Local profile selection only. No provider call, execution authorization, "
    "new trained weights, or frontier parity evidence."
)


def valid_slug(value: object) -> bool:
    return (
        isinstance(value, str)
        and 0 < len(value) <= 140
        and SLUG.fullmatch(value) is not None
    )


def index_twins(doc: object) -> dict[str, dict]:
    if not isinstance(doc, dict) or doc.get("schema") != "dreamco.grok_bot_twins.v1":
        raise ValueError("invalid catalog schema")
    rows = doc.get("twins")
    if (
        not isinstance(rows, list)
        or not 0 < len(rows) <= MAX_TWINS
        or type(doc.get("twin_count")) is not int
        or doc["twin_count"] != len(rows)
    ):
        raise ValueError("invalid catalog count")
    index = {}
    for row in rows:
        if not isinstance(row, dict):
            raise TypeError("invalid catalog row")
        slug, alias = row.get("source_slug"), row.get("grok_slug")
        division = row.get("division")
        if (
            not valid_slug(slug)
            or not valid_slug(alias)
            or alias != f"grok-{slug}"
            or not isinstance(division, str)
            or not 0 < len(division) <= 120
            or not division.isprintable()
            or row.get("model_route") != MODEL
            or row.get("autonomy_ceiling") != "sandbox_execute"
            or row.get("live_money_outreach") is not False
            or row.get("canonical_counted") is not False
        ):
            raise ValueError("invalid or unsafe catalog row")
        if slug in index or alias in index:
            raise ValueError("ambiguous catalog alias")
        index[slug] = row
        index[alias] = row
    return index


def blocked(reason: str) -> dict:
    return {
        "ok": False,
        "reason": reason,
        "execution_authorized": False,
        "provider_called": False,
        "live_money_outreach": False,
    }


def select_route(slug: str, index: dict[str, dict]) -> dict:
    if not valid_slug(slug):
        return blocked("invalid_slug")
    if slug not in index:
        return blocked("no_twin")
    row = index[slug]
    return {
        "ok": True,
        "input": slug,
        "source_slug": row["source_slug"],
        "grok_slug": row["grok_slug"],
        "model_route": MODEL,
        "division": row["division"],
        "autonomy_ceiling": "sandbox_execute",
        "execution_authorized": False,
        "provider_called": False,
        "live_money_outreach": False,
    }


def route(slug: str, twins_doc: dict) -> dict:
    try:
        return select_route(slug, index_twins(twins_doc))
    except (TypeError, ValueError):
        return blocked("invalid_catalog")


def unique_keys(pairs: list[tuple[str, object]]) -> dict:
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate catalog key")
        obj[key] = value
    return obj


def load_twins() -> tuple[dict, str]:
    with TWINS.open("rb") as handle:
        raw = handle.read(MAX_CATALOG_BYTES + 1)
    if len(raw) > MAX_CATALOG_BYTES:
        raise ValueError("catalog too large")
    doc = json.loads(raw, object_pairs_hook=unique_keys)
    return doc, hashlib.sha256(raw).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slug", default="buddy-bot")
    args = parser.parse_args(argv)
    digest = None
    count = 0
    samples = []
    try:
        doc, digest = load_twins()
        index = index_twins(doc)
        result = select_route(args.slug, index)
        count = len(doc["twins"])
        samples = [select_route(row["source_slug"], index) for row in doc["twins"][:25]]
    except (OSError, TypeError, ValueError, RecursionError):
        result = blocked("invalid_or_unavailable_catalog")
    payload = {
        "schema": "dreamco.grok_twin_route.v1",
        "query": result,
        "sample_routes": samples if result["ok"] else [],
        "twin_count": count,
        "catalog_sha256": digest,
        "truth_boundary": TRUTH,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
