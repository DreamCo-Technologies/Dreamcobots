from tools.buddy_repair_orchestrator import build_orchestration, stable_incident_id


def fixture_reports():
    reconciliation = {
        "coverage_status": "COMPLETE",
        "summary": {"open_issues_scanned": 1, "open_pull_requests_scanned": 1, "failed_or_cancelled_runs_scanned": 1},
        "recent_failed_workflow_runs": [{"id": 7, "name": "Repository Test Matrix", "url": "https://github.com/example/actions/runs/7", "head_sha": "a" * 40}],
        "open_pull_requests": [{
            "number": 9, "title": "Fix test", "url": "https://github.com/example/pull/9",
            "head_sha": "b" * 40,
            "failed_exact_head_checks": [{"name": "Unit tests", "url": "https://github.com/example/checks/1"}],
            "pending_exact_head_checks": [{"name": "Security scan", "status": "in_progress"}],
        }],
        "open_issues": [{
            "number": 12, "title": "Workflow failed", "url": "https://github.com/example/issues/12",
            "failure_family": "ci_configuration", "severity": "UNCLASSIFIED", "priority": "UNCLASSIFIED",
            "triage_state": "detected", "classification_confidence": "high",
            "next_action": "inspect_failed_job_logs", "labels": ["ci-failure"], "linked_pull_requests": [9],
        }],
        "issue_duplicate_candidates": [],
        "overlap_candidates": [],
    }
    actions = {"critical_error_count": 0, "warning_count": 1, "findings": []}
    bots = {"total_profile_count": 1101, "specialist_agent_count": 16, "release_blockers": []}
    taxonomy = {
        "index_status": "PASS",
        "summary": {
            "builder_bot_records": 1117, "production_ready_claims_from_this_inventory": 0,
            "independent_model_targets": 120, "masterbot_models": 65,
            "domain_models": 55, "model_targets_claimed_trained": 0,
        },
        "validation_errors": [],
    }
    return reconciliation, actions, bots, taxonomy


def test_incident_ids_are_stable_for_the_same_source_event():
    first = stable_incident_id("issue", "12", "workflow")
    second = stable_incident_id("issue", "12", "workflow")
    assert first == second
    assert first.startswith("inc-")


def test_orchestrator_unifies_actions_issues_agents_and_pending_checks():
    reconciliation, actions, bots, taxonomy = fixture_reports()
    report = build_orchestration(reconciliation, actions, bots, taxonomy, "c" * 40, {"hourly_reconciliation": "d" * 64})
    assert report["coverage_status"] == "COMPLETE"
    assert report["source_report_sha256"]["hourly_reconciliation"] == "d" * 64
    assert report["source_inventory"]["model_targets"] == 120
    assert report["source_inventory"]["builder_bot_profiles"] == 1101
    assert report["summary"]["pending_exact_head_verifications"] == 1
    assert {incident["source"] for incident in report["incidents"]} == {"actions", "issue"}
    assert all(incident["automatic_mutation_allowed"] is False for incident in report["incidents"])
    assert all(incident["root_cause_status"] == "NOT_ESTABLISHED" for incident in report["incidents"])
    assert all("evidence" in incident for incident in report["incidents"])
    assert all(incident["event_id"].startswith("evt-") for incident in report["incidents"])
    assert all(incident["actor"] == "buddy-hourly-reconciliation" for incident in report["incidents"])


def test_incomplete_reconciliation_never_reports_complete_coverage():
    reconciliation, actions, bots, taxonomy = fixture_reports()
    reconciliation["coverage_status"] = "INCOMPLETE"
    report = build_orchestration(reconciliation, actions, bots, taxonomy)
    assert report["coverage_status"] == "INCOMPLETE"
    assert any(item["source_id"] == "hourly-inventory-coverage" for item in report["incidents"])


def test_agent_and_taxonomy_blockers_become_evidence_linked_incidents():
    reconciliation, actions, bots, taxonomy = fixture_reports()
    bots["release_blockers"] = ["missing specialist owner"]
    taxonomy["validation_errors"] = ["expected 120 model targets, found 119"]
    report = build_orchestration(reconciliation, actions, bots, taxonomy)
    assert any(item["source"] == "agent" and item["failure_family"] == "owner_external_blocker" for item in report["incidents"])
    assert any(item["source"] == "agent" and item["failure_family"] == "evidence_attestation" for item in report["incidents"])
