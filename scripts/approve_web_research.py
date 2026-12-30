#!/usr/bin/env python3
"""Interactive, fail-closed approval and execution of scoped Buddy web research."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from buddy.research.google_search_adapter import GoogleCustomSearchAdapter
from buddy.research.permissions import mint_research_permit

DEFAULT_DOMAINS = (
    "docs.python.org",
    "huggingface.co",
    "github.com",
    "ai.google.dev",
    "platform.openai.com",
    "docs.anthropic.com",
    "pypi.org",
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Approve a scoped Buddy web-research request."
    )
    parser.add_argument(
        "--target",
        required=True,
        help="Model, SDK, library, or technology to research.",
    )
    parser.add_argument("--division", default="ai_foundation_models")
    parser.add_argument("--user", default="Owner")
    parser.add_argument("--output-dir", type=Path, default=Path("build/research"))
    args = parser.parse_args()

    if not args.target.strip() or len(args.target) > 160:
        parser.error("--target must contain 1 to 160 characters.")
    signing_key = os.environ.get("BUDDY_WEB_RESEARCH_HMAC_KEY", "")
    if len(signing_key) < 32:
        print(
            "[DENIED] Set BUDDY_WEB_RESEARCH_HMAC_KEY to a secret of at least 32 characters.",
            file=sys.stderr,
        )
        return 2
    if not os.environ.get("GOOGLE_SEARCH_API_KEY") or not os.environ.get(
        "GOOGLE_SEARCH_CX"
    ):
        print(
            "[DENIED] Google Custom Search credentials are not configured.",
            file=sys.stderr,
        )
        return 2

    topics = tuple(
        word.casefold()
        for word in re.findall(r"[A-Za-z0-9_.+-]+", args.target)
        if len(word) > 1
    )
    if not topics:
        print("[DENIED] No usable research topic was supplied.", file=sys.stderr)
        return 2
    print("\n=== BUDDY WEB RESEARCH PERMISSION REQUEST ===")
    print(f"Target: {args.target}")
    print(f"Division: {args.division}")
    print(f"Allowed domains: {', '.join(DEFAULT_DOMAINS)}")
    print("Purpose: retrieve public reference metadata and snippets only.")
    print("Training: raw web content is NOT eligible for proprietary model training.")
    print("Limits: one query, up to five results, permit expires in 30 minutes.")
    try:
        answer = input(
            "\nApprove this specific search? Type APPROVE to continue: "
        ).strip()
    except (EOFError, KeyboardInterrupt):
        print("\n[DENIED] No interactive approval received.")
        return 1
    if answer != "APPROVE":
        print("[DENIED] Research was not started.")
        return 1

    permit = mint_research_permit(
        approved_by=args.user,
        topics=topics,
        allowed_domains=DEFAULT_DOMAINS,
        signing_key=signing_key,
        max_queries=1,
        valid_minutes=30,
    )
    adapter = GoogleCustomSearchAdapter(permit=permit, signing_key=signing_key)
    query = f"{args.target} official documentation model card SDK"
    try:
        results = adapter.search(query, max_results=5)
    except (OSError, RuntimeError, TypeError, ValueError) as exc:
        print(
            f"[FAILED] Research did not complete: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return 2

    args.output_dir.mkdir(parents=True, exist_ok=True)
    receipt = {
        "schema": "dreamco.permissioned_web_research_receipt.v1",
        "permit": asdict(permit),
        "target": args.target,
        "division": args.division,
        "query": query,
        "results": results,
        "result_count": len(results),
        "raw_web_text_training_eligible": False,
        "wrapper_build_started": False,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    path = args.output_dir / f"{permit.permit_id}.json"
    path.write_text(
        json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"[RECORDED] {len(results)} result metadata entries saved to {path}")
    print("[NOTE] No code was downloaded or executed and no model wrapper was built.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
