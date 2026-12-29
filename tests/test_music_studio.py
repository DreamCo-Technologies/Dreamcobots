import io
import json
import zipfile
from pathlib import Path

import pytest
from jsonschema import ValidationError

from divisions.media_studio import ExportUnavailable
from divisions.media_studio.consent_vault import (
    BuddyConsentVault,
    challenge,
    digest,
    encode,
)
from divisions.media_studio.music_capability_registry import (
    OUTPUTS,
    build_music_capability_catalog,
)
from divisions.media_studio.music_demo import fixture
from divisions.media_studio.music_engine import (
    BuddyMusicEngine,
    allocation,
    reviewed_ern,
    split_sheet,
    validate_music,
)


def setup_music(tmp_path, cap=1, types=None):
    j, k, _ = fixture(tmp_path, cap, types)
    v = BuddyConsentVault(
        tmp_path / "ledger.db",
        {a: b.public_key().public_bytes_raw() for a, b in k.items()},
        json.loads((tmp_path / "reviewed.json").read_text()),
        tmp_path / "consent.json",
    )
    return j, k, v


def approve(j, k, v):
    for g in j["vocal_and_instrument_grants"]:
        gid = g["grant_id"]
        for a, p in [("offer", "artist"), ("accept", "label")]:
            v.record(j, gid, a, k[p].sign(challenge(j, gid, a)).hex())


def test_catalog():
    c = build_music_capability_catalog()
    assert list(c) == list(range(1, 201))
    assert len({i.division for i in c.values()}) == 10
    assert c[61].division == "approved_vocal_synthesis_and_choirs"
    root = Path(__file__).resolve().parents[1]
    assert (root / "website/music-studio.html").read_text().count("<article ") == 200
    assert (root / "website/sitemap.xml").read_text().count("music-studio.html") == 1
    assert (root / "website/nav.js").read_text().count("music-studio.html") == 1


def test_conserves_money_and_ties(tmp_path):
    j, _, _ = setup_music(tmp_path)
    rows = j["split_sheet"]
    for r in rows:
        r["master_bps"] = 5000
    for n in [0, 1, 23, 999999, 9007199254740991]:
        amounts = allocation(rows, "master", n)
        assert sum(amounts.values()) == n
        assert amounts == allocation(rows[::-1], "master", n)
        assert amounts["artist"] == (n + 1) // 2
    assert split_sheet(j)[0]["publishing_cents"] == 997


@pytest.mark.parametrize(
    "field,value",
    [
        ("master_bps", 6001),
        ("publishing_bps", 9999),
        ("master_bps", 6000.0),
        ("buddy_account_id", "label"),
    ],
)
def test_reject_bad_splits(tmp_path, field, value):
    job, _, _ = setup_music(tmp_path)
    job["split_sheet"][0][field] = value
    with pytest.raises(ValueError):
        validate_music(job)


@pytest.mark.parametrize(
    "field,value",
    [
        ("release_id", "../oops"),
        ("vocal_and_instrument_grants", []),
        ("isrc", "abc"),
        ("iswc", "invented"),
        ("division", "other"),
        ("capability_id", 201),
    ],
)
def test_schema(tmp_path, field, value):
    job, _, _ = setup_music(tmp_path)
    job[field] = value
    with pytest.raises(ValidationError):
        validate_music(job)


@pytest.mark.parametrize("cap", sorted(OUTPUTS))
def test_exports(tmp_path, cap):
    job, keys, v = setup_music(tmp_path, cap)
    if cap == 142:
        # Minimal local test schema exercises the adapter only, never DDEX certification.
        folder = tmp_path / "ern"
        folder.mkdir()
        ns = "http://ddex.net/xml/ern/43"
        xsd = f'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" targetNamespace="{ns}"><xs:element name="NewReleaseMessage" type="xs:anyType"/></xs:schema>'
        (folder / "release-notification.xsd").write_text(xsd)
        data = f'<e:NewReleaseMessage xmlns:e="{ns}"><MessageControlType>TestMessage</MessageControlType><ISRC>USABC2600001</ISRC><TitleText>Silent fixture</TitleText><DisplayArtistName>Test Artist</DisplayArtistName><FileName>asset-01.wav</FileName></e:NewReleaseMessage>'.encode()
        job["ern_sha256"] = digest(data)
        (folder / (digest(data) + ".xml")).write_bytes(data)
        with pytest.raises(PermissionError):
            reviewed_ern({**job, "isrc": "US-ABC-26-00002"}, tmp_path, ["asset-01.wav"])
    approve(job, keys, v)
    receipt, out = BuddyMusicEngine(v).produce_master_release(job, producer="label")
    assert receipt["output_sha256"] == digest(out)
    assert not receipt["paid"] and not receipt["distributed"]
    if receipt["format"] == "zip":
        with zipfile.ZipFile(io.BytesIO(out)) as z:
            assert z.testzip() is None
            assert (
                digest(z.read("asset-01.wav"))
                == job["vocal_and_instrument_grants"][0]["asset_sha256"]
            )
            assert ("release.xml" in z.namelist()) == (cap == 142)
            assert (
                sum(r["master_cents"] for r in json.loads(z.read("splits.json")))
                == 10001
            )
    else:
        assert json.loads(out)["data"]


@pytest.mark.parametrize(
    "case",
    [
        "scope",
        "split",
        "approval",
        "file",
        "rights",
        "stale",
        "voice",
        "signature",
        "missing",
        "synthetic",
    ],
)
def test_consent(tmp_path, case):
    job, k, v = setup_music(tmp_path, 1, ["singing_voice"] if case == "voice" else None)
    rec = next(iter(v.assets.values()))
    if case == "synthetic":
        rec["clearance"]["original_synthetic"] = False
        job["vocal_and_instrument_grants"][0]["clearance_sha256"] = digest(
            encode(rec["clearance"])
        )
    if case != "missing":
        approve(job, k, v)
    if case == "scope":
        job["language"] = "fr"
    if case == "split":
        job["split_sheet"][0]["party_name"] = "Substitute"
    if case == "approval":
        rec.pop("clearance")
    if case == "file":
        Path(rec["file"]).write_bytes(b"changed")
    if case == "rights":
        rec["rights"]["license"] = "changed"
    if case == "stale":
        v.accounts.pop("artist")
    if case == "signature":
        with v.transaction() as con:
            con.execute("UPDATE events SET signature='00'")
    with pytest.raises(PermissionError):
        BuddyMusicEngine(v).produce_master_release(job, producer="label")
    with v.transaction() as con:
        assert not con.execute("SELECT * FROM jobs").fetchall()


def test_no_fake_atmos(tmp_path):
    job, k, v = setup_music(tmp_path, 95)
    job["master_spec"]["format"] = "DOLBY_ATMOS_ADM_BWF"
    approve(job, k, v)
    with pytest.raises(ExportUnavailable) as error:
        BuddyMusicEngine(v).produce_master_release(job, producer="label")
    assert error.value.studio == "music"
    assert error.value.capability_id == 95
    with v.transaction() as con:
        assert not con.execute("SELECT * FROM jobs").fetchall()


def test_supporting_voice_required_but_excluded_from_master_zip(tmp_path):
    j, k, v = setup_music(tmp_path, 81, ["stereo_master", "singing_voice"])
    approve(j, k, v)
    engine = BuddyMusicEngine(v)
    with pytest.raises(PermissionError):
        engine.produce_master_release(j, producer="label")
    v.registry.register(
        tmp_path / "silent-1.wav",
        "Test Artist",
        "voice",
        "artist",
        "Test only for signed private master review",
        ["review"],
    )
    receipt, out = engine.produce_master_release(j, producer="label")
    assert len(receipt["verified_consent_proofs"]) == 2
    with zipfile.ZipFile(io.BytesIO(out)) as z:
        assert z.namelist() == ["asset-01.wav", "report.json", "splits.json"]


def test_pcm_mismatch_fails_without_receipt(tmp_path):
    j, k, v = setup_music(tmp_path, 81)
    j["master_spec"]["bit_depth"] = 16
    approve(j, k, v)
    with pytest.raises(ValueError, match="PCM mismatch"):
        BuddyMusicEngine(v).produce_master_release(j, producer="label")
    with v.transaction() as con:
        assert not con.execute("SELECT * FROM jobs").fetchall()


def test_cannot_omit_declared_source_from_signed_review(tmp_path):
    j, k, v = setup_music(tmp_path, 81, ["stereo_master", "sample"])
    j["vocal_and_instrument_grants"].pop()
    approve(j, k, v)
    with pytest.raises(PermissionError, match="clearance"):
        BuddyMusicEngine(v).produce_master_release(j, producer="label")


def test_music_quality_measurements():
    import wave

    import numpy as np

    from divisions.media_studio.music_quality import measure

    stream = io.BytesIO()
    # Fixed-seed broadband test noise with opposite channel polarity.
    left = np.random.default_rng(34).integers(-5000, 5000, size=48000, dtype=np.int16)
    with wave.open(stream, "wb") as w:
        w.setparams((2, 2, 48000, 0, "NONE", "NONE"))
        w.writeframes(np.column_stack((left, -left)).astype("<i2").tobytes())
    data = stream.getvalue()
    loud = measure(data, 84, -16)
    assert -20 < loud["integrated_lufs"] < -10
    assert loud["difference_lu"] == pytest.approx(loud["integrated_lufs"] + 16)
    assert -18 < measure(data, 85, -16)["estimated_peak_dbtp"] < -2
    assert measure(data, 86, -16)["correlation"] == pytest.approx(-1)
    assert measure(data, 87, -16)["total_cancellation"]
