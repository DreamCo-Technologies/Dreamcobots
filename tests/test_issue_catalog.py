"""Regression tests for complete issue-catalog pagination and safe grouping."""
import unittest
from tools.build_issue_catalog import build_catalog, classify_issue, collect_issues, related_key, render_markdown

def issue(number, title, state="open", labels=None):
    return {"number": number, "title": title, "state": state,
            "html_url": f"https://github.com/DreamCo-Technologies/Dreamcobots/issues/{number}",
            "created_at": "2026-12-01T00:00:00Z", "updated_at": "2026-12-02T00:00:00Z",
            "labels": labels or []}

class IssueCatalogTests(unittest.TestCase):
    def test_collects_all_cursor_pages_and_excludes_pull_requests(self):
        def node(number, title, state="OPEN", typename="Issue"):
            return {
                "__typename": typename, "number": number, "title": title, "state": state,
                "url": f"https://github.com/DreamCo-Technologies/Dreamcobots/issues/{number}",
                "createdAt": "2026-12-01T00:00:00Z", "updatedAt": "2026-12-02T00:00:00Z",
                "labels": {"nodes": [{"name": "status:new"}], "pageInfo": {"hasNextPage": False}},
            }
        pages = {
            None: {"data": {"repository": {"issues": {
                "nodes": [node(9, "First"), node(8, "Pull request", typename="PullRequest")],
                "pageInfo": {"hasNextPage": True, "endCursor": "cursor-1"},
            }}}},
            "cursor-1": {"data": {"repository": {"issues": {
                "nodes": [node(7, "Second", state="CLOSED")],
                "pageInfo": {"hasNextPage": False, "endCursor": None},
            }}}},
        }
        requested = []
        def api(owner, name, after, first):
            requested.append((owner, name, after, first))
            return pages[after]
        result = collect_issues("DreamCo-Technologies/Dreamcobots", api_call=api, per_page=2)
        self.assertEqual([x["number"] for x in result], [9, 7])
        self.assertEqual(requested, [
            ("DreamCo-Technologies", "Dreamcobots", None, 2),
            ("DreamCo-Technologies", "Dreamcobots", "cursor-1", 2),
        ])
        self.assertEqual(result[0]["labels"], ["status:new"])
        self.assertEqual(result[1]["state"], "closed")

    def test_refuses_partial_output_when_cursor_page_fails(self):
        calls = []
        def api(owner, name, after, first):
            calls.append(after)
            if after is None:
                return {"data": {"repository": {"issues": {
                    "nodes": [{"__typename": "Issue", "number": 1, "title": "A", "state": "OPEN",
                               "labels": {"nodes": [], "pageInfo": {"hasNextPage": False}}}],
                    "pageInfo": {"hasNextPage": True, "endCursor": "cursor-1"},
                }}}}
            raise RuntimeError("simulated API failure")
        with self.assertRaisesRegex(RuntimeError, "simulated API failure"):
            collect_issues("DreamCo-Technologies/Dreamcobots", api_call=api)
        self.assertEqual(calls, [None, "cursor-1"])

    def test_refuses_silent_truncation_at_cursor_page_limit(self):
        response = {"data": {"repository": {"issues": {
            "nodes": [], "pageInfo": {"hasNextPage": True, "endCursor": "cursor-1"},
        }}}}
        with self.assertRaisesRegex(RuntimeError, "safety limit"):
            collect_issues("DreamCo-Technologies/Dreamcobots", api_call=lambda *args: response,
                           per_page=1, max_pages=1)

    def test_refuses_repeated_cursor(self):
        response = {"data": {"repository": {"issues": {
            "nodes": [], "pageInfo": {"hasNextPage": True, "endCursor": "cursor-1"},
        }}}}
        with self.assertRaisesRegex(RuntimeError, "repeated an issue cursor"):
            collect_issues("DreamCo-Technologies/Dreamcobots", api_call=lambda *args: response,
                           per_page=1, max_pages=3)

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
