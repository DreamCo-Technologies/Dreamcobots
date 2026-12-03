"""Read-only discovery and validation for external DreamCo specialist repositories."""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CATALOG = ROOT / "config" / "specialist-repository-catalog.json"
GITHUB_API = "https://api.github.com"

class CatalogError(ValueError):
    """Raised when a specialist repository catalog or manifest violates its contract."""

def load_catalog(path: str | Path | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else DEFAULT_CATALOG
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogError(f"cannot read specialist repository catalog: {exc}") from exc
    validate_catalog(payload)
    return payload

def validate_catalog(payload: dict[str, Any]) -> None:
    if payload.get("schema") != "dreamco.specialist_repository_catalog.v1":
        raise CatalogError("unsupported specialist repository catalog schema")
    rows = payload.get("repositories")
    if not isinstance(rows, list) or len(rows) != 14:
        raise CatalogError("catalog must contain exactly 14 specialist repositories")
    names: set[str] = set()
    capabilities: set[str] = set()
    for row in rows:
        for key in ("repository", "repository_name", "language", "domain", "manifest_path", "capability_manifest_path", "pull_request", "readiness", "execution_policy", "review_branch", "planned_scope"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise CatalogError(f"repository entry is missing {key}")
        name = row["repository_name"]
        if row["repository"] != f"DreamCo-Technologies/{name}":
            raise CatalogError(f"{name} has a repository owner/name mismatch")
        if name in names:
            raise CatalogError(f"duplicate repository: {name}")
        names.add(name)
        ids = row.get("capability_ids")
        if not isinstance(ids, list) or not ids:
            raise CatalogError(f"{name} must declare at least one capability")
        for capability in ids:
            if not isinstance(capability, str) or not capability or capability in capabilities:
                raise CatalogError(f"invalid or duplicate capability id: {capability}")
            capabilities.add(capability)
        supported = row.get("supported_languages")
        if not isinstance(supported, list) or not supported or any(not isinstance(item, str) or not item.strip() for item in supported):
            raise CatalogError(f"{name} must declare supported languages and platform technologies")
        if row["manifest_path"] != "dreamco-repo.json":
            raise CatalogError(f"{name} uses an unsupported descriptor path")
        if row["capability_manifest_path"] != ".dreamco/capability.json":
            raise CatalogError(f"{name} uses an unsupported capability manifest path")
        if row["readiness"] not in {"review_pending", "validated", "blocked", "production_ready"}:
            raise CatalogError(f"{name} has an unknown readiness state")
        if "no_credentials" not in row["execution_policy"]:
            raise CatalogError(f"{name} must explicitly prohibit implicit credentials")

def list_capabilities(path: str | Path | None = None) -> list[dict[str, Any]]:
    catalog = load_catalog(path)
    return [
        {"repository": row["repository"], "repository_name": row["repository_name"],
         "capability_id": capability, "domain": row["domain"], "planned_scope": row["planned_scope"], "supported_languages": row["supported_languages"], "readiness": row["readiness"]}
        for row in catalog["repositories"] for capability in row["capability_ids"]
    ]

def get_repository(repository_name: str, path: str | Path | None = None) -> dict[str, Any] | None:
    catalog = load_catalog(path)
    return next((row for row in catalog["repositories"] if row["repository_name"] == repository_name), None)

def validate_remote_manifest(row: dict[str, Any], manifest: dict[str, Any]) -> None:
    expected_repository = row["repository"]
    if manifest.get("repository") != expected_repository:
        raise CatalogError(f"manifest repository mismatch for {row['repository_name']}")
    if manifest.get("schema_version") not in {"1.0", "1.1"}:
        raise CatalogError(f"unsupported manifest schema for {row['repository_name']}")
    if manifest.get("capability_ids") != row["capability_ids"]:
        raise CatalogError(f"capability contract mismatch for {row['repository_name']}")
    if manifest.get("status") not in {"foundation", "validated", "production_ready"}:
        raise CatalogError(f"unknown implementation status for {row['repository_name']}")
    integration = manifest.get("buddy_integration", {})
    if not isinstance(integration, dict):
        raise CatalogError(f"invalid Buddy integration contract for {row['repository_name']}")
    if "explicit opt-in" not in integration.get("execution_mode", ""):
        raise CatalogError(f"explicit execution approval missing for {row['repository_name']}")
    if "none" not in integration.get("credentials", ""):
        raise CatalogError(f"implicit credentials are not permitted for {row['repository_name']}")

def fetch_repository_manifest(repository_name: str, ref: str | None = None,
                              catalog_path: str | Path | None = None) -> dict[str, Any]:
    """Fetch one allowlisted public manifest over HTTPS; never executes repository code."""
    row = get_repository(repository_name, catalog_path)
    if row is None:
        raise CatalogError(f"repository is not allowlisted: {repository_name}")
    selected_ref = ref or row["review_branch"]
    if selected_ref != row["review_branch"] and not (
        len(selected_ref) == 40 and all(ch in "0123456789abcdefABCDEF" for ch in selected_ref)
    ):
        raise CatalogError("ref must be the catalogued review branch or an immutable commit SHA")
    url = (f"{GITHUB_API}/repos/{row['repository']}/contents/"
           f"{quote(row['manifest_path'], safe='')}?ref={quote(selected_ref, safe='')}")
    request = Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "DreamCo-Buddy-Specialist-Registry",
        "X-GitHub-Api-Version": "2022-11-28",
        **({"Authorization": f"Bearer {os.environ['DREAMCO_SPECIALIST_READ_TOKEN']}"} if os.environ.get("DREAMCO_SPECIALIST_READ_TOKEN") else {}),
    })
    try:
        with urlopen(request, timeout=8) as response:
            content = json.loads(response.read().decode("utf-8"))
        if content.get("encoding") != "base64":
            raise CatalogError(f"unexpected manifest encoding for {repository_name}")
        manifest_text = base64.b64decode(content["content"]).decode("utf-8")
        manifest = json.loads(manifest_text)
    except (OSError, URLError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CatalogError(f"unable to fetch manifest for {repository_name}: {exc}") from exc
    validate_remote_manifest(row, manifest)
    return manifest


def validate_remote_contract(row: dict[str, Any], contract: dict[str, Any]) -> None:
    """Validate a specialist's declared Buddy contract without executing its code."""
    expected_id = row["capability_ids"][0]
    if contract.get("contract_version") != "1.0.0":
        raise CatalogError(f"unsupported integration contract version for {row['repository_name']}")
    if contract.get("contract_status") != "specification_only":
        raise CatalogError(f"unreviewed executable contract state for {row['repository_name']}")
    if contract.get("repository") != row["repository"]:
        raise CatalogError(f"integration contract repository mismatch for {row['repository_name']}")
    if contract.get("coordinator") != "DreamCo-Technologies/Dreamcobots":
        raise CatalogError(f"unexpected coordinator for {row['repository_name']}")
    if contract.get("capability_id") != expected_id:
        raise CatalogError(f"integration capability mismatch for {row['repository_name']}")
    if contract.get("task_contract") != "dreamco.specialist_task.v1" or contract.get("result_contract") != "dreamco.specialist_result.v1":
        raise CatalogError(f"task/result contract version mismatch for {row['repository_name']}")
    discovery = contract.get("discovery")
    invocation = contract.get("invocation")
    safety = contract.get("safety")
    if not all(isinstance(value, dict) for value in (discovery, invocation, safety)):
        raise CatalogError(f"malformed discovery, invocation, or safety section for {row['repository_name']}")
    if discovery.get("mode") != "read_only_manifest" or discovery.get("code_execution_during_discovery") is not False:
        raise CatalogError(f"unsafe discovery policy for {row['repository_name']}")
    if invocation.get("adapter_required") is not True or invocation.get("executable_adapter_available") is not False:
        raise CatalogError(f"contract must not imply an executable adapter for {row['repository_name']}")
    if invocation.get("approval") != "explicit_per_invocation":
        raise CatalogError(f"explicit per-invocation approval missing for {row['repository_name']}")
    for key in ("credentials", "network_access", "hardware_access", "production_writes"):
        if safety.get(key) not in {"none_by_default", "deny_by_default"}:
            raise CatalogError(f"unsafe {key} policy for {row['repository_name']}")
    if contract.get("readiness") != "review_pending":
        raise CatalogError(f"contract readiness must remain review_pending for {row['repository_name']}")

def fetch_repository_contract(repository_name: str, ref: str | None = None,
                               catalog_path: str | Path | None = None) -> dict[str, Any]:
    """Fetch and validate the allowlisted JSON contract; this never executes code."""
    row = get_repository(repository_name, catalog_path)
    if row is None:
        raise CatalogError(f"repository is not allowlisted: {repository_name}")
    selected_ref = ref or row["review_branch"]
    if selected_ref != row["review_branch"] and not (
        len(selected_ref) == 40 and all(ch in "0123456789abcdefABCDEF" for ch in selected_ref)
    ):
        raise CatalogError("ref must be the catalogued review branch or an immutable commit SHA")
    url = (f"{GITHUB_API}/repos/{row['repository']}/contents/"
           f"contracts/buddy-integration.json?ref={quote(selected_ref, safe='')}")
    request = Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "DreamCo-Buddy-Specialist-Registry",
        "X-GitHub-Api-Version": "2022-11-28",
        **({"Authorization": f"Bearer {os.environ['DREAMCO_SPECIALIST_READ_TOKEN']}"} if os.environ.get("DREAMCO_SPECIALIST_READ_TOKEN") else {}),
    })
    try:
        with urlopen(request, timeout=8) as response:
            content = json.loads(response.read().decode("utf-8"))
        if content.get("encoding") != "base64":
            raise CatalogError(f"unexpected contract encoding for {repository_name}")
        contract_text = base64.b64decode(content["content"]).decode("utf-8")
        contract = json.loads(contract_text)
    except (OSError, URLError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CatalogError(f"unable to fetch integration contract for {repository_name}: {exc}") from exc
    validate_remote_contract(row, contract)
    return contract

def validate_remote_capability_manifest(row: dict[str, Any], manifest: dict[str, Any]) -> None:
    """Validate the current machine-readable capability manifest without executing code."""
    try:
        from jsonschema import Draft202012Validator
        schema = json.loads((ROOT / "schemas" / "specialist-capability-manifest.schema.json").read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(manifest)
    except ImportError as exc:
        raise CatalogError("jsonschema is required to validate specialist capability manifests") from exc
    except Exception as exc:
        raise CatalogError(f"invalid capability manifest for {row['repository_name']}: {exc}") from exc

    expected_id = row["capability_ids"][0]
    integration = manifest.get("integration", {})
    capabilities = manifest.get("capabilities", [])
    if manifest.get("repository") != row["repository"] or manifest.get("name") != row["repository_name"]:
        raise CatalogError(f"capability manifest repository mismatch for {row['repository_name']}")
    if manifest.get("capability_id") != expected_id:
        raise CatalogError(f"capability manifest id mismatch for {row['repository_name']}")
    if manifest.get("implementation_status") != "implemented_unverified":
        raise CatalogError(f"unverified implementation state required for {row['repository_name']}")
    if integration.get("local_orchestration") is not False:
        raise CatalogError(f"specialist local orchestration is forbidden for {row['repository_name']}")
    if integration.get("routing_contract") != "dreamco.specialist_task.v1" or integration.get("result_contract") != "dreamco.specialist_result.v1":
        raise CatalogError(f"specialist task/result contract mismatch for {row['repository_name']}")
    if integration.get("contract_status") != "pending":
        raise CatalogError(f"central adapter must remain pending for {row['repository_name']}")
    if not integration.get("entrypoints") or not integration.get("supported_operations"):
        raise CatalogError(f"implemented specialist must declare entrypoints and operations for {row['repository_name']}")
    if manifest.get("verification", {}).get("runtime_verified") is not False:
        raise CatalogError(f"unverified runtime must not claim runtime verification for {row['repository_name']}")
    if not any(item.get("id") == expected_id for item in capabilities):
        raise CatalogError(f"capability manifest omits registered capability for {row['repository_name']}")


def fetch_repository_capability_manifest(repository_name: str, ref: str | None = None,
                                         catalog_path: str | Path | None = None) -> dict[str, Any]:
    """Fetch and schema-validate the current capability manifest from an allowlisted repository."""
    row = get_repository(repository_name, catalog_path)
    if row is None:
        raise CatalogError(f"repository is not allowlisted: {repository_name}")
    selected_ref = ref or row["review_branch"]
    if selected_ref != row["review_branch"] and not (
        len(selected_ref) == 40 and all(ch in "0123456789abcdefABCDEF" for ch in selected_ref)
    ):
        raise CatalogError("ref must be the catalogued review branch or an immutable commit SHA")
    url = (f"{GITHUB_API}/repos/{row['repository']}/contents/"
           f"{quote(row['capability_manifest_path'], safe='')}?ref={quote(selected_ref, safe='')}")
    request = Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "DreamCo-Buddy-Specialist-Registry",
        "X-GitHub-Api-Version": "2022-11-28",
        **({"Authorization": f"Bearer {os.environ['DREAMCO_SPECIALIST_READ_TOKEN']}"} if os.environ.get("DREAMCO_SPECIALIST_READ_TOKEN") else {}),
    })
    try:
        with urlopen(request, timeout=8) as response:
            content = json.loads(response.read().decode("utf-8"))
        if content.get("encoding") != "base64":
            raise CatalogError(f"unexpected capability manifest encoding for {repository_name}")
        manifest = json.loads(base64.b64decode(content["content"]).decode("utf-8"))
    except (OSError, URLError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CatalogError(f"unable to fetch capability manifest for {repository_name}: {exc}") from exc
    validate_remote_capability_manifest(row, manifest)
    return manifest


def validate_all_remote_specialists(catalog_path: str | Path | None = None) -> dict[str, int]:
    """Verify allowlisted descriptors, Buddy contracts, and capability manifests."""
    if not os.environ.get("DREAMCO_SPECIALIST_READ_TOKEN"):
        raise CatalogError("remote verification requires DREAMCO_SPECIALIST_READ_TOKEN with contents:read access to all 14 specialist repositories")
    rows = load_catalog(catalog_path)["repositories"]
    for row in rows:
        validate_remote_manifest(row, fetch_repository_manifest(row["repository_name"], catalog_path=catalog_path))
        fetch_repository_contract(row["repository_name"], catalog_path=catalog_path)
        fetch_repository_capability_manifest(row["repository_name"], catalog_path=catalog_path)
    return {"repositories": len(rows), "manifests": len(rows), "contracts": len(rows), "capability_manifests": len(rows)}
