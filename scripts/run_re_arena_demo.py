"""Run RE-BIN-001 against four reviewed, repository-owned fixtures."""
from __future__ import annotations

import argparse
import json
import sys
import subprocess
from pathlib import Path

from scripts.language_arena_competition import LanguageArenaEngine

PROMPT = (
    "Decode a six-byte frame: magic DC (2 bytes), division_id (1 byte), "
    "status (1 byte), payload_len (2-byte unsigned big-endian). Emit JSON."
)
TEST_HEX = "444312010100"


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


def validate_packet_json(output: str) -> bool:
    value = json.loads(output.strip())
    return (value == {"magic": "DC", "division_id": 18, "status": 1, "payload_len": 256})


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
    results = LanguageArenaEngine().run_competition(
        "RE-BIN-001", "reverse_engineering", PROMPT, submissions,
        TEST_HEX, validate_packet_json, source_commits, sandbox_required=False,
    )
    for rank, result in enumerate(results, 1):
        status = "PASS" if result.passed_tests else ("SKIP" if not result.toolchain_available else "FAIL")
        print(f"#{rank} {result.language.upper():6} {status:4} score={result.score:6.3f} "
              f"exec={result.exec_ms:8.3f}ms rss={result.peak_rss_bytes}B "
              f"repo={result.owner_repo}")
    if not any(item.passed_tests for item in results):
        sys.exit(1)
