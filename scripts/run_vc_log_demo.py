"""Execute VC-LOG-001 across four pinned repositories in the required sandbox."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from scripts.language_arena_competition import LanguageArenaEngine
from scripts.run_re_arena_demo import load_challenge_submissions, load_specialist_commits

LANGUAGES = ("python", "c", "rust", "swift")
CHALLENGE_ID = "VC-LOG-001"
PROMPT = (
    "Normalize UTF-8 JSON Lines into canonical deduplicated event records. "
    "Validate required ASCII strings and canonical UTC microsecond timestamps, "
    "reject non-scalar optional values, enforce input bounds, retain malformed "
    "line/error codes, resolve equal-timestamp duplicates using the lexicographically "
    "greatest canonical JSON record independent of input order, and sort by timestamp "
    "then event ID."
)


def load_vc_log_contract(root: Path) -> tuple[str, dict[str, Any]]:
    """Require byte-identical fixtures and semantically identical expected output."""
    fixtures: dict[str, bytes] = {}
    expected: dict[str, Any] = {}
    for language in LANGUAGES:
        directory = root / language / "arena" / "submissions" / "vc-log-001"
        fixture_path = directory / "fixture.jsonl"
        expected_path = directory / "expected.json"
        if not fixture_path.is_file() or not expected_path.is_file():
            raise FileNotFoundError(f"Missing VC-LOG fixture or expected output for {language}")
        fixtures[language] = fixture_path.read_bytes()
        expected[language] = json.loads(expected_path.read_text(encoding="utf-8"))

    reference_fixture = fixtures["python"]
    reference_expected = expected["python"]
    for language in LANGUAGES[1:]:
        if fixtures[language] != reference_fixture:
            raise ValueError(f"VC-LOG fixture bytes differ from Python reference: {language}")
        if expected[language] != reference_expected:
            raise ValueError(f"VC-LOG expected output differs from Python reference: {language}")

    return reference_fixture.decode("utf-8"), reference_expected


def validate_vc_log_output(output: str, expected: dict[str, Any]) -> bool:
    try:
        value = json.loads(output)
    except (json.JSONDecodeError, TypeError):
        return False
    return value == expected


TIE_PROBE_FORWARD = (
    '{"event_id":"same","timestamp":"2026-01-01T00:00:00.000000Z","event_type":"create","payload":"alpha"}\\n'
    '{"event_id":"same","timestamp":"2026-01-01T00:00:00.000000Z","event_type":"update","payload":"beta"}\\n'
)
TIE_PROBE_REVERSE = "\\n".join(reversed(TIE_PROBE_FORWARD.splitlines())) + "\\n"
TIE_PROBE_EXPECTED = {
    "records": [
        {
            "event_id": "same",
            "event_type": "update",
            "payload": "beta",
            "timestamp": "2026-01-01T00:00:00.000000Z",
        }
    ],
    "malformed": [],
    "duplicate_ids_resolved": 1,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submission-root", type=Path, required=True)
    args = parser.parse_args()

    fixture, expected = load_vc_log_contract(args.submission_root)
    submissions = load_challenge_submissions(args.submission_root, CHALLENGE_ID, expected)
    source_commits = load_specialist_commits(args.submission_root)
    engine = LanguageArenaEngine()
    cases = (
        ("fixture", fixture, expected),
        ("tie-forward", TIE_PROBE_FORWARD, TIE_PROBE_EXPECTED),
        ("tie-reverse", TIE_PROBE_REVERSE, TIE_PROBE_EXPECTED),
    )
    results = []
    for case_id, case_input, case_expected in cases:
        case_results = engine.run_competition(
            CHALLENGE_ID,
            "vibe_coding",
            f"{PROMPT} Probe: {case_id}.",
            submissions,
            case_input,
            lambda output, target=case_expected: validate_vc_log_output(output, target),
            source_commits,
            sandbox_required=True,
        )
        for result in sorted(case_results, key=lambda item: item.language):
            status = "PASS" if result.passed_tests else "FAIL"
            print(
                f"{case_id:12} {result.language.upper():6} {status:4} "
                f"compiled={result.compiled} exec_ms={result.exec_ms:.3f} "
                f"rss_bytes={result.peak_rss_bytes or 'unavailable'} "
                f"commit={result.source_commit} error={result.error or '-'}"
            )
        results.extend(case_results)
    return 0 if len(results) == 12 and all(item.passed_tests for item in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
