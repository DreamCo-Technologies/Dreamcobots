from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/fleet-runtime-truth.yml"


class FleetRuntimeTruthWorkflowTests(unittest.TestCase):
    def test_engineering_catalog_is_generated_before_all_pages_link_audits(self):
        source = WORKFLOW.read_text(encoding="utf-8")
        generator = "python3 tools/build_engineering_scan_catalog.py"
        self.assertIn(generator, source)
        self.assertLess(source.index(generator), source.index("python3 tools/check_website_links.py --all"))
        self.assertIn("tests/test_fleet_runtime_truth_workflow.py", source)

    def test_full_audit_refreshes_public_catalog_in_both_checkouts(self):
        source = WORKFLOW.read_text(encoding="utf-8")
        self.assertGreaterEqual(source.count("python3 tools/build_engineering_scan_catalog.py"), 3)


if __name__ == "__main__":
    unittest.main()
