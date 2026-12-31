"""Use only inert synthetic fixtures; never execute inspected content."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from buddy.security import local_file_inspection as module


class AuthorizationTests(unittest.TestCase):
    def test_requires_explicit_authorization(self):
        with self.assertRaises(PermissionError):
            module.inspect_directory("not-read", authorized=False)

    def test_unsupported_os_refuses_without_unsafe_fallback(self):
        with (
            patch.object(module, "_supported", return_value=False),
            self.assertRaisesRegex(RuntimeError, "unsupported"),
        ):
            module.inspect_directory("not-read", authorized=True)

    def test_invalid_bounds_refused(self):
        for kwargs in (
            {"entries": 0},
            {"depth": 65},
            {"seconds": True},
            {"total_bytes": 11 * 1024**3},
        ):
            with self.assertRaises(ValueError):
                module.Limits(**kwargs)


class InspectionTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(
            module._supported(),
            "scanner integration tests require supported POSIX; run on Linux/macOS",
        )
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.root = self.base / "authorized"
        self.root.mkdir()

    def _manifest(self, contents):
        manifest = self.base / "ioc.json"
        blob = json.dumps(
            {
                "version": 1,
                "sha256": [hashlib.sha256(content).hexdigest() for content in contents],
            }
        ).encode()
        manifest.write_bytes(blob)
        return manifest, hashlib.sha256(blob).hexdigest()

    def _inspect(self, **kwargs):
        return module.inspect_directory(self.root, authorized=True, **kwargs)

    def test_hash_match_and_suspicious_indicators_separate_from_unknown(self):
        fixture = b"inert synthetic fixture, not malware"
        (self.root / "known.dat").write_bytes(fixture)
        (self.root / "image.pdf.exe").write_bytes(b"ordinary bytes")
        (self.root / "report.pdf").write_bytes(b"MZ inert binary header")
        (self.root / "ordinary.txt").write_bytes(b"ordinary text")
        manifest, pin = self._manifest([fixture])
        report = self._inspect(manifest=manifest, manifest_sha256=pin)
        self.assertEqual(report["coverage"], "complete_within_selected_scope")
        self.assertEqual(
            report["counts"],
            {
                "known_bad_hash_match": 1,
                "suspicious": 2,
                "no_known_match": 1,
                "unscanned": 0,
            },
        )
        self.assertFalse(report["malware_free_certified"])
        self.assertFalse(report["network_used"])
        self.assertFalse(report["remediation_performed"])
        self.assertEqual(report["manifest_sha256"], pin)
        self.assertNotIn(fixture.decode(), json.dumps(report))
        self.assertNotIn(str(self.base), json.dumps(report))
        self.assertEqual((self.root / "known.dat").read_bytes(), fixture)

    def test_no_manifest_never_certifies_clean(self):
        (self.root / "file.txt").write_text("harmless sample")
        report = self._inspect()
        self.assertEqual(report["manifest_indicators"], 0)
        self.assertIsNone(report["manifest_sha256"])
        self.assertFalse(report["malware_free_certified"])
        self.assertEqual(report["counts"]["no_known_match"], 1)

    def test_manifest_mismatch_malformed_and_partial_args_fail(self):
        manifest, pin = self._manifest([b"data"])
        with self.assertRaises(ValueError):
            self._inspect(manifest=manifest)
        with self.assertRaises(ValueError):
            self._inspect(manifest=manifest, manifest_sha256="0" * 64)
        manifest.write_text('{"version":1,"sha256":["not_sha"]}')
        with self.assertRaises(ValueError):
            self._inspect(
                manifest=manifest,
                manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
            )
        with self.assertRaises(ValueError):
            self._inspect(manifest=manifest, manifest_sha256=pin)

    def test_no_follow_symlink_or_hardlink_or_non_regular(self):
        outside = self.base / "outside"
        outside.mkdir()
        secret = outside / "file.txt"
        secret.write_text("outside file")
        (self.root / "file-link").symlink_to(secret)
        (self.root / "dir-link").symlink_to(outside)
        os.link(secret, self.root / "hardlink")
        os.mkfifo(self.root / "fifo")
        report = self._inspect()
        self.assertEqual(report["coverage"], "partial")
        self.assertEqual(report["bytes_read"], 0)
        self.assertEqual(report["counts"]["unscanned"], 4)
        self.assertEqual(
            {r["reason"] for r in report["records"]},
            {"symlink", "hardlink", "non_regular"},
        )

    def test_refuses_symlink_ancestor_and_entire_filesystem(self):
        alias = self.base / "alias"
        alias.symlink_to(self.root)
        (self.root / "nested").mkdir()
        for path in (alias, alias / "nested"):
            with self.assertRaises(OSError):
                module.inspect_directory(path, authorized=True)
        with self.assertRaises(ValueError):
            module.inspect_directory("/", authorized=True)

    def test_size_depth_entry_and_total_byte_budgets_report_partial(self):
        (self.root / "a.txt").write_bytes(b"abcd")
        (self.root / "b.txt").write_bytes(b"efgh")
        nested = self.root / "nested"
        nested.mkdir()
        (nested / "deeper").mkdir()
        (nested / "deeper" / "item").write_bytes(b"123456789")
        report = self._inspect(
            limits=module.Limits(file_bytes=4, total_bytes=4, depth=1)
        )
        self.assertEqual(report["coverage"], "partial")
        self.assertEqual(report["bytes_read"], 4)
        self.assertEqual(
            {r["reason"] for r in report["records"] if r["status"] == "unscanned"},
            {"total_bytes_limit", "depth_limit"},
        )
        report = self._inspect(limits=module.Limits(file_bytes=2))
        self.assertEqual(report["bytes_read"], 0)
        self.assertEqual(report["counts"]["unscanned"], 3)
        report = self._inspect(limits=module.Limits(entries=1))
        self.assertEqual(report["entries_seen"], 1)
        self.assertIn("entry_budget", report["stop_reasons"])
        self.assertEqual(report["coverage"], "partial")

    def test_time_bound_stops_without_claiming_clean_coverage(self):
        (self.root / "file").write_bytes(b"x")
        with patch.object(module.time, "monotonic", side_effect=[0, 20]):
            report = self._inspect(limits=module.Limits(seconds=1))
        self.assertEqual(report["coverage"], "partial")
        self.assertEqual(report["stop_reasons"], ["time_budget"])
        self.assertEqual(report["bytes_read"], 0)

    def test_file_replaced_between_stat_and_open_is_not_hashed(self):
        path = self.root / "file"
        path.write_bytes(b"safe")
        original_open = module._open_regular

        def replace_on_open(parent, name, expected):
            path.unlink()
            path.symlink_to(self.base / "unapproved")
            return original_open(parent, name, expected)

        with patch.object(module, "_open_regular", side_effect=replace_on_open):
            report = self._inspect()
        self.assertEqual(report["counts"]["unscanned"], 2)
        self.assertEqual(
            {r["reason"] for r in report["records"]},
            {"unreadable_or_changed", "directory_changed"},
        )
        self.assertEqual(report["bytes_read"], 0)
        self.assertEqual(report["coverage"], "partial")

    def test_cli_local_json_and_nonzero_for_findings_or_partial(self):
        fixture = b"inert fixture"
        (self.root / "fixture").write_bytes(fixture)
        manifest, pin = self._manifest([fixture])
        command = [
            sys.executable,
            "-m",
            "buddy.security.local_file_inspection",
            str(self.root),
            "--manifest",
            str(manifest),
            "--manifest-sha256",
            pin,
        ]
        denied = subprocess.run(command, capture_output=True, text=True, check=False)
        self.assertEqual(denied.returncode, 2)
        self.assertEqual(denied.stdout, "")
        run = subprocess.run(
            command + ["--confirm-authorized"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertEqual(json.loads(run.stdout)["counts"]["known_bad_hash_match"], 1)
        partial = subprocess.run(
            command + ["--confirm-authorized", "--max-file-bytes", "1"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(partial.returncode, 2)
        self.assertEqual(json.loads(partial.stdout)["coverage"], "partial")
