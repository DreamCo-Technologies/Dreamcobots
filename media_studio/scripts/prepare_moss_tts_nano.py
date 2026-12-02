"""Download immutable MOSS-TTS-Nano model artifacts and write a hash manifest.

This is an explicit, network-using preparation command. Runtime inference remains
offline. It never marks commercial use approved unless the operator supplies the
explicit review fields and approval switch; production still requires the
independent DreamCo model-registry verifier.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

MODEL_ID = "OpenMOSS-Team/MOSS-TTS-Nano-100M-ONNX"
TOKENIZER_ID = "OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX"
REVISION = re.compile(r"^[0-9a-f]{40}$")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inventory(root: Path, kind: str) -> list[dict]:
    records = []
    for path in sorted(root.rglob("*")):
        if ".cache" in path.parts:
            continue
        if path.is_symlink():
            raise RuntimeError(f"refusing symlink in model download: {path}")
        if path.is_file():
            records.append({
                "kind": kind,
                "path": path.relative_to(root.parent).as_posix(),
                "sha256": sha256_file(path),
            })
    if not records:
        raise RuntimeError(f"no model files were downloaded for {kind}")
    return records


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models-root", type=Path, required=True)
    parser.add_argument("--tts-revision", required=True, help="Full immutable 40-character Hugging Face commit SHA.")
    parser.add_argument("--tokenizer-revision", required=True, help="Full immutable 40-character Hugging Face commit SHA.")
    parser.add_argument("--runtime-revision", required=True, help="Full immutable 40-character MOSS-TTS-Nano source commit SHA.")
    parser.add_argument("--review-id", required=True)
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--reviewed-at", required=True, help="ISO-8601 date/time.")
    parser.add_argument("--commercial-use-approved", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not all(REVISION.fullmatch(value) for value in (args.tts_revision, args.tokenizer_revision, args.runtime_revision)):
        raise SystemExit("model, tokenizer, and runtime revisions must be full lowercase 40-character commit SHAs")
    try:
        datetime.fromisoformat(args.reviewed_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise SystemExit("--reviewed-at must be a valid ISO-8601 timestamp") from exc
    for name in ("review_id", "reviewer"):
        if not getattr(args, name).strip():
            raise SystemExit(f"--{name.replace('_', '-')} cannot be empty")

    root = args.models_root.expanduser().absolute()
    if root.is_symlink():
        raise SystemExit("model destination cannot be a symlink")
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        raise SystemExit("model destination must be a new or empty directory")
    root.parent.mkdir(parents=True, exist_ok=True)

    try:
        from huggingface_hub import snapshot_download
    except ImportError as exc:
        raise SystemExit("install the model preparation extra: pip install 'huggingface_hub>=0.25,<1'") from exc

    # Download and validate in a sibling staging directory. A failed or
    # interrupted download never leaves a half-installed model directory.
    with tempfile.TemporaryDirectory(prefix=f".{root.name}.download-", dir=root.parent) as temporary:
        stage = Path(temporary)
        tts_dir = stage / "MOSS-TTS-Nano-100M-ONNX"
        tokenizer_dir = stage / "MOSS-Audio-Tokenizer-Nano-ONNX"
        snapshot_download(repo_id=MODEL_ID, revision=args.tts_revision, local_dir=str(tts_dir))
        snapshot_download(repo_id=TOKENIZER_ID, revision=args.tokenizer_revision, local_dir=str(tokenizer_dir))
        artifacts = inventory(tts_dir, "tts") + inventory(tokenizer_dir, "audio_tokenizer")
        manifest = {
            "schema_version": 1,
            "model_id": MODEL_ID,
            "tokenizer_id": TOKENIZER_ID,
            "license": "Apache-2.0",
            "model_revision": args.tts_revision,
            "tokenizer_revision": args.tokenizer_revision,
            "runtime_revision": args.runtime_revision,
            "license_review": {
                "review_id": args.review_id,
                "reviewer": args.reviewer,
                "reviewed_at": args.reviewed_at,
                "license_url": "https://github.com/OpenMOSS/MOSS-TTS-Nano/blob/main/LICENSE",
                "commercial_use": bool(args.commercial_use_approved),
            },
            "artifacts": artifacts,
        }
        manifest_path = stage / "dreamco-model-manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        manifest_path.chmod(0o600)
        root.mkdir(parents=True, exist_ok=True)
        try:
            shutil.move(str(tts_dir), str(root / tts_dir.name))
            shutil.move(str(tokenizer_dir), str(root / tokenizer_dir.name))
            shutil.move(str(manifest_path), str(root / manifest_path.name))
        except Exception:
            shutil.rmtree(root, ignore_errors=True)
            raise

    print(f"Downloaded {len(artifacts)} model artifacts into {root}")
    print(f"Manifest: {root / 'dreamco-model-manifest.json'}")
    print("Commercial permission is not inferred from this manifest; an independent DreamCo registry attestation is still required.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
