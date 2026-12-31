"""Owner-side validation of optional, public synthetic browser compute receipts.

A successful check establishes only that the reported deterministic output
matches recomputation. It does not establish a donor's identity, device,
elapsed time, actual execution or any model/tokenizer training. This module
never executes receipt-supplied input, calls a provider or opens a network
service. The owner explicitly chooses a downloaded JSON file and a local
evidence database outside the repository.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import sqlite3
import stat
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

RECEIPT_SCHEMA = "dreamco.donated_compute.receipt.v1"
BUNDLE_SCHEMA = "dreamco.donated_compute.bundle.v1"
HASH_CHAIN = "public.synthetic.sha256-chain"
TOKENIZER_EVAL = "public.synthetic.utf8-tokenizer-eval"
WORKLOAD_VERSION = 1
ALLOWED_ITERATIONS = frozenset({1024, 4096, 8192})
MAX_DURATION_MS = 30_000
MAX_BUNDLE_RECEIPTS = 64
MAX_FILE_BYTES = 64 * 1024
STATUS = "LOCALLY_RECOMPUTED"
ROOT = Path(__file__).resolve().parents[1]
_RECEIPT_KEYS = frozenset(
    {
        "schema",
        "workload_id",
        "workload_version",
        "seed",
        "iterations",
        "output_sha256",
        "duration_ms",
    }
)
_HEX_SEED = re.compile(r"[0-9a-f]{32}")
_HEX_DIGEST = re.compile(r"[0-9a-f]{64}")
_DDL = """
CREATE TABLE IF NOT EXISTS donated_compute_receipts (
    work_id TEXT PRIMARY KEY,
    workload_id TEXT NOT NULL,
    workload_version INTEGER NOT NULL,
    seed TEXT NOT NULL,
    iterations INTEGER NOT NULL,
    output_sha256 TEXT NOT NULL,
    claimed_duration_ms INTEGER NOT NULL,
    verification_status TEXT NOT NULL CHECK(verification_status = 'LOCALLY_RECOMPUTED'),
    metrics_json TEXT NOT NULL,
    imported_at_utc TEXT NOT NULL
)
"""


class ReceiptError(ValueError):
    """Invalid untrusted receipt; its raw contents are never echoed."""


@dataclass(frozen=True)
class Receipt:
    workload_id: str
    workload_version: int
    seed: str
    iterations: int
    output_sha256: str
    claimed_duration_ms: int

    @property
    def work_id(self) -> str:
        """Stable deterministic work identity; mutable claimed time is excluded."""
        identity = (
            f"dreamco.donated_compute.work.v1:{self.workload_id}:"
            f"{self.workload_version}:{self.seed}:{self.iterations}"
        )
        return hashlib.sha256(identity.encode("ascii")).hexdigest()


@dataclass(frozen=True)
class Verification:
    receipt: Receipt
    metrics: dict[str, int]

    def report(self) -> dict[str, Any]:
        return {
            "work_id": self.receipt.work_id,
            "workload_id": self.receipt.workload_id,
            "workload_version": self.receipt.workload_version,
            "seed": self.receipt.seed,
            "iterations": self.receipt.iterations,
            "output_sha256": self.receipt.output_sha256,
            "verification_status": STATUS,
            "verified_output_metrics": dict(self.metrics),
            "claimed_duration_ms": self.receipt.claimed_duration_ms,
            "duration_verified": False,
            "donor_identity_verified": False,
            "donor_execution_verified": False,
            "training_verified": False,
            "cryptographically_signed_receipt": False,
        }


def _parse_receipt(value: Any) -> Receipt:
    if not isinstance(value, dict) or set(value) != _RECEIPT_KEYS:
        raise ReceiptError("receipt_fields_invalid")
    if value["schema"] != RECEIPT_SCHEMA:
        raise ReceiptError("receipt_schema_unsupported")
    workload = value["workload_id"]
    if not isinstance(workload, str) or workload not in {HASH_CHAIN, TOKENIZER_EVAL}:
        raise ReceiptError("workload_not_allowlisted")
    version = value["workload_version"]
    if (
        not isinstance(version, int)
        or isinstance(version, bool)
        or version != WORKLOAD_VERSION
    ):
        raise ReceiptError("workload_version_unsupported")
    seed = value["seed"]
    if not isinstance(seed, str) or not _HEX_SEED.fullmatch(seed):
        raise ReceiptError("seed_invalid")
    iterations = value["iterations"]
    if (
        not isinstance(iterations, int)
        or isinstance(iterations, bool)
        or iterations not in ALLOWED_ITERATIONS
    ):
        raise ReceiptError("iterations_not_allowlisted")
    digest = value["output_sha256"]
    if not isinstance(digest, str) or not _HEX_DIGEST.fullmatch(digest):
        raise ReceiptError("output_digest_invalid")
    duration = value["duration_ms"]
    if (
        not isinstance(duration, int)
        or isinstance(duration, bool)
        or not 1 <= duration <= MAX_DURATION_MS
    ):
        raise ReceiptError("claimed_duration_out_of_bounds")
    return Receipt(workload, version, seed, iterations, digest, duration)


def _parse_document(value: Any) -> tuple[Receipt, ...]:
    # Validate every receipt's strict shape and all bounds before any computation.
    if isinstance(value, dict) and value.get("schema") == BUNDLE_SCHEMA:
        if set(value) != {"schema", "receipts"}:
            raise ReceiptError("bundle_fields_invalid")
        rows = value["receipts"]
        if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_BUNDLE_RECEIPTS:
            raise ReceiptError("bundle_receipt_count_out_of_bounds")
        return tuple(_parse_receipt(row) for row in rows)
    return (_parse_receipt(value),)


def _object_without_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReceiptError("duplicate_json_key")
        result[key] = value
    return result


def _reject_json_number(_: str) -> Any:
    raise ReceiptError("non_integer_json_number")


def _bounded_json_integer(value: str) -> int:
    # Every number in the protocol is <= 30000; don't parse arbitrary huge ints.
    if len(value) > 6:
        raise ReceiptError("json_integer_out_of_bounds")
    return int(value)


def decode_document(raw: bytes) -> Any:
    """Decode an individual or bundle receipt payload, with a hard byte cap."""
    if not isinstance(raw, bytes) or not 1 <= len(raw) <= MAX_FILE_BYTES:
        raise ReceiptError("receipt_file_size_out_of_bounds")
    try:
        return json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_object_without_duplicates,
            parse_int=_bounded_json_integer,
            parse_float=_reject_json_number,
            parse_constant=_reject_json_number,
        )
    except ReceiptError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        raise ReceiptError("receipt_json_invalid") from None


def read_document(receipt_path: str | Path) -> Any:
    """Read exactly the owner-selected regular file; no scanning or URLs."""
    path = Path(receipt_path).expanduser()
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        if path.is_symlink():
            raise ReceiptError("receipt_file_not_regular")
        descriptor = os.open(path, flags)
        try:
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode):
                raise ReceiptError("receipt_file_not_regular")
            if not 1 <= info.st_size <= MAX_FILE_BYTES:
                raise ReceiptError("receipt_file_size_out_of_bounds")
            with os.fdopen(descriptor, "rb", closefd=False) as stream:
                raw = stream.read(MAX_FILE_BYTES + 1)
        finally:
            os.close(descriptor)
    except OSError:
        raise ReceiptError("receipt_file_unreadable") from None
    return decode_document(raw)


def _recompute(receipt: Receipt) -> tuple[str, dict[str, int]]:
    """Evaluate only the two fixed, deterministic, versioned public workloads."""
    if receipt.workload_id == HASH_CHAIN:
        digest = hashlib.sha256(
            f"dreamco.synthetic.sha256-chain.v1:{receipt.seed}".encode("ascii")
        ).digest()
        for _ in range(receipt.iterations):
            digest = hashlib.sha256(digest).digest()
        metrics = {
            "chain_iterations": receipt.iterations,
            "sha256_operations": receipt.iterations + 1,
        }
    elif receipt.workload_id == TOKENIZER_EVAL:
        prefix = f"dreamco.synthetic.utf8-tokenizer-eval.v1:{receipt.seed}"
        digest = hashlib.sha256(prefix.encode("utf-8")).digest()
        tokens = 0
        for index in range(receipt.iterations):
            text = f"{prefix}:{index}:Buddy | café | 你好 | 🚀\n"
            # This fixture tests byte token IDs and strict Unicode round-tripping;
            # it does not test BPE, a learned tokenizer or model weights.
            token_ids = list(text.encode("utf-8"))
            decoded_bytes = bytes(token_ids)
            if decoded_bytes.decode("utf-8", errors="strict") != text:
                raise ReceiptError("local_tokenizer_roundtrip_failed")
            tokens += len(token_ids)
            digest = hashlib.sha256(digest + decoded_bytes).digest()
        metrics = {
            "synthetic_samples": receipt.iterations,
            "utf8_byte_tokens": tokens,
            "exact_roundtrips": receipt.iterations,
        }
    else:  # Defense in depth; no computed execution target.
        raise ReceiptError("workload_not_allowlisted")
    return digest.hex(), metrics


def verify_document(value: Any) -> tuple[Verification, ...]:
    """All-or-nothing local recomputation; duplicate work runs only once."""
    receipts = _parse_document(value)
    cached: dict[str, tuple[str, dict[str, int]]] = {}
    verified = []
    for receipt in receipts:
        if receipt.work_id not in cached:
            cached[receipt.work_id] = _recompute(receipt)
        digest, metrics = cached[receipt.work_id]
        if not hmac.compare_digest(receipt.output_sha256, digest):
            raise ReceiptError("output_digest_mismatch")
        verified.append(Verification(receipt, dict(metrics)))
    return tuple(verified)


def verification_report(rows: tuple[Verification, ...]) -> dict[str, Any]:
    """Return only locally reproduced output metrics and explicitly untrusted time."""
    return {
        "verification_status": STATUS,
        "received_receipts": len(rows),
        "unique_recomputed_work": len({row.receipt.work_id for row in rows}),
        "scope": "public_synthetic_output_recomputed_only",
        "receipts": [row.report() for row in rows],
    }


def _owner_db_path(db_path: str | Path) -> Path:
    path = Path(db_path).expanduser().resolve()
    # Refuse a checkout location; downloaded receipts are not repository evidence.
    for parent in path.parents:
        if (parent / ".git").exists():
            raise ReceiptError("evidence_db_must_be_outside_repository")
    if (ROOT / ".git").exists() and path.is_relative_to(ROOT):
        raise ReceiptError("evidence_db_must_be_outside_repository")
    if not path.parent.is_dir():
        raise ReceiptError("owner_evidence_db_directory_missing")
    return path


def import_document(value: Any, db_path: str | Path) -> dict[str, Any]:
    """Validate the entire bundle before opening an owner-selected local database.

    The table is deliberately separate from training, signed execution, hardware
    and production-certification receipts. Unique immutable work IDs prevent
    duplicate or modified-duration claims from increasing the stored count.
    """
    rows = verify_document(value)
    path = _owner_db_path(db_path)
    imported = 0
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(_DDL)
        for row in rows:
            receipt = row.receipt
            cursor = db.execute(
                """
                INSERT INTO donated_compute_receipts (
                    work_id, workload_id, workload_version, seed, iterations,
                    output_sha256, claimed_duration_ms, verification_status,
                    metrics_json, imported_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(work_id) DO NOTHING
                """,
                (
                    receipt.work_id,
                    receipt.workload_id,
                    receipt.workload_version,
                    receipt.seed,
                    receipt.iterations,
                    receipt.output_sha256,
                    receipt.claimed_duration_ms,
                    STATUS,
                    json.dumps(row.metrics, sort_keys=True, separators=(",", ":")),
                    datetime.now(UTC).isoformat(),
                ),
            )
            imported += cursor.rowcount
        stored = db.execute("SELECT COUNT(*) FROM donated_compute_receipts").fetchone()[
            0
        ]
    return {
        **verification_report(rows),
        "new_work_records": imported,
        "duplicate_work_records": len(rows) - imported,
        "stored_work_records": stored,
    }
