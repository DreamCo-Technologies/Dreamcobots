"""Security and contract tests for the public Model Foundry evidence page."""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "website" / "model-foundry.html"


class ModelFoundryPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.html = PAGE.read_text(encoding="utf-8")

    def test_links_reference_existing_authorized_workflows(self) -> None:
        self.assertIn("foundry-ticketed-weight-training.yml", self.html)
        self.assertIn("buddy-authorized-tokenizer-training.yml", self.html)
        self.assertIn("model-foundry-training-authorization.yml", self.html)
        self.assertNotIn("dreamco-approved-gpu-training.yml", self.html)

    def test_run_and_artifact_evidence_is_retrievable(self) -> None:
        self.assertIn("/actions/runs/", self.html)
        self.assertIn("/actions/artifacts/", self.html)
        self.assertIn("Download ZIP", self.html)
        self.assertIn("No downloadable artifacts", self.html)

    def test_untrusted_api_and_uploaded_report_values_use_text_nodes(self) -> None:
        self.assertIn("textContent", self.html)
        self.assertIn("replaceChildren", self.html)
        self.assertNotIn(".innerHTML", self.html)
        self.assertNotIn("run.html_url", self.html)

    def test_tokenizer_and_weight_training_are_distinguished(self) -> None:
        self.assertIn("Tokenizer training creates tokenizer artifacts only", self.html)
        self.assertIn("separate ticketed GPU workflow", self.html)


if __name__ == "__main__":
    unittest.main()
