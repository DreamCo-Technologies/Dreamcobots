import json

from fastapi.testclient import TestClient

from divisions.media_studio.api_server import create_media_studio_app
from divisions.media_studio.consent_vault import challenge, digest
from divisions.media_studio.music_demo import fixture


def test_studio_ui_and_health_endpoints(tmp_path):
    tmp_path.chmod(0o700)
    with TestClient(create_media_studio_app(tmp_path)) as c:
        assert "DreamCo Buddy Hollywood &amp; Music Studio" in c.get("/").text
        assert c.get("/health").json()["total_capabilities"] == 400
        for mode in ["music", "hollywood"]:
            uri = "/api/v1/capabilities/" + mode
            data = c.get(uri).json()
            assert data["count"] == 200
            assert (
                c.get(
                    uri, params={"division": data["capabilities"][0]["division"]}
                ).json()["count"]
                == 20
            )
        assert c.get("/api/v1/capabilities/missing").status_code == 404
        assert (
            c.post("/api/v1/accounts/register", json={"account_id": "test"}).status_code
            == 422
        )
        assert (
            c.post(
                "/api/v1/accounts/register",
                json={"account_id": "test", "public_key": "a" * 64},
            ).status_code
            == 202
        )
        assert not (tmp_path / "verified.json").exists()
        assert c.post("/api/v1/music/produce", json={}).status_code in (401, 403)


def test_end_to_end_music_consent(tmp_path):
    tmp_path.chmod(0o700)
    j, k, t = fixture(tmp_path)

    def auth(actor):
        return {"Authorization": "Bearer " + t[actor]}

    def signed(action, actor):
        return {
            "job": j,
            "grant_id": "demo-grant-0",
            "action": action,
            "signature": k[actor].sign(challenge(j, "demo-grant-0", action)).hex(),
        }

    uri = "/api/v1/consent/grants"
    produce = "/api/v1/music/produce"
    label = auth("label")
    artist = auth("artist")
    with TestClient(create_media_studio_app(tmp_path)) as c:
        assert c.post(produce, json=j, headers=label).status_code == 403
        assert (
            c.post(uri, json=signed("offer", "artist"), headers=label).status_code
            == 403
        )
        assert (
            c.post(uri, json=signed("accept", "label"), headers=label).status_code
            == 403
        )
        assert (
            c.post(uri, json=signed("offer", "artist"), headers=artist).status_code
            == 200
        )
        assert (
            c.post(uri, json=signed("accept", "label"), headers=label).status_code
            == 200
        )
        assert (
            c.post("/api/v1/hollywood/execute", json=j, headers=label).status_code
            == 422
        )
        assert c.post(produce, json=j, headers=artist).status_code == 403
    with TestClient(create_media_studio_app(tmp_path)) as c:
        preview = c.post("/api/v1/music/preview", json=j, headers=label).json()
        result = c.post(produce, json=j, headers=label).json()
        assert digest(result["output"].encode()) == result["receipt"]["output_sha256"]
        assert json.loads(result["output"])["data"] == preview["splits"]
        assert c.post(produce, json=j, headers=label).status_code == 409
        assert (
            c.post(
                uri + "/demo-grant-0/revoke",
                json=signed("revoke", "artist"),
                headers=artist,
            ).status_code
            == 200
        )
    with TestClient(create_media_studio_app(tmp_path)) as c:
        assert c.post(produce, json=j, headers=label).status_code == 403
        j["split_sheet"][0]["master_bps"] = 1
        assert c.post(produce, json=j, headers=label).status_code == 422


def test_shared_api_hollywood_job(tmp_path):
    tmp_path.chmod(0o700)
    music, keys, tokens = fixture(tmp_path)
    assets = json.loads((tmp_path / "reviewed.json").read_text())
    sha = next(iter(assets))
    assets[sha]["type"] = "synthetic_original"
    (tmp_path / "reviewed.json").write_text(json.dumps(assets))
    grant = music["vocal_and_instrument_grants"][0]
    job = {
        "job_id": "film01",
        "project_title": "Sandbox",
        "division": "podcasts_and_talk_shows",
        "capability_id": 144,
        "producer_account_id": "label",
        "purpose": "review",
        "territory": "US",
        "platform": "local",
        "genre": "test",
        "language": "en",
        "rating": "G",
        "gross_cents": 0,
        "output_spec": {"format": "VTT", "frame_rate": 24, "embed_c2pa": False},
        "cues": [{"speaker": "A", "text": "Hello", "start": 0, "end": 24}],
        "consent_grants": [
            {
                "grant_id": "filmgrant",
                "talent_account_id": "artist",
                "asset_type": "synthetic_original",
                "asset_sha256": sha,
                "starts_at": grant["starts_at"],
                "expires_at_iso": grant["expires_at_iso"],
                "royalty_bps": 0,
            }
        ],
    }
    with TestClient(create_media_studio_app(tmp_path)) as c:
        for action, actor in [("offer", "artist"), ("accept", "label")]:
            headers = {"Authorization": "Bearer " + tokens[actor]}
            body = {
                "job": job,
                "grant_id": "filmgrant",
                "action": action,
                "signature": keys[actor]
                .sign(challenge(job, "filmgrant", action))
                .hex(),
            }
            assert (
                c.post("/api/v1/consent/grants", json=body, headers=headers).status_code
                == 200
            )
        assert (
            c.post("/api/v1/music/produce", json=job, headers=headers).status_code
            == 422
        )
        r = c.post("/api/v1/hollywood/execute", json=job, headers=headers)
        assert r.json()["output"].startswith("WEBVTT")
