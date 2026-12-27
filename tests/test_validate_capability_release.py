import json
import tempfile
import unittest
from pathlib import Path

from tools.validate_capability_release import (
    ReleaseValidationError, repo_file, select_dataset_evidence, validate_grype_report, validate_sbom, validate_secret_scan,
    require_release_hmac, require_verified_attestation,
)

class ReleaseGateTests(unittest.TestCase):
    def test_clean_gitleaks_report_passes(self):
        self.assertEqual(validate_secret_scan([])["status"], "passed")

    def test_secret_findings_block(self):
        self.assertEqual(validate_secret_scan([{"RuleID":"generic-api-key"}])["status"], "blocked")

    def test_secret_scan_receipt_must_bind_exact_commit_and_tool_version(self):
        commit = "a" * 40
        receipt = {
            "schema": "dreamco.secret_scan_receipt.v1",
            "tested_commit_sha": commit,
            "tool": "gitleaks",
            "tool_version": "8.24.2",
            "findings": [],
        }
        self.assertEqual(validate_secret_scan(receipt, commit)["status"], "passed")
        receipt["tested_commit_sha"] = "b" * 40
        with self.assertRaisesRegex(ReleaseValidationError, "exact_tested_commit"):
            validate_secret_scan(receipt, commit)

    def test_clean_grype_report_passes(self):
        report = {"descriptor": {"name": "grype", "version": "0.124.0"}, "source": {"type": "sbom"}, "matches": []}
        self.assertEqual(validate_grype_report(report)["high_count"], 0)

    def test_grype_high_vulnerability_blocks(self):
        report = {"descriptor": {"name": "grype", "version": "0.124.0"}, "source": {"type": "sbom"},
                  "matches": [{"vulnerability": {"id": "CVE-TEST", "severity": "High"}}]}
        with self.assertRaisesRegex(ReleaseValidationError, "grype_high_or_critical_vulnerabilities_present"):
            validate_grype_report(report)

    def test_grype_critical_vulnerability_blocks(self):
        report = {"descriptor": {"name": "grype", "version": "0.88.0"}, "source": {"type": "sbom"},
                  "matches": [{"vulnerability": {"id": "CVE-TEST", "severity": "Critical"}}]}
        with self.assertRaisesRegex(ReleaseValidationError, "grype_high_or_critical_vulnerabilities_present"):
            validate_grype_report(report)

    def test_cyclonedx_sbom_requires_components(self):
        report={"bomFormat":"CycloneDX","specVersion":"1.6","components":[{"type":"library","name":"example","version":"1.0.0"}]}
        self.assertEqual(validate_sbom(report)["component_count"],1)

    def test_sbom_must_bind_exact_tested_commit(self):
        commit = "c" * 40
        report = {
            "bomFormat": "CycloneDX", "specVersion": "1.6",
            "metadata": {"properties": [{"name": "dreamco:tested_commit_sha", "value": commit}]},
            "components": [{"type": "library", "name": "example", "version": "1.0.0"}],
        }
        self.assertEqual(validate_sbom(report, commit)["status"], "passed")
        report["metadata"]["properties"][0]["value"] = "d" * 40
        with self.assertRaisesRegex(ReleaseValidationError, "exact_tested_commit"):
            validate_sbom(report, commit)

    def test_empty_or_wrong_sbom_blocks(self):
        with self.assertRaises(ReleaseValidationError):
            validate_sbom({"bomFormat":"CycloneDX","specVersion":"1.6","components":[]})
        with self.assertRaises(ReleaseValidationError):
            validate_sbom({"spdxVersion":"SPDX-2.3","packages":[]})


    def test_legacy_single_dataset_preserves_existing_hash_contract(self):
        digest = "a" * 64
        ids, selected, aggregate = select_dataset_evidence(
            {"dataset_id": "one"},
            [{"dataset_id": "one", "sha256": digest}],
        )
        self.assertEqual(ids, ["one"])
        self.assertEqual(selected[0]["sha256"], digest)
        self.assertEqual(aggregate, digest)

    def test_multi_dataset_provenance_is_sorted_and_aggregated(self):
        rows = [
            {"dataset_id": "b", "sha256": "b" * 64},
            {"dataset_id": "a", "sha256": "a" * 64},
        ]
        ids, selected, aggregate = select_dataset_evidence({"dataset_ids": ["b", "a"]}, rows)
        expected_rows = [{"dataset_id": "a", "sha256": "a" * 64}, {"dataset_id": "b", "sha256": "b" * 64}]
        expected = __import__("hashlib").sha256(
            json.dumps(expected_rows, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        self.assertEqual(ids, ["a", "b"])
        self.assertEqual(selected, expected_rows)
        self.assertEqual(aggregate, expected)

    def test_multi_dataset_selection_fails_closed_on_missing_or_duplicate_ids(self):
        with self.assertRaises(ReleaseValidationError):
            select_dataset_evidence({"dataset_ids": ["one", "missing"]}, [{"dataset_id": "one", "sha256": "a" * 64}])
        with self.assertRaises(ReleaseValidationError):
            select_dataset_evidence({"dataset_ids": ["one", "one"]}, [{"dataset_id": "one", "sha256": "a" * 64}])

    def test_invalid_independent_attestation_blocks_release(self):
        self.assertEqual(require_verified_attestation({"status": "verified"})["status"], "verified")
        with self.assertRaisesRegex(ReleaseValidationError, "attestation_failed"):
            require_verified_attestation({"status": "invalid"})

    def test_commercial_release_requires_hmac_key(self):
        require_release_hmac("private", None)
        require_release_hmac("commercial", "secret")
        with self.assertRaisesRegex(ReleaseValidationError, "requires_DREAMCO_RELEASE_EVIDENCE_HMAC_KEY"):
            require_release_hmac("commercial", None)

    def test_repository_artifact_paths_cannot_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"artifact.json").write_text("{}",encoding="utf-8")
            self.assertEqual(repo_file(root,"artifact.json","fixture"),root/"artifact.json")
            with self.assertRaises(ReleaseValidationError):
                repo_file(root,"../outside.json","fixture")

if __name__ == "__main__":
    unittest.main()
