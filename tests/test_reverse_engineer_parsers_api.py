import json

import pytest

from reverse_engineer.parsers.api import parse_har, parse_openapi_json


def test_openapi_parser_extracts_endpoint_metadata_without_source_payloads():
    parsed = parse_openapi_json(
        json.dumps(
            {
                "openapi": "3.1.0",
                "info": {"title": "Inventory API"},
                "paths": {
                    "/items": {
                        "get": {
                            "operationId": "listItems",
                            "parameters": [
                                {"name": "limit", "in": "query", "required": False}
                            ],
                            "responses": {"200": {}},
                        }
                    }
                },
            }
        )
    )
    endpoint = parsed["facts"]["endpoints"][0]
    assert parsed["facts"]["title"] == "Inventory API"
    assert endpoint["method"] == "GET"
    assert endpoint["operation_id"] == "listItems"
    assert endpoint["parameters"] == [
        {"name": "limit", "in": "query", "required": False}
    ]
    assert endpoint["response_codes"] == ["200"]
    assert parsed["facts"]["source_text_retained"] is False


def test_openapi_parser_rejects_invalid_document_and_metadata_types():
    with pytest.raises(ValueError, match="Not an OpenAPI JSON document"):
        parse_openapi_json('{"title":"not openapi"}')
    with pytest.raises(TypeError, match="OpenAPI info and paths"):
        parse_openapi_json(
            json.dumps({"openapi": "3.1.0", "info": [], "paths": {}})
        )
    with pytest.raises(TypeError, match="Invalid OpenAPI operation metadata"):
        parse_openapi_json(
            json.dumps(
                {
                    "openapi": "3.1.0",
                    "paths": {
                        "/items": {
                            "get": {"parameters": "invalid", "responses": {}}
                        }
                    },
                }
            )
        )


def test_har_parser_discards_query_values_and_response_bodies():
    parsed = parse_har(
        json.dumps(
            {
                "log": {
                    "entries": [
                        {
                            "request": {
                                "method": "GET",
                                "url": "https://example.test/items?token=synthetic-secret",
                            },
                            "response": {
                                "status": 200,
                                "content": {"text": "private response body"},
                            },
                        }
                    ]
                }
            }
        )
    )
    facts = json.dumps(parsed["facts"])
    assert "synthetic-secret" not in facts
    assert "private response body" not in facts
    assert parsed["facts"]["endpoints"][0]["path"] == "/items"
    assert parsed["facts"]["endpoints"][0]["status_codes"] == [200]


def test_har_parser_rejects_invalid_container_types():
    with pytest.raises(TypeError, match="HAR document"):
        parse_har("[]")
    with pytest.raises(TypeError, match="HAR log"):
        parse_har('{"log":[]}')
    with pytest.raises(TypeError, match="HAR log entries"):
        parse_har('{"log":{"entries":{}}}')
