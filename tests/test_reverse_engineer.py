import json

import pytest

from reverse_engineer.clean_room_gen.generator import (
    build_generation_request,
    generate_python_scaffold,
)
from reverse_engineer.intake.router import detect_artifact
from reverse_engineer.parsers.api import (
    parse_har,
    parse_openapi_json,
    parse_openapi_yaml,
)
from reverse_engineer.parsers.code import parse_python
from reverse_engineer.parsers.data import parse_csv, parse_json_data
from reverse_engineer.policy_gate import PolicyGate
from reverse_engineer.service import analyze
from reverse_engineer.spec_builder.builder import build_blueprint

OWNER = {"authorized": True, "target_kind": "user_owned"}


def test_permission_and_bypass():
    gate = PolicyGate()
    assert not gate.authorize_and_scrub("x", {}).allowed
    assert not gate.authorize_and_scrub(
        "x", {**OWNER, "bypass_requested": True}
    ).allowed


def test_redaction():
    r = PolicyGate().authorize_and_scrub(
        "api_key='TEST_FIXTURE_CREDENTIAL' email a@b.com 123-45-6789", OWNER
    )
    assert r.allowed
    assert ("sk-" + "abcdefghijklmnopqrstuvwxyz") not in r.sanitized_content
    assert "a@b.com" not in r.sanitized_content
    assert "123-45-6789" not in r.sanitized_content


def test_open_source_license_gate():
    gate = PolicyGate()
    assert not gate.authorize_and_scrub(
        "x", {"authorized": True, "target_kind": "open_source"}
    ).allowed
    assert gate.authorize_and_scrub(
        "x", {"authorized": True, "target_kind": "open_source", "license_id": "MIT"}
    ).allowed
    assert not gate.authorize_and_scrub(
        "x", {"authorized": True, "target_kind": "open_source", "license_id": "UNKNOWN"}
    ).allowed


def test_detection():
    assert detect_artifact("a.py", "def f(): pass") == "python_source"
    assert (
        detect_artifact("api.json", '{"openapi":"3.0.0","paths":{}}') == "openapi_json"
    )
    assert detect_artifact("x.csv", "id,name\n1,A") == "csv"


def test_python_ast():
    p = parse_python("def add(left,right):\n if left: return right\n")
    assert p["facts"]["functions"][0]["parameters"] == ["left", "right"]
    assert "source_text" not in p["facts"]


def test_openapi_and_har():
    p = parse_openapi_json(
        json.dumps(
            {"openapi": "3.0.0", "paths": {"/x": {"get": {"responses": {"200": {}}}}}}
        )
    )
    assert p["facts"]["endpoints"][0]["method"] == "GET"
    h = parse_har(
        json.dumps(
            {
                "log": {
                    "entries": [
                        {
                            "request": {
                                "method": "GET",
                                "url": "https://x.test/items?token=secret",
                            },
                            "response": {"status": 200},
                        }
                    ]
                }
            }
        )
    )
    assert "token" not in json.dumps(h["facts"])
    assert h["facts"]["endpoints"][0]["path"] == "/items"


def test_openapi_yaml_parser_and_duplicate_key_rejection():
    source = """openapi: 3.1.0
info:
  title: Inventory API
paths:
  /items:
    get:
      operationId: listItems
      responses:
        "200": {}
"""
    parsed = parse_openapi_yaml(source)
    assert parsed["facts"]["format"] == "openapi"
    assert parsed["facts"]["title"] == "Inventory API"
    assert parsed["facts"]["endpoints"][0]["operation_id"] == "listItems"

    duplicate = """openapi: 3.1.0
openapi: 3.0.0
paths: {}
"""
    with pytest.raises(ValueError, match="Duplicate OpenAPI YAML mapping key"):
        parse_openapi_yaml(duplicate)


def test_openapi_yaml_rejects_unsafe_tags_and_non_openapi_documents():
    unsafe = "!!python/object/apply:os.system ['echo unsafe']"
    with pytest.raises(ValueError, match="Invalid or unsafe OpenAPI YAML"):
        parse_openapi_yaml(unsafe)
    with pytest.raises(ValueError, match="Not an OpenAPI JSON document"):
        parse_openapi_yaml("title: not an OpenAPI document\n")


def test_data_metadata_only():
    c = parse_csv("id,name\n1,Alice\n2,Bob\n")
    assert "Alice" not in json.dumps(c["facts"])
    assert c["facts"]["columns"][0]["name"] == "id"
    j = parse_json_data('[{"id":1},{"id":2}]')
    assert j["facts"]["row_count"] == 2


def test_blueprint_generator_is_source_free():
    p = parse_python("def hello(name): return name")
    b = build_blueprint(p, "Greeting")
    prompt = build_generation_request(b)
    assert "def hello(name)" not in prompt
    assert "source_code_available_to_generator" in prompt
    assert any(x.endswith("service.py") for x in generate_python_scaffold(b))


def test_generator_rejects_source_access():
    with pytest.raises(ValueError):
        build_generation_request(
            {"clean_room_constraints": {"source_code_available_to_generator": True}}
        )


def test_fixture_and_similarity():
    g = PolicyGate()
    assert g.verify_equivalence([{"ok": True}], [{"ok": True}]).allowed
    assert not g.verify_equivalence([1], [2]).allowed
    assert not g.similarity_audit("def a(): return 1", "def a(): return 1").allowed


def test_end_to_end():
    b = analyze("service.py", "def create_item(name): return name", OWNER, "Inventory")
    assert b["schema_version"] == "dreamco.reverse_engineering.blueprint.v1"
    assert b["policy"]["source_content_persisted"] is False


def test_cpp_parser_and_extension_routing():
    pytest.importorskip("tree_sitter_language_pack")
    from reverse_engineer.intake.router import detect_artifact
    from reverse_engineer.service import analyze

    assert detect_artifact("engine.cpp", "int run() { return 1; }") == "cpp_source"
    blueprint = analyze(
        "engine.cpp",
        "class Engine { public: int run(int count) { return count; } };",
        OWNER,
        "Engine",
    )
    assert blueprint["language"] == "cpp"
    assert any(item["name"] == "run" for item in blueprint["inputs"])


def test_cuda_parser_and_extension_routing():
    pytest.importorskip("tree_sitter_language_pack")
    from reverse_engineer.intake.router import detect_artifact
    from reverse_engineer.service import analyze

    source = "__global__ void vector_add(float* a, float* b, float* c, int n) { int i = blockIdx.x * blockDim.x + threadIdx.x; if (i < n) c[i] = a[i] + b[i]; }"
    assert detect_artifact("vector_add.cu", source) == "cuda_source"
    blueprint = analyze("vector_add.cu", source, OWNER, "CUDA Vector Add")
    assert blueprint["language"] == "cuda"
    assert any(item["name"] == "vector_add" for item in blueprint["inputs"])


def test_tree_sitter_blueprint_preserves_signature_metadata():
    parsed = {
        "artifact_type": "code",
        "facts": {
            "language": "typescript",
            "functions": [
                {
                    "name": "save",
                    "kind": "function",
                    "parameters": [],
                    "parameter_node_count": 3,
                    "returns_annotation_present": True,
                }
            ],
            "control_flow": [],
            "dependencies": [],
        },
        "warnings": [],
    }
    blueprint = build_blueprint(parsed, "TypeScript service")
    assert blueprint["language"] == "typescript"
    assert blueprint["inputs"][0]["parameter_count"] == 3


@pytest.mark.parametrize(
    "doc",
    [
        {"openapi": "3.0.0", "paths": [1]},
        {"openapi": "3.0.0", "paths": {"/x": {"get": {"parameters": {"x": 1}}}}},
    ],
)
def test_openapi_rejects_invalid_metadata_types(doc):
    with pytest.raises(TypeError):
        parse_openapi_json(json.dumps(doc))


@pytest.mark.parametrize("doc", [[1], {"log": [1]}, {"log": {"entries": {"x": 1}}}])
def test_har_rejects_invalid_metadata_types(doc):
    with pytest.raises(TypeError):
        parse_har(json.dumps(doc))


def test_json_extension_distinguishes_har_and_plain_json():
    assert detect_artifact("trace.json", '{"log":{"entries":[]}}') == "har"
    assert detect_artifact("items.json", '{"log":"ordinary data"}') == "json"
    assert detect_artifact("items.json", "malformed JSON") == "json"
