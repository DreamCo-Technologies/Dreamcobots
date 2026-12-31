"""Generate 1,560 deterministic synthetic curriculum templates.

These are task templates, not independently sourced educational content or proof
of subject-matter competence. Holdout records are disjoint by deterministic ID.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

DEPARTMENTS = [
    "Computing & AI",
    "Engineering & Robotics",
    "Physical & Life Sciences",
    "Health & Medicine",
    "Law, Policy & Governance",
    "Business, Finance & Operations",
    "Humanities & Communication",
    "Skilled Trades & Field Execution",
]
TECH_TIERS = [
    "Tier 1: Circuits & Electronics",
    "Tier 2: Embedded C & Firmware",
    "Tier 3: Operating Systems & Runtime",
    "Tier 4: Programming & Algorithms",
    "Tier 5: Full-Stack Cloud & APIs",
    "Tier 6: Robotics & Kinematics",
]
DIVISIONS = [
    "CommandCore",
    "DreamAIInfra",
    "DreamAgents",
    "DreamAutomation",
    "DreamCodeLab",
    "DreamData",
    "DreamSecurity",
    "DreamCloud",
    "DreamEdge",
    "DreamMarket",
    "DreamGlobal",
    "DreamEmpire",
    "DreamOps",
    "DreamResearch",
    "DreamBenchmark",
    "DreamKnowledge",
    "DreamEvolution",
    "DreamReason",
    "DreamDiscovery",
    "DreamFuture",
    "DreamAdmin",
    "DreamBizLaunch",
    "DreamFinance",
    "DreamEntFinance",
    "DreamLoans",
    "DreamPayments",
    "DreamSalesPro",
    "DreamAffiliate",
    "DreamAgency",
    "DreamFranchise",
    "DreamSaaS",
    "DreamProServices",
    "DreamTrade",
    "DreamRetail",
    "DreamLogistics",
    "DreamRealEstate",
    "DreamConstruction",
    "DreamEnergy",
    "DreamAgri",
    "DreamProduction",
    "DreamTransport",
    "DreamFood",
    "DreamProtection",
    "DreamMilitary",
    "DreamRobotics",
    "DreamEducation",
    "DreamScience",
    "DreamHealth",
    "DreamPersonalCare",
    "DreamLegal",
    "DreamArts",
    "DreamContent",
    "DreamInfluence",
    "DreamSocial",
    "GameTitan",
    "MasterBot-Architect",
    "MasterBot-Auditor",
    "MasterBot-Trainer",
    "MasterBot-Compiler",
    "MasterBot-Kernel",
    "MasterBot-Safety",
    "MasterBot-Router",
    "MasterBot-Verifier",
    "MasterBot-Distiller",
    "MasterBot-Provost",
]
MODES = {
    "AI_LEAD": "AI performs digital analysis and proposes a verifiable plan; external actions remain permission-gated.",
    "ROBOT_LEAD": "A robot performs physical actions only within approved motion, sensor, and emergency-stop constraints.",
    "HUMAN_LEAD": "A qualified human owns judgment, consent, accountability, and safety-critical decisions.",
    "COLLABORATIVE": "AI plans, the robot performs approved physical steps, and a human supervises safety and exceptions.",
}
LICENSE = "DREAMCO_GENERATED_INTERNAL"


def build_records():
    records = []
    for division_index, division in enumerate(DIVISIONS):
        department = DEPARTMENTS[division_index % len(DEPARTMENTS)]
        for tier in TECH_TIERS:
            for mode, responsibility in MODES.items():
                identity = f"{division}|{tier}|{mode}"
                digest = hashlib.sha256(identity.encode()).hexdigest()
                split = "holdout" if int(digest[:8], 16) % 10 == 0 else "train"
                records.append(
                    {
                        "id": f"dreamco-{digest[:16]}",
                        "division": division,
                        "department": department,
                        "technical_tier": tier,
                        "execution_mode": mode,
                        "license": LICENSE,
                        "prompt": f"[{mode}] Division: {division}. Department: {department}. Tier: {tier}. Define scope, assumptions, risks, approval gates, and measurable acceptance tests.",
                        "completion": json.dumps(
                            {
                                "mode": mode,
                                "division": division,
                                "department": department,
                                "tier": tier,
                                "responsibility": responsibility,
                                "acceptance": [
                                    "validate input",
                                    "enforce permissions",
                                    "record evidence",
                                    "fail closed on uncertainty",
                                ],
                            },
                            sort_keys=True,
                        ),
                        "split": split,
                    }
                )
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/curriculum"))
    out = parser.parse_args().output
    out.mkdir(parents=True, exist_ok=True)
    records = build_records()
    for split in ("train", "holdout"):
        rows = [r for r in records if r["split"] == split]
        path = out / f"universal_{split}.jsonl"
        path.write_text(
            "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows),
            encoding="utf-8",
        )
        print(f"{split}: {len(rows)} -> {path}")
    print(f"divisions={len(DIVISIONS)} total_records={len(records)}")


if __name__ == "__main__":
    main()
