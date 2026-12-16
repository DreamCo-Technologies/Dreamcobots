from pathlib import Path

import pytest

from buddy.bootcamp.portfolio_repair_intake import build_learning_requests


def queue():
    return {
        "schema": "dreamco.buddy.portfolio_bootcamp_queue.v1",
        "tasks": [{
            "task_id": "portfolio-dreamco-demo-issue-12-quality",
            "repository": "DreamCo-Technologies/demo-repository",
            "source_url": "https://github.com/DreamCo-Technologies/demo-repository/issues/12",
            "source_title": "Add integration test coverage",
            "failure_family": "quality",
            "severity": "sev2",
            "priority": "P2",
            "training_eligible": False,
            "rights_status": "REVIEW_REQUIRED",
        }],
    }


def test_portfolio_findings_route_to_existing_bootcamp_bridge_without_execution():
    report = build_learning_requests(queue())
    assert report["request_count"] == 1
    packet = report["requests"][0]
    assert packet["schema"] == "dreamco.learning_execution_request.v1"
    assert packet["status"] == "awaiting_user_approval"
    assert packet["execution_mode"] == "sandbox"
    assert packet["portfolio_source"]["source_url"].endswith("/issues/12")
    assert packet["training_started"] is False
    assert packet["execution_started"] is False
    assert packet["allowed_tools"] == []
    assert packet["portfolio_source"]["repair_execution_status"] == "DIAGNOSIS_PLAN_ONLY"
    assert report["weights_trained"] is False


def test_portfolio_learning_queue_cannot_self_authorize_training():
    payload = queue()
    payload["tasks"][0]["training_eligible"] = True
    with pytest.raises(ValueError, match="cannot self-authorize training"):
        build_learning_requests(payload)


def test_portfolio_learning_request_requires_source_link_and_unique_task_id():
    payload = queue()
    payload["tasks"][0]["source_url"] = "file:///etc/passwd"
    with pytest.raises(ValueError, match="GitHub HTTPS URL"):
        build_learning_requests(payload)
    payload = queue()
    payload["tasks"].append(dict(payload["tasks"][0]))
    with pytest.raises(ValueError, match="unique"):
        build_learning_requests(payload)


def test_daily_workflow_sets_repo_root_and_gates_dependent_steps():
    workflow = Path(".github/workflows/buddy-trusted-daily-distillation.yml").read_text(encoding="utf-8")
    assert """    env:
      PYTHONPATH: ${{ github.workspace }}
    steps:""" in workflow
    assert "&& steps.metadata_scan.outcome == 'success'" in workflow
    assert "&& steps.source_scan.outcome == 'success'" in workflow
    assert "&& steps.package_builder_full.outcome == 'success'" in workflow
