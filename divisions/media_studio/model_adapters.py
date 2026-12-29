"""Model-bound private analysis. No model download, training, or hosted fallback."""

import io
import json
import wave
from datetime import UTC, datetime
from pathlib import Path

from .consent_vault import digest, encode, grants_for, require, validate

KINDS = {
    "audio": {
        "instrument_timbre",
        "synthetic_instrument",
        "stem",
        "stereo_master",
        "sample",
    },
    "voice": {"voice", "singing_voice", "rap_voice", "adlib_pack", "synthetic_voice"},
    "image": {"likeness_image", "synthetic_original"},
    "video": {"full_performance_avatar", "synthetic_original"},
}


def tensor(data, kind):
    import numpy as np

    if kind in ("audio", "voice"):
        try:
            with wave.open(io.BytesIO(data), "rb") as w:
                width, channels, frames = (
                    w.getsampwidth(),
                    w.getnchannels(),
                    w.getnframes(),
                )
                if (
                    width not in (2, 3, 4)
                    or channels not in (1, 2)
                    or not 0 < frames <= 2000000
                ):
                    raise ValueError("unsupported PCM input")
                raw = w.readframes(frames)
                if len(raw) != width * channels * frames:
                    raise ValueError("short PCM stream")
                if width == 3:
                    u = (
                        np.frombuffer(raw, dtype=np.uint8)
                        .reshape(-1, 3)
                        .astype(np.int32)
                    )
                    values = u[:, 0] | (u[:, 1] << 8) | (u[:, 2] << 16)
                    values = (values ^ 8388608) - 8388608
                else:
                    values = np.frombuffer(raw, dtype="<i" + str(width))
                signal = values.astype(np.float32) / float(1 << (8 * width - 1))
                return signal.reshape(frames, channels).T[None].copy(), w.getframerate()
        except (wave.Error, EOFError) as exc:
            raise ValueError("expected PCM WAV") from exc
    from PIL import Image

    with Image.open(io.BytesIO(data), formats=["PNG", "GIF", "WEBP"]) as img:
        if img.width * img.height > 4000000:
            raise ValueError("image too large")
        frames = []
        for idx in range(65):
            try:
                img.seek(idx)
            except EOFError:
                break
            if idx >= 64 or (idx + 1) * img.width * img.height > 4000000:
                raise ValueError("too many frames")
            frames.append(
                np.asarray(img.convert("RGB"), dtype=np.float32).transpose(2, 0, 1)
                / 255
            )
        if (kind == "image") != (len(frames) == 1):
            raise ValueError("frame count mismatch")
        return (frames[0][None] if kind == "image" else np.stack(frames)[None]), None


def run_model(root, spec, data, dry_run):
    kind = spec["modality"]
    if dry_run:
        return {
            "mode": "dry_run",
            "inference": False,
            "bytes": len(data),
            "modality": kind,
        }
    weights, review = approved_model(root, spec)
    return infer(data, kind, weights, review)


def approved_model(root, spec):
    kind = spec["modality"]
    model_hash = spec["model_sha256"]
    folder = Path(root) / "models"
    review = json.loads((folder / "approved.json").read_text()).get(model_hash, {})
    require(
        review.get("modality") == kind
        and review.get("approved") is True
        and review.get("license_reference"),
        "unreviewed model",
    )
    path = folder / (model_hash + ".onnx")
    require(path.stat().st_size <= 268435456, "model exceeds CPU limit")
    weights = path.read_bytes()
    require(digest(weights) == model_hash, "weights changed")
    return weights, review


def infer(data, kind, weights, review):
    import numpy as np
    import onnxruntime as ort

    x, rate = tensor(data, kind)
    if rate is not None:
        require(review.get("sample_rate_hz") == rate, "model rate mismatch")
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(
        weights, sess_options=options, providers=["CPUExecutionProvider"]
    )
    inputs = session.get_inputs()
    outputs = session.get_outputs()
    if len(inputs) != 1 or inputs[0].type != "tensor(float)" or len(outputs) != 1:
        raise ValueError("expected one float input and one output")
    if len(inputs[0].shape) != x.ndim or any(
        isinstance(n, int) and n != m
        for n, m in zip(inputs[0].shape, x.shape, strict=True)
    ):
        raise ValueError("model shape mismatch")
    y = session.run(None, {inputs[0].name: x})[0]
    if (
        not isinstance(y, np.ndarray)
        or not 1 <= y.size <= 128
        or y.dtype.kind != "f"
        or not np.isfinite(y).all()
    ):
        raise ValueError("expected bounded finite analysis scores")
    return {
        "mode": "onnx_cpu",
        "modality": kind,
        "inference": True,
        "runtime": ort.__version__,
        "input_shape": list(x.shape),
        "scores": y.reshape(-1).tolist(),
    }


def analyze(vault, job, actor, *, dry_run=True):
    job = json.loads(encode(job))
    validate(job)
    require(actor == job["producer_account_id"], "wrong producer")
    spec = job.get("model_analysis")
    require(spec, "signed analysis scope required")
    sha = spec["source_sha256"]
    grant = next((g for g in grants_for(job) if g["asset_sha256"] == sha), None)
    require(
        grant and grant["asset_type"] in KINDS[spec["modality"]],
        "modality not approved",
    )
    with vault.transaction() as con:
        proofs = vault.proofs(con, job)
        source = Path(vault.assets[sha]["file"])
        require(source.stat().st_size <= 16777216, "analysis input too large")
        data = source.read_bytes()
        require(digest(data) == sha, "source changed")
        key = ("dry:" if dry_run else "analysis:") + digest(encode(job))
        previous = con.execute(
            "SELECT receipt,artifact FROM jobs WHERE job_id=?", (key,)
        ).fetchone()
        if previous:
            if not dry_run:
                approved_model(Path(vault.db).parent, spec)
            receipt = json.loads(previous[0])
            expected = receipt.pop("chain_of_title_receipt_sha256")
            require(
                digest(encode(receipt)) == expected
                and digest(previous[1]) == receipt["output_sha256"]
                and receipt["proofs"] == proofs,
                "analysis mismatch",
            )
            return {
                "receipt": json.loads(previous[0]),
                "analysis": json.loads(previous[1]),
                "cached": True,
            }
        result = run_model(Path(vault.db).parent, spec, data, dry_run)
        require(vault.proofs(con, job) == proofs, "rights changed")
        core = {
            "job_id": key,
            "producer": actor,
            "scope": spec,
            "proofs": proofs,
            "executed_at": datetime.now(UTC).isoformat(),
            "mode": result["mode"],
            "output_sha256": digest(encode(result)),
        }
        receipt = {**core, "chain_of_title_receipt_sha256": digest(encode(core))}
        con.execute(
            "INSERT INTO jobs VALUES(?,?,?)",
            (key, encode(receipt).decode(), encode(result)),
        )
        return {"receipt": receipt, "analysis": result, "cached": False}
