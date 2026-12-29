"""Disposable single-user sandbox. All identities are temporary test fixtures."""

import json
import secrets
import wave
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from .consent_vault import challenge, digest, encode
from .music_capability_registry import OUTPUTS, build_music_capability_catalog


def fixture(root, cap=1, types=None):
    keys = {k: Ed25519PrivateKey.generate() for k in ("artist", "label")}
    tokens = {k: secrets.token_hex(32) for k in keys}
    accounts = {
        k: {
            "public_key": v.public_key().public_bytes_raw().hex(),
            "token_sha256": digest(tokens[k].encode()),
        }
        for k, v in keys.items()
    }
    (root / "verified.json").write_bytes(encode(accounts))
    now = datetime.now(UTC)
    item = build_music_capability_catalog()[cap]
    gs = []
    job = {
        "release_id": "demo01",
        "track_title": "Silent fixture",
        "primary_artist": "Test Artist",
        "producer_account_id": "label",
        "division": item.division,
        "capability_id": cap,
        "purpose": {101: "sync", 142: "distribution"}.get(cap, "review"),
        "language": "en",
        "territory": "US",
        "isrc": "US-ABC-26-00001",
        "iswc": "T-000.000.001-0",
        "master_cents": 10001,
        "publishing_cents": 997,
        "vocal_and_instrument_grants": gs,
        "split_sheet": [
            {
                "buddy_account_id": "artist",
                "party_name": "Test Artist",
                "role": "songwriter",
                "master_bps": 6000,
                "publishing_bps": 10000,
            },
            {
                "buddy_account_id": "label",
                "party_name": "Test Label",
                "role": "label",
                "master_bps": 4000,
                "publishing_bps": 0,
            },
        ],
        "master_spec": {
            "format": OUTPUTS.get(cap, "JSON"),
            "sample_rate_hz": 48000,
            "bit_depth": 24,
            "target_lufs": -14,
            "royalty_free_sample_certified": True,
        },
    }
    assets = {}
    if types is None:
        types = ["synthetic_voice"]
        if cap in (81, 142):
            types = ["stereo_master"]
        elif cap in (41, 42, 83):
            types = ["synthetic_voice", "synthetic_instrument"]
        elif cap == 43:
            types = ["synthetic_instrument"]
    for idx, kind in enumerate(types):
        path = root / f"silent-{idx}.wav"
        with wave.open(str(path), "wb") as w:
            w.setparams((2 if idx == 0 else 1, 3, 48000, 0, "NONE", "NONE"))
            w.writeframes(bytes(w.getnchannels() * 3 * (48000 if cap == 84 else 4800)))
        sha = digest(path.read_bytes())
        rights = {
            "asset_id": f"fixture{idx}",
            "source_type": "generated",
            "source": "silent test",
            "collection_date": now.date().isoformat(),
            "owner": "artist",
            "license": "sandbox",
            "ownership_class": "licensed_for_use",
            "commercial_redistribution_allowed": True,
            "attribution_required": False,
            "share_alike_required": False,
            "transformation_history": [],
            "provenance_hash": sha,
            "review_status": "approved",
        }
        clearance = {
            k: job[k]
            for k in (
                "release_id",
                "producer_account_id",
                "territory",
                "purpose",
                "language",
                "capability_id",
            )
        }
        clearance.update(
            approved=True,
            no_uncleared_samples=True,
            original_synthetic=kind.startswith("synthetic_"),
            review_reference="TEST FIXTURE ONLY",
            asset_sha256=sha,
            rights_sha256=digest(encode(rights)),
        )
        assets[sha] = {
            "type": kind,
            "talent": "artist",
            "file": str(path),
            "rights": rights,
            "clearance": clearance,
        }
        gs.append(
            {
                "grant_id": f"demo-grant-{idx}",
                "talent_account_id": "artist",
                "producer_account_id": "label",
                "asset_type": kind,
                "asset_sha256": sha,
                "starts_at": (now - timedelta(minutes=1)).isoformat(),
                "expires_at_iso": (now + timedelta(hours=1)).isoformat(),
            }
        )
    for g in gs:
        approval = assets[g["asset_sha256"]]["clearance"]
        approval["sources"] = sorted(assets)
        g["clearance_sha256"] = digest(encode(approval))
    (root / "reviewed.json").write_bytes(encode(assets))
    return job, keys, tokens


def main():
    import uvicorn

    from .portal import create_app

    with TemporaryDirectory() as directory:
        root = Path(directory)
        job, keys, tokens = fixture(root)
        path = root / "manifest.json"
        path.write_text(json.dumps(job, indent=2))
        print(
            "SANDBOX ONLY • local temporary identities and silent input • expires in one hour"
        )
        print("Open", path, "in the Music tab. Pick #1. Grant ID is demo-grant-0.")
        for action, actor in [
            ("offer", "artist"),
            ("accept", "label"),
            ("execute", "label"),
            ("revoke", "artist"),
        ]:
            print(action, actor, "token", tokens[actor])
            if action != "execute":
                print(
                    "signature",
                    keys[actor].sign(challenge(job, "demo-grant-0", action)).hex(),
                )
        uvicorn.run(create_app(root), host="127.0.0.1", port=8080)


if __name__ == "__main__":
    main()
