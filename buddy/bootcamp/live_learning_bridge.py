"""Bridge DreamCo Bootcamp learning routes to Buddy's task execution contract.

This adapter prepares an auditable execution request and evaluates completion
events. It does not execute tools, fetch course content, launch paid compute, or
train model weights; the existing Buddy runtime remains the execution authority.
"""
from __future__ import annotations

from typing import Iterable, Mapping, Any, Callable

from buddy.bootcamp.task_learning_router import (
    LearningResource,
    TaskRequest,
    build_learning_route,
)

REQUEST_SCHEMA = "dreamco.learning_execution_request.v1"
RESULT_SCHEMA = "dreamco.learning_execution_result.v1"


def prepare_learning_execution(
    task: TaskRequest,
    resources: Iterable[LearningResource],
    *,
    request_id: str,
    task_id: str,
    sandbox_profile: str,
    allowed_tools: Iterable[str] = (),
    source_rights_refs: Iterable[str] = (),
    original_lesson_id: str | None = None,
    practice_task_ids: Iterable[str] = (),
    benchmark_ids: Iterable[str] = (),
    compute_budget_usd: float = 0.0,
    time_budget_seconds: int = 300,
    approval_requirements: Iterable[str] = (),
) -> dict[str, Any]:
    """Create a packet for Buddy's existing authorized execution runtime."""
    route = build_learning_route(task, resources)
    if route["status"] != "route_ready":
        return {
            "schema": REQUEST_SCHEMA,
            "request_id": request_id,
            "task_id": task_id,
            "status": "blocked",
            "reason": route.get("next_action", "no_eligible_learning_resource"),
            "route": route,
            "execution_started": False,
            "weights_trained": False,
        }
    approvals = set(approval_requirements)
    selected_resource = route["selected_resource"]["resource"]
    if selected_resource.get("requires_account"):
        approvals.add("user_authorizes_external_learning_source_connection")
    access = str(selected_resource.get("access", "free")).casefold()
    if access in {"paid", "freemium"} or float(selected_resource.get("cost_per_hour_usd", 0.0)) > 0:
        approvals.add("user_approves_paid_learning_resource_or_compute")
    approvals = sorted(approvals)
    return {
        "schema": REQUEST_SCHEMA,
        "request_id": request_id,
        "user_goal": task.request,
        "task_id": task_id,
        "required_capabilities": list(task.skills),
        "selected_resources": [route["selected_resource"]],
        "source_rights_refs": sorted(set(source_rights_refs)),
        "original_lesson_id": original_lesson_id,
        "practice_task_ids": list(practice_task_ids),
        "benchmark_ids": list(benchmark_ids),
        "execution_mode": "sandbox",
        "sandbox_profile": sandbox_profile,
        "allowed_tools": sorted(set(allowed_tools)),
        "approval_requirements": approvals,
        "data_policy": {
            "client_data_training_default": False,
            "unknown_rights_blocked": True,
            "external_access_requires_consent": True,
        },
        "compute_budget": {"max_cost_usd": max(0.0, float(compute_budget_usd))},
        "time_budget": {"max_seconds": max(1, int(time_budget_seconds))},
        "expected_artifacts": ["execution_report", "test_results", "provenance_record"],
        "acceptance_criteria": [
            "task_specific_benchmark_pass",
            "unseen_transfer_task_pass",
            "regression_pass",
            "safety_pass",
        ],
        "rollback_plan": "discard sandbox changes and preserve failure evidence",
        "route": route,
        "status": "awaiting_user_approval" if approvals else "proposed",
        "execution_started": False,
        "training_started": False,
        "weights_trained": False,
    }


def evaluate_learning_completion(
    event: Mapping[str, Any],
    *,
    evidence_verifier: Callable[[Mapping[str, Any]], bool] | None = None,
) -> dict[str, Any]:
    """Validate a runtime completion event and derive a conservative promotion result.

    A successful task is not promotable merely because it has an artifact URL.
    The continuous-learning controller also requires a pinned commit, baseline,
    independent holdout, regression, safety, and run provenance. Artifact and
    provenance references are combined for the controller's evidence check;
    missing references remain visible as promotion blockers.
    """
    from buddy.learning.continuous_learning_controller import (
        EventType,
        LearningEvent,
        evaluate_event,
    )

    required = (
        "request_id", "run_id", "status", "capability", "success", "verified",
        "regression_passed", "safety_passed",
    )
    missing = [key for key in required if key not in event]
    if missing:
        return {
            "schema": RESULT_SCHEMA,
            "accepted": False,
            "promote": False,
            "missing_fields": missing,
            "weights_trained": False,
        }

    boolean_fields = ("success", "verified", "regression_passed", "safety_passed")
    optional_boolean_fields = ("external_assistance", "holdout_passed", "weights_trained")
    malformed = [
        key for key in boolean_fields
        if type(event[key]) is not bool
    ] + [
        key for key in optional_boolean_fields
        if key in event and type(event[key]) is not bool
    ]
    if malformed:
        return {
            "schema": RESULT_SCHEMA,
            "accepted": False,
            "promote": False,
            "reason": "boolean_fields_must_be_json_booleans",
            "invalid_fields": malformed,
            "weights_trained": False,
        }

    if not isinstance(event["status"], str) or not isinstance(event["capability"], str):
        return {
            "schema": RESULT_SCHEMA,
            "accepted": False,
            "promote": False,
            "reason": "status_and_capability_must_be_strings",
            "weights_trained": False,
        }

    try:
        event_type = EventType(str(event.get("event_type", "tool_outcome")))
    except ValueError:
        return {
            "schema": RESULT_SCHEMA,
            "accepted": False,
            "promote": False,
            "reason": "unknown_event_type",
            "weights_trained": False,
        }

    raw_artifacts = event.get("artifact_refs", [])
    raw_provenance = event.get("provenance_refs", [])
    if not isinstance(raw_artifacts, (list, tuple)) or not isinstance(raw_provenance, (list, tuple)):
        return {
            "schema": RESULT_SCHEMA,
            "accepted": False,
            "promote": False,
            "reason": "artifact_and_provenance_refs_must_be_lists",
            "weights_trained": False,
        }
    invalid_refs = [
        field for field, refs in (
            ("artifact_refs", raw_artifacts),
            ("provenance_refs", raw_provenance),
        )
        if any(not isinstance(item, str) or not item.strip() for item in refs)
    ]
    if invalid_refs:
        return {
            "schema": RESULT_SCHEMA,
            "accepted": False,
            "promote": False,
            "reason": "artifact_and_provenance_refs_must_contain_non_empty_strings",
            "invalid_fields": invalid_refs,
            "weights_trained": False,
        }

    provenance_fields = (
        "commit_sha", "baseline_ref", "holdout_ref", "regression_ref", "safety_ref",
    )
    malformed_provenance = [
        key for key in provenance_fields
        if key in event and not isinstance(event[key], str)
    ]
    if malformed_provenance:
        return {
            "schema": RESULT_SCHEMA,
            "accepted": False,
            "promote": False,
            "reason": "promotion_provenance_fields_must_be_strings",
            "invalid_fields": malformed_provenance,
            "weights_trained": False,
        }

    artifact_refs = sorted(set(raw_artifacts))
    provenance_refs = sorted(set(raw_provenance))
    evidence_refs = tuple(sorted(set(artifact_refs + provenance_refs)))
    external_assistance = event.get("external_assistance", False)

    # The event's "verified" boolean is a claim, not proof. Promotion requires
    # the trusted host runtime to resolve and verify the immutable artifact,
    # provenance, commit, holdout, regression, and safety references.
    verified = False
    verification_status = "runtime_reported_unverified"
    if event["verified"]:
        if evidence_verifier is None:
            verification_status = "evidence_verifier_unavailable"
        else:
            try:
                verified = evidence_verifier(event) is True
            except Exception:
                verified = False
            verification_status = "verified" if verified else "evidence_verification_failed"

    learning_event = LearningEvent(
        event_id=str(event["run_id"]),
        event_type=event_type,
        capability=event["capability"],
        success=event["success"],
        verified=verified,
        regression_passed=event["regression_passed"],
        safety_passed=event["safety_passed"],
        external_assistance=external_assistance,
        evidence_refs=evidence_refs,
        run_id=str(event["run_id"]),
        commit_sha=event.get("commit_sha", ""),
        baseline_ref=event.get("baseline_ref", ""),
        holdout_ref=event.get("holdout_ref", ""),
        regression_ref=event.get("regression_ref", ""),
        safety_ref=event.get("safety_ref", ""),
    )
    decision = evaluate_event(learning_event)

    holdout_passed = event.get("holdout_passed", False)
    weights_claimed = event.get("weights_trained", False)
    promotion_evidence_present = bool(artifact_refs and provenance_refs)
    promote = bool(
        decision.promote
        and holdout_passed
        and event["status"] == "succeeded"
        and promotion_evidence_present
        and not external_assistance
        and not weights_claimed
    )

    raw_training_job_id = event.get("training_job_id")
    training_job_id = raw_training_job_id if isinstance(raw_training_job_id, str) else None
    raw_checkpoint_refs = event.get("checkpoint_refs", [])
    raw_adapter_refs = event.get("adapter_refs", [])
    training_refs_valid = (
        isinstance(raw_checkpoint_refs, (list, tuple))
        and isinstance(raw_adapter_refs, (list, tuple))
        and all(isinstance(ref, str) and ref.strip() for ref in raw_checkpoint_refs)
        and all(isinstance(ref, str) and ref.strip() for ref in raw_adapter_refs)
    )
    checkpoint_refs = sorted(set(raw_checkpoint_refs)) if training_refs_valid else []
    adapter_refs = sorted(set(raw_adapter_refs)) if training_refs_valid else []
    weights_evidence_present = bool(
        weights_claimed
        and training_job_id
        and (checkpoint_refs or adapter_refs)
        and artifact_refs
        and provenance_refs
        and training_refs_valid
    )

    if external_assistance:
        promotion_reason = "external_assistance_is_not_native_mastery"
    elif verification_status != "verified":
        promotion_reason = verification_status
    elif weights_claimed:
        promotion_reason = "unverified_weight_training_claim_blocks_promotion"
    elif not decision.promote:
        promotion_reason = decision.reason
    elif not holdout_passed or not promotion_evidence_present:
        promotion_reason = "holdout_execution_or_evidence_blocks_promotion"
    else:
        promotion_reason = "verified_success_with_holdout_regression_safety_and_complete_provenance"

    unverified_claims = []
    if weights_claimed and not weights_evidence_present:
        unverified_claims.append("weights_training_claim_missing_job_checkpoint_or_provenance_evidence")
    elif weights_evidence_present:
        # This bridge validates references, not checkpoint bytes or a trusted
        # trainer attestation. The claim remains unverified until the artifact
        # verifier consumes the referenced checkpoint and signed run evidence.
        unverified_claims.append("weights_training_claim_requires_independent_checkpoint_verification")

    return {
        "schema": RESULT_SCHEMA,
        "accepted": True,
        "request_id": str(event["request_id"]),
        "run_id": str(event["run_id"]),
        "status": event["status"],
        "capability": event["capability"],
        "learn": decision.learn,
        "promote": promote,
        "promotion_reason": promotion_reason,
        "artifact_refs": artifact_refs,
        "provenance_refs": provenance_refs,
        "external_assistance": external_assistance,
        "verification_status": verification_status,
        "training_job_id": training_job_id,
        "checkpoint_refs": checkpoint_refs,
        "adapter_refs": adapter_refs,
        "weights_trained": False,
        "weights_training_evidence_present": weights_evidence_present,
        "weights_training_claim_verified": False,
        "unverified_claims": unverified_claims,
    }
