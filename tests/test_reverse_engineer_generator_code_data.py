import json

from reverse_engineer.clean_room_gen.generator import build_generation_request
from reverse_engineer.parsers.code import parse_python
from reverse_engineer.parsers.data import parse_csv, parse_json_data


def test_generator_excludes_provenance_and_keeps_review_boundary():
    blueprint = {
        "provenance": {"private": "opaque marker"},
        "clean_room_constraints": {"source_code_available_to_generator": False},
    }
    request = build_generation_request(blueprint)
    assert "opaque marker" not in request
    assert "Do not claim equivalence without evidence" in request


def test_python_parser_never_emits_string_literals():
    facts = parse_python("def sample(a):\n    return 'opaque marker'\n")
    assert facts["facts"]["functions"][0]["parameters"] == ["a"]
    assert "opaque marker" not in json.dumps(facts)


def test_data_parser_tracks_null_without_revealing_row_values():
    for parsed in (
        parse_csv("name,age\nopaque marker,\n"),
        parse_json_data('[{"name":"opaque marker","age":null}]'),
    ):
        assert "opaque marker" not in json.dumps(parsed)
        assert (
            next(c for c in parsed["facts"]["columns"] if c["name"] == "age")[
                "null_count"
            ]
            == 1
        )
