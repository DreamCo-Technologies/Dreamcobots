"""Build a source-minimized functional blueprint."""

import hashlib


def build_blueprint(parsed, system_name, purpose=""):
    facts = parsed["facts"]
    artifact_type = parsed["artifact_type"]
    inputs = []
    outputs = []
    transitions = []
    rules = []
    edges = list(parsed.get("warnings", []))
    dependencies = facts.get("dependencies", [])
    if artifact_type == "code":
        functions = facts.get("functions", [])
        inputs = [
            {
                "name": function["name"],
                "parameters": function.get("parameters", []),
                "parameter_count": function.get(
                    "parameter_node_count",
                    len(function.get("parameters", [])),
                ),
                "kind": function["kind"],
            }
            for function in functions
        ]
        outputs = [
            {
                "operation": function["name"],
                "return_annotation_present": function["returns_annotation_present"],
            }
            for function in functions
        ]
        transitions = facts.get("control_flow", [])
        rules = [
            {
                "rule": (
                    "Reimplement behavior only from approved abstract contracts "
                    "and owner-provided examples."
                ),
                "verification": "fixture_required",
            }
        ]
        edges.append(
            "Static analysis cannot infer runtime side effects, dynamic behavior "
            "or external service behavior."
        )
    elif artifact_type == "api":
        endpoints = facts.get("endpoints", [])
        inputs = [
            {"endpoint": endpoint["path"], "method": endpoint["method"]}
            for endpoint in endpoints
        ]
        outputs = [
            {
                "endpoint": endpoint["path"],
                "method": endpoint["method"],
                "response_codes": endpoint.get(
                    "response_codes", endpoint.get("status_codes", [])
                ),
            }
            for endpoint in endpoints
        ]
        rules = [
            {
                "rule": (
                    "Implement documented contracts only where authorized "
                    "examples establish behavior."
                ),
                "verification": "contract_fixture_required",
            }
        ]
        edges.append(
            "Authentication, authorization and rate limits require explicit "
            "owner-supplied specification."
        )
    elif artifact_type == "data":
        columns = facts.get("columns", [])
        inputs = [
            {
                "name": column["name"],
                "types": column["inferred_types"],
                "nullable": column["null_count"] > 0,
            }
            for column in columns
        ]
        outputs = [{"schema": column["name"]} for column in columns]
        rules = [
            {
                "rule": (
                    "Treat inferred types and candidate keys as hypotheses "
                    "until owner confirmation."
                ),
                "verification": "schema_fixture_required",
            }
        ]
        edges.append("No row values or personal data are included in the blueprint.")
    else:
        edges.append("Unsupported artifact type.")
    onet = [
        {
            "task_family": "software_requirements_analysis",
            "onet_soc_code": None,
            "match_basis": "functional decomposition",
            "actor": "AI_assisted_human_review",
            "confidence": "low",
            "human_required": True,
            "review_note": (
                "Resolve exact identifiers against an authorized current O*NET "
                "dataset; no official code is asserted."
            ),
        }
    ]
    return {
        "schema_version": "dreamco.reverse_engineering.blueprint.v1",
        "artifact_type": artifact_type,
        "language": facts.get("language"),
        "system_name": system_name,
        "purpose": purpose,
        "inputs": inputs,
        "outputs": outputs,
        "state_transitions": transitions,
        "business_rules": rules,
        "edge_cases": edges,
        "dependencies": dependencies,
        "onet_mapping": onet,
        "provenance": {
            "parser": "deterministic",
            "facts_keys_sha256": hashlib.sha256(
                repr(sorted(facts.keys())).encode()
            ).hexdigest(),
            "source_content_embedded": False,
        },
        "clean_room_constraints": {
            "source_code_available_to_generator": False,
            "generator_input": "blueprint_only",
            "no_security_bypass": True,
            "owner_review_required": True,
        },
    }
