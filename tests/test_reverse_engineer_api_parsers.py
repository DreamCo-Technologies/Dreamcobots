import pytest

from reverse_engineer.parsers.api import (
    parse_har,
    parse_openapi_json,
    parse_openapi_yaml,
)


@pytest.mark.parametrize(
    "payload",
    [
        '{"openapi":"3.0.0","info":[1]}',
        '{"openapi":"3.0.0","paths":{"/x":{"get":{"responses":[1]}}}}',
    ],
)
def test_openapi_wrong_container_types_are_rejected(payload):
    with pytest.raises(TypeError):
        parse_openapi_json(payload)


def test_har_non_list_entries_are_rejected():
    with pytest.raises(TypeError, match="entries must be a list"):
        parse_har('{"log":{"entries":"not a list"}}')


def test_yaml_non_string_mapping_key_is_rejected():
    with pytest.raises(ValueError, match="mapping keys must be strings"):
        parse_openapi_yaml("openapi: 3.0.0\npaths:\n  1: {}\n")
