from pathlib import Path
import hashlib
import json

import pytest

from buddy_os.builders.vibe_engine import BuddyVibeEngine, VibeBuildRequest, DOMAINS


def test_all_domains_emit_blueprint_and_hash_evidence(tmp_path: Path):
    engine = BuddyVibeEngine(output_root=tmp_path)
    for domain in DOMAINS:
        result = engine.build(VibeBuildRequest(
            project_name=f"Demo {domain}",
            domain=domain,
            vibe_prompt="A modular local-first prototype",
            constraints=["open-source-tools-only"],
        ))
        root = Path(result.workspace_path)
        assert root.is_relative_to(tmp_path.resolve())
        assert "VIBE_BLUEPRINT.json" in result.files_created
        evidence = json.loads((root / "BUILD_EVIDENCE.json").read_text())
        assert len(result.evidence_sha256) == 64
        assert evidence["evidence_sha256"] == result.evidence_sha256
        for name, digest in evidence["files"].items():
            assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest
        assert result.verification_status == "SCAFFOLDED_NOT_EXTERNALLY_VERIFIED"


def test_rejects_unknown_domain(tmp_path: Path):
    with pytest.raises(ValueError):
        BuddyVibeEngine(tmp_path).build(
            VibeBuildRequest("Demo", "unknown", "prototype")
        )


def test_rejects_empty_prompt(tmp_path: Path):
    with pytest.raises(ValueError):
        BuddyVibeEngine(tmp_path).build(
            VibeBuildRequest("Demo", "software", " ")
        )


def test_project_name_cannot_escape_output_root(tmp_path: Path):
    with pytest.raises(ValueError):
        BuddyVibeEngine(tmp_path).build(
            VibeBuildRequest("../../escape", "software", "prototype")
        )
