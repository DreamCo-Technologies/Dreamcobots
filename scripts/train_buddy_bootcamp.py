#!/usr/bin/env python3
"""Bootstrap and validate the canonical DreamCo 65-lane Bootcamp plan.

This command deliberately does NOT train model weights or issue a mastery
certificate. It validates the canonical registry and its supporting profiles,
then emits one auditable PLAN_ONLY_NOT_EXECUTED record per canonical lane.
Actual weight updates remain in tools/execute_buddy_training_job.py and require
an owner-approved job manifest, rights-approved data, and explicit compute
approval.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = ROOT / "config" / "masterbot-65-registry.json"
POLICY_PATH = ROOT / "config" / "division-reconciliation-policy.json"
PLATFORM_PROFILES_PATH = ROOT / "config" / "masterbot_profiles" / "masterbots-46-65.json"
DOMAIN_PROFILE_ROOT = ROOT / "config" / "divisions"
DEFAULT_OUTPUT = ROOT / "artifacts" / "buddy-bootcamp" / "bootstrap"
PLAN_BUILDER_PATH = ROOT / "tools" / "buddy_masterbot_training_lane.py"


def _display_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"required source file is missing: {_display_path(path)}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid JSON in {_display_path(path)}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"expected a JSON object in {_display_path(path)}")
    return value


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _slug(name: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")
    if not value:
        raise ValueError(f"cannot create a stable slug for division name {name!r}")
    return value


def _load_plan_builder():
    if not PLAN_BUILDER_PATH.is_file():
        raise ValueError("existing plan-only lane builder is missing: tools/buddy_masterbot_training_lane.py")
    spec = importlib.util.spec_from_file_location("buddy_masterbot_training_lane", PLAN_BUILDER_PATH)
    if spec is None or spec.loader is None:
        raise ValueError("could not load the existing plan-only MasterBot lane builder")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.build_plan


def validate_sources(
    registry_path: Path = REGISTRY_PATH,
    policy_path: Path = POLICY_PATH,
    platform_profiles_path: Path = PLATFORM_PROFILES_PATH,
    domain_profile_root: Path = DOMAIN_PROFILE_ROOT,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    registry = _read_json(registry_path)
    policy = _read_json(policy_path)
    platform_profiles = _read_json(platform_profiles_path)

    divisions = registry.get("divisions")
    expected_count = registry.get("canonical_count")
    if expected_count != 65 or not isinstance(divisions, list) or len(divisions) != 65:
        raise ValueError("canonical MasterBot registry must declare exactly 65 divisions")

    ids = [row.get("id") for row in divisions if isinstance(row, dict)]
    if len(ids) != 65 or sorted(ids) != list(range(1, 66)):
        raise ValueError("canonical registry IDs must be the unique integer range 1..65")
    if any(not isinstance(row.get("name"), str) or not row["name"].strip() for row in divisions):
        raise ValueError("every canonical division must have a non-empty name")
    names = [row["name"].strip() for row in divisions]
    if len(set(names)) != 65:
        raise ValueError("canonical MasterBot names must be unique; resolve collisions in the source registry")

    for row in divisions[:45]:
        profile_path = domain_profile_root / f"{row['name'].lower()}.json"
        profile = _read_json(profile_path)
        identity = profile.get("identity") or {}
        if identity.get("division") != row["name"]:
            raise ValueError(
                f"domain profile mismatch for ID {row['id']} {row['name']}: "
                f"identity.division={identity.get('division')!r}"
            )
        if not isinstance(profile.get("mission"), str) or not profile["mission"].strip():
            raise ValueError(f"domain profile for {row['name']} is missing its mission")
        if not isinstance(profile.get("capabilities"), list):
            raise ValueError(f"domain profile for {row['name']} must declare a capabilities list")

    platform_rows = platform_profiles.get("masterbots")
    if not isinstance(platform_rows, list) or len(platform_rows) != 20:
        raise ValueError("platform profile catalog must contain exactly 20 MasterBots")
    expected_platform = [(row["id"], row["name"]) for row in divisions[45:]]
    actual_platform = [(row.get("id"), row.get("name")) for row in platform_rows]
    if actual_platform != expected_platform:
        raise ValueError("platform profile catalog must match canonical registry IDs 46..65 in order")

    if policy.get("core_division_count") != 45:
        raise ValueError("division reconciliation policy must preserve 45 core divisions")
    if policy.get("total_domain_division_count") != 55:
        raise ValueError("division reconciliation policy must declare 55 total domain identities")
    additional = policy.get("additional_divisions")
    if not isinstance(additional, dict) or len(additional) != 10:
        raise ValueError("division reconciliation policy must declare 10 supplemental domain portfolios")
    platform = policy.get("platform_masterbots") or {}
    if (platform.get("first_id"), platform.get("last_id")) != (46, 65):
        raise ValueError("platform MasterBot policy must cover IDs 46..65")

    return registry, policy, platform_profiles, divisions


def build_bootstrap(
    output_dir: Path = DEFAULT_OUTPUT,
    *,
    registry_path: Path = REGISTRY_PATH,
    policy_path: Path = POLICY_PATH,
    platform_profiles_path: Path = PLATFORM_PROFILES_PATH,
    domain_profile_root: Path = DOMAIN_PROFILE_ROOT,
    run_id: str = "local",
    run_attempt: str = "1",
    plan_builder=None,
) -> dict[str, Any]:
    registry, policy, platform_profiles, divisions = validate_sources(
        registry_path, policy_path, platform_profiles_path, domain_profile_root
    )
    build_plan = plan_builder or _load_plan_builder()
    lifecycle = registry.get("training_lifecycle", [])
    created_at = datetime.now(timezone.utc).isoformat()
    output_dir.mkdir(parents=True, exist_ok=True)

    plans = []
    for bot in divisions:
        plan = build_plan(bot, run_id=run_id, run_attempt=run_attempt, lifecycle=lifecycle)
        plan["masterbot_id"] = bot["id"]
        plan["masterbot"] = bot["name"]
        plan["division_key"] = f"{bot['id']:02d}-{_slug(bot['name'])}"
        plan["status"] = "PLAN_ONLY_NOT_EXECUTED"
        plan["artifact_kind"] = "PLAN_ONLY_NOT_A_MODEL_CHECKPOINT"
        plan["weights_trained"] = False
        plan["training_job_executed"] = False
        plan["compute_consumed"] = False
        plan_dir = output_dir / "lanes" / plan["division_key"]
        plan_dir.mkdir(parents=True, exist_ok=True)
        plan_path = plan_dir / "latest-plan.json"
        plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        plans.append({
            "id": bot["id"],
            "name": bot["name"],
            "division_key": plan["division_key"],
            "plan_path": _display_path(plan_path),
            "plan_sha256": _sha256_file(plan_path),
        })

    core_count = policy["core_division_count"]
    supplemental_count = len(policy["additional_divisions"])
    platform_count = len(platform_profiles["masterbots"])
    report = {
        "schema": "dreamco.buddy_bootcamp_65_lane_bootstrap.v1",
        "created_at": created_at,
        "status": "PLAN_ONLY_NOT_EXECUTED",
        "certification_status": "NOT_CERTIFIED",
        "certification_reason": "This bootstrap validates canonical lanes and emits plans; it does not train weights or run domain mastery benchmarks.",
        "canonical_masterbot_count": len(divisions),
        "canonical_registry_sha256": _sha256_file(registry_path),
        "reconciliation_policy_sha256": _sha256_file(policy_path),
        "platform_profiles_sha256": _sha256_file(platform_profiles_path),
        "count_semantics": {
            "core_domain_divisions": core_count,
            "supplemental_domain_portfolios": supplemental_count,
            "total_domain_identities_per_policy": core_count + supplemental_count,
            "shared_platform_masterbots": platform_count,
            "canonical_masterbot_lanes": len(divisions),
            "note": "The 10 supplemental domain portfolios are tracked by the reconciliation policy and are not silently assigned new IDs in the canonical 65-lane MasterBot registry."
        },
        "execution": {
            "training_data_generated": False,
            "training_rights_claimed": False,
            "model_weights_updated": False,
            "holdout_evaluation_run": False,
            "mastery_certificate_issued": False,
            "existing_authorized_training_entrypoint": "tools/execute_buddy_training_job.py"
        },
        "lane_plans_written": len(plans),
        "lanes": plans
    }
    report_path = output_dir / "bootstrap-report.json"
    report["report_path"] = _display_path(report_path)
    digest_payload = json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    report["report_sha256"] = hashlib.sha256(digest_payload).hexdigest()
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--run-id", default="local")
    parser.add_argument("--run-attempt", default="1")
    parser.add_argument("--check", action="store_true", help="validate source registries without writing plans")
    args = parser.parse_args()
    try:
        if args.check:
            _, policy, platform_profiles, divisions = validate_sources()
            result = {
                "status": "VALIDATED_PLAN_ONLY_INPUTS",
                "canonical_masterbot_count": len(divisions),
                "core_domain_divisions": policy["core_division_count"],
                "supplemental_domain_portfolios": len(policy["additional_divisions"]),
                "shared_platform_masterbots": len(platform_profiles["masterbots"])
            }
        else:
            result = build_bootstrap(args.output_dir, run_id=args.run_id, run_attempt=args.run_attempt)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"BOOTCAMP_BOOTSTRAP_BLOCKED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
