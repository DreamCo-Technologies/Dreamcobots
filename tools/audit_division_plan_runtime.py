"""Read-only planned division feature inventory and optional trusted offline smoke.

The four roster layers are deliberately separate. A feature declaration and
generic smoke do not prove that the feature works, a model learned it, or a
division is production ready.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

from buddy.fleet_runtime.executor import FleetExecutor
from buddy.fleet_runtime.smoke import generic_smoke

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    "config/division-reconciliation-policy.json",
    "config/generated/masterbot-55-domain-crosswalk.json",
    "config/masterbot-65-registry.json",
    "config/bots/division-manifests.generated.json",
    "config/bots/bot-manifests.generated.json",
)
ENGINES = frozenset({"analysis", "classification", "drafting", "workflow"})


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _git(*args: str) -> bytes:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, timeout=30
    ).stdout


def _unique(rows: list[dict], key: str) -> dict:
    result = {row[key]: row for row in rows}
    if len(result) != len(rows):
        raise ValueError(f"duplicate inventory identity: {key}")
    return result


def feature_state(capability: dict, manifests: dict[str, dict], division: str) -> str:
    """Metadata linkage only; generic tests are never feature-level verification."""
    slug, name = capability.get("source_bot_slug"), capability.get("name")
    if not isinstance(slug, str) or not isinstance(name, str) or not name.strip():
        return "INVALID_DECLARATION"
    manifest = manifests.get(slug)
    if not manifest:
        return "MISSING_SOURCE_BOT"
    if manifest.get("division") != division:
        return "SOURCE_BOT_DIVISION_MISMATCH"
    if name not in manifest.get("capabilities", []):
        return "NOT_LINKED_TO_EXPANDED_RUNTIME_PROFILE"
    return "DECLARATION_LINKED_NOT_FEATURE_TESTED"


def _smoke(
    executor: FleetExecutor, bots: dict, division: dict, name: str
) -> list[dict]:
    smoke = []
    seen = set()
    selected = division.get("smoke_bots", [])
    if (
        not isinstance(selected, list)
        or len(selected) > len(ENGINES)
        or any(not isinstance(slug, str) for slug in selected)
    ):
        return [{"status": "INVALID_SMOKE_SELECTION"}]
    for slug in selected:
        candidate = bots.get(slug, {})
        engine = candidate.get("engine")
        if (
            candidate.get("division") != name
            or engine not in ENGINES
            or engine in seen
            or candidate.get("run") != "allowed"
        ):
            smoke.append({"bot": slug, "status": "BLOCKED_OR_UNMAPPED"})
            continue
        seen.add(engine)
        result = generic_smoke(executor, slug)
        status = "PASS_GENERIC_OFFLINE" if result["passed"] else "FAIL_GENERIC_OFFLINE"
        smoke.append(
            {
                "bot": slug,
                "status": status,
                "run_id": result.get("run_id"),
            }
        )
    return smoke


def audit(
    *,
    run_smoke: bool = False,
    selected_division: str | None = None,
    feature_offset: int = 0,
) -> dict[str, Any]:
    policy, crosswalk, masters, runtime, compact = [
        _json(ROOT / path) for path in SOURCES
    ]
    domains = _unique(crosswalk["domains"], "domain_name")
    masterbots = _unique(masters["divisions"], "id")
    runtime_rows = _unique(runtime["divisions"], "name")
    bots = _unique(compact["bots"], "slug")
    supplemental = set(policy["additional_divisions"])
    configs = sorted((ROOT / "config/divisions").glob("*.json"))
    if any(path.is_symlink() for path in configs):
        raise ValueError("symlinked plan refused")
    if any(
        policy["additional_divisions"][name].get("portfolio") != f"App_bots/{name}.json"
        for name in supplemental
    ):
        raise ValueError("unexpected supplemental portfolio path")
    configured: dict[str, dict] = {}
    for path in configs:
        data = _json(path)
        name = data["identity"]["division"]
        if name in configured:
            raise ValueError("duplicate division plan")
        configured[name] = data
    if (
        len(configured) != 45
        or len(supplemental) != 10
        or set(configured) & supplemental
        or set(domains) != set(configured) | supplemental
    ):
        raise ValueError("canonical program/domain inventory mismatch")
    if set(masterbots) != set(range(1, 66)):
        raise ValueError("MasterBot identities must be exactly 1-65")
    if (
        type(feature_offset) is not int
        or feature_offset < 0
        or (selected_division is None and feature_offset)
    ):
        raise ValueError("invalid feature page offset")
    if selected_division is not None and selected_division not in domains:
        raise ValueError("unknown domain division")
    executor = FleetExecutor(collection=compact, env={}, customizations={})
    manifests = {slug: executor.manifest(slug) for slug in bots}
    checks = []
    for name in sorted(domains):
        plan = configured.get(name)
        division = runtime_rows.get(name)
        declared = plan["capabilities"] if plan else []
        if len(declared) > 10_000:
            raise ValueError("division feature inventory exceeds audit bound")
        if len({item["id"] for item in declared}) != len(declared):
            raise ValueError("duplicate planned feature ID")
        detail = [
            {"feature_id": item["id"], "status": feature_state(item, manifests, name)}
            for item in declared
        ]
        counts = Counter(item["status"] for item in detail)
        # Only fixed synthetic generic smoke tasks, allowed manifest entries,
        # and one known engine per division; never invoke arbitrary code.
        smoke = (
            _smoke(executor, bots, division, name)
            if run_smoke
            and division
            and (selected_division is None or name == selected_division)
            else []
        )
        portfolio_present = None
        if name in supplemental:
            portfolio_present = (
                ROOT / policy["additional_divisions"][name]["portfolio"]
            ).is_file()
        next_offset = (
            feature_offset + 200 if feature_offset + 200 < len(detail) else None
        )
        checks.append(
            {
                "domain": name,
                "kind": "canonical_program" if plan else "supplemental_domain",
                "planned_features": len(declared) if plan else None,
                "metadata_linkage": dict(sorted(counts.items())),
                "feature_runtime_verified_by_this_audit": 0,
                "supplemental_portfolio_present": portfolio_present,
                "runtime_inventory_present": division is not None,
                "generic_smoke": smoke,
                "domain_readiness": "NOT_PRODUCTION_VERIFIED",
                **(
                    {
                        "feature_details": detail[
                            feature_offset : feature_offset + 200
                        ],
                        "feature_next_offset": next_offset,
                    }
                    if name == selected_division
                    else {}
                ),
            }
        )
    source_digests = {
        path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
        for path in [
            *SOURCES,
            "tools/audit_division_plan_runtime.py",
            "buddy/fleet_runtime/executor.py",
            "buddy/fleet_runtime/smoke.py",
            "buddy/fleet_runtime/engines.py",
            *(p.relative_to(ROOT).as_posix() for p in configs),
        ]
    }
    return {
        "schema": "dreamco.division_plan_runtime_audit.v1",
        "head_sha": _git("rev-parse", "HEAD").decode().strip(),
        "tracked_worktree_changed": bool(
            _git("status", "--porcelain", "--untracked-files=no")
        ),
        "source_sha256": source_digests,
        "canonical_programs": len(configured),
        "supplemental_domains": len(supplemental),
        "domain_divisions": len(domains),
        "masterbot_lanes": len(masterbots),
        "shared_platform_lanes": 20,
        "runtime_divisions": len(runtime_rows),
        "adjacent_runtime_divisions": sorted(set(runtime_rows) - set(domains)),
        "adjacent_runtime_smoke": {
            name: _smoke(executor, bots, runtime_rows[name], name)
            for name in sorted(set(runtime_rows) - set(domains))
            if run_smoke and selected_division is None
        },
        "independent_platform_runtime_verified": 0,
        "production_ready": False,
        "divisions": checks,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-smoke", action="store_true")
    parser.add_argument("--division")
    parser.add_argument("--feature-offset", type=int, default=0)
    args = parser.parse_args()
    print(
        json.dumps(
            audit(
                run_smoke=args.run_smoke,
                selected_division=args.division,
                feature_offset=args.feature_offset,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
