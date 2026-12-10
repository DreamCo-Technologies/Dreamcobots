"""Run RE-BIN-001 against four reviewed, repository-owned fixtures."""
from __future__ import annotations

import argparse
import json
import sys
import subprocess
import statistics
from pathlib import Path

from scripts.language_arena_competition import LanguageArenaEngine

PROMPT = (
    "Decode a six-byte frame: magic DC (2 bytes), division_id (1 byte), "
    "status (1 byte), payload_len (2-byte unsigned big-endian). Emit JSON."
)
TEST_HEX = "444312010100"
TEST_CASES = [
    ("444312010100", {"magic": "DC", "division_id": 18, "status": 1, "payload_len": 256}),
    ("444300000000", {"magic": "DC", "division_id": 0, "status": 0, "payload_len": 0}),
    ("4443ff02ffff", {"magic": "DC", "division_id": 255, "status": 2, "payload_len": 65535}),
    ("44437f010001", {"magic": "DC", "division_id": 127, "status": 1, "payload_len": 1}),
    ("44430003ff00", {"magic": "DC", "division_id": 0, "status": 3, "payload_len": 65280}),
    ("4443a5018000", {"magic": "DC", "division_id": 165, "status": 1, "payload_len": 32768}),
]


SUBMISSIONS = {
    "python": """import json, struct, sys
raw = bytes.fromhex(sys.stdin.read().strip())
if len(raw) != 6 or raw[:2] != b"DC":
    raise SystemExit(2)
magic, division_id, status, payload_len = struct.unpack(">2sBBH", raw)
print(json.dumps({"magic": magic.decode("ascii"), "division_id": division_id,
                  "status": status, "payload_len": payload_len}, sort_keys=True))
""",
    "c": r'''#include <stdint.h>
#include <stdio.h>
#include <string.h>
int main(void) {
    char hex[64];
    unsigned int b[6];
    if (scanf("%63s", hex) != 1 || strlen(hex) != 12) return 2;
    for (int i = 0; i < 6; ++i) {
        unsigned int value = 0;
        if (sscanf(hex + (2 * i), "%2x", &value) != 1) return 2;
        b[i] = value;
    }
    if (b[0] != 0x44 || b[1] != 0x43) return 2;
    unsigned int length = (b[4] << 8) | b[5];
    printf("{\"magic\":\"DC\",\"division_id\":%u,\"status\":%u,\"payload_len\":%u}\n",
           b[2], b[3], length);
    return 0;
}''',
    "rust": r'''use std::io::{self, Read};
fn main() {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input).unwrap();
    let s = input.trim();
    if s.len() != 12 { std::process::exit(2); }
    let bytes: Result<Vec<u8>, _> = (0..12).step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i+2], 16)).collect();
    let b = bytes.unwrap_or_else(|_| std::process::exit(2));
    if &b[0..2] != b"DC" { std::process::exit(2); }
    let length = u16::from_be_bytes([b[4], b[5]]);
    println!("{{\"magic\":\"DC\",\"division_id\":{},\"status\":{},\"payload_len\":{}}}",
             b[2], b[3], length);
}''',
    "swift": r'''import Foundation
let input = String(data: FileHandle.standardInput.readDataToEndOfFile(), encoding: .utf8)!.trimmingCharacters(in: .whitespacesAndNewlines)
guard input.count == 12 else { exit(2) }
var bytes = [UInt8]()
var index = input.startIndex
for _ in 0..<6 {
    let next = input.index(index, offsetBy: 2)
    guard let value = UInt8(input[index..<next], radix: 16) else { exit(2) }
    bytes.append(value)
    index = next
}
guard bytes[0] == 0x44 && bytes[1] == 0x43 else { exit(2) }
let length = (UInt16(bytes[4]) << 8) | UInt16(bytes[5])
print("{\"magic\":\"DC\",\"division_id\":\(bytes[2]),\"status\":\(bytes[3]),\"payload_len\":\(length)}")
''',
}


def validate_packet_json(output: str, expected: dict | None = None) -> bool:
    value = json.loads(output.strip())
    target = expected or {"magic": "DC", "division_id": 18, "status": 1, "payload_len": 256}
    return value == target


def load_challenge_submissions(
    root: Path, challenge_id: str, expected_output: object
) -> dict[str, str]:
    """Load manifest-validated source snapshots for any registered challenge."""
    extensions = {"python": "py", "c": "c", "rust": "rs", "swift": "swift"}
    loaded: dict[str, str] = {}
    slug = challenge_id.lower()
    for language, extension in extensions.items():
        directory = root / language / "arena" / "submissions" / slug
        manifest_path = directory / "submission.json"
        source_path = directory / f"main.{extension}"
        if not manifest_path.is_file() or not source_path.is_file():
            raise FileNotFoundError(f"Missing {language} submission for {challenge_id} under {directory}")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest.get("schema") != "dreamco.arena_submission.v1":
            raise ValueError(f"Unsupported {language} submission manifest schema")
        if manifest.get("challenge_id") != challenge_id or manifest.get("language") != language:
            raise ValueError(f"Submission identity mismatch for {language}/{challenge_id}")
        if manifest.get("entrypoint") != source_path.name:
            raise ValueError(f"Submission entrypoint mismatch for {language}")
        if manifest.get("expected_output") != expected_output:
            raise ValueError(f"Submission output contract mismatch for {language}")
        if manifest.get("network_required") is not False or manifest.get("deterministic") is not True:
            raise ValueError(f"Submission safety contract mismatch for {language}")
        loaded[language] = source_path.read_text(encoding="utf-8")
    return loaded


# Specialist source revisions are pinned immutably by .github/workflows/language-arena.yml.
def load_specialist_submissions(root: Path) -> dict[str, str]:
    return load_challenge_submissions(
        root, "RE-BIN-001",
        {"magic": "DC", "division_id": 18, "status": 1, "payload_len": 256},
    )


def load_specialist_commits(root: Path) -> dict[str, str]:
    """Resolve the immutable checked-out commit for each specialist snapshot."""
    commits: dict[str, str] = {}
    for language in ("python", "c", "rust", "swift"):
        repo_path = root / language
        status = subprocess.run(
            ["git", "-C", str(repo_path), "status", "--porcelain", "--untracked-files=all"],
            text=True, capture_output=True, check=True,
        )
        if status.stdout.strip():
            raise ValueError(f"Dirty specialist worktree is not admissible evidence: {language}")
        result = subprocess.run(
            ["git", "-C", str(repo_path), "rev-parse", "HEAD"],
            text=True, capture_output=True, check=True,
        )
        commit = result.stdout.strip()
        if len(commit) != 40 or any(ch not in "0123456789abcdef" for ch in commit.lower()):
            raise ValueError(f"Invalid immutable Git commit for {language}")
        commits[language] = commit
    return commits


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--submission-root", type=Path, required=True,
                        help="Required root containing the four pinned specialist Git checkouts.")
    args = parser.parse_args()
    submissions = load_specialist_submissions(args.submission_root)
    source_commits = load_specialist_commits(args.submission_root)
    engine = LanguageArenaEngine()
    by_language: dict[str, list] = {language: [] for language in submissions}
    for case_number, (test_input, expected) in enumerate(TEST_CASES, 1):
        case_results = engine.run_competition(
            "RE-BIN-001", "reverse_engineering",
            f"{PROMPT} Test case {case_number}/{len(TEST_CASES)}.",
            submissions, test_input,
            lambda output, expected=expected: validate_packet_json(output, expected),
            source_commits, sandbox_required=False,
        )
        for result in case_results:
            by_language[result.language].append(result)

    aggregate = []
    for language, results in by_language.items():
        aggregate.append({
            "language": language,
            "passed": bool(results) and all(item.passed_tests for item in results),
            "cases_passed": sum(item.passed_tests for item in results),
            "case_count": len(results),
            "mean_score": statistics.mean(item.score for item in results) if results else 0.0,
            "median_exec_ms": statistics.median(item.exec_ms for item in results) if results else 0.0,
            "max_peak_rss_bytes": max((item.peak_rss_bytes for item in results), default=0),
            "artifact_bytes": results[-1].artifact_bytes if results else 0,
            "owner_repo": results[-1].owner_repo if results else "unknown",
        })
    aggregate.sort(key=lambda item: (item["passed"], item["mean_score"]), reverse=True)
    for rank, result in enumerate(aggregate, 1):
        status = "PASS" if result["passed"] else "FAIL"
        print(f"#{rank} {result['language'].upper():6} {status:4} "
              f"cases={result['cases_passed']}/{result['case_count']} "
              f"mean_score={result['mean_score']:6.3f} "
              f"median_exec={result['median_exec_ms']:8.3f}ms "
              f"max_rss={result['max_peak_rss_bytes']}B "
              f"repo={result['owner_repo']}")
    if not aggregate or not all(item["passed"] for item in aggregate):
        sys.exit(1)
