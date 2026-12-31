"""The published directive status must stay compact and detect stale copies."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import generate_master_directive_status as status


def test_status_is_written_compactly_and_checked(tmp_path, monkeypatch):
    output = tmp_path / "status.json"
    payload = {"items": [{"status": "open", "title": "One"}]}
    monkeypatch.setattr(status, "ROOT", tmp_path)
    monkeypatch.setattr(status, "OUT", output)
    monkeypatch.setattr(status, "build", lambda: payload)

    monkeypatch.setattr(sys, "argv", ["status", "--check"])
    assert status.main() == 1

    monkeypatch.setattr(sys, "argv", ["status"])
    assert status.main() == 0
    assert output.read_text() == json.dumps(payload, separators=(",", ":")) + "\n"

    monkeypatch.setattr(sys, "argv", ["status", "--check"])
    assert status.main() == 0


def test_stage_groups_name_the_file_they_came_from(tmp_path, monkeypatch):
    root_name = min(status.STAGE_ROOTS)
    key = min(status.STAGE_KEYS)
    files = []
    for name in ("a", "b"):
        path = tmp_path / root_name / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"nested": {key: [name]}}))
        files.append(path)
    monkeypatch.setattr(status, "ROOT", tmp_path)
    monkeypatch.setattr(status, "tracked_files", lambda: files)

    groups = status.structured_stage_plan()["groups"]

    assert [(row["source"], row["stages"]) for row in groups] == [
        (f"{root_name}/a.json", ["a"]),
        (f"{root_name}/b.json", ["b"]),
    ]
