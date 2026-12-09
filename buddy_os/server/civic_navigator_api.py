"""Read-only API for public civic and government-service navigation.

Only curated public source catalogs and county-level 211 coverage are exposed.
This router does not accept personal profiles, store documents, submit forms,
perform credit inquiries, create portal accounts, or contact agencies.
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import date
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any

from fastapi import APIRouter, HTTPException, Query

ROOT = Path(__file__).resolve().parents[2]
WATCHTOWER = ROOT / "stages" / "09_watchtower"
SOURCE_CATALOG_PATH = ROOT / "config" / "watchtower" / "civic-opportunity-sources.json"
COVERAGE_REGISTRY_PATH = ROOT / "config" / "watchtower" / "211-coverage-registry.json"

router = APIRouter(prefix="/api/civic", tags=["civic-navigator"])


def _load_module(module_name: str, path: Path):
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load civic module: {module_name}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


_NAVIGATOR = _load_module(
    "dreamco_civic_opportunity_navigator",
    WATCHTOWER / "civic_opportunity_navigator.py",
)
_COVERAGE = _load_module(
    "dreamco_211_coverage_registry",
    WATCHTOWER / "211_coverage_registry.py",
)


def _read_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="Civic source catalog is not installed.") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=503, detail="Civic source catalog could not be read.") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=503, detail="Civic source catalog has an invalid root.")
    return payload


@router.get("/coverage/{state_code}/{county_name}")
def get_211_coverage(state_code: str, county_name: str) -> dict[str, Any]:
    """Return only explicitly catalogued county coverage and freshness evidence."""
    registry = _read_json(COVERAGE_REGISTRY_PATH)
    try:
        return _COVERAGE.report_211_coverage(
            registry,
            state_code=state_code,
            county_name=county_name,
            as_of=date.today(),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/211/{state_code}/{county_name}/checklist")
def get_county_211_checklist(state_code: str, county_name: str) -> dict[str, Any]:
    """Return a county-specific 211 referral checklist without inferring nearby areas."""
    registry = _read_json(COVERAGE_REGISTRY_PATH)
    try:
        path = _NAVIGATOR.build_county_211_checklist(state_code, county_name, registry)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "status": "checklist_ready",
        "checklist": asdict(path),
        "application_submitted": False,
        "eligibility_determined": False,
    }


@router.get("/jurisdiction/{jurisdiction_id}/checklist")
def get_jurisdiction_checklist(
    jurisdiction_id: str,
    lane: str = Query(..., min_length=1, max_length=64),
) -> dict[str, Any]:
    """Return an official-source checklist for one exact jurisdiction and service lane."""
    catalog = _read_json(SOURCE_CATALOG_PATH)
    try:
        path = _NAVIGATOR.build_jurisdiction_service_checklist(
            jurisdiction_id, lane, catalog
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "status": "checklist_ready",
        "checklist": asdict(path),
        "application_submitted": False,
        "eligibility_determined": False,
    }
