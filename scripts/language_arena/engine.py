"""Core arena engine — correctness-first, evidence-preserving."""
from __future__ import annotations

import hashlib
import json
import platform
import shutil
import sqlite3
import subprocess
import tempfile
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional

from scripts.language_arena.isolation import IsolationReport, detect_isolation, run_isolated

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
    source_sha256: str
    run_id: str
    isolation_level: str
    isolation_details: str
    environment: str
    test_suite_version: str
    submission_origin: str
    error: Optional[str] = None
    repetitions: int = 1
    exec_ms_mean: float = 0.0
    exec_ms_stdev: float = 0.0


class LanguageArenaEngine:
    def __init__(
        self,
        db_path: str = "artifacts/telemetry/buddy_evidence.db",
        test_suite_version: str = "arena-v1",
    ) -> None:
        self.db_path = Path(db_path)
        self.test_suite_version = test_suite_version
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self.isolation = detect_isolation()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS language_arena_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recorded_at TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    challenge_id TEXT NOT NULL,
                    track TEXT NOT NULL,
                    language TEXT NOT NULL,
                    owner_repo TEXT NOT NULL,
                    compiled INTEGER NOT NULL,
                    passed_tests INTEGER NOT NULL,
                    compile_ms REAL NOT NULL,
                    exec_ms REAL NOT NULL,
                    exec_ms_mean REAL NOT NULL,
                    exec_ms_stdev REAL NOT NULL,
                    repetitions INTEGER NOT NULL,
                    peak_rss_kb INTEGER NOT NULL,
                    artifact_bytes INTEGER NOT NULL,
                    score REAL NOT NULL,
                    evidence_sha256 TEXT NOT NULL,
                    source_sha256 TEXT NOT NULL,
                    isolation_level TEXT NOT NULL,
                    isolation_details TEXT NOT NULL,
                    environment TEXT NOT NULL,
                    test_suite_version TEXT NOT NULL,
                    submission_origin TEXT NOT NULL,
                    error TEXT
                )
                """
            )
            conn.commit()

    def _env_string(self) -> str:
        return json.dumps(
            {
                "system": platform.system(),
                "machine": platform.machine(),
                "python": platform.python_version(),
                "platform": platform.platform(),
            },
            sort_keys=True,
        )

    def _measure_compile(self, cmd: List[str], cwd: Path, timeout: int = 60) -> tuple[int, str, float]:
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
            ms = (time.perf_counter() - t0) * 1000.0
            return proc.returncode, proc.stderr or "", round(ms, 3)
        except subprocess.TimeoutExpired:
            return 124, "COMPILE_TIMEOUT", float(timeout * 1000)

    def _rss_via_time(self, cmd: List[str], cwd: Path, stdin_data: str, timeout: int) -> tuple[int, str, str, float, int]:
        use_time = Path("/usr/bin/time").is_file()
        wrapper = ["/usr/bin/time", "-f", "RSS_KB:%M", *cmd] if use_time else list(cmd)
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                wrapper, cwd=str(cwd), input=stdin_data, text=True, capture_output=True, timeout=timeout
            )
            elapsed = (time.perf_counter() - t0) * 1000.0
            stderr = proc.stderr or ""
            rss = 0
            if use_time and "RSS_KB:" in stderr:
                kept = []
                for line in stderr.splitlines():
                    if line.startswith("RSS_KB:"):
                        try:
                            rss = int(line.split(":", 1)[1].strip() or "0")
                        except ValueError:
                            rss = 0
                    else:
                        kept.append(line)
                stderr = "\n".join(kept)
            return proc.returncode, proc.stdout or "", stderr, round(elapsed, 3), rss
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
        *,
        submission_origin: str = "reference_fixture",
        repetitions: int = 3,
        run_id: Optional[str] = None,
    ) -> ArenaResult:
        language = language.lower().strip()
        if track not in SUPPORTED_TRACKS:
            raise ValueError(f"unsupported track: {track}")
        if language not in SUPPORTED_LANGUAGES:
            raise ValueError(f"unsupported language: {language}")

        run_id = run_id or str(uuid.uuid4())
        owner_repo = LANGUAGE_OWNERS[language]
        source_sha256 = hashlib.sha256(source_code.encode("utf-8")).hexdigest()
        evidence_sha256 = hashlib.sha256(
            f"{challenge_id}:{language}:{source_sha256}:{self.test_suite_version}".encode()
        ).hexdigest()

        with tempfile.TemporaryDirectory(prefix=f"dreamco_arena_{language}_") as tmp:
            workdir = Path(tmp)
            compile_ms = 0.0
            compiled = False
            artifact_bytes = 0
            run_cmd: List[str]
            isol = self.isolation

            if language == "python":
                src = workdir / "solution.py"
                src.write_text(source_code, encoding="utf-8")
                compiled = True
                run_cmd = ["python3", str(src)]
                artifact_bytes = src.stat().st_size
            elif language == "c":
                compiler = shutil.which("gcc") or shutil.which("clang")
                if not compiler:
                    return self._finish_skip(
                        challenge_id, track, language, owner_repo, evidence_sha256, source_sha256,
                        run_id, submission_origin, "C compiler missing",
                    )
                src = workdir / "solution.c"
                bin_path = workdir / "solution_c"
                src.write_text(source_code, encoding="utf-8")
                rc, err, compile_ms = self._measure_compile(
                    [compiler, "-O2", "-std=c11", "-Wall", "-Werror", str(src), "-o", str(bin_path)],
                    workdir,
                )
                if rc != 0:
                    return self._finish_fail(
                        challenge_id, track, language, owner_repo, compile_ms, evidence_sha256,
                        source_sha256, run_id, submission_origin, f"Compile error: {err}",
                    )
                compiled = True
                run_cmd = [str(bin_path)]
                artifact_bytes = bin_path.stat().st_size
            elif language == "rust":
                if not shutil.which("rustc"):
                    return self._finish_skip(
                        challenge_id, track, language, owner_repo, evidence_sha256, source_sha256,
                        run_id, submission_origin, "rustc missing",
                    )
                src = workdir / "solution.rs"
                bin_path = workdir / "solution_rs"
                src.write_text(source_code, encoding="utf-8")
                rc, err, compile_ms = self._measure_compile(
                    ["rustc", "-C", "opt-level=2", str(src), "-o", str(bin_path)], workdir
                )
                if rc != 0:
                    return self._finish_fail(
                        challenge_id, track, language, owner_repo, compile_ms, evidence_sha256,
                        source_sha256, run_id, submission_origin, f"Compile error: {err}",
                    )
                compiled = True
                run_cmd = [str(bin_path)]
                artifact_bytes = bin_path.stat().st_size
            elif language == "swift":
                if not shutil.which("swiftc"):
                    return self._finish_skip(
                        challenge_id, track, language, owner_repo, evidence_sha256, source_sha256,
                        run_id, submission_origin, "swiftc missing",
                    )
                src = workdir / "solution.swift"
                bin_path = workdir / "solution_swift"
                src.write_text(source_code, encoding="utf-8")
                rc, err, compile_ms = self._measure_compile(
                    ["swiftc", "-O", str(src), "-o", str(bin_path)], workdir
                )
                if rc != 0:
                    return self._finish_fail(
                        challenge_id, track, language, owner_repo, compile_ms, evidence_sha256,
                        source_sha256, run_id, submission_origin, f"Compile error: {err}",
                    )
                compiled = True
                run_cmd = [str(bin_path)]
                artifact_bytes = bin_path.stat().st_size
            else:
                raise ValueError(language)

            times: List[float] = []
            last_out, last_err, last_rc, rss_kb = "", "", 1, 0
            for _ in range(max(1, repetitions)):
                # Prefer /usr/bin/time for RSS; isolation wrapper for policy.
                rc, out, err, ms, rss = self._rss_via_time(run_cmd, workdir, test_input, 15)
                times.append(ms)
                last_out, last_err, last_rc, rss_kb = out, err, rc, rss
                isol = self.isolation

            import statistics

            exec_ms = times[0]
            exec_mean = statistics.mean(times)
            exec_stdev = statistics.pstdev(times) if len(times) > 1 else 0.0

            passed = False
            if last_rc == 0:
                try:
                    passed = bool(validator_fn(last_out))
                except Exception as exc:  # noqa: BLE001
                    last_err = f"Validator error: {exc}"
                    passed = False

            # Correctness before speed: no speed/memory points without pass.
            if not passed:
                score = 10.0 if compiled else 0.0
            else:
                speed_pts = max(0.0, 25.0 - min(25.0, exec_mean / 10.0))
                mem_pts = max(0.0, 15.0 - min(15.0, rss_kb / 8192.0))
                size_pts = max(0.0, 5.0 - min(5.0, artifact_bytes / 200_000.0))
                score = round(55.0 + speed_pts + mem_pts + size_pts, 2)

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
                source_sha256=source_sha256,
                run_id=run_id,
                isolation_level=isol.level,
                isolation_details=isol.details,
                environment=self._env_string(),
                test_suite_version=self.test_suite_version,
                submission_origin=submission_origin,
                error=None if passed else (last_err or "Contract validation failed"),
                repetitions=len(times),
                exec_ms_mean=round(exec_mean, 3),
                exec_ms_stdev=round(exec_stdev, 3),
            )
            self._persist(result)
            return result

    def rank_results(self, results: List[ArenaResult]) -> List[ArenaResult]:
        # Passers always rank above failers; then score; then lower mean latency.
        return sorted(
            results,
            key=lambda r: (r.passed_tests, r.score, -r.exec_ms_mean),
            reverse=True,
        )

    def _finish_skip(self, *args) -> ArenaResult:
        (challenge_id, track, language, owner_repo, evidence_sha256, source_sha256,
         run_id, submission_origin, error) = args
        res = ArenaResult(
            challenge_id, track, language, owner_repo, False, False, 0.0, 0.0, 0, 0, 0.0,
            evidence_sha256, source_sha256, run_id, self.isolation.level, self.isolation.details,
            self._env_string(), self.test_suite_version, submission_origin,
            f"TOOLCHAIN_UNAVAILABLE: {error}",
        )
        self._persist(res)
        return res

    def _finish_fail(self, *args) -> ArenaResult:
        (challenge_id, track, language, owner_repo, compile_ms, evidence_sha256, source_sha256,
         run_id, submission_origin, error) = args
        res = ArenaResult(
            challenge_id, track, language, owner_repo, False, False, compile_ms, 0.0, 0, 0, 0.0,
            evidence_sha256, source_sha256, run_id, self.isolation.level, self.isolation.details,
            self._env_string(), self.test_suite_version, submission_origin, error,
        )
        self._persist(res)
        return res

    def _persist(self, r: ArenaResult) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO language_arena_runs (
                    recorded_at, run_id, challenge_id, track, language, owner_repo,
                    compiled, passed_tests, compile_ms, exec_ms, exec_ms_mean, exec_ms_stdev,
                    repetitions, peak_rss_kb, artifact_bytes, score, evidence_sha256, source_sha256,
                    isolation_level, isolation_details, environment, test_suite_version,
                    submission_origin, error
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    datetime.now(timezone.utc).isoformat(), r.run_id, r.challenge_id, r.track,
                    r.language, r.owner_repo, int(r.compiled), int(r.passed_tests), r.compile_ms,
                    r.exec_ms, r.exec_ms_mean, r.exec_ms_stdev, r.repetitions, r.peak_rss_kb,
                    r.artifact_bytes, r.score, r.evidence_sha256, r.source_sha256,
                    r.isolation_level, r.isolation_details, r.environment, r.test_suite_version,
                    r.submission_origin, r.error,
                ),
            )
            conn.commit()

    def detect_regressions(self, challenge_id: str, language: str, passed: bool) -> Optional[str]:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT passed_tests FROM language_arena_runs
                WHERE challenge_id = ? AND language = ?
                  AND (error IS NULL OR error NOT LIKE 'TOOLCHAIN_UNAVAILABLE%')
                ORDER BY id DESC LIMIT 1 OFFSET 1
                """,
                (challenge_id, language),
            ).fetchone()
        if row is None:
            return None
        prev_pass = bool(row[0])
        if prev_pass and not passed:
            return f"REGRESSION: {language} previously passed {challenge_id}"
        return None
