"""Secret-path and secret-content rejection for the private business publisher."""
import unittest

from server.routes.github_branch_publisher import _contains_secret_material, _is_sensitive_path


class PublisherSecretGuardTests(unittest.TestCase):
    def test_sensitive_paths_are_rejected(self):
        for path in (
            ".env", ".env.production", ".ssh/id_ed25519", ".docker/config.json",
            ".npmrc", ".pypirc", ".netrc", "private.pem", "terraform.tfstate",
            "nested/credentials.json", "nested/secrets/token.txt",
        ):
            with self.subTest(path=path):
                self.assertTrue(_is_sensitive_path(path))

    def test_known_secret_material_is_rejected(self):
        samples = (
            b"-----BEGIN " + b"PRIVATE KEY" + b"-----",
            b"ghp_" + b"a" * 24,
            b"github_pat_" + b"b" * 24,
            b"AKIA" + b"1" * 16,
            b"xoxb-" + b"2" * 10 + b"-" + b"c" * 16,
            b"sk-" + b"d" * 32,
            b"AIza" + b"E" * 35,
        )
        for sample in samples:
            with self.subTest(sample=sample[:8]):
                self.assertTrue(_contains_secret_material(sample))

    def test_normal_generated_scaffold_text_is_allowed(self):
        self.assertFalse(_is_sensitive_path("role_app/README.md"))
        self.assertFalse(_contains_secret_material(b"Generated scaffold. Human approval is required."))


if __name__ == "__main__":
    unittest.main()
