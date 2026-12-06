"""Optional authenticated S3-compatible object storage for immutable training evidence.

The adapter works with Cloudflare R2's S3 API but is not required by training.
Each run uses a unique object prefix; a signed manifest is uploaded last.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import tempfile
import shutil
from pathlib import Path, PurePosixPath
from typing import Any


class R2CheckpointStoreError(RuntimeError):
    """An object-store configuration, integrity, or transfer check failed."""


def _canonical_json(value: dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_component(value: str, label: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,119}", value):
        raise R2CheckpointStoreError(f"{label}_invalid")
    if value in {".", ".."}:
        raise R2CheckpointStoreError(f"{label}_invalid")
    return value


def _safe_relative_path(value: str) -> str:
    path = PurePosixPath(str(value))
    if path.is_absolute() or not path.parts or any(part in {"", ".", ".."} for part in path.parts):
        raise R2CheckpointStoreError("manifest_contains_unsafe_relative_path")
    if "\\" in str(value):
        raise R2CheckpointStoreError("manifest_contains_non_posix_path")
    return path.as_posix()


class R2CheckpointStore:
    def __init__(self, client: Any, bucket: str, manifest_hmac_key: bytes, prefix: str = "dreamco/training-evidence/v1"):
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", bucket):
            raise R2CheckpointStoreError("r2_bucket_name_invalid")
        if not isinstance(manifest_hmac_key, bytes) or len(manifest_hmac_key) < 32:
            raise R2CheckpointStoreError("manifest_hmac_key_must_be_at_least_32_bytes")
        clean_prefix = "/".join(_safe_relative_path(prefix).split("/"))
        self.client = client
        self.bucket = bucket
        self.key = manifest_hmac_key
        self.prefix = clean_prefix.rstrip("/")

    @classmethod
    def from_env(cls) -> "R2CheckpointStore":
        endpoint = os.environ.get("DREAMCO_R2_ENDPOINT_URL", "").strip()
        bucket = os.environ.get("DREAMCO_R2_BUCKET", "").strip()
        access_key = os.environ.get("DREAMCO_R2_ACCESS_KEY_ID", "")
        secret_key = os.environ.get("DREAMCO_R2_SECRET_ACCESS_KEY", "")
        hmac_key = os.environ.get("DREAMCO_R2_MANIFEST_HMAC_KEY", "")
        if not endpoint.startswith("https://") or not bucket or not access_key or not secret_key:
            raise R2CheckpointStoreError("R2_endpoint_bucket_and_credentials_required_for_optional_sync")
        if len(hmac_key.encode("utf-8")) < 32:
            raise R2CheckpointStoreError("DREAMCO_R2_MANIFEST_HMAC_KEY_must_be_at_least_32_bytes")
        try:
            import boto3
            from botocore.config import Config
        except ImportError as exc:
            raise R2CheckpointStoreError("install_boto3_for_optional_R2_checkpoint_sync") from exc
        client = boto3.client(
            "s3", endpoint_url=endpoint, region_name="auto",
            aws_access_key_id=access_key, aws_secret_access_key=secret_key,
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}),
        )
        return cls(client, bucket, hmac_key.encode("utf-8"),
                   os.environ.get("DREAMCO_R2_PREFIX", "dreamco/training-evidence/v1"))

    def _key(self, masterbot_id: int, job_id: str, run_id: str) -> str:
        if isinstance(masterbot_id, bool) or not isinstance(masterbot_id, int) or not 1 <= masterbot_id <= 65:
            raise R2CheckpointStoreError("masterbot_id_must_be_between_1_and_65")
        return f"{self.prefix}/masterbot-{masterbot_id:03d}/{_safe_component(job_id, 'job_id')}/{_safe_component(run_id, 'run_id')}"

    def _head_metadata(self, key: str) -> dict[str, str] | None:
        try:
            response = self.client.head_object(Bucket=self.bucket, Key=key)
            return {str(k).lower(): str(v) for k, v in (response.get("Metadata") or {}).items()}
        except Exception as exc:
            response = getattr(exc, "response", {}) or {}
            code = str((response.get("Error") or {}).get("Code", ""))
            status = str((response.get("ResponseMetadata") or {}).get("HTTPStatusCode", ""))
            if code in {"404", "NoSuchKey", "NotFound"} or status == "404":
                return None
            raise

    def upload_evidence(self, evidence_root: str | Path, *, masterbot_id: int, job_id: str,
                        run_id: str, tested_commit_sha: str, checkpoint_sha256: str) -> dict[str, Any]:
        if not re.fullmatch(r"[0-9a-f]{40}", str(tested_commit_sha)):
            raise R2CheckpointStoreError("tested_commit_sha_invalid")
        if not re.fullmatch(r"[0-9a-f]{64}", str(checkpoint_sha256)):
            raise R2CheckpointStoreError("checkpoint_sha256_invalid")
        root_arg = Path(evidence_root)
        if root_arg.is_symlink() or not root_arg.is_dir():
            raise R2CheckpointStoreError("evidence_root_must_be_an_existing_real_directory")
        root = root_arg.resolve(strict=True)
        result_path = root / "training-result.json"
        fragment_path = root / "training-evidence-fragment.json"
        if not result_path.is_file() or not fragment_path.is_file():
            raise R2CheckpointStoreError("training_result_and_evidence_fragment_required")
        result = json.loads(result_path.read_text(encoding="utf-8"))
        if (result.get("schema") != "dreamco.model_training_result.v3"
                or result.get("job_id") != job_id
                or int(result.get("masterbot_id", -1)) != masterbot_id
                or result.get("tested_commit_sha") != tested_commit_sha
                or result.get("checkpoint_sha256") != checkpoint_sha256
                or result.get("weights_trained") is not True
                or result.get("production_promoted") is not False
                or result.get("execution_status") != "TRAINED_PENDING_INDEPENDENT_EVALUATION"):
            raise R2CheckpointStoreError("training_result_identity_or_pending_evaluation_state_invalid")
        fragment = json.loads(fragment_path.read_text(encoding="utf-8"))
        if int((fragment.get("division") or {}).get("masterbot_id", -1)) != masterbot_id:
            raise R2CheckpointStoreError("training_evidence_fragment_division_mismatch")

        prefix = self._key(masterbot_id, job_id, run_id)
        manifest_key = f"{prefix}/manifest.json"
        if self._head_metadata(manifest_key) is not None:
            raise R2CheckpointStoreError("immutable_r2_run_manifest_already_exists")

        files = []
        local_files = []
        for path in sorted(root.rglob("*")):
            if path.is_symlink():
                raise R2CheckpointStoreError("symlink_in_training_evidence_is_prohibited")
            if not path.is_file():
                continue
            resolved = path.resolve(strict=True)
            if root not in resolved.parents:
                raise R2CheckpointStoreError("training_evidence_file_escapes_root")
            relative = path.relative_to(root).as_posix()
            safe_relative = _safe_relative_path(relative)
            digest = _sha256_file(resolved)
            byte_count = resolved.stat().st_size
            object_key = f"{prefix}/files/{safe_relative}"
            existing = self._head_metadata(object_key)
            if existing is not None and existing.get("sha256") != digest:
                raise R2CheckpointStoreError("immutable_r2_object_key_conflicts_with_different_content")
            files.append({"path": safe_relative, "key": object_key, "bytes": byte_count, "sha256": digest})
            if existing is None:
                local_files.append((object_key, resolved, path.suffix.lower(), digest))

        if not any(item["path"] == "training-result.json" for item in files):
            raise R2CheckpointStoreError("training_result_missing_from_evidence_manifest")
        manifest = {
            "schema": "dreamco.r2_training_evidence_manifest.v1",
            "masterbot_id": masterbot_id,
            "job_id": job_id,
            "run_id": run_id,
            "tested_commit_sha": tested_commit_sha,
            "checkpoint_sha256": checkpoint_sha256,
            "files": files,
        }
        signature = hmac.new(self.key, _canonical_json(manifest), hashlib.sha256).hexdigest()
        signed_manifest = {**manifest, "manifest_hmac_sha256": signature}
        manifest_bytes = json.dumps(signed_manifest, sort_keys=True, indent=2, ensure_ascii=False).encode("utf-8")

        # The signed manifest is the commit marker: publish it only after all data objects.
        for object_key, file_path, suffix, digest in local_files:
            content_type = "application/json" if suffix == ".json" else "application/octet-stream"
            with file_path.open("rb") as stream:
                self.client.put_object(
                    Bucket=self.bucket, Key=object_key, Body=stream, ContentType=content_type,
                    Metadata={"sha256": digest, "job-id": job_id, "masterbot-id": str(masterbot_id)},
                )
        self.client.put_object(
            Bucket=self.bucket, Key=manifest_key, Body=manifest_bytes,
            ContentType="application/json",
            Metadata={"sha256": _sha256(manifest_bytes), "manifest-hmac-sha256": signature},
        )
        return {
            "status": "UPLOADED",
            "uri": f"s3://{self.bucket}/{manifest_key}",
            "manifest_sha256": _sha256(manifest_bytes),
            "file_count": len(files),
            "production_promoted": False,
            "mastery_updated": False,
        }

    def download_evidence(self, *, masterbot_id: int, job_id: str, run_id: str,
                          destination: str | Path) -> dict[str, Any]:
        prefix = self._key(masterbot_id, job_id, run_id)
        manifest_key = f"{prefix}/manifest.json"
        response = self.client.get_object(Bucket=self.bucket, Key=manifest_key)
        manifest_bytes = response["Body"].read()
        try:
            signed = json.loads(manifest_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise R2CheckpointStoreError("r2_manifest_is_not_valid_json") from exc
        if not isinstance(signed, dict):
            raise R2CheckpointStoreError("r2_manifest_root_must_be_an_object")
        signature = signed.pop("manifest_hmac_sha256", None)
        expected = hmac.new(self.key, _canonical_json(signed), hashlib.sha256).hexdigest()
        if not isinstance(signature, str) or not hmac.compare_digest(signature, expected):
            raise R2CheckpointStoreError("r2_manifest_authentication_failed")
        if (signed.get("schema") != "dreamco.r2_training_evidence_manifest.v1"
                or signed.get("masterbot_id") != masterbot_id
                or signed.get("job_id") != job_id
                or signed.get("run_id") != run_id
                or not re.fullmatch(r"[0-9a-f]{40}", str(signed.get("tested_commit_sha", "")))
                or not re.fullmatch(r"[0-9a-f]{64}", str(signed.get("checkpoint_sha256", "")))
                or not isinstance(signed.get("files"), list)
                or not signed["files"]):
            raise R2CheckpointStoreError("r2_manifest_identity_or_schema_invalid")

        manifest_paths = {
            _safe_relative_path(item.get("path", ""))
            for item in signed["files"] if isinstance(item, dict)
        }
        if "training-result.json" not in manifest_paths or "training-evidence-fragment.json" not in manifest_paths:
            raise R2CheckpointStoreError("r2_manifest_missing_required_training_evidence")

        destination_path = Path(destination)
        if destination_path.is_symlink():
            raise R2CheckpointStoreError("download_destination_must_not_be_a_symlink")
        if not destination_path.name:
            raise R2CheckpointStoreError("download_destination_path_invalid")
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        destination_parent = destination_path.parent.resolve(strict=True)
        destination_path = destination_parent / destination_path.name
        if destination_path.exists():
            if destination_path.is_symlink() or not destination_path.is_dir() or any(destination_path.iterdir()):
                raise R2CheckpointStoreError("download_destination_must_be_absent_or_empty")
        stage = Path(tempfile.mkdtemp(prefix=".dreamco-r2-restore-", dir=destination_parent))
        root = stage.resolve(strict=True)
        seen = set()
        try:
            for item in signed["files"]:
                if not isinstance(item, dict):
                    raise R2CheckpointStoreError("r2_manifest_file_entry_invalid")
                relative = _safe_relative_path(item.get("path", ""))
                if relative in seen:
                    raise R2CheckpointStoreError("r2_manifest_contains_duplicate_paths")
                seen.add(relative)
                expected_key = f"{prefix}/files/{relative}"
                if item.get("key") != expected_key:
                    raise R2CheckpointStoreError("r2_manifest_object_key_outside_run_prefix")
                expected_digest = str(item.get("sha256", ""))
                if not re.fullmatch(r"[0-9a-f]{64}", expected_digest):
                    raise R2CheckpointStoreError("r2_manifest_file_digest_invalid")
                if isinstance(item.get("bytes"), bool) or not isinstance(item.get("bytes"), int) or item["bytes"] < 0:
                    raise R2CheckpointStoreError("r2_manifest_file_size_invalid")
                target = root.joinpath(*PurePosixPath(relative).parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                resolved_parent = target.parent.resolve(strict=True)
                if root != resolved_parent and root not in resolved_parent.parents:
                    raise R2CheckpointStoreError("download_path_escapes_destination")
                digest = hashlib.sha256()
                byte_count = 0
                response = self.client.get_object(Bucket=self.bucket, Key=expected_key)
                body = response["Body"]
                temporary_path = None
                try:
                    with tempfile.NamedTemporaryFile(mode="wb", dir=target.parent, prefix=".dreamco-", delete=False) as stream:
                        temporary_path = Path(stream.name)
                        while True:
                            chunk = body.read(1024 * 1024)
                            if not chunk:
                                break
                            stream.write(chunk)
                            digest.update(chunk)
                            byte_count += len(chunk)
                    if byte_count != item["bytes"] or digest.hexdigest() != expected_digest:
                        raise R2CheckpointStoreError("r2_downloaded_checkpoint_hash_or_size_mismatch")
                    os.replace(temporary_path, target)
                except Exception:
                    if temporary_path is not None:
                        temporary_path.unlink(missing_ok=True)
                    raise
                finally:
                    close = getattr(body, "close", None)
                    if callable(close):
                        close()

            if "training-result.json" not in seen or "training-evidence-fragment.json" not in seen:
                raise R2CheckpointStoreError("r2_manifest_missing_required_training_evidence")
            if destination_path.exists():
                destination_path.rmdir()
            os.replace(stage, destination_path)
        except Exception:
            shutil.rmtree(stage, ignore_errors=True)
            raise

        return {
            "status": "VERIFIED_DOWNLOADED",
            "destination": str(destination_path),
            "file_count": len(seen),
            "tested_commit_sha": signed["tested_commit_sha"],
            "checkpoint_sha256": signed["checkpoint_sha256"],
            "production_promoted": False,
            "mastery_updated": False,
        }
