"""Build the end-to-end launch plan from its source and the repository itself.

Source: config/end-to-end-plan-source.json
Outputs: config/generated/end-to-end-plan.json and docs/BUDDY_END_TO_END_LAUNCH_PLAN.md
Run with --check in CI to fail when either output is stale or the plan breaks its own rules.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "config/end-to-end-plan-source.json"
JSON_OUT = ROOT / "config/generated/end-to-end-plan.json"
DOC_OUT = ROOT / "docs/BUDDY_END_TO_END_LAUNCH_PLAN.md"
STATES = ("REAL", "PARTIAL", "SPEC-ONLY", "CONTRADICTORY")


def markdown_files() -> list[str]:
    listed = subprocess.run(
        ["git", "ls-files", "*.md"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return sorted(
        path
        for path in listed.splitlines()
        if path != DOC_OUT.relative_to(ROOT).as_posix()
    )


def problems(source: dict) -> list[str]:
    found = []
    helpers = set(source["helpers"])
    tasks = {task["id"]: task for task in source["tasks"]}
    milestones = [m["id"] for m in source["milestones"]]
    for area in source["areas"]:
        if area["state"] not in STATES:
            found.append(f"{area['id']}: unknown state {area['state']}")
        missing = [path for path in area["evidence"] if not (ROOT / path).exists()]
        if missing:
            found.append(f"{area['id']}: evidence path missing: {', '.join(missing)}")
    for task in source["tasks"]:
        if task["owner"] not in helpers:
            found.append(f"{task['id']}: unknown owner {task['owner']}")
        if task["size"] not in source["sizes"] or not task["done_when"].strip():
            found.append(f"{task['id']}: needs a size and a done-when check")
        for before in task["after"]:
            if before not in tasks:
                found.append(f"{task['id']}: waits for unknown task {before}")
            elif milestones.index(tasks[before]["milestone"]) > milestones.index(
                task["milestone"]
            ):
                found.append(
                    f"{task['id']}: waits for {before}, which is in a later milestone"
                )
    seen, active = set(), set()

    def visit(name: str) -> None:
        if name in active:
            found.append(f"tasks wait for each other in a loop at {name}")
            return
        if name in seen or name not in tasks:
            return
        active.add(name)
        for before in tasks[name]["after"]:
            visit(before)
        active.discard(name)
        seen.add(name)

    for name in tasks:
        visit(name)
    load = helper_load(source)
    total = sum(load.values())
    for helper, units in load.items():
        if units / total > source["max_share_per_helper"]:
            found.append(
                f"{helper} has {units} of {total} work units, over the share limit"
            )
    for helper in helpers:
        if helper not in source["first_prompts"]:
            found.append(f"{helper} has no first prompt")
    return found


def helper_load(source: dict) -> dict[str, int]:
    load = Counter({helper: 0 for helper in source["helpers"]})
    for task in source["tasks"]:
        load[task["owner"]] += source["sizes"][task["size"]]
    return dict(load)


def count_markdown(source: dict) -> dict:
    """Count Markdown files per area now. Saved into the source by --recount."""
    files = markdown_files()
    counts = Counter()
    for path in files:
        lowered = path.lower()
        home = next(
            (
                area["id"]
                for area in source["areas"]
                if re.search(area["pattern"], lowered)
            ),
            "other",
        )
        counts[home] += 1
    return {
        "total": len(files),
        "by_area": {area["id"]: counts[area["id"]] for area in source["areas"]}
        | {"other": counts["other"]},
    }


def build(source: dict) -> dict:
    # The counts are a dated snapshot, so adding a document elsewhere never makes this check fail.
    snapshot = source.get("markdown_snapshot") or count_markdown(source)
    states = Counter(area["state"] for area in source["areas"])
    return {
        "schema": "dreamco.end_to_end_plan.v1",
        "checked": source["checked"],
        "base_commit": source["base_commit"],
        "markdown_files": snapshot["total"],
        "markdown_by_area": snapshot["by_area"],
        "area_states": {state: states[state] for state in STATES},
        "areas": [
            {key: area[key] for key in ("id", "name", "state", "why", "evidence")}
            for area in source["areas"]
        ],
        "milestones": source["milestones"],
        "tasks": source["tasks"],
        "helper_load": helper_load(source),
        "owner_only": source["owner_only"],
        "not_yet": source["not_yet"],
        "truth_boundary": "This is a plan. A task is done only when its done-when check passes on main.",
    }


def render(source: dict, plan: dict) -> str:
    lines = [
        "# Buddy end-to-end launch plan",
        "",
        f"Built by `tools/build_end_to_end_plan.py` from `config/end-to-end-plan-source.json` on {plan['checked']}, at commit {plan['base_commit']}. Change the source and rerun the tool; never edit this page by hand.",
        "",
        "## The short version",
        "",
        (
            f"The repository has {plan['markdown_files']:,} Markdown files. Grouped into {len(plan['areas'])} product areas, "
            f"{plan['area_states']['REAL']} are real end to end, {plan['area_states']['PARTIAL']} are partly built, "
            f"{plan['area_states']['SPEC-ONLY']} are only written plans, and {plan['area_states']['CONTRADICTORY']} contradicts itself."
        ),
        "",
        "Nothing is ready for a paying stranger yet. The fastest honest route to money is three services a person checks before delivery. Each one uses parts that already work and costs nothing to run.",
        "",
        "## Where each area stands",
        "",
        "| Area | Markdown files | State | Why | Evidence |",
        "|---|---|---|---|---|",
    ]
    for area in plan["areas"]:
        evidence = ", ".join(f"`{path}`" for path in area["evidence"])
        lines.append(
            f"| {area['name']} | {plan['markdown_by_area'][area['id']]} | {area['state']} | {area['why']} | {evidence} |"
        )
    lines += [
        f"| Everything else | {plan['markdown_by_area']['other']} | Not grouped | Bot pages, reports and notes that fit no area | |",
        "",
        "## The three money paths",
        "",
    ]
    for number, path in enumerate(source["money_paths"], 1):
        lines += (
            [
                f"### {number}. {path['name']}",
                "",
                path["why"],
                "",
                "Minimum to launch:",
                "",
            ]
            + [f"- {item}" for item in path["minimum"]]
            + [
                "",
                f"A stranger can rely on it when {path['stranger_can_rely_when'][0].lower()}{path['stranger_can_rely_when'][1:]}",
                "",
            ]
        )
    lines += [
        "## Trust and safety gates",
        "",
        "These must hold before any stranger pays.",
        "",
        "- **Security:** no high findings open (T09). Secrets stay in the host's settings, never in the repository.",
        "- **Privacy:** collect only what an order needs. Users can delete their data (T07). No tracking scripts.",
        "- **Consent:** no real person's voice or face without their signed consent. Nobody under 18, and no public figures.",
        "- **Content rules:** no copying another product, artist or website. Reverse engineering only for things you own, have a license for, or have permission to study.",
        "- **Abuse:** sign-in and rate limits on every form. A person reviews every order before delivery.",
        "- **Honest labels:** each page says what works today (T08), using Planned, Documented, Implemented, Repository-tested, Sandbox-tested, Integration-tested, Live-verified or Production-ready.",
        "- **Incidents:** a public status page (T07). Complaints get an answer within 2 days. A wrong claim is fixed and written up.",
        "- **Already-explained failures:** the table in `CLAUDE.md` stays true. The checks that report untrained models stay red until models are trained. Nobody forces them green.",
        "",
        "## How each step is proven",
        "",
        "| Milestone | Proof |",
        "|---|---|",
    ]
    lines += [
        f"| {milestone} | {proof} |" for milestone, proof in source["tests_per_step"]
    ]
    lines += (
        ["", "Pilot targets:", ""]
        + [f"- {target}" for target in source["targets"]]
        + [
            "",
            "## Work queue",
            "",
            "Do the tasks in order. A task starts only when the tasks it waits for are done.",
            "",
        ]
    )
    names = {
        name: name.capitalize() if name != "chatgpt" else "ChatGPT"
        for name in source["helpers"]
    }
    for milestone in plan["milestones"]:
        lines += [
            f"### {milestone['id']}: {milestone['name']}",
            "",
            milestone["goal"],
            "",
            "| Task | Helper | Size | Waits for | Do | Done when |",
            "|---|---|---|---|---|---|",
        ]
        for task in plan["tasks"]:
            if task["milestone"] == milestone["id"]:
                lines.append(
                    f"| {task['id']} | {names[task['owner']]} | {task['size']} | {', '.join(task['after']) or 'Nothing'} | {task['do']} | {task['done_when']} |"
                )
        lines.append("")
    total = sum(plan["helper_load"].values())
    lines += [
        "## Sharing the work so no helper runs out",
        "",
        "Sizes count as S = 1, M = 2, L = 4 units.",
        "",
        "| Helper | Best at | Units | Share | Keep in mind |",
        "|---|---|---|---|---|",
    ]
    for name, info in source["helpers"].items():
        units = plan["helper_load"][name]
        lines.append(
            f"| {names[name]} | {info['good_for']} | {units} | {round(100 * units / total)}% | {info['limit_note']} |"
        )
    lines += [
        "",
        "Send each helper one task at a time. Claude checks every result before it reaches `main`.",
        "",
        "## First prompt for each helper",
        "",
    ]
    for name, prompt in source["first_prompts"].items():
        lines += [f"### {names[name]}", "", "```text", prompt, "```", ""]
    lines += ["## Only the owner can do these", ""] + [
        f"- [ ] {item}" for item in plan["owner_only"]
    ]
    lines += (
        ["", "## Not yet", ""]
        + [f"- {item}" for item in plan["not_yet"]]
        + ["", "This plan is not legal, tax or financial advice.", ""]
    )
    return "\n".join(lines)


def outputs() -> tuple[str, str]:
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    wrong = problems(source)
    if wrong:
        raise SystemExit("The plan breaks its own rules:\n- " + "\n- ".join(wrong))
    plan = build(source)
    return json.dumps(plan, indent=2, ensure_ascii=False) + "\n", render(source, plan)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--recount",
        action="store_true",
        help="count the Markdown files again and save the numbers in the source",
    )
    args = parser.parse_args()
    if args.recount:
        source = json.loads(SOURCE.read_text(encoding="utf-8"))
        source["markdown_snapshot"] = count_markdown(source)
        SOURCE.write_text(
            json.dumps(source, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    data, doc = outputs()
    if args.check:
        stale = [
            path.relative_to(ROOT).as_posix()
            for path, text in ((JSON_OUT, data), (DOC_OUT, doc))
            if not path.exists() or path.read_text(encoding="utf-8") != text
        ]
        if stale:
            print(
                "Stale: "
                + ", ".join(stale)
                + ". Run python tools/build_end_to_end_plan.py",
                file=sys.stderr,
            )
            return 1
        print("The end-to-end plan is current.")
        return 0
    JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
    JSON_OUT.write_text(data, encoding="utf-8")
    DOC_OUT.write_text(doc, encoding="utf-8")
    print(f"Wrote {JSON_OUT.relative_to(ROOT)} and {DOC_OUT.relative_to(ROOT)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
