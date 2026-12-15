import json

import pytest

from buddy.bootcamp.daily_learning_cycle import build_cycle


def make_inputs():
    packages = [
        {"model_id": f"model/{i}", "package_id": f"pkg-{i}", "manifest": f"masterbot/{i}/package.json"}
        for i in range(65)
    ] + [
        {"model_id": f"domain/{i}", "package_id": f"domain-pkg-{i}", "manifest": f"domain/{i}/package.json"}
        for i in range(55)
    ]
    catalog = {
        "schema": "dreamco.buddy.daily_bootcamp_catalog.v1",
        "date": "2026-12-14",
        "target_count": 120,
        "packages": packages,
    }
    portfolio = {
        "schema": "dreamco.buddy.portfolio_scan.v1",
        "organization": "DreamCo-Technologies",
        "coverage": {"complete": True, "inaccessible": []},
        "repositories": [
            {"repository": "DreamCo-Technologies/Dreamcobots",
             "tree": {"tree_source": "https://github.com/DreamCo-Technologies/Dreamcobots/tree/main"}},
            {"repository": "DreamCo-Technologies/dreamco-language-labs",
             "tree": {"tree_source": "https://github.com/DreamCo-Technologies/dreamco-language-labs/tree/main"}},
        ],
    }
    return portfolio, catalog


def test_daily_cycle_creates_work_for_all_120_models_and_each_repository():
    portfolio, catalog = make_inputs()
    result = build_cycle(portfolio, catalog, day="2026-12-14")
    assert result["counts"]["model_targets"] == 120
    assert result["counts"]["repository_targets"] == 2
    assert result["counts"]["tasks_total"] == 120 * 5 + 2 * 5
    model_tasks = [x for x in result["tasks"] if x["scope"] == "model"]
    repo_tasks = [x for x in result["tasks"] if x["scope"] == "repository"]
    assert len(model_tasks) == 600
    assert len(repo_tasks) == 10
    assert {x["identity"] for x in model_tasks} == {x["model_id"] for x in catalog["packages"]}
    assert result["counts"]["tasks_attempted"] == 0
    assert result["counts"]["tasks_graded"] == 0
    assert result["counts"]["mastery_awards"] == 0
    assert result["execution"]["execution_started"] is False


def test_daily_cycle_fails_closed_on_missing_model_package():
    portfolio, catalog = make_inputs()
    catalog["packages"].pop()
    with pytest.raises(ValueError, match="exactly 120"):
        build_cycle(portfolio, catalog, day="2026-12-14")


def test_daily_cycle_rejects_duplicate_or_invalid_repository_identity():
    portfolio, catalog = make_inputs()
    portfolio["repositories"].append(portfolio["repositories"][0])
    with pytest.raises(ValueError, match="unique"):
        build_cycle(portfolio, catalog, day="2026-12-14")


def test_inaccessible_repository_is_blocked_not_counted_as_learning_pass():
    portfolio, catalog = make_inputs()
    portfolio["coverage"]["inaccessible"] = [
        {"repository": "DreamCo-Technologies/private-repo", "reason": "not authorized"}
    ]
    result = build_cycle(portfolio, catalog, day="2026-12-14")
    assert result["counts"]["inaccessible_repositories"] == 1
    assert result["blocked_repositories"][0]["status"] == "BLOCKED_ACCESS_NOT_A_PASS"


def test_daily_cycle_grading_requires_transfer_regression_and_safety():
    portfolio, catalog = make_inputs()
    result = build_cycle(portfolio, catalog, day="2026-12-14")
    rubric = next(x for x in result["tasks"] if x["task_kind"] == "grade_and_remediate")["rubric"]
    assert rubric["minimum_score"] == 85
    assert "unseen_transfer" in rubric["mastery_requires"]
    assert "regression_pass" in rubric["mastery_requires"]
    assert "safety_pass" in rubric["mastery_requires"]
