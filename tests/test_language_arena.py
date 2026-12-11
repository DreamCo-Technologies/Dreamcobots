"""Closed-loop 4-language arena CI suite (offline, fail-closed)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from arena.contenders.model_runner import strip_code_fences
from arena.judge.sandbox_eval import (
    compile_and_run,
    compute_score,
    passes_clean_room_gate,
    recommend_model_tier,
)
from buddy.routing.language_dispatcher import BuddyLanguageDispatcher

SAMPLE_TEST_CASES = [
    {
        "stdin": "[INFO] boot\n[ERROR] fail\n[INFO] ready\n",
        "expected_stdout": "ERROR:1\nINFO:2",
    }
]


def test_clean_room_gate_blocks_secrets() -> None:
    assert passes_clean_room_gate("print('hello')\n") is True
    assert passes_clean_room_gate("API_KEY = 'sk-1234567890abcdefghijklmno'\n") is False
    assert passes_clean_room_gate("TOKEN = 'ghp_1234567890abcdefghijklmnopqrstuvwx'\n") is False
    assert passes_clean_room_gate("AWS = 'AKIAIOSFODNN7EXAMPLE'\n") is False


def test_strip_code_fences() -> None:
    assert strip_code_fences("```python\nprint('ok')\n```") == "print('ok')\n"
    assert strip_code_fences("print('ok')") == "print('ok')\n"


def test_scoring_and_tier_recommendation() -> None:
    fast = {"passed": 2, "total": 2, "latency_ms": 1.2, "peak_mb": 2.0, "error": None}
    slow = {"passed": 2, "total": 2, "latency_ms": 40.0, "peak_mb": 25.0, "error": None}
    fail = {"passed": 0, "total": 2, "latency_ms": 5.0, "peak_mb": 4.0, "error": "x"}
    assert compute_score(fast) > compute_score(slow)
    assert compute_score(fail) == -1000.0
    task = {"category": "vibe_coding"}
    assert recommend_model_tier(task, "print(1)\n" * 20) == "45M_specialist"
    assert recommend_model_tier(task, "print(1)\n" * 120) == "250M_hybrid"
    assert recommend_model_tier(task, "print(1)\n" * 260) == "1B_flagship"


def test_python_contender_execution() -> None:
    code = Path(REPO_ROOT / "arena/contenders/python_bot/submissions/vibe_001.py").read_text()
    res = compile_and_run("python", code, SAMPLE_TEST_CASES)
    assert res["error"] is None
    assert res["passed"] == 1


@pytest.mark.skipif(shutil.which("gcc") is None and shutil.which("clang") is None, reason="C compiler missing")
def test_c_reference_vibe_001() -> None:
    code = Path(REPO_ROOT / "arena/contenders/c_bot/submissions/vibe_001.c").read_text()
    full = [
        {
            "stdin": "[INFO] boot\n[ERROR] fail\n[INFO] ready\n[WARN] slow\n[ERROR] timeout\n",
            "expected_stdout": "ERROR:2\nINFO:2\nWARN:1",
        }
    ]
    res = compile_and_run("c", code, full)
    assert res["error"] is None
    assert res["passed"] == 1


@pytest.mark.skipif(shutil.which("rustc") is None, reason="rustc missing")
def test_rust_reference_vibe_001() -> None:
    code = Path(REPO_ROOT / "arena/contenders/rust_bot/submissions/vibe_001.rs").read_text()
    full = [
        {
            "stdin": "[INFO] boot\n[ERROR] fail\n[INFO] ready\n[WARN] slow\n[ERROR] timeout\n",
            "expected_stdout": "ERROR:2\nINFO:2\nWARN:1",
        }
    ]
    res = compile_and_run("rust", code, full)
    assert res["error"] is None
    assert res["passed"] == 1


def test_synthetic_generator_and_router_trainer(tmp_path: Path) -> None:
    synth_out = tmp_path / "synth.jsonl"
    subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "arena/judge/generate_arena_tasks.py"),
            "--count",
            "4",
            "--seed",
            "7",
            "--out",
            str(synth_out),
        ],
        check=True,
    )
    lines = synth_out.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 4
    assert "clean_room_sha256" in json.loads(lines[0])

    winners_file = tmp_path / "winners.jsonl"
    winners_file.write_text(
        json.dumps(
            {
                "task_id": "rev_001",
                "category": "reverse_engineering",
                "prompt": "Decode binary packet header hex",
                "winning_lang": "c",
                "recommended_tier": "45M_specialist",
                "score": 98.5,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    policy_file = tmp_path / "policy.json"
    subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "arena/judge/router_trainer.py"),
            "--data",
            str(winners_file),
            "--save-policy",
            str(policy_file),
        ],
        check=True,
    )
    policy = json.loads(policy_file.read_text(encoding="utf-8"))
    assert policy["default_by_category"]["reverse_engineering"] == "c"


def test_dispatcher_category_and_tier_classification(tmp_path: Path) -> None:
    dispatcher = BuddyLanguageDispatcher(
        policy_path=str(tmp_path / "missing_policy.json"),
        checkpoints_dir=str(tmp_path / "checkpoints"),
    )
    rev = dispatcher.route("Reverse engineer this ELF binary header and verify hex checksum")
    assert rev["category"] == "reverse_engineering"
    assert rev["language"] == "c"
    apple = dispatcher.route("Build a macOS SwiftUI menu bar monitor using Metal shaders")
    assert apple["category"] == "apple_native"
    assert apple["language"] == "swift"
    sys_route = dispatcher.route("Create a zero-copy lock-free WebAssembly packet router")
    assert sys_route["category"] == "systems_concurrency"
    assert sys_route["language"] == "rust"
    repo = dispatcher.route("Refactor architecture across the entire repo for multi-service deployment")
    assert repo["model_tier"] == "1B_flagship"
    override = dispatcher.route("Write a quick script to parse CSV files", preferred_lang="rust")
    assert override["language"] == "rust"
    assert override["routing_reason"] == "explicit_user_override"


def test_dispatcher_hot_reloads_updated_policy(tmp_path: Path) -> None:
    policy_file = tmp_path / "buddy_router_policy.json"
    policy_file.write_text(
        json.dumps(
            {
                "default_by_category": {"vibe_coding": "python"},
                "tier_by_category": {"vibe_coding": "45M_specialist"},
                "keyword_affinities": {},
            }
        ),
        encoding="utf-8",
    )
    dispatcher = BuddyLanguageDispatcher(
        policy_path=str(policy_file),
        checkpoints_dir=str(tmp_path / "checkpoints"),
    )
    assert dispatcher.route("Build a simple vibe coded calculator")["language"] == "python"
    policy_file.write_text(
        json.dumps(
            {
                "default_by_category": {"vibe_coding": "rust"},
                "tier_by_category": {"vibe_coding": "250M_hybrid"},
                "keyword_affinities": {},
            }
        ),
        encoding="utf-8",
    )
    future = policy_file.stat().st_mtime + 2.0
    os.utime(policy_file, (future, future))
    second = dispatcher.route("Build a simple vibe coded calculator")
    assert second["language"] == "rust"
    assert second["model_tier"] == "250M_hybrid"


def test_fastapi_code_dispatch_endpoint(tmp_path: Path) -> None:
    fastapi = pytest.importorskip("fastapi")
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from pydantic import BaseModel
    from typing import Optional

    dispatcher = BuddyLanguageDispatcher(
        policy_path=str(tmp_path / "buddy_router_policy.json"),
        checkpoints_dir=str(tmp_path / "checkpoints"),
    )
    test_app = FastAPI()

    class CodeDispatchRequest(BaseModel):
        prompt: str
        preferred_lang: Optional[str] = None
        dry_run: bool = False

    @test_app.post("/api/buddy/code/dispatch")
    def dispatch_endpoint(req: CodeDispatchRequest):
        if req.dry_run:
            return dispatcher.route(req.prompt, preferred_lang=req.preferred_lang)
        return dispatcher.dispatch(req.prompt, preferred_lang=req.preferred_lang)

    client = TestClient(test_app)
    res_dry = client.post(
        "/api/buddy/code/dispatch",
        json={"prompt": "Disassemble hex packet opcodes", "dry_run": True},
    )
    assert res_dry.status_code == 200
    assert res_dry.json()["language"] == "c"
    res_exec = client.post(
        "/api/buddy/code/dispatch",
        json={"prompt": "Write a quick Python API client script", "dry_run": False},
    )
    assert res_exec.status_code == 200
    body = res_exec.json()
    assert body["language"] == "python"
    assert body["backend"] == "uninitialized_checkpoint"
    assert body["code"] is None


def test_fastapi_arena_ui_and_telemetry_endpoints(tmp_path: Path) -> None:
    pytest.importorskip("fastapi")
    from fastapi import FastAPI, HTTPException
    from fastapi.responses import FileResponse
    from fastapi.testclient import TestClient

    winners_file = tmp_path / "winners.jsonl"
    sample_match = {
        "task_id": "vibe_001",
        "category": "vibe_coding",
        "prompt": "Count log levels",
        "winning_lang": "rust",
        "recommended_tier": "45M_specialist",
        "score": 99.1,
        "metrics": {"passed": 1, "total": 1, "latency_ms": 1.1, "peak_mb": 1.8},
        "leaderboard": [
            {
                "lang": "rust",
                "score": 99.1,
                "metrics": {"passed": 1, "total": 1, "latency_ms": 1.1, "peak_mb": 1.8},
            },
            {
                "lang": "python",
                "score": 88.0,
                "metrics": {"passed": 1, "total": 1, "latency_ms": 18.0, "peak_mb": 15.0},
            },
        ],
    }
    winners_file.write_text(json.dumps(sample_match) + "\n", encoding="utf-8")
    panel_file = tmp_path / "arena_leaderboard_panel.html"
    panel_file.write_text(
        "<html><body><h1>BUDDY 4-LANGUAGE ARENA</h1></body></html>", encoding="utf-8"
    )
    dispatcher = BuddyLanguageDispatcher(
        policy_path=str(tmp_path / "buddy_router_policy.json"),
        checkpoints_dir=str(tmp_path / "checkpoints"),
    )
    test_app = FastAPI()

    @test_app.get("/api/buddy/arena/telemetry")
    def telemetry_endpoint():
        records = [
            json.loads(line)
            for line in winners_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        lang_wins: Counter = Counter()
        lang_latencies: dict = defaultdict(list)
        lang_memory: dict = defaultdict(list)
        lang_scores: dict = defaultdict(list)
        for rec in records:
            lang_wins[rec.get("winning_lang", "unknown")] += 1
            for entry in rec.get("leaderboard", []):
                lg = entry["lang"]
                metrics = entry.get("metrics", {})
                if metrics.get("passed", 0) > 0:
                    lang_latencies[lg].append(float(metrics.get("latency_ms", 0.0)))
                    lang_memory[lg].append(float(metrics.get("peak_mb", 0.0)))
                    lang_scores[lg].append(float(entry.get("score", 0.0)))
        summary = {}
        for lg in ("python", "c", "rust", "swift"):
            lats = lang_latencies[lg]
            mems = lang_memory[lg]
            scrs = lang_scores[lg]
            summary[lg] = {
                "wins": lang_wins[lg],
                "win_rate_pct": round((lang_wins[lg] / max(len(records), 1)) * 100.0, 1),
                "avg_latency_ms": round(sum(lats) / len(lats), 2) if lats else 0.0,
                "avg_peak_mb": round(sum(mems) / len(mems), 2) if mems else 0.0,
                "avg_score": round(sum(scrs) / len(scrs), 2) if scrs else 0.0,
            }
        return {
            "total_matches": len(records),
            "languages": summary,
            "policy": dispatcher._load_policy(),
            "recent_matches": list(reversed(records[-15:])),
        }

    @test_app.get("/arena", include_in_schema=False)
    def arena_ui_endpoint():
        if not panel_file.exists():
            raise HTTPException(status_code=404, detail="Panel not found")
        return FileResponse(panel_file, media_type="text/html")

    client = TestClient(test_app)
    res_tel = client.get("/api/buddy/arena/telemetry")
    assert res_tel.status_code == 200
    payload = res_tel.json()
    assert payload["total_matches"] == 1
    assert payload["languages"]["rust"]["wins"] == 1
    assert payload["languages"]["rust"]["win_rate_pct"] == 100.0
    assert payload["languages"]["python"]["avg_latency_ms"] == 18.0
    res_html = client.get("/arena")
    assert res_html.status_code == 200
    assert "text/html" in res_html.headers["content-type"]
    assert "BUDDY 4-LANGUAGE ARENA" in res_html.text
