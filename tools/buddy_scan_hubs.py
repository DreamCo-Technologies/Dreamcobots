"""Buddy scans known model hubs and writes learning-package manifests per capability.

Local classification and configured source directory only. No remote metadata fetch, downloads, or training.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ROOT / "config" / "model-hub-scan-targets.json"
APP = ROOT / "App_bots"
OUT = ROOT / "study_packs" / "bot_learning_packages"
REPORT = ROOT / "reports" / "BUDDY_HUB_LEARNING_PACKAGES.md"

MAX_EXPORTED_BOTS = 200

CAP_HINTS = {
    "code": "coding_and_software_engineering",
    "debug": "coding_and_software_engineering",
    "research": "reasoning_and_math",
    "reason": "reasoning_and_math",
    "sales": "text_generation_and_chat",
    "embed": "embeddings_and_vector_search",
    "rag": "retrieval_and_rag",
    "vector": "retrieval_and_rag",
    "vision": "vision_and_visual_question_answering",
    "image": "vision_and_visual_question_answering",
    "speech": "speech_recognition_and_transcription",
    "audio": "speech_recognition_and_transcription",
    "translat": "translation_and_multilingual",
    "summar": "text_generation_and_chat",
    "safe": "moderation_and_safety",
    "secur": "moderation_and_safety",
    "agent": "agentic_tool_use",
    "tool": "agentic_tool_use",
}


def infer_topic(text: str) -> str:
    blob = text.lower()
    for hint, topic in CAP_HINTS.items():
        if hint in blob:
            return topic
    return "text_generation_and_chat"


def bot_rows() -> list[dict]:
    rows = []
    if not APP.exists():
        return rows
    for path in sorted(APP.glob("*.json")):
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        division = doc.get("division") or path.stem
        for bot in doc.get("bots", []) if isinstance(doc, dict) else []:
            if not isinstance(bot, dict) or not bot.get("slug"):
                continue
            text = " ".join(
                [
                    str(bot.get("slug")),
                    str(bot.get("displayName", "")),
                    str(bot.get("description", "")),
                    " ".join(bot.get("capabilities") or []),
                ]
            )
            rows.append(
                {
                    "slug": bot["slug"],
                    "division": division,
                    "topic": infer_topic(text),
                    "capabilities": list(bot.get("capabilities") or [])[:12],
                }
            )
    return rows


def main() -> int:
    targets = json.loads(TARGETS.read_text(encoding="utf-8"))
    bots = bot_rows()
    topics = targets["capability_topics"]
    if len(set(topics)) != len(topics):
        raise ValueError("Duplicate configured capability topics")
    if len({row["slug"] for row in bots}) != len(bots):
        raise ValueError("Duplicate bot slugs prevent unique assignment")
    OUT.mkdir(parents=True, exist_ok=True)
    by_topic: dict[str, list[dict]] = {}
    for bot in bots:
        by_topic.setdefault(bot["topic"], []).append(bot)
    packages = []
    unassigned = [row for row in bots if row["topic"] not in topics]
    for topic in topics:
        dest = OUT / f"pack.{topic}"
        dest.mkdir(parents=True, exist_ok=True)
        members = by_topic.get(topic, [])
        manifest = {
            "schema": "dreamco.bot_learning_package.v1",
            "pack_id": f"pack.{topic}",
            "topic": topic,
            "generated_at": datetime.now(UTC).isoformat(),
            "configured_hubs": [hub["id"] for hub in targets["hubs"]],
            "hubs_scanned": [],
            "remote_metadata_fetched": False,
            "bot_count": len(members),
            "bots": [
                {"slug": row["slug"], "division": row["division"]}
                for row in members[:MAX_EXPORTED_BOTS]
            ],
            "exported_bot_count": min(len(members), MAX_EXPORTED_BOTS),
            "omitted_bot_count": max(0, len(members) - MAX_EXPORTED_BOTS),
            "sources": [
                {
                    "hub": hub["id"],
                    "url": hub["url"],
                    "scan": "configured_only",
                    "metadata_fetched": False,
                    "download": False,
                }
                for hub in targets["hubs"]
            ],
            "automatic_download": False,
            "learning_use": "Candidate study routing only; source rights and exact model review required before any training.",
            "training_eligible": False,
            "weights_trained": False,
        }
        (dest / "package.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        packages.append(manifest)
    index = {
        "schema": "dreamco.bot_learning_package_index.v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "hub_count": len(targets["hubs"]),
        "bot_count": len(bots),
        "assigned_bot_count": sum(row["bot_count"] for row in packages),
        "unassigned_bot_count": len(unassigned),
        "exported_bot_count": sum(row["exported_bot_count"] for row in packages),
        "omitted_bot_count": sum(row["omitted_bot_count"] for row in packages),
        "hub_metadata_fetched_count": 0,
        "training_eligible": False,
        "weights_trained": False,
        "package_count": len(packages),
        "covers_entire_internet": False,
        "automatic_download": False,
        "packages": [row["pack_id"] for row in packages],
    }
    if (
        index["assigned_bot_count"] + index["unassigned_bot_count"]
        != index["bot_count"]
    ):
        raise RuntimeError("Bot assignment accounting mismatch")
    (OUT / "index.json").write_text(
        json.dumps(index, indent=2) + "\n", encoding="utf-8"
    )
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Buddy Hub Learning Packages",
        "",
        f"- Configured hub source URLs: **{len(targets['hubs'])}** (remote metadata fetched: **0**)",
        f"- Bots assigned: **{index['assigned_bot_count']}** of **{len(bots)}** classified",
        f"- Unassigned: **{index['unassigned_bot_count']}**",
        f"- Exported bot references: **{index['exported_bot_count']}**; cap omitted **{index['omitted_bot_count']}**",
        f"- Packages: **{len(packages)}**",
        "- Bulk download: **off**",
        "",
        "| Pack | Bots |",
        "| --- | --- |",
    ]
    for row in packages:
        lines.append(f"| `{row['pack_id']}` | {row['bot_count']} |")
    lines += ["", "Hubs"] + [
        f"- {hub['name']}: {hub['url']}" for hub in targets["hubs"]
    ]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "ok": True,
                "configured_hubs": len(targets["hubs"]),
                "remote_metadata_fetched": 0,
                "bots": len(bots),
                "assigned_bots": index["assigned_bot_count"],
                "packages": len(packages),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
