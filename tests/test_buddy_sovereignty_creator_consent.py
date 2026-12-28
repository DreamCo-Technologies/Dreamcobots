import hashlib
import io
import os
import zipfile

import pytest

from buddy_os.data_sovereignty.data_reclaimer import (
    DataSource, DataSourceRegistry, build_portability_request,
    export_manifest, ingest_provider_archive,
)
from buddy_os.learning.app_workflow_analyzer import AppWorkflowAnalyzer, WorkflowEvent


class FakeAdapter:
    def describe(self):
        return DataSource("photo-app", "Photo App", ("photos", "albums"),
                          ("export_request",), ("Some metadata is provider-restricted",))
    def request_export(self, categories):
        return {"status": "REQUESTED", "categories": list(categories)}


def test_registry_only_lists_registered_sources_and_limits_export():
    registry = DataSourceRegistry()
    registry.register(FakeAdapter())
    assert [item.source_id for item in registry.discover()] == ["photo-app"]
    assert registry.request_export("photo-app", ["photos"])["status"] == "REQUESTED"
    with pytest.raises(ValueError):
        registry.request_export("photo-app", ["private_messages"])
    with pytest.raises(PermissionError):
        registry.request_export("unknown", ["photos"])


def test_portability_request_requires_user_review_and_never_opts_into_training():
    source = FakeAdapter().describe()
    request = build_portability_request(source, "owner@example.test", ["photos"], "US-CA")
    assert request["provider_submission"] == "USER_REVIEW_AND_SUBMISSION_REQUIRED"
    assert request["training_allowed"] is False


def test_archive_ingest_streams_to_encrypted_sink_and_marks_training_false():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("photos/a.txt", "private-photo-metadata")
    received = []
    result = ingest_provider_archive(
        buffer.getvalue(), owner_id="owner-a", source_id="photo-app",
        encrypted_vault_writer=lambda owner, source, path, stream, metadata:
            received.append((owner, source, path, stream.read(), metadata)))
    assert result.item_count == 1
    assert received[0][3] == b"private-photo-metadata"
    assert received[0][4]["training_allowed"] is False


def test_archive_path_traversal_is_rejected():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("../escape.txt", "no")
    with pytest.raises(ValueError):
        ingest_provider_archive(buffer.getvalue(), owner_id="u", source_id="s",
                                encrypted_vault_writer=lambda *args: None)


def test_export_manifest_blocks_cross_owner_and_requires_hash():
    with pytest.raises(PermissionError):
        export_manifest("alice", [{"owner_id": "bob", "sha256": "a" * 64}])
    assert export_manifest("alice", [{"owner_id": "alice", "sha256": "a" * 64}])["training_allowed"] is False


def test_workflow_observer_requires_opt_in_and_proposes_repeated_workflow(monkeypatch):
    # The in-memory analyzer is a test-only backend; production defaults to canonical private memory.
    monkeypatch.setenv("BUDDY_WORKFLOW_MEMORY_MODE", "local_test")
    analyzer = AppWorkflowAnalyzer()
    event = WorkflowEvent("alice", "app-x", "export_csv", ("report",), "csv",
                          "2026-01-01T00:00:00Z", "evt-1")
    with pytest.raises(PermissionError):
        analyzer.record(event)
    analyzer.grant_observation("alice", "app-x")
    analyzer.record(event)
    analyzer.record(event)  # idempotent duplicate
    analyzer.record(WorkflowEvent("alice", "app-x", "export_csv", ("report",), "csv",
                                  "2026-01-02T00:00:00Z", "evt-2"))
    proposals = analyzer.propose_workflows("alice", "app-x")
    assert proposals[0]["repetitions"] == 2
    assert proposals[0]["shared_training_allowed"] is False
    analyzer.revoke_observation("alice", "app-x")
    with pytest.raises(PermissionError):
        analyzer.propose_workflows("alice", "app-x")
