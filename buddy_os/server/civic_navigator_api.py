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
from fastapi.responses import HTMLResponse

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


@router.get("/portal", response_class=HTMLResponse)
def civic_navigator_portal() -> HTMLResponse:
    """Serve a small read-only civic navigator for the local Buddy OS dashboard."""
    return HTMLResponse(
        content="""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Buddy Civic Navigator</title>
<style>
:root{color-scheme:light dark;font-family:system-ui,sans-serif}
body{margin:0;padding:24px;background:#101827;color:#edf3fb}
main{max-width:900px;margin:auto}
section{background:#18243a;border:1px solid #344761;border-radius:12px;padding:20px;margin:16px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}
label{display:block;font-weight:600;margin:8px 0}
input,select,button{box-sizing:border-box;width:100%;padding:11px;border-radius:7px;border:1px solid #536783;background:#0d1728;color:inherit}
button{cursor:pointer;background:#155e9a;border:0;font-weight:700;margin-top:12px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#0b1220;padding:14px;border-radius:8px;min-height:64px}
small{color:#b5c3d5}
</style>
</head>
<body>
<main>
<h1>Buddy Civic Navigator</h1>
<p>Find official local services and 211 referral routes, then build a checklist from the selected jurisdiction.</p>
<section>
<h2>Local 211 coverage</h2>
<div class="grid">
<div><label for="state">State code</label><input id="state" value="WI" maxlength="2"></div>
<div><label for="county">County</label><input id="county" value="Rock County" maxlength="100"></div>
</div>
<button id="lookup">Check 211 coverage</button>
<pre id="coverage" aria-live="polite">Ready to check the curated county coverage registry.</pre>
</section>
<section>
<h2>Official government service checklist</h2>
<div class="grid">
<div><label for="jurisdiction">Jurisdiction chain (most local first, comma-separated)</label><input id="jurisdiction" value="US-WI-ROCK-JANESVILLE,US-WI-ROCK,US-WI,US,MULTI" maxlength="640"></div>
<div><label for="lane">Service category</label><select id="lane">
<option value="community_support">Community and local services</option>
<option value="public_benefits">Benefits and assistance</option>
<option value="government_contracts">Government contracts</option>
<option value="grants_and_funding">Grants and funding</option>
<option value="workforce">Workforce</option>
<option value="credit">Credit information</option>
<option value="inventor_support">Inventor support</option>
</select></div>
</div>
<button id="build">Build official-source checklist</button>
<pre id="checklist" aria-live="polite">Choose a jurisdiction and service category.</pre>
</section>
<p><small>Read-only discovery only. A directory listing is not eligibility or approval. Buddy does not submit forms, sign declarations, make payments, open credit inquiries or create portal accounts through this page. Confirm live requirements with the responsible agency.</small></p>
</main>
<script>
const byId = (id) => document.getElementById(id);
async function showJson(target, url) {
  target.textContent = "Loading official-source data…";
  try {
    const response = await fetch(url, {cache:"no-store", credentials:"same-origin"});
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || ("HTTP " + response.status));
    target.textContent = JSON.stringify(data, null, 2);
  } catch (error) {
    target.textContent = "Not available: " + error.message;
  }
}
byId("lookup").addEventListener("click", () => {
  const state = byId("state").value.trim();
  const county = byId("county").value.trim();
  showJson(byId("coverage"), "/api/civic/coverage/" + encodeURIComponent(state) + "/" + encodeURIComponent(county));
});
byId("build").addEventListener("click", () => {
  const jurisdictionIds = byId("jurisdiction").value.split(",").map(value => value.trim()).filter(Boolean);
  const params = new URLSearchParams();
  jurisdictionIds.forEach(value => params.append("jurisdiction_ids", value));
  params.set("lane", byId("lane").value);
  showJson(byId("checklist"), "/api/civic/hierarchy/checklist?" + params.toString());
});
</script>
</body>
</html>"""
    )


@router.get("/hierarchy/checklist")
def get_hierarchy_checklist(
    jurisdiction_ids: list[str] = Query(..., min_length=1, max_length=12),
    lane: str = Query(..., min_length=1, max_length=64),
) -> dict[str, Any]:
    """Return one checklist across the caller's explicit local-to-global jurisdiction chain."""
    catalog = _read_json(SOURCE_CATALOG_PATH)
    try:
        checklist = _NAVIGATOR.build_jurisdiction_chain_checklist(
            jurisdiction_ids, lane, catalog
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"status": "checklist_ready", "checklist": checklist}
