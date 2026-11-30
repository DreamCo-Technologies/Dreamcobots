"""Read-only discovery and validation for external DreamCo specialist repositories."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CATALOG = ROOT / "config" / "specialist-repository-catalog.json"

class CatalogError(ValueError):
    """Raised when the specialist repository catalog violates its contract."""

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
        for key in ("repository", "repository_name", "language", "domain", "manifest_path", "pull_request", "readiness", "execution_policy"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise CatalogError(f"repository entry is missing {key}")
        name = row["repository_name"]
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
        if row["manifest_path"] != "dreamco-repo.json":
            raise CatalogError(f"{name} uses an unsupported manifest path")
        if row["readiness"] not in {"review_pending", "validated", "blocked", "production_ready"}:
            raise CatalogError(f"{name} has an unknown readiness state")
        if "no_credentials" not in row["execution_policy"]:
            raise CatalogError(f"{name} must explicitly prohibit implicit credentials")

def list_capabilities(path: str | Path | None = None) -> list[dict[str, str]]:
    catalog = load_catalog(path)
    return [
        {"repository": row["repository"], "repository_name": row["repository_name"],
         "capability_id": capability, "domain": row["domain"], "readiness": row["readiness"]}
        for row in catalog["repositories"] for capability in row["capability_ids"]
    ]

def get_repository(repository_name: str, path: str | Path | None = None) -> dict[str, Any] | None:
    catalog = load_catalog(path)
    return next((row for row in catalog["repositories"] if row["repository_name"] == repository_name), None)
