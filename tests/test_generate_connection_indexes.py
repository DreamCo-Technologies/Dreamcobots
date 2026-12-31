"""The refreshed public repository snapshot must stay compact and complete."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import generate_connection_indexes as indexes


def test_refresh_writes_compact_snapshot_for_every_configured_repository(
    tmp_path, monkeypatch
):
    config = {"schema": "test.v1", "repositories": [{"name": "o/a"}, {"name": "o/b"}]}
    (tmp_path / "config").mkdir()
    (tmp_path / "website/data").mkdir(parents=True)
    (tmp_path / "config/repository-connections.json").write_text(json.dumps(config))
    (tmp_path / "config/conversation-index.json").write_text("{}\n")
    monkeypatch.setattr(indexes, "ROOT", tmp_path)
    monkeypatch.setattr(indexes, "collect", lambda repo: {**repo, "files": []})
    monkeypatch.setattr(sys, "argv", ["indexes", "--refresh-repositories"])

    indexes.main()

    text = (tmp_path / "website/data/repository-connections.json").read_text()
    payload = json.loads(text)
    assert [row["name"] for row in payload["repositories"]] == ["o/a", "o/b"]
    assert text == json.dumps(payload, separators=(",", ":")) + "\n"
