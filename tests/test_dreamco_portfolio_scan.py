from datetime import UTC, datetime
from unittest.mock import patch

from tools.dreamco_portfolio_scan import (
    _central_evidence_summary,
    build_portfolio,
    render_markdown,
    scan_repository,
)


def meta(name="DreamCo-Technologies/demo", branch="main"):
    return {
        "full_name": name,
        "default_branch": branch,
        "visibility": "public",
        "html_url": f"https://github.com/{name}",
        "language": "Python",
        "archived": False,
    }


def tree_payload():
    paths = [
        "README.md",
        "LICENSE",
        "SECURITY.md",
        "pyproject.toml",
        ".github/workflows/ci.yml",
        "src/app.py",
        "tests/test_app.py",
        "docs/guide.md",
        "evidence/sandbox/README.md",
    ]
    return {"truncated": False, "tree": [{"path": p, "type": "blob"} for p in paths]}


def test_repository_scan_classifies_issues_prs_runs_and_keeps_truth_boundaries():
    def pages(endpoint, max_pages=20, items_key=None):
        if "/pulls?" in endpoint:
            return (
                [
                    {
                        "number": 7,
                        "title": "Fix build",
                        "html_url": "https://github.com/DreamCo/demo/pull/7",
                        "draft": True,
                        "head": {
                            "ref": "fix",
                            "sha": "a" * 40,
                            "repo": {"full_name": "DreamCo/demo"},
                        },
                        "base": {"ref": "main", "sha": "b" * 40},
                        "mergeable": False,
                        "mergeable_state": "behind",
                        "changed_files": 3,
                    }
                ],
                {"complete": True, "items_returned": 1},
            )
        if "/issues?" in endpoint:
            return (
                [
                    {
                        "number": 8,
                        "title": "CI failure in test suite",
                        "html_url": "https://github.com/DreamCo/demo/issues/8",
                        "updated_at": "2026-12-14T00:00:00Z",
                        "labels": [{"name": "ci-failure"}],
                    }
                ],
                {"complete": True, "items_returned": 1},
            )
        return (
            [
                {
                    "id": 9,
                    "name": "CI",
                    "path": ".github/workflows/ci.yml",
                    "head_branch": "main",
                    "head_sha": "c" * 40,
                    "status": "completed",
                    "conclusion": "failure",
                    "created_at": datetime.now(UTC).isoformat(),
                    "html_url": "https://github.com/DreamCo/demo/actions/runs/9",
                }
            ],
            {"complete": True, "items_returned": 1},
        )

    with (
        patch("tools.dreamco_portfolio_scan.api_pages", side_effect=pages),
        patch("tools.dreamco_portfolio_scan.gh_json", return_value=tree_payload()),
    ):
        result = scan_repository(meta())
    assert result["coverage_status"] == "COMPLETE"
    assert result["open_issue_count"] == 1
    assert result["issues"][0]["failure_family"] == "workflow"
    assert result["pull_requests"][0]["head_sha"] == "a" * 40
    assert result["failed_workflow_run_count"] == 1
    assert (
        result["status_board"]["failing_observation"] == "FAILED_WORKFLOW_RUNS_OBSERVED"
    )
    assert (
        result["status_board"]["needs_testing"]
        == "CURRENT_EXACT_SHA_TEST_RECEIPTS_NOT_FETCHED"
    )
    assert result["status_board"]["sandboxed"] == "NOT_VERIFIED_BY_INVENTORY"
    assert result["sandbox_status"] == "NOT_VERIFIED_BY_INVENTORY"
    assert result["production_status"] == "NOT_VERIFIED_BY_INVENTORY"


def test_truncated_tree_marks_repository_inventory_incomplete():
    payload = tree_payload()
    payload["truncated"] = True
    with (
        patch(
            "tools.dreamco_portfolio_scan.api_pages",
            return_value=([], {"complete": True, "items_returned": 0}),
        ),
        patch("tools.dreamco_portfolio_scan.gh_json", return_value=payload),
    ):
        result = scan_repository(meta())
    assert result["coverage_status"] == "INCOMPLETE"
    assert result["tree"]["tree_complete"] is False


def test_portfolio_retains_inaccessible_repositories_and_never_calls_them_complete():
    with (
        patch(
            "tools.dreamco_portfolio_scan.api_pages",
            return_value=([meta()], {"complete": True, "items_returned": 1}),
        ),
        patch(
            "tools.dreamco_portfolio_scan.scan_repository",
            side_effect=PermissionError("private repo scope denied"),
        ),
    ):
        report = build_portfolio("DreamCo-Technologies")
    assert report["coverage"]["repositories_discovered"] == 1
    assert report["coverage"]["repositories_scanned"] == 0
    assert report["coverage"]["complete"] is False
    assert (
        report["coverage"]["inaccessible"][0]["status"]
        == "BLOCKED_INCOMPLETE_INVENTORY"
    )
    assert report["summary"]["workflow_failure_rate"] is None
    assert report["summary"]["workflow_rate_denominator"] == 0
    assert (
        "completed workflow runs with a non-null conclusion"
        in report["measurement_contract"]["workflow_rate_denominator"]
    )


def test_bootcamp_queue_links_source_and_requires_rights_review():
    def pages(endpoint, max_pages=20, items_key=None):
        if endpoint.startswith("orgs/"):
            return ([meta()], {"complete": True, "items_returned": 1})
        if "/issues?" in endpoint:
            return (
                [
                    {
                        "number": 12,
                        "title": "Missing integration tests",
                        "html_url": "https://github.com/DreamCo/demo/issues/12",
                        "labels": [{"name": "integration-test"}],
                    }
                ],
                {"complete": True, "items_returned": 1},
            )
        return ([], {"complete": True, "items_returned": 0})

    with (
        patch("tools.dreamco_portfolio_scan.api_pages", side_effect=pages),
        patch("tools.dreamco_portfolio_scan.gh_json", return_value=tree_payload()),
    ):
        report = build_portfolio("DreamCo-Technologies")
    task = report["bootcamp_learning_queue"][0]
    assert task["source_url"] == "https://github.com/DreamCo/demo/issues/12"
    assert task["training_eligible"] is False
    assert task["rights_status"] == "REVIEW_REQUIRED"
    rendered = render_markdown(report)
    assert "Recently merged changes for Buddy to study" in rendered
    assert "merge is a lesson candidate" in rendered
    assert "independent_verification" in task["required_cycle"]


def test_markdown_report_exposes_sources_and_unverified_sandbox_status():
    with (
        patch(
            "tools.dreamco_portfolio_scan.api_pages",
            return_value=([], {"complete": True, "items_returned": 0}),
        ),
        patch("tools.dreamco_portfolio_scan.gh_json", return_value=tree_payload()),
    ):
        report = build_portfolio("DreamCo-Technologies")
    rendered = render_markdown(report)
    assert "NOT VERIFIED" in rendered
    assert "Repository status" in rendered
    assert "Portfolio summary" in rendered
    assert "Needs testing" in rendered
    assert "Live" in rendered
    assert "Workflow failure rate" in rendered
    assert "All 120 canonical model targets" in rendered


def _contents(payload):
    import base64
    import json

    return {
        "encoding": "base64",
        "content": base64.b64encode(json.dumps(payload).encode()).decode(),
    }


def test_canonical_model_and_sandbox_evidence_are_counted_from_source_manifests():
    masterbots = [
        {
            "model_id": f"masterbot-{i:03d}",
            "masterbot_name": f"MasterBot {i}",
            "model_status": "SPECIFIED_NOT_TRAINED",
            "parameter_count_target": 45038208,
            "training_scope": "all_model_parameters_full_weight",
            "shared_trainable_weights": False,
            "adapter_only_qualifies": False,
            "artifacts": {
                "root": f"artifacts/models/masterbot-{i:03d}",
                "weights": "weights/model.safetensors",
                "tokenizer": "tokenizer/tokenizer.json",
                "training_receipt": "training/training_receipt.json",
                "private_holdout": "evaluation/private_holdout.json",
            },
        }
        for i in range(1, 66)
    ]
    domains = [
        {
            "model_id": f"domain-{i:03d}",
            "domain_name": f"Domain {i}",
            "model_status": "SPECIFIED_NOT_TRAINED",
            "parameter_count_target": 45038208,
            "training_scope": "all_model_parameters_full_weight",
            "shared_trainable_weights": False,
            "adapter_only_qualifies": False,
            "artifacts": {
                "root": f"artifacts/models/domain-{i:03d}",
                "weights": "weights/model.safetensors",
                "tokenizer": "tokenizer/tokenizer.json",
                "training_receipt": "training/training_receipt.json",
                "private_holdout": "evaluation/private_holdout.json",
            },
        }
        for i in range(1, 56)
    ]
    files = {
        "config/model-fleet-120-registry.json": {
            "canonical_model_count": 120,
            "status": "OWNER_APPROVED_TARGET_NOT_TRAINED",
            "architecture_runtime_status": "MIGRATION_REQUIRED_TRAINING_BLOCKED",
            "masterbot_models": masterbots,
        },
        "config/domain-55-training-registry.json": {"domains": domains},
        "config/generated/production-evidence-ledger.json": {
            "summary": {
                "production_ready_divisions": 0,
                "trained_weight_artifacts": 0,
                "soak_24h_verified": False,
            },
            "global_gates": [
                {
                    "id": "sandbox_24h",
                    "passed": False,
                    "evidence": "config/generated/sandbox-24h-history.json",
                }
            ],
        },
        "config/runtime-connection-evidence.json": {
            "evidence": [],
            "truth_rule": "Only signed probe receipts may mark a connection verified.",
        },
    }

    def fake_gh_json(endpoint):
        path = endpoint.split("/contents/", 1)[1]
        return _contents(files[path])

    with patch("tools.dreamco_portfolio_scan.gh_json", side_effect=fake_gh_json):
        evidence = _central_evidence_summary("DreamCo-Technologies/Dreamcobots", [])
    fleet = evidence["model_fleet"]
    assert fleet["masterbot_registry_count"] == 65
    assert fleet["domain_registry_count"] == 55
    assert fleet["unique_model_ids"] == 120
    assert fleet["registry_population_valid"] is True
    assert fleet["target_count_with_weights_present"] == 0
    assert fleet["target_count_with_training_receipt_present"] == 0
    assert evidence["runtime_connections"]["sandbox_verified_count"] == 0
    assert evidence["sandbox_soak"]["status"] == "NOT_VERIFIED"
    assert evidence["production_readiness"]["production_ready_divisions"] == 0


def test_model_registry_population_mismatch_is_not_accepted():
    def fake_gh_json(endpoint):
        path = endpoint.split("/contents/", 1)[1]
        payloads = {
            "config/model-fleet-120-registry.json": {
                "canonical_model_count": 120,
                "masterbot_models": [],
            },
            "config/domain-55-training-registry.json": {"domains": []},
            "config/generated/production-evidence-ledger.json": {
                "summary": {},
                "global_gates": [],
            },
            "config/runtime-connection-evidence.json": {"evidence": []},
        }
        import base64
        import json

        return {
            "encoding": "base64",
            "content": base64.b64encode(json.dumps(payloads[path]).encode()).decode(),
        }

    with patch("tools.dreamco_portfolio_scan.gh_json", side_effect=fake_gh_json):
        evidence = _central_evidence_summary("DreamCo-Technologies/Dreamcobots", [])
    assert evidence["model_registry_population_valid"] is False


def test_recently_merged_prs_become_review_only_bootcamp_lessons(tmp_path):
    merged = datetime.now(UTC).isoformat()
    meta = {
        "full_name": "DreamCo/demo",
        "name": "demo",
        "default_branch": "main",
        "html_url": "https://github.com/DreamCo/demo",
        "visibility": "public",
        "archived": False,
        "description": "demo",
        "language": "Python",
        "updated_at": merged,
        "pushed_at": merged,
        "size": 10,
    }
    pr = {
        "number": 42,
        "title": "Fix retry handling",
        "html_url": "https://github.com/DreamCo/demo/pull/42",
        "merged_at": merged,
        "merge_commit_sha": "a" * 40,
        "head": {"ref": "fix/retry", "sha": "b" * 40},
        "base": {"ref": "main", "sha": "c" * 40},
        "changed_files": 3,
    }

    def pages(endpoint, max_pages=20, items_key=None):
        coverage = {"complete": True, "items_returned": 1}
        if endpoint.startswith("orgs/"):
            return [meta], coverage
        if "/pulls?state=closed" in endpoint:
            return [pr], coverage
        return [], {"complete": True, "items_returned": 0}

    tree = {
        "tree_complete": True,
        "tracked_file_count": 4,
        "test_file_count": 1,
        "workflow_file_count": 1,
        "missing_basics": [],
        "tree_source": "https://github.com/DreamCo/demo/tree/main",
    }
    with (
        patch("tools.dreamco_portfolio_scan.api_pages", side_effect=pages),
        patch("tools.dreamco_portfolio_scan.tree_summary", return_value=tree),
    ):
        report = build_portfolio("DreamCo")
    assert report["summary"]["recently_merged_pull_request_count"] == 1
    task = next(
        item
        for item in report["bootcamp_learning_queue"]
        if item["task_type"] == "merged_change_learning_candidate"
    )
    assert task["merge_commit_sha"] == "a" * 40
    assert task["merge_is_not_proof_of_success"] is True
    assert task["training_eligible"] is False
    assert task["rights_status"] == "REVIEW_REQUIRED"


def test_portfolio_default_inventory_budget_exceeds_previous_central_issue_cap():
    seen = []

    def pages(endpoint, max_pages=20, items_key=None):
        seen.append((endpoint, max_pages))
        if "/issues?" in endpoint:
            return (
                [
                    {"number": index, "title": "CI observation", "labels": []}
                    for index in range(1, 2002)
                ],
                {"complete": max_pages > 20, "items_returned": 2001},
            )
        return [], {"complete": True, "items_returned": 0}

    with (
        patch("tools.dreamco_portfolio_scan.api_pages", side_effect=pages),
        patch("tools.dreamco_portfolio_scan.gh_json", return_value=tree_payload()),
    ):
        result = scan_repository(meta())
    assert result["coverage_status"] == "COMPLETE"
    assert result["open_issue_count"] == 2001
    assert all(max_pages >= 50 for endpoint, max_pages in seen)


def test_expanded_issue_budget_isolated_from_other_collections():
    calls = []
    rows = [{"number": index, "title": "fixture"} for index in range(1, 2102)]
    rows[0]["pull_request"] = {}

    def pages(endpoint, max_pages=20, items_key=None):
        calls.append((endpoint, max_pages))
        if "/issues?" in endpoint:
            count = min(len(rows), max_pages * 100)
            return rows[:count], {
                "complete": count == len(rows),
                "items_returned": count,
            }
        return [], {"complete": True, "items_returned": 0}

    with (
        patch("tools.dreamco_portfolio_scan.api_pages", side_effect=pages),
        patch("tools.dreamco_portfolio_scan.gh_json", return_value=tree_payload()),
    ):
        original = scan_repository(meta(), max_pages=20)
        assert original["coverage_status"] == "INCOMPLETE"
        assert original["open_issue_count"] == 1999
        calls.clear()
        expanded = scan_repository(meta(), max_pages=20, max_issue_pages=50)
    assert expanded["coverage_status"] == "COMPLETE"
    assert expanded["open_issue_count"] == 2100
    assert expanded["coverage"]["open_issues"]["items_returned"] == 2101
    assert all(
        budget == (50 if "/issues?" in endpoint else 20) for endpoint, budget in calls
    )
    assert any("sort=created&direction=asc" in endpoint for endpoint, _ in calls)


def test_issue_cap_and_duplicates_remain_incomplete():
    def pages(endpoint, max_pages=20, items_key=None):
        if "/issues?" in endpoint:
            return [
                {"number": 1, "title": "first"},
                {"number": 1, "title": "duplicate"},
            ], {"complete": True, "items_returned": 2}
        return [], {"complete": True, "items_returned": 0}

    with (
        patch("tools.dreamco_portfolio_scan.api_pages", side_effect=pages),
        patch("tools.dreamco_portfolio_scan.gh_json", return_value=tree_payload()),
    ):
        result = scan_repository(meta(), max_issue_pages=50)
    assert result["coverage_status"] == "INCOMPLETE"
    assert result["coverage"]["open_issues"]["duplicate_rows"] == 1
    assert result["open_issue_count"] == 1

    import pytest

    with pytest.raises(ValueError, match="page budget"):
        scan_repository(meta(), max_issue_pages=51)


def test_issue_scan_still_blocks_if_independent_hard_cap_is_reached():
    def pages(endpoint, max_pages=20, items_key=None):
        if "/issues?" in endpoint:
            rows = [{"number": i, "title": "fixture"} for i in range(1, 5001)]
            return rows, {
                "complete": False,
                "items_returned": 5000,
                "page_limit": max_pages,
            }
        return [], {"complete": True, "items_returned": 0}

    with (
        patch("tools.dreamco_portfolio_scan.api_pages", side_effect=pages),
        patch("tools.dreamco_portfolio_scan.gh_json", return_value=tree_payload()),
    ):
        result = scan_repository(meta(), max_issue_pages=50)
    assert result["coverage_status"] == "INCOMPLETE"
    assert result["coverage"]["open_issues"]["page_limit"] == 50
    assert result["open_issue_count"] == 5000


def test_issue_collection_uses_real_cursor_paginator_beyond_page_twenty():
    from urllib.parse import parse_qs, urlsplit

    requested = []
    rows = [{"number": i, "title": "fixture"} for i in range(1, 2102)]
    scope = "repositories/123/issues?state=open&sort=created&direction=asc&per_page=100"

    def issue_page(endpoint):
        query = parse_qs(urlsplit(endpoint).query)
        page = int(query.get("after", ["1"])[0])
        requested.append(page)
        data = rows[(page - 1) * 100 : page * 100]
        link = (
            f'<https://api.github.com/{scope}&after={page + 1}&page={page + 1}>; rel="next"'
            if page < 22
            else ""
        )
        return data, link

    with (
        patch("tools.dreamco_portfolio_scan.gh_issue_page", side_effect=issue_page),
        patch(
            "tools.dreamco_portfolio_scan.gh_pages",
            return_value=([], {"complete": True, "items_returned": 0}),
        ),
        patch(
            "tools.dreamco_portfolio_scan.tree_summary",
            return_value={
                "tree_complete": True,
                "tracked_file_count": 1,
                "missing_basics": [],
            },
        ),
    ):
        result = scan_repository(
            {**meta(), "id": 123}, max_pages=20, max_issue_pages=50
        )
    assert requested == list(range(1, 23))
    assert result["coverage_status"] == "COMPLETE"
    assert result["coverage"]["open_issues"]["pages_read"] == 22
    assert result["open_issue_count"] == 2101


def test_cursor_link_scope_and_repeat_fail_closed():
    import pytest

    from tools.dreamco_portfolio_scan import issue_link_pages, issue_next_endpoint

    path = "/repositories/123/issues"
    query = "?state=open&sort=created&direction=asc&per_page=100&after=cursor"
    link = f'<https://api.github.com{path}{query}>; rel="next"'
    assert issue_next_endpoint(link, path) == path.lstrip("/") + query
    for wrong in (
        link.replace("api.github.com", "other.example"),
        link.replace("/123/", "/124/"),
        link.replace("state=open", "state=closed"),
        link.replace("https://", "http://"),
    ):
        with pytest.raises(ValueError, match="scope"):
            issue_next_endpoint(wrong, path)
    with (
        patch(
            "tools.dreamco_portfolio_scan.gh_issue_page",
            return_value=([{"number": 1}], link),
        ),
        pytest.raises(ValueError, match="did not advance"),
    ):
        issue_link_pages(
            path.lstrip("/") + "?state=open&sort=created&direction=asc", 50
        )


def test_cursor_limit_reports_partial_with_next_link():
    from tools.dreamco_portfolio_scan import issue_link_pages

    endpoint = "repositories/123/issues?state=open&sort=created&direction=asc"
    link = f'<https://api.github.com/{endpoint}&per_page=100&after=cursor>; rel="next"'
    with patch(
        "tools.dreamco_portfolio_scan.gh_issue_page",
        return_value=([{"number": 1}], link),
    ):
        rows, coverage = issue_link_pages(endpoint, 1)
    assert len(rows) == 1
    assert coverage["complete"] is False
    assert coverage["pages_read"] == 1


def test_gh_issue_page_parses_actual_header_shape_and_body():
    import subprocess

    from tools.dreamco_portfolio_scan import gh_issue_page

    endpoint = (
        "repositories/123/issues?state=open&sort=created&direction=asc&per_page=100"
    )
    link = f'<https://api.github.com/{endpoint}&after=opaque>; rel="next"'
    response = f'HTTP/2.0 200 OK\nContent-Type: application/json\nLink: {link}\n\n[{{"number":1}}]'
    with patch(
        "tools.dreamco_portfolio_scan.subprocess.run",
        return_value=subprocess.CompletedProcess([], 0, response, ""),
    ) as run:
        rows, next_link = gh_issue_page(endpoint)
    assert run.call_args.args[0] == ["gh", "api", "--include", endpoint]
    assert rows == [{"number": 1}]
    assert next_link == link
