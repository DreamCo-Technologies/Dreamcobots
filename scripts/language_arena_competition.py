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
    peak_rss_bytes: int
    artifact_bytes: int
    score: float
    source_sha256: str
    test_input_sha256: str
    environment: str
    stdout: str = ""
    error: str | None = None
    source_commit: str = ""


class LanguageArenaEngine:
    """Run trusted fixtures, persist receipts, and export winners as review-pending."""

    def __init__(
        self,
        db_path: str = "artifacts/telemetry/buddy_evidence.db",
        sft_out_path: str = "data/bootcamp/arena_winners_review_queue.jsonl",
        timeout_seconds: int = 15,
    ) -> None:
        self.db_path = Path(db_path)
        self.sft_out_path = Path(sft_out_path)
        self.timeout_seconds = timeout_seconds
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
                    peak_rss_bytes INTEGER NOT NULL,
                    artifact_bytes INTEGER NOT NULL,
                    score REAL NOT NULL,
                    source_sha256 TEXT NOT NULL,
                    test_input_sha256 TEXT NOT NULL,
                    environment TEXT NOT NULL,
                    stdout TEXT NOT NULL,
                    error TEXT,
                    source_commit TEXT NOT NULL DEFAULT ''
                )
            """)
            columns = {row[1] for row in conn.execute("PRAGMA table_info(language_arena_runs)")}
            if "source_commit" not in columns:
                conn.execute("ALTER TABLE language_arena_runs ADD COLUMN source_commit TEXT NOT NULL DEFAULT ''")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_arena_challenge ON language_arena_runs(challenge_id, recorded_at)")
            conn.commit()

    @staticmethod
    def _measure_command(command: list[str], cwd: Path, stdin_data: str, timeout: int):
        """Return exit code, stdout, stderr, elapsed ms, peak RSS bytes.

        GNU time and BSD/macOS time expose different output formats. If neither
        recognized format is available, RSS is explicitly zero (unavailable).
        """
        time_bin = "/usr/bin/time"
        use_time = Path(time_bin).exists()
        if use_time and platform.system() == "Darwin":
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
            rss_bytes = 0
            for line in proc.stderr.splitlines():
                if line.startswith("DREAMCO_RSS_KB:"):
                    try:
                        rss_bytes = int(line.split(":", 1)[1].strip()) * 1024
                    except ValueError:
                        pass
                elif "maximum resident set size" in line.lower():
                    digits = "".join(ch for ch in line.split(":", 1)[-1] if ch.isdigit())
                    if digits:
                        rss_bytes = int(digits)
                else:
                    stderr_lines.append(line)
            return proc.returncode, proc.stdout, "\n".join(stderr_lines), round(elapsed, 3), rss_bytes
        except subprocess.TimeoutExpired:
            return 124, "", "TIMEOUT_EXPIRED", float(timeout * 1000), 0

    def evaluate_submission(
        self, challenge_id: str, track: str, language: str, source_code: str,
        test_input: str, validator_fn: Callable[[str], bool], source_commit: str = "",
    ) -> ArenaResult:
        language = language.lower()
        if language not in LANGUAGE_OWNERS:
            raise ValueError(f"Unsupported language: {language}")
        if track not in {"vibe_coding", "reverse_engineering"}:
            raise ValueError(f"Unsupported track: {track}")
        source_hash = hashlib.sha256(source_code.encode()).hexdigest()
        input_hash = hashlib.sha256(test_input.encode()).hexdigest()
        owner = LANGUAGE_OWNERS[language]
        env_label = f"{platform.system()}-{platform.machine()}-{platform.python_version()}"

        with tempfile.TemporaryDirectory(prefix=f"dreamco_arena_{language}_") as tmp:
            work = Path(tmp)
            if language == "python":
                src = work / "solution.py"
                src.write_text(source_code, encoding="utf-8")
                pyc = work / "solution.pyc"
                python = shutil.which("python3") or "python3"
                compile_cmd = [python, "-c",
                    "import py_compile,sys; py_compile.compile(sys.argv[1], cfile=sys.argv[2], doraise=True)",
                    str(src), str(pyc)]
                run_cmd = [python, str(src)]
                artifact = pyc
                compiler_available = bool(shutil.which("python3"))
            else:
                tool = {"c": shutil.which("clang") or shutil.which("gcc"),
                        "rust": shutil.which("rustc"), "swift": shutil.which("swiftc")}[language]
                if not tool:
                    result = ArenaResult(challenge_id, track, language, owner, False, False, False,
                        0, 0, 0, 0, 0, source_hash, input_hash, env_label,
                        error="TOOLCHAIN_UNAVAILABLE", source_commit=source_commit)
                    self._persist_result(result)
                    return result
                ext = {"c": ".c", "rust": ".rs", "swift": ".swift"}[language]
                src = work / ("solution" + ext)
                src.write_text(source_code, encoding="utf-8")
                binary = work / "solution"
                compile_cmd = ([tool, "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror", str(src), "-o", str(binary)]
                               if language == "c" else
                               [tool, "-O", str(src), "-o", str(binary)])
                run_cmd = [str(binary)]
                artifact = binary
                compiler_available = True

            compile_ms = 0.0
            if language == "python":
                rc, _, compile_err, compile_ms, _ = self._measure_command(
                    compile_cmd, work, "", self.timeout_seconds)
            else:
                rc, _, compile_err, compile_ms, _ = self._measure_command(
                    compile_cmd, work, "", self.timeout_seconds)
            if rc != 0:
                result = ArenaResult(challenge_id, track, language, owner, compiler_available,
                    False, False, compile_ms, 0, 0, 0, 0, source_hash, input_hash,
                    env_label, error=compile_err or "COMPILE_FAILED", source_commit=source_commit)
                self._persist_result(result)
                return result

            rc, stdout, stderr, exec_ms, rss_bytes = self._measure_command(
                run_cmd, work, test_input, self.timeout_seconds)
            try:
                passed = rc == 0 and bool(validator_fn(stdout))
                validation_error = None if passed else "CONTRACT_VALIDATION_FAILED"
            except Exception as exc:
                passed, validation_error = False, f"VALIDATOR_ERROR: {type(exc).__name__}: {exc}"
            # Correctness is a hard gate. Resource metrics only rank correct results.
            artifact_bytes = artifact.stat().st_size if artifact.exists() else 0
            score = 0.0
            if passed:
                speed_points = max(0.0, 15.0 - min(15.0, exec_ms / 20.0))
                # Missing RSS is not a zero-memory result and earns no memory points.
                memory_points = 0.0 if rss_bytes == 0 else max(0.0, 10.0 - min(10.0, rss_bytes / (64 * 1024 * 1024)))
                size_points = max(0.0, 5.0 - min(5.0, artifact_bytes / (2 * 1024 * 1024)))
                score = round(70.0 + speed_points + memory_points + size_points, 3)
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
                    peak_rss_bytes, artifact_bytes, score, source_sha256,
                    test_input_sha256, environment, stdout, error, source_commit
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (datetime.now(timezone.utc).isoformat(), r.challenge_id, r.track,
                  r.language, r.owner_repo, int(r.toolchain_available), int(r.compiled),
                  int(r.passed_tests), r.compile_ms, r.exec_ms, r.peak_rss_bytes,
                  r.artifact_bytes, r.score, r.source_sha256, r.test_input_sha256,
                  r.environment, r.stdout, r.error, r.source_commit))
            conn.commit()

    def run_competition(self, challenge_id: str, track: str, prompt: str,
                        submissions: Mapping[str, str], test_input: str,
                        validator_fn: Callable[[str], bool],
                        source_commits: Mapping[str, str] | None = None) -> list[ArenaResult]:
        source_commits = source_commits or {}
        results = [self.evaluate_submission(challenge_id, track, lang, code, test_input,
                                             validator_fn, source_commits.get(lang, ""))
                   for lang, code in submissions.items()]
        results.sort(key=lambda item: (item.passed_tests, item.score), reverse=True)
        winner = next((item for item in results if item.passed_tests), None)
        if winner:
            record = {
                "status": "REVIEW_PENDING_NOT_TRAINING_APPROVED",
                "challenge_id": challenge_id, "track": track, "prompt": prompt,
                "winning_language": winner.language, "owner_repo": winner.owner_repo,
                "source_sha256": winner.source_sha256, "test_input_sha256": winner.test_input_sha256,
                "source_commit": winner.source_commit,
                "source_commits": {item.language: item.source_commit for item in results},
                "score": winner.score, "environment": winner.environment,
                "winning_code": submissions[winner.language],
                "leaderboard": [asdict(item) for item in results],
            }
            with self.sft_out_path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(record, sort_keys=True) + "\n")
        return results
