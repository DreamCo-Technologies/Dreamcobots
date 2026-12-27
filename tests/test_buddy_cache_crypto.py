import base64
import unittest
from buddy_cache_crypto import build_aesgcm_callbacks


class CacheCryptoTests(unittest.TestCase):
    def setUp(self):
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: F401
        except ImportError:
            self.skipTest("optional cryptography dependency is not installed")

    def test_aesgcm_round_trip_and_nonce_uniqueness(self):
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        except ImportError:
            self.skipTest("optional cryptography dependency is not installed")
        key = base64.b64encode(bytes(range(32))).decode("ascii")
        protect, unprotect = build_aesgcm_callbacks(key)
        first = protect(b"private cache response")
        second = protect(b"private cache response")
        self.assertNotEqual(first, second)
        self.assertEqual(unprotect(first), b"private cache response")
        self.assertEqual(unprotect(second), b"private cache response")

    def test_aesgcm_rejects_tampering_and_wrong_key(self):
        key = base64.b64encode(bytes(range(32))).decode("ascii")
        other_key = base64.b64encode(bytes(reversed(range(32)))).decode("ascii")
        protect, unprotect = build_aesgcm_callbacks(key)
        tampered = bytearray(protect(b"private response"))
        tampered[-1] ^= 1
        with self.assertRaises(Exception):
            unprotect(bytes(tampered))
        _, wrong_unprotect = build_aesgcm_callbacks(other_key)
        with self.assertRaises(Exception):
            wrong_unprotect(protect(b"private response"))

    def test_invalid_key_material_is_rejected(self):
        for value in ("not-base64!", base64.b64encode(b"short").decode("ascii"), 123):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    build_aesgcm_callbacks(value)


if __name__ == "__main__":
    unittest.main()
