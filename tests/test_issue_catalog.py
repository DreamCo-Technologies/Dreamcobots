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

    def test_discovers_and_scans_every_repository_across_inventory_pages(self):
        from tools.build_issue_catalog import collect_organization_issues
        repo_pages = {
            1: [{"full_name": "DreamCo-Technologies/Alpha", "archived": False, "private": False},
                {"full_name": "DreamCo-Technologies/Beta", "archived": True, "private": False}],
            2: [],
        }
        issue_calls = []
        def repositories_api(org, page, first):
            self.assertEqual(org, "DreamCo-Technologies")
            self.assertEqual(first, 2)
            return repo_pages[page]
        def issues_api(owner, name, after, first):
            issue_calls.append((owner, name, after, first))
            return {"data": {"repository": {"issues": {
                "nodes": [{
                    "__typename": "Issue", "number": 7, "title": "Same failure",
                    "state": "OPEN", "url": f"https://github.com/{owner}/{name}/issues/7",
                    "createdAt": "2026-12-01T00:00:00Z", "updatedAt": "2026-12-02T00:00:00Z",
                    "labels": {"nodes": [], "pageInfo": {"hasNextPage": False}},
                }],
                "pageInfo": {"hasNextPage": False, "endCursor": None},
            }}}}
        rows, coverage = collect_organization_issues(
            "DreamCo-Technologies", repositories_api=repositories_api,
            issues_api=issues_api, per_page=2,
        )
        self.assertTrue(coverage["complete"])
        self.assertEqual(coverage["repositories_discovered"], 2)
        self.assertEqual(coverage["repositories_scanned"], 2)
        self.assertEqual({x["repository_full_name"] for x in rows}, {
            "DreamCo-Technologies/Alpha", "DreamCo-Technologies/Beta",
        })
        self.assertEqual(len(issue_calls), 2)
        catalog = build_catalog(rows, coverage=coverage)
        self.assertEqual(catalog["counts"]["total"], 2)
        for item in catalog["issues"]:
            self.assertEqual(item["related_issue_count"], 2)
            self.assertEqual(len(item["related_issue_urls"]), 2)

    def test_private_repositories_are_excluded_before_issue_queries_and_public_output(self):
        from tools.build_issue_catalog import collect_organization_issues
        def repositories_api(org, page, first):
            return [
                {"full_name": "DreamCo-Technologies/PublicRepo", "archived": False, "private": False},
                {"full_name": "DreamCo-Technologies/PrivateRepo", "archived": False, "private": True},
            ] if page == 1 else []
        issue_calls = []
        def issues_api(owner, name, after, first):
            issue_calls.append(name)
            return {"data": {"repository": {"issues": {
                "nodes": [{
                    "__typename": "Issue", "number": 5, "title": "Public issue",
                    "state": "OPEN", "url": f"https://github.com/{owner}/{name}/issues/5",
                    "createdAt": "2026-12-01T00:00:00Z", "updatedAt": "2026-12-02T00:00:00Z",
                    "labels": {"nodes": [], "pageInfo": {"hasNextPage": False}},
                }],
                "pageInfo": {"hasNextPage": False, "endCursor": None},
            }}}}
        rows, coverage = collect_organization_issues(
            "DreamCo-Technologies", repositories_api=repositories_api,
            issues_api=issues_api,
        )
        catalog = build_catalog(rows, coverage=coverage)
        self.assertEqual(issue_calls, ["PublicRepo"])
        self.assertEqual([row["repository_full_name"] for row in rows],
                         ["DreamCo-Technologies/PublicRepo"])
        self.assertEqual(coverage["private_repositories_excluded"], 1)
        self.assertNotIn("PrivateRepo", str(coverage))
        self.assertNotIn("PrivateRepo", str(catalog))
        self.assertTrue(coverage["complete"])

    def test_repository_visibility_metadata_is_required(self):
        from tools.build_issue_catalog import collect_organization_issues
        def repositories_api(org, page, first):
            return [{"full_name": "DreamCo-Technologies/UnknownVisibility"}] if page == 1 else []
        with self.assertRaisesRegex(RuntimeError, "omitted visibility"):
            collect_organization_issues(
                "DreamCo-Technologies", repositories_api=repositories_api,
                issues_api=lambda *args: [],
            )

    def test_organization_scan_records_repository_failures_as_incomplete(self):
        from tools.build_issue_catalog import collect_organization_issues
        def repositories_api(org, page, first):
            return [{"full_name": "DreamCo-Technologies/Visible", "archived": False, "private": False}] if page == 1 else []
        def issues_api(owner, name, after, first):
            raise RuntimeError("issues permission denied")
        rows, coverage = collect_organization_issues(
            "DreamCo-Technologies", repositories_api=repositories_api,
            issues_api=issues_api,
        )
        self.assertEqual(rows, [])
        self.assertFalse(coverage["complete"])
        self.assertEqual(coverage["repositories_failed"], 1)
        self.assertEqual(coverage["failures"][0]["repository_full_name"],
                         "DreamCo-Technologies/Visible")

    def test_organization_inventory_rejects_duplicate_repository_entries(self):
        from tools.build_issue_catalog import collect_organization_issues
        def repositories_api(org, page, first):
            if page == 1:
                return [{"full_name": "DreamCo-Technologies/Alpha", "private": False}]
            return [{"full_name": "DreamCo-Technologies/Alpha", "private": False}]
        with self.assertRaisesRegex(RuntimeError, "repeated repository"):
            collect_organization_issues(
                "DreamCo-Technologies", repositories_api=repositories_api,
                issues_api=lambda *args: [], per_page=1, max_pages=3,
            )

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
        self.assertIn("[DreamCo-Technologies/Dreamcobots #42 — Fix issue catalog](https://github.com/DreamCo-Technologies/Dreamcobots/issues/42)", markdown)
        self.assertIn("Search-engine crawling and indexing are not guaranteed", markdown)

if __name__ == "__main__":
    unittest.main()
