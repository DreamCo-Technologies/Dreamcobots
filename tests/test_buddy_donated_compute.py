"""Offline owner import and cross-language deterministic receipt contract tests."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from buddy.donated_compute import (
    BUNDLE_SCHEMA,
    HASH_CHAIN,
    MAX_BUNDLE_RECEIPTS,
    MAX_FILE_BYTES,
    RECEIPT_SCHEMA,
    STATUS,
    TOKENIZER_EVAL,
    ReceiptError,
    _recompute,
    decode_document,
    import_document,
    read_document,
    verification_report,
    verify_document,
)

ROOT = Path(__file__).resolve().parents[1]
SEED = "00112233445566778899aabbccddeeff"
# Fixed vectors independently reproduced with Node's SHA-256 and UTF-8 bytes.
HASH_VECTOR = "17ce33d243b4e360be6513c2b1e7e335e4c24f27ff5dafedabbc45507b02a2e0"
TOKENIZER_VECTOR = "be99216157f712ba798760e63fa4252d72e1967521bf6058ed0225ea1caca612"


def fixture(workload=HASH_CHAIN, **overrides):
    return {
        "schema": RECEIPT_SCHEMA,
        "workload_id": workload,
        "workload_version": 1,
        "seed": SEED,
        "iterations": 1024,
        "output_sha256": HASH_VECTOR if workload == HASH_CHAIN else TOKENIZER_VECTOR,
        "duration_ms": 25,
        **overrides,
    }


def bundle(*receipts):
    return {"schema": BUNDLE_SCHEMA, "receipts": list(receipts)}


class DonatedComputeReceiptTests(unittest.TestCase):
    def test_known_sha_chain_vector(self):
        rows = verify_document(fixture())
        self.assertEqual(rows[0].receipt.output_sha256, HASH_VECTOR)
        self.assertEqual(
            rows[0].metrics, {"chain_iterations": 1024, "sha256_operations": 1025}
        )
        report = verification_report(rows)["receipts"][0]
        self.assertEqual(report["verification_status"], STATUS)
        for key in (
            "duration_verified",
            "donor_identity_verified",
            "donor_execution_verified",
            "training_verified",
            "cryptographically_signed_receipt",
        ):
            self.assertIs(report[key], False)

    def test_known_utf8_tokenizer_vector(self):
        rows = verify_document(fixture(TOKENIZER_EVAL))
        self.assertEqual(rows[0].receipt.output_sha256, TOKENIZER_VECTOR)
        self.assertEqual(
            rows[0].metrics,
            {
                "synthetic_samples": 1024,
                "utf8_byte_tokens": 110506,
                "exact_roundtrips": 1024,
            },
        )
        self.assertNotEqual(
            rows[0].receipt.work_id, verify_document(fixture())[0].receipt.work_id
        )

    def test_largest_allowed_chunk_and_bundle(self):
        hash_max = fixture(
            iterations=8192,
            duration_ms=30000,
            output_sha256="7737ea5421cc3541c58cd379f0c97abc49df524c9c000d2855934ddb4e7ad0f4",
        )
        tokenizer_max = fixture(
            TOKENIZER_EVAL,
            iterations=8192,
            duration_ms=30000,
            output_sha256="9b4373954da6bdaabb6c7f8203366822e8db40cd4aa9c8af51004c5888fcf56e",
        )
        with patch("buddy.donated_compute._recompute", wraps=_recompute) as recompute:
            rows = verify_document(
                bundle(*([hash_max, tokenizer_max] * (MAX_BUNDLE_RECEIPTS // 2)))
            )
            self.assertEqual(len(rows), MAX_BUNDLE_RECEIPTS)
            self.assertEqual(recompute.call_count, 2)
        self.assertEqual(rows[0].metrics["sha256_operations"], 8193)
        self.assertEqual(rows[1].metrics["utf8_byte_tokens"], 891818)

    def test_strict_schema_and_bounds(self):
        invalid = [
            fixture(schema="unknown"),
            fixture(workload="owner.execute-anything"),
            fixture(workload_version=2),
            fixture(workload_version=True),
            fixture(workload_version=1.0),
            fixture(seed=SEED.upper()),
            fixture(seed="a" * 31),
            fixture(seed=None),
            fixture(iterations=0),
            fixture(iterations=8193),
            fixture(iterations=1024.0),
            fixture(iterations=True),
            fixture(duration_ms=0),
            fixture(duration_ms=30_001),
            fixture(duration_ms=25.0),
            fixture(duration_ms=True),
            fixture(duration_ms=-1),
            fixture(output_sha256="a" * 63),
            fixture(output_sha256=HASH_VECTOR.upper()),
            fixture(device_id="unexpected"),
            fixture(credentials="unexpected"),
            [fixture()],
            bundle(),
            bundle(*([fixture()] * (MAX_BUNDLE_RECEIPTS + 1))),
            {**bundle(fixture()), "extra": False},
        ]
        missing = fixture()
        del missing["seed"]
        invalid.append(missing)
        with patch("buddy.donated_compute._recompute") as recompute:
            for index, value in enumerate(invalid):
                with self.subTest(index=index), self.assertRaises(ReceiptError):
                    verify_document(value)
            recompute.assert_not_called()

    def test_entire_bundle_schema_validated_before_any_recomputation(self):
        value = bundle(fixture(), fixture(TOKENIZER_EVAL, duration_ms=0))
        with (
            patch("buddy.donated_compute._recompute") as recompute,
            self.assertRaises(ReceiptError),
        ):
            verify_document(value)
        recompute.assert_not_called()

    def test_bad_output_and_cross_workload_output_rejected(self):
        for value in (
            fixture(output_sha256="0" * 64),
            fixture(TOKENIZER_EVAL, output_sha256=HASH_VECTOR),
            fixture(seed="f" * 32),
        ):
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(ReceiptError, "output_digest_mismatch"),
            ):
                verify_document(value)

    def test_json_duplicate_keys_and_noninteger_numbers_rejected(self):
        for raw in (
            b'{"schema":"one","schema":"two"}',
            b'{"schema":"one","receipts":[{"duration_ms":1,"duration_ms":2}]}',
            b'{"duration_ms":NaN}',
            b'{"duration_ms":Infinity}',
            b'{"duration_ms":1.5}',
            b'{"duration_ms":100000000000000000}',
            b"\xff",
            b"[" * 10000 + b"]" * 10000,
        ):
            with self.subTest(raw_len=len(raw)), self.assertRaises(ReceiptError):
                decode_document(raw)

    def test_size_limit_applies_before_decode(self):
        for raw in (b"", b" " * (MAX_FILE_BYTES + 1)):
            with (
                self.subTest(size=len(raw)),
                self.assertRaisesRegex(ReceiptError, "file_size"),
            ):
                decode_document(raw)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "oversized.json"
            path.write_bytes(b" " * (MAX_FILE_BYTES + 1))
            with self.assertRaisesRegex(ReceiptError, "file_size"):
                read_document(path)
            with self.assertRaisesRegex(ReceiptError, "not_regular"):
                read_document(Path(tmp))

    def test_duplicate_work_identity_independent_of_duration(self):
        first = fixture(duration_ms=25)
        second = fixture(duration_ms=30_000)
        with patch("buddy.donated_compute._recompute", wraps=_recompute) as recompute:
            rows = verify_document(bundle(first, second))
            self.assertEqual(recompute.call_count, 1)
        self.assertEqual(rows[0].receipt.work_id, rows[1].receipt.work_id)
        self.assertEqual(verification_report(rows)["unique_recomputed_work"], 1)

    def test_atomic_import_and_persistent_replay_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "owner.sqlite3"
            result = import_document(
                bundle(fixture(), fixture(TOKENIZER_EVAL), fixture(duration_ms=50)),
                db_path,
            )
            self.assertEqual(
                (result["new_work_records"], result["duplicate_work_records"]), (2, 1)
            )
            # A fresh invocation and a modified elapsed-time claim cannot create credit.
            again = import_document(fixture(duration_ms=30_000), db_path)
            self.assertEqual(
                (again["new_work_records"], again["duplicate_work_records"]), (0, 1)
            )
            with closing(sqlite3.connect(db_path)) as connection:
                rows = connection.execute(
                    "SELECT workload_id, claimed_duration_ms, verification_status FROM donated_compute_receipts ORDER BY workload_id"
                ).fetchall()
                self.assertEqual(
                    rows, [(HASH_CHAIN, 25, STATUS), (TOKENIZER_EVAL, 25, STATUS)]
                )
                tables = connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
                self.assertEqual(tables, [("donated_compute_receipts",)])
            rejected = bundle(fixture(TOKENIZER_EVAL), fixture(seed="f" * 32))
            with self.assertRaisesRegex(ReceiptError, "output_digest_mismatch"):
                import_document(rejected, db_path)
            with closing(sqlite3.connect(db_path)) as connection:
                count = connection.execute(
                    "SELECT COUNT(*) FROM donated_compute_receipts"
                ).fetchone()[0]
                self.assertEqual(count, 2)
            absent = Path(tmp) / "must-not-exist.sqlite3"
            with self.assertRaises(ReceiptError):
                import_document(rejected, absent)
            self.assertFalse(absent.exists())

    def test_owner_database_cannot_be_in_repository(self):
        path = ROOT / "must-not-be-created-donor-evidence.sqlite3"
        with self.assertRaisesRegex(ReceiptError, "outside_repository"):
            import_document(fixture(), path)
        self.assertFalse(path.exists())

    def test_no_network_or_subprocess_used_by_library(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("socket.socket", side_effect=AssertionError("network prohibited")),
            patch("subprocess.Popen", side_effect=AssertionError("process prohibited")),
        ):
            report = import_document(
                bundle(fixture(), fixture(TOKENIZER_EVAL)), Path(tmp) / "owner.sqlite3"
            )
        self.assertEqual(report["new_work_records"], 2)

    def test_real_owner_cli_verify_import_and_reject(self):
        script = ROOT / "tools/buddy_donated_compute_receipts.py"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "download.json"
            db_path = Path(tmp) / "owner.sqlite3"
            path.write_text(
                json.dumps(bundle(fixture(), fixture(TOKENIZER_EVAL))), encoding="utf-8"
            )

            def run(*args):
                return subprocess.run(
                    [sys.executable, str(script), *map(str, args)],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    check=False,
                )

            verified = run("verify", path)
            self.assertEqual(verified.returncode, 0, verified.stderr)
            self.assertEqual(json.loads(verified.stdout)["unique_recomputed_work"], 2)
            self.assertFalse(db_path.exists())
            imported = run("import", path, "--db", db_path)
            self.assertEqual(imported.returncode, 0, imported.stderr)
            self.assertEqual(json.loads(imported.stdout)["new_work_records"], 2)
            replay = run("import", path, "--db", db_path)
            self.assertEqual(replay.returncode, 0, replay.stderr)
            self.assertEqual(json.loads(replay.stdout)["duplicate_work_records"], 2)
            path.write_text(
                json.dumps(fixture(output_sha256="0" * 64)), encoding="utf-8"
            )
            rejected = run("import", path, "--db", db_path)
            self.assertEqual(rejected.returncode, 2)
            self.assertEqual(
                json.loads(rejected.stderr)["error"], "output_digest_mismatch"
            )


if __name__ == "__main__":
    unittest.main()
