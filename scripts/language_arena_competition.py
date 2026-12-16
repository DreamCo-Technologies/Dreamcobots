"""Evidence-oriented four-language benchmark runner.

Security boundary: this runner is for reviewed, repository-owned benchmark fixtures in
CI. A temporary directory is NOT a security sandbox. Never pass arbitrary user or
model-generated source to this runner. Untrusted execution requires a separately
provisioned OS/container sandbox with network disabled and resource limits enforced.
"""
from __future__ import annotations

import hashlib
import json
import os
import math
import platform
import shutil
import sqlite3
import subprocess
import tempfile
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping

from scripts.arena_sandbox import DockerSandbox


LANGUAGE_OWNERS = {
    "python": "DreamCo-Technologies/dreamco-language-labs",
    "c": "DreamCo-Technologies/dreamco-c-embedded",
    "rust": "DreamCo-Technologies/dreamco-rust-runtime",
    "swift": "DreamCo-Technologies/dreamco-swift-platform",
}


@dataclass
class ArenaResult:
    challenge_id: str
    track: str
    language: str
    owner_repo: str
    toolchain_available: bool
    compiled: bool
    passed_tests: bool
    compile_ms: float
    exec_ms: float
    peak_rss_bytes: int | None
    artifact_bytes: int
    score: float
    source_sha256: str
    test_input_sha256: str
    environment: str
    stdout: str = ""
    error: str | None = None
    source_commit: str = ""
    elo_rating: float = 1500.0


class LanguageArenaEngine:
    """Run trusted fixtures, persist receipts, and export winners as review-pending."""

    def __init__(
        self,
        db_path: str = "artifacts/telemetry/buddy_evidence.db",
        sft_out_path: str = "data/bootcamp/arena_winners_review_queue.jsonl",
        timeout_seconds: int = 15,
        sandbox_image: str | None = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.sft_out_path = Path(sft_out_path)
        self.timeout_seconds = timeout_seconds
        self.sandbox_image = sandbox_image or os.environ.get("DREAMCO_ARENA_SANDBOX_IMAGE")
        self.sandbox_required = os.environ.get("DREAMCO_ARENA_SANDBOX_REQUIRED") == "1"
        self.sandbox = DockerSandbox(self.sandbox_image) if self.sandbox_image else None
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.sft_out_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS language_arena_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    recorded_at TEXT NOT NULL,
                    challenge_id TEXT NOT NULL,
                    track TEXT NOT NULL,
                    language TEXT NOT NULL,
                    owner_repo TEXT NOT NULL,
                    toolchain_available INTEGER NOT NULL,
                    compiled INTEGER NOT NULL,
                    passed_tests INTEGER NOT NULL,
                    compile_ms REAL NOT NULL,
                    exec_ms REAL NOT NULL,
                    peak_rss_bytes INTEGER NOT NULL DEFAULT 0,
                    peak_rss_kb INTEGER NOT NULL DEFAULT 0,
                    peak_rss_bytes_value INTEGER,
                    peak_rss_status TEXT NOT NULL DEFAULT 'UNAVAILABLE',
                    artifact_bytes INTEGER NOT NULL,
                    score REAL NOT NULL,
                    source_sha256 TEXT NOT NULL DEFAULT '',
                    evidence_sha256 TEXT NOT NULL DEFAULT '',
                    test_input_sha256 TEXT NOT NULL DEFAULT '',
                    environment TEXT NOT NULL DEFAULT 'legacy_unverified',
                    stdout TEXT NOT NULL DEFAULT '',
                    error TEXT,
                    source_commit TEXT NOT NULL DEFAULT ''
                )
            """)
            original_columns = {row[1] for row in conn.execute("PRAGMA table_info(language_arena_runs)")}
            migrations = {
                "toolchain_available": "INTEGER NOT NULL DEFAULT 0",
                "peak_rss_bytes": "INTEGER NOT NULL DEFAULT 0",
                "peak_rss_kb": "INTEGER NOT NULL DEFAULT 0",
                "peak_rss_bytes_value": "INTEGER",
                "peak_rss_status": "TEXT NOT NULL DEFAULT 'UNAVAILABLE'",
                "source_sha256": "TEXT NOT NULL DEFAULT ''",
                "evidence_sha256": "TEXT NOT NULL DEFAULT ''",
                "test_input_sha256": "TEXT NOT NULL DEFAULT ''",
                "environment": "TEXT NOT NULL DEFAULT 'legacy_unverified'",
                "stdout": "TEXT NOT NULL DEFAULT ''",
                "source_commit": "TEXT NOT NULL DEFAULT ''",
            }
            for column, declaration in migrations.items():
                if column not in original_columns:
                    conn.execute(f"ALTER TABLE language_arena_runs ADD COLUMN {column} {declaration}")
            # Preserve legacy telemetry, but make the nullable value/status pair authoritative.
            if "peak_rss_kb" in original_columns and "peak_rss_bytes" not in original_columns:
                conn.execute("UPDATE language_arena_runs SET peak_rss_bytes = peak_rss_kb * 1024")
            if "peak_rss_bytes_value" not in original_columns:
                conn.execute("""
                    UPDATE language_arena_runs
                    SET peak_rss_bytes_value = CASE WHEN peak_rss_bytes > 0 THEN peak_rss_bytes ELSE NULL END,
                        peak_rss_status = CASE WHEN peak_rss_bytes > 0 THEN 'MEASURED' ELSE 'UNAVAILABLE' END
                """)
            elif "peak_rss_status" not in original_columns:
                conn.execute("""
                    UPDATE language_arena_runs
                    SET peak_rss_status = CASE
                        WHEN peak_rss_bytes_value IS NULL THEN 'UNAVAILABLE'
                        ELSE 'MEASURED'
                    END
                """)
            if "toolchain_available" not in original_columns:
                conn.execute("UPDATE language_arena_runs SET toolchain_available = 1 WHERE compiled = 1")
            conn.execute("""CREATE TABLE IF NOT EXISTS language_arena_elo (
                challenge_id TEXT NOT NULL,
                environment TEXT NOT NULL,
                language TEXT NOT NULL,
                rating REAL NOT NULL DEFAULT 1500.0,
                games INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (challenge_id, environment, language)
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS language_arena_elo_competitions (
                competition_key TEXT PRIMARY KEY,
                recorded_at TEXT NOT NULL
            )""")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_arena_challenge ON language_arena_runs(challenge_id, recorded_at)")
            conn.commit()

    @staticmethod
    def _measure_command(command: list[str], cwd: Path, stdin_data: str, timeout: int,
                         sandbox: DockerSandbox | None = None):
        """Return exit code, stdout, stderr, elapsed ms, peak RSS bytes.

        GNU time and BSD/macOS time expose different output formats. If neither
        recognized format is available, RSS is None with an explicit unavailable status.
        """
        time_bin = "/usr/bin/time"
        container_name = None
        use_time = Path(time_bin).exists() and sandbox is None
        if sandbox is not None:
            container_name = f"dreamco-arena-{os.getpid()}-{time.monotonic_ns()}"
            wrapped = sandbox.build_command(command, cwd, container_name)
        elif use_time and platform.system() == "Darwin":
            wrapped = [time_bin, "-l", *command]
        elif use_time:
            wrapped = [time_bin, "-f", "DREAMCO_RSS_KB:%M", *command]
        else:
            wrapped = command
        start = time.perf_counter()
        try:
            proc = subprocess.run(
                wrapped, cwd=str(cwd), input=stdin_data, text=True,
                capture_output=True, timeout=timeout, check=False,
                env={**os.environ, "PYTHONHASHSEED": "0"},
            )
            elapsed = (time.perf_counter() - start) * 1000
            stderr_lines = []
            rss_bytes: int | None = None
            for line in proc.stderr.splitlines():
                if line.startswith("DREAMCO_RSS_KB:"):
                    try:
                        rss_kb = int(line.split(":", 1)[1].strip())
                        if rss_kb > 0:
                            rss_bytes = rss_kb * 1024
                    except ValueError:
                        pass
                elif "maximum resident set size" in line.lower():
                    digits = "".join(ch for ch in line.split(":", 1)[-1] if ch.isdigit())
                    if digits and int(digits) > 0:
                        rss_bytes = int(digits)
                else:
                    stderr_lines.append(line)
            return proc.returncode, proc.stdout, "\n".join(stderr_lines), round(elapsed, 3), rss_bytes
        except subprocess.TimeoutExpired:
            if sandbox is not None and container_name is not None:
                sandbox.terminate(container_name)
            return 124, "", "TIMEOUT_EXPIRED", float(timeout * 1000), None

    def evaluate_submission(
        self, challenge_id: str, track: str, language: str, source_code: str,
        test_input: str, validator_fn: Callable[[str], bool], source_commit: str = "",
        sandbox_required: bool = True,
    ) -> ArenaResult:
        language = language.lower()
        if language not in LANGUAGE_OWNERS:
            raise ValueError(f"Unsupported language: {language}")
        if track not in {"vibe_coding", "reverse_engineering"}:
            raise ValueError(f"Unsupported track: {track}")
        source_hash = hashlib.sha256(source_code.encode()).hexdigest()
        input_hash = hashlib.sha256(test_input.encode()).hexdigest()
        sandbox_required = sandbox_required or self.sandbox_required
        owner = "DreamCo-Technologies/Dreamcobots" if sandbox_required and not source_commit else LANGUAGE_OWNERS[language]
        if sandbox_required and self.sandbox is None:
            result = ArenaResult(challenge_id, track, language, owner, False, False, False,
                0, 0, 0, 0, 0, source_hash, input_hash, "sandbox_required",
                error="SANDBOX_REQUIRED", source_commit=source_commit)
            self._persist_result(result)
            return result
        if self.sandbox is not None and not self.sandbox.available:
            result = ArenaResult(challenge_id, track, language, owner, False, False, False,
                0, 0, 0, 0, 0, source_hash, input_hash, "sandbox_unavailable",
                error="DOCKER_UNAVAILABLE", source_commit=source_commit)
            self._persist_result(result)
            return result
        if self.sandbox is not None:
            env_label = (f"{platform.system()}-{platform.machine()}-{platform.python_version()}-"
                         f"docker-sandbox-v1-{self.sandbox_image}")
        else:
            env_label = f"{platform.system()}-{platform.machine()}-{platform.python_version()}-native-trusted"

        temp_parent = "/dev/shm" if self.sandbox is not None and Path("/dev/shm").is_dir() else None
        with tempfile.TemporaryDirectory(prefix=f"dreamco_arena_{language}_", dir=temp_parent) as tmp:
            work = Path(tmp)
            if language == "python":
                src = work / "solution.py"
                src.write_text(source_code, encoding="utf-8")
                pyc = work / "solution.pyc"
                python = "python3" if self.sandbox else (shutil.which("python3") or "python3")
                compile_cmd = [python, "-c",
                    "import py_compile,sys; py_compile.compile(sys.argv[1], cfile=sys.argv[2], doraise=True)",
                    str(src), str(pyc)]
                run_cmd = [python, str(src)]
                artifact = pyc
                compiler_available = self.sandbox.available if self.sandbox else bool(shutil.which("python3"))
            else:
                tool = ({"c": "clang", "rust": "rustc", "swift": "swiftc"}[language]
                        if self.sandbox else
                        {"c": shutil.which("clang") or shutil.which("gcc"),
                         "rust": shutil.which("rustc"), "swift": shutil.which("swiftc")}[language])
                if not tool:
                    result = ArenaResult(challenge_id, track, language, owner, False, False, False,
                        0, 0, None, 0, 0, source_hash, input_hash, env_label,
                        error="TOOLCHAIN_UNAVAILABLE", source_commit=source_commit)
                    self._persist_result(result)
                    return result
                ext = {"c": ".c", "rust": ".rs", "swift": ".swift"}[language]
                src = work / ("solution" + ext)
                src.write_text(source_code, encoding="utf-8")
                binary = work / "solution"
                compile_cmd = ([tool, "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror", str(src), "-o", str(binary), "-ljson-c", "-lm"]
                               if language == "c" else
                               [tool, "-O", str(src), "-o", str(binary)])
                run_cmd = [str(binary)]
                artifact = binary
                compiler_available = True

            compile_ms = 0.0
            if not compiler_available:
                result = ArenaResult(challenge_id, track, language, owner, False, False, False,
                    0, 0, 0, 0, 0, source_hash, input_hash, env_label,
                    error="TOOLCHAIN_OR_SANDBOX_UNAVAILABLE", source_commit=source_commit)
                self._persist_result(result)
                return result
            if language == "python":
                rc, _, compile_err, compile_ms, _ = self._measure_command(
                    compile_cmd, work, "", self.timeout_seconds, self.sandbox)
            else:
                rc, _, compile_err, compile_ms, _ = self._measure_command(
                    compile_cmd, work, "", self.timeout_seconds, self.sandbox)
            if rc != 0:
                result = ArenaResult(challenge_id, track, language, owner, compiler_available,
                    False, False, compile_ms, 0, 0, 0, 0, source_hash, input_hash,
                    env_label, error=compile_err or "COMPILE_FAILED", source_commit=source_commit)
                self._persist_result(result)
                return result

            rc, stdout, stderr, exec_ms, rss_bytes = self._measure_command(
                run_cmd, work, test_input, self.timeout_seconds, self.sandbox)
            try:
                passed = rc == 0 and bool(validator_fn(stdout))
                validation_error = None if passed else "CONTRACT_VALIDATION_FAILED"
            except Exception as exc:
                passed, validation_error = False, f"VALIDATOR_ERROR: {type(exc).__name__}: {exc}"
            # Correctness is a hard gate. Resource metrics only rank correct results.
            artifact_bytes = artifact.stat().st_size if artifact.exists() else 0
            score = 0.0
            if passed:
                execution_points = max(0.0, 10.0 - min(10.0, exec_ms / 20.0))
                compile_points = max(0.0, 5.0 - min(5.0, compile_ms / 1000.0))
                # Missing RSS is not a zero-memory result and earns no memory points.
                memory_points = 0.0 if rss_bytes is None else max(0.0, 10.0 - min(10.0, rss_bytes / (64 * 1024 * 1024)))
                size_points = max(0.0, 5.0 - min(5.0, artifact_bytes / (2 * 1024 * 1024)))
                score = round(70.0 + execution_points + compile_points + memory_points + size_points, 3)
            result = ArenaResult(challenge_id, track, language, owner, True, True, passed,
                compile_ms, exec_ms, rss_bytes, artifact_bytes, score, source_hash,
                input_hash, env_label, stdout, None if passed else (stderr or validation_error), source_commit)
            self._persist_result(result)
            return result

    def _persist_result(self, r: ArenaResult) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO language_arena_runs (
                    recorded_at, challenge_id, track, language, owner_repo,
                    toolchain_available, compiled, passed_tests, compile_ms, exec_ms,
                    peak_rss_bytes, peak_rss_kb, peak_rss_bytes_value, peak_rss_status,
                    artifact_bytes, score, source_sha256, evidence_sha256, test_input_sha256,
                    environment, stdout, error, source_commit
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (datetime.now(timezone.utc).isoformat(), r.challenge_id, r.track,
                  r.language, r.owner_repo, int(r.toolchain_available), int(r.compiled),
                  int(r.passed_tests), r.compile_ms, r.exec_ms,
                  r.peak_rss_bytes if r.peak_rss_bytes is not None else 0,
                  r.peak_rss_bytes // 1024 if r.peak_rss_bytes is not None else 0,
                  r.peak_rss_bytes,
                  "MEASURED" if r.peak_rss_bytes is not None else "UNAVAILABLE",
                  r.artifact_bytes, r.score, r.source_sha256, r.source_sha256,
                  r.test_input_sha256, r.environment, r.stdout, r.error, r.source_commit))
            conn.commit()

    def _update_elo(self, challenge_id: str, results: list[ArenaResult]) -> dict[str, float]:
        """Update challenge- and environment-scoped Elo once per immutable input set."""
        eligible = [item for item in results if item.toolchain_available]
        environments = {item.environment for item in eligible}
        if len(eligible) < 2 or len(environments) != 1:
            return {}
        environment = next(iter(environments))
        key_material = {
            "challenge_id": challenge_id,
            "environment": environment,
            "contenders": sorted(
                (item.language, item.source_sha256, item.source_commit, item.test_input_sha256)
                for item in eligible
            ),
        }
        competition_key = hashlib.sha256(
            json.dumps(key_material, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        now = datetime.now(timezone.utc).isoformat()
        with sqlite3.connect(self.db_path) as conn:
            inserted = conn.execute(
                "INSERT OR IGNORE INTO language_arena_elo_competitions (competition_key, recorded_at) VALUES (?, ?)",
                (competition_key, now),
            ).rowcount
            current = {}
            for item in eligible:
                row = conn.execute(
                    "SELECT rating FROM language_arena_elo WHERE challenge_id=? AND environment=? AND language=?",
                    (challenge_id, environment, item.language),
                ).fetchone()
                current[item.language] = float(row[0]) if row else 1500.0
            if inserted:
                deltas = {language: 0.0 for language in current}
                games = {language: 0 for language in current}
                for index, left in enumerate(eligible):
                    for right in eligible[index + 1:]:
                        if left.passed_tests and not right.passed_tests:
                            actual_left = 1.0
                        elif right.passed_tests and not left.passed_tests:
                            actual_left = 0.0
                        elif left.passed_tests and right.passed_tests:
                            actual_left = 0.5 if math.isclose(left.score, right.score, abs_tol=1e-9) else (1.0 if left.score > right.score else 0.0)
                        else:
                            actual_left = 0.5
                        expected_left = 1.0 / (1.0 + 10.0 ** ((current[right.language] - current[left.language]) / 400.0))
                        delta = 24.0 * (actual_left - expected_left)
                        deltas[left.language] += delta
                        deltas[right.language] -= delta
                        games[left.language] += 1
                        games[right.language] += 1
                for language, rating in current.items():
                    conn.execute(
                        """INSERT INTO language_arena_elo
                           (challenge_id, environment, language, rating, games, updated_at)
                           VALUES (?, ?, ?, ?, ?, ?)
                           ON CONFLICT(challenge_id, environment, language) DO UPDATE SET
                             rating=excluded.rating,
                             games=language_arena_elo.games + excluded.games,
                             updated_at=excluded.updated_at""",
                        (challenge_id, environment, language, rating + deltas[language],
                         games[language], now),
                    )
            ratings = {}
            for item in eligible:
                row = conn.execute(
                    "SELECT rating FROM language_arena_elo WHERE challenge_id=? AND environment=? AND language=?",
                    (challenge_id, environment, item.language),
                ).fetchone()
                ratings[item.language] = float(row[0]) if row else 1500.0
            conn.commit()
        return ratings

    def run_competition(self, challenge_id: str, track: str, prompt: str,
                        submissions: Mapping[str, str], test_input: str,
                        validator_fn: Callable[[str], bool],
                        source_commits: Mapping[str, str] | None = None,
                        sandbox_required: bool = True) -> list[ArenaResult]:
        source_commits = source_commits or {}
        results = [self.evaluate_submission(challenge_id, track, lang, code, test_input,
                                             validator_fn, source_commits.get(lang, ""),
                                             sandbox_required)
                   for lang, code in submissions.items()]
        ratings = self._update_elo(challenge_id, results)
        for item in results:
            item.elo_rating = ratings.get(item.language, 1500.0)
        results.sort(key=lambda item: (item.passed_tests, item.score), reverse=True)
        winner = next((item for item in results if item.passed_tests), None)
        if winner:
            record = {
                "status": "REVIEW_PENDING_NOT_TRAINING_APPROVED",
                "provenance_review": "PENDING",
                "license_review": "PENDING",
                "clean_room_review": "PENDING",
                "secret_and_personal_data_scan": "PENDING",
                "training_approval": "REQUIRED",
                "challenge_id": challenge_id, "track": track, "prompt": prompt,
                "winning_language": winner.language, "owner_repo": winner.owner_repo,
                "source_sha256": winner.source_sha256, "test_input_sha256": winner.test_input_sha256,
                "source_commit": winner.source_commit,
                "source_commits": {item.language: item.source_commit for item in results},
                "score": winner.score, "environment": winner.environment,
                "elo_scope": f"{challenge_id}|{winner.environment}",
                "elo_rating": winner.elo_rating,
                "winning_code": submissions[winner.language],
                "leaderboard": [asdict(item) for item in results],
            }
            with self.sft_out_path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(record, sort_keys=True) + "\n")
        return results
