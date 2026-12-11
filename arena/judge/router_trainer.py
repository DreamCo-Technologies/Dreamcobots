"""Update buddy_router_policy.json from arena winners (policy only — not weight training)."""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--save-policy", default="checkpoints/buddy_router_policy.json")
    args = parser.parse_args()

    data_path = Path(args.data)
    if not data_path.exists():
        print("No arena winner data found yet.")
        return

    category_wins: dict = defaultdict(Counter)
    tier_wins: dict = defaultdict(Counter)
    keyword_signals: dict = defaultdict(Counter)
    keywords = [
        "binary",
        "hex",
        "packet",
        "checksum",
        "cli",
        "log",
        "parse",
        "state",
        "stream",
        "memory",
    ]

    for line in data_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        cat = rec["category"]
        lang = rec["winning_lang"]
        tier = rec["recommended_tier"]
        prompt_lower = rec["prompt"].lower()
        category_wins[cat][lang] += 1
        tier_wins[cat][tier] += 1
        for kw in keywords:
            if kw in prompt_lower:
                keyword_signals[kw][lang] += 1

    policy = {
        "default_by_category": {
            cat: counts.most_common(1)[0][0] for cat, counts in category_wins.items()
        },
        "tier_by_category": {
            cat: counts.most_common(1)[0][0] for cat, counts in tier_wins.items()
        },
        "keyword_affinities": {kw: dict(counts) for kw, counts in keyword_signals.items()},
        "note": "Policy table only. Does not imply model weights were trained or promoted.",
    }

    out_path = Path(args.save_policy)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(policy, indent=2), encoding="utf-8")
    print(f"Updated Buddy routing policy saved to {out_path}")


if __name__ == "__main__":
    main()
