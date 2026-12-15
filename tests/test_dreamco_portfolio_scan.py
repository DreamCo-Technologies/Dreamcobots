from pathlib import Path
from unittest.mock import patch

from tools.dreamco_portfolio_scan import _central_evidence_summary, build_portfolio, render_markdown, scan_repository, security_inventory


def meta(name="DreamCo-Technologies/demo", branch="main"):
    return {"full_name": name, "default_branch": branch, "visibility": "public",
            "html_url": f"https://github.com/{name}", "language": "Python", "archived": False}


def tree_payload():
    paths = [
        "README.md", "LICENSE", "SECURITY.md", "pyproject.toml",
        ".github/workflows/ci.yml", "src/app.py", "tests/test_app.py",
        "docs/guide.md", "evidence/sandbox/README.md",
    ]
    return {"truncated": False, "tree": [{"path": p, "type": "blob"} for p in paths]}


def test_repository_scan_classifies_issues_prs_runs_and_keeps_truth_boundaries():
    def pages(endpoint, max_pages=20, items_key=None):
        if "/pulls?" in endpoint:
            return ([{"number": 7, "title": "Fix build", "html_url": "https://github.com/DreamCo/demo/pull/7",
                     "draft": True, "head": {"ref": "fix", "sha": "a"*40, "repo": {"full_name": "DreamCo/demo"}},
                     "base": {"ref": "main", "sha": "b"*40}, "mergeable": False, "mergeable_state": "behind",
                     "changed_files": 3}], {"complete": True, "items_returned": 1})
        if "/dependabot/alerts" in endpoint or "/code-scanning/alerts" in endpoint or "/secret-scanning/alerts" in endpoint:
            return ([], {"complete": True, "items_returned": 0})
        if "/issues?" in endpoint:
            return ([{"number": 8, "title": "CI failure in test suite", "html_url": "https://github.com/DreamCo/demo/issues/8",
                     "updated_at": "2026-12-14T00:00:00Z", "labels": [{"name": "ci-failure"}]}], {"complete": True, "items_returned": 1})
        return ([{"id": 9, "name": "CI", "path": ".github/workflows/ci.yml", "head_branch": "main",
                  "head_sha": "c"*40, "status": "completed", "conclusion": "failure",
                  "html_url": "https://github.com/DreamCo/demo/actions/runs/9"}], {"complete": True, "items_returned": 1})
    def github_json(endpoint):
        if "/branches/" in endpoint:
            return {"commit": {"sha": "c"*40}}
        return tree_payload()
    with patch("tools.dreamco_portfolio_scan.api_pages", side_effect=pages), \
         patch("tools.dreamco_portfolio_scan.gh_json", side_effect=github_json):
        result = scan_repository(meta())
    assert result["coverage_status"] == "COMPLETE"
    assert result["open_issue_count"] == 1
    assert result["issues"][0]["failure_family"] == "workflow"
    assert result["pull_requests"][0]["head_sha"] == "a"*40
    assert result["failed_workflow_run_count"] == 1
    assert result["repository_test_status"] == "FAILING_ON_EXACT_DEFAULT_HEAD"
    assert result["exact_default_head_failure_run_count"] == 1
    assert result["sandbox_status"] == "RECEIPT_PATHS_PRESENT_UNVERIFIED"
    assert result["production_status"] == "NOT_VERIFIED"


def test_truncated_tree_marks_repository_inventory_incomplete():
    payload = tree_payload()
    payload["truncated"] = True
    with patch("tools.dreamco_portfolio_scan.api_pages", return_value=([], {"complete": True, "items_returned": 0})), \
         patch("tools.dreamco_portfolio_scan.gh_json", return_value=payload):
        result = scan_repository(meta())
    assert result["coverage_status"] == "INCOMPLETE"
    assert result["tree"]["tree_complete"] is False


def test_portfolio_retains_inaccessible_repositories_and_never_calls_them_complete():
    with patch("tools.dreamco_portfolio_scan.api_pages", return_value=([meta()], {"complete": True, "items_returned": 1})), \
         patch("tools.dreamco_portfolio_scan.scan_repository", side_effect=PermissionError("private repo scope denied")):
        report = build_portfolio("DreamCo-Technologies")
    assert report["coverage"]["repositories_discovered"] == 1
    assert report["coverage"]["repositories_scanned"] == 0
    assert report["coverage"]["complete"] is False
    assert report["coverage"]["inaccessible"][0]["status"] == "BLOCKED_INCOMPLETE_INVENTORY"
    assert report["summary"]["workflow_failure_rate"] is None
    assert report["measurement_contract"]["workflow_rate_denominator"] == 0


def test_bootcamp_queue_links_source_and_requires_rights_review():
    def pages(endpoint, max_pages=20, items_key=None):
        if endpoint.startswith("orgs/"):
            return ([meta()], {"complete": True, "items_returned": 1})
        if "/issues?" in endpoint:
            return ([{"number": 12, "title": "Missing integration tests", "html_url": "https://github.com/DreamCo/demo/issues/12",
                     "labels": [{"name": "integration-test"}]}], {"complete": True, "items_returned": 1})
        return ([], {"complete": True, "items_returned": 0})
    with patch("tools.dreamco_portfolio_scan.api_pages", side_effect=pages), \
         patch("tools.dreamco_portfolio_scan.gh_json", return_value=tree_payload()):
        report = build_portfolio("DreamCo-Technologies")
    task = report["bootcamp_learning_queue"][0]
    assert task["source_issue"] == "https://github.com/DreamCo/demo/issues/12"
    assert task["training_eligible"] is False
    assert task["rights_status"] == "REVIEW_REQUIRED"
    assert "independent_verification" in task["required_cycle"]
    assert any(row["task_type"] == "buddy_reasoning_adapter_gap" for row in report["bootcamp_learning_queue"])


def test_markdown_report_exposes_sources_and_unverified_sandbox_status():
    with patch("tools.dreamco_portfolio_scan.api_pages", return_value=([], {"complete": True, "items_returned": 0})), \
         patch("tools.dreamco_portfolio_scan.gh_json", return_value=tree_payload()):
        report = build_portfolio("DreamCo-Technologies")
    rendered = render_markdown(report)
    assert "NOT VERIFIED" in rendered
    assert "Repository status" in rendered
    assert "Portfolio summary" in rendered


def _contents(payload):
    import base64
    import json
    return {"encoding": "base64", "content": base64.b64encode(json.dumps(payload).encode()).decode()}


def test_canonical_model_and_sandbox_evidence_are_counted_from_source_manifests():
    masterbots = [{
        "model_id": f"masterbot-{i:03d}", "masterbot_name": f"MasterBot {i}",
        "model_status": "SPECIFIED_NOT_TRAINED", "parameter_count_target": 45038208,
        "training_scope": "all_model_parameters_full_weight", "shared_trainable_weights": False, "adapter_only_qualifies": False,
        "artifacts": {"root": f"artifacts/models/masterbot-{i:03d}",
                      "weights": "weights/model.safetensors", "tokenizer": "tokenizer/tokenizer.json",
                      "training_receipt": "training/training_receipt.json",
                      "private_holdout": "evaluation/private_holdout.json"}
    } for i in range(1, 66)]
    domains = [{
        "model_id": f"domain-{i:03d}", "domain_name": f"Domain {i}",
        "model_status": "SPECIFIED_NOT_TRAINED", "parameter_count_target": 45038208,
        "training_scope": "all_model_parameters_full_weight", "shared_trainable_weights": False, "adapter_only_qualifies": False,
        "artifacts": {"root": f"artifacts/models/domain-{i:03d}",
                      "weights": "weights/model.safetensors", "tokenizer": "tokenizer/tokenizer.json",
                      "training_receipt": "training/training_receipt.json",
                      "private_holdout": "evaluation/private_holdout.json"}
    } for i in range(1, 56)]
    files = {
        "config/model-fleet-120-registry.json": {
            "canonical_model_count": 120, "status": "OWNER_APPROVED_TARGET_NOT_TRAINED",
            "architecture_runtime_status": "MIGRATION_REQUIRED_TRAINING_BLOCKED",
            "masterbot_models": masterbots
        },
        "config/domain-55-training-registry.json": {"domains": domains},
        "config/generated/production-evidence-ledger.json": {
            "summary": {"production_ready_divisions": 0, "trained_weight_artifacts": 0,
                        "soak_24h_verified": False},
            "global_gates": [{"id": "sandbox_24h", "passed": False, "evidence": "config/generated/sandbox-24h-history.json"}]
        },
        "config/runtime-connection-evidence.json": {
            "evidence": [],
            "truth_rule": "Only signed probe receipts may mark a connection verified."
        },
        "config/specialist-repository-registry.json": {
            "specialist_repositories": [
                {"repository": "dreamco-language-labs", "repository_exists": True},
                {"repository": "dreamco-media-studio", "repository_exists": False}
            ]
        },
        "config/completion/chat-requirements-registry.json": {
            "required_specialist_repositories": ["DreamCo-Technologies/dreamco-buddy-core"]
        },
        "config/specialist-repository-catalog.json": {
            "repositories": [{"repository": "DreamCo-Technologies/dreamco-language-labs"}]
        }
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
    assert fleet["target_count_with_weights_path_tracked"] == 0
    assert fleet["target_count_with_training_receipt_path_tracked"] == 0
    assert evidence["runtime_connections"]["sandbox_verified_count"] == 0
    assert evidence["sandbox_soak"]["status"] == "NOT_VERIFIED"
    assert evidence["production_readiness"]["production_ready_divisions"] == 0
    federation = evidence["repository_federation_expectations"]
    assert federation["engineering_specialist_repository_count"] == 1
    assert federation["assistant_specialist_repository_count"] == 1
    assert federation["engineering_catalog_matches_registry"] is True
    assert federation["media_studio_standalone_repository_exists"] is False
    assert evidence["source_coverage_complete"] is True


def test_model_registry_population_mismatch_is_not_accepted():
    def fake_gh_json(endpoint):
        path = endpoint.split("/contents/", 1)[1]
        payloads = {
            "config/model-fleet-120-registry.json": {"canonical_model_count": 120, "masterbot_models": []},
            "config/domain-55-training-registry.json": {"domains": []},
            "config/generated/production-evidence-ledger.json": {"summary": {}, "global_gates": []},
            "config/runtime-connection-evidence.json": {"evidence": []},
        }
        import base64, json
        return {"encoding": "base64", "content": base64.b64encode(json.dumps(payloads[path]).encode()).decode()}
    with patch("tools.dreamco_portfolio_scan.gh_json", side_effect=fake_gh_json):
        evidence = _central_evidence_summary("DreamCo-Technologies/Dreamcobots", [])
    assert evidence["model_registry_population_valid"] is False


def test_security_inventory_classifies_alerts_without_collecting_secret_values():
    def pages(endpoint, max_pages=20, items_key=None):
        if "dependabot" in endpoint:
            return ([{"number": 10, "html_url": "https://github.com/DreamCo/demo/security/dependabot/10",
                      "security_vulnerability": {"severity": "high"}, "security_advisory": {"summary": "Dependency advisory"},
                      "state": "open"}], {"complete": True})
        if "code-scanning" in endpoint:
            return ([{"number": 11, "html_url": "https://github.com/DreamCo/demo/security/code-scanning/11",
                      "rule": {"severity": "warning", "security_severity_level": "medium", "description": "Static alert"},
                      "state": "open"}], {"complete": True})
        return ([{"number": 12, "html_url": "https://github.com/DreamCo/demo/security/secret-scanning/12",
                  "secret_type": "test_token_type", "state": "open"}], {"complete": True})
    with patch("tools.dreamco_portfolio_scan.api_pages", side_effect=pages):
        result = security_inventory("DreamCo/demo", 20)
    assert result["coverage_complete"] is True
    assert result["open_alert_count"] == 3
    assert result["findings"][0]["severity"] == "sev2"
    assert all(row["secret_value_collected"] is False for row in result["findings"])


def test_security_inventory_access_denial_is_unknown_not_zero():
    def pages(endpoint, max_pages=20, items_key=None):
        if "secret-scanning" in endpoint:
            raise PermissionError("security alerts permission missing")
        return ([], {"complete": True})
    with patch("tools.dreamco_portfolio_scan.api_pages", side_effect=pages):
        result = security_inventory("DreamCo/private", 20)
    assert result["coverage_complete"] is False
    assert result["sources"]["secret_scanning"]["status"] == "UNAVAILABLE_OR_NOT_AUTHORIZED"
    assert result["sources"]["secret_scanning"]["open_alert_count"] is None


def test_federation_scan_keeps_engineering_and_missing_assistant_repositories_separate():
    central = {
        "repository": "DreamCo-Technologies/Dreamcobots",
        "html_url": "https://github.com/DreamCo-Technologies/Dreamcobots",
        "issues": [], "pull_requests": [], "workflow_runs": [],
        "security_alerts": {"findings": [], "sources": {}},
        "open_issue_count": 0, "open_pr_count": 0, "failed_workflow_run_count": 0,
        "coverage_status": "COMPLETE", "repository_test_status": "NEEDS_TESTING_NO_EXACT_HEAD_WORKFLOW_EVIDENCE",
        "sandbox_status": "NOT_VERIFIED", "integration_status": "NOT_VERIFIED", "production_status": "NOT_VERIFIED",
        "tree": {"missing_basics": [], "tree_complete": True, "test_file_count": 1, "workflow_file_count": 1,
                 "central_evidence": {
                     "source_coverage_complete": True, "model_registry_population_valid": True,
                     "repository_federation_expectations": {
                         "engineering_specialist_repositories": ["DreamCo-Technologies/dreamco-language-labs"],
                         "required_assistant_repositories": ["DreamCo-Technologies/dreamco-buddy-core"],
                         "media_studio_standalone_repository_exists": False,
                         "registry_source_url": "https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/config/specialist-repository-registry.json",
                         "completion_source_url": "https://github.com/DreamCo-Technologies/Dreamcobots/blob/main/config/completion/chat-requirements-registry.json"
                     },
                     "model_fleet": {"targets": [], "canonical_target_count": 120},
                     "production_readiness": {"production_ready_divisions": 0},
                     "runtime_connections": {"sandbox_verified_count": 0}
                 }}
    }
    engineering = {
        "repository": "DreamCo-Technologies/dreamco-language-labs",
        "html_url": "https://github.com/DreamCo-Technologies/dreamco-language-labs",
        "issues": [], "pull_requests": [], "workflow_runs": [],
        "security_alerts": {"findings": [], "sources": {}},
        "open_issue_count": 0, "open_pr_count": 0, "failed_workflow_run_count": 0,
        "coverage_status": "COMPLETE", "repository_test_status": "SOME_WORKFLOW_SUCCESS_ON_EXACT_DEFAULT_HEAD_REQUIRED_CHECK_SET_UNKNOWN",
        "sandbox_status": "NOT_VERIFIED", "integration_status": "NOT_VERIFIED", "production_status": "NOT_VERIFIED",
        "tree": {"missing_basics": [], "tree_complete": True, "test_file_count": 1, "workflow_file_count": 1,
                 "central_evidence": {}}
    }
    def pages(endpoint, max_pages=20, items_key=None):
        return ([{"full_name": central["repository"], "default_branch": "main"},
                 {"full_name": engineering["repository"], "default_branch": "main"}],
                {"complete": True, "items_returned": 2})
    with patch("tools.dreamco_portfolio_scan.api_pages", side_effect=pages), \
         patch("tools.dreamco_portfolio_scan.scan_repository", side_effect=[central, engineering]), \
         patch("tools.dreamco_portfolio_scan.gh_json", side_effect=RuntimeError("GitHub API 404 not found")):
        report = build_portfolio("DreamCo-Technologies")
    assert report["coverage"]["complete"] is True
    assert report["summary"]["engineering_specialist_present_count"] == 1
    assert report["summary"]["assistant_specialist_present_count"] == 0
    assert report["summary"]["assistant_specialist_missing_or_inaccessible_count"] == 1
    assert report["repository_federation"]["complete"] is False
    assert any(task["task_type"] == "missing_specialist_repository" for task in report["bootcamp_learning_queue"])


def test_actual_specialist_registries_preserve_two_distinct_14_repository_groups():
    import json
    root = Path(__file__).resolve().parents[1]
    engineering = json.loads((root / "config" / "specialist-repository-registry.json").read_text(encoding="utf-8"))
    catalog = json.loads((root / "config" / "specialist-repository-catalog.json").read_text(encoding="utf-8"))
    assistants = json.loads((root / "config" / "completion" / "chat-requirements-registry.json").read_text(encoding="utf-8"))
    engineering_names = {
        f"DreamCo-Technologies/{row['repository']}"
        for row in engineering["specialist_repositories"]
        if row.get("repository_exists") is True
    }
    catalog_names = {row["repository"] for row in catalog["repositories"]}
    assistant_names = assistants["required_specialist_repositories"]
    assert len(engineering_names) == 14
    assert engineering_names == catalog_names
    assert len(assistant_names) == 14
    assert len(set(assistant_names)) == 14
    assert not (engineering_names & set(assistant_names))
    media = [row for row in engineering["specialist_repositories"] if row["repository"] == "dreamco-media-studio"]
    assert len(media) == 1 and media[0]["repository_exists"] is False
