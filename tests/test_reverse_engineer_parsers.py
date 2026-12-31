"""Regression contracts for the reverse-engineering code, API, and Tree-sitter parsers."""

from __future__ import annotations

import builtins
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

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


@pytest.mark.parametrize("document", [{"log": []}, {"log": {"entries": {}}}])
def test_har_with_empty_wrong_types_raises_type_error(document):
    with pytest.raises(TypeError):
        parse_har(json.dumps(document))


@pytest.mark.parametrize("field", [{"info": []}, {"paths": []}])
def test_openapi_with_empty_wrong_types_raises_type_error(field):
    with pytest.raises(TypeError):
        parse_openapi_json(json.dumps({"openapi": "3.1.0", **field}))


def test_null_containers_are_treated_as_missing():
    openapi = {"openapi": "3.1.0", "info": None, "paths": None}
    assert parse_openapi_json(json.dumps(openapi))["artifact_type"] == "api"
    har = {"log": {"entries": None}}
    assert parse_har(json.dumps(har))["artifact_type"] == "api"


def test_openapi_with_wrong_types_raises_type_error():
    with pytest.raises(TypeError):
        parse_openapi_json(
            json.dumps({"openapi": "3.1.0", "info": ["bad"], "paths": {}})
        )


def test_python_facts_describe_structure_without_source_text():
    source = "import os\nclass A:\n    async def run(self, x) -> int:\n        if x:\n            return 1\n"
    result = parse_python(source)
    function = result["facts"]["functions"][0]
    assert (function["name"], function["kind"], function["parameters"]) == (
        "run",
        "async",
        ["self", "x"],
    )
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


def test_lazy_download_pack_is_rejected_before_import(monkeypatch):
    from reverse_engineer.parsers import treesitter

    monkeypatch.setattr(treesitter, "version", lambda _: "1.29.0")
    real_import = builtins.__import__

    def blocked(name, *args, **kwargs):
        if name == "tree_sitter_language_pack":
            pytest.fail("unsupported pack was imported before offline version check")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked)
    with pytest.raises(
        RuntimeError, match="runtime grammar downloads are not permitted"
    ):
        treesitter.parse_tree_sitter("fn run() {}", "rust")


def test_prebundled_grammars_parse_all_supported_languages_without_network(tmp_path):
    # The optional base install may omit parsers, but canonical parser CI installs
    # requirements-reverse-engineer.txt and must run the real grammars.
    pytest.importorskip("tree_sitter_language_pack")
    cache = tmp_path / "empty-cache"
    cache.mkdir()
    script = textwrap.dedent(
        """
        import sys
        from pathlib import Path

        def deny_network(event, args):
            if event.startswith("socket."):
                raise RuntimeError("Network access during grammar proof")

        sys.addaudithook(deny_network)
        from reverse_engineer.parsers.treesitter import parse_tree_sitter

        fixtures = {
            "javascript": "function run(n) { return n; }",
            "typescript": "function run(n: number): number { return n; }",
            "java": "class Engine { int run(int n) { return n; } }",
            "go": "package main\\nfunc run(n int) int { return n }",
            "rust": "fn run(n: i32) -> i32 { n }",
            "cpp": "class Engine { public: int run(int count) { return count; } };",
            "cuda": "__global__ void run(float* values) { values[threadIdx.x] = 1; }",
        }
        for language, source in fixtures.items():
            facts = parse_tree_sitter(source, language)["facts"]
            assert facts["language"] == language
            assert any(fn["name"] == "run" for fn in facts["functions"])
            assert facts["source_text_retained"] is False
        assert not list(Path(sys.argv[1]).rglob("*"))
        """
    )
    env = {
        **os.environ,
        "XDG_CACHE_HOME": str(cache),
        "LOCALAPPDATA": str(cache),
        "APPDATA": str(cache),
    }
    subprocess.run(
        [sys.executable, "-c", script, str(cache)],
        cwd=Path(__file__).resolve().parents[1],
        env=env,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
