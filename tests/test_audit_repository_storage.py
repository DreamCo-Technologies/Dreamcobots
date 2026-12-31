import gzip
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import audit_repository_storage as storage


def digest(value):
    return hashlib.sha256(value).hexdigest()


class StorageAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.payload = b'{"fixture":"' + b"x" * 10000 + b'"}\n'
        self.write("config/generated/sample.json", self.payload)
        self.write("website/data/sample.json", self.payload)
        self.write("private/secret.json", b"private")
        self.write("weights/model.gguf", b"weights-fixture")
        self.write("README.md", b"source")
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        self.rev = self.git("rev-parse", "HEAD")
        self.copies = self.root / "copies"
        self.copies.mkdir()
        (self.copies / "local.report.json").write_bytes(self.payload)

    def git(self, *args):
        return subprocess.run(
            [
                "git",
                "-c",
                "core.hooksPath=/dev/null",
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                *args,
            ],
            cwd=self.repo,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def write(self, path, raw):
        p = self.repo / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)

    def test_exact_inventory_measurement_and_dirty_worktree(self):
        original = storage.audit(self.repo, self.rev, measure_budget=100000)
        self.assertEqual(original["tracked_blob_paths"], 5)
        self.assertEqual(original["repeated_logical_bytes"], len(self.payload))
        self.assertEqual(original["duplicate_blob_groups"], 1)
        self.assertEqual(original["generated_json_unique_candidates"], 1)
        measurement = original["compression_measurement"]
        self.assertEqual(measurement["measured_uncompressed_bytes"], len(self.payload))
        self.assertLess(measurement["measured_gzip_bytes"], len(self.payload))
        self.assertEqual(measurement["realized_storage_savings_bytes"], 0)
        self.assertNotIn("private/secret.json", json.dumps(original))
        self.assertNotIn("weights/model.gguf", json.dumps(original))
        self.write("README.md", b"changed working file")
        self.assertEqual(
            storage.audit(self.repo, self.rev, measure_budget=100000), original
        )
        limited = storage.audit(self.repo, self.rev, measure_budget=10)
        self.assertEqual(
            limited["compression_measurement"]["unique_blobs_not_measured_budget"], 1
        )

    def test_copy_roundtrip_exact_and_originals_preserved(self):
        source = self.copies / "local.report.json"
        result = storage.pack_copy(
            self.copies,
            source.name,
            "archive.report.json.gz",
            digest(self.payload),
            authorized_copy=True,
        )
        self.assertLess(result["archive_copy_bytes"], result["original_copy_bytes"])
        self.assertEqual(result["realized_storage_savings_bytes"], 0)
        restored = storage.restore_copy(
            self.copies,
            "archive.report.json.gz",
            "restored.report.json",
            result["archive_sha256"],
            result["source_sha256"],
            authorized_copy=True,
        )
        self.assertEqual(restored["restored_sha256"], digest(self.payload))
        self.assertEqual(
            (self.copies / "restored.report.json").read_bytes(), self.payload
        )
        self.assertEqual(source.read_bytes(), self.payload)
        self.assertTrue((self.copies / "archive.report.json.gz").is_file())

    def test_refuses_overwrite_source_wrong_hash_symlink_and_git(self):
        for opts in ({"authorized_copy": False}, {"expected_sha256": "0" * 64}):
            args = {
                "root": self.copies,
                "source": "local.report.json",
                "target": "archive.report.json.gz",
                "expected_sha256": digest(self.payload),
                "authorized_copy": True,
            }
            with self.assertRaises((PermissionError, ValueError)):
                storage.pack_copy(**{**args, **opts})
        self.assertFalse((self.copies / "archive.report.json.gz").exists())
        (self.copies / "archive.report.json.gz").write_bytes(b"preexisting")
        with self.assertRaises(FileExistsError):
            storage.pack_copy(
                self.copies,
                "local.report.json",
                "archive.report.json.gz",
                digest(self.payload),
                authorized_copy=True,
            )
        self.assertEqual(
            (self.copies / "archive.report.json.gz").read_bytes(), b"preexisting"
        )
        (self.copies / "symlink.report.json").symlink_to(
            self.copies / "local.report.json"
        )
        with self.assertRaises(OSError):
            storage.pack_copy(
                self.copies,
                "symlink.report.json",
                "new.report.json.gz",
                digest(self.payload),
                authorized_copy=True,
            )
        with self.assertRaises(ValueError):
            storage.pack_copy(
                self.repo,
                "local.report.json",
                "new.report.json.gz",
                digest(self.payload),
                authorized_copy=True,
            )
        with self.assertRaises(ValueError):
            storage.pack_copy(
                self.copies,
                "../local.report.json",
                "new.report.json.gz",
                digest(self.payload),
                authorized_copy=True,
            )

    def test_restore_invalid_digest_and_expansion_limit(self):
        raw = gzip.compress(self.payload, mtime=0)
        source = self.copies / "small.report.json.gz"
        source.write_bytes(raw)
        for archive, original in (
            ("0" * 64, digest(self.payload)),
            (digest(raw), "0" * 64),
        ):
            with self.assertRaises(ValueError):
                storage.restore_copy(
                    self.copies,
                    source.name,
                    "restored.report.json",
                    archive,
                    original,
                    authorized_copy=True,
                )
        with (
            patch.object(storage, "MAX_ARTIFACT_BYTES", 1000),
            self.assertRaisesRegex(ValueError, "output exceeds"),
        ):
            storage.restore_copy(
                self.copies,
                source.name,
                "restored.report.json",
                digest(raw),
                digest(self.payload),
                authorized_copy=True,
            )
        self.assertFalse((self.copies / "restored.report.json").exists())
        self.assertEqual(source.read_bytes(), raw)


if __name__ == "__main__":
    unittest.main()
