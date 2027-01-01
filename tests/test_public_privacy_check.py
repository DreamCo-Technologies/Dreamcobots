"""Privacy check for the public library: secrets and personal details keep a document off the site."""

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "check_public_privacy", ROOT / "tools" / "check_public_privacy.py"
)
privacy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(privacy)

# Built from parts so no scanner mistakes this test file for a real key.
FAKE_KEY = "sk_" + "live_" + "0123456789abcdefghijABCD"


def kinds(name: str, text: str) -> set[str]:
    return {f["kind"] for f in privacy.scan(name, text) if f["level"] == "exclude"}


class PublicPrivacyCheckTests(unittest.TestCase):
    def test_a_payment_key_is_held_back_and_masked(self):
        found = [
            f
            for f in privacy.scan("docs/x.md", f"key: {FAKE_KEY}\n")
            if f["level"] == "exclude"
        ]
        self.assertTrue(found)
        self.assertNotIn(FAKE_KEY, json.dumps(found))

    def test_a_personal_email_is_held_back(self):
        self.assertIn(
            "Email address", kinds("docs/x.md", "Write to jane.doe@gmail.com today.\n")
        )

    def test_plain_documentation_passes(self):
        self.assertEqual(
            kinds("docs/x.md", "Buddy trains on rights-cleared lessons.\n"), set()
        )

    def test_a_volume_lists_its_source_documents(self):
        text = '---\nsources:\n  - "docs/a.md"\n  - "reports/b.md"\n---\nbody\n'
        self.assertEqual(privacy.volume_sources(text), ["docs/a.md", "reports/b.md"])

    def test_committed_exclusions_are_up_to_date(self):
        data, _ = privacy.run()
        saved = json.loads(
            (ROOT / "config" / "public-library-exclusions.json").read_text()
        )
        self.assertEqual(sorted(saved["documents"]), sorted(data["documents"]))


if __name__ == "__main__":
    unittest.main()
