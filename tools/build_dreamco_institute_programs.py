#!/usr/bin/env python3
"""Build one personalized DreamCo Institute program for each of the 120 divisions and MasterBots.

Every sentence comes from the reviewed division profiles and MasterBot contracts. A program is a
study plan: it does not show that a person, model, or robot has learned anything.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config" / "dreamco-institute-academic-catalog.json"
PATHS = ROOT / "config" / "buddy-division-masterbot-learning-paths.json"
CONTRACTS = ROOT / "config" / "masterbot-65-mission-contracts.json"
OUTPUT = ROOT / "website" / "data" / "dreamco-institute-programs.json"

# Academic homes for the 20 shared MasterBots, which have no division to inherit one from.
SHARED_COLLEGES = {
    "DreamResearch": "cognitive",
    "DreamBenchmark": "cognitive",
    "DreamKnowledge": "cognitive",
    "DreamEvolution": "cognitive",
    "DreamIntegration": "cognitive",
    "DreamReason": "cognitive",
    "DreamExperiment": "cognitive",
    "DreamDiscovery": "cognitive",
    "DreamWorld": "robotics",
    "DreamVision": "robotics",
    "DreamSimulation": "robotics",
    "DreamSecurity": "trust",
    "DreamQuality": "trust",
    "DreamVoice": "human",
    "DreamHuman": "human",
    "DreamProduct": "enterprise",
    "DreamOperations": "enterprise",
    "DreamStrategy": "enterprise",
    "DreamResource": "enterprise",
    "DreamFuture": "enterprise",
}

LEARNERS = [
    {
        "id": "person",
        "label": "Person",
        "how": "Read, try it yourself, then explain it in your own words. Go at your own pace.",
        "proof": "Your own notes, finished practice work, and a short teach-back.",
    },
    {
        "id": "ai",
        "label": "AI agent or bot",
        "how": "Work in a sandbox with test data. Log every tool call, and stop at approval gates.",
        "proof": "Logged runs on tasks the agent has not seen, checked by someone else.",
    },
    {
        "id": "robot",
        "label": "Robot",
        "how": "Pass in simulation first. Move to hardware only with a person present and an emergency stop.",
        "proof": "Simulation logs, safety-limit checks, and a supervised demonstration.",
    },
]


def read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def clause(text: str) -> str:
    return text.strip().rstrip(".")


def semesters(focus: list[str], outcome: str, boundary: str) -> list[dict[str, Any]]:
    """Seven stages, matching the approved ordered learning path, written around this program."""
    first, second, third = focus[0], focus[1], focus[2]
    last = focus[-1]
    everything = ", ".join(focus)
    return [
        {
            "stage": "G0",
            "title": "Orientation: mission and limits",
            "learn": f"What this program is for, and its limit: {clause(boundary)}.",
            "do": "Sort ten sample requests into: do it, do not do it, or ask a person.",
        },
        {
            "stage": "G1",
            "title": f"Foundations of {first}",
            "learn": f"The key words, rules, and standards behind {first} and {second}.",
            "do": f"Make a one-page guide to {first}, naming a source for each fact.",
        },
        {
            "stage": "G2",
            "title": f"Tools for {second}",
            "learn": f"The software and data used for {second}, what each costs, and what access it needs.",
            "do": f"Build a small {second} example with made-up data.",
        },
        {
            "stage": "G3",
            "title": f"Real work: {third}",
            "learn": f"How {third} runs from request to finished result, including what goes wrong.",
            "do": f"Finish one realistic {third} case and have a person review it.",
        },
        {
            "stage": "G4",
            "title": "Bringing it together",
            "learn": f"How these fit together: {everything}.",
            "do": f"Solve one case that needs both {first} and {last}. Say what you are unsure about.",
        },
        {
            "stage": "G5",
            "title": "Tested on something new",
            "learn": f"How to check {last} work fairly, using problems you have not practiced.",
            "do": "Pass an unseen task, then pass a similar one again after a break.",
        },
        {
            "stage": "G6",
            "title": "Capstone and teach-back",
            "learn": f"How to show the program outcome: {clause(outcome)}.",
            "do": f"Defend a capstone project to a reviewer, then teach a lesson on {first}.",
        },
    ]


# MasterBots train and direct other workers, so they practice coaching instead of the hands-on task.
TRAINER_PRACTICE = (
    "Sort ten sample requests into: take it, pass it to a specialist, or ask a person.",
    "Write a quiz on {first} with an answer key and a source for each answer.",
    "Choose the safest {second} tool for a new helper, and list the access it must not have.",
    "Give a practice helper a task in {third}, then write feedback that would fix its mistakes.",
    "Plan one case that needs helpers for both {first} and {last}, with a check at each handoff.",
    "Grade unseen {last} work with a rubric, and compare your grades with a second reviewer.",
    "Defend a capstone project to a reviewer, then coach a beginner through {first}.",
)


def program(
    kind: str, key: str, name: str, college: dict[str, Any], profile: dict[str, Any]
) -> dict[str, Any]:
    focus = profile["focus_areas"]
    if len(focus) < 3:
        raise ValueError(f"{name} needs at least three focus areas")
    plan = semesters(focus, profile["outcome"], profile["boundary"])
    if kind == "masterbot":
        words = {
            "first": focus[0],
            "second": focus[1],
            "third": focus[2],
            "last": focus[-1],
        }
        for row, practice in zip(plan, TRAINER_PRACTICE, strict=True):
            row["do"] = practice.format(**words)
    return {
        "id": f"{kind}-{key}",
        "kind": kind,
        "name": name,
        "college_id": college["id"],
        "college": college["name"],
        "mission": profile["mission"],
        "for": profile["users"],
        "outcome": profile["outcome"],
        "boundary": profile["boundary"],
        "focus_areas": focus,
        "courses": [course["code"] for course in college["courses"]],
        "track": "Trainer track" if kind == "masterbot" else "Hands-on track",
        "semesters": plan,
    }


def build() -> dict[str, Any]:
    catalog, paths = read(CATALOG), read(PATHS)
    colleges = {row["id"]: row for row in catalog["colleges"]}
    homes = {
        row["domain_id"]: row["academic_college_id"]
        for row in catalog["division_crosswalk"]["academic_assignments"]
    }
    programs = [
        program(
            "division",
            row["division_id"],
            row["division_name"],
            colleges[homes[row["division_id"]]],
            {
                "mission": row["purpose"],
                "users": row["serves"],
                "outcome": row["outcome"],
                "boundary": row["boundary"],
                "focus_areas": row["focus_areas"],
            },
        )
        for row in paths["divisions"]
    ]
    domains = {
        row["masterbot_id"]: row["division_mapping"].get("domain_id")
        for row in paths["masterbot_lanes"]
    }
    for row in read(CONTRACTS)["divisions"]:
        domain = domains[row["masterbot_id"]]
        home = (
            homes[domain] if domain in homes else SHARED_COLLEGES[row["masterbot_name"]]
        )
        programs.append(
            program(
                "masterbot",
                f"{row['masterbot_id']:03d}",
                row["masterbot_name"],
                colleges[home],
                {
                    "mission": row["mission"],
                    "users": row["serves"],
                    "outcome": row["outcome"],
                    "boundary": row["authority_boundary"],
                    "focus_areas": row["focus_areas"],
                },
            )
        )
    kinds = [row["kind"] for row in programs]
    if (kinds.count("division"), kinds.count("masterbot")) != (55, 65):
        raise ValueError("Expected 55 division programs and 65 MasterBot programs")
    return {
        "schema": "dreamco.institute.programs.v1",
        "truth_boundary": (
            "These are study plans, not proof of learning. DreamCo is not an accredited "
            "school, and no model or robot has completed a program."
        ),
        "learners": LEARNERS,
        "programs": programs,
    }


def render(payload: dict[str, Any]) -> str:
    """One program per line, so a changed program is a one-line difference."""
    head = {key: value for key, value in payload.items() if key != "programs"}
    rows = ",\n".join(
        json.dumps(row, ensure_ascii=False) for row in payload["programs"]
    )
    return json.dumps(head, ensure_ascii=False)[:-1] + f', "programs": [\n{rows}\n]}}\n'


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rendered = render(build())
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != rendered:
            raise SystemExit(f"stale generated programs: {OUTPUT.relative_to(ROOT)}")
        return 0
    OUTPUT.write_text(rendered, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
