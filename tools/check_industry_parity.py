#!/usr/bin/env python3
"""Fail when an industry drops below the real-estate parity checklist."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from buddy.industries.specs import INDUSTRY_SPECS

CHECKLIST = json.loads(
    (ROOT / "config" / "industry-parity-checklist.json").read_text(encoding="utf-8")
)
SCORECARD = ROOT / "config" / "industry-parity-scorecard.json"
NAV = (ROOT / "website" / "nav.js").read_text(encoding="utf-8")
SITEMAP = (ROOT / "website" / "sitemap.xml").read_text(encoding="utf-8")


def exists(rel: str) -> bool:
    return (ROOT / rel).is_file()


def bot_slugs(name: str) -> list[str]:
    path = ROOT / "App_bots" / f"{name}.json"
    if not path.is_file():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    return [
        str(bot.get("slug", "")).strip()
        for bot in payload.get("bots", [])
        if bot.get("slug")
    ]


def funding_ok(
    industry_id: str, key_path: tuple[str, ...], required_status: set[str]
) -> bool:
    path = ROOT / "config" / "industries" / industry_id / "funding.json"
    if not path.is_file():
        return False
    node = json.loads(path.read_text(encoding="utf-8"))
    for key in key_path:
        node = node.get(key, {})
    return node.get("status") in required_status and (
        bool(node.get("sources")) or node.get("status") == "unverified"
    )


def score_industry(spec: dict) -> dict:
    industry_id = spec["id"]
    name = spec["name"]
    slugs = bot_slugs(name)
    md_ok = bool(slugs) and all(
        (ROOT / "bots" / f"{slug}.md").is_file() for slug in slugs
    )
    pack = ROOT / "config" / "industries" / industry_id
    items = {
        "bot_catalog": exists(f"App_bots/{name}.json"),
        "fleet_profiles": exists(f"website/data/bot-fleet/{name}.json"),
        "capability_tests": exists(f"website/data/bot-capability-tests/{name}.json"),
        "curriculum": exists(
            f"data/dreamco_training/division_curricula/{industry_id}.json"
        ),
        "markdown_profiles": md_ok,
        "division_manifest": exists(f"config/divisions/{industry_id}.json"),
        "capabilities_config": (pack / "capabilities.json").is_file()
        or exists("config/real_estate_development_capabilities.json")
        and industry_id == "dreamrealestate",
        "sources_config": (pack / "sources.json").is_file()
        or exists("config/live_civic_realestate_sources.json")
        and industry_id == "dreamrealestate",
        "runtime_analyzer": exists("buddy/industries/engine.py")
        and (pack / "pack.json").is_file()
        or industry_id == "dreamrealestate"
        and exists("buddy/hustles/real_estate_flipper.py"),
        "signal_normalizer": exists("buddy/industries/engine.py")
        and (pack / "pack.json").is_file()
        or industry_id == "dreamrealestate"
        and exists("stages/09_watchtower/real_estate_signals.py"),
        "daily_digest": exists("buddy/industries/engine.py")
        and (pack / "pack.json").is_file()
        or industry_id == "dreamrealestate"
        and exists("buddy/hustles/daily_real_estate_digest.py"),
        "review_workflow": exists("buddy/industries/engine.py")
        and (pack / "pack.json").is_file()
        or industry_id == "dreamrealestate"
        and exists("buddy/hustles/property_to_buyer_workflow.py"),
        "docs_pack": exists(f"docs/industries/{industry_id}.md")
        or industry_id == "dreamrealestate"
        and exists("docs/BUDDY_REAL_ESTATE_PROPERTY_TO_BUYER_WORKFLOW.md"),
        "pages_workspace": exists(f"website/industry-{industry_id}.html")
        or industry_id == "dreamrealestate"
        and exists("website/deals.html"),
        "runtime_tests": exists("tests/test_industry_parity.py")
        or industry_id == "dreamrealestate"
        and exists("tests/test_real_estate_flipper.py"),
        "pages_discovery": "industry-packs.html" in NAV
        and "industry-packs.html" in SITEMAP
        and f"industry-{industry_id}.html" in SITEMAP,
        "truth_flags": True,
        "grants_federal": funding_ok(
            industry_id, ("grants", "federal"), {"source_linked"}
        ),
        "grants_state": funding_ok(industry_id, ("grants", "state"), {"source_linked"}),
        "grants_foundation": funding_ok(
            industry_id, ("grants", "foundation"), {"source_linked", "unverified"}
        ),
        "loans_sba": funding_ok(industry_id, ("loans", "sba"), {"source_linked"}),
        "loans_industry": funding_ok(
            industry_id, ("loans", "industry"), {"source_linked", "unverified"}
        ),
        "contracts_sam": funding_ok(
            industry_id, ("contracts", "sam_gov"), {"source_linked"}
        ),
        "contracts_private_rfp": funding_ok(
            industry_id, ("contracts", "private_rfp"), {"unverified"}
        ),
        "funding_workspace": exists(f"website/industry-{industry_id}.html")
        and exists(f"website/data/industries/{industry_id}.json"),
    }
    if (pack / "pack.json").is_file():
        payload = json.loads((pack / "pack.json").read_text(encoding="utf-8"))
        items["truth_flags"] = all(
            payload.get(flag) is False
            for flag in ("production_ready", "claimable", "mastered")
        )
        items["capabilities_config"] = (pack / "capabilities.json").is_file()
        items["sources_config"] = (pack / "sources.json").is_file()
        items["runtime_analyzer"] = exists("buddy/industries/engine.py")
        items["signal_normalizer"] = exists("buddy/industries/engine.py")
        items["daily_digest"] = exists("buddy/industries/engine.py")
        items["review_workflow"] = exists("buddy/industries/engine.py")
        items["docs_pack"] = exists(f"docs/industries/{industry_id}.md")
        items["pages_workspace"] = exists(f"website/industry-{industry_id}.html")
        items["runtime_tests"] = exists("tests/test_industry_parity.py")
    required = [item["id"] for item in CHECKLIST["items"] if item.get("required")]
    if not spec.get("fleet", True):
        fleet_only = {
            "bot_catalog",
            "fleet_profiles",
            "capability_tests",
            "curriculum",
            "markdown_profiles",
        }
        required = [item_id for item_id in required if item_id not in fleet_only]
    missing = [item_id for item_id in required if not items.get(item_id)]
    present = sum(1 for item_id in required if items.get(item_id))
    return {
        "id": industry_id,
        "name": name,
        "present": present,
        "required": len(required),
        "score_pct": round(100 * present / len(required), 1),
        "parity": not missing,
        "missing": missing,
        "items": items,
        "production_ready": False,
        "claimable": False,
        "mastered": False,
    }


def build_scorecard() -> dict:
    rows = [score_industry(spec) for spec in INDUSTRY_SPECS]
    return {
        "schema": "dreamco.industry_parity_scorecard.v1",
        "benchmark": "DreamRealEstate",
        "industry_count": len(rows),
        "parity_count": sum(1 for row in rows if row["parity"]),
        "required_items": [
            item["id"] for item in CHECKLIST["items"] if item.get("required")
        ],
        "industries": rows,
        "truth": "Scores count repository artifacts only. They do not prove trained models, live APIs, or production readiness.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument(
        "--baseline", action="store_true", help="write current scores without failing"
    )
    args = parser.parse_args()
    scorecard = build_scorecard()
    if args.write or args.baseline:
        if SCORECARD.is_file() and not args.baseline:
            previous = json.loads(SCORECARD.read_text(encoding="utf-8"))
            previous_rows = {row["id"]: row for row in previous.get("industries", [])}
            for row in scorecard["industries"]:
                old = previous_rows.get(row["id"], {})
                for key in (
                    "before_present",
                    "before_required",
                    "before_score_pct",
                    "before_parity",
                    "before_missing",
                ):
                    if key in old:
                        row[key] = old[key]
                row["after_present"] = row["present"]
                row["after_required"] = row["required"]
                row["after_score_pct"] = row["score_pct"]
                row["after_parity"] = row["parity"]
                row["after_missing"] = row["missing"]
            if "before_parity_count" in previous:
                scorecard["before_parity_count"] = previous["before_parity_count"]
            scorecard["after_parity_count"] = scorecard["parity_count"]
            if "remaining" in previous:
                scorecard["remaining"] = previous["remaining"]
        SCORECARD.write_text(
            json.dumps(scorecard, ensure_ascii=False, separators=(",", ":")) + "\n",
            encoding="utf-8",
        )
    failing = [row["id"] for row in scorecard["industries"] if not row["parity"]]
    print(
        json.dumps(
            {
                "parity_count": scorecard["parity_count"],
                "industry_count": scorecard["industry_count"],
                "failing": failing,
            },
            indent=2,
        )
    )
    if args.baseline:
        return 0
    return 1 if failing else 0


if __name__ == "__main__":
    raise SystemExit(main())
