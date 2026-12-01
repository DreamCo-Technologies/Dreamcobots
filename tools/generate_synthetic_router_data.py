#!/usr/bin/env python3
"""Generate deterministic first-party synthetic division-routing examples.

Only canonical DreamCo division metadata is used. The default output is NOT
training-authorized. Pass --owner-approved only after the owner explicitly
authorizes this synthetic dataset for the lightweight router experiment.
This generator creates routing examples, not subject-matter Bootcamp lessons.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

GENERATOR_VERSION = "1.0.0"
TRAIN_TEMPLATES = (
    "A request needs help with {focus}. Which specialist division should receive it?",
    "Route a task to {operation} work for this business outcome: {outcome}. Identify the owning domain.",
    "A user needs an end-to-end plan for {focus}; select the responsible division.",
    "The team must handle this problem: {purpose} What division is accountable?",
    "Choose the domain that can deliver this result: {outcome}.",
    "A request touches {focus} and needs safe specialist handling. Which division owns it?",
    "An operator asks for {operation} support in a field described as {focus}. Select the domain.",
    "Which specialist team should prepare guidance for this responsibility: {purpose}",
    "The desired result is {outcome}; route the request to the matching division.",
    "A user wants help with {focus} while observing this constraint: {boundary}. Which domain should handle it?",
    "Assign this work to the domain with expertise in {focus}; avoid crossing this boundary: {boundary}.",
    "Identify the division that supports {operation} work for {purpose}.",
)
HOLDOUT_TEMPLATES = (
    "Given this request: {purpose}. Its intended result is {outcome}. Which division should take ownership?",
    "A project concerns {focus} but must not exceed this scope: {boundary}. Choose the accountable domain.",
    "Route the case based on its main responsibility: {outcome}. Which specialist division fits best?",
)


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _decode_ts_string(value: str) -> str:
    return json.loads('"' + value + '"')


def parse_profiles(source: str) -> dict[str, dict[str, Any]]:
    """Read the literal profile records from the canonical TypeScript contract."""
    result: dict[str, dict[str, Any]] = {}
    block_pattern = re.compile(
        r"^  ([A-Za-z][A-Za-z0-9]*): \{\s*(.*?)^  \},",
        re.MULTILINE | re.DOTALL,
    )
    for match in block_pattern.finditer(source):
        name, body = match.groups()
        fields: dict[str, Any] = {}
        for key in ("purpose", "outcome", "boundary"):
            field_match = re.search(
                rf'^\s+{key}:\s*"((?:\\.|[^"\\])*)",',
                body,
                re.MULTILINE,
            )
            if field_match:
                fields[key] = _decode_ts_string(field_match.group(1))
        areas_match = re.search(
            r"^\s+focusAreas:\s*\[(.*?)\]",
            body,
            re.MULTILINE | re.DOTALL,
        )
        if areas_match:
            fields["focus_areas"] = [
                _decode_ts_string(item)
                for item in re.findall(r'"((?:\\.|[^"\\])*)"', areas_match.group(1))
            ]
        if all(fields.get(key) for key in ("purpose", "outcome", "boundary")) and fields.get("focus_areas"):
            result[name] = fields
    return result


def build_records(
    divisions: list[dict[str, Any]],
    profiles: dict[str, dict[str, Any]],
    *,
    owner_approved: bool,
    source_hashes: dict[str, str],
) -> list[dict[str, Any]]:
    if len(divisions) != 55:
        raise ValueError(f"canonical domain registry must contain exactly 55 divisions; found {len(divisions)}")
    records = []
    rights = "dreamco_generated_internal" if owner_approved else "pending_owner_attestation"
    license_name = "dreamco_generated_internal" if owner_approved else "pending_owner_attestation"
    templates = [(f"train_{i:02d}", template, "train") for i, template in enumerate(TRAIN_TEMPLATES)]
    templates += [(f"holdout_{i:02d}", template, "holdout") for i, template in enumerate(HOLDOUT_TEMPLATES)]
    for division in divisions:
        division_id = division.get("id")
        name = division.get("name")
        profile = profiles.get(name)
        operations = division.get("capability_operations")
        if not isinstance(division_id, str) or not division_id or not isinstance(name, str) or not profile:
            raise ValueError(f"division profile missing or malformed: {division!r}")
        if not isinstance(operations, list) or not operations:
            raise ValueError(f"division has no capability operations: {division_id}")
        for index, (template_id, template, split) in enumerate(templates):
            focus = profile["focus_areas"][index % len(profile["focus_areas"])]
            operation = operations[index % len(operations)]
            prompt = template.format(
                focus=focus,
                operation=operation,
                purpose=profile["purpose"],
                outcome=profile["outcome"],
                boundary=profile["boundary"],
            )
            identity = f"{division_id}|{template_id}|{prompt}".encode("utf-8")
            record_id = sha256_bytes(identity)
            records.append({
                "schema": "dreamco.synthetic_division_router_task.v1",
                "record_id": record_id,
                "prompt": prompt,
                "division": division_id,
                "target_route": f"division:{division_id}",
                "operation": operation,
                "split": split,
                "template_family": template_id,
                "synthetic": True,
                "rights_status": rights,
                "training_rights": rights,
                "license": license_name,
                "training_authorized": owner_approved,
                "source_type": "dreamco_first_party_synthetic_from_canonical_metadata",
                "source_metadata_only": True,
                "source_refs": [
                    {"path": path, "sha256": digest}
                    for path, digest in sorted(source_hashes.items())
                ],
                "generator": {"name": "generate_synthetic_router_data.py", "version": GENERATOR_VERSION},
                "approval": {
                    "owner_approved": owner_approved,
                    "approval_mode": "explicit_cli_flag" if owner_approved else "not_approved",
                    "cryptographic_signature": "not_present",
                },
            })
    return records


def load_canonical_sources(root: Path) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], dict[str, str]]:
    registry_path = root / "config/generated/division-reconciliation.json"
    contract_path = root / "shared/division-production-contract.ts"
    registry_raw = registry_path.read_bytes()
    contract_raw = contract_path.read_bytes()
    registry = json.loads(registry_raw)
    divisions = registry.get("domain_divisions")
    if not isinstance(divisions, list):
        raise ValueError("canonical division reconciliation has no domain_divisions list")
    profiles = parse_profiles(contract_raw.decode("utf-8"))
    source_hashes = {
        registry_path.relative_to(root).as_posix(): sha256_bytes(registry_raw),
        contract_path.relative_to(root).as_posix(): sha256_bytes(contract_raw),
    }
    return divisions, profiles, source_hashes


def write_dataset(root: Path, output: Path, manifest_path: Path, owner_approved: bool) -> dict[str, Any]:
    divisions, profiles, source_hashes = load_canonical_sources(root)
    records = build_records(divisions, profiles, owner_approved=owner_approved, source_hashes=source_hashes)
    encoded = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in records).encode("utf-8")
    output_path = (root / output).resolve()
    manifest_file = (root / manifest_path).resolve()
    if not output_path.is_relative_to(root.resolve()) or not manifest_file.is_relative_to(root.resolve()):
        raise ValueError("output paths must remain inside the repository root")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(encoded)
    train_count = sum(row["split"] == "train" for row in records)
    holdout_count = sum(row["split"] == "holdout" for row in records)
    manifest = {
        "schema": "dreamco.synthetic_router_dataset_manifest.v1",
        "dataset_id": "dreamco-55-division-synthetic-router-v1",
        "dataset_sha256": sha256_bytes(encoded),
        "source_hashes": source_hashes,
        "division_count": len(divisions),
        "record_count": len(records),
        "train_count": train_count,
        "holdout_count": holdout_count,
        "records_per_division": len(TRAIN_TEMPLATES) + len(HOLDOUT_TEMPLATES),
        "owner_approved": owner_approved,
        "training_authorized": owner_approved,
        "rights_status": "dreamco_generated_internal" if owner_approved else "pending_owner_attestation",
        "cryptographic_signature": "not_present",
        "holdout_policy": "three reserved prompt families per division; no template family overlap with train",
        "holdout_scope": "template_generalization_only_shared_source_metadata_not_independent_subject_matter_holdout",
        "certification_limit": "A synthetic routing baseline PASS does not certify Bootcamp mastery, factual expertise, or production readiness.",
        "truth_boundary": "Synthetic division-routing classification data only; not Bootcamp subject-matter knowledge, factual mastery, or a neural model update.",
    }
    manifest_file.parent.mkdir(parents=True, exist_ok=True)
    manifest_file.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--output", type=Path, default=Path("data/curriculum/generated_router_tasks.jsonl"))
    parser.add_argument("--manifest", type=Path, default=Path("evidence/router-synthetic/manifest.json"))
    parser.add_argument("--owner-approved", action="store_true", help="Explicitly mark this generated dataset as owner-approved for the lightweight router baseline.")
    args = parser.parse_args()
    report = write_dataset(args.root.resolve(), args.output, args.manifest, args.owner_approved)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
