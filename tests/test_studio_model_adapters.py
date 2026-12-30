import io
import json

import onnx
import pytest
from fastapi.testclient import TestClient
from onnx import TensorProto, helper
from PIL import Image

from divisions.media_studio.consent_vault import challenge, digest, encode
from divisions.media_studio.music_demo import fixture
from divisions.media_studio.portal import create_app


def local_model(root, kind):
    shape = {
        "audio": [1, 2, 4800],
        "voice": [1, 2, 4800],
        "image": [1, 3, 3, 4],
        "video": [1, 2, 3, 3, 4],
    }[kind]
    model = helper.make_model(
        helper.make_graph(
            [helper.make_node("ReduceMean", ["x"], ["score"], keepdims=0)],
            "fixture",
            [helper.make_tensor_value_info("x", TensorProto.FLOAT, shape)],
            [helper.make_tensor_value_info("score", TensorProto.FLOAT, [])],
        ),
        opset_imports=[helper.make_opsetid("", 17)],
        ir_version=9,
    )
    onnx.checker.check_model(model)
    weights = model.SerializeToString()
    sha = digest(weights)
    folder = root / "models"
    folder.mkdir()
    (folder / (sha + ".onnx")).write_bytes(weights)
    (folder / "approved.json").write_bytes(
        encode(
            {
                sha: {
                    "modality": kind,
                    "sample_rate_hz": 48000,
                    "approved": True,
                    "license_reference": "own arithmetic test graph",
                }
            }
        )
    )
    return sha


@pytest.mark.parametrize("kind", ["voice", "audio", "image", "video"])
def test_local_model_consent_and_cache(tmp_path, kind):
    tmp_path.chmod(0o700)
    j, keys, tokens = fixture(
        tmp_path,
        types=["synthetic_instrument" if kind == "audio" else "synthetic_voice"],
    )
    g = j["vocal_and_instrument_grants"][0]
    source = g["asset_sha256"]
    if kind in ("image", "video"):
        img = Image.new("RGB", (4, 3), "white")
        buf = io.BytesIO()
        if kind == "video":
            img.save(
                buf,
                format="GIF",
                save_all=True,
                append_images=[Image.new("RGB", (4, 3), "black")],
            )
        else:
            img.save(buf, format="PNG")
        rec = json.loads((tmp_path / "reviewed.json").read_text())[source]
        source = digest(buf.getvalue())
        (tmp_path / "test-image").write_bytes(buf.getvalue())
        rec.update(type="synthetic_original", file=str(tmp_path / "test-image"))
        rec["rights"]["provenance_hash"] = source
        (tmp_path / "reviewed.json").write_bytes(encode({source: rec}))
        j = {
            "job_id": "test01",
            "project_title": "Model fixture",
            "division": "cinema_video_and_film",
            "capability_id": 41,
            "producer_account_id": "label",
            "purpose": "review",
            "territory": "US",
            "platform": "local",
            "genre": "test",
            "language": "en",
            "rating": "G",
            "gross_cents": 0,
            "output_spec": {"format": "JSON", "frame_rate": 24, "embed_c2pa": False},
            "cues": [],
            "consent_grants": [
                {
                    "grant_id": g["grant_id"],
                    "talent_account_id": "artist",
                    "asset_type": "synthetic_original",
                    "asset_sha256": source,
                    "starts_at": g["starts_at"],
                    "expires_at_iso": g["expires_at_iso"],
                    "royalty_bps": 0,
                }
            ],
        }
    sha = local_model(tmp_path, kind)
    j["model_analysis"] = {
        "modality": kind,
        "source_sha256": source,
        "model_sha256": sha,
    }
    headers = {a: {"Authorization": "Bearer " + t} for a, t in tokens.items()}
    with TestClient(create_app(tmp_path)) as c:

        def analyze(op="analyze", actor="label"):
            return c.post("/api/v1/models/" + op, json=j, headers=headers[actor])

        def record(action, actor):
            gid = g["grant_id"]
            body = {
                "job": j,
                "grant_id": gid,
                "signature": keys[actor].sign(challenge(j, gid, action)).hex(),
            }
            assert (
                c.post(
                    "/studio/" + action, json=body, headers=headers[actor]
                ).status_code
                == 200
            )

        assert analyze("dry-run").status_code == 403
        record("offer", "artist")
        record("accept", "label")
        assert analyze(actor="artist").status_code == 403
        assert analyze("dry-run").json()["analysis"]["inference"] is False
        path = tmp_path / "models" / (sha + ".onnx")
        weights = path.read_bytes()
        path.write_bytes(b"changed")
        assert analyze().status_code == 403
        path.write_bytes(weights)
        response = analyze().json()
        assert response["analysis"]["inference"]
        assert response["analysis"]["scores"] == pytest.approx(
            [{"voice": 0, "audio": 0, "image": 1, "video": 0.5}[kind]]
        )
        assert response["receipt"]["output_sha256"] == digest(
            encode(response["analysis"])
        )
        assert analyze().json()["cached"]
        review = tmp_path / "models" / "approved.json"
        original = review.read_bytes()
        review.write_text("{}")
        assert analyze().status_code == 403
        review.write_bytes(original)
        j["model_analysis"]["model_sha256"] = "0" * 64
        assert analyze().status_code == 403
        j["model_analysis"]["model_sha256"] = sha
        record("revoke", "artist")
        assert analyze().status_code == 403
