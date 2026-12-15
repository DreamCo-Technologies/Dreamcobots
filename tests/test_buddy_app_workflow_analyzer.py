import pytest

from buddy_os.learning.app_workflow_analyzer import (AppWorkflowAnalyzer, WorkflowEvent, CanonicalBuddyWorkflowMemoryStore)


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


@pytest.fixture(autouse=True)
def enable_ephemeral_workflow_store(monkeypatch):
    monkeypatch.setenv("BUDDY_WORKFLOW_MEMORY_MODE", "local_test")


def test_production_analyzer_requires_canonical_private_memory(monkeypatch):
    monkeypatch.delenv("BUDDY_WORKFLOW_MEMORY_MODE", raising=False)
    with pytest.raises(RuntimeError, match="canonical Buddy private memory"):
        AppWorkflowAnalyzer()


def test_canonical_private_memory_adapter_persists_opt_in_and_never_allows_training():
    class Backend:
        def __init__(self):
            self.consents = set()
            self.events = {}

        def set_workflow_observation_consent(self, owner_id, app_id, enabled):
            key = (owner_id, app_id)
            if enabled:
                self.consents.add(key)
            else:
                self.consents.discard(key)

        def has_workflow_observation_consent(self, owner_id, app_id):
            return (owner_id, app_id) in self.consents

        def append_private_workflow_event(self, owner_id, app_id, event, *, training_allowed, provenance):
            assert training_allowed is False
            self.events.setdefault((owner_id, app_id), []).append(event)

        def list_private_workflow_events(self, owner_id, app_id):
            return self.events.get((owner_id, app_id), [])

        def delete_private_workflow_events(self, owner_id, app_id):
            return len(self.events.pop((owner_id, app_id), []))

        def delete_all_private_workflow_data(self, owner_id):
            keys = [key for key in self.events if key[0] == owner_id]
            count = sum(len(self.events.pop(key)) for key in keys)
            self.consents = {key for key in self.consents if key[0] != owner_id}
            return count

    backend = Backend()
    analyzer = AppWorkflowAnalyzer(CanonicalBuddyWorkflowMemoryStore(backend))
    analyzer.grant_observation("user-a", "app-a")
    analyzer.record(_event("evt-1", "2026-12-14T10:00:00Z"))
    analyzer.record(_event("evt-2", "2026-12-15T10:00:00Z"))
    assert analyzer.propose_workflows("user-a", "app-a")[0]["repetitions"] == 2
    assert analyzer.delete_user_data("user-a") == 2
    assert backend.consents == set()
