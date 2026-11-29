"""Build deterministic, division-routed JSONL shards from owner-authored records.

No web scraping, transcript extraction, or automatic rights inference occurs here.
Every source record must pass the existing Stage 01 commercial-training policy gate.
The resulting JSONL is not a signed training manifest and cannot start training alone.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = Path(__file__).with_name("schema.py")
POLICY_GATE_PATH = ROOT / "stages" / "01_policy_gate" / "policy_gate.py"
REGISTRY_PATH = ROOT / "config" / "masterbot-65-registry.json"
POLICY_PATH = ROOT / "contracts" / "license_policy.yaml"
_MODULES = {}


def _load_module(path: Path, name: str):
    if name in _MODULES:
        return _MODULES[name]
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load required module: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    _MODULES[name] = module
    return module


def load_divisions(path: Path = REGISTRY_PATH) -> dict[int, str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    divisions = data.get("divisions")
    if not isinstance(divisions, list) or len(divisions) != 65:
        raise ValueError("canonical division registry must contain exactly 65 divisions")
    result = {}
    for row in divisions:
        division_id, name = row.get("id"), row.get("name")
        if not isinstance(division_id, int) or isinstance(division_id, bool) or not 1 <= division_id <= 65:
            raise ValueError("division IDs must be integers 1..65")
        if division_id in result or not isinstance(name, str) or not name.strip():
            raise ValueError("division IDs must be unique and names non-empty")
        result[division_id] = name
    if set(result) != set(range(1, 66)):
        raise ValueError("division registry must cover every ID from 1 through 65")
    return result


def build_shards(
    records: list[dict[str, Any]],
    *,
    policy_registry: dict[str, Any],
    division_registry: dict[int, str],
) -> dict[str, Any]:
    schema = _load_module(SCHEMA_PATH, "dreamco_curriculum_schema")
    gate = _load_module(POLICY_GATE_PATH, "dreamco_curriculum_policy_gate")
    by_division: dict[int, list[dict[str, Any]]] = defaultdict(list)
    shared: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    rejected: list[dict[str, str]] = []

    for index, raw in enumerate(records, 1):
        try:
            if not isinstance(raw, dict):
                raise ValueError("record must be a JSON object")
            source = raw.get("source_record")
            if not isinstance(source, dict):
                raise ValueError("source_record is required")
            decision = gate.evaluate_source(source, policy_registry, purpose="commercial_training")
            if decision.get("allowed") is not True:
                raise PermissionError(str(decision.get("reason", "BLOCKED_BY_STAGE01_POLICY")))
            division_id = raw.get("division_id")
            if not isinstance(division_id, int) or isinstance(division_id, bool) or division_id not in division_registry:
                raise ValueError("division_id must match the canonical 1..65 registry")
            record_id = str(raw.get("record_id") or "").strip()
            if not record_id or record_id in seen_ids:
                raise ValueError("record_id must be non-empty and unique")
            seen_ids.add(record_id)
            required_source_fields = ("source_id", "source_url", "license_spdx", "license_evidence_path", "license_evidence_sha256")
            if any(not isinstance(source.get(key), str) or not source[key].strip() for key in required_source_fields):
                raise ValueError("source record is missing required item-level license provenance")
            provenance = schema.ProvenanceRecord(
                source_id=source["source_id"],
                source_url=source["source_url"],
                source_revision=str(source.get("source_revision") or source.get("video_id") or source.get("revision") or "unversioned"),
                license_spdx=source["license_spdx"],
                license_evidence_ref=source["license_evidence_path"],
                license_evidence_sha256=source["license_evidence_sha256"].lower(),
                policy_decision_id=str(raw.get("policy_decision_id") or ""),
                policy_tier=str(decision["permission_tier"]),
                attribution_required=source.get("attribution_required") is True,
            )
            safety_data = raw.get("safety") or {}
            safety = schema.SafetyAndCompliance(
                requires_medical_review=safety_data.get("requires_medical_review") is True,
                requires_legal_financial_review=safety_data.get("requires_legal_financial_review") is True,
                pii_scrubbed=safety_data.get("pii_scrubbed") is True,
                safety_review_status=str(safety_data.get("safety_review_status", "pending")),
            )
            record = schema.CurriculumRecord(
                record_id=record_id,
                pillar=schema.KnowledgePillar(raw["pillar"]),
                division_id=division_id,
                subdomain=str(raw["subdomain"]),
                difficulty=int(raw["difficulty"]),
                modality=schema.ModalityType(raw["modality"]),
                prompt=str(raw["prompt"]),
                target_response=str(raw["target_response"]),
                solution_rationale=str(raw["solution_rationale"]),
                verification_method=schema.VerificationMethod(raw["verification_method"]),
                provenance=provenance,
                verification_payload=raw.get("verification_payload") or {},
                onet_task_codes=raw.get("onet_task_codes") or [],
                hf_task_tags=raw.get("hf_task_tags") or [],
                safety=safety,
                rejected_response=raw.get("rejected_response"),
            )
            row = record.to_training_dict()
            row["division_name"] = division_registry[division_id]
            by_division[division_id].append(row)
            shared.append(row)
        except (KeyError, TypeError, ValueError, PermissionError) as exc:
            rejected.append({"line": str(index), "reason": str(exc)})

    return {
        "schema": "dreamco.curriculum_shard_build.v1",
        "division_count": 65,
        "divisions_with_records": len(by_division),
        "accepted_records": len(shared),
        "rejected_records": len(rejected),
        "division_shards": {str(key): value for key, value in sorted(by_division.items())},
        "shared_backbone_shard": shared,
        "rejections": rejected,
        "training_started": False,
        "promotion_authorized": False,
        "note": "Output requires independent signing, hash verification, split isolation, and model-update authorization before train_weights.py can consume it.",
    }


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSONL at line {line_number}") from exc
    return rows


def write_shards(result: dict[str, Any], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    for division_id, rows in result["division_shards"].items():
        target = output / f"division-{int(division_id):02d}.jsonl"
        if target.exists():
            raise FileExistsError(f"refusing to overwrite existing shard: {target}")
        target.write_text("".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    shared_path = output / "shared-backbone.jsonl"
    if shared_path.exists():
        raise FileExistsError(f"refusing to overwrite existing shard: {shared_path}")
    shared_path.write_text("".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in result["shared_backbone_shard"]), encoding="utf-8")
    report = {key: value for key, value in result.items() if key not in {"division_shards", "shared_backbone_shard"}}
    (output / "build-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Owner-authored, provenance-complete JSONL")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--policy", type=Path, default=POLICY_PATH)
    parser.add_argument("--divisions", type=Path, default=REGISTRY_PATH)
    args = parser.parse_args()
    import yaml
    policy = yaml.safe_load(args.policy.read_text(encoding="utf-8")) or {}
    if policy.get("schema") != "dreamco.source_license_policy.v1":
        raise ValueError("unsupported license policy schema")
    result = build_shards(read_jsonl(args.input), policy_registry=policy, division_registry=load_divisions(args.divisions))
    write_shards(result, args.output)
    report = {key: value for key, value in result.items() if key not in {"division_shards", "shared_backbone_shard"}}
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
