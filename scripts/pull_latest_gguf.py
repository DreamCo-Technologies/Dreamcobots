#!/usr/bin/env python3
"""Fail-closed local installer for verified Q4_K_M Buddy GGUF releases from R2."""
from __future__ import annotations
import argparse, hashlib, json, os, re, sys, time, urllib.error, urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

SHA_RE = re.compile(r"^[a-fA-F0-9]{64}$")
SERVICE_RE = re.compile(r"^[A-Za-z0-9_.@:-]+$")

class ReleaseError(RuntimeError):
    pass

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def validate_manifest(value: Any, key: str) -> dict:
    if not isinstance(value, dict):
        raise ReleaseError(f"Invalid release manifest: {key}")
    if value.get("approved_for_user_release") is not True:
        raise ReleaseError(f"Release is not explicitly approved: {key}")
    artifact = value.get("artifact")
    if not isinstance(artifact, str) or Path(artifact).name != artifact:
        raise ReleaseError("Unsafe or missing artifact filename.")
    if not artifact.lower().endswith(".gguf") or "q4_k_m" not in artifact.lower():
        raise ReleaseError("Release artifact is not a Q4_K_M GGUF.")
    if value.get("quantization") != "Q4_K_M":
        raise ReleaseError("Manifest must explicitly declare Q4_K_M quantization.")
    digest = value.get("sha256")
    if not isinstance(digest, str) or not SHA_RE.fullmatch(digest):
        raise ReleaseError("Manifest has no valid SHA-256 digest.")
    if not isinstance(value.get("size_bytes"), int) or value["size_bytes"] <= 0:
        raise ReleaseError("Manifest has no valid artifact size.")
    stamp = value.get("released_at_utc")
    if not isinstance(stamp, str):
        raise ReleaseError("Manifest is missing release timestamp.")
    try:
        from datetime import datetime
        parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ReleaseError("Invalid release timestamp.") from exc
    if parsed.tzinfo is None:
        raise ReleaseError("Release timestamp must include timezone.")
    return value

def discover_latest_manifest(s3: Any, bucket: str, prefix: str) -> tuple[str, dict]:
    paginator = s3.get_paginator("list_objects_v2")
    prefix = prefix.strip("/")
    search_prefix = prefix + "/" if prefix else ""
    manifests = []
    for page in paginator.paginate(Bucket=bucket, Prefix=search_prefix):
        for item in page.get("Contents", []):
            key = item.get("Key", "")
            if key.endswith(".release.json") and item.get("LastModified") is not None:
                manifests.append((item["LastModified"], key))
    if not manifests:
        raise ReleaseError(f"No release manifests found under {search_prefix}")
    _, key = max(manifests, key=lambda row: row[0])
    response = s3.get_object(Bucket=bucket, Key=key)
    try:
        value = json.loads(response["Body"].read().decode("utf-8"))
    except (KeyError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReleaseError(f"Cannot parse manifest {key}.") from exc
    return key, validate_manifest(value, key)

def download_verified(s3: Any, bucket: str, manifest_key: str, manifest: dict, target: Path) -> Path:
    artifact_key = manifest_key.removesuffix(".release.json") + ".gguf"
    if Path(artifact_key).name != manifest["artifact"]:
        raise ReleaseError("Manifest artifact name does not match its R2 object key.")
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + f".part-{os.getpid()}")
    try:
        s3.download_file(bucket, artifact_key, str(temporary))
        if temporary.stat().st_size != manifest["size_bytes"]:
            raise ReleaseError("Downloaded artifact size does not match manifest.")
        if sha256_file(temporary).lower() != manifest["sha256"].lower():
            raise ReleaseError("SHA-256 mismatch; refusing model activation.")
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)
    return target

def health_ok(url: str, timeout: float) -> bool:
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Buddy-GGUF-Updater/1.0"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return 200 <= response.status < 300
    except (urllib.error.URLError, TimeoutError, ValueError):
        return False

def activate(model: Path, current: Path, service: str | None, health_url: str | None,
             timeout: float, attempts: int) -> None:
    if service and not SERVICE_RE.fullmatch(service):
        raise ReleaseError("Invalid systemd service name.")
    previous = os.readlink(current) if current.is_symlink() else None
    if current.exists() and not current.is_symlink():
        raise ReleaseError("Refusing to replace a non-symlink current model path.")
    staged = current.with_name(current.name + f".next-{os.getpid()}")
    try:
        staged.unlink(missing_ok=True)
        staged.symlink_to(model.name)
        os.replace(staged, current)
        if service:
            import subprocess
            result = subprocess.run(["systemctl", "restart", service], capture_output=True,
                                    text=True, timeout=timeout, check=False)
            if result.returncode:
                raise ReleaseError(f"llama-server service restart failed: {service}")
            if health_url:
                for index in range(attempts):
                    if health_ok(health_url, timeout):
                        return
                    if index + 1 < attempts:
                        time.sleep(2)
                raise ReleaseError("llama-server failed its post-restart health check.")
    except Exception as exc:
        if previous is None:
            current.unlink(missing_ok=True)
        else:
            rollback = current.with_name(current.name + f".rollback-{os.getpid()}")
            rollback.unlink(missing_ok=True)
            rollback.symlink_to(previous)
            os.replace(rollback, current)
        if service:
            import subprocess
            subprocess.run(["systemctl", "restart", service], capture_output=True,
                           text=True, timeout=timeout, check=False)
        if isinstance(exc, ReleaseError):
            raise
        raise ReleaseError("Activation failed; prior model pointer restored.") from exc
    finally:
        staged.unlink(missing_ok=True)

def make_s3_client():
    try:
        import boto3
    except ImportError as exc:
        raise ReleaseError("Install boto3: python -m pip install boto3") from exc
    endpoint = os.environ.get("R2_ENDPOINT_URL", "").strip()
    access = os.environ.get("R2_ACCESS_KEY_ID", "").strip()
    secret = os.environ.get("R2_SECRET_ACCESS_KEY", "").strip()
    if not all((endpoint, access, secret)):
        raise ReleaseError("R2 endpoint and access credentials are required.")
    if urlparse(endpoint).scheme != "https":
        raise ReleaseError("R2_ENDPOINT_URL must use HTTPS.")
    return boto3.client("s3", endpoint_url=endpoint, aws_access_key_id=access,
                        aws_secret_access_key=secret, region_name="auto")

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bucket", default=os.environ.get("R2_BUCKET", ""))
    parser.add_argument("--prefix", default="releases/gguf")
    parser.add_argument("--install-dir", type=Path, default=Path.home()/".local/share/buddy/models")
    parser.add_argument("--service", help="Optional systemd service to restart after activation.")
    parser.add_argument("--health-url", help="Optional llama-server health URL.")
    parser.add_argument("--health-timeout", type=float, default=5.0)
    parser.add_argument("--health-attempts", type=int, default=15)
    parser.add_argument("--dry-run", action="store_true", help="Verify and download without activation.")
    args = parser.parse_args(argv)
    if not args.bucket:
        parser.error("--bucket or R2_BUCKET is required")
    if args.health_timeout <= 0 or args.health_attempts < 1:
        parser.error("Health timeout and attempts must be positive")
    try:
        s3 = make_s3_client()
        key, manifest = discover_latest_manifest(s3, args.bucket, args.prefix)
        model = args.install_dir / manifest["artifact"]
        download_verified(s3, args.bucket, key, manifest, model)
        if not args.dry_run:
            activate(model, args.install_dir / "current.gguf", args.service,
                     args.health_url, args.health_timeout, args.health_attempts)
        print(json.dumps({"status": "verified_downloaded" if args.dry_run else "verified_activated",
                          "artifact": manifest["artifact"], "sha256": manifest["sha256"],
                          "manifest": key, "active_path": None if args.dry_run else str(args.install_dir/"current.gguf"),
                          "server_restarted": bool(args.service and not args.dry_run)}, indent=2))
        return 0
    except (ReleaseError, OSError, ValueError) as exc:
        print(f"GGUF UPDATE REFUSED: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
