import json
import sqlite3
from datetime import UTC, datetime, timedelta

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient
from jsonschema import ValidationError

from buddy.media.consent import ConsentRegistry
from divisions.media_studio import ExportUnavailable
from divisions.media_studio.capability_registry import build_capability_catalog
from divisions.media_studio.consent_vault import (
    BuddyConsentVault,
    challenge,
    digest,
    validate,
)
from divisions.media_studio.formats import format_checker, parse_datetime
from divisions.media_studio.hollywood_engine import FORMATS, BuddyHollywoodEngine
from divisions.media_studio.portal import create_app


@pytest.mark.parametrize(
    "value",
    [
        "2026-01-01T00:00:00Z",
        "2026-01-01t00:00:00z",
        "2026-01-01T00:00:00.5+05:30",
        "2026-01-01T00:00:00-23:59",
    ],
)
def test_consent_dates_that_validate_can_also_be_read(value):
    assert format_checker().conforms(value, "date-time")
    assert parse_datetime(value).utcoffset() is not None


@pytest.mark.parametrize(
    "value",
    [
        "2026-01-01T00:00:00",
        "2026-01-01",
        "2026-01-01T00:00:00+05:99",
        "2026-01-01T00:00:00+24:00",
        "2026-02-30T00:00:00Z",
        "\u0662\u0660\u0662\u0666-01-01T00:00:00Z",
    ],
)
def test_ambiguous_or_impossible_consent_dates_are_rejected(value):
    assert not format_checker().conforms(value, "date-time")
    with pytest.raises(ValueError):
        parse_datetime(value)


def test_catalog():
    cat = build_capability_catalog()
    assert list(cat) == list(range(1, 201))
    assert cat[1].name == "Cryptographic Actor Consent Ledger"
    assert (
        cat[200].name
        == "Bedroom-Creator-to-Theatrical-Studio Seamless Scale Portability"
    )
    assert [
        sum(x.division == d for x in cat.values())
        for d in dict.fromkeys(x.division for x in cat.values())
    ] == [20] * 5 + [25, 20, 20, 20, 15]


@pytest.fixture
def sample(tmp_path):
    tmp_path.chmod(0o700)
    keys = {a: Ed25519PrivateKey.generate() for a in ("talent", "studio")}
    accounts = {a: k.public_key().public_bytes_raw() for a, k in keys.items()}
    (tmp_path / "verified.json").write_text(
        json.dumps(
            {
                a: {"public_key": k.hex(), "token_sha256": digest(a.encode())}
                for a, k in accounts.items()
            }
        )
    )
    asset = tmp_path / "reference"
    asset.write_bytes(b"test only")
    sha = digest(asset.read_bytes())
    reg = tmp_path / "consent.json"
    ConsentRegistry(reg).register(
        asset,
        "Test",
        "voice",
        "talent",
        "Fixture for private caption tests only",
        ["captions"],
    )
    rights = {
        "asset_id": "test",
        "source_type": "commission",
        "source": "fixture",
        "collection_date": "2026-01-01",
        "owner": "talent",
        "license": "fixture",
        "ownership_class": "licensed_for_use",
        "commercial_redistribution_allowed": True,
        "attribution_required": False,
        "share_alike_required": False,
        "transformation_history": [],
        "provenance_hash": sha,
        "review_status": "approved",
    }
    assets = {
        sha: {"rights": rights, "file": str(asset), "talent": "talent", "type": "voice"}
    }
    (tmp_path / "reviewed.json").write_text(json.dumps(assets))
    v = BuddyConsentVault(tmp_path / "studio.db", accounts, assets, reg)
    now = datetime.now(UTC)
    job = {
        "job_id": "job001",
        "project_title": "Example",
        "division": "podcasts_and_talk_shows",
        "capability_id": 144,
        "producer_account_id": "studio",
        "purpose": "captions",
        "territory": "US",
        "platform": "review",
        "rating": "PG",
        "language": "en",
        "genre": "drama",
        "gross_cents": 10001,
        "consent_grants": [
            {
                "grant_id": "grant1",
                "talent_account_id": "talent",
                "asset_type": "voice",
                "asset_sha256": sha,
                "royalty_bps": 750,
                "starts_at": (now - timedelta(days=1)).isoformat(),
                "expires_at_iso": (now + timedelta(days=1)).isoformat(),
            }
        ],
        "output_spec": {"format": "VTT", "frame_rate": 23.976, "embed_c2pa": False},
        "cues": [{"start": 0, "end": 24, "speaker": "A", "text": "Welcome & hello"}],
    }
    return job, keys, v


def sign(job, keys, action):
    return (
        keys["studio" if action == "accept" else "talent"]
        .sign(challenge(job, "grant1", action))
        .hex()
    )


def approve(j, k, v):
    for a in ("offer", "accept"):
        v.record(j, "grant1", a, sign(j, k, a))


def run(j, v):
    return BuddyHollywoodEngine(v).execute_studio_job(j, producer="studio")


@pytest.mark.parametrize(
    "cap,fmt", [(i, f) for i, formats in FORMATS.items() for f in formats]
)
def test_exports(sample, cap, fmt):
    j, k, v = sample
    j.update(capability_id=cap, division=build_capability_catalog()[cap].division)
    j["output_spec"]["format"] = fmt
    if cap == 165:
        j["cues"][0]["text"] = "100"
    approve(j, k, v)
    r, data = run(j, v)
    assert r["output_sha256"] == digest(data) and not r["c2pa_provenance_embedded"]
    engine = BuddyHollywoodEngine(v)
    assert engine.verify("job001", r["chain_of_title_receipt_sha256"])
    if fmt == "VTT":
        assert data.startswith(b"WEBVTT\n\n1\n00:00:00.000 --> 00:00:01.001")
    if fmt == "SRT":
        assert b"00:00:01,001" in data
    if fmt == "SVG":
        assert b"Welcome &amp; hello" in data
    if cap == 7:
        assert json.loads(data)["estimates"][0]["cents"] == 750
    if cap == 41:
        assert json.loads(data)["fps"] == "24000/1001"
    with pytest.raises(sqlite3.IntegrityError):
        run(j, v)
    with v.transaction() as con:
        con.execute("UPDATE jobs SET artifact=?", (b"changed",))
    assert not engine.verify("job001", r["chain_of_title_receipt_sha256"])


@pytest.mark.parametrize(
    "field", ["language", "platform", "territory", "genre", "project_title", "purpose"]
)
def test_scope(sample, field):
    j, k, v = sample
    approve(j, k, v)
    j[field] = "changed"
    with pytest.raises(PermissionError):
        run(j, v)


@pytest.mark.parametrize(
    "bad",
    [
        {"division": "music_and_audio_post"},
        {"job_id": "../escape"},
        {"consent_grants": []},
        {"extra": 1},
        {"capability_id": 0},
    ],
)
def test_schema(sample, bad):
    with pytest.raises(ValidationError):
        validate({**sample[0], **bad})


@pytest.mark.parametrize(
    "case",
    [
        "missing",
        "inactive",
        "file",
        "rights",
        "registry",
        "expiry",
        "revoked",
        "signature",
        "substitute",
        "future",
        "noaccept",
        "samekey",
    ],
)
def test_deny(sample, case, tmp_path):
    j, k, v = sample
    g = j["consent_grants"][0]
    if case == "expiry":
        g["expires_at_iso"] = datetime.now(UTC).isoformat()
    if case == "future":
        g["starts_at"] = g["expires_at_iso"]
    if case == "signature":
        with pytest.raises(PermissionError):
            v.record(j, "grant1", "offer", sign(j, k, "accept"))
        return
    if case == "noaccept":
        v.record(j, "grant1", "offer", sign(j, k, "offer"))
    elif case != "missing":
        approve(j, k, v)
    if case == "inactive":
        del v.accounts["talent"]
    if case == "samekey":
        v.accounts["studio"] = v.accounts["talent"]
    if case == "file":
        (tmp_path / "reference").write_bytes(b"other")
    if case == "rights":
        v.assets[g["asset_sha256"]]["rights"]["review_status"] = "rejected"
    if case == "registry":
        (tmp_path / "consent.json").write_text("[]")
    if case == "substitute":
        g["asset_sha256"] = "a" * 64
    if case == "revoked":
        v.record(j, "grant1", "revoke", sign(j, k, "revoke"))
        with pytest.raises(PermissionError):
            approve(j, k, v)
    with pytest.raises(PermissionError):
        run(j, v)
    with v.transaction() as con:
        assert not con.execute("SELECT * FROM jobs").fetchall()


def test_no_fake_export(sample):
    j, k, v = sample
    j.update(capability_id=42, division="cinema_video_and_film")
    j["output_spec"].update(format="PRORES_4444_4K", embed_c2pa=True)
    approve(j, k, v)
    with pytest.raises(ExportUnavailable) as error:
        run(j, v)
    assert error.value.studio == "hollywood"
    assert error.value.capability_id == 42
    with v.transaction() as con:
        assert not con.execute("SELECT * FROM jobs").fetchall()


def test_portal(sample, tmp_path):
    j, k, _v = sample

    def headers(actor):
        return {"Authorization": "Bearer " + actor}

    with TestClient(create_app(tmp_path)) as client:
        assert client.get("/").status_code == 200
        assert client.post("/upload", content=b"x").status_code in (401, 403)
        assert client.post(
            "/upload", content=b"x", headers=headers("talent")
        ).json() == {"pending_review": digest(b"x")}
        for a, actor in [
            ("offer", "talent"),
            ("accept", "studio"),
            ("execute", "studio"),
            ("revoke", "talent"),
        ]:
            body = {"job": j, "grant_id": "grant1", "signature": sign(j, k, a)}
            r = client.post("/studio/" + a, json=body, headers=headers(actor))
            assert r.status_code == 200, r.text
            if a == "execute":
                assert "WEBVTT" in r.json()["output"]
        assert (
            client.post(
                "/studio/execute", json={"job": j}, headers=headers("studio")
            ).status_code
            == 403
        )


def test_missing_timezone(sample):
    j, _, _ = sample
    j["consent_grants"][0]["expires_at_iso"] = "2030-01-01T00:00:00"
    with pytest.raises(ValidationError):
        validate(j)


@pytest.mark.parametrize(
    ("value", "valid"),
    [
        ("2030-01-01T00:00:00Z", True),
        ("2030-01-01T00:00:00.5+02:00", True),
        ("2030-01-01T00:00:00", False),
        ("2030-13-01T00:00:00Z", False),
        ("2030-01-01", False),
        ("tomorrow", False),
    ],
)
def test_date_time_format_needs_no_optional_package(value, valid):
    assert format_checker().conforms(value, "date-time") is valid


def test_second_grant_required(sample):
    j, k, v = sample
    j["consent_grants"].append({**j["consent_grants"][0], "grant_id": "grant2"})
    approve(j, k, v)
    with pytest.raises(PermissionError):
        run(j, v)


def test_wrong_actor_cannot_revoke(sample):
    j, k, v = sample
    approve(j, k, v)
    with pytest.raises(PermissionError):
        v.record(
            j,
            "grant1",
            "revoke",
            k["studio"].sign(challenge(j, "grant1", "revoke")).hex(),
        )
    assert run(j, v)[1].startswith(b"WEBVTT")


def test_changed_dialogue(sample):
    j, k, v = sample
    approve(j, k, v)
    j["cues"][0]["text"] = "different"
    with pytest.raises(PermissionError):
        run(j, v)


def test_showcase():
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    subprocess.run(
        [sys.executable, str(root / "scripts/build_seo_site.py"), "--check"], check=True
    )
    html = (root / "website/hollywood-studio.html").read_text()
    assert html.count("<article ") == 200
    assert html.count("<section>") == 10
