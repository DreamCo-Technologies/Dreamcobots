from __future__ import annotations

import contextlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.preventive_secret_scan import SYNTHETIC_HEADERS, scan


class PreventiveSecretScanTests(unittest.TestCase):
    def test_actual_git_scan_blocks_textual_and_binary_matches_without_logging_values(
        self,
    ):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subprocess.run(["git", "init", "-q", temp], check=True)
            synthetic = "ghp_" + "Q" * 36
            (root / "test.txt").write_text("credential=" + synthetic, encoding="utf-8")
            (root / "binary.dat").write_bytes(b"\x00" + synthetic.encode())
            subprocess.run(
                ["git", "add", "--", "test.txt", "binary.dat"], cwd=root, check=True
            )
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(scan(root), 1)
            self.assertNotIn(synthetic, output.getvalue())
            self.assertNotIn("credential=", output.getvalue())
            self.assertIn('"path": "test.txt"', output.getvalue())
            self.assertIn("unavailable location", output.getvalue())

    def test_exact_synthetic_fixture_path_line_bytes_and_rule(self):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            subprocess.run(["git", "init", "-q", temp], check=True)
            fixtures = []
            for path, line in SYNTHETIC_HEADERS:
                source = (repo / path).read_bytes().splitlines()[line - 1]
                # Keep exact reviewed bytes at original location in isolated Git fixture.
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                content = b"\n" * (line - 1) + source + b"\n"
                target.write_bytes(content)
                fixtures.append((target, content, source))
            subprocess.run(["git", "add", "."], cwd=root, check=True)
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(scan(root), 0)
            self.assertIn(
                "2 reviewed synthetic headers, 0 blocking records", output.getvalue()
            )
            target, original, marker = fixtures[0]
            for description, altered in [
                ("altered", original.rstrip(b"\n") + b" # modified\n"),
                ("moved", b"\n" + original),
                ("added", original + marker + b"\n"),
                (
                    "token rule on approved line",
                    original.replace(marker, b"ghp_" + b"Q" * 36),
                ),
            ]:
                with self.subTest(description=description):
                    target.write_bytes(altered)
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        self.assertEqual(scan(root), 1)
                    self.assertIn("review_required", output.getvalue())
                    self.assertNotIn(marker.decode(), output.getvalue())
                    self.assertNotIn("ghp_" + "Q" * 36, output.getvalue())
            target.write_bytes(original)
            copied = root / "copied.txt"
            copied.write_bytes(marker + b"\n")
            subprocess.run(["git", "add", "copied.txt"], cwd=root, check=True)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(scan(root), 1)

    def test_clean_and_abnormal_return_codes(self):
        for code, stdout, stderr, expected in [
            (1, b"", b"", 0),
            (2, b"", b"sensitive error", 1),
            (0, b"unparsed source", b"", 1),
        ]:
            with self.subTest(code=code):
                output = io.StringIO()
                with (
                    patch(
                        "tools.preventive_secret_scan.subprocess.run",
                        return_value=subprocess.CompletedProcess(
                            [], code, stdout, stderr
                        ),
                    ),
                    contextlib.redirect_stdout(output),
                ):
                    self.assertEqual(scan(Path(".")), expected)
                self.assertNotIn("sensitive error", output.getvalue())
                self.assertNotIn("unparsed source", output.getvalue())
