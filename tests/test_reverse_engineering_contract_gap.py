"""Static clean-room evidence must not execute, disclose, or claim equivalence."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from reverse_engineer.contract_gap import MAX_BYTES, compare_contracts

OWNER = {"authorized": True, "target_kind": "user_owned"}


def compare(left, right, permission=OWNER):
    return compare_contracts(
        "reference.py", left, OWNER, "candidate.py", right, permission
    )


def test_static_contract_match_cannot_claim_runtime():
    result = compare("def run(a): return a", "def run(a): return 1")
    assert result["status"] == "static_match_unverified"
    assert result["sections"]["inputs"]["matched_count"] == 1
    assert not result["runtime_verified"]
    assert not result["production_ready"]


def test_changed_signatures_preserve_duplicates():
    result = compare(
        "def run(a): return a\ndef run(a): return a", "def run(a): return a"
    )
    assert result["status"] == "static_gap"
    assert result["sections"]["inputs"]["missing_count"] == 1
    result = compare("def run(a): return a", "def run(a,b): return a")
    assert result["sections"]["inputs"]["missing_count"] == 1
    assert result["sections"]["inputs"]["additional_count"] == 1


def test_no_structure_is_not_match():
    result = compare("x = 1", "x = 2")
    assert result["status"] == "no_contract_evidence"


def test_no_source_identifier_or_values_returned():
    result = compare(
        "def synthetic_private_marker(value): return value",
        "def other(value): return value",
    )
    assert "synthetic_private_marker" not in json.dumps(result)
    assert "other" not in json.dumps(result)
    assert compare("def run(a): return a", "def run(a): return a") == compare(
        "def run(a): return a", "def run(a): return a"
    )


@pytest.mark.parametrize(
    "permission",
    [
        {"target_kind": "user_owned", "authorized": False},
        {"target_kind": "public_api", "authorized": True},
        {"target_kind": "open_source", "authorized": True, "license_id": "UNKNOWN"},
        {**OWNER, "bypass_requested": True},
    ],
)
def test_permission_fail_closed(permission):
    with pytest.raises(PermissionError):
        compare("def run(a): return a", "def run(a): return a", permission)


def test_oversize_and_parser_error_are_safe():
    with pytest.raises(ValueError, match="bounded"):
        compare("x" * (MAX_BYTES + 1), "x = 2")
    with pytest.raises(ValueError, match="Static contract extraction failed") as exc:
        compare("def synthetic_private_marker(", "x = 2")
    assert "synthetic_private_marker" not in str(exc.value)


def test_cli_does_not_execute_source_and_requires_authorization(tmp_path):
    marker = tmp_path / "executed"
    left = tmp_path / "left.py"
    right = tmp_path / "right.py"
    left.write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).touch()\ndef run(a): return a\n"
    )
    right.write_text(left.read_text())
    cmd = [sys.executable, "-m", "reverse_engineer.contract_gap", str(left), str(right)]
    denied = subprocess.run(cmd, text=True, capture_output=True, check=False)
    assert denied.returncode != 0
    allowed = subprocess.run(
        cmd + ["--authorized-user-owned"], text=True, capture_output=True, check=True
    )
    assert json.loads(allowed.stdout)["status"] == "static_match_unverified"
    assert not marker.exists()
    right.unlink()
    right.symlink_to(left)
    blocked = subprocess.run(
        cmd + ["--authorized-user-owned"], text=True, capture_output=True, check=False
    )
    assert blocked.returncode != 0
    assert not marker.exists()


def test_actual_repository_owned_self_contract():
    source = (
        Path(__file__).resolve().parents[1] / "reverse_engineer/service.py"
    ).read_text()
    report = compare(source, source)
    assert report["status"] == "static_match_unverified"
    assert report["sections"]["inputs"]["reference_count"] >= 1
    assert report["sections"]["inputs"]["missing_count"] == 0


def test_redacted_artifacts_and_large_contract_lists_fail_closed():
    fixture = "aws_secret_access_key = " + repr("SYNTHETIC_TEST_FIXTURE") + "\n"
    with pytest.raises(ValueError, match="Redaction was required") as exc:
        compare(fixture, "x = 1")
    assert "SYNTHETIC_TEST_FIXTURE" not in str(exc.value)
    over = "\n".join(f"def item_{index}(): return 1" for index in range(2049))
    with pytest.raises(ValueError, match="item limit"):
        compare(over, "x = 1")
