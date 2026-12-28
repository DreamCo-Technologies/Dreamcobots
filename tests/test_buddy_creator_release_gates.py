import json
from pathlib import Path


def test_creator_release_flags_default_closed_and_require_evidence():
    config = json.loads(Path("config/buddy-creator-release-gates.json").read_text())
    assert config["feature_flags"]["PUBLIC_CREATOR_ONBOARDING"]["default"] == "false"
    assert config["feature_flags"]["COMMERCIAL_LICENSING_ENABLED"]["default"] == "false"
    assert config["status"] == "BLOCKED_PENDING_VERIFIED_EVIDENCE"
    assert len(config["required_evidence"]) >= 8
    assert all(item["status"] == "NOT_VERIFIED" for item in config["required_evidence"])
