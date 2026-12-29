"""Regression contracts for the reverse-engineering code, API, and Tree-sitter parsers."""
from __future__ import annotations

import builtins
import json

import pytest

from reverse_engineer.parsers.api import parse_har, parse_openapi_json
from reverse_engineer.parsers.code import parse_python
from reverse_engineer.parsers.treesitter import parse_tree_sitter


@pytest.mark.parametrize("document", [[], {"log": []}, {"log": {"entries": {}}}])
def test_har_with_wrong_types_raises_type_error(document):
    if document == {"log": []}:
        document = {"log": ["not", "an", "object"]}
    if document == {"log": {"entries": {}}}:
        document = {"log": {"entries": {"not": "a list"}}}
    with pytest.raises(TypeError):
        parse_har(json.dumps(document))


def test_openapi_with_wrong_types_raises_type_error():
    with pytest.raises(TypeError):
        parse_openapi_json(json.dumps({"openapi": "3.1.0", "info": ["bad"], "paths": {}}))


def test_python_facts_describe_structure_without_source_text():
    source = "import os\nclass A:\n    async def run(self, x) -> int:\n        if x:\n            return 1\n"
    result = parse_python(source)
    function = result["facts"]["functions"][0]
    assert (function["name"], function["kind"], function["parameters"]) == ("run", "async", ["self", "x"])
    assert function["returns_annotation_present"] is True
    assert result["facts"]["dependencies"] == ["os"]
    assert result["facts"]["control_flow"][0]["control_constructs"] == ["If"]
    assert source not in json.dumps(result)


def test_missing_tree_sitter_names_the_requirements_file(monkeypatch):
    real_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name == "tree_sitter_language_pack":
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)
    with pytest.raises(RuntimeError, match="requirements-reverse-engineer.txt"):
        parse_tree_sitter("fn main() {}", "rust")
