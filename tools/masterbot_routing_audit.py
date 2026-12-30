"""Read-only, conservative audit of bot inventory against the 65-MasterBot registry."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "config/masterbot-65-registry.json"
ROOTS = [
    ROOT / "App_bots",
    ROOT / "bots",
    ROOT / "original-bots",
    ROOT / "website/data/bot-fleet",
]
FIELDS = ("division", "masterBot", "masterbotDivision", "category")


def normalized(value):
    return re.sub(r"[^a-z0-9]", "", value.lower())


def load():
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    divisions = registry["divisions"]
    names = [division["name"] for division in divisions]
    if (
        registry["canonical_count"] != 65
        or sorted(division["id"] for division in divisions) != list(range(1, 66))
        or len(set(map(normalized, names))) != 65
        or any(not normalized(name) for name in names)
    ):
        raise ValueError("invalid canonical MasterBot registry")
    return names


def hints(path, names):
    compact = normalized(path.as_posix())
    return [name for name in names if normalized(name) in compact]


def classify(path, relative, names):
    matches = hints(relative, names)
    owners = {normalized(name): name for name in names}
    explicit = []
    reason = None
    if path.suffix == ".json":
        try:

            def unique_fields(pairs):
                result = {}
                for key, value in pairs:
                    if key in result:
                        raise ValueError("duplicate JSON key")
                    result[key] = value
                return result

            data = json.loads(
                path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields
            )
        except (OSError, ValueError):
            reason = "unreadable_or_invalid_json"
        else:
            if isinstance(data, dict):
                for field in FIELDS:
                    if field not in data:
                        continue
                    value = data[field]
                    if not isinstance(value, str) or normalized(value) not in owners:
                        reason = "unknown_explicit_division"
                    else:
                        explicit.append(owners[normalized(value)])
    explicit = sorted(set(explicit))
    if len(explicit) > 1:
        reason = "conflicting_explicit_divisions"
    elif explicit and matches and any(name != explicit[0] for name in matches):
        reason = "conflicting_path_hint"
    if reason:
        status = "review"
    elif explicit or len(matches) == 1:
        status = "routable"
    else:
        status = "review" if matches else "unclassified"
    return {
        "path": relative.as_posix(),
        "explicit_division": explicit[0] if len(explicit) == 1 else None,
        "path_hints": matches,
        "status": status,
        "review_reason": reason,
    }


def main():
    names = load()
    results = []
    seen = set()
    for root in ROOTS:
        if not root.exists() or root.is_symlink():
            continue
        for path in sorted(root.rglob("*")):
            if (
                path.is_symlink()
                or not path.is_file()
                or path.suffix not in {".json", ".ts", ".tsx", ".js", ".jsx", ".py"}
            ):
                continue
            relative = path.relative_to(ROOT)
            if relative in seen:
                continue
            seen.add(relative)
            results.append(classify(path, relative, names))
    summary = {
        "registry_divisions": len(names),
        "files_scanned": len(results),
        "routable": sum(row["status"] == "routable" for row in results),
        "review": sum(row["status"] == "review" for row in results),
        "unclassified": sum(row["status"] == "unclassified" for row in results),
        "results": results,
    }
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
