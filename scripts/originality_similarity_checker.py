#!/usr/bin/env python3
"""Screen original drafts against reference text using exact and near-duplicate signals.

A similarity result is a review signal, never proof of copyright clearance or ownership.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
from pathlib import Path


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.casefold())


def shingles(text: str, width: int = 5) -> set[tuple[str, ...]]:
    words = tokens(text)
    if not words:
        return set()
    if len(words) < width:
        return {tuple(words)}
    return {tuple(words[index:index + width]) for index in range(len(words) - width + 1)}


def compare(candidate: str, references: dict[str, str]) -> dict:
    candidate_hash = hashlib.sha256(candidate.encode("utf-8")).hexdigest()
    candidate_shingles = shingles(candidate)
    matches = []
    for reference_id, reference in references.items():
        reference_hash = hashlib.sha256(reference.encode("utf-8")).hexdigest()
        reference_shingles = shingles(reference)
        union = candidate_shingles | reference_shingles
        jaccard = len(candidate_shingles & reference_shingles) / len(union) if union else 0.0
        sequence_ratio = difflib.SequenceMatcher(None, candidate.casefold(), reference.casefold(), autojunk=False).ratio()
        matches.append({
            "reference_id": reference_id,
            "exact_hash_match": candidate_hash == reference_hash,
            "five_token_shingle_jaccard": round(jaccard, 6),
            "sequence_similarity": round(sequence_ratio, 6),
            "review_required": candidate_hash == reference_hash or jaccard >= 0.35 or sequence_ratio >= 0.72
        })
    return {
        "schema": "dreamco.originality_screen.v1",
        "candidate_sha256": candidate_hash,
        "reference_count": len(references),
        "matches": matches,
        "human_review_required": any(row["review_required"] for row in matches),
        "legal_clearance_established": False,
        "training_permission_granted": False
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--references", type=Path, required=True, help="JSON object mapping local reference IDs to reference text")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    candidate = args.candidate.read_text(encoding="utf-8")
    references = json.loads(args.references.read_text(encoding="utf-8"))
    if not isinstance(references, dict) or not all(isinstance(key, str) and isinstance(value, str) for key, value in references.items()):
        raise SystemExit("references must be a JSON object of reference IDs to text")
    payload = compare(candidate, references)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"reference_count": payload["reference_count"], "human_review_required": payload["human_review_required"], "legal_clearance_established": False}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
