from buddy_os.learning.app_workflow_analyzer import AppWorkflowAnalyzer, WorkflowEvent


def _event(event_id, occurred_at):
    return WorkflowEvent(
        owner_id="user-a", app_id="app-a", action="export_report",
        input_types=("report",), output_type="csv",
        occurred_at=occurred_at, source_event_id=event_id,
    )


def test_app_workflow_analyzer_requires_per_user_app_opt_in_and_revokes_data():
    analyzer = AppWorkflowAnalyzer()
    try:
        analyzer.record(_event("evt-1", "2026-12-14T10:00:00Z"))
    except PermissionError:
        pass
    else:
        raise AssertionError("workflow events were accepted without opt-in")

    analyzer.grant_observation("user-a", "app-a")
    analyzer.record(_event("evt-1", "2026-12-14T10:00:00Z"))
    analyzer.record(_event("evt-1", "2026-12-14T10:00:00Z"))
    analyzer.record(_event("evt-2", "2026-12-15T10:00:00Z"))
    proposals = analyzer.propose_workflows("user-a", "app-a")
    assert len(proposals) == 1
    assert proposals[0]["repetitions"] == 2
    assert proposals[0]["shared_training_allowed"] is False

    analyzer.revoke_observation("user-a", "app-a")
    assert analyzer.delete_user_data("user-a") == 0
    try:
        analyzer.propose_workflows("user-a", "app-a")
    except PermissionError:
        pass
    else:
        raise AssertionError("revoked workflow data remained readable")


def test_app_workflow_analyzer_tenant_isolation_and_delete():
    analyzer = AppWorkflowAnalyzer()
    analyzer.grant_observation("user-a", "app-a")
    analyzer.grant_observation("user-b", "app-a")
    analyzer.record(_event("evt-a", "2026-12-14T10:00:00Z"))
    assert analyzer.propose_workflows("user-b", "app-a") == []
    assert analyzer.delete_user_data("user-a") == 1
    assert analyzer.propose_workflows("user-b", "app-a") == []
