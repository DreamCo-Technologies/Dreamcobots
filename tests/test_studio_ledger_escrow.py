"""Run on SQLite by default or an isolated, empty PostgreSQL database in CI."""

import json
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from divisions.media_studio.consent_vault import challenge
from divisions.media_studio.ledger_store import LedgerConflict
from divisions.media_studio.music_demo import fixture
from divisions.media_studio.portal import create_app


def test_persistent_studio_ledger(tmp_path):
    tmp_path.chmod(0o700)
    job, keys, _ = fixture(tmp_path)
    (tmp_path / "verified.json").unlink()
    dsn = os.getenv("STUDIO_TEST_DSN")

    def connect():
        return create_app(tmp_path, dsn=dsn)

    app = connect()
    ledger = app.state.ledger
    auth = {}
    with TestClient(app) as c:
        for actor, key in keys.items():
            public = key.public_key().public_bytes_raw().hex()
            assert (
                c.post(
                    "/api/v1/accounts/register",
                    json={"account_id": actor, "public_key": public},
                ).status_code
                == 202
            )
            with pytest.raises(PermissionError):
                ledger.activate(actor, "00" * 32)
            token = ledger.activate(actor, public)
            auth[actor] = {"Authorization": "Bearer " + token}
    with TestClient(connect()) as c:
        for action, actor in [("offer", "artist"), ("accept", "label")]:
            gid = job["vocal_and_instrument_grants"][0]["grant_id"]
            signature = keys[actor].sign(challenge(job, gid, action)).hex()
            response = c.post(
                "/api/v1/consent/grants",
                json={
                    "job": job,
                    "grant_id": gid,
                    "action": action,
                    "signature": signature,
                },
                headers=auth[actor],
            )
            assert response.status_code == 200, response.text
        result = c.post("/api/v1/music/produce", json=job, headers=auth["label"])
        assert result.status_code == 200, result.text
        assert (
            c.post("/api/v1/music/produce", json=job, headers=auth["label"]).status_code
            == 409
        )
    prefix = "/api/v1/music/escrow/demo01/"
    with TestClient(connect()) as c:

        def act(action, actor="label"):
            return c.post(prefix + action, json={}, headers=auth[actor])

        assert (
            act("status").json()["receipt_sha256"]
            == result.json()["receipt"]["chain_of_title_receipt_sha256"]
        )
        assert act("hold", "artist").status_code == 409
        assert act("hold").json()["state"] == "held"
        assert act("approve").status_code == 200
        assert act("release").status_code == 409
        assert act("approve", "artist").json()["outstanding_approvals"] == 0
        assert act("approve", "artist").status_code == 409
        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(lambda _: act("release").status_code, range(2))) == [
                200,
                409,
            ]
    with TestClient(connect()) as c:
        status = c.post(prefix + "status", json={}, headers=auth["label"]).json()
        assert (
            status["state"] == "released"
            and status["simulation_only"]
            and not status["paid"]
        )
        assert (
            sum(x["master_cents"] for x in status["simulated_credits"])
            == job["master_cents"]
        )
        assert (
            sum(x["publishing_cents"] for x in status["simulated_credits"])
            == job["publishing_cents"]
        )
        assert (
            len(
                c.post(prefix + "status", json={}, headers=auth["artist"]).json()[
                    "splits"
                ]
            )
            == 1
        )
        ledger.disable("artist")
        assert (
            c.post(prefix + "status", json={}, headers=auth["artist"]).status_code
            == 403
        )


@pytest.mark.parametrize("case", ["dispute", "revoke", "tamper", "rollback"])
def test_simulation_blocks_invalid_transitions(tmp_path, case):
    from divisions.media_studio.consent_vault import BuddyConsentVault
    from divisions.media_studio.music_engine import BuddyMusicEngine

    job, keys, _ = fixture(tmp_path)
    v = BuddyConsentVault(
        tmp_path / "studio.db",
        {a: k.public_key().public_bytes_raw() for a, k in keys.items()},
        json.loads((tmp_path / "reviewed.json").read_text()),
        tmp_path / "consent.json",
    )
    gid = "demo-grant-0"
    for action, actor in [("offer", "artist"), ("accept", "label")]:
        v.record(job, gid, action, keys[actor].sign(challenge(job, gid, action)).hex())
    engine = BuddyMusicEngine(v)
    if case == "rollback":
        with v.transaction() as c:
            c.execute(
                "CREATE TRIGGER reject_sheet BEFORE INSERT ON royalty_sheets BEGIN SELECT RAISE(ABORT,'blocked'); END"
            )
        with pytest.raises(sqlite3.IntegrityError):
            engine.produce_master_release(job, producer="label")
        with v.transaction() as c:
            assert not c.execute("SELECT * FROM jobs").fetchall()
        return
    engine.produce_master_release(job, producer="label")

    def act(action, actor="label"):
        return v.ledger.simulate(v, "demo01", actor, action)

    with pytest.raises(PermissionError):
        act("status", "other")
    act("hold")
    act("approve")
    act("approve", "artist")
    if case == "dispute":
        act("dispute", "artist")
        with pytest.raises(LedgerConflict):
            act("release")
    elif case == "revoke":
        v.record(
            job, gid, "revoke", keys["artist"].sign(challenge(job, gid, "revoke")).hex()
        )
        with pytest.raises(PermissionError):
            act("release")
    else:
        with v.transaction() as c:
            c.execute("UPDATE royalty_sheets SET splits='[]'")
        with pytest.raises(PermissionError):
            act("release")
        return
    assert act("cancel")["state"] == "cancelled"
    assert act("status")["simulated_credits"] == []
