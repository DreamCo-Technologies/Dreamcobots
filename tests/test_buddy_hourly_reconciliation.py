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
        "title_similarity": similarity("Build dataset routes", "Improve dataset route builder"),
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
        if "page=1" in endpoint:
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
