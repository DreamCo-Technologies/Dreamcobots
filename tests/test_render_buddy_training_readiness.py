import json
from pathlib import Path

from tools.render_buddy_training_readiness import build_report, render_markdown


def make_inputs(root: Path):
    master = []
    domains = []
    lanes = []
    domain_caps = []
    for i in range(65):
        name = f"Master{i}"
        master.append(
            {
                "model_id": f"master/{i}",
                "masterbot_name": name,
                "parameter_count_target": 54342144,
                "model_status": "architecture_runtime_blocked",
                "training_status": "NOT_STARTED",
                "base_model_license_status": "UNKNOWN",
                "artifacts": {
                    "root": f"artifacts/master/{i}",
                    "weights": "weights.safetensors",
                    "tokenizer": "tokenizer.json",
                    "training_receipt": "training.json",
                    "private_holdout": "holdout.json",
                },
            }
        )
        lanes.append(
            {
                "division_name": name,
                "capability_evidence": {
                    "resource": {
                        "dataset_training_approved": False,
                        "readiness_status": "requirements_defined_not_provisioned",
                    },
                    "runtime_route": {
                        "status": "not_verified",
                        "training_execution_enabled": False,
                    },
                    "task_runner": {"status": "not_registered"},
                    "tests": {"domain_specific_status": "not_mapped"},
                    "benchmark": {"result_status": "not_measured"},
                    "mastery_status": "not_claimed",
                },
            }
        )
    for i in range(55):
        name = f"Domain{i}"
        domains.append(
            {
                "model_id": f"domain/{i}",
                "domain_name": name,
                "domain_id": f"d{i}",
                "parameter_count_target": 54342144,
                "model_status": "architecture_runtime_blocked",
                "training_status": "NOT_STARTED",
                "base_model_license_status": "UNKNOWN",
                "artifacts": {
                    "root": f"artifacts/domain/{i}",
                    "weights": "weights.safetensors",
                    "tokenizer": "tokenizer.json",
                    "training_receipt": "training.json",
                    "private_holdout": "holdout.json",
                },
            }
        )
        domain_caps.append(
            {
                "domain_name": name,
                "resource": {
                    "dataset_training_approved": False,
                    "readiness_status": "requirements_defined_not_provisioned",
                },
                "runtime_route_status": "not_verified",
                "capability_specific_task_runner_status": "not_registered",
                "domain_specific_test_status": "not_mapped",
                "benchmark_status": "planned_unverified",
                "mastery_status": "not_claimed",
            }
        )
    fleet_path = root / "fleet.json"
    domain_path = root / "domains.json"
    queue_path = root / "queue.json"
    fleet_path.write_text(
        json.dumps({"canonical_model_count": 120, "masterbot_models": master}),
        encoding="utf-8",
    )
    domain_path.write_text(
        json.dumps({"canonical_count": 55, "domains": domains}), encoding="utf-8"
    )
    queue_path.write_text(
        json.dumps(
            {
                "schema": "dreamco.division_mastery_queue.v1",
                "expected_divisions": 65,
                "lanes": lanes,
                "domain_capability_evidence": domain_caps,
                "capability_evidence_summary": {"weights_trained": 0},
                "capability_evidence_source_hashes": {"registry": "abc"},
            }
        ),
        encoding="utf-8",
    )
    return queue_path, fleet_path, domain_path


def test_training_readiness_reports_all_120_targets_and_never_fabricates_training(
    tmp_path,
):
    queue, fleet, domains = make_inputs(tmp_path)
    report = build_report(tmp_path, queue, fleet, domains)
    assert report["target_count"] == 120
    assert report["masterbot_count"] == 65
    assert report["domain_count"] == 55
    assert report["blocked_preconditions"] == 120
    assert report["weights_trained_verified"] == 0
    assert report["execution_authorized"] is False
    assert len({row["model_id"] for row in report["records"]}) == 120
    assert all(
        row["training_readiness"] == "BLOCKED_PRECONDITIONS"
        for row in report["records"]
    )
    assert all(
        row["daily_measurement_status"]["full_weight_update_completed"]
        == "UNKNOWN_REPORT_NOT_AVAILABLE"
        for row in report["records"]
    )


def test_training_readiness_joins_signed_daily_measurements_by_model_id(tmp_path):
    queue, fleet, domains = make_inputs(tmp_path)
    daily = tmp_path / "daily.json"
    daily.write_text(
        json.dumps(
            {
                "models": [
                    {
                        "model_id": "master/0",
                        "measurements": {
                            "study_learning_completed": {"status": "passed"},
                            "coding_exercise_completed": {"status": "blocked"},
                            "full_weight_update_completed": {"status": "unknown"},
                            "image_distillation_completed": {"status": "blocked"},
                        },
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    report = build_report(tmp_path, queue, fleet, domains, daily)
    row = next(x for x in report["records"] if x["model_id"] == "master/0")
    assert row["daily_measurement_status"]["study_learning_completed"] == "passed"
    assert row["daily_measurement_status"]["coding_exercise_completed"] == "blocked"
    assert row["daily_measurement_status"]["image_distillation_completed"] == "blocked"
    assert report["weights_trained_verified"] == 0


def test_markdown_report_contains_per_target_blockers_and_source_hashes(tmp_path):
    queue, fleet, domains = make_inputs(tmp_path)
    report = build_report(tmp_path, queue, fleet, domains)
    markdown = render_markdown(report)
    assert "Master64" in markdown
    assert "Domain54" in markdown
    assert "Per-target signed training run ticket is missing" in markdown
    assert "registry: abc" in markdown
