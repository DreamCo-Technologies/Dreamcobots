import sqlite3

from buddy.knowledge.capability_library import CapabilityLibrary


def make_arena_db(path, *, games=6, inputs=2, environment="Linux-x86_64-test"):
    with sqlite3.connect(path) as conn:
        conn.execute("""
            CREATE TABLE language_arena_runs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recorded_at TEXT NOT NULL,
                challenge_id TEXT NOT NULL,
                environment TEXT NOT NULL,
                language TEXT NOT NULL,
                owner_repo TEXT NOT NULL,
                toolchain_available INTEGER NOT NULL,
                passed_tests INTEGER NOT NULL,
                exec_ms REAL NOT NULL,
                peak_rss_bytes INTEGER NOT NULL,
                artifact_bytes INTEGER NOT NULL,
                source_sha256 TEXT NOT NULL,
                source_commit TEXT NOT NULL,
                test_input_sha256 TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE language_arena_elo (
                challenge_id TEXT NOT NULL,
                environment TEXT NOT NULL,
                language TEXT NOT NULL,
                rating REAL NOT NULL,
                games INTEGER NOT NULL
            )
        """)
        owners = {
            "python": "DreamCo-Technologies/dreamco-language-labs",
            "c": "DreamCo-Technologies/dreamco-c-embedded",
            "rust": "DreamCo-Technologies/dreamco-rust-runtime",
            "swift": "DreamCo-Technologies/dreamco-swift-platform",
        }
        ratings = {"python": 1488, "c": 1536, "rust": 1464, "swift": 1512}
        for language, owner in owners.items():
            for index in range(inputs):
                conn.execute("""
                    INSERT INTO language_arena_runs (
                        recorded_at, challenge_id, environment, language, owner_repo,
                        toolchain_available, passed_tests, exec_ms, peak_rss_bytes,
                        artifact_bytes, source_sha256, source_commit, test_input_sha256
                    ) VALUES (?, 'VC-INDEX-001', ?, ?, ?, 1, 1, ?, ?, ?, ?, ?, ?)
                """, (
                    f"2026-12-10T00:00:0{index}Z", environment, language, owner,
                    float(index + 1), 1024 * (index + 1), 4096 * (index + 1),
                    (language[0] * 64), ("a" * 39) + str(index),
                    (str(index + 1) * 64),
                ))
            conn.execute("""
                INSERT INTO language_arena_elo(challenge_id, environment, language, rating, games)
                VALUES ('VC-INDEX-001', ?, ?, ?, ?)
            """, (environment, language, ratings[language], games))


def test_capability_library_recommends_only_with_complete_scoped_evidence(tmp_path):
    arena_db = tmp_path / "arena.db"
    make_arena_db(arena_db)
    library = CapabilityLibrary(tmp_path / "capability.sqlite3")
    result = library.recommend_arena_language(
        challenge_id="VC-INDEX-001",
        environment="Linux-x86_64-test",
        arena_db_path=arena_db,
    )
    assert result["status"] == "recommended"
    assert result["recommended_language"] == "c"
    assert result["scope"] == "same challenge and same environment only"
    assert len(result["candidates"]) == 4
    assert result["candidates"][0]["source_commit"] == "a" * 39 + "1"


def test_capability_library_refuses_weak_or_cross_environment_evidence(tmp_path):
    arena_db = tmp_path / "arena.db"
    make_arena_db(arena_db, games=3, inputs=1)
    library = CapabilityLibrary(tmp_path / "capability.sqlite3")
    weak = library.recommend_arena_language(
        challenge_id="VC-INDEX-001",
        environment="Linux-x86_64-test",
        arena_db_path=arena_db,
    )
    assert weak["status"] == "insufficient_evidence"
    wrong_environment = library.recommend_arena_language(
        challenge_id="VC-INDEX-001",
        environment="Darwin-arm64-test",
        arena_db_path=arena_db,
    )
    assert wrong_environment["status"] == "insufficient_evidence"
    assert wrong_environment["recommended_language"] is None
