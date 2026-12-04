import hashlib
import hmac
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.run_capability_sandbox import (
    SandboxError, build_docker_command, execute, inspect_candidate, validate_image,
)

GOOD_IMAGE = "ghcr.io/dreamco/python-sandbox@sha256:" + "a" * 64

class SandboxTests(unittest.TestCase):
    def candidate(self, root):
        (root / "src").mkdir()
        (root / "tests").mkdir()
        (root / "src/main.py").write_text("VALUE = 1", encoding="utf-8")
        (root / "tests/test_main.py").write_text("def test_ok(): assert True", encoding="utf-8")
        (root / "capability.json").write_text(json.dumps({
            "capabilityId": "dreamdata.csv.normalizer",
            "version": "1.0.0",
            "compiler_status": "candidate_ready_for_isolated_execution",
            "mastery_claimed": False,
            "production_ready": False,
            "generated_source_count": 1,
            "generated_test_count": 1,
        }), encoding="utf-8")

    def test_requires_digest_pinned_image(self):
        with self.assertRaises(SandboxError):
            validate_image("python:3.12")

    def test_accepts_digest_pinned_image(self):
        validate_image(GOOD_IMAGE)

    def test_validates_candidate_manifest_and_hashes_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.candidate(root)
            result = inspect_candidate(root)
            self.assertEqual(result["source_count"], 1)
            self.assertEqual(result["test_count"], 1)
            self.assertEqual(len(result["candidate_sha256"]), 64)

    def test_rejects_candidate_root_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "candidate"
            root.mkdir()
            self.candidate(root)
            link = Path(tmp) / "candidate-link"
            link.symlink_to(root, target_is_directory=True)
            with self.assertRaisesRegex(SandboxError, "candidate_root_must_not_be_a_symlink"):
                inspect_candidate(link)

    def test_rejects_symlinked_source_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "candidate"
            root.mkdir()
            source = Path(tmp) / "source"
            source.mkdir()
            (source / "main.py").write_text("VALUE = 1", encoding="utf-8")
            (root / "src").symlink_to(source, target_is_directory=True)
            (root / "tests").mkdir()
            (root / "tests/test_main.py").write_text("def test_ok(): assert True", encoding="utf-8")
            (root / "capability.json").write_text(json.dumps({
                "capabilityId": "example", "version": "1.0.0",
                "compiler_status": "candidate_ready_for_isolated_execution",
                "mastery_claimed": False, "production_ready": False,
                "generated_source_count": 1, "generated_test_count": 1,
            }), encoding="utf-8")
            with self.assertRaisesRegex(SandboxError, "candidate_source_or_test_directory_is_a_symlink"):
                inspect_candidate(root)

    def test_rejects_unexpected_top_level_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.candidate(root)
            (root / "unexpected.txt").write_text("not allowed", encoding="utf-8")
            with self.assertRaisesRegex(SandboxError, "candidate_contains_unsupported_top_level_entries"):
                inspect_candidate(root)

    def test_rejects_unsupported_source_file_types(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.candidate(root)
            (root / "src/payload.bin").write_bytes(b"binary")
            manifest = json.loads((root / "capability.json").read_text(encoding="utf-8"))
            manifest["generated_source_count"] = 2
            (root / "capability.json").write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(SandboxError, "candidate_contains_unsupported_file_type"):
                inspect_candidate(root)

    def test_rejects_candidate_without_tests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.candidate(root)
            (root / "tests/test_main.py").unlink()
            with self.assertRaises(SandboxError):
                inspect_candidate(root)

    def test_rejects_oversized_candidate_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.candidate(root)
            (root / "src/large.py").write_bytes(b"x" * (2 * 1024 * 1024 + 1))
            manifest_path = root / "capability.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["generated_source_count"] = 2
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(SandboxError):
                inspect_candidate(root)

    def test_hmac_signs_the_final_receipt_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.candidate(root)
            completed = subprocess.CompletedProcess([], 0, stdout="passed", stderr="")
            with patch("tools.run_capability_sandbox.shutil.which", return_value="/usr/bin/docker"):
                with patch("tools.run_capability_sandbox.subprocess.run", return_value=completed):
                    with patch.dict(os.environ, {"BUDDY_SANDBOX_EVIDENCE_HMAC_KEY": "test-secret"}):
                        result = execute(root, GOOD_IMAGE, "APPROVAL-1")
        signature = result.pop("hmac_sha256")
        self.assertEqual(result["attestation_status"], "hmac_signed")
        canonical = json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
        expected = hmac.new(b"test-secret", canonical, hashlib.sha256).hexdigest()
        self.assertTrue(hmac.compare_digest(signature, expected))

    def test_command_disables_network_and_limits_container(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = build_docker_command(Path(tmp), GOOD_IMAGE)
            self.assertIn("--network=none", cmd)
            self.assertIn("--read-only", cmd)
            self.assertIn("--user=65532:65532", cmd)
            self.assertIn("--memory-swap=1g", cmd)
            self.assertIn("--cap-drop=ALL", cmd)
            self.assertTrue(any("uid=65532,gid=65532" in arg for arg in cmd))
            self.assertIn("--pids-limit=128", cmd)
            self.assertIn("--memory=1g", cmd)
            self.assertIn("--pull=never", cmd)

if __name__ == "__main__":
    unittest.main()
