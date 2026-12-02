import json
import tempfile
import unittest
from pathlib import Path

from tools.validate_capability_release import (
    ReleaseValidationError, repo_file, validate_sbom, validate_secret_scan,
)

class ReleaseGateTests(unittest.TestCase):
    def test_clean_gitleaks_report_passes(self):
        self.assertEqual(validate_secret_scan([])["status"], "passed")

    def test_secret_findings_block(self):
        self.assertEqual(validate_secret_scan([{"RuleID":"generic-api-key"}])["status"], "blocked")

    def test_cyclonedx_sbom_requires_components(self):
        report={"bomFormat":"CycloneDX","specVersion":"1.6","components":[{"type":"library","name":"example","version":"1.0.0"}]}
        self.assertEqual(validate_sbom(report)["component_count"],1)

    def test_empty_or_wrong_sbom_blocks(self):
        with self.assertRaises(ReleaseValidationError):
            validate_sbom({"bomFormat":"CycloneDX","specVersion":"1.6","components":[]})
        with self.assertRaises(ReleaseValidationError):
            validate_sbom({"spdxVersion":"SPDX-2.3","packages":[]})

    def test_repository_artifact_paths_cannot_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"artifact.json").write_text("{}",encoding="utf-8")
            self.assertEqual(repo_file(root,"artifact.json","fixture"),root/"artifact.json")
            with self.assertRaises(ReleaseValidationError):
                repo_file(root,"../outside.json","fixture")

if __name__ == "__main__":
    unittest.main()
