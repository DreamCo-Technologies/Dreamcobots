"""4-language arena judge: compile, measure, score, write winners JSONL.

Trusted fixtures only in CI by default. Tempdir is not a full security sandbox.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{30,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
]


def passes_clean_room_gate(code: str) -> bool:
    return not any(p.search(code) for p in SECRET_PATTERNS)


def generate_candidate_code(lang: str, task: Dict[str, Any], contenders_dir: Path) -> Optional[str]:
    ext_map = {"python": "py", "c": "c", "rust": "rs", "swift": "swift"}
    path = contenders_dir / f"{lang}_bot" / "submissions" / f"{task['task_id']}.{ext_map[lang]}"
    if path.is_file():
        return path.read_text(encoding="utf-8")
    return None


def compile_and_run(
    lang: str,
    code: str,
    test_cases: List[Dict[str, str]],
    timeout_sec: float = 5.0,
) -> Dict[str, Any]:
    if not passes_clean_room_gate(code):
        return {
            "passed": 0,
            "total": len(test_cases),
            "latency_ms": 9999.0,
            "peak_mb": 999.0,
            "error": "clean_room_gate_failed",
        }

    with tempfile.TemporaryDirectory(prefix=f"buddy_{lang}_") as tmpdir:
        tmp = Path(tmpdir)
        run_cmd: List[str]

        if lang == "python":
            src = tmp / "solution.py"
            src.write_text(code, encoding="utf-8")
            run_cmd = ["python3", str(src)]
        elif lang == "c":
            if not (shutil.which("gcc") or shutil.which("clang")):
                return {
                    "passed": 0,
                    "total": len(test_cases),
                    "latency_ms": 0.0,
                    "peak_mb": 0.0,
                    "error": "TOOLCHAIN_UNAVAILABLE",
                }
            compiler = shutil.which("gcc") or shutil.which("clang")
            src = tmp / "solution.c"
            exe = tmp / "solution_c"
            src.write_text(code, encoding="utf-8")
            comp = subprocess.run(
                [compiler, "-O2", str(src), "-o", str(exe)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if comp.returncode != 0:
                return {
                    "passed": 0,
                    "total": len(test_cases),
                    "latency_ms": 9999.0,
                    "peak_mb": 999.0,
                    "error": (comp.stderr or "")[:300],
                }
            run_cmd = [str(exe)]
        elif lang == "rust":
            if not shutil.which("rustc"):
                return {
                    "passed": 0,
                    "total": len(test_cases),
                    "latency_ms": 0.0,
                    "peak_mb": 0.0,
                    "error": "TOOLCHAIN_UNAVAILABLE",
                }
            src = tmp / "solution.rs"
            exe = tmp / "solution_rs"
            src.write_text(code, encoding="utf-8")
            comp = subprocess.run(
                ["rustc", "-O", str(src), "-o", str(exe)],
                capture_output=True,
                text=True,
                timeout=60,
            )
            if comp.returncode != 0:
                return {
                    "passed": 0,
                    "total": len(test_cases),
                    "latency_ms": 9999.0,
                    "peak_mb": 999.0,
                    "error": (comp.stderr or "")[:300],
                }
            run_cmd = [str(exe)]
        elif lang == "swift":
            if not shutil.which("swiftc"):
                return {
                    "passed": 0,
                    "total": len(test_cases),
                    "latency_ms": 0.0,
                    "peak_mb": 0.0,
                    "error": "TOOLCHAIN_UNAVAILABLE",
                }
            src = tmp / "solution.swift"
            exe = tmp / "solution_swift"
            src.write_text(code, encoding="utf-8")
            comp = subprocess.run(
                ["swiftc", "-O", str(src), "-o", str(exe)],
                capture_output=True,
                text=True,
                timeout=60,
            )
            if comp.returncode != 0:
                return {
                    "passed": 0,
                    "total": len(test_cases),
                    "latency_ms": 9999.0,
                    "peak_mb": 999.0,
                    "error": (comp.stderr or "")[:300],
                }
            run_cmd = [str(exe)]
        else:
            raise ValueError(lang)

        passed = 0
        total_ms = 0.0
        peak_mb = 0.0
        has_gnu_time = Path("/usr/bin/time").is_file()

        for tc in test_cases:
            t0 = time.perf_counter()
            try:
                if has_gnu_time:
                    mem_file = tmp / "mem.txt"
                    wrapped = ["/usr/bin/time", "-f", "%M", "-o", str(mem_file), *run_cmd]
                    proc = subprocess.run(
                        wrapped,
                        input=tc["stdin"],
                        capture_output=True,
                        text=True,
                        timeout=timeout_sec,
                    )
                    if mem_file.exists():
                        kb = float(mem_file.read_text().strip() or 0.0)
                        peak_mb = max(peak_mb, kb / 1024.0)
                else:
                    proc = subprocess.run(
                        run_cmd,
                        input=tc["stdin"],
                        capture_output=True,
                        text=True,
                        timeout=timeout_sec,
                    )
                total_ms += (time.perf_counter() - t0) * 1000.0
                if proc.returncode == 0 and proc.stdout.strip() == tc["expected_stdout"].strip():
                    passed += 1
            except subprocess.TimeoutExpired:
                return {
                    "passed": passed,
                    "total": len(test_cases),
                    "latency_ms": timeout_sec * 1000.0,
                    "peak_mb": 999.0,
                    "error": "timeout",
                }

        return {
            "passed": passed,
            "total": len(test_cases),
            "latency_ms": round(total_ms / max(len(test_cases), 1), 3),
            "peak_mb": round(peak_mb, 3),
            "error": None,
        }


def compute_score(metrics: Dict[str, Any]) -> float:
    if metrics["passed"] == 0:
        return -1000.0
    pass_ratio = metrics["passed"] / max(metrics["total"], 1)
    return round((100.0 * pass_ratio) - (0.5 * metrics["latency_ms"]) - (0.2 * metrics["peak_mb"]), 3)


def recommend_model_tier(task: Dict[str, Any], code: str) -> str:
    lines = len(code.splitlines())
    if lines <= 60 and task.get("category") in {"vibe_coding", "reverse_engineering"}:
        return "45M_specialist"
    if lines <= 200:
        return "250M_hybrid"
    return "1B_flagship"


def main() -> None:
    parser = argparse.ArgumentParser(description="Buddy 4-Language Arena Sandbox Evaluator")
    parser.add_argument("--tasks", required=True)
    parser.add_argument("--langs", default="python,c,rust,swift")
    parser.add_argument("--contenders", default="arena/contenders")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    langs = [x.strip() for x in args.langs.split(",") if x.strip()]
    contenders_dir = Path(args.contenders)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    tasks = [
        json.loads(line)
        for line in Path(args.tasks).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    winners_records = []

    for task in tasks:
        scoreboard = []
        for lang in langs:
            code = generate_candidate_code(lang, task, contenders_dir)
            if not code:
                continue
            metrics = compile_and_run(lang, code, task["test_cases"])
            if metrics.get("error") == "TOOLCHAIN_UNAVAILABLE":
                continue
            score = compute_score(metrics)
            scoreboard.append({"lang": lang, "score": score, "metrics": metrics, "code": code})

        if not scoreboard:
            continue
        scoreboard.sort(key=lambda x: x["score"], reverse=True)
        winner = scoreboard[0]
        if winner["metrics"]["passed"] > 0:
            record = {
                "task_id": task["task_id"],
                "category": task["category"],
                "prompt": task["prompt"],
                "winning_lang": winner["lang"],
                "recommended_tier": recommend_model_tier(task, winner["code"]),
                "score": winner["score"],
                "metrics": winner["metrics"],
                "winning_code": winner["code"],
                "training_status": "REVIEW_PENDING_NOT_TRAINING_APPROVED",
                "leaderboard": [
                    {"lang": item["lang"], "score": item["score"], "metrics": item["metrics"]}
                    for item in scoreboard
                ],
            }
            winners_records.append(record)
            print(
                f"[{task['task_id']}] Winner: {winner['lang'].upper()} "
                f"(Score: {winner['score']}, {winner['metrics']['latency_ms']}ms)"
            )

    with out_path.open("a", encoding="utf-8") as f:
        for rec in winners_records:
            f.write(json.dumps(rec) + "\n")


if __name__ == "__main__":
    main()
