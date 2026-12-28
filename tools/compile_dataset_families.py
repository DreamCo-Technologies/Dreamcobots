#!/usr/bin/env python3
"""Compile governed JSONL records into deterministic family/division datasets.

This layer composes the repository's dataset-factory contract and existing
training-rights validator. It does not discover sources, grant rights, sign
provenance, authorize training, or start model updates.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from tools.build_training_dataset import validate_record

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config" / "dreamco-dataset-factory.json"
DEFAULT_OUTPUT = ROOT / "artifacts" / "dataset-factory"
_SAFE_FAMILY_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,79}")
_SHA256 = re.compile(r"[a-f0-9]{64}")
_DIFFICULTIES = {f"G{i}" for i in range(7)}
_AUTHORING_METHODS = {
    "DREAMCO_HUMAN_AUTHORED",
    "DREAMCO_MODEL_ASSISTED_REVIEWED",
    "FACT_BLUEPRINT_TO_ORIGINAL_CONTENT",
}
_FACTORY_STRING_FIELDS = (
    "record_id", "domain", "learning_objective", "difficulty",
    "original_prompt", "original_completion", "verification_test",
    "authoring_method", "dataset_version", "approval_status",
    "privacy_review", "reviewer_identity", "timestamp_utc",
)


def _canonical_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _atomic_write(path: Path, content: bytes) -> None:
    # Refuse symlinked roots, parents, and destinations before creating or
    # replacing anything. A symlinked family directory could otherwise make
    # a supposedly contained dataset write escape the configured output root.
    path = path.absolute()
    for parent in (path.parent, *path.parent.parents):
        if parent.is_symlink():
            raise ValueError(f"refusing to write through symlinked directory: {parent}")
    if path.is_symlink():
        raise ValueError(f"refusing to replace symlinked output: {path}")
    if path.exists() and not path.is_file():
        raise ValueError(f"refusing to replace non-file output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Recheck after mkdir to catch a pre-existing symlinked component.
    for parent in (path.parent, *path.parent.parents):
        if parent.is_symlink():
            raise ValueError(f"refusing to write through symlinked directory: {parent}")
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise


def load_factory(config_path: Path) -> tuple[dict[str, set[str]], tuple[str, ...]]:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or config.get("schema") != "dreamco.dataset_factory.v1":
        raise ValueError("unsupported dataset factory schema")
    family_entries = config.get("families")
    if not isinstance(family_entries, list) or not family_entries:
        raise ValueError("dataset factory families must be a non-empty list")
    families: dict[str, set[str]] = {}
    for family in family_entries:
        if not isinstance(family, dict):
            raise ValueError("each dataset family must be an object")
        family_id = family.get("id")
        domains = family.get("domains")
        if not isinstance(family_id, str) or not _SAFE_FAMILY_ID.fullmatch(family_id) or family_id in families:
            raise ValueError("family IDs must be unique, lowercase path-safe identifiers")
        if not isinstance(domains, list) or not domains or any(not isinstance(x, str) or not x.strip() for x in domains):
            raise ValueError(f"{family_id}: domains must be a non-empty list of strings")
        if len(domains) != len(set(domains)):
            raise ValueError(f"{family_id}: duplicate domains are not allowed")
        families[family_id] = set(domains)
    if not families:
        raise ValueError("dataset factory must define at least one family")

    required = config.get("record_requirements")
    if not isinstance(required, list) or not required or any(not isinstance(x, str) or not x.strip() for x in required):
        raise ValueError("dataset factory record_requirements must be a non-empty list of field names")
    if len(required) != len(set(required)):
        raise ValueError("dataset factory record_requirements must not contain duplicates")
    return families, tuple(required)


def _validate_factory_record(row: dict[str, Any], required: tuple[str, ...]) -> list[str]:
    errors: list[str] = []
    for field in required:
        value = row.get(field)
        if value is None or value == "" or value == []:
            errors.append(f"factory_missing_{field}")

    for field in _FACTORY_STRING_FIELDS:
        if field in required and (not isinstance(row.get(field), str) or not row[field].strip()):
            errors.append(f"factory_invalid_{field}")

    if "division_id" in required and (
        isinstance(row.get("division_id"), bool)
        or not isinstance(row.get("division_id"), int)
        or not 1 <= row.get("division_id", 0) <= 65
    ):
        errors.append("factory_invalid_division_id")
    if "source_rights_refs" in required:
        refs = row.get("source_rights_refs")
        if not isinstance(refs, list) or not refs or any(not isinstance(ref, str) or not ref.strip() for ref in refs):
            errors.append("factory_invalid_source_rights_refs")
    if "commercial_use_permission" in required and not isinstance(row.get("commercial_use_permission"), bool):
        errors.append("factory_invalid_commercial_use_permission")
    if "content_sha256" in required and (
        not isinstance(row.get("content_sha256"), str)
        or not _SHA256.fullmatch(row["content_sha256"])
    ):
        errors.append("factory_invalid_content_sha256")
    if "difficulty" in required and (not isinstance(row.get("difficulty"), str) or row["difficulty"] not in _DIFFICULTIES):
        errors.append("factory_invalid_difficulty")
    if "authoring_method" in required and (not isinstance(row.get("authoring_method"), str) or row["authoring_method"] not in _AUTHORING_METHODS):
        errors.append("factory_invalid_authoring_method")
    if "approval_status" in required and row.get("approval_status") != "APPROVED":
        errors.append("factory_record_not_approved")
    if "privacy_review" in required and row.get("privacy_review") != "PASSED":
        errors.append("factory_privacy_review_not_passed")
    if "timestamp_utc" in required:
        stamp = row.get("timestamp_utc")
        try:
            parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00")) if isinstance(stamp, str) else None
            if parsed is None or parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
                errors.append("factory_timestamp_not_utc")
        except ValueError:
            errors.append("factory_timestamp_invalid")
    return errors


def _read_inputs(
    paths: Iterable[Path], required: tuple[str, ...]
) -> tuple[list[tuple[dict[str, Any], str, int]], list[dict[str, Any]], list[dict[str, str]]]:
    accepted: list[tuple[dict[str, Any], str, int]] = []
    rejected: list[dict[str, Any]] = []
    input_hashes: list[dict[str, str]] = []
    for path in sorted({p.resolve() for p in paths}, key=lambda p: str(p)):
        if not path.is_file():
            rejected.append({"source": path.name, "line": 0, "reasons": ["input_file_missing"]})
            continue
        raw = path.read_bytes()
        input_hashes.append({"name": path.name, "sha256": _sha256_bytes(raw)})
        try:
            decoded = raw.decode("utf-8")
        except UnicodeDecodeError:
            rejected.append({"source": path.name, "line": 0, "reasons": ["input_file_invalid_utf8"]})
            continue
        for line_number, line in enumerate(decoded.splitlines(), 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                rejected.append({"source": path.name, "line": line_number, "reasons": ["invalid_json"]})
                continue
            if not isinstance(row, dict):
                rejected.append({"source": path.name, "line": line_number, "reasons": ["record_must_be_object"]})
                continue
            errors = validate_record(row)
            errors.extend(_validate_factory_record(row, required))
            if not isinstance(row.get("record_id"), str) or not row["record_id"].strip():
                errors.append("invalid_record_id_type")
            if isinstance(row.get("division_id"), bool) or not isinstance(row.get("division_id"), int):
                errors.append("invalid_division_id_type")
            if not isinstance(row.get("domain"), str) or not row["domain"].strip():
                errors.append("missing_domain")
            if not isinstance(row.get("prompt"), str) or not row["prompt"].strip():
                errors.append("missing_prompt")
            if not isinstance(row.get("response"), str) or not row["response"].strip():
                errors.append("missing_response")
            if errors:
                rejected.append({
                    "source": path.name,
                    "line": line_number,
                    "record_id": str(row.get("record_id", "")),
                    "reasons": sorted(set(errors)),
                })
                continue
            accepted.append((dict(row), path.name, line_number))
    return accepted, rejected, sorted(input_hashes, key=lambda item: (item["name"], item["sha256"]))


def compile_families(
    input_paths: Iterable[Path],
    output_dir: Path,
    *,
    config_path: Path = DEFAULT_CONFIG,
) -> dict[str, Any]:
    """Compile fully approved records into family/division JSONL without granting rights."""
    families, required = load_factory(config_path)
    records, rejected, input_hashes = _read_inputs(input_paths, required)
    previous_paths: set[Path] = set()
    previous_receipt_path = output_dir / "compile_receipt.json"
    if previous_receipt_path.is_symlink():
        raise ValueError("existing compile receipt is a symlink; refusing unsafe cleanup")
    if previous_receipt_path.is_file():
        try:
            previous_receipt = json.loads(previous_receipt_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError("existing compile receipt is unreadable; refusing unsafe cleanup") from exc
        if not isinstance(previous_receipt, dict) or previous_receipt.get("schema") != "dreamco.dataset_family_compile_receipt.v1" or not isinstance(previous_receipt.get("output_datasets"), list):
            raise ValueError("existing compile receipt has an unsupported shape; refusing unsafe cleanup")
        for item in previous_receipt["output_datasets"]:
            raw_path = item.get("path") if isinstance(item, dict) else None
            relative = Path(raw_path) if isinstance(raw_path, str) else Path("/")
            if relative.is_absolute() or len(relative.parts) != 2 or ".." in relative.parts or relative.parts[0] not in families or not re.fullmatch(r"division-[0-9]{2,}.jsonl", relative.name):
                raise ValueError("existing compile receipt contains an unsafe output path; refusing unsafe cleanup")
            previous_paths.add(relative)
    family_for_domain: dict[str, str] = {}
    for family_id, domains in families.items():
        for domain in domains:
            if domain in family_for_domain:
                raise ValueError(f"domain {domain!r} is assigned to multiple families")
            family_for_domain[domain] = family_id

    buckets: dict[tuple[str, int], list[dict[str, Any]]] = {}
    seen_content: set[str] = set()
    seen_record_ids: set[str] = set()
    duplicate_count = 0
    for row, source_name, source_line in records:
        record_id = row["record_id"]
        if record_id in seen_record_ids:
            rejected.append({
                "source": source_name, "line": source_line, "record_id": record_id,
                "reasons": ["duplicate_record_id"],
            })
            continue
        family_id = family_for_domain.get(row["domain"])
        if family_id is None:
            rejected.append({
                "source": source_name, "line": source_line, "record_id": record_id,
                "reasons": ["domain_not_mapped_to_dataset_family"],
            })
            continue
        # A rejected/unmapped record must not reserve an ID and suppress a
        # later valid record with the same identifier.
        seen_record_ids.add(record_id)
        identity = {
            # Keep rights and provenance in the deduplication key. Identical
            # educational text from different owners or licenses is not the
            # same governed training record.
            "family_id": family_id,
            "domain": row["domain"],
            "division_id": row["division_id"],
            "learning_objective": row["learning_objective"].strip(),
            "difficulty": row["difficulty"],
            "prompt": row["prompt"].strip(),
            "response": row["response"].strip(),
            "original_prompt": row["original_prompt"].strip(),
            "original_completion": row["original_completion"].strip(),
            "verification_test": row["verification_test"].strip(),
            "source_kind": row.get("source_kind"),
            "source_ref": row.get("source_ref"),
            "rights_status": row.get("rights_status"),
            "training_permission": row.get("training_permission"),
            "ai_training_allowed": row.get("ai_training_allowed"),
            "rights_evidence_ref": row.get("rights_evidence_ref"),
            "approved_by": row.get("approved_by"),
            "source_sha256": row.get("source_sha256"),
            "source_rights_refs": sorted(row.get("source_rights_refs", [])),
            "commercial_use_permission": row.get("commercial_use_permission"),
            "authoring_method": row.get("authoring_method"),
            "reviewer_identity": row.get("reviewer_identity"),
        }
        digest = _sha256_bytes(_canonical_bytes(identity))
        if digest in seen_content:
            duplicate_count += 1
            continue
        seen_content.add(digest)
        row["compiler_content_sha256"] = digest
        buckets.setdefault((family_id, row["division_id"]), []).append(row)

    outputs = []
    for (family_id, division_id), rows in sorted(buckets.items()):
        rows.sort(key=lambda item: (item["domain"], item["record_id"], item["compiler_content_sha256"]))
        payload = b"".join(_canonical_bytes(row) for row in rows)
        relative = Path(family_id) / f"division-{division_id:02d}.jsonl"
        _atomic_write(output_dir / relative, payload)
        outputs.append({
            "family_id": family_id, "division_id": division_id,
            "path": relative.as_posix(), "records": len(rows),
            "sha256": _sha256_bytes(payload),
        })

    current_paths = {Path(item["path"]) for item in outputs}
    for stale_path in previous_paths - current_paths:
        stale_file = output_dir / stale_path
        if stale_file.is_symlink() or stale_file.parent.is_symlink():
            raise ValueError(f"refusing to remove symlinked prior output path: {stale_path.as_posix()}")
        if stale_file.exists():
            if not stale_file.is_file():
                raise ValueError(f"refusing to remove non-file prior output: {stale_path.as_posix()}")
            stale_file.unlink()
            try:
                stale_file.parent.rmdir()
            except OSError:
                pass

    rejection_counts = Counter(reason for item in rejected for reason in item["reasons"])
    compiled_rows = [row for rows in buckets.values() for row in rows]
    configured_domains = sorted({domain for domains in families.values() for domain in domains})
    populated_domains = sorted({row["domain"] for row in compiled_rows})
    populated_divisions = sorted({row["division_id"] for row in compiled_rows})
    quality_summary = {
        "domain_record_counts": dict(sorted(Counter(row["domain"] for row in compiled_rows).items())),
        "division_record_counts": dict(sorted(Counter(str(row["division_id"]) for row in compiled_rows).items(), key=lambda item: int(item[0]))),
        "difficulty_record_counts": dict(sorted(Counter(row["difficulty"] for row in compiled_rows).items())),
        "source_kind_record_counts": dict(sorted(Counter(str(row.get("source_kind", "UNKNOWN")) for row in compiled_rows).items())),
        "commercial_use_permission_counts": {
            "allowed": sum(row.get("commercial_use_permission") is True for row in compiled_rows),
            "not_allowed": sum(row.get("commercial_use_permission") is False for row in compiled_rows),
        },
        "configured_domain_count": len(configured_domains),
        "domains_with_records": populated_domains,
        "domains_without_records": sorted(set(configured_domains) - set(populated_domains)),
        "divisions_with_records": populated_divisions,
        "divisions_without_records": sorted(set(range(1, 66)) - set(populated_divisions)),
        "split_policy": "NOT_ASSIGNED_BY_FAMILY_COMPILER; downstream training must create and verify separate train/validation/holdout splits.",
    }
    receipt = {
        "schema": "dreamco.dataset_family_compile_receipt.v1",
        "compiler": "tools/compile_dataset_families.py",
        "compiler_sha256": _sha256_bytes(Path(__file__).read_bytes()),
        "rights_validator_sha256": _sha256_bytes((ROOT / "tools" / "build_training_dataset.py").read_bytes()),
        "config_sha256": _sha256_bytes(config_path.read_bytes()),
        "input_files": input_hashes,
        "families_defined": len(families),
        "families_with_output": len({item["family_id"] for item in outputs}),
        "output_datasets": outputs,
        "quality_summary": quality_summary,
        "accepted_unique_records": sum(item["records"] for item in outputs),
        "duplicate_records_skipped": duplicate_count,
        "rejected_records": len(rejected),
        "rejection_reasons": dict(sorted(rejection_counts.items())),
        "rejected_sample": rejected[:500],
        "rights_boundary": "Only records passing both the factory record contract and existing training-record rights validator are emitted. Compilation does not grant rights, sign approvals, authorize weight updates, or establish mastery.",
        "training_status": "NOT_AUTHORIZED_BY_COMPILATION",
    }
    receipt["receipt_hash_scope"] = "SHA-256 of canonical receipt JSON before receipt_sha256 is added."
    receipt_bytes = _canonical_bytes(receipt)
    receipt["receipt_sha256"] = _sha256_bytes(receipt_bytes)
    _atomic_write(output_dir / "compile_receipt.json", _canonical_bytes(receipt))
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", action="append", type=Path, required=True, help="Authorized-record JSONL input; repeat for multiple sources.")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    receipt = compile_families(args.input, args.output_dir, config_path=args.config)
    print(json.dumps({
        "output_dir": str(args.output_dir), "datasets": len(receipt["output_datasets"]),
        "accepted_unique_records": receipt["accepted_unique_records"],
        "rejected_records": receipt["rejected_records"],
        "training_status": receipt["training_status"],
    }, sort_keys=True))
    return 2 if receipt["accepted_unique_records"] == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
