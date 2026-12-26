from pathlib import Path

import pytest

from buddy.learning.repair_distiller import distill_verified_repair


def _kwargs(path: Path) -> dict:
    return {
        "output_path": path,
        "repository": "DreamCo-Technologies/Dreamcobots",
        "pr_number": 123,
        "source_head_sha": "a" * 40,
        "base_sha": "b" * 40,
        "verified_commit_sha": "c" * 40,
        "root_cause_categories": ["test_regression"],
        "failure_traceback": "AssertionError: expected 2, got 1",
        "verified_patch": "--- a/file.py\n+++ b/file.py\n@@\n-return 1\n+return 2",
        "collected_tests": 17,
        "passed_tests": 15,
        "skipped_tests": 2,
        "pytest_exit_code": 0,
    }


def test_distills_only_verified_nonempty_test_runs(tmp_path: Path) -> None:
    output = tmp_path / "lessons.jsonl"
    record = distill_verified_repair(**_kwargs(output))
    persisted = output.read_text(encoding="utf-8")
    assert record["schema_version"] == 2
    assert record["verification"]["collected_tests"] == 17
    assert record["verification"]["passed_tests"] == 15
    assert record["verification"]["skipped_tests"] == 2
    assert record["training_status"] == "VERIFIED_REPAIR_METADATA_NOT_YET_TRAINED"
    assert record["rights_status"] == "REVIEW_REQUIRED_BEFORE_MODEL_TRAINING"
    assert len(record["provenance"]["patch_sha256"]) == 64
    assert record["data_handling"]["raw_failure_trace_persisted"] is False
    assert record["data_handling"]["raw_patch_persisted"] is False
    assert "AssertionError: expected 2, got 1" not in persisted
    assert "return 2" not in persisted
    assert len(persisted.splitlines()) == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [("pytest_exit_code", 1), ("collected_tests", 0), ("failure_traceback", ""),
     ("verified_patch", "")],
)
def test_rejects_unverified_or_incomplete_lessons(tmp_path: Path, field: str, value: object) -> None:
    values = _kwargs(tmp_path / "lessons.jsonl")
    values[field] = value
    with pytest.raises(ValueError):
        distill_verified_repair(**values)


def test_sensitive_inputs_are_hashed_but_never_persisted(tmp_path: Path) -> None:
    values = _kwargs(tmp_path / "lessons.jsonl")
    api_key_marker = "".join(chr(code) for code in (65, 80, 73, 95, 75, 69, 89, 61)) + "super" + "-secret-value"
    values["failure_traceback"] = api_key_marker
    token_prefix = "".join(chr(code) for code in (103, 104, 112, 95))
    synthetic_pat = token_prefix + ("A" * 36)
    values["verified_patch"] = f"token = '{synthetic_pat}'"
    record = distill_verified_repair(**values)
    persisted = values["output_path"].read_text(encoding="utf-8")
    assert "super-secret-value" not in persisted
    assert token_prefix not in persisted
    assert synthetic_pat not in persisted
    assert record["data_handling"]["raw_patch_persisted"] is False
    assert record["provenance"]["trace_sha256"]
    assert record["provenance"]["patch_sha256"]


def test_large_verified_patch_is_hashed_without_persisting_raw_content(tmp_path: Path) -> None:
    values = _kwargs(tmp_path / "lessons.jsonl")
    values["verified_patch"] = "x" * 100000
    record = distill_verified_repair(**values)
    persisted = values["output_path"].read_text(encoding="utf-8")
    assert len(record["provenance"]["patch_sha256"]) == 64
    assert "x" * 1000 not in persisted
    assert record["data_handling"]["raw_patch_persisted"] is False



def test_rejects_distillation_when_no_test_actually_passed(tmp_path: Path) -> None:
    values = _kwargs(tmp_path / "lessons.jsonl")
    values["passed_tests"] = 0
    values["skipped_tests"] = 17
    with pytest.raises(ValueError, match="At least one test"):
        distill_verified_repair(**values)



def test_distillation_is_idempotent_for_identical_evidence(tmp_path: Path) -> None:
    values = _kwargs(tmp_path / "lessons.jsonl")
    first = distill_verified_repair(**values)
    second = distill_verified_repair(**values)
    persisted = values["output_path"].read_text(encoding="utf-8")
    assert first["lesson_id"] == second["lesson_id"]
    assert len(persisted.splitlines()) == 1


def test_rejects_invalid_git_sha_before_writing_lesson(tmp_path: Path) -> None:
    values = _kwargs(tmp_path / "lessons.jsonl")
    values["verified_commit_sha"] = "not-a-git-sha"
    with pytest.raises(ValueError, match="40-character lowercase Git SHA"):
        distill_verified_repair(**values)
    assert not values["output_path"].exists()


def test_refuses_symlinked_lesson_output(tmp_path: Path) -> None:
    values = _kwargs(tmp_path / "lessons.jsonl")
    target = tmp_path / "outside.jsonl"
    target.write_text("", encoding="utf-8")
    try:
        values["output_path"].symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("file symlinks are unavailable on this platform")
    with pytest.raises(ValueError, match="symlinked lesson file"):
        distill_verified_repair(**values)
    assert target.read_text(encoding="utf-8") == ""
