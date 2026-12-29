"""JSON stdin/stdout bridge for the Money OS Node service.

Only deterministic local evaluation is exposed. No network, outbound actions,
payment verification, or user-supplied proof promotion is performed here.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from services.opportunity_engine.free_resource_scout import (
    evaluate_free_resource,
    resource_feed_sections,
)
from services.opportunity_engine.refresh_free_resources import (
    refresh as refresh_resources,
)
from services.opportunity_engine.role_matcher import match_roles
from services.opportunity_engine.scorer import evaluate_opportunity
from services.opportunity_engine.travel import (
    build_travel_package,
    compare_travel_quotes,
)

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(
    __import__("os").environ.get("MONEY_OS_PERSISTENT_DATA_DIR", ROOT / "money_os/data")
)


def _load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def handle(payload: dict[str, Any]) -> dict[str, Any]:
    operation = payload.get("operation")
    if operation == "evaluate_opportunity":
        card = payload.get("card")
        if not isinstance(card, dict):
            return {"ok": False, "error": "card must be an object"}
        # Client-provided verification booleans are never trusted by this bridge.
        # This public evaluation bridge accepts ideas, not proof. URLs, click
        # counts, LOIs, receipts, and status fields supplied by callers cannot
        # promote an item. Only internal proof adapters may write trusted evidence.
        card = {**card, "validation_evidence": {}}
        # Only the locally persisted resource registry is trusted; API callers
        # cannot inject a self-asserted official/free resource into a result.
        resource_store = _load_json(DATA_DIR / "free_resources.json", {"resources": []})
        resources = (
            resource_store.get("resources", [])
            if isinstance(resource_store, dict)
            else resource_store
        )
        if not isinstance(resources, list):
            resources = []
        # Single-tenant eligibility is operator-configured; API clients cannot
        # self-assert student/nonprofit/startup/US-only qualifications.
        tags = [
            tag.strip()
            for tag in os.environ.get("MONEY_OS_VERIFIED_ELIGIBILITY_TAGS", "").split(
                ","
            )
            if tag.strip()
        ]
        commercial_required = (
            os.environ.get("MONEY_OS_COMMERCIAL_USE_REQUIRED", "true").lower() == "true"
        )
        return {
            "ok": True,
            "result": evaluate_opportunity(
                card,
                free_resources=resources,
                user_eligibility_tags=tags,
                commercial_use_required=commercial_required,
            ),
        }
    if operation == "evaluate_resources":
        records = payload.get("resources")
        tags = payload.get("user_eligibility_tags")
        if not isinstance(records, list) or not isinstance(tags, list):
            return {
                "ok": False,
                "error": "resources and user_eligibility_tags must be arrays",
            }
        now = datetime.now(UTC)
        commercial_required = (
            os.environ.get("MONEY_OS_COMMERCIAL_USE_REQUIRED", "true").lower() == "true"
        )
        evaluated = [
            evaluate_free_resource(
                item,
                user_eligibility_tags=tags,
                now=now,
                commercial_use_required=commercial_required,
            )
            for item in records
            if isinstance(item, dict)
        ]
        return {
            "ok": True,
            "resources": evaluated,
            "sections": resource_feed_sections(evaluated),
        }
    if operation == "compare_travel_quotes":
        quotes = payload.get("quotes")
        if not isinstance(quotes, list):
            return {"ok": False, "error": "quotes must be an array"}
        return {"ok": True, "result": compare_travel_quotes(quotes)}
    if operation == "build_travel_package":
        package = payload.get("package")
        if not isinstance(package, dict):
            return {"ok": False, "error": "package must be an object"}
        # Approval claims are never accepted by this proposal endpoint.
        return {"ok": True, "result": build_travel_package(package, approval={})}
    if operation == "match_roles":
        title = payload.get("title", "")
        description = payload.get("description", "")
        if not isinstance(title, str) or not isinstance(description, str):
            return {"ok": False, "error": "title and description must be strings"}
        return {
            "ok": True,
            "matches": match_roles(
                title[:500], description[:8000], limit=payload.get("limit", 5)
            ),
        }
    if operation == "match_roles_batch":
        items = payload.get("items")
        if not isinstance(items, list) or len(items) > 200:
            return {
                "ok": False,
                "error": "items must be an array of at most 200 records",
            }
        matches = []
        for item in items:
            if not isinstance(item, dict):
                matches.append([])
            else:
                matches.append(
                    match_roles(
                        str(item.get("title", ""))[:500],
                        str(item.get("description", ""))[:8000],
                        limit=5,
                    )
                )
        return {"ok": True, "matches": matches}
    if operation == "refresh_free_resources":
        return {"ok": True, "result": refresh_resources()}
    if operation == "list_roles":
        catalog = _load_json(
            ROOT / "money_os/config/earning_roles.catalog.json", {"roles": []}
        )
        return {
            "ok": True,
            "roles": catalog.get("roles", []),
            "catalog_version": catalog.get("catalog_version"),
        }
    return {"ok": False, "error": "unsupported operation"}


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            # ValueError is the documented contract; routes map it to 422.
            raise ValueError("request must be a JSON object")  # noqa: TRY004
        output = handle(payload)
        sys.stdout.write(json.dumps(output, separators=(",", ":"), allow_nan=False))
        return 0 if output.get("ok") else 2
    except Exception as exc:  # noqa: BLE001
        # The failure is reported in the returned result.
        sys.stdout.write(
            json.dumps({"ok": False, "error": str(exc)[:300]}, separators=(",", ":"))
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
