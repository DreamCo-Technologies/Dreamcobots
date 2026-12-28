import json

from tools.buddy_connector_capability_audit import build_report, render_markdown


def test_connector_audit_reports_catalog_only_without_user_data(tmp_path):
    (tmp_path / "config").mkdir()
    connector = {
        "data_portability_profiles": [{
            "id": "sample", "label": "Sample Provider", "official_url": "https://example.test/export",
            "auth_method": "user_portal_handoff", "status": "user_action_required",
            "capabilities": ["official_export_portal"], "data_categories": ["profile"],
            "write_policy": "User downloads and uploads.",
        }]
    }
    vault = {"features": ["export", "import", "restore manifest"]}
    (tmp_path / "config/buddy-connector-registry.json").write_text(json.dumps(connector))
    (tmp_path / "config/buddy-portable-vault-program.json").write_text(json.dumps(vault))
    report = build_report(tmp_path)
    assert report["status"] == "CATALOGED_NOT_CONNECTED"
    assert report["user_data_accessed"] is False
    assert report["shared_training_enabled"] is False
    assert report["profiles"][0]["connection_verified"] is False
    assert "Export verified |" in render_markdown(report)


def test_connector_audit_blocks_duplicate_and_incomplete_profiles(tmp_path):
    (tmp_path / "config").mkdir()
    connector = {"data_portability_profiles": [
        {"id": "same", "label": "One", "official_url": "https://example.test", "auth_method": "portal",
         "status": "pending", "capabilities": ["export"], "data_categories": ["profile"], "write_policy": "user"},
        {"id": "same", "label": "Two", "official_url": "https://example.test", "auth_method": "portal",
         "status": "pending", "capabilities": ["export"], "data_categories": ["profile"], "write_policy": "user"},
    ]}
    vault = {"features": ["export", "import", "restore manifest"]}
    (tmp_path / "config/buddy-connector-registry.json").write_text(json.dumps(connector))
    (tmp_path / "config/buddy-portable-vault-program.json").write_text(json.dumps(vault))
    try:
        build_report(tmp_path)
    except ValueError as exc:
        assert "unique" in str(exc)
    else:
        raise AssertionError("duplicate provider IDs were accepted")
