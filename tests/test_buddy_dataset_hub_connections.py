from __future__ import annotations

import sqlite3

import pytest

from buddy.datasets.hub import DatasetHub


def test_hub_closes_each_connection_after_commit(tmp_path):
    hub = DatasetHub(tmp_path)
    with hub._connect() as db:
        db.execute(
            "INSERT INTO research_tasks VALUES (?, ?, ?, ?, ?)",
            ("task-1", "problem", "open", "{}", "2026-12-31T00:00:00Z"),
        )
    with pytest.raises(sqlite3.ProgrammingError):
        db.execute("SELECT 1")
    with hub._connect() as db:
        assert db.execute("SELECT count(*) FROM research_tasks").fetchone()[0] == 1


def test_hub_rolls_back_and_closes_on_error(tmp_path):
    hub = DatasetHub(tmp_path)
    with pytest.raises(RuntimeError), hub._connect() as db:
        db.execute(
            "INSERT INTO research_tasks VALUES (?, ?, ?, ?, ?)",
            ("task-1", "problem", "open", "{}", "2026-12-31T00:00:00Z"),
        )
        raise RuntimeError("stop")
    with pytest.raises(sqlite3.ProgrammingError):
        db.execute("SELECT 1")
    with hub._connect() as db:
        assert db.execute("SELECT count(*) FROM research_tasks").fetchone()[0] == 0
