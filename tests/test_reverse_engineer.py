import ast
import json
from pathlib import Path

import pytest

OWNER = {"authorized": True, "target_kind": "user_owned"}


def test_permission_and_bypass():
    from reverse_engineer.policy_gate import PolicyGate

    gate = PolicyGate()
    assert not gate.authorize_and_scrub("x", {}).allowed
    assert not gate.authorize_and_scrub(
        "x", {**OWNER, "bypass_requested": True}
    ).allowed


def test_redaction():
    from reverse_engineer.policy_gate import PolicyGate

    # Build synthetic credentials at runtime so static secret scanners do not
    # mistake test fixtures for committed credentials.
    secrets = [
        "api_" + "key='TEST_FIXTURE_CREDENTIAL'",
        "Authorization: Bearer " + "bearer_token_value_123456789",
        "ghp_" + "A" * 32,
        "github_pat_" + "B" * 30,
        "sk-" + "C" * 30,
        "AKIA" + "D" * 16,
        'aws_secret_access_key="' + "E" * 32 + '"',
    ]
    source = " ".join(secrets) + " email a@b.com 123-45-6789"
    result = PolicyGate().authorize_and_scrub(source, OWNER)

    assert result.allowed
    for secret in secrets:
        assert secret not in result.sanitized_content
    assert "a@b.com" not in result.sanitized_content
    assert "123-45-6789" not in result.sanitized_content


def test_aws_assignment_redaction_preserves_valid_python_syntax():
    from reverse_engineer.policy_gate import PolicyGate

    source = (
        'AWS_SECRET_ACCESS_KEY = "TEST_SECRET_VALUE"\n'
        'client = boto3.client("s3", aws_access_key_id="TEST_ACCESS_ID", '
        'aws_secret_access_key="TEST_SECRET_VALUE")\n'
    )
    result = PolicyGate().authorize_and_scrub(source, OWNER)
    assert result.allowed
    assert "TEST_SECRET_VALUE" not in result.sanitized_content
    assert "TEST_ACCESS_ID" not in result.sanitized_content
    assert 'AWS_SECRET_ACCESS_KEY = "[REDACTED_SECRET]"' in result.sanitized_content
    assert 'aws_access_key_id="[REDACTED_SECRET]"' in result.sanitized_content
    assert 'aws_secret_access_key="[REDACTED_SECRET]"' in result.sanitized_content
    ast.parse(result.sanitized_content)


def test_open_source_license_gate():
    from reverse_engineer.policy_gate import PolicyGate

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
    from reverse_engineer.intake.router import detect_artifact

    assert detect_artifact("a.py", "def f(): pass") == "python_source"
    assert (
        detect_artifact("api.json", '{"openapi":"3.0.0","paths":{}}') == "openapi_json"
    )
    assert detect_artifact("x.csv", "id,name\n1,A") == "csv"


def test_python_ast():
    from reverse_engineer.parsers.code import parse_python

    parsed = parse_python("def add(left,right):\n if left: return right\n")
    assert parsed["facts"]["functions"][0]["parameters"] == ["left", "right"]
    assert "source_text" not in parsed["facts"]


def test_openapi_and_har():
    from reverse_engineer.parsers.api import parse_har, parse_openapi_json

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


def test_openapi_yaml_parser_and_duplicate_key_rejection():
    from reverse_engineer.parsers.api import parse_openapi_yaml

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
    from reverse_engineer.parsers.api import parse_openapi_yaml

    unsafe = "!!python/object/apply:os.system ['echo unsafe']"
    with pytest.raises(ValueError, match="Invalid or unsafe OpenAPI YAML"):
        parse_openapi_yaml(unsafe)
    with pytest.raises(ValueError, match="Not an OpenAPI JSON document"):
        parse_openapi_yaml("title: not an OpenAPI document\n")


def test_data_metadata_only():
    from reverse_engineer.parsers.data import parse_csv, parse_json_data

    csv_data = parse_csv("id,name\n1,Alice\n2,Bob\n")
    assert "Alice" not in json.dumps(csv_data["facts"])
    assert csv_data["facts"]["columns"][0]["name"] == "id"

    json_data = parse_json_data('[{"id":1},{"id":2}]')
    assert json_data["facts"]["row_count"] == 2


def test_blueprint_generator_is_source_free():
    from reverse_engineer.clean_room_gen.generator import (
        build_generation_request,
        generate_python_scaffold,
    )
    from reverse_engineer.parsers.code import parse_python
    from reverse_engineer.spec_builder.builder import build_blueprint

    parsed = parse_python("def hello(name): return name")
    blueprint = build_blueprint(parsed, "Greeting")
    prompt = build_generation_request(blueprint)
    assert "def hello(name)" not in prompt
    assert "source_code_available_to_generator" in prompt
    assert any(
        path.endswith("service.py") for path in generate_python_scaffold(blueprint)
    )


def test_generator_rejects_source_access():
    from reverse_engineer.clean_room_gen.generator import build_generation_request

    with pytest.raises(ValueError):
        build_generation_request(
            {"clean_room_constraints": {"source_code_available_to_generator": True}}
        )


def test_similarity_audit_counts_numeric_tokens():
    from reverse_engineer.policy_gate import PolicyGate

    result = PolicyGate().similarity_audit("1", "1")
    assert not result.allowed
    assert result.findings == ["similarity_threshold_exceeded"]


def test_fixture_and_similarity():
    from reverse_engineer.policy_gate import PolicyGate

    gate = PolicyGate()
    assert gate.verify_equivalence([{"ok": True}], [{"ok": True}]).allowed
    assert not gate.verify_equivalence([1], [2]).allowed
    assert not gate.similarity_audit("def a(): return 1", "def a(): return 1").allowed


def test_end_to_end():
    from reverse_engineer.service import analyze

    blueprint = analyze(
        "service.py",
        "def create_item(name): return name",
        OWNER,
        "Inventory",
    )
    assert blueprint["schema_version"] == "dreamco.reverse_engineering.blueprint.v1"
    assert blueprint["policy"]["source_content_persisted"] is False


def test_cpp_parser_and_extension_routing():
    from reverse_engineer.intake.router import detect_artifact
    from reverse_engineer.service import analyze

    pytest.importorskip("tree_sitter_language_pack")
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
    from reverse_engineer.intake.router import detect_artifact
    from reverse_engineer.service import analyze

    pytest.importorskip("tree_sitter_language_pack")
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
    from reverse_engineer.spec_builder.builder import build_blueprint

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


def test_api_parsers_reject_wrong_container_types():
    from reverse_engineer.parsers.api import parse_har, parse_openapi_json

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
                    "paths": {"/items": {"get": {"parameters": [], "responses": []}}},
                }
            )
        )
    with pytest.raises(TypeError, match="HAR document"):
        parse_har("[]")
    with pytest.raises(TypeError, match="HAR log"):
        parse_har(json.dumps({"log": []}))
    with pytest.raises(TypeError, match="HAR log entries"):
        parse_har(json.dumps({"log": {"entries": {}}}))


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


def test_make_reverse_engineer_target_installs_declared_dependencies():
    root = Path(__file__).resolve().parents[1]
    makefile = (root / "Makefile").read_text(encoding="utf-8")
    requirements = (root / "requirements-reverse-engineer.txt").read_text(
        encoding="utf-8"
    )
    target = makefile.split("test-reverse-engineer:", 1)[1].split("\ncompile:", 1)[0]
    assert "pip install" in target
    assert "-r requirements-reverse-engineer.txt" in target
    assert "PyYAML" in requirements
    assert "pytest" in requirements
