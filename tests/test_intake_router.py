import json

from reverse_engineer.intake.router import detect_artifact


def test_openapi_json_and_har_json_are_detected_before_generic_json_fallback():
    openapi = json.dumps({"openapi": "3.0.0", "paths": {}})
    har = json.dumps({"log": {"entries": []}})
    generic_json = json.dumps({"items": []})

    assert detect_artifact("spec.json", openapi) == "openapi_json"
    assert detect_artifact("trace.json", har) == "har"
    assert detect_artifact("trace.har", har) == "har"
    assert detect_artifact("broken.har", "{") == "har"
    assert detect_artifact("data.json", generic_json) == "json"
