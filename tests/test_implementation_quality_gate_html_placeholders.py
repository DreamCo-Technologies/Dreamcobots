import tempfile
import unittest
from pathlib import Path

from tools.implementation_quality_gate import scan_file


class HtmlPlaceholderQualityGateTests(unittest.TestCase):
    def test_html_input_hint_is_not_an_implementation_placeholder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "buddy_os" / "server" / "app.py"
            source.parent.mkdir(parents=True)
            source.write_text(
                '<input id="mission" placeholder="Describe the task">\n'
                'PLACEHOLDER_IMPLEMENTATION = True\n',
                encoding="utf-8",
            )
            findings = scan_file(root, "buddy_os/server/app.py", [])
            self.assertTrue(any(item["code"] == "explicit_placeholder_marker" and item["line"] == 2 for item in findings))
            self.assertFalse(any(item["code"] == "explicit_placeholder_marker" and item["line"] == 1 for item in findings))

    def test_tailwind_hint_styling_is_allowed_but_real_markers_are_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Page.tsx").write_text(
                '<textarea className="text-sm placeholder:text-muted-foreground" />\n'
                '// placeholder: wire this up\n'
                '<p className="placeholder:text-sm">Placeholder</p>\n',
                encoding="utf-8",
            )
            findings = scan_file(root, "Page.tsx", [])
            lines = [item["line"] for item in findings if item["code"] == "explicit_placeholder_marker"]
            self.assertEqual(lines, [2, 3])


if __name__ == "__main__":
    unittest.main()
