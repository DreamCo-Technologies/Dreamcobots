"""High-level permissioned orchestration."""

from pathlib import Path

from . import native
from .intake.router import EXTENSIONS, route_artifact
from .parsers.api import parse_har, parse_openapi_json, parse_openapi_yaml
from .parsers.code import parse_python
from .parsers.data import parse_csv, parse_json_data
from .parsers.treesitter import parse_tree_sitter
from .policy_gate import PolicyGate
from .spec_builder.builder import build_blueprint


def analyze(filename, content, permission, system_name, purpose=""):
    gate = PolicyGate().authorize_and_scrub(content, permission)
    if not gate.allowed:
        raise PermissionError(gate.reason)
    artifact = route_artifact(filename, gate.sanitized_content, permission)
    parsers = {
        "python_source": parse_python,
        "openapi_json": parse_openapi_json,
        "openapi_yaml": parse_openapi_yaml,
        "har": parse_har,
        "csv": parse_csv,
        "json": parse_json_data,
    }
    language = {
        "javascript_source": "javascript",
        "typescript_source": "typescript",
        "java_source": "java",
        "go_source": "go",
        "rust_source": "rust",
        "cpp_source": "cpp",
        "cuda_source": "cuda",
    }.get(artifact["artifact_type"])
    if language:
        parsed = parse_tree_sitter(artifact["content"], language)
    else:
        parser = parsers.get(artifact["artifact_type"])
        if parser is None:
            raise ValueError("Unsupported artifact type: " + artifact["artifact_type"])
        parsed = parser(artifact["content"])
    blueprint = build_blueprint(parsed, system_name, purpose)
    blueprint["policy"] = {
        "authorized": True,
        "redaction_findings": gate.findings,
        "source_content_persisted": False,
    }
    blueprint["parser_warnings"] = parsed.get("warnings", [])
    return blueprint


def study(target, question, permission):
    """Answer one question about one file, and add a blueprint when it is code or data."""
    path = Path(target)
    report = native.inspect(path, permission)
    said = native.answer(report, question)
    blueprint = None
    if path.suffix.lower() in EXTENSIONS and report["bytes"] <= 2_000_000:
        blueprint = analyze(
            path.name, path.read_text("utf-8", "replace"), permission, path.stem
        )
        names = [
            item.get("name") or f"{item['method']} {item['endpoint']}"
            for item in blueprint["inputs"]
        ]
        if said is None and names:
            said = f"It has {len(names)} parts: {', '.join(names[:20])}."
    return {
        "status": "ok",
        "summary": said
        or f"I read {report['name']}, but this reader cannot answer that.",
        "answered": said is not None,
        "report": report,
        "blueprint": blueprint,
        "target_executed": False,
    }
