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
    result = PolicyGate().authorize_and_scrub(
        "api_key='TEST_FIXTURE_CREDENTIAL' email a@b.com 123-45-6789",
        OWNER,
    )
    assert result.allowed
    assert ("sk-" + "abcdefghijklmnopqrstuvwxyz") not in result.sanitized_content
    assert "a@b.com" not in result.sanitized_content
    assert "123-45-6789" not in result.sanitized_content


def test_open_source_license_gate():
    gate = PolicyGate()
    assert not gate.authorize_and_scrub(
        "x", {"authorized": True, "target_kind": "open_source"}
    ).allowed
    assert gate.authorize_and_scrub(
        "x",
        {"authorized": True, "target_kind": "open_source", "license_id": "MIT"},
    ).allowed
    assert not gate.authorize_and_scrub(
        "x",
        {"authorized": True, "target_kind": "open_source", "license_id": "UNKNOWN"},
    ).allowed


def test_detection():
    assert detect_artifact("a.py", "def f(): pass") == "python_source"
    assert detect_artifact("api.json", '{"openapi":"3.0.0","paths":{}}') == "openapi_json"
    assert detect_artifact("plain.json", '{"items":[]}') == "json"
    assert detect_artifact("trace.json", '{"log":{"entries":[]}}') == "har"
    assert detect_artifact("x.csv", "id,name\n1,A") == "csv"


def test_python_ast():
    parsed = parse_python("def add(left,right):\n if left: return right\n")
    assert parsed["facts"]["functions"][0]["parameters"] == ["left", "right"]
    assert "source_text" not in parsed["facts"]


def test_openapi_and_har():
    parsed = parse_openapi_json(
        json.dumps(
            {
                "openapi": "3.0.0",
                "paths": {"/x": {"get": {"responses": {"200": {}}}}},
            }
        )
    )
    assert parsed["facts"]["endpoints"][0]["method"] == "GET"

    har = parse_har(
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
    assert "token" not in json.dumps(har["facts"])
    assert har["facts"]["endpoints"][0]["path"] == "/items"


@pytest.mark.parametrize(
    ("document", "message"),
    [
        (
            {"openapi": "3.0.0", "info": [1], "paths": {}},
            "OpenAPI info and paths must be mappings",
        ),
        (
            {
                "openapi": "3.0.0",
                "paths": {"/x": {"get": {"parameters": {"bad": 1}}}},
            },
            "Invalid OpenAPI operation metadata",
        ),
        (
            {
                "openapi": "3.0.0",
                "paths": {"/x": {"get": {"responses": []}}},
            },
            "Invalid OpenAPI operation metadata",
        ),
    ],
)
def test_openapi_json_rejects_wrong_container_types(document, message):
    with pytest.raises(TypeError, match=message):
        parse_openapi_json(json.dumps(document))


@pytest.mark.parametrize(
    ("document", "message"),
    [
        ([], "HAR document must be an object"),
        ({"log": []}, "HAR log must be an object"),
        ({"log": {"entries": {}}}, "HAR log entries must be a list"),
    ],
)
def test_har_rejects_wrong_container_types(document, message):
    with pytest.raises(TypeError, match=message):
        parse_har(json.dumps(document))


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


def test_openapi_and_har_reject_wrong_metadata_types():
    with pytest.raises(TypeError, match="OpenAPI info and paths"):
        parse_openapi_json(json.dumps({"openapi": "3.1.0", "info": [], "paths": {}}))
    with pytest.raises(TypeError, match="Invalid OpenAPI operation metadata"):
        parse_openapi_json(json.dumps({
            "openapi": "3.1.0",
            "paths": {"/items": {"get": {"parameters": "not-a-list", "responses": {}}}},
        }))
    with pytest.raises(ValueError, match="Invalid or unsafe OpenAPI YAML"):
        parse_openapi_yaml("openapi: 3.1.0\\n? [not, a, string]\\n: value\\n")
    with pytest.raises(TypeError, match="HAR document"):
        parse_har("[]")
    with pytest.raises(TypeError, match="HAR log"):
        parse_har(json.dumps({"log": []}))
    with pytest.raises(TypeError, match="HAR log entries"):
        parse_har(json.dumps({"log": {"entries": {}}}))


def test_data_metadata_only():
    csv_data = parse_csv("id,name\n1,Alice\n2,Bob\n")
    assert "Alice" not in json.dumps(csv_data["facts"])
    assert csv_data["facts"]["columns"][0]["name"] == "id"

    json_data = parse_json_data('[{"id":1},{"id":2}]')
    assert json_data["facts"]["row_count"] == 2


def test_blueprint_generator_is_source_free():
    parsed = parse_python("def hello(name): return name")
    blueprint = build_blueprint(parsed, "Greeting")
    prompt = build_generation_request(blueprint)
    assert "def hello(name)" not in prompt
    assert "source_code_available_to_generator" in prompt
    assert any(
        item.endswith("service.py") for item in generate_python_scaffold(blueprint)
    )


def test_generator_rejects_source_access():
    with pytest.raises(ValueError):
        build_generation_request(
            {"clean_room_constraints": {"source_code_available_to_generator": True}}
        )


def test_fixture_and_similarity():
    gate = PolicyGate()
    assert gate.verify_equivalence([{"ok": True}], [{"ok": True}]).allowed
    assert not gate.verify_equivalence([1], [2]).allowed
    assert not gate.similarity_audit("def a(): return 1", "def a(): return 1").allowed



def test_safe_inspector_emits_ast_and_bytecode_without_executing_source(tmp_path):
    from io import StringIO

    from scripts.re_inspect import discover_sources, inspect_file

    root = tmp_path / "source"
    root.mkdir()
    marker = tmp_path / "must-not-exist.txt"
    source = root / "sample.py"
    source.write_text(
        f"from pathlib import Path\nPath({str(marker)!r}).write_text('executed')\ndef add(a, b): return a + b\n",
        encoding="utf-8",
    )

    ast_output = StringIO()
    bytecode_output = StringIO()
    manifest = inspect_file(source, root, ast_output, bytecode_output)

    assert manifest["path"] == "sample.py"
    assert len(manifest["sha256"]) == 64
    assert "FunctionDef" in ast_output.getvalue()
    assert "add" in bytecode_output.getvalue()
    assert not marker.exists()
    assert discover_sources(root) == [source]


def test_end_to_end():
    blueprint = analyze(
        "service.py",
        "def create_item(name): return name",
        OWNER,
        "Inventory",
    )
    assert blueprint["schema_version"] == "dreamco.reverse_engineering.blueprint.v1"
    assert blueprint["policy"]["source_content_persisted"] is False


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

    source = (
        "__global__ void vector_add(float* a, float* b, float* c, int n) { "
        "int i = blockIdx.x * blockDim.x + threadIdx.x; "
        "if (i < n) c[i] = a[i] + b[i]; }"
    )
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


def test_re_inspect_emits_evidence_without_importing_source(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts" / "re_inspect.py"
    source_root = tmp_path / "source"
    source_root.mkdir()
    (source_root / "unsafe.py").write_text(
        'raise RuntimeError("inspected modules must not execute")\n',
        encoding="utf-8",
    )
    output = tmp_path / "evidence"
    result = subprocess.run(
        [
            sys.executable,
            str(script),
            "--root",
            str(source_root),
            "--output",
            str(output),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["file_count"] == 1
    assert manifest["files"][0]["path"] == "unsafe.py"
    assert (output / "ast.txt").is_file()
    assert (output / "bytecode.txt").is_file()
