"""Five-prerequisite, fail-closed authorization gate for Buddy weight training.

This gate deliberately does not mint approvals, create leases, attest workers, or
start training. Those artifacts must be issued by trusted control planes and
signed by keys whose public halves are provisioned outside the worker workspace.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import re
import time
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

ALLOWED_LICENSES = {
    "Apache-2.0", "MIT", "BSD-2-Clause", "BSD-3-Clause",
    "CC-BY-4.0", "PROPRIETARY_CLEAN_ROOM",
}
MAX_TICKET_TTL_SECONDS = 24 * 60 * 60
MAX_WORKER_ATTESTATION_AGE_SECONDS = 60 * 60


def trusted_key_fingerprints_from_env() -> dict[str, str]:
    """Load trust-anchor fingerprints from protected runtime environment variables."""
    names = {
        "dataset": "BUDDY_TRAINING_DATASET_PUBLIC_KEY_SHA256",
        "ticket": "BUDDY_TRAINING_TICKET_PUBLIC_KEY_SHA256",
        "compute": "BUDDY_TRAINING_COMPUTE_PUBLIC_KEY_SHA256",
        "worker": "BUDDY_TRAINING_WORKER_PUBLIC_KEY_SHA256",
        "worker_policy": "BUDDY_TRAINING_WORKER_POLICY_PUBLIC_KEY_SHA256",
    }
    return {role: os.environ.get(name, "") for role, name in names.items()}


@dataclass(frozen=True)
class GateResult:
    target_id: str
    unlocked: bool
    checks: dict[str, dict[str, Any]]
    blocking_reasons: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise PermissionError(f"{path}: expected a JSON object")
    return value


def _safe_file(root: Path, value: str) -> Path:
    candidate = Path(value)
    if candidate.is_absolute() or not value or ".." in candidate.parts:
        raise PermissionError("artifact paths must be non-empty, relative, and traversal-free")
    current = root
    for part in candidate.parts:
        current = current / part
        if current.is_symlink():
            raise PermissionError(f"symlink artifact path is not permitted: {value}")
    resolved = current.resolve()
    if root != resolved and root not in resolved.parents:
        raise PermissionError("artifact path escapes the workspace root")
    if not resolved.is_file():
        raise FileNotFoundError(f"required artifact is missing: {value}")
    return resolved


def _verify_ed25519(
    payload_path: Path, signature_path: Path, public_key_path: Path,
    expected_public_key_sha256: str,
) -> dict[str, Any]:
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
    except ImportError as exc:
        raise RuntimeError("cryptography is required for Ed25519 training authorization") from exc

    payload = _read_json(payload_path)
    if not re.fullmatch(r"[0-9a-f]{64}", expected_public_key_sha256):
        raise PermissionError("trusted public-key SHA-256 fingerprint must be pinned outside the workspace")
    if sha256_file(public_key_path) != expected_public_key_sha256:
        raise PermissionError("trusted public-key fingerprint does not match the externally pinned value")
    key = load_pem_public_key(public_key_path.read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        raise PermissionError("trusted training authorization key must be Ed25519")
    try:
        signature = base64.b64decode(signature_path.read_text(encoding="ascii").strip(), validate=True)
        key.verify(signature, canonical_json(payload))
    except Exception as exc:
        raise PermissionError("Ed25519 signature verification failed") from exc
    return payload


def _text_values(value: Any) -> list[str]:
    found: list[str] = []
    if isinstance(value, str):
        found.append(value)
    elif isinstance(value, dict):
        for child in value.values():
            found.extend(_text_values(child))
    elif isinstance(value, list):
        for child in value:
            found.extend(_text_values(child))
    return found


def _jsonl_ngrams(path: Path, n: int = 13) -> set[tuple[str, ...]]:
    grams: set[tuple[str, ...]] = set()
    with path.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise PermissionError(f"invalid JSONL at {path}:{line_number}") from exc
            words: list[str] = []
            for text in _text_values(record):
                normalized = unicodedata.normalize("NFKC", text).casefold()
                words.extend(re.findall(r"\w+", normalized, flags=re.UNICODE))
            grams.update(tuple(words[index:index + n]) for index in range(max(0, len(words) - n + 1)))
    return grams


class TrainingReadinessGate:
    """Verifies dataset rights, isolated holdout, signed ticket, compute lease and worker."""

    def __init__(
        self, workspace_root: str | Path = ".",
        *, trusted_key_sha256: dict[str, str] | None = None,
    ):
        self.root = Path(workspace_root).resolve()
        self.trusted_key_sha256 = dict(trusted_key_sha256 or {})

    def _verify(self, role: str, paths: dict[str, Path], payload_name: str,
                signature_name: str, public_key_name: str) -> dict[str, Any]:
        return _verify_ed25519(
            paths[payload_name], paths[signature_name], paths[public_key_name],
            self.trusted_key_sha256.get(role, ""),
        )

    def _paths(self, config: dict[str, Any]) -> dict[str, Path]:
        paths = config.get("paths")
        if not isinstance(paths, dict):
            raise PermissionError("readiness config requires a paths object")
        required = {
            "dataset_manifest", "dataset_signature", "dataset_public_key",
            "training_data", "private_holdout", "ticket", "ticket_signature",
            "ticket_public_key", "compute_lease", "compute_signature",
            "compute_public_key", "worker_attestation", "worker_signature",
            "worker_public_key", "worker_policy", "worker_policy_signature",
            "worker_policy_public_key",
        }
        missing = sorted(required - set(paths))
        if missing:
            raise PermissionError(f"readiness config missing paths: {', '.join(missing)}")
        return {name: _safe_file(self.root, str(value)) for name, value in paths.items()}

    def _dataset(self, target_id: str, paths: dict[str, Path]) -> tuple[dict[str, Any], str]:
        manifest = self._verify(
            "dataset", paths, "dataset_manifest", "dataset_signature", "dataset_public_key"
        )
        if manifest.get("schema") != "dreamco.training_authorized_datasets.v1":
            raise PermissionError("unsupported authorized-dataset manifest schema")
        targets = manifest.get("targets")
        if not isinstance(targets, dict) or not isinstance(targets.get(target_id), dict):
            raise PermissionError(f"target {target_id!r} is absent from authorized dataset manifest")
        entry = targets[target_id]
        if entry.get("training_allowed") is not True or entry.get("rights_status") != "VERIFIED":
            raise PermissionError("dataset training permission or verified rights status is missing")
        if entry.get("commercial_use") is not True:
            raise PermissionError("dataset is not explicitly cleared for commercial training")
        if entry.get("license") not in ALLOWED_LICENSES:
            raise PermissionError(f"dataset license is not approved: {entry.get('license')!r}")
        actual = sha256_file(paths["training_data"])
        if actual != entry.get("sha256"):
            raise PermissionError("training dataset SHA-256 does not match the signed manifest")
        if entry.get("path") != str(paths["training_data"].relative_to(self.root).as_posix()):
            raise PermissionError("training dataset path does not match the signed manifest")
        return entry, actual

    def _holdout(self, target_id: str, paths: dict[str, Path]) -> tuple[str, float]:
        holdout = paths["private_holdout"]
        expected = (self.root / "data" / "private_holdouts" / f"{target_id}.jsonl").resolve()
        if holdout != expected:
            raise PermissionError("private holdout must use the isolated canonical data/private_holdouts/<target>.jsonl location")
        if holdout.stat().st_size == 0 or holdout == paths["training_data"] or holdout in paths["training_data"].parents:
            raise PermissionError("private holdout must be a non-empty, separate file")
        train_grams = _jsonl_ngrams(paths["training_data"])
        holdout_grams = _jsonl_ngrams(holdout)
        if not holdout_grams:
            raise PermissionError("private holdout has insufficient text for a 13-gram leakage check")
        overlap = len(train_grams.intersection(holdout_grams)) / len(holdout_grams)
        if overlap != 0.0:
            raise PermissionError(f"private holdout contamination detected: 13-gram overlap={overlap:.8f}")
        return sha256_file(holdout), overlap

    def _ticket(
        self, target_id: str, dataset_sha: str, holdout_sha: str,
        paths: dict[str, Path], source_commit_sha: str,
    ) -> dict[str, Any]:
        ticket = self._verify(
            "ticket", paths, "ticket", "ticket_signature", "ticket_public_key"
        )
        now = int(time.time())
        issued, expires = ticket.get("issued_at"), ticket.get("expires_at")
        if ticket.get("schema") != "dreamco.training_ticket.v1":
            raise PermissionError("unsupported training-ticket schema")
        if ticket.get("target_id") != target_id:
            raise PermissionError("training ticket target binding mismatch")
        if ticket.get("dataset_sha256") != dataset_sha or ticket.get("holdout_sha256") != holdout_sha:
            raise PermissionError("training ticket dataset/holdout binding mismatch")
        if ticket.get("source_commit_sha") != source_commit_sha:
            raise PermissionError("training ticket source commit does not match this checkout")
        if (isinstance(issued, bool) or not isinstance(issued, int)
                or isinstance(expires, bool) or not isinstance(expires, int)
                or issued > now + 60 or expires <= now or expires <= issued
                or expires - issued > MAX_TICKET_TTL_SECONDS):
            raise PermissionError("training ticket is expired or has an invalid lifetime")
        budget = ticket.get("max_compute_budget_usd")
        gpu_hours = ticket.get("max_gpu_hours")
        if (isinstance(budget, bool) or not isinstance(budget, (int, float))
                or not math.isfinite(float(budget)) or budget <= 0
                or isinstance(gpu_hours, bool) or not isinstance(gpu_hours, (int, float))
                or not math.isfinite(float(gpu_hours)) or gpu_hours <= 0):
            raise PermissionError("training ticket requires positive finite compute-budget and GPU-hour caps")
        approval_id = ticket.get("compute_approval_id")
        if not isinstance(approval_id, str) or not approval_id.strip():
            raise PermissionError("training ticket must bind an explicit compute_approval_id")
        return ticket

    def _compute(
        self, target_id: str, paths: dict[str, Path],
        estimated_cost_usd: float, estimated_gpu_hours: float,
        expected_approval_id: str,
    ) -> dict[str, Any]:
        lease = self._verify(
            "compute", paths, "compute_lease", "compute_signature", "compute_public_key"
        )
        if lease.get("schema") != "dreamco.compute_lease.v1" or lease.get("authorized") is not True:
            raise PermissionError("compute lease is missing or not authorized")
        if lease.get("approval_id") != expected_approval_id:
            raise PermissionError("compute lease approval ID does not match the signed training ticket")
        allowed_targets = lease.get("allowed_targets")
        if not isinstance(allowed_targets, list) or any(not isinstance(item, str) for item in allowed_targets):
            raise PermissionError("compute lease allowed_targets must be a list of target IDs")
        if target_id not in allowed_targets:
            raise PermissionError("target is not included in the signed compute lease")
        expires = lease.get("expires_at")
        if isinstance(expires, bool) or not isinstance(expires, int) or expires <= int(time.time()):
            raise PermissionError("compute lease has expired")
        remaining = lease.get("remaining_budget_usd")
        gpu_remaining = lease.get("remaining_gpu_hours")
        if (isinstance(remaining, bool) or not isinstance(remaining, (int, float))
                or not math.isfinite(float(remaining)) or remaining < estimated_cost_usd):
            raise PermissionError("remaining compute budget is below the estimated run cost")
        if (isinstance(gpu_remaining, bool) or not isinstance(gpu_remaining, (int, float))
                or not math.isfinite(float(gpu_remaining)) or gpu_remaining < estimated_gpu_hours):
            raise PermissionError("remaining GPU-hours are below the estimated run requirement")
        return lease

    def _worker(self, paths: dict[str, Path]) -> dict[str, Any]:
        policy = self._verify(
            "worker_policy", paths, "worker_policy", "worker_policy_signature",
            "worker_policy_public_key",
        )
        attestation = self._verify(
            "worker", paths, "worker_attestation", "worker_signature", "worker_public_key"
        )
        if policy.get("schema") != "dreamco.training_worker_policy.v1":
            raise PermissionError("unsupported trusted worker policy schema")
        if attestation.get("schema") != "dreamco.training_worker_attestation.v1":
            raise PermissionError("unsupported worker attestation schema")
        now = int(time.time())
        issued = attestation.get("attested_at")
        expires = attestation.get("expires_at")
        max_age = policy.get("max_attestation_age_seconds", MAX_WORKER_ATTESTATION_AGE_SECONDS)
        if (isinstance(max_age, bool) or not isinstance(max_age, int) or not 1 <= max_age <= 86400):
            raise PermissionError("worker policy attestation age must be an integer from 1 to 86400 seconds")
        if (isinstance(issued, bool) or not isinstance(issued, int)
                or isinstance(expires, bool) or not isinstance(expires, int)
                or issued > now + 60 or expires <= now or expires <= issued
                or now - issued > max_age):
            raise PermissionError("worker attestation is expired or stale")
        if attestation.get("sandbox_isolated") is not True:
            raise PermissionError("worker sandbox isolation is not verified")
        if attestation.get("outbound_egress") != "DENY":
            raise PermissionError("worker outbound egress must be denied during training")
        expected = policy.get("approved_runtime_sha256")
        actual = attestation.get("runtime_sha256")
        if (not isinstance(expected, dict) or not expected
                or any(not isinstance(name, str) or not name.strip()
                       or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
                       for name, digest in expected.items())
                or actual != expected):
            raise PermissionError("worker runtime hashes do not match the signed approved runtime policy")
        worker_id = attestation.get("worker_id")
        if not isinstance(worker_id, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{3,120}", worker_id):
            raise PermissionError("worker attestation is missing a valid worker identity")
        if os.environ.get("BUDDY_TRAINING_WORKER_ID") != worker_id:
            raise PermissionError("attested worker identity does not match the active worker environment")
        attestation_id = attestation.get("attestation_id")
        if not isinstance(attestation_id, str) or not attestation_id.strip():
            raise PermissionError("worker attestation requires a unique attestation_id")
        if os.environ.get("BUDDY_TRAINING_ATTESTATION_ID") != attestation_id:
            raise PermissionError("worker attestation ID does not match the active worker environment")
        try:
            active_runtime_hashes = json.loads(os.environ.get("BUDDY_TRAINING_RUNTIME_SHA256", ""))
        except json.JSONDecodeError as exc:
            raise PermissionError("active worker runtime hashes are not valid JSON") from exc
        if active_runtime_hashes != actual:
            raise PermissionError("active worker runtime hashes do not match the signed worker attestation")
        return attestation

    def evaluate(
        self, target_id: str, config_path: str | Path,
        *, source_commit_sha: str, estimated_cost_usd: float,
        estimated_gpu_hours: float,
    ) -> GateResult:
        checks: dict[str, dict[str, Any]] = {}
        blockers: list[str] = []
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", target_id):
            return GateResult(target_id, False, {}, ["Target ID is invalid"])
        if not re.fullmatch(r"[0-9a-f]{40}", source_commit_sha):
            return GateResult(target_id, False, {}, ["Expected source commit must be a full lowercase Git SHA"])
        if (isinstance(estimated_cost_usd, bool) or not isinstance(estimated_cost_usd, (int, float))
                or not math.isfinite(float(estimated_cost_usd)) or estimated_cost_usd < 0
                or isinstance(estimated_gpu_hours, bool) or not isinstance(estimated_gpu_hours, (int, float))
                or not math.isfinite(float(estimated_gpu_hours)) or estimated_gpu_hours < 0):
            return GateResult(target_id, False, {}, ["Estimated compute requirements are invalid"])

        try:
            config = _read_json(_safe_file(self.root, str(config_path)))
            if config.get("schema") != "dreamco.training_readiness_config.v1":
                raise PermissionError("unsupported training-readiness config schema")
            paths = self._paths(config)
        except Exception as exc:
            return GateResult(target_id, False, {"configuration": {"passed": False, "detail": str(exc)}}, [f"Configuration: {exc}"])

        dataset_sha = holdout_sha = ""
        try:
            dataset_entry, dataset_sha = self._dataset(target_id, paths)
            checks["authorized_datasets"] = {
                "passed": True,
                "sha256": dataset_sha,
                "manifest_sha256": sha256_file(paths["dataset_manifest"]),
                "path": paths["training_data"].relative_to(self.root).as_posix(),
                "dataset_id": dataset_entry.get("dataset_id"),
                "dataset_version": dataset_entry.get("dataset_version"),
                "model_id": dataset_entry.get("model_id"),
            }
        except Exception as exc:
            checks["authorized_datasets"] = {"passed": False, "detail": str(exc)}
            blockers.append(f"Authorized datasets: {exc}")

        if checks["authorized_datasets"]["passed"]:
            try:
                holdout_sha, overlap = self._holdout(target_id, paths)
                checks["private_holdouts"] = {
                    "passed": True,
                    "sha256": holdout_sha,
                    "path": paths["private_holdout"].relative_to(self.root).as_posix(),
                    "13gram_overlap": overlap,
                }
            except Exception as exc:
                checks["private_holdouts"] = {"passed": False, "detail": str(exc)}
                blockers.append(f"Private holdouts: {exc}")
        else:
            checks["private_holdouts"] = {"passed": False, "detail": "Skipped because dataset authorization failed"}
            blockers.append("Private holdouts: skipped because dataset authorization failed")

        if checks["authorized_datasets"]["passed"] and checks["private_holdouts"]["passed"]:
            try:
                ticket = self._ticket(target_id, dataset_sha, holdout_sha, paths, source_commit_sha)
                if float(ticket["max_compute_budget_usd"]) < float(estimated_cost_usd):
                    raise PermissionError("estimated run cost exceeds the signed training-ticket budget cap")
                if float(ticket["max_gpu_hours"]) < float(estimated_gpu_hours):
                    raise PermissionError("estimated GPU-hours exceed the signed training-ticket cap")
                checks["signed_training_ticket"] = {
                    "passed": True, "expires_at": ticket["expires_at"],
                    "max_compute_budget_usd": ticket["max_compute_budget_usd"],
                    "max_gpu_hours": ticket["max_gpu_hours"],
                }
            except Exception as exc:
                checks["signed_training_ticket"] = {"passed": False, "detail": str(exc)}
                blockers.append(f"Signed training ticket: {exc}")
        else:
            checks["signed_training_ticket"] = {"passed": False, "detail": "Skipped because dataset/holdout checks failed"}
            blockers.append("Signed training ticket: skipped because dataset/holdout checks failed")

        try:
            ticket = _read_json(paths["ticket"])
            lease = self._compute(
                target_id, paths, float(estimated_cost_usd), float(estimated_gpu_hours),
                str(ticket.get("compute_approval_id", "")),
            )
            checks["compute_authorization"] = {
                "passed": True, "approval_id": lease.get("approval_id"),
                "remaining_budget_usd": lease.get("remaining_budget_usd"),
                "remaining_gpu_hours": lease.get("remaining_gpu_hours"),
            }
        except Exception as exc:
            checks["compute_authorization"] = {"passed": False, "detail": str(exc)}
            blockers.append(f"Compute authorization: {exc}")

        try:
            worker = self._worker(paths)
            checks["verified_training_worker"] = {
                "passed": True, "worker_id": worker["worker_id"],
                "attested_at": worker["attested_at"],
            }
        except Exception as exc:
            checks["verified_training_worker"] = {"passed": False, "detail": str(exc)}
            blockers.append(f"Verified training worker: {exc}")

        return GateResult(target_id, not blockers, checks, blockers)
