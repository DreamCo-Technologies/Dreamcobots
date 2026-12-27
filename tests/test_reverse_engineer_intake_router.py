import json

from reverse_engineer.intake.router import detect_artifact, route_artifact


def test_intake_router_detects_openapi_and_nested_har_before_generic_json():
    openapi = json.dumps({"openapi": "3.1.0", "paths": {}})
    har = json.dumps({"log": {"entries": []}})

    assert detect_artifact("api.json", openapi) == "openapi_json"
    assert detect_artifact("capture.json", har) == "har"
    assert route_artifact("capture.json", har)["artifact_type"] == "har"


def test_intake_router_does_not_misclassify_root_entries_as_har():
    root_entries = json.dumps({"entries": []})
    generic = json.dumps({"items": []})

    assert detect_artifact("capture.json", root_entries) == "json"
    assert detect_artifact("data.json", generic) == "json"


def test_intake_router_preserves_extension_fallback_for_invalid_json():
    assert detect_artifact("capture.har", "{not-json") == "har"
    assert detect_artifact("data.json", "{not-json") == "json"
