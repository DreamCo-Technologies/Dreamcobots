import json

import pytest

from reverse_engineer.parsers.api import parse_har, parse_openapi_json


def test_openapi_json_rejects_non_object_documents_and_metadata_types():
    with pytest.raises(ValueError, match="OpenAPI JSON document"):
        parse_openapi_json("[]")
    with pytest.raises(ValueError, match="Not an OpenAPI JSON document"):
        parse_openapi_json("{}")
    with pytest.raises(TypeError, match="OpenAPI info and paths"):
        parse_openapi_json(json.dumps({"openapi": "3.1.0", "info": [], "paths": {}}))
    with pytest.raises(TypeError, match="Invalid OpenAPI operation metadata"):
        parse_openapi_json(
            json.dumps(
                {
                    "openapi": "3.1.0",
                    "paths": {
                        "/items": {
                            "get": {
                                "parameters": "not-a-list",
                                "responses": {},
                            }
                        }
                    },
                }
            )
        )
    with pytest.raises(TypeError, match="Invalid OpenAPI operation metadata"):
        parse_openapi_json(
            json.dumps(
                {
                    "openapi": "3.1.0",
                    "paths": {
                        "/items": {
                            "get": {
                                "parameters": [],
                                "responses": [],
                            }
                        }
                    },
                }
            )
        )


def test_har_rejects_wrong_document_log_and_entries_types():
    with pytest.raises(TypeError, match="HAR document"):
        parse_har("[]")
    with pytest.raises(TypeError, match="HAR log"):
        parse_har(json.dumps({"log": []}))
    with pytest.raises(TypeError, match="HAR log entries"):
        parse_har(json.dumps({"log": {"entries": {}}}))
