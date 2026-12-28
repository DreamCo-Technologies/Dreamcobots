"""Opt-in causal pretraining, supervised fine-tuning and DPO weight training.

No data is downloaded. Every run verifies an Ed25519-signed dataset manifest,
checks every dataset hash and deterministic split, and requires an explicit
weight-update authorization reference before optimizer steps can begin.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

try:
    from .guardrails import assert_training_split as _assert_training_split
    from .guardrails import (
        iter_authorized_records,
        require_division_tokenizer,
        require_model_authorization,
        require_network_namespace_isolation,
        verify_signed_manifest,
        verify_signed_shard_manifest,
    )
    from .guardrails import network_namespace_isolated as _network_namespace_isolated
except ImportError:  # direct script invocation from this directory
    from guardrails import assert_training_split as _assert_training_split
    from guardrails import (
        iter_authorized_records,
        require_division_tokenizer,
        require_model_authorization,
        require_network_namespace_isolation,
        verify_signed_manifest,
        verify_signed_shard_manifest,
    )
    from guardrails import network_namespace_isolated as _network_namespace_isolated

assert_training_split = _assert_training_split
network_namespace_isolated = _network_namespace_isolated

try:
    from .run_ticket import verify_run_ticket
except ImportError:
    from run_ticket import verify_run_ticket

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from buddy.models.architecture_contract import require_resolved_architecture
from buddy.training.training_gate import (
    TrainingReadinessGate,
    trusted_key_fingerprints_from_env,
)


def tokenizer_digest(path: Path) -> str:
    names = {
        "tokenizer.json",
        "tokenizer_config.json",
        "special_tokens_map.json",
        "added_tokens.json",
        "vocab.json",
        "merges.txt",
        "tokenizer.model",
        "spiece.model",
        "foundry-tokenizer-manifest.json",
    }
    files = sorted(
        (item for item in path.rglob("*") if item.is_file() and item.name in names),
        key=lambda item: item.relative_to(path).as_posix(),
    )
    if not files:
        raise ValueError("tokenizer directory has no recognized tokenizer artifacts")
    digest = hashlib.sha256()
    for item in files:
        digest.update(item.relative_to(path).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(item.read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def safetensors_digest(folder: Path) -> str | None:
    """Hash a stable, unambiguous ordered list of weight filenames and bytes."""
    files = sorted(folder.glob("*.safetensors"), key=lambda item: item.name)
    if not files:
        return None
    digest = hashlib.sha256()
    for item in files:
        digest.update(item.name.encode("utf-8"))
        digest.update(b"\0")
        with item.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        digest.update(b"\0")
    return digest.hexdigest()


def validate_120_target_recipe(recipe: dict[str, Any]) -> None:
    """Bind a native recipe to one of the 65 MasterBots or 55 separate domain models."""
    root = Path(__file__).resolve().parents[2]
    fleet_path = root / "config" / "model-fleet-120-registry.json"
    domain_path = root / "config" / "domain-55-training-registry.json"
    fleet = json.loads(fleet_path.read_text(encoding="utf-8"))
    domain_registry = json.loads(domain_path.read_text(encoding="utf-8"))
    if str(fleet.get("version", "")) != recipe.get("training_target_registry_version"):
        raise PermissionError(
            "recipe v3 is pinned to a different 120-target model registry version"
        )
    if str(domain_registry.get("version", "")) != recipe.get(
        "domain_training_registry_version"
    ):
        raise PermissionError(
            "recipe v3 is pinned to a different 55-domain registry version"
        )
    if (
        len(fleet.get("masterbot_models", [])) != 65
        or len(fleet.get("domain_models", [])) != 55
    ):
        raise PermissionError(
            "recipe v3 requires the separate 65 MasterBot plus 55 domain-model registry"
        )
    if domain_registry.get("independent_models") is not True:
        raise PermissionError("recipe v3 requires 55 independently owned domain models")
    independence = fleet.get("independence") or {}
    required_flags = (
        "full_weight_per_model",
        "independent_initialization",
        "independent_tokenizer_artifact",
        "independent_dataset_lineage",
        "independent_optimizer_state",
        "independent_checkpoint",
        "independent_holdout",
    )
    if any(independence.get(flag) is not True for flag in required_flags):
        raise PermissionError(
            "recipe v3 requires every independent full-weight artifact and training flag"
        )
    if independence.get("shared_trainable_weights_allowed") is not False:
        raise PermissionError("recipe v3 prohibits shared trainable backbones")
    seed_policy = fleet.get("training_seed_policy") or {}
    if (
        seed_policy.get("algorithm") != "fixed_disjoint_ranges_v1"
        or seed_policy.get("masterbot_seed_base") != 42000
        or seed_policy.get("domain_seed_base") != 52000
        or seed_policy.get("unique_across_all_120_targets") is not True
    ):
        raise PermissionError(
            "recipe v3 requires the approved disjoint 120-target seed policy"
        )

    kind = recipe.get("training_target_kind")
    target_id = recipe.get("training_target_id")
    if (
        kind not in {"masterbot", "domain_model"}
        or not isinstance(target_id, str)
        or not target_id
    ):
        raise ValueError(
            "recipe v3 must identify a masterbot or domain_model training target"
        )

    if kind == "masterbot":
        if not re.fullmatch(r"\d{3}", target_id):
            raise ValueError(
                "MasterBot training_target_id must be a zero-padded three-digit ID"
            )
        number = int(target_id)
        target = next(
            (
                row
                for row in fleet["masterbot_models"]
                if row.get("masterbot_id") == number
            ),
            None,
        )
        if target is None:
            raise ValueError(
                "recipe v3 MasterBot target is absent from the canonical 65-model registry"
            )
        expected_seed = 42000 + number
        name = target["masterbot_name"]
    else:
        target = next(
            (
                row
                for row in fleet["domain_models"]
                if row.get("domain_id") == target_id
            ),
            None,
        )
        if target is None:
            raise ValueError(
                "recipe v3 domain target is absent from the canonical 55-model registry"
            )
        domain_rows = domain_registry.get("domains", [])
        domain = next(
            (row for row in domain_rows if row.get("domain_id") == target_id), None
        )
        if domain is None:
            raise ValueError(
                "recipe v3 domain target is absent from the separate domain-training registry"
            )
        index = next(
            i
            for i, row in enumerate(fleet["domain_models"], start=1)
            if row.get("domain_id") == target_id
        )
        expected_seed = 52000 + index
        name = target["domain_name"]
        for key in ("model_id", "model_version", "training_seed"):
            if target.get(key) != domain.get(key):
                raise PermissionError(f"recipe v3 domain registry mismatch for {key}")
        if target.get("artifacts", {}).get("root") != domain.get("artifacts", {}).get(
            "root"
        ):
            raise PermissionError(
                "recipe v3 domain artifact root differs between the two independent registries"
            )
        mapping = domain.get("masterbot_mapping", {})
        if target.get("masterbot_mapping") != mapping:
            raise PermissionError("recipe v3 domain registry crosswalk mismatch")
        if mapping.get("mapping_status") not in {
            "approved_exact_name_match",
            "approved_collaborator_mapping",
        }:
            raise PermissionError(
                "recipe v3 domain target requires an approved crosswalk relationship"
            )
        if mapping["mapping_status"] == "approved_collaborator_mapping" and (
            mapping.get("relationship") != "collaborator"
            or not mapping.get("collaborator_masterbot_ids")
        ):
            raise PermissionError(
                "recipe v3 domain target requires an approved collaborator identity"
            )

    if (
        target.get("training_seed") != expected_seed
        or recipe.get("seed") != expected_seed
    ):
        raise PermissionError(
            "recipe v3 target seed does not match its deterministic independent seed"
        )
    if (
        target.get("model_status") != "SPECIFIED_NOT_TRAINED"
        or recipe.get("model_status") != "SPECIFIED_NOT_TRAINED"
    ):
        raise PermissionError(
            "recipe v3 must preserve SPECIFIED_NOT_TRAINED until signed training evidence exists"
        )
    expected_parameters = 54_342_144 if kind == "masterbot" else 45_038_208
    expected_suffix = "54342144" if kind == "masterbot" else "45038208"
    if (
        target.get("parameter_count_target") != expected_parameters
        or target.get("parameter_count_tolerance") != 0
        or target.get("training_scope") != "all_model_parameters_full_weight"
        or target.get("independent_initialization") is not True
        or target.get("shared_trainable_weights") is not False
        or target.get("adapter_only_qualifies") is not False
        or not str(target.get("model_id", "")).endswith(f"-{expected_suffix}")
    ):
        raise PermissionError(
            "recipe v3 target does not satisfy its family-specific independent full-weight parameter contract"
        )
    # Independent lineage, optimizer state, and checkpoint are represented by
    # explicit per-target artifact paths in the canonical registry. Do not require
    # a second, non-canonical free-form "requirements" field.
    artifacts = target.get("artifacts") or {}
    required_artifacts = {
        "root",
        "weights",
        "tokenizer",
        "lineage",
        "optimizer_state",
        "checkpoint",
        "dataset_manifest",
        "training_receipt",
        "private_holdout",
        "evaluation_report",
    }
    if not {"lineage", "optimizer_state", "checkpoint"}.issubset(artifacts):
        raise PermissionError(
            "recipe v3 target is missing independent lineage, optimizer-state, or checkpoint artifact paths"
        )
    if artifacts.get(
        "status"
    ) != "PLANNED_PATHS_NOT_CREATED" or not required_artifacts.issubset(artifacts):
        raise PermissionError(
            "recipe v3 target must declare all independent artifact paths as planned, not created"
        )
    for key in required_artifacts - {"status"}:
        value = artifacts.get(key)
        if (
            not isinstance(value, str)
            or not value
            or Path(value).is_absolute()
            or ".." in Path(value).parts
        ):
            raise PermissionError(
                f"recipe v3 target has an unsafe or missing {key} artifact path"
            )

    division_id = f"{kind}:{target_id}"
    dataset = recipe.get("dataset") or {}
    expected_manifest = (
        f"data/clean_room/120_targets/{kind}/{target_id}/authorization_manifest.json"
    )
    if (
        recipe.get("training_target_name") != name
        or recipe.get("division_name") != name
        or recipe.get("division_id") != division_id
        or recipe.get("model_id") != target.get("model_id")
        or recipe.get("run_name") != target.get("model_id")
        or recipe.get("model_version") != target.get("model_version")
        or recipe.get("artifact_dir") != artifacts.get("root")
        or recipe.get("artifacts") != artifacts
        or dataset.get("manifest_path") != expected_manifest
        or dataset.get("division_scope") != division_id
    ):
        raise PermissionError(
            "recipe v3 model, dataset, artifact, or target identity differs from the canonical 120-target registry"
        )


def load_recipe(
    path: Path,
    training_target_kind: str | None = None,
    training_target_id: str | None = None,
    *,
    allow_test_fixture: bool = False,
) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        recipe = json.loads(text)
    else:
        import yaml

        recipe = yaml.safe_load(text)
    if (
        isinstance(recipe, dict)
        and recipe.get("schema") == "dreamco.foundry.recipe_bundle.v1"
    ):
        if not training_target_kind or not training_target_id:
            raise ValueError(
                "120-target recipe bundle requires --training-target-kind and --training-target-id"
            )
        matches = [
            item
            for item in recipe.get("recipes", [])
            if item.get("training_target_kind") == training_target_kind
            and item.get("training_target_id") == training_target_id
        ]
        if len(matches) != 1:
            raise ValueError(
                "recipe bundle must contain exactly one matching independent training target"
            )
        recipe = matches[0]
    elif (training_target_kind or training_target_id) and (
        not isinstance(recipe, dict)
        or recipe.get("training_target_kind") != training_target_kind
        or recipe.get("training_target_id") != training_target_id
    ):
        raise ValueError(
            "explicit training target selector does not match the supplied recipe"
        )
    if not isinstance(recipe, dict) or recipe.get("schema") not in {
        "dreamco.foundry.recipe.v1",
        "dreamco.foundry.recipe.v2",
        "dreamco.foundry.recipe.v3",
    }:
        raise ValueError("unsupported or missing DreamCo Foundry recipe schema")
    if not recipe.get("artifact_dir"):
        raise ValueError("recipe must declare artifact_dir")
    is_test_fixture = recipe.get("test_fixture_only") is True
    if recipe.get("schema") == "dreamco.foundry.recipe.v2":
        if not is_test_fixture:
            raise PermissionError(
                "recipe v2 is a noncanonical 45M fixture format; production training is blocked pending the MasterBot architecture decision"
            )
        if not allow_test_fixture:
            raise PermissionError(
                "noncanonical 45M test fixture cannot be loaded by production training; pass allow_test_fixture=True only in tests"
            )
        if (
            recipe.get("canonical_masterbot") is not False
            or recipe.get("production_eligible") is not False
            or recipe.get("division_number") != 0
        ):
            raise PermissionError(
                "45M test fixture must be explicitly noncanonical and non-production"
            )
    elif is_test_fixture:
        raise PermissionError(
            "test-fixture metadata is not valid on a production recipe schema"
        )
    if recipe.get("mode") == "scratch" and recipe.get("schema") not in {
        "dreamco.foundry.recipe.v2",
        "dreamco.foundry.recipe.v3",
    }:
        raise PermissionError(
            "legacy v1 scratch recipes are blocked; independent division training requires the exact native v2 contract"
        )
    if recipe.get("schema") in {
        "dreamco.foundry.recipe.v2",
        "dreamco.foundry.recipe.v3",
    }:
        schema = recipe["schema"]
        architecture = recipe.get("architecture") or {}
        runtime = recipe.get("offline_runtime") or {}
        tokenizer = recipe.get("tokenizer") or {}
        contract = recipe.get("independent_model_contract") or {}
        is_v3 = schema == "dreamco.foundry.recipe.v3"
        target_kind = recipe.get("training_target_kind") if is_v3 else None
        if is_v3 and target_kind not in {"masterbot", "domain_model"}:
            raise PermissionError(
                "recipe v3 must identify a MasterBot or separately registered domain model"
            )
        is_masterbot = target_kind == "masterbot"
        expected_vocab = 32000 if is_masterbot else 512
        expected_merges = 31732 if is_masterbot else 244
        expected_formula_count = 54_342_144 if is_masterbot else 45_038_208
        expected_status = (
            (
                "OWNER_APPROVED_SPECIFICATION_NOT_TRAINED"
                if is_masterbot
                else "DOMAIN_ARCHITECTURE_OWNER_APPROVAL_REQUIRED_NOT_TRAINED"
            )
            if is_v3
            else "TEST_FIXTURE_ONLY_NOT_PRODUCTION"
        )
        expected_training_status = (
            (
                "BLOCKED_UNTIL_LANE_DATA_AND_SIGNED_RUN_TICKET"
                if is_masterbot
                else "BLOCKED_UNTIL_DOMAIN_ARCHITECTURE_APPROVAL_AND_LANE_DATA_AND_SIGNED_RUN_TICKET"
            )
            if is_v3
            else "TEST_FIXTURE_ONLY_NOT_PRODUCTION"
        )
        expected_architecture = (
            {
                "family": "decoder_only_transformer",
                "vocab_size": 32000,
                "hidden_size": 512,
                "layers": 12,
                "attention_heads": 8,
                "key_value_heads": 8,
                "intermediate_size": 1376,
                "norms_per_layer": 2,
                "hidden_activation": "silu",
            }
            if is_masterbot
            else {
                "family": "decoder_only_transformer",
                "vocab_size": 512,
                "hidden_size": 384,
                "layers": 19,
                "attention_heads": 8,
                "key_value_heads": 8,
                "intermediate_size": 1536,
                "norms_per_layer": 2,
                "hidden_activation": "silu",
            }
        )
        if (
            architecture.get("vocab_size") != tokenizer.get("vocab_size")
            or tokenizer.get("vocab_size") != expected_vocab
        ):
            raise PermissionError(
                f"recipe {schema} architecture and tokenizer must use vocabulary size {expected_vocab}"
            )
        if recipe.get("mode") != "scratch":
            raise ValueError(
                f"recipe {schema} is reserved for independent native scratch models"
            )
        if recipe.get("status") != expected_status:
            raise PermissionError(
                "recipe runtime status does not match its architecture-resolution classification"
            )
        if (
            runtime.get("backend") != "native_pytorch"
            or runtime.get("native_runtime_implementation_required") is not False
        ):
            raise PermissionError(
                f"recipe {schema} requires the implemented native PyTorch offline backend"
            )
        if runtime.get("training_status") != expected_training_status:
            raise PermissionError(
                "recipe training status does not match its architecture-resolution classification"
            )
        if (
            runtime.get("huggingface_dependencies_allowed") is not False
            or runtime.get("network_access_during_optimizer_steps") is not False
        ):
            raise PermissionError(
                f"recipe {schema} prohibits Hugging Face dependencies and network access during optimizer steps"
            )
        if (
            architecture.get("parameters_target") != expected_formula_count
            or architecture.get("parameter_tolerance_fraction") != 0
        ):
            raise ValueError(
                "recipe architecture target must match its independently registered family parameter count"
            )
        dimensions = (
            "vocab_size",
            "hidden_size",
            "layers",
            "attention_heads",
            "intermediate_size",
            "norms_per_layer",
        )
        if any(
            isinstance(architecture.get(key), bool)
            or not isinstance(architecture.get(key), int)
            or architecture[key] <= 0
            for key in dimensions
        ):
            raise ValueError(
                f"recipe {schema} architecture dimensions must be positive integers"
            )
        hidden = architecture["hidden_size"]
        if (
            hidden % architecture["attention_heads"]
            or (hidden // architecture["attention_heads"]) % 2
        ):
            raise ValueError(
                f"recipe {schema} architecture must use divisible, even RoPE attention head dimensions"
            )
        if (
            architecture.get("tie_word_embeddings") is not True
            or architecture.get("attention_bias") is not False
            or architecture.get("mlp_bias") is not False
            or architecture.get("normalization") != "rmsnorm"
            or architecture.get("final_norm") is not True
            or architecture.get("positional_embedding") != "rotary_parameter_free"
        ):
            raise ValueError(
                f"recipe {schema} architecture differs from the bias-free tied-embedding RMSNorm/RoPE contract"
            )
        formula_count = (
            architecture["vocab_size"] * hidden
            + architecture["layers"]
            * (
                4 * hidden * hidden
                + 3 * hidden * architecture["intermediate_size"]
                + architecture["norms_per_layer"] * hidden
            )
            + hidden
        )
        if (
            formula_count != expected_formula_count
            or architecture.get("estimated_parameters") != formula_count
            or architecture.get("formula_parameter_count") != formula_count
        ):
            raise ValueError(
                f"recipe {schema} parameter formula must resolve to exactly {expected_formula_count:,} for its declared topology"
            )
        if any(
            architecture.get(key) != value
            for key, value in expected_architecture.items()
        ):
            raise ValueError(
                "recipe architecture does not match its explicitly declared canonical or test-fixture topology"
            )
        if (
            architecture.get("parameter_count_method")
            != "formula_plus_runtime_tensor_count"
        ):
            raise ValueError(
                "recipe must declare formula and runtime tensor-count verification"
            )
        allowed_formulas = {
            "vocab_size*hidden_size + layers*(4*hidden_size^2 + 3*hidden_size*intermediate_size + norms_per_layer*hidden_size) + (final_norm ? hidden_size : 0)",
            "vocab_size*hidden_size + layers*(4*hidden_size^2 + 3*hidden_size*intermediate_size + 2*hidden_size) + final_norm*hidden_size",
        }
        if architecture.get("parameter_count_formula") not in allowed_formulas:
            raise ValueError(
                "recipe parameter-count formula must match the approved decoder formula"
            )
        if (recipe.get("packing") or {}).get("sequence_length") != 1024:
            raise ValueError("recipe requires the 1,024-token context window")
        try:
            from .local_byte_tokenizer import SPECIAL_TOKENS
        except ImportError:
            from local_byte_tokenizer import SPECIAL_TOKENS
        if (
            tokenizer.get("special_tokens") != list(SPECIAL_TOKENS)
            or tokenizer.get("division_owned") is not True
            or tokenizer.get("fit_split") != "train"
        ):
            raise ValueError(
                "recipe tokenizer must match the native 12-token byte fallback and be division-owned"
            )
        if (
            tokenizer.get("algorithm")
            != "DreamCo native byte-level BPE tokenizer with full UTF-8 byte fallback"
        ):
            raise ValueError("recipe must use the native byte-level BPE tokenizer")
        if (
            tokenizer.get("learned_merges") != expected_merges
            or tokenizer.get("requires_corpus_learned_tokenizer") is not True
            or tokenizer.get("tokenizer_fit_method")
            != "deterministic_byte_level_bpe_train_split_only"
        ):
            raise PermissionError(
                "recipe BPE tokenizer must use the exact vocabulary and train-split-only merge contract"
            )
        if (
            not recipe.get("model_id")
            or recipe.get("run_name") != recipe.get("model_id")
            or not recipe.get("model_version")
        ):
            raise ValueError(
                "recipe requires a canonical model ID, matching run_name, and version"
            )
        if (
            contract.get("full_parameter_target") != expected_formula_count
            or contract.get("parameter_tolerance_fraction") != 0
            or contract.get("independent_initialization") is not True
            or contract.get("shared_trainable_weights") is not False
            or contract.get("independent_full_weights") is not True
            or contract.get("adapter_only_is_not_compliant") is not True
        ):
            raise ValueError(
                "recipe requires independent full-weight targets and rejects adapter-only models"
            )
        dataset = recipe.get("dataset") or {}
        if dataset.get("holdout_used_for_training") is not False or set(
            dataset.get("required_splits", [])
        ) != {"train", "validation", "holdout"}:
            raise ValueError(
                "recipe must separate train, validation, and evaluation-only holdout splits"
            )
        if dataset.get("rights_review_required") is not True:
            raise PermissionError(
                "recipe requires a rights review for every target dataset"
            )
        packing = recipe.get("packing") or {}
        if (
            packing.get("train_split") != "train"
            or packing.get("validation_split") != "validation"
            or packing.get("holdout_split") != "holdout"
            or packing.get("cross_division_mixing") is not False
        ):
            raise ValueError("recipe must keep target data splits isolated")
        if is_v3:
            resolution_status = (
                "OWNER_APPROVED"
                if is_masterbot
                else "DOMAIN_ARCHITECTURE_OWNER_APPROVAL_REQUIRED"
            )
            conflict = architecture.get("parameter_count_conflict") or {}
            if (
                architecture.get("training_execution_allowed") is not False
                or architecture.get("architecture_resolution_status")
                != resolution_status
                or contract.get("canonical_formula_parameter_count")
                != expected_formula_count
                or contract.get("architecture_resolution_status") != resolution_status
                or contract.get("training_execution_allowed") is not False
            ):
                raise PermissionError(
                    "120-target recipe must preserve its family-specific architecture status and keep optimizer execution blocked"
                )
            if is_masterbot:
                if (
                    architecture.get("canonical") is not True
                    or architecture.get("architecture_decision_id") != "APR-021"
                    or conflict.get("registered_target") != 54_342_144
                    or conflict.get("canonical_topology_formula_count") != 54_342_144
                    or conflict.get("absolute_difference") != 0
                    or conflict.get("status") != "RESOLVED_BY_EXPLICIT_OWNER_APPROVAL"
                    or contract.get("parameter_count_conflict") != 0
                ):
                    raise PermissionError(
                        "MasterBot recipe must match the owner-approved APR-021 architecture exactly"
                    )
            elif (
                architecture.get("canonical") is not False
                or architecture.get("domain_architecture_status")
                != "SEPARATE_SPECIFICATION_OWNER_APPROVAL_REQUIRED"
            ):
                raise PermissionError(
                    "Domain Model recipes remain noncanonical candidates until their separate architecture is owner-approved"
                )
            validate_120_target_recipe(recipe)
        else:
            if (
                recipe.get("canonical_masterbot") is not False
                or recipe.get("production_eligible") is not False
                or recipe.get("division_number") != 0
                or recipe.get("pretrain", {}).get("enabled") is not False
                or recipe.get("sft", {}).get("enabled") is not False
            ):
                raise PermissionError(
                    "45M v2 recipe is permitted only as a disabled, explicitly noncanonical test fixture"
                )
    return recipe


def validated_preferences(records: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Only use verified lab-pass/teach-back responses against lab-failed responses."""
    result = []
    for row in records:
        if not all(
            isinstance(row.get(key), str) and row[key].strip()
            for key in ("prompt", "chosen", "rejected")
        ):
            continue
        chosen_ok = (
            row.get("chosen_status") == "LAB_PASSED"
            and row.get("teach_back_verified") is True
        )
        rejected_ok = row.get("rejected_status") == "LAB_FAILED"
        evidence_fields = (
            "sandbox_run_id",
            "rejected_sandbox_run_id",
            "grader_version",
            "test_suite_sha256",
            "rubric_sha256",
            "grader_attestation_sha256",
            "rejected_grader_attestation_sha256",
        )
        evidence_ok = all(
            isinstance(row.get(key), str) and row[key].strip()
            for key in evidence_fields
        )
        digest_fields = (
            "test_suite_sha256",
            "rubric_sha256",
            "grader_attestation_sha256",
            "rejected_grader_attestation_sha256",
        )
        evidence_ok = evidence_ok and all(
            len(row[key]) == 64 and all(char in "0123456789abcdef" for char in row[key])
            for key in digest_fields
        )
        if chosen_ok and rejected_ok and evidence_ok:
            result.append(
                {
                    "prompt": row["prompt"],
                    "chosen": row["chosen"],
                    "rejected": row["rejected"],
                }
            )
    return result


def study_guide_sft_rows(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert signed clean-room lessons into user/assistant teaching examples."""
    rows = []
    for row in records:
        title = str(row.get("title") or "").strip()
        if not title:
            continue
        objectives = row.get("learning_objectives", [])
        if not isinstance(objectives, list):
            objectives = [str(objectives)]
        objectives_text = "\n".join(
            f"- {str(item).strip()}" for item in objectives if str(item).strip()
        )
        sections = [
            ("Learning objectives", objectives_text),
            ("Core concepts", str(row.get("core_concepts") or "").strip()),
            ("Worked examples", str(row.get("worked_examples") or "").strip()),
            ("Common pitfalls", str(row.get("common_pitfalls") or "").strip()),
        ]
        answer = "\n\n".join(
            f"{heading}:\n{content}" for heading, content in sections if content
        )
        if not answer:
            continue
        rows.append(
            {
                "messages": [
                    {
                        "role": "system",
                        "content": "You are Buddy, a careful technical instructor. Teach only from the supplied clean-room lesson and do not invent unsupported facts.",
                    },
                    {
                        "role": "user",
                        "content": f"Teach me {title}. Explain the objectives, core concepts, worked examples, and common pitfalls.",
                    },
                    {"role": "assistant", "content": answer},
                ]
            }
        )
    return rows


def sft_rows(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for row in records:
        messages = row.get("messages")
        if not isinstance(messages, list) or not messages:
            continue
        if not any(
            isinstance(message, dict)
            and message.get("role") in {"assistant", "tool"}
            and isinstance(message.get("content"), str)
            and message["content"].strip()
            for message in messages
        ):
            continue
        rows.append({"messages": messages})
    return rows


def _load_runtime():
    try:
        import torch
        from torch.utils.data import Dataset
        from transformers import (
            AutoModelForCausalLM,
            AutoTokenizer,
            LlamaConfig,
            LlamaForCausalLM,
            Trainer,
            TrainingArguments,
        )
    except ImportError as exc:
        raise RuntimeError(
            "Install stages/05_model_foundry/requirements-foundry.txt to execute training"
        ) from exc
    return (
        torch,
        Dataset,
        AutoModelForCausalLM,
        AutoTokenizer,
        LlamaConfig,
        LlamaForCausalLM,
        Trainer,
        TrainingArguments,
    )


def validate_parameter_count(actual: int, target: int, tolerance: float = 0.0) -> None:
    """Require the exact parameter count; the 65-division contract has zero tolerance."""
    if (
        isinstance(actual, bool)
        or not isinstance(actual, int)
        or actual <= 0
        or isinstance(target, bool)
        or not isinstance(target, int)
        or target <= 0
    ):
        raise ValueError("actual and target parameter counts must be positive integers")
    if tolerance != 0.0:
        raise ValueError(
            "the independent 45M division contract requires zero tolerance"
        )
    if actual != target:
        raise ValueError(
            f"scratch architecture has {actual:,} parameters; exactly {target:,} are required (zero tolerance)"
        )


def _load_model(
    recipe: dict[str, Any],
    tokenizer,
    checkpoint: Path | None = None,
    manifest: dict[str, Any] | None = None,
):
    torch, _, AutoModelForCausalLM, _, LlamaConfig, LlamaForCausalLM, _, _ = (
        _load_runtime()
    )
    try:
        from .qlora_support import prepare_qlora_model, qlora_loading_kwargs
    except ImportError:
        from qlora_support import prepare_qlora_model, qlora_loading_kwargs
    quantized_kwargs = qlora_loading_kwargs(recipe, torch)
    if checkpoint and (checkpoint / "adapter_config.json").exists():
        base = recipe.get("base_model", {})
        model_id, revision = base.get("id"), base.get("revision")
        if (
            not model_id
            or not isinstance(revision, str)
            or not re.fullmatch(r"[0-9a-f]{40}", revision)
        ):
            raise PermissionError(
                "loading a LoRA checkpoint requires the pinned base model revision"
            )
        require_model_authorization(manifest or {}, model_id, revision)
        base_model = AutoModelForCausalLM.from_pretrained(
            model_id,
            revision=revision,
            trust_remote_code=False,
            use_safetensors=True,
            torch_dtype="auto",
            **quantized_kwargs,
        )
        if recipe.get("architecture", {}).get("adapter") == "qlora":
            if len(tokenizer) != base_model.get_input_embeddings().weight.shape[0]:
                raise ValueError(
                    "QLoRA requires the tokenizer vocabulary to match the pinned base model exactly"
                )
            base_model = prepare_qlora_model(base_model, recipe)
        elif len(tokenizer) != base_model.get_input_embeddings().weight.shape[0]:
            base_model.resize_token_embeddings(len(tokenizer), mean_resizing=True)
        from peft import PeftModel

        model = PeftModel.from_pretrained(base_model, checkpoint, is_trainable=True)
    elif checkpoint:
        model = AutoModelForCausalLM.from_pretrained(
            checkpoint,
            trust_remote_code=False,
            local_files_only=True,
            use_safetensors=True,
        )
    elif recipe.get("mode") == "scratch":
        arch = recipe.get("architecture", {})
        config = LlamaConfig(
            vocab_size=len(tokenizer),
            hidden_size=int(arch.get("hidden_size", 512)),
            intermediate_size=int(arch.get("intermediate_size", 1376)),
            num_hidden_layers=int(arch.get("layers", 8)),
            num_attention_heads=int(arch.get("attention_heads", 8)),
            max_position_embeddings=int(
                recipe.get("packing", {}).get("sequence_length", 1024)
            ),
            tie_word_embeddings=True,
            bos_token_id=tokenizer.bos_token_id,
            eos_token_id=tokenizer.eos_token_id,
            pad_token_id=tokenizer.pad_token_id,
        )
        model = LlamaForCausalLM(config)
        target = int(arch.get("parameters_target", 45_038_208))
        actual = sum(parameter.numel() for parameter in model.parameters())
        validate_parameter_count(
            actual,
            target,
            tolerance=float(arch.get("parameter_tolerance_fraction", 0.0)),
        )
        print(
            f"Initialized scratch model with {actual:,} parameters (target {target:,})"
        )
    else:
        base = recipe.get("base_model", {})
        model_id = base.get("id")
        revision = base.get("revision")
        if (
            not model_id
            or not isinstance(revision, str)
            or not re.fullmatch(r"[0-9a-f]{40}", revision)
        ):
            raise PermissionError(
                "open-weight base model requires an exact 40-character reviewed commit SHA"
            )
        require_model_authorization(manifest or {}, model_id, revision)
        model = AutoModelForCausalLM.from_pretrained(
            model_id,
            revision=revision,
            trust_remote_code=False,
            use_safetensors=True,
            torch_dtype="auto",
            **quantized_kwargs,
        )
        if len(tokenizer) != model.get_input_embeddings().weight.shape[0]:
            if recipe.get("architecture", {}).get("adapter") == "qlora":
                raise ValueError(
                    "QLoRA requires the tokenizer vocabulary to match the pinned base model exactly"
                )
            model.resize_token_embeddings(len(tokenizer), mean_resizing=True)
    return model


class _PackedDataset:
    def __new__(cls, shard_paths: list[Path], sequence_length: int):
        torch, Dataset, *_ = _load_runtime()
        import numpy as np

        class DatasetImpl(Dataset):
            def __init__(self):
                self.sequence_length = sequence_length
                self.maps = [
                    np.memmap(path, dtype=np.uint32, mode="r") for path in shard_paths
                ]
                self.lengths = [len(item) // sequence_length for item in self.maps]
                self.total = sum(self.lengths)
                if not self.total:
                    raise ValueError("no complete packed training sequences were found")

            def __len__(self):
                return self.total

            def __getitem__(self, index):
                for array, count in zip(self.maps, self.lengths):
                    if index < count:
                        start = index * self.sequence_length
                        ids = torch.tensor(
                            array[start : start + self.sequence_length].astype("int64")
                        )
                        return {
                            "input_ids": ids,
                            "labels": ids.clone(),
                            "attention_mask": torch.ones_like(ids),
                        }
                    index -= count
                raise IndexError(index)

        return DatasetImpl()


def _sft_dataset(rows, tokenizer, max_length: int):
    torch, Dataset, *_ = _load_runtime()
    items = []
    role_tokens = {
        "system": "<|system|>",
        "user": "<|user|>",
        "assistant": "<|assistant|>",
        "tool": "<|tool_call|>",
    }
    for row in rows:
        input_ids, labels = [], []
        for message in row["messages"]:
            role = message.get("role")
            if role not in role_tokens:
                continue
            marker = tokenizer.encode(role_tokens[role], add_special_tokens=False)
            body = tokenizer.encode(
                str(message.get("content", "")), add_special_tokens=False
            )
            segment = marker + body
            if tokenizer.eos_token_id is not None:
                segment.append(tokenizer.eos_token_id)
            input_ids.extend(segment)
            labels.extend(
                segment if role in {"assistant", "tool"} else [-100] * len(segment)
            )
        input_ids, labels = input_ids[:max_length], labels[:max_length]
        if any(value != -100 for value in labels):
            items.append((input_ids, labels))
    if not items:
        raise ValueError(
            "no SFT examples contain assistant/tool targets after loss masking"
        )

    class DatasetImpl(Dataset):
        def __len__(self):
            return len(items)

        def __getitem__(self, index):
            ids, target = items[index]
            tensor = torch.tensor(ids, dtype=torch.long)
            return {
                "input_ids": tensor,
                "labels": torch.tensor(target, dtype=torch.long),
                "attention_mask": torch.ones_like(tensor),
            }

    return DatasetImpl()


def _collate(batch, tokenizer):
    import torch

    pad_id = tokenizer.pad_token_id
    if pad_id is None:
        pad_id = tokenizer.eos_token_id
    width = max(item["input_ids"].shape[0] for item in batch)
    ids, labels, masks = [], [], []
    for item in batch:
        n = width - item["input_ids"].shape[0]
        ids.append(torch.nn.functional.pad(item["input_ids"], (0, n), value=pad_id))
        labels.append(torch.nn.functional.pad(item["labels"], (0, n), value=-100))
        masks.append(torch.nn.functional.pad(item["attention_mask"], (0, n), value=0))
    return {
        "input_ids": torch.stack(ids),
        "labels": torch.stack(labels),
        "attention_mask": torch.stack(masks),
    }


def _training_args(
    output: Path,
    stage_cfg: dict[str, Any],
    recipe: dict[str, Any],
    *,
    eval_enabled=False,
):
    _, _, _, _, _, _, _, TrainingArguments = _load_runtime()
    return TrainingArguments(
        output_dir=str(output),
        num_train_epochs=float(stage_cfg.get("epochs", 1)),
        per_device_train_batch_size=int(stage_cfg.get("batch_size", 1)),
        gradient_accumulation_steps=int(stage_cfg.get("grad_accum_steps", 1)),
        learning_rate=float(stage_cfg.get("learning_rate", 1e-4)),
        warmup_ratio=float(stage_cfg.get("warmup_ratio", 0.03)),
        weight_decay=float(stage_cfg.get("weight_decay", 0.01)),
        logging_steps=10,
        optim=stage_cfg.get(
            "optimizer", recipe.get("runtime", {}).get("optimizer", "adamw_torch")
        ),
        gradient_checkpointing=bool(
            stage_cfg.get(
                "gradient_checkpointing",
                recipe.get("runtime", {}).get("gradient_checkpointing", True),
            )
        ),
        torch_compile=bool(
            stage_cfg.get(
                "torch_compile", recipe.get("runtime", {}).get("torch_compile", False)
            )
        ),
        dataloader_num_workers=int(
            stage_cfg.get(
                "dataloader_num_workers",
                recipe.get("runtime", {}).get("dataloader_num_workers", 0),
            )
        ),
        save_strategy="epoch",
        eval_strategy="epoch" if eval_enabled else "no",
        report_to="none",
        seed=int(recipe.get("seed", 42)),
        remove_unused_columns=False,
        save_safetensors=True,
    )


def execute_stage(
    stage: str,
    recipe: dict[str, Any],
    manifest: dict[str, Any],
    tokenizer_path: Path,
    shard_dir: Path | None,
    checkpoint: Path | None,
    output: Path,
    shard_payload: dict[str, Any] | None = None,
) -> Path:
    _torch, _, _AutoModelForCausalLM, AutoTokenizer, _, _, Trainer, _ = _load_runtime()
    from transformers import TrainerCallback

    tokenizer = AutoTokenizer.from_pretrained(
        tokenizer_path, trust_remote_code=False, local_files_only=True
    )
    model = _load_model(recipe, tokenizer, checkpoint, manifest)
    adapter = recipe.get("architecture", {}).get("adapter")
    if (
        adapter in {"lora", "qlora"}
        and stage in {"pretrain", "sft", "dpo"}
        and not hasattr(model, "peft_config")
    ):
        if adapter == "qlora":
            try:
                from .qlora_support import prepare_qlora_model
            except ImportError:
                from qlora_support import prepare_qlora_model
            model = prepare_qlora_model(model, recipe)
        try:
            from peft import LoraConfig, get_peft_model
        except ImportError as exc:
            raise RuntimeError("LoRA recipe requires peft") from exc
        tokenizer_manifest_path = tokenizer_path / "foundry-tokenizer-manifest.json"
        tokenizer_manifest = (
            json.loads(tokenizer_manifest_path.read_text(encoding="utf-8"))
            if tokenizer_manifest_path.exists()
            else {}
        )
        trainable_token_ids = tokenizer_manifest.get("trainable_token_ids", [])
        lora_kwargs = {
            "r": int(recipe["architecture"].get("rank", 16)),
            "lora_alpha": int(recipe["architecture"].get("alpha", 32)),
            "lora_dropout": float(recipe["architecture"].get("dropout", 0.05)),
            "bias": "none",
            "task_type": "CAUSAL_LM",
            "use_dora": bool(recipe["architecture"].get("use_dora", False)),
            "target_modules": [
                "q_proj",
                "k_proj",
                "v_proj",
                "o_proj",
                "gate_proj",
                "up_proj",
                "down_proj",
            ],
        }
        if trainable_token_ids:
            lora_kwargs["trainable_token_indices"] = {
                "embed_tokens": trainable_token_ids,
                "lm_head": trainable_token_ids,
            }
        try:
            lora_config = LoraConfig(**lora_kwargs)
        except TypeError as exc:
            if trainable_token_ids:
                raise RuntimeError(
                    "installed PEFT lacks sparse trainable-token support; refusing to freeze new domain embeddings"
                ) from exc
            raise
        model = get_peft_model(model, lora_config)

    output.mkdir(parents=True, exist_ok=True)
    if stage == "pretrain":
        if shard_dir is None:
            raise ValueError(
                "pretrain requires --token-shards pointing to pack_tokens.py output"
            )
        if not shard_payload:
            raise PermissionError(
                "pretraining requires a verified signed train-shard entry"
            )
        train_entries = shard_payload.get("train")
        if isinstance(train_entries, dict):
            train_entries = [train_entries]
        if (
            not isinstance(train_entries, list)
            or not train_entries
            or any(not item.get("_resolved_path") for item in train_entries)
        ):
            raise PermissionError(
                "pretraining requires verified signed train-shard entries"
            )
        shard_paths = [Path(item["_resolved_path"]) for item in train_entries]
        if any(not path.is_file() for path in shard_paths):
            raise FileNotFoundError("one or more verified train shards are missing")
        dataset = _PackedDataset(shard_paths, int(recipe["packing"]["sequence_length"]))
        validation_entries = shard_payload.get("validation")
        if isinstance(validation_entries, dict):
            validation_entries = [validation_entries]
        validation_paths = [
            Path(item["_resolved_path"])
            for item in (validation_entries or [])
            if item.get("_resolved_path")
        ]
        validation_dataset = (
            _PackedDataset(validation_paths, int(recipe["packing"]["sequence_length"]))
            if validation_paths
            else None
        )
        cfg = recipe.get("pretrain", {})
        trainer = Trainer(
            model=model,
            args=_training_args(
                output, cfg, recipe, eval_enabled=validation_dataset is not None
            ),
            train_dataset=dataset,
            eval_dataset=validation_dataset,
            data_collator=lambda batch: _collate(batch, tokenizer),
        )
    elif stage == "sft":
        guide_records = list(
            iter_authorized_records(
                manifest,
                categories={"study_guides"},
                splits={"train"},
                division_id=recipe.get("division_id"),
            )
        )
        trajectory_records = list(
            iter_authorized_records(
                manifest,
                categories={"verified_trajectories"},
                splits={"train"},
                division_id=recipe.get("division_id"),
            )
        )
        rows = study_guide_sft_rows(guide_records) + sft_rows(trajectory_records)
        dataset = _sft_dataset(
            rows, tokenizer, int(recipe.get("sft", {}).get("max_seq_length", 2048))
        )
        cfg = recipe.get("sft", {})
        trainer = Trainer(
            model=model,
            args=_training_args(output, cfg, recipe),
            train_dataset=dataset,
            data_collator=lambda batch: _collate(batch, tokenizer),
        )
    else:
        records = list(
            iter_authorized_records(
                manifest,
                categories={"verified_preferences"},
                splits={"train"},
                division_id=recipe.get("division_id"),
            )
        )
        pairs = validated_preferences(records)
        if not pairs:
            raise ValueError(
                "DPO requires chosen LAB_PASSED + TEACH_BACK_VERIFIED and rejected LAB_FAILED pairs"
            )
        try:
            from datasets import Dataset as HFDataset
            from trl import DPOConfig, DPOTrainer
        except ImportError as exc:
            raise RuntimeError("DPO stage requires datasets and trl") from exc
        cfg = recipe.get("dpo", {})
        args = DPOConfig(
            output_dir=str(output),
            num_train_epochs=float(cfg.get("epochs", 1)),
            per_device_train_batch_size=int(cfg.get("batch_size", 1)),
            gradient_accumulation_steps=int(cfg.get("grad_accum_steps", 1)),
            learning_rate=float(cfg.get("learning_rate", 5e-6)),
            beta=float(cfg.get("beta", 0.1)),
            logging_steps=10,
            save_strategy="epoch",
            report_to="none",
            seed=int(recipe.get("seed", 42)),
        )
        trainer = DPOTrainer(
            model=model,
            args=args,
            train_dataset=HFDataset.from_list(pairs),
            processing_class=tokenizer,
        )

    class FoundryProgressCallback(TrainerCallback):
        def __init__(self):
            self.last_progress = 0

        def write_status(self, status, progress, state=None, *, weights_updated=False):
            run_id = os.getenv("GITHUB_RUN_ID")
            repository = os.getenv("GITHUB_REPOSITORY")
            global_step = int(getattr(state, "global_step", 0) or 0) if state else 0
            max_steps = int(getattr(state, "max_steps", 0) or 0) if state else 0
            payload = {
                "schema": "dreamco.foundry.training_progress.v1",
                "run_id": run_id,
                "run_url": (
                    f"https://github.com/{repository}/actions/runs/{run_id}"
                    if repository and run_id
                    else None
                ),
                "model_id": recipe.get("run_name"),
                "division_id": recipe.get("division_id"),
                "stage": stage,
                "status": status,
                "progress_percent": max(0, min(100, int(progress))),
                "global_step": global_step,
                "max_steps": max_steps,
                "training_started": status
                in {"running", "saving_artifacts", "completed"}
                or global_step > 0,
                "weights_updated": bool(weights_updated),
                "independent_verification": "NOT_YET_ATTESTED",
            }
            self.output = output
            self.output.mkdir(parents=True, exist_ok=True)
            target = self.output / "run-status.json"
            temporary = self.output / "run-status.json.tmp"
            temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            temporary.replace(target)

        def on_train_begin(self, args, state, control, **kwargs):
            self.write_status("running", 0, state)
            return control

        def on_step_end(self, args, state, control, **kwargs):
            maximum = max(int(getattr(state, "max_steps", 0) or 0), 1)
            current = int(getattr(state, "global_step", 0) or 0)
            self.last_progress = min(90, int(current / maximum * 90))
            self.write_status("running", self.last_progress, state)
            return control

        def on_train_end(self, args, state, control, **kwargs):
            self.write_status("saving_artifacts", 96, state)
            return control

    progress_callback = FoundryProgressCallback()
    trainer.add_callback(progress_callback)
    try:
        trainer.train()
        trainer.save_model(str(output))
        tokenizer.save_pretrained(output)
        tokenizer_manifest_source = tokenizer_path / "foundry-tokenizer-manifest.json"
        if tokenizer_manifest_source.is_file():
            shutil.copy2(
                tokenizer_manifest_source, output / tokenizer_manifest_source.name
            )
    except Exception:
        progress_callback.write_status(
            "failed", progress_callback.last_progress, weights_updated=False
        )
        raise
    summary = {
        "schema": "dreamco.foundry.checkpoint.v1",
        "stage": stage,
        "checkpoint_dir": str(output),
        "checkpoint_sha256": safetensors_digest(output),
        "adapter_config_sha256": (
            hashlib.sha256((output / "adapter_config.json").read_bytes()).hexdigest()
            if (output / "adapter_config.json").is_file()
            else None
        ),
        "source_manifest_sha256": manifest.get("_source_manifest_sha256"),
        "recipe_sha256": manifest.get("_recipe_sha256"),
        "tokenizer_sha256": manifest.get("_tokenizer_sha256"),
        "shard_manifest_sha256": manifest.get("_shard_manifest_sha256"),
        "authorization_reference_sha256": manifest.get(
            "_authorization_reference_sha256"
        ),
        "base_model_id": manifest.get("_base_model_id"),
        "base_model_revision": manifest.get("_base_model_revision"),
        "license_evidence_id": manifest.get("_base_model_license_evidence_id"),
        "run_name": recipe.get("run_name"),
        "division_id": recipe.get("division_id"),
        "training_split": "train",
        "holdout_used_for_training": False,
        "weight_updates_started": True,
    }
    (output / "checkpoint_manifest.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    weights_present = (
        any(output.glob("*.safetensors")) or (output / "pytorch_model.bin").is_file()
    )
    progress_callback.write_status("completed", 100, weights_updated=weights_present)
    return output


def main():
    parser = argparse.ArgumentParser(
        description="DreamCo opt-in PT/CPT, SFT and DPO weight trainer"
    )
    parser.add_argument(
        "--stage", choices=["pretrain", "sft", "dpo", "all"], required=True
    )
    parser.add_argument(
        "--backend",
        choices=["auto", "local_torch", "transformers"],
        default="auto",
        help="native local scratch training is the default; Transformers is optional interoperability",
    )
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--signature", type=Path, required=True)
    parser.add_argument("--public-key", type=Path, required=True)
    parser.add_argument("--recipe", type=Path, required=True)
    parser.add_argument(
        "--training-target-kind",
        choices=["masterbot", "domain_model"],
        help="required when --recipe is the generated 120-target recipe bundle",
    )
    parser.add_argument(
        "--training-target-id",
        help="zero-padded MasterBot ID or canonical domain_id when selecting from the 120-target bundle",
    )
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--token-shards", type=Path)
    parser.add_argument("--shard-manifest", type=Path)
    parser.add_argument("--shard-signature", type=Path)
    parser.add_argument("--shard-public-key", type=Path)
    parser.add_argument("--input-checkpoint", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--execute", action="store_true", help="actually run optimizer steps"
    )
    parser.add_argument("--authorize-weight-updates", action="store_true")
    parser.add_argument("--authorization-reference")
    parser.add_argument("--run-ticket", type=Path, required=True)
    parser.add_argument("--run-ticket-signature", type=Path, required=True)
    parser.add_argument("--run-ticket-public-key", type=Path, required=True)
    parser.add_argument("--expected-commit-sha", required=True)
    parser.add_argument("--model-id", required=True)
    parser.add_argument("--division-id", required=True)
    parser.add_argument("--backbone-id", required=True)
    parser.add_argument("--backbone-revision", required=True)
    parser.add_argument("--max-token-budget", type=int, required=True)
    parser.add_argument(
        "--readiness-config",
        type=Path,
        help="Signed five-prerequisite readiness artifact map; mandatory for optimizer execution",
    )
    parser.add_argument("--estimated-cost-usd", type=float, default=0.0)
    parser.add_argument("--estimated-gpu-hours", type=float, default=0.0)
    args = parser.parse_args()

    recipe = load_recipe(
        args.recipe, args.training_target_kind, args.training_target_id
    )
    if args.execute and recipe.get("schema") in {
        "dreamco.foundry.recipe.v2",
        "dreamco.foundry.recipe.v3",
    }:
        require_resolved_architecture(
            REPO_ROOT / "config" / "model-architecture-decision.json"
        )
    if recipe.get("schema") in {
        "dreamco.foundry.recipe.v2",
        "dreamco.foundry.recipe.v3",
    }:
        expected_manifest = (
            Path(__file__).resolve().parents[2] / recipe["dataset"]["manifest_path"]
        ).resolve()
        if args.manifest.resolve() != expected_manifest:
            raise PermissionError(
                "native v2 training must use the signed authorization manifest bound by the recipe"
            )
        require_division_tokenizer(args.tokenizer, args.division_id)
    backend = (
        args.backend
        if args.backend != "auto"
        else ("local_torch" if recipe.get("mode") == "scratch" else "transformers")
    )
    if (
        recipe.get("schema")
        in {"dreamco.foundry.recipe.v2", "dreamco.foundry.recipe.v3"}
        and backend != "local_torch"
    ):
        raise PermissionError(
            "recipe v2 may execute only through the native local_torch backend"
        )
    if recipe.get("run_name") != args.model_id:
        raise PermissionError(
            "run-ticket model ID must match the Foundry recipe run_name"
        )
    if (
        recipe.get("schema")
        in {"dreamco.foundry.recipe.v2", "dreamco.foundry.recipe.v3"}
        and recipe.get("model_id") != args.model_id
    ):
        raise PermissionError(
            "run-ticket model ID must match the recipe's canonical model_id"
        )
    if recipe.get("division_id") != args.division_id:
        raise PermissionError(
            "run-ticket division ID must match the Foundry recipe division_id"
        )
    if recipe.get("mode") == "scratch":
        if (
            args.backbone_id != "dreamco-scratch-llama"
            or args.backbone_revision != args.expected_commit_sha
        ):
            raise PermissionError(
                "scratch run tickets must bind the DreamCo scratch backbone and exact source commit"
            )
    else:
        recipe_base = recipe.get("base_model", {})
        if args.backbone_id != recipe_base.get(
            "id"
        ) or args.backbone_revision != recipe_base.get("revision"):
            raise PermissionError(
                "run-ticket backbone binding must match the recipe's exact base model"
            )
    manifest = verify_signed_manifest(
        args.manifest, args.signature, args.public_key, verify_dataset_hashes=False
    )
    verify_run_ticket(
        args.run_ticket,
        args.run_ticket_signature,
        args.run_ticket_public_key,
        args.manifest,
        Path(__file__).resolve().parents[2]
        / "config"
        / "buddy-teacher-permissions.json",
        expected_run_mode="weight_training",
        expected_model_id=args.model_id,
        expected_division_id=args.division_id,
        expected_backbone_id=args.backbone_id,
        expected_backbone_revision=args.backbone_revision,
        expected_commit_sha=args.expected_commit_sha,
        max_token_budget=args.max_token_budget,
    )
    readiness_result = None
    if args.readiness_config is not None:
        readiness_result = TrainingReadinessGate(
            Path(__file__).resolve().parents[2],
            trusted_key_sha256=trusted_key_fingerprints_from_env(),
        ).evaluate(
            args.model_id,
            args.readiness_config,
            source_commit_sha=args.expected_commit_sha,
            estimated_cost_usd=args.estimated_cost_usd,
            estimated_gpu_hours=args.estimated_gpu_hours,
        )
        if args.execute and not readiness_result.unlocked:
            raise PermissionError(
                f"TRAINING BLOCKED for {args.model_id}: {readiness_result.blocking_reasons}"
            )
    if args.execute:
        if args.readiness_config is None:
            raise PermissionError(
                "optimizer execution requires --readiness-config and all five readiness checks"
            )
        if args.estimated_cost_usd <= 0 or args.estimated_gpu_hours <= 0:
            raise PermissionError(
                "optimizer execution requires positive estimated cost and GPU-hour limits"
            )
    manifest["_estimated_cost_usd"] = args.estimated_cost_usd
    manifest["_estimated_gpu_hours"] = args.estimated_gpu_hours
    manifest["_recipe_sha256"] = hashlib.sha256(args.recipe.read_bytes()).hexdigest()
    manifest["_tokenizer_sha256"] = tokenizer_digest(args.tokenizer)
    manifest["_shard_manifest_sha256"] = (
        hashlib.sha256(args.shard_manifest.read_bytes()).hexdigest()
        if args.shard_manifest and args.shard_manifest.is_file()
        else None
    )
    if recipe.get("mode") != "scratch":
        base = recipe.get("base_model", {})
        model_auth = require_model_authorization(
            manifest, base.get("id"), base.get("revision")
        )
        manifest["_base_model_id"] = base.get("id")
        manifest["_base_model_revision"] = base.get("revision")
        manifest["_base_model_license_evidence_id"] = model_auth["license_evidence_id"]
    stages = (
        [
            name
            for name in ("pretrain", "sft", "dpo")
            if recipe.get(name, {}).get("enabled", True)
        ]
        if args.stage == "all"
        else [args.stage]
    )
    if not stages:
        raise ValueError("recipe has no enabled training stages")
    categories = {
        "pretrain": {"study_guides", "verified_trajectories", "general_replay"},
        "sft": {"study_guides", "verified_trajectories"},
        "dpo": {"verified_preferences"},
    }
    counts = {
        stage: sum(
            1
            for _ in iter_authorized_records(
                manifest,
                categories=categories[stage],
                splits={"train"},
                division_id=args.division_id,
            )
        )
        for stage in stages
    }
    if any(counts[stage] == 0 for stage in stages):
        raise ValueError(
            f"no signed, authorized train records for requested stages: {counts}"
        )
    shard_payload = None
    if "pretrain" in stages:
        if not args.shard_manifest or not args.shard_signature or not args.token_shards:
            raise PermissionError(
                "pretraining requires a policy-signed shard manifest and --token-shards directory"
            )
        shard_payload = verify_signed_shard_manifest(
            args.shard_manifest,
            args.shard_signature,
            args.manifest,
            args.signature,
            args.public_key,
            shard_public_key_path=args.shard_public_key,
        )
        if (
            recipe.get("schema")
            in {"dreamco.foundry.recipe.v2", "dreamco.foundry.recipe.v3"}
            and shard_payload.get("division_id") != args.division_id
        ):
            raise PermissionError(
                "signed token-shard manifest division_id does not match the selected lane"
            )
        if shard_payload.get("sequence_length") != int(
            recipe["packing"]["sequence_length"]
        ):
            raise ValueError(
                "signed token-shard sequence_length does not match the selected training recipe"
            )
        if args.token_shards.resolve() != args.shard_manifest.parent.resolve():
            raise PermissionError(
                "--token-shards must be the directory containing the verified signed shard manifest"
            )
        train_entries = shard_payload.get("train")
        if isinstance(train_entries, dict):
            train_entries = [train_entries]
        validation_entries = shard_payload.get("validation")
        if isinstance(validation_entries, dict):
            validation_entries = [validation_entries]
        all_shard_entries = list(train_entries or []) + list(validation_entries or [])
        if not train_entries:
            raise ValueError("signed shard manifest has no train shard")
        total_train_tokens = sum(int(item.get("tokens", 0)) for item in train_entries)
        if total_train_tokens > args.max_token_budget:
            raise PermissionError(
                "signed training shards exceed the run-ticket token budget"
            )
        shard_limit = int(recipe["packing"].get("shard_size_tokens", 5_000_000))
        if int(shard_payload.get("shard_size_tokens", 0)) != shard_limit:
            raise ValueError(
                "signed shard manifest shard_size_tokens does not match the recipe"
            )
        if any(int(item.get("tokens", 0)) > shard_limit for item in all_shard_entries):
            raise ValueError(
                "signed token shard exceeds the recipe shard_size_tokens limit"
            )

    if not args.execute:
        summary = {
            "schema": "dreamco.foundry.training_preflight.v1",
            "stages": stages,
            "authorized_train_records": counts,
            "excluded_splits": ["validation", "holdout"],
            "weight_updates_started": False,
            "backend": backend,
            "training_readiness": (
                readiness_result.to_dict()
                if readiness_result is not None
                else {
                    "unlocked": False,
                    "detail": "Five-prerequisite readiness config not supplied",
                }
            ),
            "next_step": "Review the signed dataset, recipe and five-prerequisite readiness report; optimizer execution remains blocked until all checks pass.",
        }
        print(json.dumps(summary, sort_keys=True))
        return
    if not args.authorize_weight_updates or not args.authorization_reference:
        raise PermissionError(
            "optimizer steps require --authorize-weight-updates and --authorization-reference"
        )
    if not args.authorization_reference.strip():
        raise PermissionError("authorization reference must be non-empty")
    manifest["_authorization_reference_sha256"] = hashlib.sha256(
        args.authorization_reference.strip().encode("utf-8")
    ).hexdigest()

    if backend == "local_torch":
        require_network_namespace_isolation()
        if recipe.get("schema") in {
            "dreamco.foundry.recipe.v2",
            "dreamco.foundry.recipe.v3",
        }:
            manifest["_network_isolation_verified"] = True
            recipe["_network_isolation_verified"] = True
        if recipe.get("mode") != "scratch":
            raise PermissionError(
                "native local_torch backend currently supports DreamCo scratch recipes only"
            )
        if recipe.get("architecture", {}).get("adapter") in {"lora", "qlora"}:
            raise PermissionError(
                "native local_torch backend does not load third-party adapter formats"
            )
        try:
            from .local_scratch_trainer import train_local_stage
        except ImportError:
            from local_scratch_trainer import train_local_stage
        active = args.input_checkpoint
        if stages[0] in {"sft", "dpo"} and active is None:
            previous = "pretrain" if stages[0] == "sft" else "sft"
            candidate = Path(recipe["artifact_dir"]) / "checkpoints" / previous
            if candidate.exists():
                active = candidate
            else:
                raise ValueError(
                    f"{stages[0]} requires --input-checkpoint or an existing {previous} checkpoint"
                )
        for stage_index, stage in enumerate(stages):
            manifest["_active_training_stages"] = stages[: stage_index + 1]
            if args.output and len(stages) > 1:
                target = args.output / stage
            else:
                target = args.output or (
                    Path(recipe["artifact_dir"]) / "checkpoints" / stage
                )
            active = train_local_stage(
                stage,
                recipe,
                manifest,
                args.tokenizer,
                shard_payload,
                active,
                target,
            )
        print(
            json.dumps(
                {
                    "stages_completed": stages,
                    "final_checkpoint": str(active),
                    "backend": "dreamco_native_torch",
                    "network_access": (
                        "denied"
                        if manifest.get("_network_isolation_verified") is True
                        else "not_verified"
                    ),
                    "network_isolation_verified": manifest.get(
                        "_network_isolation_verified"
                    )
                    is True,
                    "huggingface_dependency": False,
                },
                sort_keys=True,
            )
        )
        return

    if backend != "transformers":
        raise ValueError("unsupported Foundry backend")

    active = args.input_checkpoint
    if stages[0] == "sft" and active is None and recipe.get("mode") != "scratch":
        # Open-weight SFT/QLoRA may start directly from the pinned, authorized base model.
        active = None
    elif stages[0] in {"sft", "dpo"} and active is None:
        previous = "pretrain" if stages[0] == "sft" else "sft"
        candidate = Path(recipe["artifact_dir"]) / "checkpoints" / previous
        if candidate.exists():
            active = candidate
        else:
            raise ValueError(
                f"{stages[0]} requires --input-checkpoint or an existing {previous} checkpoint"
            )
    for stage in stages:
        if args.output and len(stages) > 1:
            target = args.output / stage
        else:
            target = args.output or (
                Path(recipe["artifact_dir"]) / "checkpoints" / stage
            )
        active = execute_stage(
            stage,
            recipe,
            manifest,
            args.tokenizer,
            args.token_shards,
            active,
            target,
            shard_payload=shard_payload,
        )
    print(
        json.dumps(
            {"stages_completed": stages, "final_checkpoint": str(active)},
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
