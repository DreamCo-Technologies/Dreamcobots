from reverse_engineer.intake.router import detect_artifact, route_artifact


def test_router_detects_supported_source_extensions_and_json_formats():
    assert detect_artifact("service.py", "def run(): pass") == "python_source"
    assert detect_artifact("client.ts", "export const value = 1") == "typescript_source"
    assert (
        detect_artifact("openapi.json", '{"openapi":"3.1.0","paths":{}}')
        == "openapi_json"
    )
    assert (
        detect_artifact("capture.json", '{"log":{"entries":[]}}')
        == "json"
    )
    assert detect_artifact("capture.har", '{"log":{"entries":[]}}') == "har"
    assert detect_artifact("unknown.bin", "not json") == "unknown"


def test_router_returns_only_basename_and_preserves_explicit_permission():
    permission = {"authorized": True, "target_kind": "user_owned"}
    routed = route_artifact("nested/path/service.py", "def run(): pass", permission)
    assert routed == {
        "artifact_type": "python_source",
        "filename": "service.py",
        "content": "def run(): pass",
        "permission": permission,
    }
