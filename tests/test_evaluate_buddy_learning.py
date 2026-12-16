import json
from pathlib import Path

from tools.evaluate_buddy_learning import evaluate


def registry_file(path: Path):
    path.write_text(
        json.dumps(
            {
                "masterbot_models": [
                    {"model_id": f"master-{i:02d}"} for i in range(65)
                ],
                "domain_models": [{"model_id": f"domain-{i:02d}"} for i in range(55)],
            }
        ),
        encoding="utf-8",
    )


def test_no_assessments_are_not_measured_not_zero_or_pass(tmp_path):
    registry = tmp_path / "registry.json"
    registry_file(registry)
    report = evaluate(registry, tmp_path / "missing.jsonl")
    assert report["status"] == "NOT_MEASURED"
    assert report["measured_model_count"] == 0
    assert report["mastered_model_count"] == 0
    assert report["average_verified_score"] is None
    assert report["not_measured_model_count"] == 120


def test_only_independently_attested_holdout_receipts_count(tmp_path):
    registry = tmp_path / "registry.json"
    evidence = tmp_path / "assessments.jsonl"
    registry_file(registry)
    record = {
        "audience": "ai_model",
        "learner_id": "master-00",
        "capability_id": "reasoning",
        "accuracy": 0.95,
        "retention": 0.92,
        "transfer": 0.88,
        "hints_used": 0,
        "attempts": 20,
        "holdout_evaluated": True,
        "holdout_dataset_sha256": "a" * 64,
        "checkpoint_sha256": "b" * 64,
        "evaluator_version": "v1",
    }
    evidence.write_text(json.dumps(record) + "\n", encoding="utf-8")
    report = evaluate(registry, evidence)
    assert report["measured_model_count"] == 1
    assert report["models"][0]["status"] == "MASTERED"
    assert report["not_measured_model_count"] == 119


def test_holdout_without_dataset_identity_is_blocked(tmp_path):
    registry = tmp_path / "registry.json"
    evidence = tmp_path / "assessments.jsonl"
    registry_file(registry)
    record = {
        "audience": "ai_model",
        "learner_id": "master-00",
        "capability_id": "reasoning",
        "accuracy": 0.99,
        "retention": 0.99,
        "transfer": 0.99,
        "attempts": 12,
        "holdout_evaluated": True,
        "checkpoint_sha256": "b" * 64,
        "evaluator_version": "v1",
    }
    evidence.write_text(json.dumps(record) + "\n", encoding="utf-8")
    report = evaluate(registry, evidence)
    assert report["blocked_model_count"] == 1
    assert report["measured_model_count"] == 0


def test_human_learning_evidence_is_scored_and_adapted(tmp_path):
    registry = tmp_path / "registry.json"
    evidence = tmp_path / "assessments.jsonl"
    registry_file(registry)
    record = {
        "audience": "human",
        "learner_id": "learner-123",
        "capability_id": "python.functions",
        "accuracy": 0.92,
        "retention": 0.90,
        "transfer": 0.86,
        "hints_used": 0,
        "attempts": 4,
    }
    evidence.write_text(json.dumps(record) + "\\n", encoding="utf-8")
    report = evaluate(registry, evidence)
    assert report["human_assessment_count"] == 1
    assert report["human_results"][0]["mastery_verified"] is True
