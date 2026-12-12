"""Regression tests for complete issue-catalog pagination and safe grouping."""
import unittest
from tools.build_issue_catalog import build_catalog, classify_issue, collect_issues, related_key, render_markdown

def issue(number, title, state="open", labels=None):
    return {"number": number, "title": title, "state": state,
            "html_url": f"https://github.com/DreamCo-Technologies/Dreamcobots/issues/{number}",
            "created_at": "2026-12-01T00:00:00Z", "updated_at": "2026-12-02T00:00:00Z",
            "labels": labels or []}

class IssueCatalogTests(unittest.TestCase):
    def test_collects_all_pages_and_excludes_pull_requests(self):
        pages = {
            1: [issue(9, "First"), {"number": 8, "title": "PR", "pull_request": {}, "labels": []}],
            2: [issue(7, "Second", state="closed")],
        }
        requested = []
        def api(path):
            requested.append(path)
            page = int(path.split("&page=")[1].split("&")[0])
            return pages.get(page, [])
        result = collect_issues("DreamCo-Technologies/Dreamcobots", api_call=api, per_page=2)
        self.assertEqual([x["number"] for x in result], [9, 7])
        self.assertEqual(len(requested), 2)

    def test_refuses_silent_truncation_at_page_limit(self):
        with self.assertRaisesRegex(RuntimeError, "safety limit"):
            collect_issues("DreamCo-Technologies/Dreamcobots", api_call=lambda _: [issue(1, "A")],
                           per_page=1, max_pages=1)

    def test_classifies_security_and_learning(self):
        self.assertEqual(classify_issue(issue(1, "Fix CodeQL security finding")), "security")
        self.assertEqual(classify_issue(issue(2, "Complete division learning paths")), "division_learning")

    def test_recurring_actions_runs_share_candidate_key(self):
        self.assertEqual(related_key("Actions run 123456 failed: Buddy Bootcamp"),
                         related_key("Actions run 987654 failed: Buddy Bootcamp"))

    def test_catalog_counts_related_records_and_omits_issue_body(self):
        catalog = build_catalog([issue(3, "Actions run 123 failed: Buddy Bootcamp"),
                                 issue(2, "Actions run 456 failed: Buddy Bootcamp"),
                                 issue(1, "Add a division curriculum")],
                                generated_at="2026-12-12T00:00:00+00:00")
        self.assertEqual(catalog["counts"]["total"], 3)
        self.assertEqual(catalog["counts"]["open"], 3)
        self.assertEqual(catalog["issues"][0]["related_issue_count"], 2)
        self.assertNotIn("body", catalog["issues"][0])
        self.assertEqual(catalog["issues"][0]["category"], "ci_workflow")

    def test_markdown_links_to_public_canonical_issue_pages(self):
        markdown = render_markdown(build_catalog([issue(42, "Fix issue catalog")],
                                                  generated_at="2026-12-12T00:00:00+00:00"))
        self.assertIn("# DreamCo GitHub issue catalog", markdown)
        self.assertIn("[#42 — Fix issue catalog](https://github.com/DreamCo-Technologies/Dreamcobots/issues/42)", markdown)
        self.assertIn("Search-engine crawling and indexing are not guaranteed", markdown)

if __name__ == "__main__":
    unittest.main()
