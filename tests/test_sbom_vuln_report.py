"""Offline tests for SBOM / Grype report shaping used by four-domain ops gate."""
from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "sbom_vuln_report.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("sbom_vuln_report", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class SbomVulnReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.mod = _load_module()

    def test_count_grype_severities(self) -> None:
        report = {
            "matches": [
                {"vulnerability": {"severity": "Critical"}},
                {"vulnerability": {"severity": "High"}},
                {"vulnerability": {"severity": "High"}},
                {"vulnerability": {"severity": "Medium"}},
            ]
        }
        counts = self.mod.count_grype_severities(report)
        self.assertEqual(counts["critical"], 1)
        self.assertEqual(counts["high"], 2)
        self.assertEqual(counts["medium"], 1)

    def test_enrich_requires_cyclonedx(self) -> None:
        with self.assertRaises(SystemExit):
            self.mod.enrich_for_four_domain_gate(
                {"bomFormat": "SPDX"},
                critical_vulnerabilities=0,
                secret_scan_hits=0,
                license_scan_passed=True,
                grype_scanned=True,
            )

    def test_gate_compatible_only_when_scanned_clean(self) -> None:
        bom = self.mod.minimal_cyclonedx(commit_sha="a" * 40)
        clean = self.mod.enrich_for_four_domain_gate(
            bom,
            critical_vulnerabilities=0,
            secret_scan_hits=0,
            license_scan_passed=True,
            grype_scanned=True,
        )
        self.assertEqual(clean["bomFormat"], "CycloneDX")
        self.assertEqual(clean["critical_vulnerabilities"], 0)
        self.assertTrue(clean["dreamco_sbom_meta"]["gate_compatible"])

        dirty = self.mod.enrich_for_four_domain_gate(
            self.mod.minimal_cyclonedx(commit_sha="b" * 40),
            critical_vulnerabilities=2,
            secret_scan_hits=0,
            license_scan_passed=True,
            grype_scanned=True,
        )
        self.assertFalse(dirty["dreamco_sbom_meta"]["gate_compatible"])

    def test_missing_scan_is_not_zero(self) -> None:
        bom = self.mod.enrich_for_four_domain_gate(
            self.mod.minimal_cyclonedx(commit_sha="c" * 40),
            critical_vulnerabilities=None,
            secret_scan_hits=0,
            license_scan_passed=True,
            grype_scanned=False,
        )
        self.assertEqual(bom["critical_vulnerabilities"], -1)
        self.assertFalse(bom["dreamco_sbom_meta"]["gate_compatible"])

    def test_build_report_from_grype_file(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            grype = root / "grype.json"
            grype.write_text(
                json.dumps({"matches": [{"vulnerability": {"severity": "Critical"}}]}),
                encoding="utf-8",
            )
            report = self.mod.build_report(
                commit_sha="d" * 40,
                bom_path=None,
                grype_path=grype,
                secret_hits=0,
                license_ok=True,
                fail_on_critical=True,
            )
            self.assertEqual(report["critical_vulnerabilities"], 1)
            self.assertTrue(report["dreamco_sbom_meta"]["grype_scanned"])


if __name__ == "__main__":
    unittest.main()
