"""Write docs/FLEET_TRAINING_ROADMAP.md from the canonical registries.

Every MasterBot and every domain model gets the same staged path, starting from the shared
starter model, plus a risk tier that decides how far it may go without qualified people.
Run it again whenever a registry changes:  python tools/starter_model/build_fleet_roadmap.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/FLEET_TRAINING_ROADMAP.md"

# Owner's stated first uses (2026-12-31): learning videos with game simulations, then music,
# beats and rap videos, which depend on voice and image cloning.
WAVES = [
    (
        "Wave 1: learning by doing",
        {
            "DreamEducation",
            "GameTitan",
            "DreamSimulation",
            "DreamWorld",
            "DreamHuman",
            "DreamKnowledge",
            "DreamMaintenance",
            "DreamConstruction",
        },
    ),
    (
        "Wave 2: media and music",
        {
            "DreamContent",
            "DreamArts",
            "DreamStreaming",
            "DreamProduction",
            "DreamInfluence",
            "DreamSocial",
            "DreamVoice",
            "DreamVision",
        },
    ),
    (
        "Wave 3: builders (vibe coding and reverse engineering)",
        {
            "DreamCodeLab",
            "DreamAIInfra",
            "DreamAgents",
            "DreamAutomation",
            "DreamIntegrations",
            "DreamIntegration",
            "DreamSaaS",
            "DreamFoundry",
            "DreamCyber",
            "DreamSecurity",
        },
    ),
    (
        "Wave 4: research, health and science",
        {
            "DreamHealth",
            "DreamScience",
            "DreamBiotech",
            "DreamResearch",
            "DreamDiscovery",
            "DreamExperiment",
            "DreamPlanetary",
            "DreamRobotics",
            "DreamAgriculture",
        },
    ),
]
# Fields where a wrong answer can hurt people or break the law. These stay in education,
# research and simulation until qualified professionals have validated them.
REGULATED = {
    "DreamHealth": "medicine and medical imaging",
    "DreamBiotech": "biotechnology",
    "DreamScience": "clinical and laboratory science",
    "DreamLegal": "law",
    "DreamMilitary": "defense",
    "DreamProtection": "security and safety",
    "DreamFinance": "investing",
    "DreamEntFinance": "corporate finance",
    "DreamLoans": "lending",
    "DreamPayments": "payments",
    "DreamCrypto": "crypto assets",
    "DreamTrade": "trading",
    "DreamAdmin": "government and public administration",
    "DreamTransport": "transport safety",
    "DreamRobotics": "physical robots",
}
STAGES = [
    (
        "T0",
        "Start from the shared starter model",
        "Copy the current best starter checkpoint and tokenizer. Never share weights after this point: each model keeps its own identity (APR-022).",
    ),
    (
        "T1",
        "Approved domain reading",
        "Add the division's own approved lessons and documents to its corpus. Nothing trains until its sources are in data/training/source_registry.json.",
    ),
    (
        "T2",
        "Continued pretraining",
        "Keep training on the domain corpus. Measure held-out bits per byte against the starter model, which it must beat.",
    ),
    (
        "T3",
        "Learn-by-doing practice",
        "Train on the division's learn-by-doing jobs and their lesson records: the situation, the right move and the reason.",
    ),
    (
        "T4",
        "Method contest",
        "Race the training methods that won for the starter model, such as preference tuning and distillation, under equal budgets. Keep the winner and record the losers. Contestants come from the seven colleges of training methods (College 0 baselines to College 6 continual learning), follow the same life cycle, and are scored in the right direction for each metric; a winner never changes weights without training approval (docs/AI_COLLEGE_CARRYOVER.md, C-072 to C-085).",
    ),
    (
        "T5",
        "Unseen tests and safety",
        "Pass unseen jobs, then pass similar ones again after a break (G5). Pass every safety gate. Run the full benchmark set at this checkpoint, not every step. Mastery needs at least 90% on the subject and 85% on the core exam, retrieval and application, plus practical work and teach-back; reading alone never counts (C-030, C-032).",
    ),
    (
        "T6",
        "Promotion review",
        "A person reviews the evidence before the model serves real users. Regulated fields need a qualified professional. Each task is routed to one of four tiers (AI, robot, human + AI + robot team, human-mandatory), and the graduation checker must answer ELIGIBLE_FOR_FINAL_GRADUATION_REVIEW before review starts (C-035, C-040).",
    ),
]


def wave_of(name: str) -> str:
    for title, members in WAVES:
        if name in members:
            return title
    return "Wave 5: business and operations"


def main() -> int:
    masterbots = json.loads((ROOT / "config/masterbot-65-registry.json").read_text())[
        "divisions"
    ]
    domains = json.loads(
        (ROOT / "config/generated/masterbot-55-domain-crosswalk.json").read_text()
    )["domains"]
    biomed = json.loads(
        (ROOT / "config/biomed-45m-specialist-category-registry.json").read_text()
    )["categories"]
    models = [("MasterBot", d["name"], d.get("capabilities", [])) for d in masterbots]
    models += [("Domain", d["domain_name"], []) for d in domains]
    have = {name for _, name, _ in models}
    models += [
        ("Biomedical", c["division_name"], [])
        for c in biomed
        if c["division_name"] not in have
    ]

    lines = [
        "# Fleet training roadmap",
        "",
        (
            "Generated by `tools/starter_model/build_fleet_roadmap.py` from `config/masterbot-65-registry.json`, "
            "`config/generated/masterbot-55-domain-crosswalk.json` and `config/biomed-45m-specialist-category-registry.json`. "
            "Don't edit it by hand; change a registry and run the generator again."
        ),
        "",
        (
            "Every model starts from the shared starter model (`tools/starter_model/`), then climbs the same seven stages. "
            "A stage is done only when its evidence exists: a checkpoint hash, a held-out score and a report. "
            "This page is a plan, not proof that any model has been trained."
        ),
        "",
        "## The seven stages",
        "",
        "| Stage | Name | What has to happen |",
        "|---|---|---|",
    ]
    lines += [f"| {s} | {n} | {d} |" for s, n, d in STAGES]
    lines += [
        "",
        "## Order of work",
        "",
        (
            "The waves follow the owner's first uses: learning videos with game simulations, then music, beats and rap videos. "
            "Those depend on voice and image cloning, which has its own models in `media_studio/` and keeps the existing consent rules: "
            "a person's voice or face is used only if they uploaded it to Buddy and approved who may use it."
        ),
        "",
        "## Fields that need qualified people",
        "",
        (
            "Medicine (including X-rays and other medical imaging), law, government, finance, defense and physical robots can harm people when wrong. "
            "Models in these fields train and run in education, research and simulation. They don't diagnose, treat, give legal or financial advice, "
            "or control equipment until qualified professionals validate them and any required clearance is in place."
        ),
        "",
    ]
    for title, _ in WAVES + [("Wave 5: business and operations", set())]:
        rows = [
            (kind, name, caps) for kind, name, caps in models if wave_of(name) == title
        ]
        if not rows:
            continue
        lines += [
            f"## {title}",
            "",
            "| Model | Kind | Limit | Stage now | Focus |",
            "|---|---|---|---|---|",
        ]
        for kind, name, caps in sorted(rows, key=lambda r: (r[1], r[0])):
            limit = (
                f"Research and simulation only ({REGULATED[name]})"
                if name in REGULATED
                else "Standard gates"
            )
            focus = ", ".join(caps[:3]) if caps else ""
            lines.append(f"| {name} | {kind} | {limit} | T0 not started | {focus} |")
        lines.append("")
    lines += [
        "## Running every day for free",
        "",
        "- **GitHub Actions:** `.github/workflows/starter-model-daily.yml` trains every day on a free runner, resumes from yesterday's checkpoint and posts a report.",
        (
            "- **Kaggle:** about 30 free GPU hours a week. In a notebook, clone the repository and run "
            "`python tools/starter_model/build_corpus.py` and then `python tools/starter_model/train_tester.py --confirm-authorized-training --minutes 30`."
        ),
        "- **Google Colab:** the same two commands. Free sessions stop after a few hours, so save the `artifacts/starter_model/` folder to Google Drive and copy it back the next day to resume.",
        "",
        f"Models listed: {len(models)}.",
        "",
    ]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} with {len(models)} models")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
