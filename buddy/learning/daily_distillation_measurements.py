"""Fail-closed daily rollup for Buddy's independent learning and distillation measurements."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
from datetime import UTC, date, datetime
from pathlib import Path

SCHEMA = "dreamco.buddy.daily_distillation_events.v1"
REPORT_SCHEMA = "dreamco.buddy.daily_distillation_report.v1"
CATEGORIES = (
    "study_learning_completed",
    "coding_exercise_completed",
    "full_weight_update_completed",
    "image_distillation_completed",
)
TARGET_PARAMETERS = 54_342_144


def canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_file(root: Path, relative: object) -> Path:
    if not isinstance(relative, str) or not relative.strip():
        raise ValueError("evidence_path must be a non-empty relative path")
    candidate = root / relative
    if candidate.is_symlink():
        raise ValueError("symlink evidence is prohibited")
    resolved_root = root.resolve(strict=True)
    resolved = candidate.resolve(strict=True)
    if resolved_root not in resolved.parents or not resolved.is_file():
        raise ValueError("evidence path must be a regular file inside evidence_root")
    return resolved


def load_targets(registry_path: Path) -> list[dict]:
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    masterbots = registry.get("masterbot_models")
    domain_registry_ref = registry.get("domain_registry")
    if not isinstance(masterbots, list) or not isinstance(domain_registry_ref, str):
        raise ValueError(  # noqa: TRY004
            "fleet registry must contain masterbot_models and a domain_registry path"
        )
    domain_registry_path = Path(domain_registry_ref)
    if not domain_registry_path.is_absolute():
        local_candidate = registry_path.parent / domain_registry_path
        domain_registry_path = (
            local_candidate
            if local_candidate.is_file()
            else Path.cwd() / domain_registry_path
        )
    domain_registry = json.loads(domain_registry_path.read_text(encoding="utf-8"))
    domains = domain_registry.get("domains")
    if not isinstance(domains, list):
        raise ValueError("domain registry must contain a domains array")  # noqa: TRY004
    if (
        len(masterbots) != 65
        or len(domains) != 55
        or registry.get("canonical_model_count") != 120
    ):
        raise ValueError(
            "canonical registry must contain exactly 65 MasterBots and 55 domain models"
        )
    targets = []
    for model_class, rows in (("masterbot", masterbots), ("domain", domains)):
        for row in rows:
            model_id = row.get("model_id")
            if not isinstance(model_id, str) or not model_id.strip():
                raise ValueError(f"{model_class} registry row is missing model_id")
            targets.append({"model_id": model_id, "model_class": model_class})
    if len({row["model_id"] for row in targets}) != 120:
        raise ValueError("model IDs must be unique across all 120 independent targets")
    return targets


def _is_sha256(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(ch in "0123456789abcdef" for ch in value)
    )


def _positive_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _verify_event(
    event: dict, root: Path, key: bytes, day: str
) -> tuple[str, str, dict | None]:
    if not key:
        return "blocked", "trusted_runtime_hmac_secret_unavailable", None
    signature = event.get("attestation_hmac_sha256")
    unsigned = {k: v for k, v in event.items() if k != "attestation_hmac_sha256"}
    expected = hmac.new(key, canonical(unsigned), hashlib.sha256).hexdigest()
    if not isinstance(signature, str) or not hmac.compare_digest(signature, expected):
        return "blocked", "trusted_runtime_attestation_missing_or_invalid", None
    if event.get("event_date") != day:
        return "blocked", "event_date_does_not_match_requested_daily_window", None
    category = event.get("category")
    if category not in CATEGORIES:
        return "failed", "unknown_measurement_category", None
    try:
        evidence_path = _safe_file(root, event.get("evidence_path"))
        if sha256_file(evidence_path) != event.get("evidence_sha256"):
            return "failed", "evidence_sha256_mismatch", None
        evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return "blocked", "evidence_unavailable_or_invalid:" + type(exc).__name__, None
    if not isinstance(evidence, dict) or evidence.get("model_id") != event.get(
        "model_id"
    ):
        return "failed", "evidence_model_identity_mismatch", None
    if category == "study_learning_completed":
        required = (
            evidence.get("lesson_id"),
            evidence.get("source_provenance"),
            evidence.get("rights_approval_ref"),
            evidence.get("teach_back"),
            (
                evidence.get("assessment", {}).get("evaluator_id")
                if isinstance(evidence.get("assessment"), dict)
                else None
            ),
        )
        assessment = (
            evidence.get("assessment")
            if isinstance(evidence.get("assessment"), dict)
            else {}
        )
        passed = (
            all(isinstance(v, str) and v.strip() for v in required)
            and evidence.get("rights_status") in {"APPROVED_FOR_STUDY", "VERIFIED"}
            and assessment.get("passed") is True
        )
        return (
            (
                "passed",
                "authorized_lesson_and_independent_assessment_verified",
                evidence,
            )
            if passed
            else ("blocked", "study_provenance_or_assessment_incomplete", evidence)
        )
    if category == "coding_exercise_completed":
        sandbox = (
            evidence.get("sandbox") if isinstance(evidence.get("sandbox"), dict) else {}
        )
        tests = evidence.get("tests") if isinstance(evidence.get("tests"), dict) else {}
        rubric = (
            evidence.get("rubric") if isinstance(evidence.get("rubric"), dict) else {}
        )
        try:
            artifact = _safe_file(root, evidence.get("artifact_path"))
            artifact_ok = sha256_file(artifact) == evidence.get("artifact_sha256")
            score_ok = float(rubric.get("score", -1)) >= float(
                rubric.get("minimum_score", 1.0)
            )
        except (OSError, ValueError, TypeError):
            artifact_ok, score_ok = False, False
        passed = (
            isinstance(evidence.get("task_id"), str)
            and bool(evidence["task_id"].strip())
            and isinstance(evidence.get("source_revision"), str)
            and len(evidence["source_revision"]) == 40
            and all(
                ch in "0123456789abcdef" for ch in evidence["source_revision"].lower()
            )
            and bool(evidence.get("rights_approval_ref"))
            and sandbox.get("isolated") is True
            and bool(sandbox.get("attestation_id"))
            and type(tests.get("exit_code")) is int
            and tests.get("exit_code") == 0
            and _positive_int(tests.get("count"))
            and tests.get("independent_verification") == "passed"
            and artifact_ok
            and score_ok
        )
        return (
            (
                "passed",
                "sandbox_artifact_tests_and_independent_rubric_verified",
                evidence,
            )
            if passed
            else (
                "blocked",
                "coding_exercise_execution_or_verification_incomplete",
                evidence,
            )
        )
    if category == "image_distillation_completed":
        assessment = (
            evidence.get("assessment")
            if isinstance(evidence.get("assessment"), dict)
            else {}
        )
        visual_runtime = (
            evidence.get("visual_runtime")
            if isinstance(evidence.get("visual_runtime"), dict)
            else {}
        )
        try:
            image_path = _safe_file(root, evidence.get("image_asset_path"))
            output_path = _safe_file(root, evidence.get("visual_output_path"))
            image_ok = sha256_file(image_path) == evidence.get("image_asset_sha256")
            output_ok = sha256_file(output_path) == evidence.get("visual_output_sha256")
        except (OSError, ValueError):
            image_ok, output_ok = False, False
        passed = (
            image_ok
            and output_ok
            and isinstance(evidence.get("image_source_url"), str)
            and bool(evidence["image_source_url"].strip())
            and isinstance(evidence.get("image_license"), str)
            and bool(evidence["image_license"].strip())
            and isinstance(evidence.get("rights_approval_ref"), str)
            and bool(evidence["rights_approval_ref"].strip())
            and evidence.get("model_class") == event.get("model_class")
            and evidence.get("rights_status") == "APPROVED_FOR_IMAGE_DISTILLATION"
            and bool(evidence.get("task_id"))
            and visual_runtime.get("vision_capable") is True
            and bool(visual_runtime.get("runtime_id"))
            and isinstance(assessment.get("evaluator_id"), str)
            and bool(assessment["evaluator_id"].strip())
            and assessment.get("passed") is True
            and assessment.get("independent_holdout") is True
            and assessment.get("holdout_used_for_training") is False
        )
        return (
            (
                "passed",
                "rights_cleared_image_input_and_independent_visual_assessment_verified",
                evidence,
            )
            if passed
            else (
                "blocked",
                "image_rights_runtime_or_visual_assessment_incomplete",
                evidence,
            )
        )
    training = (
        evidence.get("training") if isinstance(evidence.get("training"), dict) else {}
    )
    try:
        checkpoint = _safe_file(root, training.get("checkpoint_path"))
        checkpoint_ok = sha256_file(checkpoint) == training.get("checkpoint_sha256")
    except (OSError, ValueError):
        checkpoint_ok = False
    before = training.get("before_weights_sha256")
    after = training.get("after_weights_sha256")
    metrics = (
        training.get("metrics") if isinstance(training.get("metrics"), dict) else {}
    )
    passed = (
        evidence.get("model_class") in {"masterbot", "domain"}
        and evidence.get("model_class") == event.get("model_class")
        and training.get("parameter_count") == TARGET_PARAMETERS
        and training.get("trainable_parameter_count") == TARGET_PARAMETERS
        and training.get("training_scope") == "all_model_parameters"
        and _positive_int(training.get("optimizer_steps"))
        and _is_sha256(before)
        and _is_sha256(after)
        and before != after
        and checkpoint_ok
        and training.get("checkpoint_reload_verified") is True
        and training.get("independent_holdout_passed") is True
        and training.get("regression_passed") is True
        and training.get("safety_passed") is True
        and _is_sha256(training.get("dataset_manifest_sha256"))
        and _is_sha256(training.get("train_split_sha256"))
        and _is_sha256(training.get("validation_split_sha256"))
        and _is_sha256(training.get("holdout_sha256"))
        and _is_sha256(training.get("evaluation_receipt_sha256"))
        and bool(training.get("holdout_evaluator_id"))
        and bool(training.get("run_id"))
        and bool(training.get("rights_approval_ref"))
        and isinstance(training.get("code_revision"), str)
        and len(training["code_revision"]) == 40
        and all(ch in "0123456789abcdef" for ch in training["code_revision"].lower())
        and _is_sha256(training.get("dependency_lock_sha256"))
        and bool(training.get("seed") is not None)
        and bool(training.get("hardware"))
        and bool(training.get("compute_budget"))
        and bool(training.get("optimizer_configuration"))
        and bool(metrics)
    )
    return (
        ("passed", "full_weight_update_and_independent_evaluation_verified", evidence)
        if passed
        else (
            "blocked",
            "full_weight_training_evidence_incomplete_or_invalid",
            evidence,
        )
    )


def build_report(
    registry_path: Path,
    events_path: Path,
    evidence_root: Path,
    day: str,
    key: bytes | None,
) -> dict:
    targets = load_targets(registry_path)
    payload = json.loads(events_path.read_text(encoding="utf-8"))
    if payload.get("schema") != SCHEMA or not isinstance(payload.get("events"), list):
        raise ValueError("daily event input has an unsupported schema")
    if key is None:
        key = b""
    by_model = {
        target["model_id"]: {category: [] for category in CATEGORIES}
        for target in targets
    }
    model_classes = {target["model_id"]: target["model_class"] for target in targets}
    seen = set()
    rejected = []
    for event in payload["events"]:
        if not isinstance(event, dict):
            rejected.append({"reason": "event_must_be_object"})
            continue
        event_id = event.get("event_id")
        model_id = event.get("model_id")
        if not isinstance(event_id, str) or not event_id.strip() or event_id in seen:
            rejected.append(
                {"event_id": event_id, "reason": "missing_or_duplicate_event_id"}
            )
            continue
        seen.add(event_id)
        if not isinstance(model_id, str) or model_id not in by_model:
            rejected.append(
                {"event_id": event_id, "reason": "unknown_or_malformed_model_id"}
            )
            continue
        category = event.get("category")
        if (
            category in {"full_weight_update_completed", "image_distillation_completed"}
            and event.get("model_class") != model_classes[model_id]
        ):
            status, reason = "failed", "model_class_does_not_match_canonical_registry"
        else:
            status, reason, _ = _verify_event(event, evidence_root, key, day)
        if category in CATEGORIES:
            by_model[model_id][category].append(
                {
                    "event_id": event_id,
                    "status": status,
                    "reason": reason,
                    "evidence_path": event.get("evidence_path"),
                    "evidence_sha256": event.get("evidence_sha256"),
                }
            )
        else:
            rejected.append({"event_id": event_id, "reason": reason})
    model_rows = []
    for target in targets:
        measurements = {}
        for category in CATEGORIES:
            rows = by_model[target["model_id"]][category]
            passed = [row for row in rows if row["status"] == "passed"]
            failed = [row for row in rows if row["status"] == "failed"]
            blocked = [row for row in rows if row["status"] == "blocked"]
            status = (
                "passed"
                if passed
                else ("failed" if failed else ("blocked" if blocked else "unknown"))
            )
            measurements[category] = {
                "status": status,
                "verified_event_count": len(passed),
                "events": rows,
                "blockers": [
                    row["reason"] for row in rows if row["status"] != "passed"
                ],
            }
        model_rows.append({**target, "measurements": measurements})
    fleet = {}
    for category in CATEGORIES:
        statuses = [row["measurements"][category]["status"] for row in model_rows]
        fleet[category] = {
            "passed_targets": statuses.count("passed"),
            "failed_targets": statuses.count("failed"),
            "blocked_targets": statuses.count("blocked"),
            "unknown_targets": statuses.count("unknown"),
            "denominator": 120,
        }
    return {
        "schema": REPORT_SCHEMA,
        "event_schema": SCHEMA,
        "date": day,
        "generated_at": datetime.now(UTC).isoformat(),
        "fleet": fleet,
        "models": model_rows,
        "rejected_events": rejected,
        "truth_boundary": {
            "measurement_categories_are_independent": True,
            "image_distillation_is_separate_from_text_study_coding_and_weight_updates": True,
            "missing_evidence_is_not_a_pass": True,
            "weights_trained_claimed_by_default": False,
            "production_ready": False,
            "reason": "This report measures signed daily evidence; it does not authorize training or production promotion. Image distillation additionally requires a vision-capable runtime and separately rights-cleared image assets.",
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registry", default="config/model-fleet-120-registry.json")
    parser.add_argument(
        "--events", default="buddy/learning/daily_distillation_events.json"
    )
    parser.add_argument(
        "--evidence-root", default="artifacts/daily-distillation-evidence"
    )
    parser.add_argument("--out", default="artifacts/daily-distillation-report.json")
    parser.add_argument("--day", default=date.today().isoformat())
    args = parser.parse_args()
    root = Path(args.evidence_root)
    root.mkdir(parents=True, exist_ok=True)
    key_text = os.environ.get("BUDDY_DISTILLATION_EVIDENCE_HMAC_KEY", "")
    report = build_report(
        Path(args.registry),
        Path(args.events),
        root,
        args.day,
        key_text.encode("utf-8") if key_text else None,
    )
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "date": report["date"],
                "fleet": report["fleet"],
                "model_targets": len(report["models"]),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
