"""Starter competition RE-BIN-001: DreamCo telemetry frame clean-room decode.

Frame layout (DreamCo-owned):
  [MAGIC:2B='DC'][DIVISION_ID:1B][STATUS:1B][PAYLOAD_LEN:2B big-endian]

This is clean-room recovery of an owned format, not third-party reverse
engineering. Results are evidence metrics only — not model training.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

# Allow `python3 scripts/run_re_arena_demo.py` from repo root.
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts.language_arena_competition import LanguageArenaEngine  # noqa: E402

PROMPT = (
    "Decode hex-encoded DreamCo telemetry frames: 2-byte magic 'DC', "
    "1-byte division_id, 1-byte status, 2-byte big-endian payload_len. "
    "Output one JSON object with keys magic, division_id, status, payload_len."
)

# DC | division=18 | status=1 | payload_len=256
TEST_HEX = "444312010100\n"

SUBMISSIONS = {
    "python": r'''
import json, struct, sys
raw = bytes.fromhex(sys.stdin.read().strip())
magic, div_id, status, length = struct.unpack(">2sBBH", raw[:6])
print(json.dumps({
    "magic": magic.decode("ascii"),
    "division_id": div_id,
    "status": status,
    "payload_len": length,
}))
''',
    "c": r'''
#include <stdio.h>
#include <stdint.h>
int main(void) {
    unsigned int b0, b1, b2, b3, b4, b5;
    if (scanf("%2x%2x%2x%2x%2x%2x", &b0, &b1, &b2, &b3, &b4, &b5) != 6) return 1;
    uint16_t len = (uint16_t)((b4 << 8) | b5);
    printf("{\"magic\":\"%c%c\",\"division_id\":%u,\"status\":%u,\"payload_len\":%u}\n",
           b0, b1, b2, b3, (unsigned)len);
    return 0;
}
''',
    "rust": r'''
use std::io::{self, Read};
fn main() {
    let mut s = String::new();
    io::stdin().read_to_string(&mut s).unwrap();
    let hex = s.trim();
    let bytes: Vec<u8> = (0..hex.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&hex[i..i + 2], 16).unwrap())
        .collect();
    let magic = std::str::from_utf8(&bytes[0..2]).unwrap();
    let len = u16::from_be_bytes([bytes[4], bytes[5]]);
    println!(
        "{{\"magic\":\"{}\",\"division_id\":{},\"status\":{},\"payload_len\":{}}}",
        magic, bytes[2], bytes[3], len
    );
}
''',
    "swift": r'''
import Foundation
guard let line = readLine() else { exit(1) }
let hex = line.trimmingCharacters(in: .whitespacesAndNewlines)
var bytes: [UInt8] = []
var idx = hex.startIndex
while idx < hex.endIndex {
    let next = hex.index(idx, offsetBy: 2)
    guard let b = UInt8(hex[idx..<next], radix: 16) else { exit(1) }
    bytes.append(b)
    idx = next
}
guard bytes.count >= 6 else { exit(1) }
let magic = String(bytes: bytes[0..<2], encoding: .utf8) ?? ""
let len = (UInt16(bytes[4]) << 8) | UInt16(bytes[5])
print("{\"magic\":\"\(magic)\",\"division_id\":\(bytes[2]),\"status\":\(bytes[3]),\"payload_len\":\(len)}")
''',
}


def validate_packet_json(output: str) -> bool:
    data = json.loads(output.strip().splitlines()[-1])
    return (
        data.get("magic") == "DC"
        and data.get("division_id") == 18
        and data.get("status") == 1
        and data.get("payload_len") == 256
    )


def main() -> int:
    engine = LanguageArenaEngine()
    leaderboard = engine.run_competition(
        challenge_id="RE-BIN-001",
        track="reverse_engineering",
        prompt=PROMPT,
        submissions=SUBMISSIONS,
        test_input=TEST_HEX,
        validator_fn=validate_packet_json,
    )
    for rank, res in enumerate(leaderboard, start=1):
        print(
            f"#{rank} {res.language.upper():<7} | pass={res.passed_tests} | "
            f"score={res.score:<6} | exec={res.exec_ms}ms | repo={res.owner_repo}"
            + (f" | err={res.error}" if res.error else "")
        )
    # Fail the job only if *no* language that had a toolchain passed.
    attempted = [r for r in leaderboard if not (r.error or "").startswith("TOOLCHAIN_UNAVAILABLE")]
    if attempted and not any(r.passed_tests for r in attempted):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
