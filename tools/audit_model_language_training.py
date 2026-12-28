"""Read-only 120-model language coverage projection; never authorizes training."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from tools.verify_model_fleet_120_checkpoints import FLEET, ROOT, audit_fleet

CATALOG_SCHEMA = "dreamco.buddy_global_programming_language_catalog.v1"
RECEIPT_SCHEMA = "dreamco.model_language_training_receipt.v1"
MAX_JSON = 4 * 1024 * 1024
MAX_LANGUAGES = 4096


def sha256(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def read_object(path: Path) -> tuple[dict[str, Any], str]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_JSON:
        raise ValueError("JSON evidence unavailable, unsafe, or exceeds size limit")
    data = path.read_bytes()
    if len(data) > MAX_JSON:
        raise ValueError("JSON evidence exceeds size limit")

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result

    payload = json.loads(data, object_pairs_hook=unique)
    if not isinstance(payload, dict):
        raise TypeError("JSON evidence must be an object")
    return payload, hashlib.sha256(data).hexdigest()


def catalog_ids(catalog: dict[str, Any]) -> list[str]:
    rows = catalog.get("languages")
    if (
        catalog.get("schema") != CATALOG_SCHEMA
        or not isinstance(rows, list)
        or not 0 < len(rows) <= MAX_LANGUAGES
        or catalog.get("language_count") != len(rows)
    ):
        raise ValueError("language catalog schema or count mismatch")
    ids = [row.get("id") for row in rows if isinstance(row, dict)]
    if (
        len(ids) != len(rows)
        or any(
            not isinstance(value, str)
            or re.fullmatch(r"[a-z0-9][a-z0-9_.+-]{0,79}", value) is None
            for value in ids
        )
        or len(set(ids)) != len(ids)
    ):
        raise ValueError("invalid or duplicate language identity")
    return sorted(ids)


def receipt_path(root: Path, model: dict[str, Any]) -> Path:
    value = model.get("artifacts", {}).get("root")
    if not isinstance(value, str):
        raise TypeError("model artifact root missing")
    relative = Path(value)
    if (
        relative.is_absolute()
        or ".." in relative.parts
        or relative.parts[:2] != ("artifacts", "model-fleet")
    ):
        raise ValueError("invalid model artifact path")
    path = root / relative / "training" / "language_training_receipt.json"
    cursor = root
    for part in path.relative_to(root).parts:
        cursor /= part
        if cursor.is_symlink():
            raise ValueError("symlink in language receipt path")
    return path


def structural_languages(
    model: dict[str, Any],
    artifact: dict[str, Any],
    catalog_sha: str,
    ids: list[str],
    receipt: dict[str, Any],
) -> list[str]:
    if (
        receipt.get("schema") != RECEIPT_SCHEMA
        or receipt.get("model_id") != model.get("model_id")
        or receipt.get("model_version") != model.get("model_version")
        or receipt.get("parameter_count") != model.get("parameter_count_target")
        or receipt.get("catalog_sha256") != catalog_sha
        or not artifact.get("status", "").startswith("STRUCTURALLY_VERIFIED")
        or not sha256(artifact.get("checkpoint_sha256"))
        or not sha256(artifact.get("tokenizer_sha256"))
        or receipt.get("checkpoint_sha256") != artifact["checkpoint_sha256"]
        or receipt.get("tokenizer_sha256") != artifact["tokenizer_sha256"]
        or not isinstance(artifact.get("training_run_id"), str)
        or not artifact["training_run_id"]
        or receipt.get("training_run_id") != artifact["training_run_id"]
        or not sha256(artifact.get("dataset_manifest_sha256"))
        or receipt.get("dataset_manifest_sha256") != artifact["dataset_manifest_sha256"]
        or receipt.get("test_fixture_only") is not False
    ):
        raise ValueError(
            "model, catalog, checkpoint, tokenizer, or fixture binding failed"
        )
    rows = receipt.get("languages")
    if not isinstance(rows, list) or len(rows) > len(ids):
        raise ValueError("invalid language receipt rows")
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            raise TypeError("invalid language receipt row")
        language = row.get("language_id")
        if not isinstance(language, str) or language not in ids or language in seen:
            raise ValueError("unknown or duplicate language ID")
        digests = (
            "train_dataset_sha256",
            "holdout_dataset_sha256",
            "initial_weights_sha256",
            "final_weights_sha256",
            "optimizer_receipt_sha256",
            "rights_receipt_sha256",
        )
        if (
            any(not sha256(row.get(field)) for field in digests)
            or row["train_dataset_sha256"] == row["holdout_dataset_sha256"]
            or row["initial_weights_sha256"] == row["final_weights_sha256"]
            or row["final_weights_sha256"] != artifact["checkpoint_sha256"]
            or row.get("holdout_used_for_training") is not False
            or any(
                type(row.get(field)) is not int or row[field] <= 0
                for field in (
                    "tokenizer_fit_tokens",
                    "packed_train_tokens",
                    "optimizer_steps",
                )
            )
        ):
            raise ValueError("language training lineage incomplete or inconsistent")
        seen.add(language)
    return sorted(seen)


def build_report(
    fleet: dict[str, Any],
    artifacts: dict[str, Any],
    catalog: dict[str, Any],
    catalog_sha: str,
    *,
    root: Path = ROOT,
) -> dict[str, Any]:
    ids = catalog_ids(catalog)
    if not sha256(catalog_sha):
        raise ValueError("catalog digest required")
    models = fleet.get("masterbot_models", []) + fleet.get("domain_models", [])
    if (
        len(fleet.get("masterbot_models", [])) != 65
        or len(fleet.get("domain_models", [])) != 55
    ):
        raise ValueError("expected 65 MasterBots and 55 Domain Models")
    model_ids = [model["model_id"] for model in models]
    if len(set(model_ids)) != 120:
        raise ValueError("model identities must be unique")
    verified = {row["model_id"]: row for row in artifacts.get("results", [])}
    records = []
    for model in models:
        artifact = verified.get(model["model_id"], {})
        valid: list[str] = []
        status = "BLOCKED_MODEL_ARTIFACTS"
        if artifact.get("status", "").startswith("STRUCTURALLY_VERIFIED"):
            try:
                receipt, _ = read_object(receipt_path(root, model))
                valid = structural_languages(model, artifact, catalog_sha, ids, receipt)
                status = "STRUCTURAL_ONLY_PENDING_INDEPENDENT_REVIEW"
            except (OSError, ValueError, TypeError, KeyError):
                status = "BLOCKED_LANGUAGE_RECEIPT"
        records.append(
            {
                "model_id": model["model_id"],
                "model_version": model["model_version"],
                "parameter_count_target": model["parameter_count_target"],
                "status": status,
                "structural_claim_language_ids": valid,
                "missing_language_ids": sorted(set(ids) - set(valid)),
            }
        )
    return {
        "schema": "dreamco.model_language_training_coverage.v1",
        "catalog_sha256": catalog_sha,
        "catalog_language_count": len(ids),
        "model_count": 120,
        "expected_model_language_pairs": 120 * len(ids),
        "structural_claim_pairs": sum(
            len(row["structural_claim_language_ids"]) for row in records
        ),
        "independently_verified_learning_pairs": 0,
        "training_performed": False,
        "training_authorized": False,
        "production_ready": False,
        "status": "BLOCKED_PENDING_INDEPENDENT_EVIDENCE",
        "models": records,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", required=True, type=Path)
    parser.add_argument("--catalog-sha256", required=True)
    args = parser.parse_args()
    catalog, catalog_sha = read_object(args.catalog)
    if catalog_sha != args.catalog_sha256:
        raise ValueError("catalog SHA-256 mismatch")
    fleet, _ = read_object(FLEET)
    report = build_report(fleet, audit_fleet(), catalog, catalog_sha)
    print(json.dumps(report, indent=2))
    return 1  # Structural claims never establish independent learning.


if __name__ == "__main__":
    raise SystemExit(main())
