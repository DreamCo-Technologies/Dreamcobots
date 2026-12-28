import hashlib
import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

from buddy.knowledge.authorized_web_ingestion import canonical, review_export

SOURCE = "A brass pendulum ticks near a window on a quiet morning. Its arc repeats with a steady interval."
FACT = "Repeated oscillation can serve as a timing reference."
STEP = "Measure successive cycles with a separate clock."
RATIONALE = "Comparing intervals provides a useful experimental baseline."


class WebIngestionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.now = datetime(2026, 12, 28, tzinfo=UTC)
        self.rights = {
            "permission_ref": "synthetic-original-2026",
            "reviewer_ref": "fixture-reviewer",
            "expires_at": "2027-01-01T00:00:00+00:00",
            "permitted_uses": ["local_review", "training_candidate"],
            "attribution": "Original synthetic fixture, no external source.",
            "license": "FIRST-PARTY-SYNTHETIC",
            "rights_reviewed": True,
            "training_consent": True,
            "provider_permission_ref": "synthetic-provider-fixture",
            "commercial_clearance_ref": "synthetic-commercial-fixture",
            "sharealike_reviewed": True,
        }
        self.review = {
            "source_id": "17",
            "source_revision": "29",
            "reviewer_ref": "fixture-reviewer",
            "split": "train",
            "facts": [FACT],
            "steps": [STEP],
            "rationale": RATIONALE,
            "reviewed_independent_facts": True,
        }

    def tearDown(self):
        self.tmp.cleanup()

    def source(self, provider="wikipedia", fmt="json", text=None):
        if text is None:
            text = json.dumps(
                {"source_id": "17", "source_revision": "29", "text": SOURCE}
            )
        if isinstance(text, str):
            text = text.encode()
        (self.root / "source").write_bytes(text)
        sha = hashlib.sha256(text).hexdigest()
        self.manifest = {
            "provider": provider,
            "format": fmt,
            "source_file": "source",
            "source_id": "17",
            "source_revision": "29",
            "source_sha256": sha,
            "rights": self.rights,
        }
        self.review["source_sha256"] = sha
        self.write()

    def write(self):
        (self.root / "rights.json").write_text(json.dumps(self.manifest))
        (self.root / "review.json").write_text(json.dumps(self.review))

    def run_review(self):
        return review_export(self.root, "rights.json", "review.json", now=self.now)

    def test_all_formats_and_roundtrip(self):
        xml = (
            '<mediawiki xmlns="urn:fixture"><page><id>17</id><revision><id>29</id><text>'
            + SOURCE
            + "</text></revision></page></mediawiki>"
        )
        for provider, fmt, raw in [
            ("wikipedia", "json", None),
            ("wikipedia", "xml", xml),
            ("reddit", "json", None),
            ("youtube", "vtt", "WEBVTT\n\n00:00.000 --> 00:10.000\n" + SOURCE),
            ("youtube", "srt", "1\n00:00:00,000 --> 00:00:10,000\n" + SOURCE),
        ]:
            with self.subTest(provider=provider, format=fmt):
                self.source(provider, fmt, raw)
                report = self.run_review()
                self.assertTrue(report["training_candidate_eligible"])
                self.assertFalse(report["independently_verified"])
                self.assertFalse(report["raw_content_exported"])
                self.assertNotIn(SOURCE, canonical(report).decode())
                self.assertEqual(report["overlap"]["shared_fivegrams"], 0)
                receipt = report.pop("receipt_sha256")
                self.assertEqual(receipt, hashlib.sha256(canonical(report)).hexdigest())

    def test_holdout_not_candidate(self):
        self.source()
        self.review["split"] = "holdout"
        self.write()
        self.assertFalse(self.run_review()["training_candidate_eligible"])

    def test_missing_consent(self):
        self.source()
        self.rights["training_consent"] = False
        self.write()
        with self.assertRaises(PermissionError):
            self.run_review()

    def test_reddit_requires_clearance(self):
        self.source("reddit")
        self.rights["commercial_clearance_ref"] = "not-applicable"
        self.write()
        with self.assertRaises(PermissionError):
            self.run_review()

    def test_youtube_requires_provider_permission(self):
        self.source("youtube", "vtt", "WEBVTT\n\n00:00.000 --> 00:10.000\n" + SOURCE)
        self.rights["provider_permission_ref"] = "not-applicable"
        self.write()
        with self.assertRaises(PermissionError):
            self.run_review()

    def test_wikipedia_sharealike_requires_review(self):
        self.source()
        self.rights["license"] = "CC-BY-SA-4.0"
        self.rights["sharealike_reviewed"] = False
        self.write()
        with self.assertRaises(PermissionError):
            self.run_review()

    def test_expired_permission(self):
        self.source()
        self.rights["expires_at"] = "2026-01-01T00:00:00+00:00"
        self.write()
        with self.assertRaises(PermissionError):
            self.run_review()

    def test_tamper_and_review_mismatch(self):
        self.source()
        (self.root / "source").write_text("altered")
        with self.assertRaises(PermissionError):
            self.run_review()
        self.source()
        self.review["source_revision"] = "999"
        self.write()
        with self.assertRaises(PermissionError):
            self.run_review()

    def test_path_and_symlink_blocked(self):
        self.source()
        self.manifest["source_file"] = "../source"
        self.write()
        with self.assertRaises(ValueError):
            self.run_review()
        self.manifest["source_file"] = "link"
        (self.root / "link").symlink_to(self.root / "source")
        self.write()
        with self.assertRaises(OSError):
            self.run_review()

    def test_dtd_blocked(self):
        self.source(
            "wikipedia",
            "xml",
            '<!DOCTYPE root [<!ENTITY test "secret">]><mediawiki>&test;</mediawiki>',
        )
        with self.assertRaises(PermissionError):
            self.run_review()

    def test_pii_and_overlap_block(self):
        self.source()
        self.review["rationale"] = SOURCE
        self.write()
        with self.assertRaises(PermissionError):
            self.run_review()
        self.review["rationale"] = (
            "Contact person@example.invalid for unrelated information."
        )
        self.write()
        with self.assertRaises(PermissionError):
            self.run_review()

    def test_private_cli_output_and_no_overwrite(self):
        import contextlib
        import io

        from buddy.knowledge.authorized_web_ingestion import main

        self.rights["expires_at"] = "2099-01-01T00:00:00+00:00"
        self.source()
        argv = [
            "authorized_web_ingestion",
            str(self.root),
            "--rights-file",
            "rights.json",
            "--review-file",
            "review.json",
            "--authorized",
            "--output-name",
            "receipt.json",
        ]
        stdout = io.StringIO()
        with patch("sys.argv", argv), contextlib.redirect_stdout(stdout):
            self.assertEqual(main(), 0)
        record = json.loads((self.root / "receipt.json").read_text())
        self.assertEqual(
            json.loads(stdout.getvalue())["receipt_sha256"], record["receipt_sha256"]
        )
        self.assertNotIn(FACT, stdout.getvalue())
        self.assertEqual((self.root / "receipt.json").stat().st_mode & 0o777, 0o600)
        with patch("sys.argv", argv), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(), 2)
        self.assertEqual(json.loads((self.root / "receipt.json").read_text()), record)

    def test_malformed_captions_and_duplicate_json_block(self):
        self.source("youtube", "vtt", "WEBVTT\n\n00:10.000 --> 00:00.000\n" + SOURCE)
        with self.assertRaises(ValueError):
            self.run_review()
        self.source(
            "reddit",
            "json",
            '{"source_id":"17","source_id":"17","source_revision":"29","text":"text"}',
        )
        with self.assertRaises(ValueError):
            self.run_review()

    def test_no_network_required(self):
        self.source()
        with patch("socket.socket", side_effect=AssertionError("network not allowed")):
            self.assertTrue(self.run_review()["training_candidate_eligible"])


if __name__ == "__main__":
    unittest.main()
