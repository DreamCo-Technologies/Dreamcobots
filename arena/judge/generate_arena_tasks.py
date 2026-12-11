"""Deterministic synthetic clean-room arena tasks."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import struct
from pathlib import Path
from typing import Any, Dict, List


def gen_vibe_kv_filter(rng: random.Random, idx: int) -> Dict[str, Any]:
    threshold = rng.randint(20, 80)
    keys = ["alpha", "beta", "gamma", "delta", "omega", "sigma"]
    test_cases = []
    for _ in range(2):
        lines = []
        passed = []
        for k in rng.sample(keys, k=rng.randint(4, 6)):
            val = rng.randint(5, 100)
            lines.append(f"{k}={val}")
            if val >= threshold:
                passed.append(f"{k}:{val}")
        passed.sort()
        test_cases.append({"stdin": "\n".join(lines) + "\n", "expected_stdout": "\n".join(passed)})
    return {
        "task_id": f"synth_vibe_kv_{idx:04d}",
        "category": "vibe_coding",
        "prompt": (
            f"Read 'key=value' integer lines. Keep value >= {threshold}, sort by key, print key:value."
        ),
        "test_cases": test_cases,
    }


def gen_rev_binary_struct(rng: random.Random, idx: int) -> Dict[str, Any]:
    magic = rng.randint(0x1000, 0x9999)
    test_cases = []
    for valid in (True, False):
        hdr_magic = magic if valid else (magic ^ 0x00FF)
        op_code = rng.randint(1, 15)
        arg_a = rng.randint(10, 500)
        arg_b = rng.randint(10, 500)
        packed = struct.pack(">HBHH", hdr_magic, op_code, arg_a, arg_b)
        expected = f"OP={op_code} SUM={arg_a + arg_b}" if valid else "BAD_MAGIC"
        test_cases.append({"stdin": packed.hex() + "\n", "expected_stdout": expected})
    return {
        "task_id": f"synth_rev_bin_{idx:04d}",
        "category": "reverse_engineering",
        "prompt": (
            f"Decode 7-byte BE frame hex: uint16 magic must be 0x{magic:04x}, uint8 op, uint16 a, uint16 b. "
            f"Print OP=<op> SUM=<a+b> or BAD_MAGIC."
        ),
        "test_cases": test_cases,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default="arena/prompts/synthetic_batch.jsonl")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    generators = [gen_vibe_kv_filter, gen_rev_binary_struct]
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    tasks: List[str] = []
    for i in range(1, args.count + 1):
        task = generators[(i - 1) % len(generators)](rng, i)
        task["clean_room_sha256"] = hashlib.sha256(
            json.dumps(task, sort_keys=True).encode()
        ).hexdigest()
        tasks.append(json.dumps(task))
    out_path.write_text("\n".join(tasks) + "\n", encoding="utf-8")
    print(f"Generated {len(tasks)} clean-room tasks -> {out_path}")


if __name__ == "__main__":
    main()
