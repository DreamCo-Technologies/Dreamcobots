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
                '<input id="mission" placeholder="Describe the task">\\n'
                'PLACEHOLDER_IMPLEMENTATION = True\\n',
                encoding="utf-8",
            )
            findings = scan_file(root, "buddy_os/server/app.py", [])
            self.assertTrue(any(item["code"] == "explicit_placeholder_marker" and item["line"] == 2 for item in findings))
            self.assertFalse(any(item["code"] == "explicit_placeholder_marker" and item["line"] == 1 for item in findings))


if __name__ == "__main__":
    unittest.main()
