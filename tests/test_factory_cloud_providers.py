"""Offline tests for the public factory directory and its truth boundary."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import build_factory_cloud_providers as catalog


class FactoryProvidersTests(unittest.TestCase):
    def test_checked_projection_and_categories(self):
        actual = catalog.build()
        self.assertEqual(actual, json.loads(catalog.OUTPUT.read_text()))
        rows = actual["providers"]
        self.assertEqual(len(rows), len({row["id"] for row in rows}))
        self.assertEqual(
            {row["category"] for row in rows}, {"inference", "training", "storage"}
        )
        self.assertEqual(sum(row["category"] == "inference" for row in rows), 23)
        self.assertTrue(
            {"storage:s3", "storage:gcs", "storage:azure_blob"}
            <= {row["id"] for row in rows}
        )
        for row in rows:
            self.assertFalse(row["live_verified"])
            self.assertFalse(row["automatic_spend"])
            self.assertFalse(row["automatic_download"])
            self.assertEqual(row["usage_status"], "unavailable")
            self.assertEqual(
                row["connection_status"], "unavailable_without_authorized_backend"
            )

    def test_private_or_forged_state_never_projected(self):
        with tempfile.TemporaryDirectory() as path:
            source = Path(path) / "source.json"
            source.write_text(
                json.dumps(
                    {
                        "inference_provider_matrix": [
                            {
                                "id": "openai",
                                "provider": "OpenAI",
                                "implementation_status": "adapter_implemented",
                                "credential_references": ["synthetic-private-token"],
                                "account_id": "synthetic-account",
                                "live_verified": True,
                                "usage_status": "paid",
                                "connection_status": "connected",
                            }
                        ]
                    }
                )
            )
            with patch.object(catalog, "SOURCE", source):
                result = catalog.build()
            row = result["providers"][0]
            self.assertFalse(row["live_verified"])
            self.assertEqual(
                row["connection_status"], "unavailable_without_authorized_backend"
            )
            self.assertNotIn("synthetic-private-token", json.dumps(result))
            self.assertNotIn("synthetic-account", json.dumps(result))

    def test_unsafe_sources_rejected(self):
        for url in (
            "javascript:alert(1)",
            "https://user:pass@example.com",
            "https://example.com/?token=x",
            "http://example.com",
            "https://example.com/#fragment",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                catalog.row("x", "X", "storage", url, "cloud", "catalog_only")

    def test_unknown_inference_provider_fails_closed(self):
        with tempfile.TemporaryDirectory() as path:
            source = Path(path) / "source.json"
            source.write_text(
                json.dumps(
                    {
                        "inference_provider_matrix": [
                            {
                                "id": "unreviewed",
                                "provider": "Unknown",
                                "implementation_status": "adapter_implemented",
                            }
                        ]
                    }
                )
            )
            with patch.object(catalog, "SOURCE", source), self.assertRaises(KeyError):
                catalog.build()


if __name__ == "__main__":
    unittest.main()
