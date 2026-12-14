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
