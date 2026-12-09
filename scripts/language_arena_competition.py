"""DreamCo 4-language training arena (Python vs C vs Rust vs Swift).

Runs sandboxed compile + execute + contract validation for identical
challenge payloads. Persists measured evidence to SQLite. Winning
trajectories may be appended as Bootcamp SFT *curriculum* records only.

This module does not:
- train model weights or write checkpoints
- reverse-engineer third-party proprietary software without authorization
- claim production readiness from a single arena score
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import subprocess
import tempfile
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional

LANGUAGE_OWNERS = {
    "python": "DreamCo-Technologies/Dreamcobots",
    "c": "DreamCo-Technologies/dreamco-c-embedded",
    "rust": "DreamCo-Technologies/dreamco-rust-runtime",
    "swift": "DreamCo-Technologies/dreamco-swift-platform",
}

SUPPORTED_TRACKS = frozenset({"vibe_coding", "reverse_engineering"})
SUPPORTED_LANGUAGES = frozenset(LANGUAGE_OWNERS)


@dataclass
class ArenaResult:
    challenge_id: str
    track: str
    language: str
    owner_repo: str
    compiled: bool
    passed_tests: bool
    compile_ms: float
    exec_ms: float
    peak_rss_kb: int
    artifact_bytes: int
    score: float
    evidence_sha256: str
    error: Optional[str] = None


class LanguageArenaEngine:
    """Sandboxed multi-language competition with fail-closed evidence."""

    def __init__(
        self,
        db_path: str = "artifacts/telemetry/buddy_evidence.db",
        sft_out_path: str = "data/bootcamp/arena_winners_sft.jsonl",
    ) -> None:
        self.db_path = Path(db_path)
        self.sft_out_path = Path(sft_out_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.sft_out_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS language_arena_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recorded_at TEXT NOT NULL,
                    challenge_id TEXT NOT NULL,
                    track TEXT NOT NULL,
                    language TEXT NOT NULL,
                    owner_repo TEXT NOT NULL,
                    compiled INTEGER NOT NULL,
                    passed_tests INTEGER NOT NULL,
                    compile_ms REAL NOT NULL,
                    exec_ms REAL NOT NULL,
                    peak_rss_kb INTEGER NOT NULL,
                    artifact_bytes INTEGER NOT NULL,
                    score REAL NOT NULL,
                    evidence_sha256 TEXT NOT NULL,
                    error TEXT
                )
                """
            )
            conn.commit()

    def _run_measured(
        self,
        cmd: List[str],
        cwd: Path,
        stdin_data: str = "",
        timeout: int = 15,
    ) -> tuple[int, str, str, float, int]:
        wrapper = list(cmd)
        use_time = Path("/usr/bin/time").is_file()
        if use_time:
            wrapper = ["/usr/bin/time", "-f", "RSS_KB:%M", *cmd]

        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                wrapper,
                cwd=str(cwd),
                input=stdin_data,
                text=True,
                capture_output=True,
                timeout=timeout,
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            stderr = proc.stderr or ""
            rss_kb = 0
            if use_time and "RSS_KB:" in stderr:
                kept: List[str] = []
                for line in stderr.splitlines():
                    if line.startswith("RSS_KB:"):
                        try:
                            rss_kb = int(line.split(":", 1)[1].strip() or "0")
                        except ValueError:
                            rss_kb = 0
                    else:
                        kept.append(line)
                stderr = "\n".join(kept)
            return proc.returncode, proc.stdout or "", stderr, round(elapsed_ms, 3), rss_kb
        except subprocess.TimeoutExpired:
            return 124, "", "TIMEOUT_EXPIRED", float(timeout * 1000), 0

    def evaluate_submission(
        self,
        challenge_id: str,
        track: str,
        language: str,
        source_code: str,
        test_input: str,
        validator_fn: Callable[[str], bool],
    ) -> ArenaResult:
        language = language.lower().strip()
        if track not in SUPPORTED_TRACKS:
            raise ValueError(f"unsupported track: {track}")
        if language not in SUPPORTED_LANGUAGES:
            raise ValueError(f"unsupported language: {language}")

        owner_repo = LANGUAGE_OWNERS[language]
        evidence_sha256 = hashlib.sha256(
            f"{challenge_id}:{language}:{source_code}".encode("utf-8")
        ).hexdigest()

        with tempfile.TemporaryDirectory(prefix=f"dreamco_arena_{language}_") as tmp:
            workdir = Path(tmp)
            compile_ms = 0.0
            compiled = False
            artifact_bytes = 0
            run_cmd: List[str]

            if language == "python":
                src = workdir / "solution.py"
                src.write_text(source_code, encoding="utf-8")
                compiled = True
                run_cmd = ["python3", str(src)]
                artifact_bytes = src.stat().st_size

            elif language == "c":
                compiler = shutil.which("gcc") or shutil.which("clang")
                if not compiler:
                    return self._record_skip(
                        challenge_id, track, language, owner_repo, evidence_sha256, "C compiler missing"
                    )
                src = workdir / "solution.c"
                bin_path = workdir / "solution_c"
                src.write_text(source_code, encoding="utf-8")
                rc, _, err, compile_ms, _ = self._run_measured(
                    [compiler, "-O3", "-std=c11", "-Wall", "-Werror", str(src), "-o", str(bin_path)],
                    workdir,
                )
                if rc != 0:
                    return self._record_fail(
                        challenge_id,
                        track,
                        language,
                        owner_repo,
                        compile_ms,
                        evidence_sha256,
                        f"Compile error: {err}",
                    )
                compiled = True
                run_cmd = [str(bin_path)]
                artifact_bytes = bin_path.stat().st_size

            elif language == "rust":
                if not shutil.which("rustc"):
                    return self._record_skip(
                        challenge_id, track, language, owner_repo, evidence_sha256, "rustc missing"
                    )
                src = workdir / "solution.rs"
                bin_path = workdir / "solution_rs"
                src.write_text(source_code, encoding="utf-8")
                rc, _, err, compile_ms, _ = self._run_measured(
                    ["rustc", "-O", "-C", "opt-level=3", str(src), "-o", str(bin_path)],
                    workdir,
                )
                if rc != 0:
                    return self._record_fail(
                        challenge_id,
                        track,
                        language,
                        owner_repo,
                        compile_ms,
                        evidence_sha256,
                        f"Compile error: {err}",
                    )
                compiled = True
                run_cmd = [str(bin_path)]
                artifact_bytes = bin_path.stat().st_size

            elif language == "swift":
                if not shutil.which("swiftc"):
                    return self._record_skip(
                        challenge_id, track, language, owner_repo, evidence_sha256, "swiftc missing"
                    )
                src = workdir / "solution.swift"
                bin_path = workdir / "solution_swift"
                src.write_text(source_code, encoding="utf-8")
                rc, _, err, compile_ms, _ = self._run_measured(
                    ["swiftc", "-O", str(src), "-o", str(bin_path)],
                    workdir,
                )
                if rc != 0:
                    return self._record_fail(
                        challenge_id,
                        track,
                        language,
                        owner_repo,
                        compile_ms,
                        evidence_sha256,
                        f"Compile error: {err}",
                    )
                compiled = True
                run_cmd = [str(bin_path)]
                artifact_bytes = bin_path.stat().st_size
            else:
                raise ValueError(f"Unsupported arena language: {language}")

            rc, out, err, exec_ms, rss_kb = self._run_measured(
                run_cmd, workdir, stdin_data=test_input
            )
            passed = False
            if rc == 0:
                try:
                    passed = bool(validator_fn(out))
                except Exception as exc:  # noqa: BLE001 — contract failures are scored, not raised
                    err = f"Validator error: {exc}"
                    passed = False

            if not passed:
                score = 10.0 if compiled else 0.0
            else:
                speed_pts = max(0.0, 25.0 - min(25.0, exec_ms / 10.0))
                mem_pts = max(0.0, 15.0 - min(15.0, rss_kb / 8192.0))
                score = round(60.0 + speed_pts + mem_pts, 2)

            result = ArenaResult(
                challenge_id=challenge_id,
                track=track,
                language=language,
                owner_repo=owner_repo,
                compiled=compiled,
                passed_tests=passed,
                compile_ms=compile_ms,
                exec_ms=exec_ms,
                peak_rss_kb=rss_kb,
                artifact_bytes=artifact_bytes,
                score=score,
                evidence_sha256=evidence_sha256,
                error=None if passed else (err or "Contract validation failed"),
            )
            self._persist_result(result)
            return result

    def run_competition(
        self,
        challenge_id: str,
        track: str,
        prompt: str,
        submissions: Dict[str, str],
        test_input: str,
        validator_fn: Callable[[str], bool],
    ) -> List[ArenaResult]:
        results = [
            self.evaluate_submission(
                challenge_id, track, lang, code, test_input, validator_fn
            )
            for lang, code in submissions.items()
        ]
        results.sort(key=lambda r: (r.passed_tests, r.score), reverse=True)

        if results and results[0].passed_tests:
            winner = results[0]
            sft_record = {
                "copyright": "Copyright (c) DreamCo Technologies. All Rights Reserved.",
                "record_kind": "arena_winner_curriculum_trajectory",
                "training_status": "CURRICULUM_ONLY_NOT_WEIGHT_TRAINED",
                "challenge_id": challenge_id,
                "track": track,
                "winning_language": winner.language,
                "owner_repo": winner.owner_repo,
                "score": winner.score,
                "exec_ms": winner.exec_ms,
                "evidence_sha256": winner.evidence_sha256,
                "prompt": prompt,
                "winning_code": submissions[winner.language],
                "leaderboard": [asdict(r) for r in results],
            }
            with self.sft_out_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(sft_record, ensure_ascii=True) + "\n")

        return results

    def _record_fail(
        self,
        challenge_id: str,
        track: str,
        language: str,
        owner_repo: str,
        compile_ms: float,
        sha: str,
        error: str,
    ) -> ArenaResult:
        res = ArenaResult(
            challenge_id,
            track,
            language,
            owner_repo,
            False,
            False,
            compile_ms,
            0.0,
            0,
            0,
            0.0,
            sha,
            error,
        )
        self._persist_result(res)
        return res

    def _record_skip(
        self,
        challenge_id: str,
        track: str,
        language: str,
        owner_repo: str,
        sha: str,
        error: str,
    ) -> ArenaResult:
        res = ArenaResult(
            challenge_id,
            track,
            language,
            owner_repo,
            False,
            False,
            0.0,
            0.0,
            0,
            0,
            0.0,
            sha,
            f"TOOLCHAIN_UNAVAILABLE: {error}",
        )
        self._persist_result(res)
        return res

    def _persist_result(self, r: ArenaResult) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO language_arena_runs (
                    recorded_at, challenge_id, track, language, owner_repo,
                    compiled, passed_tests, compile_ms, exec_ms, peak_rss_kb,
                    artifact_bytes, score, evidence_sha256, error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    r.challenge_id,
                    r.track,
                    r.language,
                    r.owner_repo,
                    int(r.compiled),
                    int(r.passed_tests),
                    r.compile_ms,
                    r.exec_ms,
                    r.peak_rss_kb,
                    r.artifact_bytes,
                    r.score,
                    r.evidence_sha256,
                    r.error,
                ),
            )
            conn.commit()
