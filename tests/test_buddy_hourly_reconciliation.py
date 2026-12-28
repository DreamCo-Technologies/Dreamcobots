from tools.buddy_hourly_reconciliation import overlap_pairs, similarity, tokens


def test_similarity_ignores_generic_project_words():
    assert similarity("Buddy fix duplicate dataset routes", "DreamCo fix duplicate dataset routes") > 0.5


def test_overlapping_prs_share_file_evidence():
    prs = [
        {"number": 1, "title": "Build dataset routes", "changed_files_list": ["tools/routes.py", "tests/test_routes.py"]},
        {"number": 2, "title": "Improve dataset route builder", "changed_files_list": ["tools/routes.py", "tests/test_routes.py", "docs/routes.md"]},
    ]
    assert overlap_pairs(prs, []) == [{
        "kind": "pull_request_overlap", "left": 1, "right": 2,
        "shared_file_count": 2, "shared_files": ["tests/test_routes.py", "tools/routes.py"],
        "title_similarity": round(similarity("Build dataset routes", "Improve dataset route builder"), 3),
        "confidence": "high" if len({"tools/routes.py", "tests/test_routes.py"} & {"tools/routes.py", "tests/test_routes.py", "docs/routes.md"}) >= 3 else "review",
    }]


def test_issue_pr_overlap_is_only_a_review_candidate():
    prs = [{"number": 7, "title": "Fix broken model registry", "changed_files_list": []}]
    issues = [{"number": 9, "title": "Fix broken model registry validation"}]
    candidates = overlap_pairs(prs, issues)
    assert candidates and candidates[0]["kind"] == "pull_request_issue_overlap"
    assert candidates[0]["confidence"] == "review"


def test_empty_titles_do_not_match():
    assert similarity("", "") == 0.0
    assert tokens("the and for") == set()


from unittest.mock import patch

from tools.buddy_hourly_reconciliation import gh_pages


def test_gh_pages_reads_until_a_short_page_and_marks_complete():
    def fake_gh_json(endpoint):
        if endpoint.endswith("page=1"):
            return [{"id": index} for index in range(100)]
        return [{"id": 100}]

    with patch("tools.buddy_hourly_reconciliation.gh_json", side_effect=fake_gh_json):
        items, coverage = gh_pages("repos/example/pulls", max_pages=3)

    assert len(items) == 101
    assert coverage["pages_read"] == 2
    assert coverage["items_returned"] == 101
    assert coverage["complete"] is True


def test_gh_pages_reports_incomplete_when_page_cap_is_reached():
    def fake_gh_json(endpoint):
        return [{"id": index} for index in range(100)]

    with patch("tools.buddy_hourly_reconciliation.gh_json", side_effect=fake_gh_json):
        items, coverage = gh_pages("repos/example/issues", max_pages=1)

    assert len(items) == 100
    assert coverage["pages_read"] == 1
    assert coverage["complete"] is False


def test_gh_pages_supports_nested_workflow_run_payloads():
    def fake_gh_json(endpoint):
        if "page=1" in endpoint:
            return {"total_count": 1, "workflow_runs": [{"id": 42}]}
        return {"total_count": 1, "workflow_runs": []}

    with patch("tools.buddy_hourly_reconciliation.gh_json", side_effect=fake_gh_json):
        items, coverage = gh_pages("repos/example/actions/runs", items_key="workflow_runs", max_pages=3)

    assert items == [{"id": 42}]
    assert coverage["complete"] is True


from tools.buddy_hourly_reconciliation import (
    FAILURE_FAMILIES,
    classify_issue,
    extract_issue_references,
    issue_duplicate_candidates,
    workflow_run_endpoint,
)


def test_issue_family_and_priority_come_from_explicit_labels():
    result = classify_issue({
        "title": "Actions run failed",
        "labels": [{"name": "ci-failure"}, {"name": "sev1"}, {"name": "buddy-incident"}],
    })
    assert result["failure_family"] == "workflow"
    assert result["failure_families"] == ["workflow"]
    assert result["severity"] == "sev1"
    assert result["priority"] == "P1"
    assert result["classification_source"] == "explicit_label"
    assert result["root_cause_status"] == "NOT_ESTABLISHED"
    assert result["automatic_mutation_allowed"] is False


def test_issue_title_heuristic_classifies_without_claiming_root_cause():
    result = classify_issue({
        "title": "Postgres schema migration fails on main",
        "labels": [],
    })
    assert result["failure_family"] == "data"
    assert result["classification_source"] == "title_heuristic"
    assert result["root_cause_status"] == "NOT_ESTABLISHED"


def test_issue_without_evidence_remains_unclassified():
    result = classify_issue({"title": "General request", "labels": []})
    assert result["failure_family"] == "UNCLASSIFIED"
    assert result["priority"] == "UNCLASSIFIED"
    assert result["automatic_mutation_allowed"] is False


def test_issue_classifier_preserves_multiple_explicit_failure_families():
    result = classify_issue({
        "title": "Production readiness and workflow blocker",
        "labels": [{"name": "ci-failure"}, {"name": "production-readiness"}, {"name": "architecture"}],
    })
    assert result["failure_family"] == "workflow"
    assert result["failure_families"] == ["workflow", "evidence", "architecture"]


def test_pull_request_references_create_traceable_issue_links():
    referenced, closing = extract_issue_references("Related: #42. Closes #43 and fixes #44.")
    assert referenced == [42, 43, 44]
    assert closing == [43, 44]


def test_duplicate_issue_titles_are_candidates_not_auto_closed():
    candidates = issue_duplicate_candidates([
        {"number": 10, "title": "Repeated Actions failure"},
        {"number": 11, "title": "Repeated Actions failure"},
    ])
    assert candidates == [{
        "left_issue": 10, "right_issue": 11, "title_similarity": 1.0,
        "disposition": "HUMAN_REVIEW_ONLY", "auto_close_allowed": False,
    }]


def test_issue_failure_families_match_the_canonical_taxonomy_contract():
    assert FAILURE_FAMILIES == {
        "build", "runtime", "integration", "data", "workflow", "security",
        "quality", "architecture", "product", "branch_management", "bot_agent",
        "evidence", "traceability", "external_blocker",
    }


def test_hourly_workflow_history_uses_a_bounded_30_day_window():
    from datetime import datetime, timezone

    endpoint, created_range = workflow_run_endpoint(
        "DreamCo-Technologies/Dreamcobots",
        datetime(2026, 12, 14, tzinfo=timezone.utc),
    )
    assert created_range == "2026-11-14..2026-12-14"
    assert endpoint.endswith("?created=2026-11-14..2026-12-14")
