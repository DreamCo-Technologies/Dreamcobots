#!/usr/bin/env python3
"""Validate governed Buddy study and model-training policy without running jobs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "config" / "buddy-continuous-study-policy.json"
CROSSWALK = ROOT / "config" / "generated" / "masterbot-55-domain-crosswalk.json"
EXPECTED_PARAMETERS = 54_342_144
EXPECTED_DOMAINS = 55
EXPECTED_MASTERBOTS = 65
EXPECTED_SHARED_MASTERBOTS = 20
EXPECTED_MODELS = EXPECTED_DOMAINS + EXPECTED_MASTERBOTS


def validate(policy: dict[str, Any], crosswalk: dict[str, Any]) -> list[str]:
    """Return every policy violation; this function performs no I/O or side effects."""
    errors: list[str] = []
    if policy.get("schema") != "dreamco.buddy_continuous_study_policy.v1":
        errors.append("unsupported policy schema")

    schedule = policy.get("schedule", {})
    domains = crosswalk.get("domains", [])
    if not isinstance(domains, list) or len(domains) != EXPECTED_DOMAINS:
        errors.append("canonical crosswalk must contain exactly 55 domain divisions")
        domains = domains if isinstance(domains, list) else []
    if (
        sum(
            row.get("mapping_status") == "approved_exact_name_match"
            for row in domains
            if isinstance(row, dict)
        )
        != 45
    ):
        errors.append("crosswalk must preserve 45 approved primary mappings")
    if (
        sum(
            row.get("mapping_status") == "approved_collaborator_mapping"
            for row in domains
            if isinstance(row, dict)
        )
        != 10
    ):
        errors.append("crosswalk must preserve 10 approved collaborator mappings")

    if schedule.get("domain_count") != EXPECTED_DOMAINS:
        errors.append(
            "domain_count must be 55; shared-platform MasterBots are not divisions"
        )
    if (
        schedule.get("masterbot_count") != EXPECTED_MASTERBOTS
        or schedule.get("shared_platform_masterbot_count") != EXPECTED_SHARED_MASTERBOTS
    ):
        errors.append("65 MasterBots must remain separate from the 55 domain divisions")

    slots_per_domain = schedule.get("daily_lesson_slots_per_domain")
    if (
        not isinstance(slots_per_domain, int)
        or isinstance(slots_per_domain, bool)
        or slots_per_domain < 0
    ):
        errors.append("daily_lesson_slots_per_domain must be a non-negative integer")
    elif schedule.get("daily_planned_slots") != slots_per_domain * EXPECTED_DOMAINS:
        errors.append(
            "daily_planned_slots must equal per-domain slots times the 55 domain profiles"
        )
    if schedule.get("mode") != "continuous_24x7_with_resource_governors":
        errors.append("continuous schedule must retain resource governors")

    mastery = policy.get("mastery", {})
    if mastery.get("require_holdout_for_mastery") is not True:
        errors.append("holdout must be required for mastery")
    if mastery.get("regression_must_pass") is not True:
        errors.append("regression must pass before mastery")

    resources = policy.get("resource_governors", {})
    if resources.get("paid_compute_requires_separate_approval") is not True:
        errors.append("paid compute must require separate approval")
    if resources.get("pause_when_no_authorized_work_exists") is not True:
        errors.append("scheduler must pause when no authorized work exists")
    if resources.get("max_concurrent_training_jobs") != 1:
        errors.append("training concurrency must remain limited to one job")
    if resources.get("no_infinite_retry_loops") is not True:
        errors.append("unbounded training retry loops must be disabled")

    permissions = policy.get("source_permissions", {})
    for key in (
        "transcript_download_default",
        "media_download_default",
        "model_training_default",
    ):
        if permissions.get(key) is not False:
            errors.append(f"{key} must remain false by default")
    if permissions.get("unknown_rights") != "BLOCKED":
        errors.append("unknown rights must be blocked")
    if permissions.get("require_item_level_rights_evidence") is not True:
        errors.append("item-level rights evidence must be required")
    if (
        permissions.get("evaluation_permission_separate_from_training_permission")
        is not True
    ):
        errors.append(
            "evaluation permission must remain separate from training permission"
        )

    model = policy.get("model_build", {})
    model_training = policy.get("model_training", {})
    if model.get("target_parameters_per_division") != EXPECTED_PARAMETERS:
        errors.append("per-division parameter target must be exactly 54,342,144")
    if model_training.get("parameter_count_target") != EXPECTED_PARAMETERS:
        errors.append("model-training parameter target must be exactly 54,342,144")
    if model_training.get("parameter_count_tolerance") != 0:
        errors.append("model-training parameter-count tolerance must be zero")
    if model.get("no_claim_of_gpt5_equivalence") is not True:
        errors.append("parameter count must not be presented as GPT-5 equivalence")
    if model.get("division_specific_data_and_evaluation") is not True:
        errors.append("each model must retain division-specific data and evaluation")
    if model_training.get("full_weight_training_required") is not True:
        errors.append("each model must require independently trained full weights")
    if model_training.get("shared_trainable_weights_allowed") is not False:
        errors.append("shared trainable weights must remain disallowed")

    if (
        model_training.get("canonical_model_count") != EXPECTED_MODELS
        or schedule.get("model_target_count") != EXPECTED_MODELS
    ):
        errors.append(
            "canonical model target must remain exactly 120 (55 domain + 65 MasterBot)"
        )
    if (
        model_training.get("domain_specialist_models") != EXPECTED_DOMAINS
        or schedule.get("domain_model_count") != EXPECTED_DOMAINS
    ):
        errors.append("domain specialist model count must remain exactly 55")
    if (
        model_training.get("masterbot_models") != EXPECTED_MASTERBOTS
        or schedule.get("masterbot_model_count") != EXPECTED_MASTERBOTS
    ):
        errors.append("MasterBot model count must remain exactly 65")
    if schedule.get("daily_lesson_slots_per_model") != 5:
        errors.append("daily lesson slots per model must remain exactly 5")
    if (
        model_training.get("training_status")
        != "BLOCKED_UNTIL_RUNTIME_MIGRATION_AND_PER_MODEL_RIGHTS_APPROVAL"
    ):
        errors.append(
            "model training must remain blocked until runtime migration and per-model rights approval"
        )
    return errors


def main() -> int:
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    crosswalk = json.loads(CROSSWALK.read_text(encoding="utf-8"))
    errors = validate(policy, crosswalk)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    print(
        "Continuous study policy valid: 55 domain divisions, 65 MasterBots (20 shared platform), 120 independent model targets, governed schedule, rights, holdout, and budget gates enforced."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
