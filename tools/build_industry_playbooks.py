#!/usr/bin/env python3
"""Build website/data/industry-playbooks.json from config/industry_playbooks/*.txt.

Real estate types, steps and approval gates come from
config/real_estate_development_capabilities.json and its specialist team from
docs/real_estate/BUDDY_REAL_ESTATE_DEVELOPMENT.md, so there is one owner for them.
Bots come from App_bots/. A listed bot is a declared profile, not a proven one.
Use --check to fail when the generated file is stale.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "config" / "industry_playbooks"
OUTPUT = ROOT / "website" / "data" / "industry-playbooks.json"
RE_CONFIG = ROOT / "config" / "real_estate_development_capabilities.json"
RE_DOC = ROOT / "docs" / "real_estate" / "BUDDY_REAL_ESTATE_DEVELOPMENT.md"
SPECIAL = {"hoa": "HOA", "kpi": "KPI"}


def items(text: str) -> list[str]:
    return [part.strip() for part in text.split(";") if part.strip()]


def words(key: str) -> str:
    return SPECIAL.get(key, key.replace("_", " "))


def parse(text: str) -> list[dict]:
    sectors: list[dict] = []
    for line in filter(None, map(str.strip, text.splitlines())):
        if line.startswith("@"):
            key, name, naics, icon, divisions = [p.strip() for p in line[1:].split("|")]
            sectors.append(
                {
                    "id": key,
                    "name": name,
                    "naics": naics,
                    "icon": icon,
                    "divisions": [d.strip() for d in divisions.split(",")],
                }
            )
            continue
        field, value = line.split(":", 1)
        sector, value = sectors[-1], value.strip()
        if field == "inputs":
            sector["inputs"] = [
                dict(zip(("id", "label", "value"), (a, b, float(c))))
                for a, b, c in (i.split("=") for i in items(value))
            ]
        elif field == "calc":
            sector["calculations"] = [
                dict(zip(("label", "unit", "formula"), c.split("|")))
                for c in items(value)
            ]
        elif field == "aim":
            sector["aim"] = value
        else:
            sector[field] = items(value)
    return sectors


def bots_for(division: str) -> list[dict]:
    path = ROOT / "App_bots" / f"{division}.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data if isinstance(data, list) else data.get("bots", [])
    return [
        {"slug": b["slug"], "name": b["displayName"], "division": division}
        for b in rows
    ]


def build() -> dict:
    core = json.loads((SOURCE / "shared.json").read_text(encoding="utf-8"))
    sectors = [
        s
        for f in sorted(SOURCE.glob("*.txt"))
        for s in parse(f.read_text(encoding="utf-8"))
    ]
    for sector in sectors:
        if sector["id"] == "real-estate":
            config = json.loads(RE_CONFIG.read_text(encoding="utf-8"))
            sector["types"] = [
                words(t)
                for t in config["residential_property_types"]
                + config["commercial_property_types"]
            ]
            sector["steps"] = [words(s) for s in config["lifecycle"]]
            sector["gates"] = [words(g) for g in config["approval_gates"]]
            team = (
                RE_DOC.read_text(encoding="utf-8")
                .split("## Specialist team", 1)[1]
                .split("\n## ", 1)[0]
            )
            sector["targetTeam"] = re.findall(r"^- (.+)$", team, re.MULTILINE)
            sector["tools"] = core["realEstateTools"]
            sector["sharedSteps"] = sector["sharedGates"] = False
        else:
            sector["sharedSteps"] = sector["sharedGates"] = True
        sector["bots"] = [bot for d in sector["divisions"] for bot in bots_for(d)]
    return {
        "schema": "dreamco.industry_playbooks.v1",
        "generator": "tools/build_industry_playbooks.py",
        "truthBoundary": core["truthBoundary"],
        "sharedSteps": core["steps"],
        "sharedGates": core["gates"],
        "sharedInputs": core["inputs"],
        "sharedCalculations": core["calculations"],
        "sectors": sectors,
    }


def main() -> int:
    text = json.dumps(build(), ensure_ascii=False, separators=(",", ":")) + "\n"
    if "--check" in sys.argv:
        ok = OUTPUT.exists() and OUTPUT.read_text(encoding="utf-8") == text
        print(
            "industry playbooks:",
            "current" if ok else "stale; run tools/build_industry_playbooks.py",
        )
        return 0 if ok else 1
    OUTPUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
