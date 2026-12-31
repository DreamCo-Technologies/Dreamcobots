from reverse_engineer.intake.router import detect_artifact, route_artifact


def test_openapi_and_har_content_precede_generic_json_extension():
    assert (
        detect_artifact("export.JSON", '{"swagger":"2.0","paths":{}}') == "openapi_json"
    )
    assert detect_artifact("export.JSON", '{"log":{"entries":[]}}') == "har"
    assert detect_artifact("export.JSON", '{"log":{"entries_count":0}}') == "json"


def test_intake_routing_preserves_permission_without_fetching():
    item = route_artifact("../api.json", '{"openapi":"3.1.0"}', {"authorized": False})
    assert item["artifact_type"] == "openapi_json"
    assert item["filename"] == "api.json"
    assert item["permission"] == {"authorized": False}
