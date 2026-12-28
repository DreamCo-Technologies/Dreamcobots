"""Cryptographically authorized dataset access and strict holdout isolation.

A boolean field in a data row is never an authorization. The caller must supply
an Ed25519-signed manifest and a trusted public key obtained out-of-band.
"""
from __future__ import annotations
import base64, hashlib, json, tempfile, math, socket, sys
from pathlib import Path
from typing import Any, Iterator

SCHEMA = "dreamco.foundry.authorization.v1"
ALLOWED_TIERS = {"PUBLIC_DOMAIN", "PERMISSIVE_COMMERCIAL", "DREAMCO_ORIGINAL"}
ALLOWED_SPLITS = {"train", "validation", "holdout"}

def canonical_json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def require_division_tokenizer(tokenizer_dir: Path, division_id: str) -> dict:
    """Require a tokenizer artifact manifest bound to the selected division."""
    manifest_path = Path(tokenizer_dir) / "foundry-tokenizer-manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError("division training requires foundry-tokenizer-manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema") != "dreamco.foundry.tokenizer_artifact.v1":
        raise ValueError("unsupported division tokenizer manifest schema")
    if manifest.get("division_id") != division_id:
        raise PermissionError("tokenizer division_id does not match the selected lane")
    return manifest

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def network_namespace_isolated(self_namespace: str, init_namespace: str, interfaces: set[str]) -> bool:
    """Check the Linux network namespace differs from PID 1 and exposes loopback only."""
    return self_namespace != init_namespace and interfaces == {"lo"}


def require_network_namespace_isolation() -> None:
    """Fail closed unless the current process has no non-loopback network interface."""
    if sys.platform != "linux":
        raise PermissionError("Foundry offline execution requires an isolated Linux network namespace")
    try:
        self_namespace = str(Path("/proc/self/ns/net").readlink())
        init_namespace = str(Path("/proc/1/ns/net").readlink())
        interfaces = {name for _, name in socket.if_nameindex()}
    except OSError as exc:
        raise PermissionError("could not verify the active network namespace") from exc
    if not network_namespace_isolated(self_namespace, init_namespace, interfaces):
        raise PermissionError(
            "offline execution requires a network namespace distinct from PID 1 with loopback as its only interface"
        )

def split_bucket(record_id: str) -> int:
    if not isinstance(record_id, str) or not record_id.strip():
        raise ValueError("record id/task_id is required")
    return int(hashlib.sha256(record_id.encode("utf-8")).hexdigest()[:8], 16) % 100

def split_name(record_id: str) -> str:
    n = split_bucket(record_id)
    return "train" if n < 90 else "validation" if n < 95 else "holdout"

def verify_signed_manifest(manifest_path: Path, signature_path: Path, public_key_path: Path,
                           *, verify_dataset_hashes: bool = True) -> dict:
    """Verify manifest signature and paths; optionally hash all dataset contents."""
    try:
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:
        raise RuntimeError("Install cryptography to verify foundry signatures") from exc
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema") != SCHEMA:
        raise ValueError(f"manifest schema must be {SCHEMA}")
    signature = base64.b64decode(signature_path.read_text(encoding="ascii").strip(), validate=True)
    key = load_pem_public_key(public_key_path.read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("trusted policy key must be Ed25519")
    key.verify(signature, canonical_json(manifest))
    entries = manifest.get("datasets")
    if not isinstance(entries, list) or not entries:
        raise ValueError("signed manifest must contain datasets")
    root = manifest_path.parent.resolve()
    seen = set()
    for item in entries:
        dataset_id = item.get("dataset_id")
        if not isinstance(dataset_id, str) or not dataset_id or dataset_id in seen:
            raise ValueError("dataset_id values must be unique non-empty strings")
        seen.add(dataset_id)
        if item.get("category") not in {"study_guides", "verified_trajectories", "general_replay", "verified_preferences", "holdout_benchmarks"}:
            raise ValueError(f"{dataset_id}: unsupported dataset category")
        if item.get("license_tier") not in ALLOWED_TIERS or item.get("commercial_use") is not True:
            raise PermissionError(f"{dataset_id}: commercial training rights not explicitly approved")
        if item.get("policy_decision_id") is None or not str(item["policy_decision_id"]).strip():
            raise PermissionError(f"{dataset_id}: missing policy decision reference")
        if not isinstance(item.get("approved_by"), str) or not item["approved_by"].strip():
            raise PermissionError(f"{dataset_id}: missing policy-owner approval identity")
        p = (root / str(item.get("path", ""))).resolve()
        if p == root or root not in p.parents:
            raise ValueError(f"{dataset_id}: dataset path escapes manifest directory")
        if not p.is_file():
            raise FileNotFoundError(p)
        expected = str(item.get("sha256", "")).lower()
        if len(expected) != 64:
            raise ValueError(f"{dataset_id}: invalid dataset SHA-256")
        item["_resolved_path"] = str(p)
        if verify_dataset_hashes:
            if sha256_file(p) != expected:
                raise ValueError(f"{dataset_id}: dataset SHA-256 mismatch")
            item["_hash_verified"] = True
    manifest["_source_manifest_sha256"] = sha256_file(manifest_path)
    return manifest

def iter_authorized_records(manifest: dict, *, categories: set[str] | None = None,
                            splits: set[str] | None = None,
                            division_id: str | None = None) -> Iterator[dict]:
    """Yield only signature-verified, hash-verified, commercially cleared JSONL rows."""
    requested = splits or {"train"}
    if not requested <= ALLOWED_SPLITS:
        raise ValueError("unknown split requested")
    if "holdout" in requested and requested != {"holdout"}:
        raise PermissionError("holdout cannot be mixed with training or validation reads")
    if division_id is not None and (not isinstance(division_id, str) or not division_id.strip()):
        raise ValueError("division_id must be a non-empty string when lane-scoped reads are requested")
    for dataset in manifest["datasets"]:
        if division_id is not None and dataset.get("division_id") != division_id:
            continue
        if categories and dataset.get("category") not in categories:
            continue
        path = Path(dataset["_resolved_path"])
        expected_sha256 = str(dataset.get("sha256", "")).lower()
        # Hash into a private spool, then parse that exact byte snapshot. This
        # avoids a verify-then-reopen race if the source path changes mid-read.
        with path.open("rb") as source, tempfile.TemporaryFile(mode="w+b") as verified:
            digest = hashlib.sha256()
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
                verified.write(chunk)
            if digest.hexdigest() != expected_sha256:
                raise ValueError(f"{dataset['dataset_id']}: dataset SHA-256 mismatch")
            verified.seek(0)
            for line_no, raw_line in enumerate(verified, 1):
                if not raw_line.strip():
                    continue
                row = json.loads(raw_line.decode("utf-8"))
                if division_id is not None and row.get("division_id") != division_id:
                    raise PermissionError(
                        f"{dataset['dataset_id']}: record division_id does not match requested lane {division_id}"
                    )
                rid = str(row.get("task_id") or row.get("id") or "")
                actual = split_name(rid)
                if actual not in requested:
                    continue
                if actual == "holdout" and requested != {"holdout"}:
                    raise PermissionError("holdout record reached a non-evaluation consumer")
                yield {**row, "_split": actual, "_dataset_id": dataset["dataset_id"],
                       "_license_tier": dataset["license_tier"],
                       "_policy_decision_id": dataset["policy_decision_id"]}

def verify_manifest_dataset_hashes(manifest: dict, *, categories: set[str]) -> None:
    """Hash only selected dataset categories, leaving holdout contents untouched."""
    for dataset in manifest["datasets"]:
        if dataset.get("category") not in categories:
            continue
        path = Path(dataset["_resolved_path"])
        if sha256_file(path) != str(dataset.get("sha256", "")).lower():
            raise ValueError(f"{dataset['dataset_id']}: dataset SHA-256 mismatch")
        dataset["_hash_verified"] = True

def assert_training_split(rows):
    for row in rows:
        if row.get("_split") != "train":
            raise PermissionError("only deterministic train buckets 00-89 may enter training")

def validate_shard_payload(payload: dict, root: Path, source_manifest_path: Path,
                           *, attach_paths: bool = True) -> dict:
    """Validate signed shard geometry, lane mix, source binding, and total token budget."""
    if payload.get("schema") != "dreamco.foundry.token_shards.v1":
        raise ValueError("unsupported token-shard manifest schema")
    sequence_length = payload.get("sequence_length")
    if isinstance(sequence_length, bool) or not isinstance(sequence_length, int) or sequence_length < 8:
        raise ValueError("invalid token-shard sequence_length")
    shard_size_tokens = payload.get("shard_size_tokens")
    if isinstance(shard_size_tokens, bool) or not isinstance(shard_size_tokens, int) or shard_size_tokens < sequence_length:
        raise ValueError("invalid token-shard size limit")
    if payload.get("dtype") != "uint32":
        raise ValueError("token shards must use uint32 storage")
    if payload.get("training_splits") != ["train"]:
        raise PermissionError("only the authorized train split may be packed")
    if payload.get("validation_splits") != ["validation"]:
        raise ValueError("a separate authorized validation shard is required")
    excluded_splits = payload.get("excluded_splits")
    if (not isinstance(excluded_splits, list)
            or any(not isinstance(item, str) for item in excluded_splits)
            or len(excluded_splits) != len(set(excluded_splits))
            or not {"test", "holdout"}.issubset(set(excluded_splits))):
        raise ValueError("test and private holdout splits must be explicitly excluded")

    configured_mix = payload.get("configured_mix_percent")
    expected_configured_mix = {
        "study_guides": 60, "verified_trajectories": 25, "general_replay": 15
    }
    if configured_mix != expected_configured_mix:
        raise ValueError("configured category mix must retain the canonical 60/25/15 weights")
    mix = payload.get("mix_percent")
    if not isinstance(mix, dict) or not mix:
        raise ValueError("actual category mix must be a non-empty object")
    if any(key not in expected_configured_mix or isinstance(value, bool)
           or not isinstance(value, (int, float)) or not math.isfinite(float(value))
           or float(value) <= 0 for key, value in mix.items()):
        raise ValueError("actual category mix contains invalid categories or weights")
    expected_excluded_categories = [
        key for key in expected_configured_mix if key not in mix
    ]
    if payload.get("excluded_categories") != expected_excluded_categories:
        raise ValueError("excluded categories must match the actual lane data")
    active_total = sum(expected_configured_mix[key] for key in mix)
    expected_mix = {
        key: round(expected_configured_mix[key] * 100.0 / active_total, 4)
        for key in mix
    }
    if (mix != expected_mix
            or not math.isclose(sum(float(value) for value in mix.values()), 100.0, abs_tol=0.0001)):
        raise ValueError("actual category mix must be the normalized canonical mix for available categories")
    if payload.get("source_manifest_sha256") != sha256_file(source_manifest_path):
        raise PermissionError("token shards do not match the verified source authorization manifest")

    def entries_for(name: str) -> list[dict]:
        raw = payload.get(name)
        if raw is None:
            return []
        if isinstance(raw, dict):
            return [raw]
        if isinstance(raw, list) and all(isinstance(item, dict) for item in raw):
            return raw
        raise ValueError(f"{name} shard entries must be an object or list of objects")

    root = root.resolve()
    seen_files = set()
    token_totals = {"train": 0, "validation": 0}
    for name in ("train", "validation"):
        entries = entries_for(name)
        if not entries:
            raise ValueError(f"at least one {name} shard is required")
        for entry in entries:
            relative = str(entry.get("file", ""))
            if (not relative or Path(relative).is_absolute()
                    or ".." in Path(relative).parts or Path(relative).suffix != ".bin"):
                raise ValueError(f"invalid {name} shard path")
            bin_candidate = root / relative
            if bin_candidate.is_symlink():
                raise ValueError("token shard symlinks are not permitted")
            path = bin_candidate.resolve()
            if path == root or root not in path.parents or not path.is_file():
                raise ValueError(f"invalid {name} shard path")
            if relative in seen_files:
                raise ValueError("duplicate token shard file path")
            seen_files.add(relative)
            tokens = entry.get("tokens")
            sequences = entry.get("sequences")
            if (isinstance(tokens, bool) or not isinstance(tokens, int)
                    or tokens <= 0 or tokens % sequence_length):
                raise ValueError(f"{name} shard token count is not sequence-aligned")
            if isinstance(sequences, bool) or not isinstance(sequences, int):
                raise ValueError(f"{name} shard sequence count must be an integer")
            if tokens > shard_size_tokens:
                raise ValueError(f"{name} shard exceeds the signed shard_size_tokens limit")
            if sequences != tokens // sequence_length or path.stat().st_size != tokens * 4:
                raise ValueError(f"{name} shard size/sequence metadata mismatch")
            expected_prefix = f"{name}-"
            if not Path(relative).name.startswith(expected_prefix):
                raise ValueError(f"{name} shard filename must start with {expected_prefix}")
            if sha256_file(path) != entry.get("sha256"):
                raise ValueError(f"{name} shard SHA-256 mismatch")
            index_relative = str(entry.get("index_file", ""))
            if (not index_relative or Path(index_relative).is_absolute()
                    or ".." in Path(index_relative).parts or Path(index_relative).suffix != ".idx"):
                raise ValueError(f"{name} shard requires a safe relative .idx path")
            index_candidate = root / index_relative
            if index_candidate.is_symlink():
                raise ValueError("token shard index symlinks are not permitted")
            index_path = index_candidate.resolve()
            if index_path == root or root not in index_path.parents or not index_path.is_file():
                raise ValueError(f"invalid {name} shard .idx path")
            if index_relative in seen_files:
                raise ValueError("duplicate token shard index path")
            seen_files.add(index_relative)
            if sha256_file(index_path) != entry.get("index_sha256"):
                raise ValueError(f"{name} shard .idx SHA-256 mismatch")
            index = json.loads(index_path.read_text(encoding="utf-8"))
            expected_index = {
                "schema": "dreamco.foundry.token_shard_index.v1",
                "bin_file": path.name,
                "dtype": "uint32",
                "sequence_length": sequence_length,
                "sequence_count": sequences,
                "token_count": tokens,
                "offset_unit": "tokens",
                "first_token_offset": 0,
                "sequence_stride_tokens": sequence_length,
            }
            if index != expected_index:
                raise ValueError(f"{name} shard .idx geometry mismatch")
            token_totals[name] += tokens
            if attach_paths:
                entry["_resolved_path"] = str(path)
                entry["_resolved_index_path"] = str(index_path)
    budget = payload.get("max_token_budget")
    reported_train = payload.get("training_tokens")
    reported_validation = payload.get("validation_tokens")
    reported_total = payload.get("total_tokens")
    if isinstance(budget, bool) or not isinstance(budget, int) or budget < 1:
        raise ValueError("signed total token budget is required")
    if any(isinstance(value, bool) or not isinstance(value, int)
           for value in (reported_train, reported_validation, reported_total)):
        raise ValueError("reported train/validation token totals must be integers")
    if (reported_train != token_totals["train"]
            or reported_validation != token_totals["validation"]
            or reported_total != token_totals["train"] + token_totals["validation"]):
        raise ValueError("reported train/validation token totals do not match shard contents")
    if reported_total > budget:
        raise ValueError("token shards exceed the signed total token budget")
    return payload

def verify_signed_shard_manifest(shard_manifest_path: Path, shard_signature_path: Path,
                                  source_manifest_path: Path, source_signature_path: Path,
                                  public_key_path: Path,
                                  shard_public_key_path: Path | None = None) -> dict:
    """Verify source authorization and a separately trusted Ed25519 shard signature."""
    verify_signed_manifest(
        source_manifest_path, source_signature_path, public_key_path,
        verify_dataset_hashes=False
    )
    trusted_shard_key_path = shard_public_key_path or public_key_path
    try:
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError as exc:
        raise RuntimeError("Install cryptography to verify foundry signatures") from exc
    payload = json.loads(shard_manifest_path.read_text(encoding="utf-8"))
    key = load_pem_public_key(trusted_shard_key_path.read_bytes())
    if not isinstance(key, Ed25519PublicKey):
        raise ValueError("trusted shard-signing key must be Ed25519")
    signature = base64.b64decode(shard_signature_path.read_text(encoding="ascii").strip(), validate=True)
    key.verify(signature, canonical_json(payload))
    return validate_shard_payload(
        payload, shard_manifest_path.parent, source_manifest_path, attach_paths=True
    )

def require_model_authorization(manifest: dict, model_id: str, revision: str) -> dict:
    """Require signed, item-level commercial permission for an exact model revision."""
    if not isinstance(model_id, str) or not model_id.strip():
        raise ValueError("base model ID is required")
    if not isinstance(revision, str) or len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        raise ValueError("base model revision must be a pinned 40-character commit SHA")
    matches = [
        item for item in manifest.get("models", [])
        if item.get("model_id") == model_id and item.get("revision") == revision
    ]
    if len(matches) != 1:
        raise PermissionError("signed policy manifest must authorize this exact base model revision")
    item = matches[0]
    if item.get("license_tier") not in ALLOWED_TIERS or item.get("commercial_use") is not True:
        raise PermissionError("base model is not approved for commercial training")
    if (not str(item.get("policy_decision_id", "")).strip()
            or not str(item.get("license_evidence_id", "")).strip()
            or not str(item.get("approved_by", "")).strip()):
        raise PermissionError("base model requires signed policy decision, owner and license evidence references")
    return item
