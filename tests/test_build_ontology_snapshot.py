"""The ontology snapshot must keep supplemental bots apart from canonical ones."""

from __future__ import annotations

import json

from tools import build_ontology_snapshot as snapshot


def test_supplemental_bots_are_counted_and_labelled_separately(tmp_path, monkeypatch):
    unified = tmp_path / "unified.json"
    unified.write_text(
        json.dumps(
            {
                "canonical_bots": [
                    {
                        "slug": "alpha",
                        "display_name": "Alpha",
                        "division": "DreamLegal",
                        "status": "approved",
                        "capabilities": ["draft"],
                    }
                ],
                "supplemental_bots": [
                    {
                        "slug": "beta",
                        "display_name": "Beta",
                        "division": "DreamFood",
                        "capabilities": ["plan"],
                    }
                ],
            }
        )
    )
    monkeypatch.setattr(snapshot, "ROOT", tmp_path)
    monkeypatch.setattr(snapshot, "UNIFIED", unified)
    monkeypatch.setattr(snapshot, "OUT", tmp_path / "out" / "snapshot.json")
    for name in ("WORK", "GAPS", "CONN"):
        monkeypatch.setattr(snapshot, name, tmp_path / f"missing-{name}.json")

    assert snapshot.main() == 0

    payload = json.loads(snapshot.OUT.read_text())
    assert payload["bot_cohort_counts"] == {"canonical": 1, "supplemental": 1}
    bots = {row["id"]: row for row in payload["objects"] if row["type"] == "Bot"}
    assert bots["bot:alpha"]["state"] == "approved"
    assert bots["bot:beta"]["state"] == "supplemental_sandbox_only"
    assert bots["bot:beta"]["production_verified"] is False
    ids = {row["id"] for row in payload["objects"]}
    assert {link[end] for link in payload["links"] for end in ("from", "to")} <= ids
    assert payload["object_count"] == len(payload["objects"])
