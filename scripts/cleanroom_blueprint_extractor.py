#!/usr/bin/env python3
"""Convert reviewed facts into a clean-room blueprint without copying source prose."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_FIELDS = {"source_text", "transcript", "raw_passage", "source_code", "slides", "full_document"}


def extract(payload: dict[str, Any]) -> dict[str, Any]:
    forbidden = FORBIDDEN_FIELDS.intersection(payload)
    if forbidden:
        raise ValueError("raw source content fields are prohibited in the fact-blueprint input: " + ", ".join(sorted(forbidden)))
    if not payload.get("source_id"):
        raise ValueError("source_id is required")
    if payload.get("rights_policy") not in {"FACT_EXTRACTION_ONLY", "PUBLIC_DOMAIN_FACTS", "PERMISSIVE_COMMERCIAL"}:
        raise ValueError("source policy does not permit fact-blueprint extraction")
    if payload.get("human_fact_review") != "APPROVED" or not payload.get("source_revision") or not payload.get("rights_evidence_ref"):
        raise ValueError("human-reviewed facts, immutable source revision, and rights evidence are required")
    facts = payload.get("approved_facts")
    if not isinstance(facts, list) or not facts:
        raise ValueError("approved_facts must be a non-empty list")
    normalized = []
    for row in facts:
        if not isinstance(row, dict) or not str(row.get("fact") or "").strip() or not row.get("source_locator"):
            raise ValueError("each fact needs concise factual wording and a source locator")
        fact = str(row["fact"]).strip()
        if len(fact) > 500:
            raise ValueError("individual fact exceeds the 500-character factual blueprint limit")
        normalized.append({"fact": fact, "source_locator": str(row["source_locator"])})
    body = {
        "schema": "dreamco.cleanroom_fact_blueprint.v1",
        "source_id": payload["source_id"],
        "source_revision": payload["source_revision"],
        "rights_policy": payload["rights_policy"],
        "rights_evidence_ref": payload["rights_evidence_ref"],
        "approved_facts": normalized,
        "original_content_required": True,
        "source_prose_copied": False,
        "training_permission_granted": False,
        "commercial_use_permission_granted": False
    }
    body["blueprint_sha256"] = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return body


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    payload = extract(json.loads(args.input.read_text(encoding="utf-8")))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"blueprint_sha256": payload["blueprint_sha256"], "facts": len(payload["approved_facts"]), "training_permission_granted": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
