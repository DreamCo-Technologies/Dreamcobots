"""Regression tests for the local IP audit orchestrator."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("run_ip_audit", ROOT / "scripts/run_ip_audit.py")
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


def test_manifest_rejects_missing_and_duplicate_asset_ids(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps([
        {"repo_id": "org/model", "type": "model"},
        {"repo_id": "org/model", "type": "model"},
    ]), encoding="utf-8")
    result = audit.validate_manifest(path)
    assert result["status"] == "failed"
    assert any("duplicate" in error for error in result["errors"])


def test_manifest_validation_does_not_claim_license_clearance(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps([
        {"repo_id": "org/model", "type": "model", "expected_license": "apache-2.0"},
    ]), encoding="utf-8")
    result = audit.validate_manifest(path)
    assert result["status"] == "passed"
    assert "not verified offline" in result["detail"]


def test_reference_corpus_fails_closed_when_empty(tmp_path):
    refs = tmp_path / "refs"
    refs.mkdir()
    try:
        audit.load_references(refs)
    except ValueError as exc:
        assert "no supported text files" in str(exc)
    else:
        raise AssertionError("empty reference corpus must fail closed")


def test_guide_loader_rejects_malformed_jsonl(tmp_path):
    lessons = tmp_path / "lessons"
    lessons.mkdir()
    (lessons / "lessons.jsonl").write_text('{"guide_id":"ok"}\n{broken\n', encoding="utf-8")
    try:
        audit.load_guides(lessons)
    except ValueError as exc:
        assert "invalid JSONL" in str(exc)
    else:
        raise AssertionError("malformed JSONL must fail closed")


def test_cleanroom_uses_existing_gate_and_flags_verbatim_copy(tmp_path):
    proprietary = tmp_path / "proprietary"
    references = tmp_path / "references"
    proprietary.mkdir()
    references.mkdir()
    guide = {
        "guide_id": "dreamco-001",
        "title": "A new guide",
        "learning_objectives": ["Understand arrays"],
        "lesson": "An easy way to append data to the end of an array is via the push function.",
        "practice_lab": "Create a test array.",
        "assessment": "Explain the result.",
        "safety_notes": ["Use synthetic data."],
    }
    (proprietary / "guide.json").write_text(json.dumps(guide), encoding="utf-8")
    (references / "source.md").write_text(
        "An easy way to append data to the end of an array is via the push function.",
        encoding="utf-8",
    )
    result = audit.run_cleanroom(proprietary, references, 0.18)
    assert result["status"] == "failed"
    assert result["human_review_required"] is True


def test_cleanroom_requires_reference_corpus_for_existing_curriculum(tmp_path):
    proprietary = tmp_path / "proprietary"
    references = tmp_path / "missing"
    proprietary.mkdir()
    (proprietary / "guide.json").write_text(json.dumps({
        "guide_id": "g1", "title": "t", "learning_objectives": ["x"],
        "lesson": "lesson", "practice_lab": "lab", "assessment": "assessment",
        "safety_notes": ["safe"],
    }), encoding="utf-8")
    try:
        audit.run_cleanroom(proprietary, references, 0.18)
    except ValueError as exc:
        assert "reference corpus is missing" in str(exc)
    else:
        raise AssertionError("missing reference corpus must fail closed")


def test_existing_bootcamp_record_adapter_preserves_original_content():
    record = {
        "id": "dc-ai-001",
        "title": "Deterministic Byte-Pair Vocabulary Merger",
        "instruction": "Implement a deterministic BPE pair-counting helper.",
        "starter_code": "def top_adjacent_pair(corpus):\\n    raise NotImplementedError",
        "target_solution": "return min(counts)",
        "rubric": "Count pairs and break ties deterministically.",
        "training_eligible": False,
    }
    guide = audit.normalize_guide_record(record)
    assert guide["guide_id"] == "dc-ai-001"
    assert guide["lesson"] == record["instruction"]
    assert guide["practice_lab"] == record["starter_code"]
    assert guide["assessment"] == record["rubric"]
    assert guide["target_solution"] == record["target_solution"]
    assert guide["training_eligible"] is False
    assert guide["safety_notes"]


def test_repository_bootcamp_jsonl_records_load_through_adapter():
    source = ROOT / "data" / "bootcamp"
    if not source.exists():
        return
    guides = audit.load_guides(source)
    assert guides
    for _, guide in guides:
        assert guide.get("guide_id")
        assert guide.get("title")
        assert guide.get("lesson")
        assert guide.get("practice_lab")
        assert guide.get("assessment")
        assert guide.get("safety_notes")


def test_curriculum_track_catalog_is_not_misclassified_as_a_guide(tmp_path):
    source = tmp_path / "bootcamp"
    source.mkdir()
    (source / "tracks.json").write_text(json.dumps({
        "schema_version": "DREAMCO-CURRICULUM-v1",
        "division_ownership": [],
        "tracks": [{"id": "BIO-101", "title": "Molecular Biology"}],
    }), encoding="utf-8")
    (source / "lessons.jsonl").write_text(json.dumps({
        "id": "lesson-001",
        "title": "Synthetic DNA basics",
        "instruction": "Explain base pairing using synthetic examples.",
        "starter_code": "sequence = 'ATGC'",
        "rubric": "Explain the complementary bases.",
    }) + "\n", encoding="utf-8")
    guides = audit.load_guides(source)
    assert len(guides) == 1
    assert guides[0][1]["guide_id"] == "lesson-001"
    assert guides[0][1]["lesson"] == "Explain base pairing using synthetic examples."


def test_empty_manifest_is_explicit_deny_all_not_license_approval(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_text("[]", encoding="utf-8")
    result = audit.validate_manifest(path)
    assert result["status"] == "passed"
    assert result["entries"] == 0
    assert "no Hugging Face models or datasets are approved" in result["detail"]


def test_tests_only_scope_detects_staged_curriculum_changes(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.delenv("GITHUB_BASE_REF", raising=False)
    responses = iter([
        SimpleNamespace(returncode=0, stdout="", stderr=""),
        SimpleNamespace(returncode=0, stdout="data/bootcamp/new_lesson.jsonl\n", stderr=""),
        SimpleNamespace(returncode=0, stdout="", stderr=""),
    ])
    monkeypatch.setattr(audit.subprocess, "run", lambda *args, **kwargs: next(responses))
    assert audit.changed_curriculum_paths() == ["data/bootcamp/new_lesson.jsonl"]


def test_tests_only_scope_fails_closed_when_git_diff_cannot_be_read(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.delenv("GITHUB_BASE_REF", raising=False)
    monkeypatch.setattr(
        audit.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(returncode=128, stdout="", stderr="not a git repository"),
    )
    try:
        audit.changed_curriculum_paths()
    except RuntimeError as exc:
        assert "cannot determine changed paths" in str(exc)
    else:
        raise AssertionError("Git inspection errors must fail closed")


def test_push_workflow_scopes_full_cleanroom_scan_to_changed_curriculum():
    workflow = (ROOT / ".github/workflows/offline-bootcamp-ip-audit.yml").read_text(encoding="utf-8")
    assert 'git diff --name-only "${GITHUB_EVENT_BEFORE}" "${GITHUB_SHA}"' in workflow
    assert "^(data/bootcamp/|data/external_refs/)" in workflow
    assert "python scripts/run_ip_audit.py --skip-hub --tests-only" in workflow
    assert "GITHUB_EVENT_BEFORE: ${{ github.event.before }}" in workflow
    assert "workflow_dispatch:" in workflow
    assert "else\n            make audit-ip-offline\n          fi" in workflow
