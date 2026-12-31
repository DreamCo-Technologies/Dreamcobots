"""The offline component lab checks file syntax and never runs what it finds."""

import hashlib
import json

from tools.buddy_local_component_learning import empty, import_component_lab
from tools.offline_component_lab import capture_component_lab

REVISION = "a" * 40


def row(path, content, category="source", mode="100644"):
    blob = b"blob " + str(len(content)).encode() + b"\0" + content
    return {
        "path": path,
        "path_sha256": hashlib.sha256(path.encode()).hexdigest(),
        "category": category,
        "change_status": "M",
        "after_mode": mode,
        "after_git_object": hashlib.sha1(blob).hexdigest(),
    }


def capture(tmp_path, files):
    rows = []
    for path, content in files.items():
        (tmp_path / path).write_bytes(content)
        rows.append(row(path, content))
    return rows


def test_reports_syntax_results_without_running_code(tmp_path):
    marker = tmp_path / "ran"
    rows = capture(
        tmp_path,
        {
            "good.py": f"open({str(marker)!r}, 'w')\n".encode(),
            "bad.py": b"def broken(:\n",
            "bad.json": b'{"value": NaN}',
            "picture.png": b"not checked",
        },
    )
    lab = capture_component_lab(tmp_path, REVISION, rows)
    assert [item["static_status"] for item in lab["rows"]] == [
        "PASS",
        "FAIL",
        "FAIL",
        "UNTESTED",
    ]
    assert not marker.exists()
    assert {item["execution_status"] for item in lab["rows"]} == {"UNTESTED"}
    assert lab["production_ready"] is False


def test_changed_bytes_and_links_are_blocked(tmp_path):
    changed = row("changed.py", b"value = 1\n")
    (tmp_path / "changed.py").write_bytes(b"value = 2\n")
    (tmp_path / "real.py").write_bytes(b"value = 1\n")
    (tmp_path / "link.py").symlink_to(tmp_path / "real.py")
    linked = row("link.py", b"value = 1\n")
    lab = capture_component_lab(tmp_path, REVISION, [changed, linked])
    assert [item["static_check"] for item in lab["rows"]] == [
        "git_blob_mismatch",
        "path_not_regular",
    ]


def test_report_is_accepted_by_the_existing_importer(tmp_path):
    rows = capture(tmp_path, {"bad.py": b"def broken(:\n"})
    lab = capture_component_lab(tmp_path, REVISION, rows)
    raw = json.dumps(lab, sort_keys=True, separators=(",", ":")) + "\n"
    scope, repo = "b" * 64, "c" * 64
    ledger = empty(scope, repo)
    result = import_component_lab(
        ledger,
        lab,
        digest=hashlib.sha256(raw.encode()).hexdigest(),
        expected_revision=REVISION,
        scope=scope,
        repo=repo,
        authorized=True,
        rights_confirmed=True,
    )
    assert "bad.py" not in json.dumps(result)
