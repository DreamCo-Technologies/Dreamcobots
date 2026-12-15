#!/usr/bin/env python3
"""Fail-closed clean-room curriculum provenance gate.

This tool records provenance and performs automated screening. It does NOT provide
legal advice, determine copyrightability, or guarantee ownership of model weights.
Only original DreamCo-authored output and rights-cleared inputs may be admitted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

DOMAINS = {
    "freecodecamp_engineering",
    "huggingface_ml_benchmarks",
    "onet_occupations_tasks",
    "official_vendor_security_docs",
    "open_academic_textbooks",
    "gov_grants_procurement",
    "dreamco_ci_debugging_sims",
}
# Exact SPDX-like identifiers only. Unknown, compound, custom, and missing
# licenses are blocked; reviewers must resolve them explicitly.
ALLOWED_LICENSES = {
    "PUBLIC_DOMAIN", "CC0-1.0", "CC-BY-4.0", "MIT", "BSD-2-Clause",
    "BSD-3-Clause", "Apache-2.0", "DREAMCO_PROPRIETARY",
}
BLOCKED_MARKERS = ("NC", "SA", "GPL", "AGPL", "LGPL", "GFDL", "PROPRIETARY")
AUTHORS = {"FIRST_PARTY", "PUBLIC_DOMAIN_FACTS", "CLEAN_ROOM_SYNTHESIS"}
TOKEN_RE = re.compile(r"[a-z0-9_]+", re.IGNORECASE)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_license(value: str) -> str:
    return value.strip()


def word_ngrams(value: str, n: int = 5) -> set[tuple[str, ...]]:
    tokens = [x.lower() for x in TOKEN_RE.findall(value)]
    return {tuple(tokens[i:i+n]) for i in range(max(0, len(tokens)-n+1))}


def overlap_ratio(source_text: str, generated_text: str, n: int = 5) -> float:
    """Fraction of generated n-grams also present in source text."""
    source = word_ngrams(source_text, n)
    generated = word_ngrams(generated_text, n)
    if not generated:
        raise ValueError(f"Generated content must contain at least {n} lexical tokens.")
    return len(source & generated) / len(generated)


@dataclass(frozen=True)
class CurriculumRecord:
    record_id: str
    domain: str
    subtopic: str
    source_reference: str
    source_license: str
    attribution: str
    authorship_mode: str
    prompt: str
    completion: str
    verification_test: str
    overlap_ratio: float
    overlap_n: int
    content_sha256: str
    created_at_utc: int
    rights_review_status: str
    rights_notice: str


class OwnershipCurriculumBuilder:
    """Create screened JSONL records; never retain raw source expression."""

    def __init__(self, max_overlap: float = 0.05, ngram_size: int = 5):
        if not 0 <= max_overlap < 1:
            raise ValueError("max_overlap must be between 0 and 1.")
        if ngram_size < 3:
            raise ValueError("ngram_size must be at least 3.")
        self.max_overlap = max_overlap
        self.ngram_size = ngram_size
        self.records: list[CurriculumRecord] = []

    def add_item(
        self, *, domain: str, subtopic: str, source_reference: str,
        source_license: str, authorship_mode: str, prompt: str,
        completion: str, verification_test: str,
        attribution: str = "", source_expression_for_screening: str = "",
        rights_review_status: str = "PENDING_HUMAN_REVIEW",
    ) -> CurriculumRecord:
        if domain not in DOMAINS:
            raise ValueError(f"Unknown domain: {domain}")
        license_id = normalize_license(source_license)
        if license_id not in ALLOWED_LICENSES or any(
            marker in license_id.upper() for marker in BLOCKED_MARKERS
        ):
            raise PermissionError(f"BLOCKED_LICENSE: {license_id!r}")
        if authorship_mode not in AUTHORS:
            raise ValueError(f"Unknown authorship_mode: {authorship_mode}")
        if not all(x.strip() for x in (subtopic, source_reference, prompt, completion, verification_test)):
            raise ValueError("Subtopic, source reference, prompt, completion and test are required.")
        if license_id == "CC-BY-4.0" and not attribution.strip():
            raise PermissionError("CC-BY-4.0 requires a non-empty attribution record.")
        if authorship_mode == "CLEAN_ROOM_SYNTHESIS" and not source_expression_for_screening.strip():
            raise PermissionError("Clean-room screening requires source expression supplied transiently.")
        if authorship_mode == "PUBLIC_DOMAIN_FACTS" and license_id not in {"PUBLIC_DOMAIN", "CC0-1.0"}:
            raise PermissionError("PUBLIC_DOMAIN_FACTS requires PUBLIC_DOMAIN or CC0-1.0.")
        if authorship_mode == "FIRST_PARTY" and license_id != "DREAMCO_PROPRIETARY":
            raise PermissionError("FIRST_PARTY records must be marked DREAMCO_PROPRIETARY.")

        generated = "\n".join((prompt, completion, verification_test))
        score = 0.0
        if authorship_mode == "CLEAN_ROOM_SYNTHESIS":
            score = overlap_ratio(source_expression_for_screening, generated, self.ngram_size)
            if score > self.max_overlap:
                raise PermissionError(
                    f"CLEAN_ROOM_SCREEN_FAILED: {score:.4f} > {self.max_overlap:.4f}"
                )

        canonical = json.dumps({
            "domain": domain, "subtopic": subtopic, "source_reference": source_reference,
            "source_license": license_id, "attribution": attribution,
            "authorship_mode": authorship_mode, "prompt": prompt,
            "completion": completion, "verification_test": verification_test,
        }, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
        digest = sha256_bytes(canonical)
        record = CurriculumRecord(
            record_id=f"dc_{digest[:20]}", domain=domain, subtopic=subtopic,
            source_reference=source_reference, source_license=license_id,
            attribution=attribution, authorship_mode=authorship_mode,
            prompt=prompt, completion=completion, verification_test=verification_test,
            overlap_ratio=round(score, 6), overlap_n=self.ngram_size,
            content_sha256=digest, created_at_utc=int(time.time()),
            rights_review_status=rights_review_status,
            rights_notice=(
                "Provenance screening record only; not a legal opinion or ownership guarantee. "
                "Human rights review and applicable third-party notices remain required."
            ),
        )
        self.records.append(record)
        return record

    def export(self, output_path: str | Path, manifest_path: str | Path) -> dict[str, Any]:
        if not self.records:
            raise ValueError("Refusing to export an empty curriculum corpus.")
        out, manifest_file = Path(output_path), Path(manifest_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        manifest_file.parent.mkdir(parents=True, exist_ok=True)
        lines = [json.dumps(asdict(r), ensure_ascii=False, sort_keys=True) for r in self.records]
        payload = ("\n".join(lines) + "\n").encode("utf-8")
        out.write_bytes(payload)
        counts = {d: 0 for d in sorted(DOMAINS)}
        for record in self.records:
            counts[record.domain] += 1
        manifest = {
            "schema_version": 1,
            "owner_of_original_expression_claimed_by_submitter": "DreamCo Technologies",
            "commercial_use_screen": "PASS_WITH_REVIEW",
            "ownership_guarantee": False,
            "legal_review_required": True,
            "third_party_license_obligations_survive": True,
            "total_items": len(self.records),
            "domain_counts": counts,
            "output_path": str(out),
            "output_sha256": sha256_bytes(payload),
            "generated_at_utc": int(time.time()),
            "notice": "This manifest is technical provenance, not a copyright title, legal opinion, or model-weight ownership certificate.",
        }
        manifest_file.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        return manifest


def load_input(path: Path) -> Iterable[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
            if not isinstance(item, dict):
                raise ValueError(f"{path}:{line_no}: each JSONL row must be an object")
            yield item


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="JSONL blueprint/authoring records")
    parser.add_argument("--output", default="data/bootcamp/cleanroom_curriculum.jsonl")
    parser.add_argument("--manifest", default="data/bootcamp/cleanroom_manifest.json")
    parser.add_argument("--max-overlap", type=float, default=0.05)
    parser.add_argument("--ngram-size", type=int, default=5)
    args = parser.parse_args(argv)
    builder = OwnershipCurriculumBuilder(args.max_overlap, args.ngram_size)
    required = {
        "domain", "subtopic", "source_reference", "source_license",
        "authorship_mode", "prompt", "completion", "verification_test",
    }
    for row in load_input(Path(args.input)):
        missing = sorted(required - row.keys())
        if missing:
            raise ValueError(f"Input row missing required fields: {', '.join(missing)}")
        builder.add_item(
            **{key: row[key] for key in required},
            attribution=row.get("attribution", ""),
            source_expression_for_screening=row.get("source_expression_for_screening", ""),
            rights_review_status=row.get("rights_review_status", "PENDING_HUMAN_REVIEW"),
        )
    manifest = builder.export(args.output, args.manifest)
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, PermissionError) as exc:
        print(f"OWNERSHIP_GATE_BLOCKED: {exc}", file=sys.stderr)
        raise SystemExit(2)
