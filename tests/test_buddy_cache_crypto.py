import base64
import re
import unittest
from pathlib import Path

from buddy_cache_crypto import build_aesgcm_callbacks


class CacheCryptoDependencyTests(unittest.TestCase):
    def test_optional_crypto_floor_matches_vetted_ci_baseline(self):
        root = Path(__file__).resolve().parents[1]

        def constraint(filename):
            lines = (root / filename).read_text(encoding="utf-8").splitlines()
            return next(
                line.strip()
                for line in lines
                if line.strip().startswith("cryptography>=")
            )

        optional = constraint("requirements-cache-optional.txt")
        self.assertEqual(optional, constraint("requirements-ci-tools.txt"))
        match = re.fullmatch(
            r"cryptography>=([0-9]+)(?:\.[0-9]+){0,2},<([0-9]+)", optional
        )
        self.assertIsNotNone(match)
        # GHSA-g6cj-pr64-35w5 requires at least 50.0.0; the earlier fixes are included.
        self.assertGreaterEqual(int(match.group(1)), 50)
        self.assertEqual(int(match.group(2)), int(match.group(1)) + 1)


class CacheCryptoTests(unittest.TestCase):
    def setUp(self):
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: F401
        except ImportError:
            self.skipTest("optional cryptography dependency is not installed")

    def test_aesgcm_round_trip_and_nonce_uniqueness(self):
        key = base64.b64encode(bytes(range(32))).decode("ascii")
        protect, unprotect = build_aesgcm_callbacks(key)
        first = protect(b"private cache response")
        second = protect(b"private cache response")
        self.assertNotEqual(first, second)
        self.assertEqual(unprotect(first), b"private cache response")
        self.assertEqual(unprotect(second), b"private cache response")

    def test_aesgcm_rejects_tampering_and_wrong_key(self):
        from cryptography.exceptions import InvalidTag

        key = base64.b64encode(bytes(range(32))).decode("ascii")
        other_key = base64.b64encode(bytes(reversed(range(32)))).decode("ascii")
        protect, unprotect = build_aesgcm_callbacks(key)
        tampered = bytearray(protect(b"private response"))
        tampered[-1] ^= 1
        with self.assertRaises(InvalidTag):
            unprotect(bytes(tampered))
        _, wrong_unprotect = build_aesgcm_callbacks(other_key)
        with self.assertRaises(InvalidTag):
            wrong_unprotect(protect(b"private response"))

    def test_invalid_key_material_is_rejected(self):
        for value in ("not-base64!", base64.b64encode(b"short").decode("ascii")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                build_aesgcm_callbacks(value)
        with self.assertRaises(TypeError):
            build_aesgcm_callbacks(123)


if __name__ == "__main__":
    unittest.main()
