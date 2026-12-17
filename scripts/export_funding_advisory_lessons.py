#!/usr/bin/env python3
"""Export deterministic funding/advisory Q&A candidate records.

Output is deliberately marked NOT APPROVED and NOT TRAINING-ELIGIBLE. This
script does not establish source rights, privacy approval, division mapping,
human review, model training or mastery.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from buddy.advisory.multi_domain_advisory_engine import (
    BuddyMultiDomainAdvisoryEngine,
)
from buddy.finance.capital_funding_engine import BuddyCapitalFundingEngine


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = (
    ROOT
    / "data"
    / "training"
    / "candidates"
    / "funding_advisory_mastery.candidate.jsonl"
)
SOURCE_FILES = {
    "funding": "buddy/finance/capital_funding_engine.py",
    "advisory": "buddy/advisory/multi_domain_advisory_engine.py",
}


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _record(
    *,
    domain: str,
    question: str,
    answer: str,
    source_ref: str,
    source_hash: str,
) -> dict[str, Any]:
    content_hash = _sha256(
        f"{question}\n{answer}".encode("utf-8")
    )
    record_id = _sha256(
        f"{domain}:{source_ref}:{content_hash}".encode("utf-8")
    )[:20]
    return {
        "record_id": f"candidate-{record_id}",
        "domain": domain,
        "question": question,
        "answer": answer,
        "source_ref": source_ref,
        "source_file_sha256": source_hash,
        "content_sha256": content_hash,
        "authoring_method": "FACT_BLUEPRINT_TO_ORIGINAL_CONTENT",
        "review_status": "PENDING_HUMAN_REVIEW",
        "approval_status": "PENDING_HUMAN_REVIEW",
        "privacy_review": "NOT_REVIEWED",
        "rights_status": "NOT_VERIFIED",
        "source_rights_refs": [source_ref],
        "training_permission": False,
        "commercial_use_permission": False,
        "division_id": None,
        "difficulty": "UNASSESSED",
        "training_eligible": False,
        "training_status": "SPECIFIED_NOT_TRAINED",
        "evidence_boundary": (
            "Repository-authored candidate knowledge; source rights, legal "
            "currency, jurisdiction, human review and factual verification "
            "remain unapproved."
        ),
    }


def build_candidate_records() -> list[dict[str, Any]]:
    """Build repeatable Q&A records from the canonical engines."""
    source_hashes = {}
    for key, relative_path in SOURCE_FILES.items():
        file_path = ROOT / relative_path
        if not file_path.is_file():
            raise FileNotFoundError(f"Required source module missing: {relative_path}")
        source_hashes[key] = _sha256(file_path.read_bytes())

    funding_engine = BuddyCapitalFundingEngine()
    advisory_engine = BuddyMultiDomainAdvisoryEngine()
    records = []

    for instrument in funding_engine.list_all_instruments():
        requirements = "; ".join(instrument["requirements"])
        risks = "; ".join(instrument["risks"])
        answer = (
            f"Category: {instrument['category']}. "
            f"Repayment type: {instrument['repayment_type']}. "
            f"Best for: {instrument['best_for']}. "
            f"Requirements to verify: {requirements}. "
            f"Risks to explain: {risks}. "
            "This catalog entry is not an offer, eligibility decision or approval."
        )
        records.append(
            _record(
                domain="capital_funding",
                question=(
                    f"What is {instrument['name']}, when might it fit, "
                    "and what must Buddy verify before suggesting it?"
                ),
                answer=answer,
                source_ref=(
                    f"{SOURCE_FILES['funding']}#instrument:{instrument['id']}"
                ),
                source_hash=source_hashes["funding"],
            )
        )

    for guardrail in funding_engine.list_risk_guardrails():
        records.append(
            _record(
                domain="funding_safety",
                question=(
                    f"What red flags should Buddy recognize in "
                    f"{guardrail['name']}?"
                ),
                answer=(
                    f"Risk: {guardrail['risk']} "
                    f"Buddy handling: {guardrail['buddy_handling']} "
                    "Do not treat this pattern as a recommended funding product."
                ),
                source_ref=(
                    f"{SOURCE_FILES['funding']}#risk:{guardrail['id']}"
                ),
                source_hash=source_hashes["funding"],
            )
        )

    for domain in advisory_engine.list_all_domains():
        capabilities = "; ".join(domain["capabilities"])
        prohibited = "; ".join(domain["prohibited"])
        resources = "; ".join(
            f"{item['name']} ({item['url']})" for item in domain["resources"]
        )
        answer = (
            f"Role: {domain['title']}. "
            f"Disclosure: {domain['disclosure']} "
            f"Supported capabilities: {capabilities}. "
            f"Prohibited acts: {prohibited}. "
            f"Curated resources requiring current verification: {resources}. "
            "Human review remains required for consequential or regulated work."
        )
        records.append(
            _record(
                domain="multi_domain_advisory",
                question=(
                    f"What can Buddy do in {domain['domain']} mode, "
                    "what must it not do, and what review is required?"
                ),
                answer=answer,
                source_ref=(
                    f"{SOURCE_FILES['advisory']}#domain:{domain['domain']}"
                ),
                source_hash=source_hashes["advisory"],
            )
        )

    records.sort(key=lambda item: item["record_id"])
    return records


def write_candidate_jsonl(output_path: str | Path) -> dict[str, Any]:
    """Write candidate records atomically; never write into an approved manifest."""
    path = Path(output_path)
    records = build_candidate_records()
    payload = "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
        for row in records
    ).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    file_descriptor, temporary = tempfile.mkstemp(
        prefix=f".{path.name}.",
        dir=str(path.parent),
    )
    try:
        with os.fdopen(file_descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise
    return {
        "path": str(path),
        "record_count": len(records),
        "sha256": _sha256(payload),
        "training_eligible_count": 0,
        "status": "CANDIDATE_ONLY_NOT_APPROVED_NOT_TRAINED",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output.resolve()
    candidate_root = (ROOT / "data" / "training" / "candidates").resolve()
    if not output.is_relative_to(candidate_root):
        parser.error("output must remain inside data/training/candidates")
    receipt = write_candidate_jsonl(output)
    print(json.dumps(receipt, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
