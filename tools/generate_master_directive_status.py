#!/usr/bin/env python3
"""Turn the owner directive into an evidence-limited command-center backlog."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRECTIVE = ROOT / "docs" / "DREAMCO_BUDDY_MASTER_CODEX_DIRECTIVE.md"
OUT = ROOT / "website" / "data" / "master-directive-status.json"

STATUS_ORDER = (
    "catalogued",
    "implemented",
    "sandbox_verified",
    "benchmark_verified",
    "regression_verified",
    "production_verified",
)
HEADING = re.compile(r"^# (\d+)\.\s+(.+?)\s*$", re.MULTILINE)
HIGH_PRIORITY = {
    4,
    5,
    6,
    7,
    8,
    9,
    10,
    55,
    56,
    57,
    60,
    61,
    124,
    245,
    246,
    248,
    249,
    257,
    258,
    260,
    262,
    264,
    267,
    268,
    269,
    310,
    311,
}
LANES = {
    "governance": {
        "keywords": ("security", "govern", "policy", "legal", "trust"),
        "depends_on": [],
    },
    "runtime": {
        "keywords": ("runtime", "agent", "bot", "orchestration", "execution"),
        "depends_on": ["governance"],
    },
    "quality": {
        "keywords": ("test", "benchmark", "evidence", "quality", "debug", "repair"),
        "depends_on": ["runtime"],
    },
    "data": {
        "keywords": ("data", "ontology", "memory", "rag", "registry"),
        "depends_on": ["governance"],
    },
    "experience": {
        "keywords": ("website", "dashboard", "page", "ui", "app", "creative"),
        "depends_on": ["runtime", "data"],
    },
    "integrations": {
        "keywords": (
            "api",
            "integration",
            "provider",
            "connection",
            "plugin",
            "device",
        ),
        "depends_on": ["governance", "runtime"],
    },
    "business": {
        "keywords": ("revenue", "business", "sales", "payment", "market", "customer"),
        "depends_on": ["quality", "integrations"],
    },
    "operations": {
        "keywords": (
            "deploy",
            "production",
            "release",
            "actions",
            "workflow",
            "observability",
        ),
        "depends_on": ["quality", "experience"],
    },
}


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def tracked_files(pattern: str | None = None) -> list[Path]:
    command = ["git", "ls-files"]
    if pattern:
        command.extend(["--", pattern])
    result = subprocess.run(
        command, cwd=ROOT, check=True, capture_output=True, text=True
    )
    return [
        ROOT / line
        for line in result.stdout.splitlines()
        if line and (ROOT / line).is_file()
    ]


def repository_inventory() -> dict[str, object]:
    ignored = {".git", "node_modules", "dist", ".venv", "__pycache__"}
    files = [
        p
        for p in tracked_files()
        if p != OUT and not ignored.intersection(p.relative_to(ROOT).parts)
    ]
    suffixes = Counter(p.suffix.lower() or "[none]" for p in files)
    return {
        "files_scanned": len(files),
        "python_files": suffixes[".py"],
        "javascript_files": suffixes[".js"] + suffixes[".mjs"] + suffixes[".cjs"],
        "typescript_files": suffixes[".ts"] + suffixes[".tsx"],
        "html_files": suffixes[".html"],
        "markdown_files": suffixes[".md"],
        "workflow_files": len(list((ROOT / ".github" / "workflows").glob("*.yml"))),
        "test_files": sum(1 for p in files if "tests" in p.parts),
        "public_pages": len(list((ROOT / "website").glob("*.html"))),
        "top_level_directories": sorted(
            p.name for p in ROOT.iterdir() if p.is_dir() and not p.name.startswith(".")
        ),
    }


def lane_for(value: str) -> str:
    lower = value.lower()
    scores = {
        name: sum(word in lower for word in cfg["keywords"])
        for name, cfg in LANES.items()
    }
    best = max(scores, key=lambda name: (scores[name], -list(LANES).index(name)))
    return best if scores[best] else "operations"


def markdown_plan() -> dict[str, object]:
    records = []
    for path in tracked_files("*.md"):
        if any(
            part in {".git", "node_modules", "dist", "reports", "tmp"}
            for part in path.relative_to(ROOT).parts
        ):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        headings = re.findall(r"^#{1,6}\s+(.+?)\s*$", text, re.MULTILINE)
        title = (
            headings[0] if headings else path.stem.replace("_", " ").replace("-", " ")
        )
        signals = len(
            re.findall(
                r"\b(goal|mission|objective|must|should|required|next|todo|plan)\b",
                text,
                re.IGNORECASE,
            )
        )
        lane = lane_for(f"{path.as_posix()} {title}")
        records.append(
            {
                "path": rel(path),
                "title": title[:160],
                "lane": lane,
                "heading_count": len(headings),
                "goal_signal_count": signals,
                "status": "indexed",
            }
        )
    counts = Counter(row["lane"] for row in records)
    return {
        "source_count": len(records),
        "goal_signal_count": sum(row["goal_signal_count"] for row in records),
        "lanes": [
            {
                "id": name,
                "source_count": counts[name],
                "depends_on": cfg["depends_on"],
                "parallel_limit": 2,
                "rule": "Run independent tasks concurrently; serialize shared-file, dependency, security, release, and production mutations.",
            }
            for name, cfg in LANES.items()
        ],
        "sources": records,
        "coordination": {
            "maximum_parallel_tasks": 16,
            "single_canonical_backlog": True,
            "dependency_aware": True,
            "shared_file_locking_required": True,
            "external_actions_require_approval": True,
            "merge_rule": "Each task needs focused tests, evidence references, conflict review, and dependency gates before merge.",
        },
    }


STAGE_KEYS = {
    "stages",
    "phase",
    "phases",
    "pipeline",
    "rollout_stages",
    "gap_stages",
    "required_stages",
    "learning_path",
}
STAGE_ROOTS = ("config", "buddy_os", "dreamco_platform")


def structured_stage_plan() -> dict[str, object]:
    """Index staged plans embedded in tracked structured repository contracts.

    This is intentionally an index: it preserves the authoritative source path
    and stage names without promoting a declared plan to an executed result.
    """
    groups = []
    for path in tracked_files():
        relative = rel(path)
        if (
            path.suffix.lower() != ".json"
            or relative.split("/", 1)[0] not in STAGE_ROOTS
        ):
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue

        def visit(value: object, trail: list[str], source: Path = path) -> None:
            if isinstance(value, dict):
                for key, child in value.items():
                    next_trail = trail + [str(key)]
                    if key in STAGE_KEYS and isinstance(child, list):
                        names = []
                        for item in child[:80]:
                            if isinstance(item, str):
                                names.append(item)
                            elif isinstance(item, dict):
                                names.append(
                                    str(
                                        item.get("id")
                                        or item.get("name")
                                        or item.get("stage")
                                        or "structured stage"
                                    )
                                )
                        if names:
                            groups.append(
                                {
                                    "source": rel(source),
                                    "field": ".".join(next_trail),
                                    "lane": lane_for(f"{source} {key}"),
                                    "stages": names,
                                    "status": "declared",
                                }
                            )
                    visit(child, next_trail)
            elif isinstance(value, list):
                for item in value[:200]:
                    visit(item, trail)

        visit(payload, [])
    groups.sort(key=lambda row: (row["source"], row["field"]))
    return {
        "group_count": len(groups),
        "stage_count": sum(len(group["stages"]) for group in groups),
        "lane_counts": dict(sorted(Counter(group["lane"] for group in groups).items())),
        "groups": groups,
        "truth": "Stages are indexed from source contracts. A declared stage is not evidence that the stage has executed or passed.",
    }


def evidence_for(section: int) -> list[str]:
    mapping = {
        4: [
            "tools/generate_master_directive_status.py",
            "website/data/master-directive-status.json",
        ],
        5: ["website/data/master-directive-status.json"],
        6: ["website/master-build.html", "website/master-build.js"],
        7: ["website/master-build.html", ".github/workflows/deploy-buddy-pages.yml"],
        8: ["tests/master-directive-status.test.mjs"],
        243: ["website/master-build.html"],
        245: ["tools/generate_master_directive_status.py"],
        249: ["website/master-build.html", "tests/master-directive-status.test.mjs"],
        257: ["docs/DREAMCO_BUDDY_MASTER_CODEX_DIRECTIVE.md"],
        258: ["website/data/master-directive-status.json"],
        260: ["website/data/master-directive-status.json"],
        268: [
            "tools/generate_master_directive_status.py",
            "tests/master-directive-status.test.mjs",
        ],
        310: ["website/master-build.html"],
        311: ["website/master-build.html", "website/data/master-directive-status.json"],
    }
    return [item for item in mapping.get(section, []) if (ROOT / item).exists()]


def build() -> dict[str, object]:
    text = DIRECTIVE.read_text(encoding="utf-8")
    matches = list(HEADING.finditer(text))
    items = []
    for index, match in enumerate(matches):
        section = int(match.group(1))
        title = match.group(2).strip().replace("\u00a0", " ")
        body_end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[match.end() : body_end]
        evidence = evidence_for(section)
        status = "implemented" if evidence else "catalogued"
        items.append(
            {
                "id": f"directive-{section:03d}",
                "section": section,
                "title": title,
                "priority": (
                    "critical"
                    if section in HIGH_PRIORITY
                    else ("high" if section <= 65 else "normal")
                ),
                "status": status,
                "evidence_refs": evidence,
                "acceptance_excerpt": " ".join(
                    line.strip(" -") for line in body.splitlines() if line.strip()
                )[:280],
                "next_status": (
                    STATUS_ORDER[STATUS_ORDER.index(status) + 1]
                    if status != STATUS_ORDER[-1]
                    else None
                ),
                "lane": lane_for(title),
            }
        )
    counts = Counter(item["status"] for item in items)
    return {
        "schema": "dreamco.master_directive_status.v1",
        "source": rel(DIRECTIVE),
        "source_sha256": hashlib.sha256(DIRECTIVE.read_bytes()).hexdigest(),
        "repository": "DreamCo-Technologies/Dreamcobots",
        "default_branch": "main",
        "evidence_taxonomy": list(STATUS_ORDER),
        "summary": {
            "directive_sections": len(items),
            "status_counts": {status: counts.get(status, 0) for status in STATUS_ORDER},
            "critical_items": sum(item["priority"] == "critical" for item in items),
            "truth": "Statuses describe only evidence committed in this repository. Catalogued is not implemented; implemented is not runtime, benchmark, regression, or production verification.",
        },
        "repository_audit": repository_inventory(),
        "unified_plan": markdown_plan(),
        "structured_stage_plan": structured_stage_plan(),
        "items": items,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    payload = build()
    rendered = json.dumps(payload, separators=(",", ":")) + "\n"
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != rendered:
            print(f"stale generated artifact: {rel(OUT)}")
            return 1
    else:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(rendered, encoding="utf-8")
    print(
        json.dumps({"ok": True, "sections": len(payload["items"]), "output": rel(OUT)})
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
