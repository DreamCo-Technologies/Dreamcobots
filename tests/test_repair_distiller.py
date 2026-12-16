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
        "pytest_exit_code": 0,
    }


def test_distills_only_verified_nonempty_test_runs(tmp_path: Path) -> None:
    output = tmp_path / "lessons.jsonl"
    record = distill_verified_repair(**_kwargs(output))
    assert record["verification"]["collected_tests"] == 17
    assert record["training_status"] == "VERIFIED_REPAIR_CANDIDATE_NOT_YET_TRAINED"
    assert record["rights_status"] == "REVIEW_REQUIRED_BEFORE_MODEL_TRAINING"
    assert len(record["provenance"]["patch_sha256"]) == 64
    assert len(output.read_text(encoding="utf-8").splitlines()) == 1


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


def test_rejects_secret_bearing_training_sample(tmp_path: Path) -> None:
    values = _kwargs(tmp_path / "lessons.jsonl")
    values["failure_traceback"] = "API_KEY=super-secret-value"
    with pytest.raises(ValueError, match="secret"):
        distill_verified_repair(**values)



def test_rejects_multiline_private_key_and_fine_grained_github_token(tmp_path: Path) -> None:
    for secret in (
        "-----BEGIN PRIVATE KEY-----\\nFAKE-PRIVATE-KEY-MATERIAL\\n-----END PRIVATE KEY-----",
        "github_pat_abcdefghijklmnopqrstuvwxyz0123456789",
    ):
        values = _kwargs(tmp_path / "lessons.jsonl")
        values["failure_traceback"] = secret
        with pytest.raises(ValueError, match="secret"):
            distill_verified_repair(**values)

def test_rejects_truncated_patch_evidence(tmp_path: Path) -> None:
    values = _kwargs(tmp_path / "lessons.jsonl")
    values["verified_patch"] = "x" * 16001
    with pytest.raises(ValueError, match="16 KB"):
        distill_verified_repair(**values)
