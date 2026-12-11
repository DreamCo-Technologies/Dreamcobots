"""Export REVIEW_PENDING SFT datasets from winners. Weight updates only if explicitly enabled.

Default is --export-only semantics unless BUDDY_ARENA_ALLOW_WEIGHT_UPDATE=1 and PEFT/torch exist.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

SYSTEM_PROMPTS = {
    "python": "You are Buddy-Python. Output ONLY valid Python 3 stdlib code.",
    "c": "You are Buddy-C. Output ONLY valid C11 code.",
    "rust": "You are Buddy-Rust. Output ONLY valid Rust std code.",
    "swift": "You are Buddy-Swift. Output ONLY valid Swift Foundation code.",
}


def load_deduplicated_sft(winners_path: Path, min_score: float = 50.0) -> Dict[str, List[Dict[str, Any]]]:
    buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    seen = set()
    if not winners_path.exists():
        return buckets
    for line in winners_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("score", -1000.0) < min_score:
            continue
        lang = (rec.get("winning_lang") or "").lower()
        code = (rec.get("winning_code") or "").strip()
        prompt = (rec.get("prompt") or "").strip()
        if lang not in SYSTEM_PROMPTS or not code or not prompt:
            continue
        sig = hashlib.sha256(f"{lang}:{prompt}:{code}".encode()).hexdigest()
        if sig in seen:
            continue
        seen.add(sig)
        buckets[lang].append(
            {
                "sha256": sig,
                "task_id": rec.get("task_id", "unknown"),
                "category": rec.get("category", "general"),
                "score": rec["score"],
                "training_status": "REVIEW_PENDING_NOT_TRAINING_APPROVED",
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPTS[lang]},
                    {"role": "user", "content": prompt},
                    {"role": "assistant", "content": code + "\n"},
                ],
            }
        )
    return buckets


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--winners", default="arena/dataset_out/winners.jsonl")
    parser.add_argument("--sft-dir", default="arena/dataset_out/sft")
    parser.add_argument("--min-score", type=float, default=50.0)
    parser.add_argument("--export-only", action="store_true", default=True)
    args = parser.parse_args()

    buckets = load_deduplicated_sft(Path(args.winners), args.min_score)
    sft_out = Path(args.sft_dir)
    sft_out.mkdir(parents=True, exist_ok=True)
    if not buckets:
        print("No qualifying winners for SFT export.")
        return
    for lang, rows in buckets.items():
        out_file = sft_out / f"buddy_{lang}_sft.jsonl"
        with out_file.open("w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")
        print(f"[{lang.upper()}] Exported {len(rows)} REVIEW_PENDING trajectories -> {out_file}")
    if os.environ.get("BUDDY_ARENA_ALLOW_WEIGHT_UPDATE") != "1":
        print("Weight updates skipped (export-only). Set BUDDY_ARENA_ALLOW_WEIGHT_UPDATE=1 to enable PEFT path.")


if __name__ == "__main__":
    main()
