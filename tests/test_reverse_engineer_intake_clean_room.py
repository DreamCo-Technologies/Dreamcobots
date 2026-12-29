from __future__ import annotations

import json

import pytest

from reverse_engineer.clean_room_gen.generator import build_generation_request, generate_python_scaffold
from reverse_engineer.intake.router import detect_artifact


@pytest.mark.parametrize(
    ("document", "expected"),
    [
        ({"openapi": "3.1.0"}, "openapi_json"),
        ({"swagger": "2.0"}, "openapi_json"),
        ({"log": {"entries": []}}, "har"),
        ({"plain": True}, "json"),
    ],
)
def test_json_exports_are_identified_by_content(document, expected):
    assert detect_artifact("export.json", json.dumps(document)) == expected


def test_malformed_json_keeps_its_extension_type():
    assert detect_artifact("export.json", "{broken") == "json"
    assert detect_artifact("notes.bin", "{broken") == "unknown"


def test_clean_room_request_requires_source_isolation_and_drops_provenance():
    with pytest.raises(ValueError):
        build_generation_request({"clean_room_constraints": {"source_code_available_to_generator": True}})
    request = build_generation_request(
        {"clean_room_constraints": {"source_code_available_to_generator": False}, "provenance": "origin-marker"}
    )
    assert "origin-marker" not in request


def test_generated_scaffold_is_valid_python():
    files = generate_python_scaffold({"system_name": "Demo App", "inputs": [{"name": "Create Order"}]})
    assert "def create_order(self, payload: dict)" in files["demo_app/service.py"]
    for name, text in files.items():
        compile(text, name, "exec")
