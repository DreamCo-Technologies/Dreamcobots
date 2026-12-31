from __future__ import annotations

import json

import pytest

from reverse_engineer.parsers.api import parse_har, parse_openapi_json


@pytest.mark.parametrize(
    "document",
    [
        {"openapi": "3.1.0", "info": [], "paths": {}},
        {"openapi": "3.1.0", "info": {}, "paths": []},
    ],
)
def test_openapi_json_rejects_wrong_container_types(document):
    with pytest.raises(TypeError, match="OpenAPI info and paths must be mappings"):
        parse_openapi_json(json.dumps(document))


@pytest.mark.parametrize(
    "document",
    [
        [],
        {"log": []},
        {"log": {"entries": {}}},
    ],
)
def test_har_rejects_wrong_container_types(document):
    with pytest.raises(TypeError):
        parse_har(json.dumps(document))
