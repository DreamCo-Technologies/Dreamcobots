#!/usr/bin/env python3
"""Run a generated capability candidate in a constrained, network-disabled Docker container.

Execution requires an explicit approval reference and a digest-pinned image.
This is an execution receipt, never a mastery or production attestation.
"""
from __future__ import annotations
import argparse, hashlib, hmac, json, os, re, shutil, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

IMAGE_DIGEST = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/:+-]*@sha256:[a-f0-9]{64}$")
MAX_MANIFEST_BYTES = 64 * 1024
MAX_CANDIDATE_FILE_BYTES = 2 * 1024 * 1024
MAX_CANDIDATE_TOTAL_BYTES = 16 * 1024 * 1024
MAX_CANDIDATE_FILES = 256

class SandboxError(ValueError):
    pass

def validate_image(image: str) -> None:
    if not IMAGE_DIGEST.fullmatch(image):
        raise SandboxError("sandbox_image_must_be_pinned_to_an_immutable_sha256_digest")

def inspect_candidate(candidate: Path) -> dict[str, Any]:
    if candidate.is_symlink():
        raise SandboxError("candidate_root_must_not_be_a_symlink")
    root = candidate.resolve(strict=True)
    if not root.is_dir():
        raise SandboxError("candidate_path_must_be_a_directory")
    unexpected = {item.name for item in root.iterdir()} - {"capability.json", "src", "tests"}
    if unexpected:
        raise SandboxError(f"candidate_contains_unsupported_top_level_entries:{sorted(unexpected)}")
    manifest_path = root / "capability.json"
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise SandboxError("candidate_capability_manifest_missing_or_unsafe")
    if manifest_path.stat().st_size > MAX_MANIFEST_BYTES:
        raise SandboxError("candidate_manifest_exceeds_size_limit")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest.get("capabilityId"), str) or not manifest.get("capabilityId") or not isinstance(manifest.get("version"), str):
        raise SandboxError("candidate_identity_or_version_missing")
    if manifest.get("compiler_status") != "candidate_ready_for_isolated_execution":
        raise SandboxError("candidate_is_not_marked_ready_for_isolated_execution")
    if manifest.get("mastery_claimed") is not False or manifest.get("production_ready") is not False:
        raise SandboxError("candidate_manifest_contains_forbidden_readiness_claim")
    source_files, test_files = [], []
    for folder, target in (("src", source_files), ("tests", test_files)):
        base = root / folder
        if base.is_symlink():
            raise SandboxError(f"candidate_source_or_test_directory_is_a_symlink:{folder}")
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if path.is_symlink():
                raise SandboxError(f"candidate_contains_symlink:{path.relative_to(root)}")
            if path.is_file():
                if path.suffix.lower() not in {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".json", ".sql"}:
                    raise SandboxError(f"candidate_contains_unsupported_file_type:{path.relative_to(root)}")
                resolved = path.resolve(strict=True)
                if root not in resolved.parents:
                    raise SandboxError("candidate_path_escapes_candidate_root")
                target.append(path)
    if not source_files or not test_files:
        raise SandboxError("candidate_requires_at_least_one_source_and_test_file")
    if len(source_files) != int(manifest.get("generated_source_count", -1)):
        raise SandboxError("source_file_count_does_not_match_manifest")
    if len(test_files) != int(manifest.get("generated_test_count", -1)):
        raise SandboxError("test_file_count_does_not_match_manifest")
    candidate_files = sorted([manifest_path, *source_files, *test_files])
    if len(candidate_files) > MAX_CANDIDATE_FILES + 1:
        raise SandboxError("candidate_file_count_exceeds_limit")
    digest = hashlib.sha256()
    total_bytes = 0
    for path in candidate_files:
        size = path.stat().st_size
        if size > MAX_CANDIDATE_FILE_BYTES:
            raise SandboxError(f"candidate_file_exceeds_size_limit:{path.relative_to(root)}")
        total_bytes += size
        if total_bytes > MAX_CANDIDATE_TOTAL_BYTES:
            raise SandboxError("candidate_total_size_exceeds_limit")
        rel = path.relative_to(root).as_posix().encode()
        digest.update(len(rel).to_bytes(4, "big"))
        digest.update(rel)
        data = path.read_bytes()
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)
    return {"manifest": manifest, "candidate_sha256": digest.hexdigest(), "source_count": len(source_files), "test_count": len(test_files)}

def build_docker_command(candidate: Path, image: str) -> list[str]:
    validate_image(image)
    root = candidate.resolve(strict=True)
    if "," in str(root):
        raise SandboxError("candidate_path_contains_unsupported_mount_separator")
    return [
        "docker", "run", "--rm", "--pull=never",
        "--network=none", "--read-only", "--user=65532:65532",
        "--cap-drop=ALL", "--security-opt=no-new-privileges",
        "--pids-limit=128", "--memory=1g", "--memory-swap=1g", "--cpus=2", "--ulimit", "nofile=1024:1024",
        "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=64m,uid=65532,gid=65532",
        "--mount", f"type=bind,source={root},target=/workspace,readonly",
        "--workdir", "/workspace",
        "--env", "HOME=/tmp",
        "--env", "PYTHONDONTWRITEBYTECODE=1",
        "--env", "PYTHONNOUSERSITE=1",
        image, "python", "-I", "-m", "unittest", "discover", "-s", "tests", "-v",
    ]

def execute(candidate: Path, image: str, approval_reference: str, timeout: int = 180) -> dict[str, Any]:
    validate_image(image)
    if timeout < 1 or timeout > 900:
        raise SandboxError("timeout_must_be_between_1_and_900_seconds")
    if not approval_reference.strip():
        raise SandboxError("explicit_approval_reference_required")
    if shutil.which("docker") is None:
        raise SandboxError("docker_runtime_unavailable; execution_not_attempted")
    inspected = inspect_candidate(candidate)
    command = build_docker_command(candidate, image)
    try:
        completed = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False, env={
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": os.environ.get("HOME", "/tmp"),
            "LANG": "C.UTF-8",
        })
        return_code = completed.returncode
        stdout, stderr = completed.stdout, completed.stderr
    except subprocess.TimeoutExpired as exc:
        return_code = 124
        stdout = (exc.stdout or b"").decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = "sandbox_timeout"
    payload = {
        "schema": "dreamco.capability_sandbox_execution.v1",
        "capability_id": inspected["manifest"]["capabilityId"],
        "capability_version": inspected["manifest"]["version"],
        "candidate_sha256": inspected["candidate_sha256"],
        "sandbox_image": image,
        "approval_reference": approval_reference,
        "executed_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "source_file_count": inspected["source_count"],
        "test_file_count": inspected["test_count"],
        "command_policy": {
            "network": "none", "filesystem": "read_only_candidate",
            "capabilities": "all_dropped", "memory_limit": "1g",
            "cpu_limit": 2, "pids_limit": 128, "timeout_seconds": timeout,
        },
        "exit_code": return_code,
        "stdout_sha256": hashlib.sha256(stdout.encode()).hexdigest(),
        "stderr_sha256": hashlib.sha256(stderr.encode()).hexdigest(),
        "execution_status": "passed" if return_code == 0 else "failed",
        "mastery_claimed": False,
        "production_ready": False,
        "release_authorized": False,
        "attestation_status": "unsigned",
    }
    key = os.environ.get("BUDDY_SANDBOX_EVIDENCE_HMAC_KEY")
    if key:
        # Sign the final unsigned payload, including the signed-state marker.
        # Verifiers reproduce this canonical form after removing hmac_sha256.
        payload["attestation_status"] = "hmac_signed"
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        payload["hmac_sha256"] = hmac.new(key.encode(), canonical, hashlib.sha256).hexdigest()
    return payload

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--image", required=True, help="immutable image reference ending in @sha256:<64 hex>")
    parser.add_argument("--approval-reference", required=True, help="ticket/approval record for this candidate execution")
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args(argv)
    try:
        result = execute(args.candidate, args.image, args.approval_reference, args.timeout)
        if args.evidence.exists() or args.evidence.is_symlink():
            raise SandboxError("refusing_to_overwrite_existing_execution_evidence")
        args.evidence.parent.mkdir(parents=True, exist_ok=True)
        args.evidence.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    except (SandboxError, OSError, json.JSONDecodeError, subprocess.SubprocessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0 if result["exit_code"] == 0 else 1

if __name__ == "__main__":
    raise SystemExit(main())
