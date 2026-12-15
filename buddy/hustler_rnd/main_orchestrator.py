"""CLI entry point for dispatching work through the canonical Stage 09 Watchtower."""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from .contracts import EvidenceRef, Mode, Opportunity, WorkStatus
from .dispatcher import BuddyHustlerAgentDispatcher, _watchtower_types


def load_opportunities(path: Path, mode: Mode) -> list[Opportunity]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list) or len(payload) > 100:
        raise ValueError("input must be a JSON array of at most 100 opportunities")
    result = []
    for source_row in payload:
        if not isinstance(source_row, dict):
            raise ValueError("each opportunity must be a JSON object")
        row = dict(source_row)
        evidence = [EvidenceRef(**item) for item in row.pop("evidence", [])]
        row.pop("mode", None)
        row.pop("status", None)
        result.append(Opportunity(mode=mode, evidence=evidence, **row))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Dispatch revenue or R&D work through Stage 09 Watchtower.")
    parser.add_argument("--mode", choices=[x.value for x in Mode], required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--db", type=Path, default=Path("artifacts/telemetry/watchtower_opportunities.db"))
    args = parser.parse_args(argv)
    ledger_type = _watchtower_types()[1]
    dispatcher = BuddyHustlerAgentDispatcher(ledger_type(args.db))
    mode = Mode(args.mode)
    opportunities = load_opportunities(args.input, mode)
    result = asyncio.run(dispatcher.dispatch_revenue(opportunities) if mode == Mode.AUTONOMOUS_REVENUE
                         else dispatcher.dispatch_rd(opportunities))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
