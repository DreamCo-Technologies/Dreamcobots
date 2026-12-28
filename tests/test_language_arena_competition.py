from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys

from scripts.language_arena_competition import ArenaResult, LANGUAGE_OWNERS, LanguageArenaEngine
from scripts.run_re_arena_demo import (
    SUBMISSIONS, TEST_HEX, TEST_CASES, load_specialist_commits, load_specialist_submissions, validate_packet_json,
)
from scripts.validate_language_arena_catalog import CATALOG, validate_catalog
from scripts.generate_language_arena_leaderboard import build_leaderboard
from scripts.arena_sandbox import DockerSandbox


def test_macos_inventory_never_executes_specialist_submissions_on_host():
    from pathlib import Path

    workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/language-arena.yml").read_text(encoding="utf-8")
    macos = workflow.split("  macos-toolchain-inventory:", 1)[1]
    assert "run_re_arena_demo.py" not in macos
    assert "run_vc_vector_demo.py" not in macos
    assert "checkout@v4" not in macos
    assert '"submission_execution": "NOT_RUN"' in macos
    assert "No supported isolated macOS submission sandbox is configured" in macos


def test_packet_contract_accepts_expected_output():
    assert validate_packet_json('{"magic":"DC","division_id":18,"status":1,"payload_len":256}')


def test_packet_contract_rejects_wrong_length():
    assert not validate_packet_json('{"magic":"DC","division_id":18,"status":1,"payload_len":255}')


def test_binary_packet_corpus_covers_six_distinct_boundary_inputs():
    assert len(TEST_CASES) == 6
    assert len({item[0] for item in TEST_CASES}) == 6
    assert len({json.dumps(item[1], sort_keys=True) for item in TEST_CASES}) == 6
    for raw_hex, expected in TEST_CASES:
        assert validate_packet_json(json.dumps(expected), expected)
    assert TEST_CASES[1][1]["payload_len"] == 0
    assert TEST_CASES[2][1]["payload_len"] == 65535
    assert TEST_CASES[4][1]["payload_len"] == 65280
    assert TEST_CASES[5][1]["payload_len"] == 32768


def test_engine_persists_run_and_review_queue(tmp_path):
    db = tmp_path / "evidence.db"
    queue = tmp_path / "review.jsonl"
    engine = LanguageArenaEngine(str(db), str(queue))
    result = engine.evaluate_submission(
        "TEST-001", "reverse_engineering", "python",
        SUBMISSIONS["python"], TEST_HEX, validate_packet_json, "a" * 40, sandbox_required=False,
    )
    assert result.compiled
    assert result.passed_tests
    with sqlite3.connect(db) as conn:
        row = conn.execute(
            "SELECT passed_tests, source_sha256, test_input_sha256, source_commit, peak_rss_bytes_value, peak_rss_status FROM language_arena_runs"
        ).fetchone()
    assert row[0] == 1
    assert len(row[1]) == 64 and len(row[2]) == 64
    assert row[3] == "a" * 40
    assert row[5] in {"MEASURED", "UNAVAILABLE"}
    assert (row[4] is None) == (row[5] == "UNAVAILABLE")


def test_winner_is_marked_review_pending(tmp_path):
    queue = tmp_path / "review.jsonl"
    engine = LanguageArenaEngine(str(tmp_path / "evidence.db"), str(queue))
    results = engine.run_competition(
        "TEST-002", "reverse_engineering", "decode packet",
        {"python": SUBMISSIONS["python"]}, TEST_HEX, validate_packet_json,
        sandbox_required=False,
    )
    assert results[0].passed_tests
    record = json.loads(queue.read_text().strip())
    assert record["status"] == "REVIEW_PENDING_NOT_TRAINING_APPROVED"
    assert record["provenance_review"] == "PENDING"
    assert record["license_review"] == "PENDING"
    assert record["clean_room_review"] == "PENDING"
    assert record["secret_and_personal_data_scan"] == "PENDING"
    assert record["training_approval"] == "REQUIRED"


def test_specialist_loader_requires_all_four_manifest_validated_sources(tmp_path):
    import json

    extensions = {"python": "py", "c": "c", "rust": "rs", "swift": "swift"}
    expected = {"magic": "DC", "division_id": 18, "status": 1, "payload_len": 256}
    for language, extension in extensions.items():
        directory = tmp_path / language / "arena" / "submissions" / "re-bin-001"
        directory.mkdir(parents=True)
        (directory / f"main.{extension}").write_text("fixture source", encoding="utf-8")
        manifest = {
            "schema": "dreamco.arena_submission.v1",
            "challenge_id": "RE-BIN-001",
            "language": language,
            "entrypoint": f"main.{extension}",
            "expected_output": expected,
            "network_required": False,
            "deterministic": True,
        }
        (directory / "submission.json").write_text(json.dumps(manifest), encoding="utf-8")
    loaded = load_specialist_submissions(tmp_path)
    assert set(loaded) == {"python", "c", "rust", "swift"}
    assert all(value == "fixture source" for value in loaded.values())


def test_specialist_loader_rejects_mismatched_manifest(tmp_path):
    import json
    directory = tmp_path / "python" / "arena" / "submissions" / "re-bin-001"
    directory.mkdir(parents=True)
    (directory / "main.py").write_text("pass", encoding="utf-8")
    (directory / "submission.json").write_text(json.dumps({
        "schema": "dreamco.arena_submission.v1",
        "challenge_id": "OTHER",
        "language": "python",
        "entrypoint": "main.py",
        "expected_output": {"magic": "DC", "division_id": 18, "status": 1, "payload_len": 256},
        "network_required": False,
        "deterministic": True,
    }), encoding="utf-8")
    import pytest
    with pytest.raises((ValueError, FileNotFoundError)):
        load_specialist_submissions(tmp_path)


def test_ten_challenge_catalog_is_valid_and_truthful():
    payload = json.loads(CATALOG.read_text(encoding="utf-8"))
    assert validate_catalog(payload) == []
    assert len(payload["challenges"]) == 10
    assert sum(item["status"] == "implemented" for item in payload["challenges"]) == 3
    references = [item for item in payload["challenges"] if item.get("reference_status") == "python_reference_available_not_four_language_complete"]
    assert len(references) == 7
    assert all(item["status"] == "spec_only" and item["four_language_execution_status"] == "NOT_IMPLEMENTED" for item in references)


def test_catalog_rejects_claiming_spec_only_challenge_is_implemented():
    payload = json.loads(CATALOG.read_text(encoding="utf-8"))
    spec_only = next(item for item in payload["challenges"] if item["status"] == "spec_only")
    spec_only["status"] = "implemented"
    assert any(
        "only RE-BIN-001, VC-INDEX-001, and sandbox-verified VC-LOG-001" in error
        for error in validate_catalog(payload)
    )


def test_language_owners_match_independent_specialist_repositories():
    assert LANGUAGE_OWNERS == {
        "python": "DreamCo-Technologies/dreamco-language-labs",
        "c": "DreamCo-Technologies/dreamco-c-embedded",
        "rust": "DreamCo-Technologies/dreamco-rust-runtime",
        "swift": "DreamCo-Technologies/dreamco-swift-platform",
    }


def test_challenge_scoped_elo_is_idempotent(tmp_path):
    engine = LanguageArenaEngine(str(tmp_path / "elo.db"), str(tmp_path / "review.jsonl"))
    common = {
        "challenge_id": "ELO-TEST-001",
        "track": "vibe_coding",
        "owner_repo": "DreamCo-Technologies/dreamco-language-labs",
        "toolchain_available": True,
        "compiled": True,
        "compile_ms": 1.0,
        "exec_ms": 2.0,
        "peak_rss_bytes": 1024,
        "artifact_bytes": 512,
        "source_sha256": "a" * 64,
        "test_input_sha256": "b" * 64,
        "environment": "Linux-x86_64-test",
    }
    winner = ArenaResult(language="python", passed_tests=True, score=95.0, **common)
    loser = ArenaResult(language="c", passed_tests=False, score=0.0,
                        **{**common, "owner_repo": "DreamCo-Technologies/dreamco-c-embedded",
                           "source_sha256": "c" * 64})
    first = engine._update_elo("ELO-TEST-001", [winner, loser])
    second = engine._update_elo("ELO-TEST-001", [winner, loser])
    assert first["python"] > 1500.0
    assert first["c"] < 1500.0
    assert second == first
    with sqlite3.connect(tmp_path / "elo.db") as conn:
        competitions = conn.execute("SELECT COUNT(*) FROM language_arena_elo_competitions").fetchone()[0]
        games = conn.execute("SELECT SUM(games) FROM language_arena_elo").fetchone()[0]
    assert competitions == 1
    assert games == 2


def test_leaderboard_projection_contains_only_latest_evidence(tmp_path):
    db = tmp_path / "arena.db"
    engine = LanguageArenaEngine(str(db), str(tmp_path / "review.jsonl"))
    engine.evaluate_submission(
        "DASH-001", "reverse_engineering", "python",
        'print(\'{"magic":"DC","division_id":18,"status":1,"payload_len":256}\')',
        TEST_HEX, validate_packet_json, "d" * 40, sandbox_required=False,
    )
    payload = build_leaderboard(db)
    assert payload["status"] == "evidence_available"
    assert payload["summary"]["challenge_count"] == 1
    contender = payload["challenges"][0]["contenders"][0]
    assert contender["language"] == "python"
    assert contender["status"] == "pass"
    assert contender["source_commit"] == "d" * 40
    assert len(contender["test_input_sha256"]) == 64
    assert contender["peak_rss_status"] in {"MEASURED", "UNAVAILABLE"}
    assert (contender["peak_rss_bytes"] is None) == (contender["peak_rss_status"] == "UNAVAILABLE")
    assert "stdout" not in contender


def test_legacy_evidence_database_migrates_without_relabeling_old_hashes(tmp_path):
    db = tmp_path / "legacy.db"
    with sqlite3.connect(db) as conn:
        conn.execute("""
            CREATE TABLE language_arena_runs (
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
        """)
        conn.execute("""
            INSERT INTO language_arena_runs (
                recorded_at, challenge_id, track, language, owner_repo,
                compiled, passed_tests, compile_ms, exec_ms, peak_rss_kb,
                artifact_bytes, score, evidence_sha256, error
            ) VALUES ('2026-01-01T00:00:00Z','OLD-001','reverse_engineering',
                      'python','DreamCo-Technologies/dreamco-language-labs',
                      1,1,2,3,128,100,80,'legacy-composite-hash',NULL)
        """)
        conn.execute("""
            INSERT INTO language_arena_runs (
                recorded_at, challenge_id, track, language, owner_repo,
                compiled, passed_tests, compile_ms, exec_ms, peak_rss_kb,
                artifact_bytes, score, evidence_sha256, error
            ) VALUES ('2026-01-01T00:00:00Z','OLD-ZERO','reverse_engineering',
                      'rust','DreamCo-Technologies/dreamco-rust-runtime',
                      1,1,2,3,0,100,80,'legacy-zero-rss',NULL)
        """)
    LanguageArenaEngine(str(db), str(tmp_path / "review.jsonl"))
    with sqlite3.connect(db) as conn:
        row = conn.execute("""
            SELECT toolchain_available, peak_rss_bytes, source_sha256,
                   evidence_sha256, test_input_sha256, environment, source_commit,
                   peak_rss_bytes_value, peak_rss_status
            FROM language_arena_runs WHERE challenge_id='OLD-001'
        """).fetchone()
    assert row[0] == 1
    assert row[1] == 128 * 1024
    assert row[2] == ""
    assert row[3] == "legacy-composite-hash"
    assert row[4] == ""
    assert row[5] == "legacy_unverified"
    assert row[6] == ""
    assert row[7] == 128 * 1024
    assert row[8] == "MEASURED"
    with sqlite3.connect(db) as conn:
        zero_row = conn.execute("""
            SELECT peak_rss_bytes_value, peak_rss_status
            FROM language_arena_runs WHERE challenge_id='OLD-ZERO'
        """).fetchone()
    assert zero_row == (None, "UNAVAILABLE")


def test_unavailable_rss_is_null_and_explicitly_unavailable(tmp_path, monkeypatch):
    db = tmp_path / "no-rss.db"
    engine = LanguageArenaEngine(str(db), str(tmp_path / "review.jsonl"))
    output = json.dumps({"magic": "DC", "division_id": 18, "status": 1, "payload_len": 256})

    def no_rss_measurement(command, cwd, stdin_data, timeout, sandbox=None):
        return 0, output, "", 1.0, None

    monkeypatch.setattr(
        LanguageArenaEngine,
        "_measure_command",
        staticmethod(no_rss_measurement),
    )
    result = engine.evaluate_submission(
        "RSS-001",
        "reverse_engineering",
        "python",
        SUBMISSIONS["python"],
        TEST_HEX,
        validate_packet_json,
        "e" * 40,
        sandbox_required=False,
    )
    assert result.passed_tests
    assert result.peak_rss_bytes is None
    with sqlite3.connect(db) as conn:
        row = conn.execute(
            "SELECT peak_rss_bytes, peak_rss_bytes_value, peak_rss_status "
            "FROM language_arena_runs WHERE challenge_id='RSS-001'"
        ).fetchone()
    assert row == (0, None, "UNAVAILABLE")
    contender = build_leaderboard(db)["challenges"][0]["contenders"][0]
    assert contender["peak_rss_bytes"] is None
    assert contender["peak_rss_status"] == "UNAVAILABLE"


def test_arena_cli_requires_real_specialist_checkouts():
    result = subprocess.run(
        [sys.executable, "scripts/run_re_arena_demo.py"],
        text=True, capture_output=True, check=False,
        env={**os.environ, "PYTHONPATH": "."},
    )
    assert result.returncode == 2
    assert "--submission-root" in result.stderr


def test_vector_similarity_contract_checks_order_and_scores():
    from scripts.run_vc_vector_demo import EXPECTED, TEST_INPUT, build_large_case, validate_vector_json

    output = json.dumps(EXPECTED)
    assert validate_vector_json(output)
    wrong_order = json.dumps(list(reversed(EXPECTED)))
    assert not validate_vector_json(wrong_order)
    wrong_score = json.dumps([{**EXPECTED[0], "score": 0.5}, *EXPECTED[1:]])
    assert not validate_vector_json(wrong_score)
    assert TEST_INPUT.startswith("3 4\n")
    large_input, large_expected = build_large_case()
    assert len(large_input.splitlines()) == 50_002
    assert len(large_expected) == 10


def test_vector_submission_loader_checks_all_four_manifests(tmp_path):
    from scripts.run_re_arena_demo import load_challenge_submissions

    extensions = {"python": "py", "c": "c", "rust": "rs", "swift": "swift"}
    expected = [
        {"id": "alpha", "score": 1.0},
        {"id": "gamma", "score": 0.6},
        {"id": "beta", "score": 0.0},
        {"id": "zero", "score": 0.0},
    ]
    for language, extension in extensions.items():
        directory = tmp_path / language / "arena" / "submissions" / "vc-index-001"
        directory.mkdir(parents=True)
        (directory / f"main.{extension}").write_text("source", encoding="utf-8")
        (directory / "submission.json").write_text(json.dumps({
            "schema": "dreamco.arena_submission.v1",
            "challenge_id": "VC-INDEX-001",
            "language": language,
            "entrypoint": f"main.{extension}",
            "expected_output": expected,
            "network_required": False,
            "deterministic": True,
        }), encoding="utf-8")
    loaded = load_challenge_submissions(tmp_path, "VC-INDEX-001", expected)
    assert set(loaded) == {"python", "c", "rust", "swift"}


def test_docker_sandbox_command_enforces_isolation_and_resource_limits(tmp_path):
    image_id = "sha256:" + "a" * 64
    sandbox = DockerSandbox(image_id)
    sandbox.docker = "docker"  # command construction is tested without a daemon
    source = tmp_path / "solution.c"
    source.write_text("int main(void) { return 0; }", encoding="utf-8")
    command = sandbox.build_command(
        ["clang", str(source), "-o", str(tmp_path / "solution")],
        tmp_path, "dreamco-arena-unit-test",
    )
    for flag in ("--network", "none", "--read-only", "--cap-drop", "ALL",
                 "--pids-limit", "64", "--memory", "512m", "--cpus", "1",
                 "--security-opt", "no-new-privileges:true", "--user", "10001:10001"):
        assert flag in command
    assert image_id in command
    assert "/workspace/solution.c" in command
    assert "head -c 1048576" in " ".join(command)
    assert str(tmp_path) not in " ".join(command[command.index(image_id) + 1:])


def test_untrusted_submission_fails_closed_without_sandbox(tmp_path, monkeypatch):
    monkeypatch.setenv("DREAMCO_ARENA_SANDBOX_REQUIRED", "1")
    monkeypatch.delenv("DREAMCO_ARENA_SANDBOX_IMAGE", raising=False)
    engine = LanguageArenaEngine(str(tmp_path / "sandbox.db"), str(tmp_path / "review.jsonl"))
    result = engine.evaluate_submission(
        "UNTRUSTED-001", "vibe_coding", "python",
        'print("must not execute")', "", lambda output: True,
    )
    assert not result.compiled
    assert not result.passed_tests
    assert result.error == "SANDBOX_REQUIRED"
    assert result.owner_repo == "DreamCo-Technologies/Dreamcobots"


def test_specialist_commit_loader_rejects_dirty_worktrees(tmp_path):
    root = tmp_path / "specialists"
    for language in ("python", "c", "rust", "swift"):
        repo = root / language
        repo.mkdir(parents=True)
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.email", "arena@example.invalid"], cwd=repo, check=True)
        subprocess.run(["git", "config", "user.name", "Arena Test"], cwd=repo, check=True)
        (repo / "README.md").write_text("clean snapshot\n", encoding="utf-8")
        subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "fixture"], cwd=repo, check=True)
    (root / "python" / "README.md").write_text("modified snapshot\n", encoding="utf-8")
    import pytest
    with pytest.raises(ValueError, match="Dirty specialist worktree"):
        load_specialist_commits(root)
