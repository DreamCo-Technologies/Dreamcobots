"""Run the reviewed four-language VC-LOG-001 submissions in the isolated arena sandbox.

This runner must be invoked only after all four specialist PRs are merged and
the workflow pins their immutable reviewed commits. Winners remain review-pending
and are never automatically approved for training.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scripts.arena_reference_challenges import normalize_event_lines
from scripts.language_arena_competition import LanguageArenaEngine
from scripts.run_re_arena_demo import load_challenge_submissions, load_specialist_commits

CHALLENGE_ID = "VC-LOG-001"
TRACK = "data_engineering"
PROMPT = (
    "Normalize noisy JSONL event records with canonical UTC microsecond timestamps, "
    "bounded input, scalar optional fields, latest-timestamp duplicate resolution, and "
    "deterministic timestamp/event-id ordering."
)
FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "language_arena" / "vc-log-001"


def _expected_for(input_text: str) -> dict:
    return normalize_event_lines(input_text.splitlines())


def build_scale_input(record_count: int = 100_000, unique_ids: int = 1_000) -> str:
    if record_count < 1 or unique_ids < 1 or unique_ids > record_count:
        raise ValueError("record_count and unique_ids must be positive and unique_ids <= record_count")
    start = datetime(2026, 12, 11, tzinfo=timezone.utc)
    lines: list[str] = []
    event_types = ("CREATE", "UPDATE", "DELETE")
    regions = ("us-east", "eu-west", "ap-southeast")
    for index in range(record_count):
        if index % 997 == 0:
            lines.append("not-json")
            continue
        if index % 991 == 0:
            lines.append("[]")
            continue
        timestamp = (start + timedelta(microseconds=index)).isoformat(timespec="microseconds").replace("+00:00", "Z")
        row = {
            "event_id": f"evt-{index % unique_ids:04d}",
            "timestamp": timestamp,
            "event_type": event_types[index % len(event_types)],
            "region": regions[index % len(regions)],
            "attempt": index % 7,
            "accepted": bool(index % 2),
        }
        lines.append(json.dumps(row, ensure_ascii=False, separators=(",", ":"), sort_keys=True))
    return "\n".join(lines) + "\n"


def build_test_cases() -> list[tuple[str, dict]]:
    mixed = (FIXTURE_DIR / "mixed.jsonl").read_text(encoding="utf-8")
    duplicate_tie = "\n".join([
        '{"event_id":"same","timestamp":"2026-01-01T00:00:00.000000Z","event_type":"FIRST"}',
        '{"event_id":"same","timestamp":"2026-01-01T00:00:00.000000Z","event_type":"TIE"}',
        '{"event_id":"same","timestamp":"2026-01-02T00:00:00.000000Z","event_type":"LATEST"}',
    ])
    malformed = "\n".join(["not-json", "[]", "{}", '{"event_id":"x","timestamp":"t","event_type":"create","meta":{"x":1}}'])
    scalars = "\n".join([
        '{"event_id":"a","timestamp":"2026-02-01T00:00:00.000000Z","event_type":"CREATE","text":"café","count":3,"ok":true,"empty":null}',
        '{"event_id":"b","timestamp":"2026-02-01T00:00:01.000000Z","event_type":"DELETE","count":-4.5}',
    ])
    timestamp_edges = "\\n".join([
        '{"event_id":"year-end","timestamp":"2025-12-31T23:59:59.999999Z","event_type":"CREATE"}',
        '{"event_id":"year-start","timestamp":"2026-01-01T00:00:00.000000Z","event_type":"CREATE"}',
        '{"event_id":"year-start","timestamp":"2026-01-01T00:00:00.000001Z","event_type":"UPDATE"}',
        '{"event_id":"offset","timestamp":"2026-01-01T01:00:00.000000+01:00","event_type":"CREATE"}',
        '{"event_id":"date","timestamp":"2026-02-30T00:00:00.000000Z","event_type":"CREATE"}',
        '{"event_id":"precision","timestamp":"2026-01-01T00:00:00.1Z","event_type":"CREATE"}',
    ])
    return [
        (mixed, _expected_for(mixed)),
        (duplicate_tie, _expected_for(duplicate_tie)),
        (malformed, _expected_for(malformed)),
        (scalars, _expected_for(scalars)),
        (timestamp_edges, _expected_for(timestamp_edges)),
        ("", _expected_for("")),
        (build_scale_input(), _expected_for(build_scale_input())),
    ]


def validate_json_output(output: str, expected: dict) -> bool:
    try:
        return json.loads(output.strip()) == expected
    except (json.JSONDecodeError, TypeError):
        return False


def run(submission_root: Path) -> list[dict]:
    if os.environ.get("DREAMCO_ARENA_SANDBOX_REQUIRED") != "1":
        raise RuntimeError("DREAMCO_ARENA_SANDBOX_REQUIRED=1 is mandatory for VC-LOG-001")
    if not os.environ.get("DREAMCO_ARENA_SANDBOX_IMAGE"):
        raise RuntimeError("DREAMCO_ARENA_SANDBOX_IMAGE must identify the digest-addressed arena image")

    manifest_expected = json.loads((FIXTURE_DIR / "expected.json").read_text(encoding="utf-8"))
    submissions = load_challenge_submissions(submission_root, CHALLENGE_ID, manifest_expected)
    source_commits = load_specialist_commits(submission_root)
    engine = LanguageArenaEngine()
    by_language: dict[str, list] = {language: [] for language in submissions}

    for case_number, (test_input, expected) in enumerate(build_test_cases(), 1):
        results = engine.run_competition(
            CHALLENGE_ID,
            TRACK,
            f"{PROMPT} Fixture {case_number}/7.",
            submissions,
            test_input,
            lambda output, expected=expected: validate_json_output(output, expected),
            source_commits,
            sandbox_required=True,
        )
        for result in results:
            by_language[result.language].append(result)

    summary = []
    for language, results in sorted(by_language.items()):
        summary.append({
            "language": language,
            "source_commit": source_commits[language],
            "cases_passed": sum(item.passed_tests for item in results),
            "case_count": len(results),
            "all_passed": len(results) == 7 and all(item.passed_tests for item in results),
            "mean_score": sum(item.score for item in results) / len(results) if results else 0.0,
        })
    print(json.dumps({
        "schema": "dreamco.vc_log_arena_run.v1",
        "challenge_id": CHALLENGE_ID,
        "sandbox_required": True,
        "training_approval": "NOT_GRANTED",
        "results": summary,
    }, indent=2, sort_keys=True))
    if not all(item["all_passed"] for item in summary):
        raise SystemExit(1)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submission-root", type=Path, required=True)
    arguments = parser.parse_args()
    run(arguments.submission_root)
