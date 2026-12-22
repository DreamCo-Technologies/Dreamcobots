"""Focused regression coverage for reverse-engineering intake and API parsers."""

import json

import pytest

from reverse_engineer.intake.router import detect_artifact, route_artifact
from reverse_engineer.parsers.api import (
    parse_har,
    parse_openapi_json,
    parse_openapi_yaml,
)


def test_intake_routes_openapi_json_and_har_by_content_without_retaining_unknown_text():
    openapi = json.dumps(
        {"openapi": "3.1.0", "info": {"title": "Inventory"}, "paths": {}}
    )
    har = json.dumps({"log": {"entries": []}})
    assert detect_artifact("contract.json", openapi) == "openapi_json"
    assert detect_artifact("capture.json", har) == "json"
    assert route_artifact("contract.json", openapi)["artifact_type"] == "openapi_json"
    assert detect_artifact("unknown.bin", "not-json") == "unknown"


def test_openapi_json_rejects_non_mapping_info_and_paths():
    with pytest.raises(TypeError, match="info and paths must be mappings"):
        parse_openapi_json(
            json.dumps({"openapi": "3.1.0", "info": [], "paths": {}})
        )
    with pytest.raises(TypeError, match="info and paths must be mappings"):
        parse_openapi_json(
            json.dumps({"openapi": "3.1.0", "info": {}, "paths": []})
        )


@pytest.mark.parametrize(
    "operation",
    [
        {"parameters": {}, "responses": {}},
        {"parameters": [], "responses": []},
    ],
)
def test_openapi_json_rejects_invalid_operation_metadata(operation):
    document = {"openapi": "3.1.0", "paths": {"/items": {"get": operation}}}
    with pytest.raises(TypeError, match="operation metadata"):
        parse_openapi_json(json.dumps(document))


def test_openapi_yaml_rejects_duplicate_and_non_string_mapping_keys():
    duplicate = "openapi: 3.1.0\nopenapi: 3.0.0\npaths: {}\n"
    with pytest.raises(ValueError, match="Duplicate OpenAPI YAML mapping key"):
        parse_openapi_yaml(duplicate)

    non_string_key = "openapi: 3.1.0\npaths:\n  7: {}\n"
    with pytest.raises(ValueError, match="Invalid or unsafe OpenAPI YAML"):
        parse_openapi_yaml(non_string_key)


def test_har_rejects_wrong_top_level_and_log_shapes():
    with pytest.raises(TypeError, match="HAR document must be an object"):
        parse_har("[]")
    with pytest.raises(TypeError, match="HAR log must be an object"):
        parse_har(json.dumps({"log": []}))
    with pytest.raises(TypeError, match="HAR log entries must be a list"):
        parse_har(json.dumps({"log": {"entries": {}}}))


def test_har_discards_query_values_and_aggregates_endpoint_metadata():
    payload = {
        "log": {
            "entries": [
                {
                    "request": {
                        "method": "GET",
                        "url": "https://api.example.test/items?token=private",
                    },
                    "response": {"status": 200},
                },
                {
                    "request": {
                        "method": "GET",
                        "url": "https://api.example.test/items?token=other",
                    },
                    "response": {"status": 304},
                },
            ]
        }
    }
    parsed = parse_har(json.dumps(payload))
    serialized = json.dumps(parsed["facts"])
    assert "private" not in serialized
    assert "other" not in serialized
    assert parsed["facts"]["endpoints"][0]["path"] == "/items"
    assert parsed["facts"]["endpoints"][0]["status_codes"] == [200, 304]
