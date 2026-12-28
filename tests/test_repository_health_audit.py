import json
import unittest
from pathlib import Path

from tools.repository_health_audit import (
    is_dedicated_generated_json,
    is_redirect_stub,
    should_check_page_controls,
)


class RedirectCompatibilityPageTests(unittest.TestCase):
    def test_meta_refresh_stub_delegates_to_destination(self):
        html = '<html><head><meta http-equiv="refresh" content="0; url=website/page.html"></head><body><a href="website/page.html">Open</a></body></html>'
        self.assertTrue(is_redirect_stub(html))

    def test_javascript_redirect_stub_delegates_to_destination(self):
        self.assertTrue(
            is_redirect_stub(
                "<script>window.location.replace('website/page.html')</script>"
            )
        )

    def test_generated_pages_index_uses_its_dedicated_validator(self):
        self.assertTrue(
            is_dedicated_generated_json("website/data/pages-connection-index.json")
        )
        self.assertFalse(is_dedicated_generated_json("website/data/other.json"))

    def test_root_redirect_compatibility_page_is_not_a_served_page(self):
        html = '<html><head><meta http-equiv="refresh" content="0; url=website/page.html"></head></html>'
        self.assertFalse(should_check_page_controls("missing-original-bots.html", html))

    def test_real_website_page_requires_shared_controls(self):
        html = "<html><body><main><h1>Page</h1></main></body></html>"
        self.assertTrue(should_check_page_controls("website/page.html", html))

    def test_website_redirect_does_not_require_shared_controls(self):
        html = '<html><head><meta http-equiv="refresh" content="0; url=buddy.html"></head></html>'
        self.assertFalse(should_check_page_controls("website/index.html", html))

    def test_institute_standalone_app_uses_its_own_accessible_navigation(self):
        html = '<header><nav aria-label="Institute navigation"></nav></header><main></main><footer></footer>'
        self.assertFalse(
            should_check_page_controls("website/dreamco-institute.html", html)
        )

    def test_institute_exemption_fails_closed_if_custom_navigation_is_removed(self):
        html = "<main><h1>Institute</h1></main>"
        self.assertTrue(
            should_check_page_controls("website/dreamco-institute.html", html)
        )

    def test_real_page_is_not_misclassified_as_redirect_stub(self):
        html = '<html><body><nav><a href="home.html">Home</a></nav><main><h1>Page</h1></main></body></html>'
        self.assertFalse(is_redirect_stub(html))


class RepositoryHealthDiscoveryTests(unittest.TestCase):
    def test_audit_is_discoverable_and_has_focused_verification(self):
        root = Path(__file__).resolve().parents[1]
        readme = (root / "README.md").read_text(encoding="utf-8")
        goals = (root / "website/goals.html").read_text(encoding="utf-8")
        dashboard = root / "website/goals-build-status.html"
        self.assertTrue(dashboard.is_file())
        self.assertIn("(website/goals-build-status.html)", readme)
        self.assertIn('href="goals-build-status.html"', goals)
        self.assertIn("repository-health-results/reports", readme)
        registry = root / "config/repository-goals.json"
        self.assertTrue(registry.is_file())
        self.assertIn("(config/repository-goals.json)", readme)
        self.assertIn("Missing or stale reports are unavailable", readme)

        policy = json.loads(
            (root / "config/change-impact-test-policy.json").read_text(encoding="utf-8")
        )
        owned_mappings = [
            row
            for row in policy["focused_test_mappings"]
            if "tools/repository_health_audit.py" in row["sources"]
        ]
        self.assertEqual(len(owned_mappings), 1)
        self.assertIn(
            "tests/test_repository_health_audit.py", owned_mappings[0]["tests"]
        )


if __name__ == "__main__":
    unittest.main()
