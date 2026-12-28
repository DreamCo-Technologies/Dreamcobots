"""Fail-closed audit for all 120 independent DreamCo model artifacts.

This tool verifies existing artifacts only. It never creates weights, training
receipts, tokenizer files, courseware, runtime stubs, or approval evidence.
A structurally verified receipt still requires independent audit and release
approval; this command never marks a model production-ready.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

from tools.verify_45m_checkpoints import safetensors_parameter_count

ROOT = Path(__file__).resolve().parents[1]
FLEET = ROOT / "config" / "model-fleet-120-registry.json"
FAMILY_CONTRACTS = {
    "masterbot": (54_342_144, 32_000, 31_732),
    "domain": (45_038_208, 512, 244),
}


def expected_family_contract(scope: str) -> tuple[int, int, int]:
    try:
        return FAMILY_CONTRACTS[scope]
    except KeyError as exc:
        raise ValueError(f"unknown model family: {scope}") from exc


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _is_sha(value: Any) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def verify_one(model: dict[str, Any], scope: str) -> dict[str, Any]:
    model_id = model.get("model_id")
    root_value = (model.get("artifacts") or {}).get("root")
    if not isinstance(model_id, str) or not model_id or not isinstance(root_value, str):
        raise ValueError("model identity and artifact root are required")
    root = ROOT / root_value
    weights = root / "weights" / "model.safetensors"
    tokenizer = root / "tokenizer" / "tokenizer.json"
    receipt = root / "training" / "training_receipt.json"
    for artifact in (weights, tokenizer, receipt):
        if not artifact.is_file() or artifact.stat().st_size == 0:
            raise ValueError(f"required artifact missing: {artifact.relative_to(ROOT)}")

    expected_parameters, expected_vocab, expected_merges = expected_family_contract(
        scope
    )
    if model.get("parameter_count_target") != expected_parameters:
        raise ValueError(f"{scope} registry target must equal {expected_parameters:,}")
    parameter_count = safetensors_parameter_count(weights)
    if parameter_count != expected_parameters:
        raise ValueError(
            f"measured parameter count {parameter_count} != registered target {expected_parameters}"
        )

    tokenizer_data = json.loads(tokenizer.read_text(encoding="utf-8"))
    schema = tokenizer_data.get("schema")
    if schema != "dreamco.local_byte_tokenizer.v3":
        raise ValueError(
            "canonical model tokenizers must use the train-split corpus-learned native BPE schema"
        )
    learned = tokenizer_data.get("learned_tokens", {})
    learned_ids = set(learned.values()) if isinstance(learned, dict) else set()
    valid_tokenizer = (
        tokenizer_data.get("vocab_size") == expected_vocab
        and tokenizer_data.get("byte_offset") == 12
        and len(tokenizer_data.get("special_tokens", {})) == 12
        and len(tokenizer_data.get("merges", [])) == expected_merges
        and len(learned) == expected_merges
        and learned_ids == set(range(268, expected_vocab))
        and tokenizer_data.get("tokenizer_learned_from_corpus") is True
        and tokenizer_data.get("byte_fallback") is True
    )
    if not valid_tokenizer:
        raise ValueError(
            f"tokenizer does not satisfy the {expected_vocab}-token train-split BPE contract"
        )
    if schema == "dreamco.local_byte_tokenizer.v3":
        import sys

        native_path = str(ROOT / "stages" / "05_model_foundry")
        if native_path not in sys.path:
            sys.path.insert(0, native_path)
        from local_byte_tokenizer import LocalByteTokenizer

        loaded_tokenizer = LocalByteTokenizer.from_pretrained(tokenizer.parent)
        if (
            len(loaded_tokenizer) != expected_vocab
            or len(loaded_tokenizer.merges) != expected_merges
        ):
            raise ValueError(
                "native byte-BPE tokenizer merge sequence failed runtime validation"
            )

    evidence = json.loads(receipt.read_text(encoding="utf-8"))
    if not isinstance(evidence, dict) or evidence.get("model_id") != model_id:
        raise ValueError(
            "training receipt model_id does not match this registry identity"
        )
    if evidence.get("parameter_count") != expected_parameters:
        raise ValueError(
            "training receipt parameter_count does not match the registered family target"
        )
    steps = evidence.get("steps_completed")
    if type(steps) is not int or steps < 100:
        raise ValueError("steps_completed must be an integer >= 100")
    for field in (
        "training_run_id",
        "dataset_manifest_sha256",
        "training_config_sha256",
    ):
        if not isinstance(evidence.get(field), str) or not evidence[field].strip():
            raise ValueError(f"{field} is required")
    for field in ("dataset_manifest_sha256", "training_config_sha256"):
        if not _is_sha(evidence[field]):
            raise ValueError(f"{field} must be a lowercase SHA-256")
    for field, artifact in (
        ("checkpoint_sha256", weights),
        ("tokenizer_sha256", tokenizer),
    ):
        if not _is_sha(evidence.get(field)) or sha256(artifact) != evidence[field]:
            raise ValueError(f"{field} is missing or does not match its artifact")
    losses = evidence.get("loss_history")
    if (
        not isinstance(losses, list)
        or len(losses) < 2
        or any(
            type(value) not in (int, float) or not math.isfinite(value) or value < 0
            for value in losses
        )
        or losses[-1] >= losses[0]
    ):
        raise ValueError(
            "loss_history must contain finite non-negative observations with final loss below initial loss"
        )
    holdout = evidence.get("private_holdout_evaluation") or {}
    if (
        holdout.get("status") != "PASS"
        or not _is_sha(holdout.get("dataset_sha256"))
        or not isinstance(holdout.get("independent_evaluator_attestation"), str)
        or not holdout["independent_evaluator_attestation"].strip()
    ):
        raise ValueError(
            "separate private holdout pass and independent evaluator attestation are required"
        )
    return {
        "model_scope": scope,
        "model_id": model_id,
        "status": "STRUCTURALLY_VERIFIED_PENDING_INDEPENDENT_AUDIT",
        "parameter_count": parameter_count,
        "steps_completed": steps,
        "initial_loss": losses[0],
        "final_loss": losses[-1],
        "checkpoint_sha256": evidence["checkpoint_sha256"],
        "tokenizer_sha256": evidence["tokenizer_sha256"],
        "training_run_id": evidence["training_run_id"],
        "dataset_manifest_sha256": evidence["dataset_manifest_sha256"],
    }


def audit_fleet(registry_path: Path = FLEET) -> dict[str, Any]:
    fleet = json.loads(registry_path.read_text(encoding="utf-8"))
    masterbots = fleet.get("masterbot_models", [])
    domains = fleet.get("domain_models", [])
    if (
        len(masterbots) != 65
        or len(domains) != 55
        or fleet.get("canonical_model_count") != 120
    ):
        raise ValueError(
            "model fleet registry must contain exactly 65 MasterBots and 55 domain models"
        )
    models = [("masterbot", row) for row in masterbots] + [
        ("domain", row) for row in domains
    ]
    ids = [row.get("model_id") for _, row in models]
    roots = [(row.get("artifacts") or {}).get("root") for _, row in models]
    if len(set(ids)) != 120 or len(set(roots)) != 120:
        raise ValueError("all 120 model IDs and artifact roots must be unique")
    results = []
    for scope, model in models:
        try:
            results.append(verify_one(model, scope))
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            results.append(
                {
                    "model_scope": scope,
                    "model_id": model.get("model_id"),
                    "status": "BLOCKED",
                    "reason": str(exc),
                }
            )
    verified = sum(row["status"].startswith("STRUCTURALLY_VERIFIED") for row in results)
    fleet_status = "BLOCKED"
    if verified == 120:
        fleet_status = "ALL_ARTIFACTS_STRUCTURALLY_VERIFIED_PENDING_INDEPENDENT_AUDIT"
    return {
        "schema": "dreamco.model_fleet_120_checkpoint_audit.v1",
        "canonical_model_count": 120,
        "masterbot_model_count": 65,
        "domain_model_count": 55,
        "verified_artifact_count": verified,
        "blocked_model_count": 120 - verified,
        "fleet_status": fleet_status,
        "training_performed": False,
        "weights_modified": False,
        "production_release_performed": False,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, default=FLEET)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = audit_fleet(args.registry)
    rendered = json.dumps(report, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if report["fleet_status"] != "BLOCKED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
