import sys
import types
from io import StringIO
from types import SimpleNamespace

import pytest

from reverse_engineer.clean_room_gen.generator import (
    build_generation_request,
    generate_python_scaffold,
)
from reverse_engineer.parsers import treesitter
from reverse_engineer.parsers.code import parse_python
from reverse_engineer.parsers.data import parse_csv, parse_json_data
from reverse_engineer.parsers.treesitter import parse_tree_sitter
from reverse_engineer.policy_gate import PolicyGate
from reverse_engineer.service import analyze
from reverse_engineer.spec_builder.builder import build_blueprint
from scripts.re_inspect import discover_sources, inspect_file

OWNER = {"authorized": True, "target_kind": "user_owned"}


def test_reverse_engineer_generator_code_data_policy_service_and_builder_contracts():
    parsed = parse_python("def add(left, right): return left + right")
    assert parsed["facts"]["functions"][0]["name"] == "add"

    csv_result = parse_csv("id,name\n1,Alice\n2,Bob\n")
    assert csv_result["facts"]["row_count"] == 2
    json_result = parse_json_data('[{"id":1},{"id":2}]')
    assert json_result["facts"]["row_count"] == 2

    gate = PolicyGate().authorize_and_scrub("api_key=fixture-secret", OWNER)
    assert gate.allowed is True
    assert "fixture-secret" not in gate.sanitized_content
    assert not PolicyGate().authorize_and_scrub("source", {}).allowed

    blueprint = build_blueprint(parsed, "Adder")
    assert (
        blueprint["clean_room_constraints"]["source_code_available_to_generator"]
        is False
    )
    request = build_generation_request(blueprint)
    assert "wholly original implementation" in request
    scaffold = generate_python_scaffold(
        {**blueprint, "system_name": "Demo", "inputs": [{"name": "save_item"}]}
    )
    assert "demo/service.py" in scaffold
    service_result = analyze(
        "sample.py",
        "def add(left, right): return left + right",
        OWNER,
        "Adder",
    )
    assert (
        service_result["schema_version"] == "dreamco.reverse_engineering.blueprint.v1"
    )


def test_tree_sitter_adapter_and_safe_inspector_contracts(monkeypatch, tmp_path):
    class Node:
        def __init__(self):
            self.type = "program"
            self.has_error = False
            self.children = []
            self.named_children = []
            self.start_point = SimpleNamespace(row=0)

        def child_by_field_name(self, _name):
            return None

    class Parser:
        def parse(self, _source):
            return SimpleNamespace(root_node=Node())

    fake_package = types.ModuleType("tree_sitter_language_pack")
    fake_package.get_parser = lambda _language: Parser()
    monkeypatch.setitem(sys.modules, "tree_sitter_language_pack", fake_package)
    monkeypatch.setattr(treesitter, "version", lambda _name: "0.0.0")
    with pytest.raises(RuntimeError, match="pinned offline parser"):
        parse_tree_sitter("function add() {}", "javascript")
    monkeypatch.setattr(
        treesitter, "version", lambda _name: treesitter.OFFLINE_LANGUAGE_PACK_VERSION
    )

    parsed = parse_tree_sitter("function add() {}", "javascript")
    assert parsed["facts"]["language"] == "javascript"
    assert parsed["facts"]["source_text_retained"] is False

    root = tmp_path / "source"
    root.mkdir()
    source = root / "sample.py"
    source.write_text(
        "def add(left, right): return left + right\n",
        encoding="utf-8",
    )
    ast_output = StringIO()
    bytecode_output = StringIO()
    manifest = inspect_file(source, root, ast_output, bytecode_output)

    assert manifest["path"] == "sample.py"
    assert len(manifest["sha256"]) == 64
    assert "add" in bytecode_output.getvalue()
    assert discover_sources(root) == [source]
