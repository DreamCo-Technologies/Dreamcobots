"""Materialize review-only Bootcamp foundation candidates for all 120 model identities.

The 65 MasterBots and 55 domain models remain separate training targets. This
builder reuses only DreamCo-authored seed lessons, creates independent
candidate manifests per target, and never grants rights or starts training.
Domain-specialist examples are deliberately marked NOT_POPULATED until
domain-specific original lessons are authored and reviewed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
# Direct script execution puts tools/ at sys.path[0]; add the repository root
# before importing the existing first-party seed builder.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.build_canonical_120_division_catalog import (
    DOMAIN_PARAMETERS,
    MASTERBOT_PARAMETERS,
)
from tools.build_dreamco_bootcamp_seed_data import (
    DEFAULT_SOURCE,
    build_candidate,
    build_dataset_card,
    load_jsonl,
)

FLEET = ROOT / "config/model-fleet-120-registry.json"
DOMAINS = ROOT / "config/domain-55-training-registry.json"
CATALOG = ROOT / "config/generated/canonical-120-division-catalog.json"
HEX64 = re.compile(r"^[0-9a-f]{64}$")


def _canonical(rows: list[dict[str, Any]]) -> bytes:
    return b"".join(
        (json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")
        for row in rows
    )


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise TypeError(f"{path}: expected JSON object")
    return value


def _validate_target(target: dict[str, Any], expected_type: str) -> None:
    if target.get("division_type") != expected_type:
        raise ValueError("canonical target type mismatch")
    if target.get("model_status") != "SPECIFIED_NOT_TRAINED":
        raise ValueError("candidate builder requires untrained canonical targets")
    family_parameters = {"masterbot": MASTERBOT_PARAMETERS, "domain": DOMAIN_PARAMETERS}
    if (
        expected_type not in family_parameters
        or target.get("parameter_count_target") != family_parameters[expected_type]
    ):
        raise ValueError("canonical model parameter target must match its family")
    if target.get("shared_trainable_weights") is not False:
        raise ValueError("shared trainable weights are not permitted")
    if target.get("adapter_only_qualifies") is not False:
        raise ValueError(
            "adapter-only artifacts cannot satisfy an independent model target"
        )
    if target.get("independent_initialization") is not True:
        raise ValueError("independent model initialization is required")
    if not isinstance(target.get("division_id"), str) or not target["division_id"]:
        raise ValueError("canonical division_id is required")
    if not isinstance(target.get("model_id"), str) or not target["model_id"]:
        raise ValueError("canonical model_id is required")


def build_all_candidates(
    examples: list[dict[str, Any]],
    fleet: dict[str, Any],
    domain_registry: dict[str, Any],
    catalog: dict[str, Any],
) -> dict[str, Any]:
    if fleet.get("canonical_model_count") != 120:
        raise ValueError("model fleet must declare exactly 120 model identities")
    masterbots = fleet.get("masterbot_models")
    fleet_domains = fleet.get("domain_models")
    domains = domain_registry.get("domains")
    divisions = catalog.get("divisions")
    if not isinstance(masterbots, list) or len(masterbots) != 65:
        raise ValueError("fleet registry must contain 65 MasterBot models")
    if not isinstance(fleet_domains, list) or len(fleet_domains) != 55:
        raise ValueError("fleet registry must contain 55 domain models")
    if (
        domain_registry.get("canonical_count") != 55
        or not isinstance(domains, list)
        or len(domains) != 55
    ):
        raise ValueError("domain registry must contain 55 independent domain models")
    if (
        catalog.get("schema") != "dreamco.canonical_120_division_catalog.v1"
        or len(divisions or []) != 120
    ):
        raise ValueError("a validated canonical 120-division catalog is required")
    if {row.get("model_id") for row in fleet_domains} != {
        row.get("model_id") for row in domains
    }:
        raise ValueError("domain registry and model fleet identities do not match")

    catalog_by_id = {row.get("division_id"): row for row in divisions}
    if len(catalog_by_id) != 120:
        raise ValueError("canonical catalog division IDs must be unique")
    if sum(row.get("division_type") == "masterbot" for row in divisions) != 65:
        raise ValueError("canonical catalog must contain 65 MasterBot identities")
    if sum(row.get("division_type") == "domain" for row in divisions) != 55:
        raise ValueError("canonical catalog must contain 55 domain identities")

    masterbot_by_id = {int(row["masterbot_id"]): row for row in masterbots}
    domain_by_id = {str(row["domain_id"]): row for row in domains}
    if len(masterbot_by_id) != 65 or len(domain_by_id) != 55:
        raise ValueError("source model registries contain duplicate identities")

    target_records: list[dict[str, Any]] = []
    for row in divisions:
        kind = row["division_type"]
        _validate_target(row, kind)
        if kind == "masterbot":
            match = re.fullmatch(r"masterbot-(\d{3})", row["division_id"])
            if not match:
                raise ValueError("invalid MasterBot division identity")
            ident = int(match.group(1))
            source = masterbot_by_id.get(ident)
            if (
                not source
                or source.get("model_id") != row["model_id"]
                or source.get("masterbot_name") != row["division_name"]
            ):
                raise ValueError(
                    "MasterBot catalog entry does not match source fleet registry"
                )
            target_records.append(
                {
                    "division_id": row["division_id"],
                    "division_type": kind,
                    "target_id": ident,
                    "target_name": row["division_name"],
                    "model_id": row["model_id"],
                    "catalog_record": row,
                }
            )
        elif kind == "domain":
            domain_id = row["division_id"].removeprefix("domain-")
            source = domain_by_id.get(domain_id)
            if (
                not source
                or source.get("model_id") != row["model_id"]
                or source.get("domain_name") != row["division_name"]
            ):
                raise ValueError(
                    "domain catalog entry does not match source domain registry"
                )
            target_records.append(
                {
                    "division_id": row["division_id"],
                    "division_type": kind,
                    "target_id": domain_id,
                    "target_name": row["division_name"],
                    "model_id": row["model_id"],
                    "catalog_record": row,
                }
            )
        else:
            raise ValueError("unsupported canonical division type")

    if len(target_records) != 120:
        raise ValueError("all 120 independent training targets must be represented")
    if len({row["model_id"] for row in target_records}) != 120:
        raise ValueError("model IDs must remain independent and unique")

    masterbot_registry = {
        "divisions": [
            {"id": row["target_id"], "name": row["target_name"]}
            for row in target_records
            if row["division_type"] == "masterbot"
        ]
    }
    domain_registry_for_builder = {
        "divisions": [
            {"id": index, "name": row["target_name"]}
            for index, row in enumerate(
                (item for item in target_records if item["division_type"] == "domain"),
                start=1,
            )
        ]
    }

    candidates: list[dict[str, Any]] = []
    for target in target_records:
        if target["division_type"] == "masterbot":
            rows, manifest = build_candidate(
                examples, target["target_id"], masterbot_registry
            )
        else:
            index = next(
                i
                for i, item in enumerate(
                    (
                        item
                        for item in target_records
                        if item["division_type"] == "domain"
                    ),
                    start=1,
                )
                if item["target_id"] == target["target_id"]
            )
            rows, manifest = build_candidate(
                examples,
                index,
                domain_registry_for_builder,
                expected_count=55,
                target_label="domain-model",
            )
            rows = [
                {
                    **{
                        key: value
                        for key, value in row.items()
                        if key != "masterbot_id"
                    },
                    "domain_model_id": target["target_id"],
                    "division_id": target["division_id"],
                    "division_type": "domain",
                }
                for row in rows
            ]
            manifest["primary_domain_id"] = target["target_id"]
            manifest["primary_domain_name"] = target["target_name"]
            manifest["dataset_id"] = (
                f"dreamco.bootcamp.core.v1.domain-{target['target_id']}"
            )
        if target["division_type"] == "masterbot":
            rows = [
                {
                    **row,
                    "division_id": target["division_id"],
                    "division_type": "masterbot",
                }
                for row in rows
            ]
            manifest["dataset_id"] = (
                f"dreamco.bootcamp.core.v1.masterbot-{target['target_id']:03d}"
            )

        payload = _canonical(rows)
        manifest.update(
            {
                "division_id": target["division_id"],
                "division_type": target["division_type"],
                "target_model_id": target["model_id"],
                "target_name": target["target_name"],
                "candidate_sha256": _sha(payload),
                "specialization_status": (
                    "NOT_POPULATED_MASTERBOT_SPECIFIC_LESSONS_REQUIRED"
                    if target["division_type"] == "masterbot"
                    else "NOT_POPULATED_DOMAIN_SPECIFIC_LESSONS_REQUIRED"
                ),
                "dataset_quality_status": "SEED_ONLY_INSUFFICIENT_FOR_MODEL_TRAINING",
                "training_readiness_status": "BLOCKED_INSUFFICIENT_SPECIALIST_DATA_AND_PENDING_REVIEW",
                "candidate_scope": "SHARED_FOUNDATION_ONLY",
                "training_approved": False,
                "training_started": False,
                "weights_trained": False,
                "eligible_for_training": False,
                "rights_status": "PENDING_HUMAN_REVIEW",
                "human_review_required": True,
                "owner_assignment_review_required": True,
                "independent_model_target": True,
                "shared_trainable_weights": False,
                "parameter_count_target": target["catalog_record"][
                    "parameter_count_target"
                ],
            }
        )
        manifest["split_manifest"] = {
            f"{split}_sha256": _sha(
                _canonical([row for row in rows if row["split"] == split])
            )
            for split in ("train", "validation", "test")
        }
        card = build_dataset_card(
            manifest, f"candidates/{target['division_id']}/dataset.jsonl"
        )
        card.update(
            {
                "division_id": target["division_id"],
                "division_type": target["division_type"],
                "target_model_id": target["model_id"],
                "specialization_status": manifest["specialization_status"],
                "dataset_quality_status": "SEED_ONLY_INSUFFICIENT_FOR_MODEL_TRAINING",
                "training_readiness_status": "BLOCKED_INSUFFICIENT_SPECIALIST_DATA_AND_PENDING_REVIEW",
                "candidate_scope": "SHARED_FOUNDATION_ONLY",
                "ai_training_allowed": False,
                "training_approved": False,
                "content_rights_verified": False,
                "owner_assignment_verified": False,
                "contributor_rights_verified": False,
                "privacy_review": "NOT_STARTED",
            }
        )
        if target["division_type"] == "domain":
            manifest.pop("primary_masterbot_id", None)
            manifest.pop("primary_masterbot_name", None)
            card.pop("primary_masterbot_id", None)
            card["primary_domain_id"] = target["target_id"]
        candidates.append(
            {
                "division_id": target["division_id"],
                "division_type": target["division_type"],
                "target_model_id": target["model_id"],
                "dataset_id": manifest["dataset_id"],
                "rows": rows,
                "manifest": manifest,
                "card": card,
            }
        )

    if len({item["dataset_id"] for item in candidates}) != 120:
        raise ValueError("every model identity must have a unique dataset candidate")
    if len({item["manifest"]["candidate_sha256"] for item in candidates}) != 120:
        raise ValueError(
            "every target must have a distinct, target-bound candidate artifact"
        )
    total_rows = sum(len(item["rows"]) for item in candidates)
    return {
        "schema": "dreamco.bootcamp_120_candidate_build.v1",
        "status": "REVIEW_ONLY_NO_DATASET_INGESTION_NO_TRAINING",
        "target_counts": {"masterbots": 65, "domain_models": 55, "total": 120},
        "seed_example_count": len(examples),
        "candidate_dataset_count": len(candidates),
        "candidate_row_count": total_rows,
        "candidate_scope": "SHARED_FOUNDATION_ONLY",
        "domain_specialization_status": "NOT_POPULATED_REQUIRES_ORIGINAL_DOMAIN_LESSONS",
        "dataset_quality_status": "SEED_ONLY_INSUFFICIENT_FOR_MODEL_TRAINING",
        "training_readiness_status": "BLOCKED_INSUFFICIENT_SPECIALIST_DATA_AND_PENDING_REVIEW",
        "training_approved": False,
        "training_started": False,
        "weights_trained": False,
        "candidates": candidates,
    }


def write_candidates(result: dict[str, Any], output_dir: Path) -> dict[str, Any]:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(
            f"refusing to overwrite non-empty output directory: {output_dir}"
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    for item in result["candidates"]:
        target_dir = output_dir / item["division_id"]
        target_dir.mkdir(parents=True, exist_ok=False)
        data = _canonical(item["rows"])
        (target_dir / "dataset.jsonl").write_bytes(data)
        (target_dir / "manifest.json").write_text(
            json.dumps(item["manifest"], indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        (target_dir / "dataset-card.json").write_text(
            json.dumps(item["card"], indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    summary = {key: value for key, value in result.items() if key != "candidates"}
    summary["candidates"] = [
        {
            key: item[key]
            for key in ("division_id", "division_type", "target_model_id", "dataset_id")
        }
        | {
            "candidate_sha256": item["manifest"]["candidate_sha256"],
            "example_count": item["manifest"]["example_count"],
        }
        for item in result["candidates"]
    ]
    (output_dir / "build-report.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--fleet", type=Path, default=FLEET)
    parser.add_argument("--domains", type=Path, default=DOMAINS)
    parser.add_argument("--catalog", type=Path, default=CATALOG)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = build_all_candidates(
        load_jsonl(args.source),
        _load(args.fleet),
        _load(args.domains),
        _load(args.catalog),
    )
    summary = write_candidates(result, args.out)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
