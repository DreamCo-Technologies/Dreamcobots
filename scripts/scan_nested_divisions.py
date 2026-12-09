"""Audit nested divisions/**/bots.json manifests without network access."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REQUIRED = {"id", "name", "division", "entry_point", "status", "version"}
ALIASES = {"bot_id": "id", "botId": "id", "bot_name": "name", "entrypoint": "entry_point", "entryPoint": "entry_point", "state": "status"}


def resolve_entry_point(raw: str, manifest_dir: Path, root: Path) -> str | None:
    value = raw.strip()
    if not value:
        return None
    path = Path(value)
    if path.is_absolute():
        return None
    candidates = [(root / path).resolve(), (manifest_dir / path).resolve()]
    for candidate in candidates:
        if candidate.is_file() and (candidate == root or root in candidate.parents):
            return candidate.relative_to(root).as_posix()
    matches = [p.resolve() for p in (root / "divisions").rglob(path.name) if p.is_file()]
    matches = [p for p in matches if p == root or root in p.parents]
    if len(matches) == 1:
        return matches[0].relative_to(root).as_posix()
    return None


def scan(root: Path, fix: bool = False) -> tuple[int, dict]:
    root = root.resolve()
    divisions = root / "divisions"
    manifests = sorted(divisions.rglob("bots.json")) if divisions.is_dir() else []
    errors: list[str] = []
    seen: dict[str, str] = {}
    normalized_count = 0
    report = {"schema": "dreamco.division_manifest_audit.v1", "manifests": [], "bot_count": 0}
    for manifest in manifests:
        try:
            raw = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{manifest.relative_to(root)}: invalid JSON: {exc}")
            continue
        wrapped = isinstance(raw, dict) and isinstance(raw.get("bots"), list)
        bots = raw["bots"] if wrapped else raw
        if not isinstance(bots, list):
            errors.append(f"{manifest.relative_to(root)}: expected a list or {{'bots': [...]}}")
            continue
        normalized = []
        for index, item in enumerate(bots):
            if not isinstance(item, dict):
                errors.append(f"{manifest.relative_to(root)}[{index}]: bot entry must be an object")
                continue
            bot = dict(item)
            for old, new in ALIASES.items():
                if old in bot and new not in bot:
                    bot[new] = bot.pop(old)
                    normalized_count += 1
            default_division = manifest.parent.relative_to(divisions).as_posix()
            bot.setdefault("division", default_division if default_division != "." else "root")
            bot.setdefault("status", "active")
            bot.setdefault("version", "1.0.0")
            bot_id = bot.get("id")
            if not isinstance(bot_id, str) or not bot_id.strip():
                errors.append(f"{manifest.relative_to(root)}[{index}]: missing non-empty id")
            elif bot_id in seen:
                errors.append(f"duplicate id {bot_id!r}: {manifest.relative_to(root)} and {seen[bot_id]}")
            else:
                seen[bot_id] = manifest.relative_to(root).as_posix()
            missing = sorted(REQUIRED - set(bot))
            if missing:
                errors.append(f"{manifest.relative_to(root)}[{index}]: missing {missing}")
            entry = bot.get("entry_point")
            resolved = resolve_entry_point(entry if isinstance(entry, str) else "", manifest.parent, root)
            if resolved:
                if resolved != entry:
                    bot["entry_point"] = resolved
                    normalized_count += 1
            else:
                errors.append(f"{manifest.relative_to(root)}[{bot_id or index}]: unresolved entry_point {entry!r}")
            normalized.append(bot)
        report["bot_count"] += len(normalized)
        report["manifests"].append({"path": manifest.relative_to(root).as_posix(), "bots": len(normalized)})
        if fix and normalized != bots:
            payload = {"bots": normalized} if wrapped else normalized
            manifest.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    report["unique_ids"] = len(seen)
    report["normalized_fields"] = normalized_count
    report["errors"] = errors
    report["status"] = "PASS" if not errors else "FAIL"
    print(json.dumps(report, indent=2, sort_keys=True))
    return (1 if errors else 0), report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--fix", action="store_true", help="write safe key/path normalization after validation")
    args = parser.parse_args()
    code, _ = scan(args.root, args.fix)
    return code


if __name__ == "__main__":
    sys.exit(main())
