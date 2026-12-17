#!/usr/bin/env python3
"""Compile authorized JSONL records into deterministic, domain-family candidates.

This is an orchestration layer over the existing rights gate in
tools.build_training_dataset. It does not discover or ingest raw third-party
content, grant rights, create training authorization, or start model training.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from tools.build_training_dataset import validate_record

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config" / "dreamco-dataset-factory.json"
DEFAULT_OUTPUT = ROOT / "artifacts" / "dataset-factory"


def _canonical_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _atomic_write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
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


def load_families(config_path: Path) -> dict[str, set[str]]:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    if config.get("schema") != "dreamco.dataset_factory.v1":
        raise ValueError("unsupported dataset factory schema")
    families: dict[str, set[str]] = {}
    for family in config.get("families", []):
        family_id = family.get("id")
        domains = family.get("domains")
        if not isinstance(family_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,79}", family_id) or family_id in families:
            raise ValueError("family IDs must be unique, lowercase path-safe identifiers")
        if not isinstance(domains, list) or not domains or any(not isinstance(x, str) or not x.strip() for x in domains):
            raise ValueError(f"{family_id}: domains must be a non-empty list of strings")
        families[family_id] = set(domains)
    if not families:
        raise ValueError("dataset factory must define at least one family")
    return families


def _read_inputs(paths: Iterable[Path]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, str]]]:
    accepted: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    input_hashes: list[dict[str, str]] = []
    for path in sorted({p.resolve() for p in paths}, key=lambda p: str(p)):
        if not path.is_file():
            rejected.append({"source": path.name, "line": 0, "reasons": ["input_file_missing"]})
            continue
        raw = path.read_bytes()
        input_hashes.append({"name": path.name, "sha256": _sha256_bytes(raw)})
        for line_number, line in enumerate(raw.decode("utf-8").splitlines(), 1):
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
            accepted.append(dict(row))
    return accepted, rejected, sorted(input_hashes, key=lambda item: (item["name"], item["sha256"]))


def compile_families(
    input_paths: Iterable[Path],
    output_dir: Path,
    *,
    config_path: Path = DEFAULT_CONFIG,
) -> dict[str, Any]:
    """Compile approved records into family/division JSONL without granting rights."""
    families = load_families(config_path)
    records, rejected, input_hashes = _read_inputs(input_paths)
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
    for row in records:
        record_id = row["record_id"]
        if record_id in seen_record_ids:
            rejected.append({
                "source": "validated_input",
                "line": 0,
                "record_id": record_id,
                "reasons": ["duplicate_record_id"],
            })
            continue
        seen_record_ids.add(record_id)
        family_id = family_for_domain.get(row["domain"])
        if family_id is None:
            rejected.append({
                "source": "validated_input",
                "line": 0,
                "record_id": row["record_id"],
                "reasons": ["domain_not_mapped_to_dataset_family"],
            })
            continue
        identity = {
            "family_id": family_id,
            "domain": row["domain"],
            "division_id": row["division_id"],
            "prompt": row["prompt"].strip(),
            "response": row["response"].strip(),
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
        destination = output_dir / relative
        _atomic_write(destination, payload)
        outputs.append({
            "family_id": family_id,
            "division_id": division_id,
            "path": relative.as_posix(),
            "records": len(rows),
            "sha256": _sha256_bytes(payload),
        })

    rejection_counts = Counter(reason for item in rejected for reason in item["reasons"])
    receipt = {
        "schema": "dreamco.dataset_family_compile_receipt.v1",
        "compiler": "tools/compile_dataset_families.py",
        "config_sha256": _sha256_bytes(config_path.read_bytes()),
        "input_files": input_hashes,
        "families_defined": len(families),
        "families_with_output": len({item["family_id"] for item in outputs}),
        "output_datasets": outputs,
        "accepted_unique_records": sum(item["records"] for item in outputs),
        "duplicate_records_skipped": duplicate_count,
        "rejected_records": len(rejected),
        "rejection_reasons": dict(sorted(rejection_counts.items())),
        "rejected_sample": rejected[:500],
        "rights_boundary": "Only records passing the existing training-record rights validator are emitted. Compilation does not grant rights, sign approvals, authorize weight updates, or establish mastery.",
        "training_status": "NOT_AUTHORIZED_BY_COMPILATION",
    }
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
        "output_dir": str(args.output_dir),
        "datasets": len(receipt["output_datasets"]),
        "accepted_unique_records": receipt["accepted_unique_records"],
        "rejected_records": receipt["rejected_records"],
        "training_status": receipt["training_status"],
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
