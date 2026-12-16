import json
from pathlib import Path

from buddy.bootcamp.live_learning_bridge import (
    evaluate_learning_completion,
    prepare_learning_execution,
)
from buddy.bootcamp.task_learning_router import LearningResource, TaskRequest


def test_prepare_packet_is_not_execution_or_training():
    task = TaskRequest("Build a tested Python API", ("python", "api"), preferred_mode="practice")
    resources = [LearningResource(
        id="python-lab",
        name="Python API practice",
        url="https://example.org/python-api",
        skills=("python", "api"),
        supports_execution=True,
    )]
    packet = prepare_learning_execution(
        task,
        resources,
        request_id="req-1",
        task_id="task-1",
        sandbox_profile="python-isolated",
        allowed_tools=("python_tests",),
        source_rights_refs=("source-1",),
    )
    assert packet["schema"] == "dreamco.learning_execution_request.v1"
    assert packet["status"] == "proposed"
    assert packet["execution_started"] is False
    assert packet["weights_trained"] is False
    assert packet["required_capabilities"] == ["python", "api"]


def test_no_eligible_resource_blocks_packet():
    packet = prepare_learning_execution(
        TaskRequest("Build a Rust app", ("rust",)),
        [],
        request_id="req-2",
        task_id="task-2",
        sandbox_profile="restricted",
    )
    assert packet["status"] == "blocked"
    assert packet["execution_started"] is False


def _valid_completion_event():
    return {
        "request_id": "req-3",
        "run_id": "run-3",
        "status": "succeeded",
        "capability": "python",
        "success": True,
        "verified": True,
        "regression_passed": True,
        "safety_passed": True,
        "holdout_passed": True,
        "commit_sha": "a" * 40,
        "baseline_ref": "artifact://run-3/baseline.json",
        "holdout_ref": "artifact://run-3/holdout.json",
        "regression_ref": "artifact://run-3/regression.json",
        "safety_ref": "artifact://run-3/safety.json",
        "artifact_refs": ["artifact://run-3/report.json"],
        "provenance_refs": ["sha256:source-evidence"],
    }


def test_completion_requires_holdout_in_addition_to_controller_gates():
    base = _valid_completion_event()
    base["holdout_passed"] = False
    without_holdout = evaluate_learning_completion(base, evidence_verifier=lambda event: True)
    assert without_holdout["accepted"] is True
    assert without_holdout["promote"] is False
    assert without_holdout["promotion_reason"] == "holdout_execution_or_evidence_blocks_promotion"

    without_evidence = evaluate_learning_completion({
        **_valid_completion_event(),
        "artifact_refs": [],
        "provenance_refs": [],
    }, evidence_verifier=lambda event: True)
    assert without_evidence["promote"] is False

    with_evidence = evaluate_learning_completion(_valid_completion_event(), evidence_verifier=lambda event: True)
    assert with_evidence["promote"] is True
    assert with_evidence["weights_trained"] is False


def test_completion_cannot_promote_without_a_trusted_host_evidence_verifier():
    result = evaluate_learning_completion(_valid_completion_event())
    assert result["accepted"] is True
    assert result["promote"] is False
    assert result["verification_status"] == "evidence_verifier_unavailable"
    assert result["promotion_reason"] == "evidence_verifier_unavailable"


def test_completion_fails_closed_when_host_evidence_verification_fails():
    result = evaluate_learning_completion(
        _valid_completion_event(),
        evidence_verifier=lambda event: False,
    )
    assert result["accepted"] is True
    assert result["promote"] is False
    assert result["verification_status"] == "evidence_verification_failed"


def test_completion_requires_all_controller_provenance_fields():
    event = _valid_completion_event()
    del event["baseline_ref"]
    result = evaluate_learning_completion(event, evidence_verifier=lambda event: True)
    assert result["accepted"] is True
    assert result["promote"] is False
    assert "baseline_ref" in result["promotion_reason"]


def test_completion_rejects_malformed_artifact_references():
    event = _valid_completion_event()
    event["artifact_refs"] = ["artifact://run-3/report.json", ""]
    result = evaluate_learning_completion(event)
    assert result["accepted"] is False
    assert result["promote"] is False
    assert result["invalid_fields"] == ["artifact_refs"]


def test_weight_training_claim_without_artifact_is_unverified():
    base = {
        "request_id": "req-7",
        "run_id": "run-7",
        "status": "succeeded",
        "capability": "python",
        "success": True,
        "verified": True,
        "regression_passed": True,
        "safety_passed": True,
        "holdout_passed": True,
        "weights_trained": True,
        "provenance_refs": ["sha256:source-evidence"],
    }
    result = evaluate_learning_completion(base)
    assert result["accepted"] is True
    assert result["promote"] is False
    assert result["weights_trained"] is False
    assert result["weights_training_claim_verified"] is False
    assert "weights_training_claim_missing_job_checkpoint_or_provenance_evidence" in result["unverified_claims"]


def test_weight_training_claim_with_checkpoint_reference_still_needs_independent_verification():
    event = _valid_completion_event()
    event.update({
        "weights_trained": True,
        "training_job_id": "training-run-3",
        "checkpoint_refs": ["artifact://run-3/adapter.safetensors"],
    })
    result = evaluate_learning_completion(event, evidence_verifier=lambda event: True)
    assert result["accepted"] is True
    assert result["promote"] is False
    assert result["weights_trained"] is False
    assert result["weights_training_evidence_present"] is True
    assert result["weights_training_claim_verified"] is False
    assert "weights_training_claim_requires_independent_checkpoint_verification" in result["unverified_claims"]


def test_missing_completion_evidence_is_rejected():
    result = evaluate_learning_completion({"request_id": "req-4"})
    assert result["accepted"] is False
    assert result["promote"] is False


def test_completion_rejects_string_false_permission_evidence():
    base = _valid_completion_event()
    base["success"] = "false"
    result = evaluate_learning_completion(base)
    assert result["accepted"] is False
    assert result["promote"] is False
    assert result["reason"] == "boolean_fields_must_be_json_booleans"
    assert result["invalid_fields"] == ["success"]


def test_completion_rejects_malformed_optional_boolean_evidence():
    base = _valid_completion_event()
    base["holdout_passed"] = "false"
    result = evaluate_learning_completion(base)
    assert result["accepted"] is False
    assert result["promote"] is False
    assert result["invalid_fields"] == ["holdout_passed"]


def test_external_assistance_can_be_recorded_but_never_promotes_native_mastery():
    base = _valid_completion_event()
    base["external_assistance"] = True
    result = evaluate_learning_completion(base, evidence_verifier=lambda event: True)
    assert result["accepted"] is True
    assert result["external_assistance"] is True
    assert result["promote"] is False
    assert result["promotion_reason"] == "external_assistance_is_not_native_mastery"


def test_learning_execution_contract_requires_promotion_provenance():
    root = Path(__file__).resolve().parents[2]
    contract = json.loads(
        (root / "buddy" / "bootcamp" / "learning_execution_contract.json").read_text(encoding="utf-8")
    )
    required = set(contract["required_result_fields"])
    assert {
        "commit_sha",
        "baseline_ref",
        "holdout_ref",
        "regression_ref",
        "safety_ref",
    } <= required
    assert contract["evidence_rules"]["completion_bridge_does_not_verify_checkpoint_bytes"] is True
    assert contract["evidence_rules"]["weight_training_claim_requires_independent_checkpoint_verification"] is True
