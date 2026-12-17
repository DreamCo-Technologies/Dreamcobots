#!/usr/bin/env python3
"""Adapt reviewed Bootcamp ChatML records to the governed dataset-family contract.

The adapter never invents learning objectives, mastery levels, verification tests,
privacy review, commercial permissions, or reviewer approvals. Those fields must
come from an explicit enrichment sidecar. Source hashes and rights are rechecked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
APPROVED_RIGHTS = {"APPROVED_PROPRIETARY", "APPROVED_PUBLIC_DOMAIN", "APPROVED_LICENSED"}
SOURCE_KINDS = {"dreamco_original", "approved_contributor", "licensed"}
AUTHORING_METHODS = {
    "DREAMCO_HUMAN_AUTHORED",
    "DREAMCO_MODEL_ASSISTED_REVIEWED",
    "FACT_BLUEPRINT_TO_ORIGINAL_CONTENT",
}
DIFFICULTIES = {f"G{i}" for i in range(7)}


def _canonical(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _atomic_write(path: Path, payload: bytes) -> None:
    path = path.absolute()
    if path.is_symlink():
        raise ValueError(f"refusing to replace symlinked adapter output: {path}")
    for parent in (path.parent, *path.parent.parents):
        if parent.is_symlink():
            raise ValueError(f"refusing to write through symlinked directory: {parent}")
    if path.exists() and not path.is_file():
        raise ValueError(f"refusing to replace non-file adapter output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    for parent in (path.parent, *path.parent.parents):
        if parent.is_symlink():
            raise ValueError(f"refusing to write through symlinked directory: {parent}")
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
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


def _utc_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None and parsed.utcoffset().total_seconds() == 0


def _verified_lineage(row: dict[str, Any]) -> tuple[bool, list[str]]:
    source = row.get("source")
    lineage = row.get("source_lineage")
    if not isinstance(source, dict) or not isinstance(lineage, list) or not lineage:
        return False, ["source_lineage_missing"]
    errors = []
    for item in lineage:
        if not isinstance(item, dict):
            errors.append("source_lineage_entry_invalid")
            continue
        source_id = item.get("source_id")
        digest = item.get("source_sha256")
        if not isinstance(source_id, str) or not source_id.startswith("repo:"):
            errors.append("source_lineage_not_repository_pinned")
            continue
        relative = Path(source_id[5:])
        if relative.is_absolute() or ".." in relative.parts or "\\" in str(source_id):
            errors.append("source_lineage_path_unsafe")
            continue
        path = (ROOT / relative).resolve()
        if ROOT.resolve() not in path.parents or not path.is_file():
            errors.append("source_lineage_file_missing")
            continue
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            errors.append("source_lineage_hash_invalid")
            continue
        if _sha256(path.read_bytes()) != digest:
            errors.append("source_lineage_hash_mismatch")
        if not isinstance(item.get("rights_status"),str) or item["rights_status"] not in APPROVED_RIGHTS:
            errors.append("source_lineage_rights_not_approved")
        if item.get("training_permission") is not True:
            errors.append("source_lineage_training_permission_missing")
        if any(not isinstance(item.get(key),str) or not item[key].strip()
               for key in ("evidence_ref","reviewed_by","reviewed_at","license")):
            errors.append("source_lineage_rights_evidence_incomplete")
    if not any(isinstance(item, dict) and item.get("source_sha256") == source.get("source_sha256") for item in lineage):
        errors.append("primary_source_not_in_lineage")
    if not any(isinstance(item, dict) and item.get("source_id") == source.get("source_id") for item in lineage):
        errors.append("primary_source_id_not_in_lineage")
    return not errors, errors


def _convert(row: dict[str, Any], metadata: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    errors: list[str] = []
    messages = row.get("messages")
    if not isinstance(messages, list) or len(messages) != 3:
        return None, ["bootcamp_chatml_shape_invalid"]
    if not all(isinstance(message, dict) for message in messages):
        return None, ["bootcamp_chatml_message_invalid"]
    if [message.get("role") for message in messages] != ["system", "user", "assistant"]:
        errors.append("bootcamp_chatml_roles_invalid")
    prompt, response = messages[1].get("content"), messages[2].get("content")
    if not isinstance(prompt, str) or not prompt.strip() or not isinstance(response, str) or not response.strip():
        errors.append("bootcamp_prompt_or_completion_missing")

    rights = row.get("rights")
    source = row.get("source")
    if not isinstance(rights, dict) or not isinstance(source, dict):
        errors.append("bootcamp_rights_or_source_missing")
        rights, source = {}, {}
    if not isinstance(rights.get("rights_status"), str) or rights["rights_status"] not in APPROVED_RIGHTS:
        errors.append("bootcamp_source_rights_not_approved")
    if rights.get("training_permission") is not True:
        errors.append("bootcamp_training_permission_missing")
    for key in ("evidence_ref", "reviewed_by", "reviewed_at", "license"):
        if not isinstance(rights.get(key), str) or not rights[key].strip():
            errors.append(f"bootcamp_rights_{key}_missing")
    if not isinstance(source.get("source_ref"), str) or not source["source_ref"].strip():
        errors.append("bootcamp_primary_source_ref_missing")
    if not isinstance(source.get("source_sha256"), str) or not re.fullmatch(r"[a-f0-9]{64}", source["source_sha256"]):
        errors.append("bootcamp_primary_source_hash_invalid")
    lineage_ok, lineage_errors = _verified_lineage(row)
    if not lineage_ok:
        errors.extend(lineage_errors)

    required_strings = (
        "domain", "learning_objective", "difficulty", "verification_test",
        "authoring_method", "dataset_version", "approval_status",
        "privacy_review", "reviewer_identity", "source_kind",
    )
    for key in required_strings:
        if not isinstance(metadata.get(key), str) or not metadata[key].strip():
            errors.append(f"enrichment_{key}_missing")
    if not isinstance(metadata.get("difficulty"), str) or metadata["difficulty"] not in DIFFICULTIES:
        errors.append("enrichment_difficulty_invalid")
    if not isinstance(metadata.get("authoring_method"), str) or metadata["authoring_method"] not in AUTHORING_METHODS:
        errors.append("enrichment_authoring_method_invalid")
    if metadata.get("approval_status") != "APPROVED":
        errors.append("enrichment_content_not_approved")
    if metadata.get("privacy_review") != "PASSED":
        errors.append("enrichment_privacy_review_not_passed")
    if not isinstance(metadata.get("source_kind"), str) or metadata["source_kind"] not in SOURCE_KINDS:
        errors.append("enrichment_source_kind_invalid")
    division_id = metadata.get("division_id")
    if isinstance(division_id, bool) or not isinstance(division_id, int) or not 1 <= division_id <= 65:
        errors.append("enrichment_division_id_invalid")
    if not isinstance(metadata.get("commercial_use_permission"), bool):
        errors.append("enrichment_commercial_permission_missing")
    if not _utc_timestamp(metadata.get("timestamp_utc")):
        errors.append("enrichment_timestamp_not_utc")
    rights_refs = metadata.get("source_rights_refs")
    lineage = row.get("source_lineage",[])
    lineage_rights_refs = sorted({
        item["evidence_ref"] for item in lineage
        if isinstance(item,dict) and isinstance(item.get("evidence_ref"),str) and item["evidence_ref"].strip()
    }) if isinstance(lineage,list) else []
    if rights_refs is None:
        rights_refs = lineage_rights_refs or ([rights["evidence_ref"]] if rights.get("evidence_ref") else [])
    if not isinstance(rights_refs, list) or not rights_refs or any(not isinstance(value, str) or not value.strip() for value in rights_refs):
        errors.append("enrichment_source_rights_refs_invalid")
    elif rights.get("evidence_ref") not in rights_refs or any(ref not in rights_refs for ref in lineage_rights_refs):
        errors.append("enrichment_missing_source_rights_evidence_ref")
    if errors:
        return None, sorted(set(errors))

    payload = {
        "record_id": row.get("sample_id"),
        "prompt": prompt.strip(),
        "response": response.strip(),
        "division_id": division_id,
        "domain": metadata["domain"],
        "source_kind": metadata["source_kind"],
        "source_ref": source.get("source_ref"),
        "rights_status": "APPROVED",
        "training_permission": "GRANTED",
        "ai_training_allowed": True,
        "rights_evidence_ref": rights["evidence_ref"],
        "approved_by": rights["reviewed_by"],
        "source_sha256": source["source_sha256"],
        "learning_objective": metadata["learning_objective"],
        "difficulty": metadata["difficulty"],
        "original_prompt": prompt.strip(),
        "original_completion": response.strip(),
        "verification_test": metadata["verification_test"],
        "source_rights_refs": rights_refs,
        "authoring_method": metadata["authoring_method"],
        "dataset_version": metadata["dataset_version"],
        "content_sha256": "",
        "approval_status": "APPROVED",
        "privacy_review": "PASSED",
        "commercial_use_permission": metadata["commercial_use_permission"],
        "reviewer_identity": metadata["reviewer_identity"],
        "timestamp_utc": metadata["timestamp_utc"],
        "source_lineage": row["source_lineage"],
    }
    identity = {key: payload[key] for key in (
        "record_id", "prompt", "response", "division_id", "domain",
        "learning_objective", "difficulty", "verification_test",
    )}
    payload["content_sha256"] = _sha256(_canonical(identity))
    return payload, []


def adapt_records(input_path: Path, metadata_path: Path, output_path: Path,
                  review_path: Path, receipt_path: Path) -> dict[str, Any]:
    paths = [input_path.absolute(), metadata_path.absolute(), output_path.absolute(),
             review_path.absolute(), receipt_path.absolute()]
    if len(set(paths)) != len(paths):
        raise ValueError("adapter input, metadata, output, review, and receipt paths must be distinct")
    bootcamp_rows = []
    for line_number, line in enumerate(input_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            bootcamp_rows.append((line_number, None))
            continue
        bootcamp_rows.append((line_number, row))

    metadata_doc = json.loads(metadata_path.read_text(encoding="utf-8"))
    if not isinstance(metadata_doc, dict) or metadata_doc.get("schema") != "dreamco.bootcamp_family_enrichment.v1":
        raise ValueError("unsupported enrichment sidecar schema")
    entries = metadata_doc.get("records")
    if not isinstance(entries, list):
        raise ValueError("enrichment records must be a list")
    metadata_by_id: dict[str, dict[str, Any]] = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("sample_id"), str) or not entry["sample_id"].strip():
            raise ValueError("every enrichment entry requires a sample_id")
        sample_id = entry["sample_id"]
        if sample_id in metadata_by_id:
            raise ValueError(f"duplicate enrichment sample_id: {sample_id}")
        metadata_by_id[sample_id] = entry

    accepted, rejected, seen = [], [], set()
    known_ids = set()
    for line_number, row in bootcamp_rows:
        if not isinstance(row, dict):
            rejected.append({"line": line_number, "sample_id": None, "reasons": ["invalid_bootcamp_jsonl_record"]})
            continue
        sample_id = row.get("sample_id")
        if not isinstance(sample_id, str) or not sample_id:
            rejected.append({"line": line_number, "sample_id": None, "reasons": ["sample_id_missing"]})
            continue
        known_ids.add(sample_id)
        if sample_id in seen:
            rejected.append({"line": line_number, "sample_id": sample_id, "reasons": ["duplicate_bootcamp_sample_id"]})
            continue
        seen.add(sample_id)
        metadata = metadata_by_id.get(sample_id)
        if metadata is None:
            rejected.append({"line": line_number, "sample_id": sample_id, "reasons": ["human_enrichment_missing"]})
            continue
        payload, errors = _convert(row, metadata)
        if errors:
            rejected.append({"line": line_number, "sample_id": sample_id, "reasons": errors})
        else:
            accepted.append(payload)

    unknown_metadata = sorted(set(metadata_by_id) - known_ids)
    for sample_id in unknown_metadata:
        rejected.append({"line": 0, "sample_id": sample_id, "reasons": ["enrichment_sample_id_not_in_bootcamp_input"]})

    accepted.sort(key=lambda item: (item["division_id"], item["domain"], item["record_id"]))
    rejected.sort(key=lambda item: (item["line"], str(item["sample_id"])))
    output_bytes = b"".join(_canonical(row) for row in accepted)
    review_bytes = b"".join(_canonical(row) for row in rejected)
    _atomic_write(output_path, output_bytes)
    _atomic_write(review_path, review_bytes)
    receipt = {
        "schema": "dreamco.bootcamp_family_adapter_receipt.v1",
        "adapter_sha256": _sha256(Path(__file__).read_bytes()),
        "input_sha256": _sha256(input_path.read_bytes()),
        "metadata_sha256": _sha256(metadata_path.read_bytes()),
        "output_sha256": _sha256(output_bytes),
        "review_sha256": _sha256(review_bytes),
        "input_records": len(bootcamp_rows),
        "accepted_records": len(accepted),
        "rejected_records": len(rejected),
        "training_authorization": "NOT_AUTHORIZED_BY_ADAPTER",
        "model_foundry_registration": "NOT_CREATED_BY_ADAPTER",
        "private_holdout": "NOT_CREATED_BY_ADAPTER",
    }
    receipt["receipt_hash_scope"] = "SHA-256 of canonical receipt JSON before receipt_sha256 is added."
    receipt["receipt_sha256"] = _sha256(_canonical(receipt))
    _atomic_write(receipt_path, _canonical(receipt))
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--metadata", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args(argv)
    receipt = adapt_records(args.input, args.metadata, args.output, args.review, args.receipt)
    print(json.dumps(receipt, sort_keys=True))
    return 0 if receipt["accepted_records"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
