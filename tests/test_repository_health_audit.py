import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from tools import repository_health_audit as audit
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


class _Page:
    def __init__(self, rows, link=""):
        self.rows = rows
        self.headers = {"Link": link}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps(self.rows).encode()


def _rows(start, end):
    return [
        {
            "number": number,
            "title": f"Fixture PR {number}",
            "draft": number % 2 == 0,
            "html_url": f"https://github.com/dreamco/fixture/pull/{number}",
            "head": {"sha": "a" * 40},
        }
        for number in range(start, end)
    ]


class PaginationTests(unittest.TestCase):
    def _run(self, pages):
        with (
            patch.object(audit, "TOKEN", "fixture-only"),
            patch.object(audit, "REPO", "dreamco/fixture"),
            patch.object(audit.urllib.request, "urlopen", side_effect=pages) as fetch,
        ):
            result = audit.github_open_prs()
            urls = [call.args[0].full_url for call in fetch.call_args_list]
        return result, urls

    def test_numeric_repository_link_is_not_followed_but_all_pages_are_read(self):
        result, urls = self._run(
            [
                _Page(
                    _rows(1, 101),
                    '<https://api.github.com/repositories/123/pulls?page=2>; rel="next"',
                ),
                _Page(_rows(101, 120)),
            ]
        )
        self.assertEqual(result["coverage"], "complete")
        self.assertEqual(result["count"], 119)
        self.assertEqual(result["draft_count"], 59)
        self.assertEqual(result["pages_fetched"], 2)
        self.assertFalse(result["truncated"])
        self.assertTrue(
            all(
                url.startswith("https://api.github.com/repos/dreamco/fixture/pulls?")
                for url in urls
            )
        )
        self.assertTrue(urls[-1].endswith("page=2"))

    def test_full_page_without_link_requires_another_page(self):
        result, urls = self._run([_Page(_rows(1, 101)), _Page([])])
        self.assertEqual(result["coverage"], "complete")
        self.assertEqual(result["count"], 100)
        self.assertEqual(len(urls), 2)

    def test_untrusted_link_never_receives_credentials(self):
        result, urls = self._run(
            [
                _Page(_rows(1, 3), '<https://unknown.invalid/steal>; rel="next"'),
                _Page(_rows(3, 4)),
            ]
        )
        self.assertEqual(result["count"], 3)
        self.assertTrue(
            all("api.github.com/repos/dreamco/fixture/" in url for url in urls)
        )

    def test_midscan_rate_limit_preserves_observed_minimum(self):
        result, _ = self._run(
            [
                _Page(_rows(1, 101)),
                HTTPError("https://api.github.com", 403, "rate limited", {}, None),
            ]
        )
        self.assertEqual(result["coverage"], "partial")
        self.assertEqual(result["count"], 100)
        self.assertTrue(result["truncated"])
        self.assertIn("HTTP 403", result["reason"])

    def test_duplicate_pages_are_not_claimed_complete(self):
        result, _ = self._run([_Page(_rows(1, 101)), _Page(_rows(100, 120))])
        self.assertEqual(result["coverage"], "partial")
        self.assertEqual(result["count"], 119)
        self.assertEqual(result["pages_fetched"], 2)
        self.assertEqual(
            [row["number"] for row in result["items"]], list(range(1, 120))
        )
        self.assertTrue(result["truncated"])
        self.assertIn("duplicate PR rows", result["reason"])

    def test_duplicate_within_first_page_is_partial_and_keeps_first_observation(self):
        rows = _rows(1, 3)
        duplicate = dict(rows[0], title="Later conflicting observation")
        result, urls = self._run([_Page([rows[0], duplicate, rows[1]])])
        self.assertEqual(result["coverage"], "partial")
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["items"][0]["title"], rows[0]["title"])
        self.assertEqual(len(urls), 1)
        self.assertTrue(result["truncated"])

    def test_initial_failure_unavailable(self):
        result, _ = self._run(
            [HTTPError("https://api.github.com", 429, "rate limited", {}, None)]
        )
        self.assertFalse(result["available"])
        self.assertEqual(result["coverage"], "unavailable")

    def test_invalid_row_is_not_silently_dropped(self):
        result, _ = self._run([_Page(_rows(1, 101)), _Page([{"number": 101}])])
        self.assertEqual(result["coverage"], "partial")
        self.assertEqual(result["count"], 100)


if __name__ == "__main__":
    unittest.main()
