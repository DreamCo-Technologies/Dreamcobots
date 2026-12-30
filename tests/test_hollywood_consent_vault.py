import sqlite3

import pytest

from divisions.media_studio.consent_vault import BuddyConsentVault


def test_consent_ledger_rolls_back_partial_write_and_rejects_replay(tmp_path):
    db = tmp_path / "vault.db"
    registry = tmp_path / "registry.json"
    vault = BuddyConsentVault(db, {}, {}, registry)
    insert = "INSERT INTO events VALUES(?,?,?,?,?)"
    row = ("grant", "offer", "contract", "signature", "timestamp")
    with pytest.raises(sqlite3.IntegrityError), vault.transaction() as con:
        con.execute(insert, row)
        con.execute(insert, row)
    with vault.transaction() as con:
        assert con.execute("SELECT * FROM events").fetchall() == []
        con.execute(insert, row)
    reopened = BuddyConsentVault(db, {}, {}, registry)
    with pytest.raises(sqlite3.IntegrityError), reopened.transaction() as con:
        con.execute(insert, row)
    with reopened.transaction() as con:
        assert con.execute("SELECT * FROM events").fetchall() == [row]
