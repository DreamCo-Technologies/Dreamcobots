"""Regression tests for paginated issue coverage, evidence extraction, and private-data redaction."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.build_issue_catalog import (
    build_catalog,
    classify_issue,
    collect_issues,
    priority,
    related_key,
    render_markdown,
    write_catalog,
)


def issue(
    number,
    title,
    state="open",
    labels=None,
    body="",
    repository="DreamCo-Technologies/Dreamcobots",
    visibility="public",
):
    return {
        "number": number,
        "title": title,
        "body": body,
        "state": state,
        "html_url": f"https://github.com/{repository}/issues/{number}",
        "created_at": "2026-12-01T00:00:00Z",
        "updated_at": "2026-12-02T00:00:00Z",
        "labels": labels or [],
        "repository_full_name": repository,
        "repository_visibility": visibility,
    }


class IssueCatalogTests(unittest.TestCase):
    def test_collects_all_cursor_pages_and_excludes_pull_requests(self):
        def node(number, title, state="OPEN", typename="Issue"):
            return {
                "__typename": typename,
                "number": number,
                "title": title,
                "body": "",
                "state": state,
                "url": f"https://github.com/DreamCo-Technologies/Dreamcobots/issues/{number}",
                "createdAt": "2026-12-01T00:00:00Z",
                "updatedAt": "2026-12-02T00:00:00Z",
                "labels": {
                    "nodes": [{"name": "status:new"}],
                    "pageInfo": {"hasNextPage": False},
                },
            }

        pages = {
            None: {
                "data": {
                    "repository": {
                        "issues": {
                            "nodes": [
                                node(9, "First"),
                                node(8, "Pull request", typename="PullRequest"),
                            ],
                            "pageInfo": {"hasNextPage": True, "endCursor": "cursor-1"},
                        }
                    }
                }
            },
            "cursor-1": {
                "data": {
                    "repository": {
                        "issues": {
                            "nodes": [node(7, "Second", state="CLOSED")],
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                        }
                    }
                }
            },
        }
        requested = []

        def api(owner, name, after, first):
            requested.append((owner, name, after, first))
            return pages[after]

        result = collect_issues(
            "DreamCo-Technologies/Dreamcobots", api_call=api, per_page=2
        )
        self.assertEqual([x["number"] for x in result], [9, 7])
        self.assertEqual(
            requested,
            [
                ("DreamCo-Technologies", "Dreamcobots", None, 2),
                ("DreamCo-Technologies", "Dreamcobots", "cursor-1", 2),
            ],
        )
        self.assertEqual(result[0]["labels"], ["status:new"])
        self.assertEqual(result[1]["state"], "closed")

    def test_refuses_partial_output_when_cursor_page_fails(self):
        calls = []

        def api(owner, name, after, first):
            calls.append(after)
            if after is None:
                return {
                    "data": {
                        "repository": {
                            "issues": {
                                "nodes": [
                                    {
                                        "__typename": "Issue",
                                        "number": 1,
                                        "title": "A",
                                        "state": "OPEN",
                                        "labels": {
                                            "nodes": [],
                                            "pageInfo": {"hasNextPage": False},
                                        },
                                    }
                                ],
                                "pageInfo": {
                                    "hasNextPage": True,
                                    "endCursor": "cursor-1",
                                },
                            }
                        }
                    }
                }
            raise RuntimeError("simulated API failure")

        with self.assertRaisesRegex(RuntimeError, "simulated API failure"):
            collect_issues("DreamCo-Technologies/Dreamcobots", api_call=api)
        self.assertEqual(calls, [None, "cursor-1"])

    def test_refuses_silent_truncation_at_cursor_page_limit(self):
        response = {
            "data": {
                "repository": {
                    "issues": {
                        "nodes": [],
                        "pageInfo": {"hasNextPage": True, "endCursor": "cursor-1"},
                    }
                }
            }
        }
        with self.assertRaisesRegex(RuntimeError, "safety limit"):
            collect_issues(
                "DreamCo-Technologies/Dreamcobots",
                api_call=lambda *args: response,
                per_page=1,
                max_pages=1,
            )

    def test_refuses_repeated_cursor(self):
        response = {
            "data": {
                "repository": {
                    "issues": {
                        "nodes": [],
                        "pageInfo": {"hasNextPage": True, "endCursor": "cursor-1"},
                    }
                }
            }
        }
        with self.assertRaisesRegex(RuntimeError, "repeated an issue cursor"):
            collect_issues(
                "DreamCo-Technologies/Dreamcobots",
                api_call=lambda *args: response,
                per_page=1,
                max_pages=3,
            )

    def test_discovers_all_repositories_but_publishes_only_public_issue_records(self):
        from tools.build_issue_catalog import collect_organization_issues

        repo_pages = {
            1: [
                {
                    "full_name": "DreamCo-Technologies/Alpha",
                    "archived": False,
                    "visibility": "public",
                },
                {
                    "full_name": "DreamCo-Technologies/PrivateRepo",
                    "archived": True,
                    "visibility": "private",
                },
            ],
            2: [],
        }
        issue_calls = []

        def repositories_api(org, page, first):
            self.assertEqual(org, "DreamCo-Technologies")
            self.assertEqual(first, 2)
            return repo_pages[page]

        def issues_api(owner, name, after, first):
            issue_calls.append((owner, name, after, first))
            title = (
                "Public issue"
                if name == "Alpha"
                else "Private issue title must never publish"
            )
            return {
                "data": {
                    "repository": {
                        "issues": {
                            "nodes": [
                                {
                                    "__typename": "Issue",
                                    "number": 7,
                                    "title": title,
                                    "body": "private body marker",
                                    "state": "OPEN",
                                    "url": f"https://github.com/{owner}/{name}/issues/7",
                                    "createdAt": "2026-12-01T00:00:00Z",
                                    "updatedAt": "2026-12-02T00:00:00Z",
                                    "labels": {
                                        "nodes": [],
                                        "pageInfo": {"hasNextPage": False},
                                    },
                                }
                            ],
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                        }
                    }
                }
            }

        rows, coverage = collect_organization_issues(
            "DreamCo-Technologies",
            repositories_api=repositories_api,
            issues_api=issues_api,
            per_page=2,
        )
        self.assertTrue(coverage["organization_scan_complete"])
        self.assertTrue(coverage["public_catalog_complete"])
        self.assertEqual(coverage["repositories_discovered"], 2)
        self.assertEqual(coverage["repositories_scanned"], 2)
        self.assertEqual(coverage["private_repositories_discovered"], 1)
        self.assertEqual(coverage["private_repositories_scanned"], 1)
        self.assertEqual(len(rows), 2)
        self.assertEqual(len(issue_calls), 2)

        catalog = build_catalog(rows, coverage=coverage)
        serialized = json.dumps(catalog)
        self.assertEqual(catalog["counts"]["total"], 1)
        self.assertEqual(catalog["issues"][0]["title"], "Public issue")
        self.assertNotIn("PrivateRepo", serialized)
        self.assertNotIn("Private issue title must never publish", serialized)
        self.assertNotIn("private body marker", serialized)
        self.assertEqual(catalog["coverage"]["private_repositories_redacted"], 1)
        self.assertFalse(catalog["coverage"]["private_details_persisted"])
        self.assertFalse(catalog["coverage"]["complete"])
        self.assertTrue(catalog["coverage"]["public_catalog_complete"])
        self.assertEqual(catalog["issues"][0]["related_issue_count"], 1)
        markdown = render_markdown(catalog)
        self.assertNotIn("PrivateRepo", markdown)
        self.assertNotIn("Private issue title must never publish", markdown)

    def test_private_repository_failures_are_aggregated_without_identifiers(self):
        from tools.build_issue_catalog import collect_organization_issues

        def repositories_api(org, page, first):
            if page == 1:
                return [
                    {
                        "full_name": "DreamCo-Technologies/PublicRepo",
                        "visibility": "public",
                    },
                    {
                        "full_name": "DreamCo-Technologies/SecretRepo",
                        "visibility": "private",
                    },
                ]
            return []

        def issues_api(owner, name, after, first):
            if name == "SecretRepo":
                raise RuntimeError("private repo secret issue scan failed")
            return {
                "data": {
                    "repository": {
                        "issues": {
                            "nodes": [
                                {
                                    "__typename": "Issue",
                                    "number": 1,
                                    "title": "Public issue",
                                    "state": "OPEN",
                                    "url": f"https://github.com/{owner}/{name}/issues/1",
                                    "labels": {
                                        "nodes": [],
                                        "pageInfo": {"hasNextPage": False},
                                    },
                                }
                            ],
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                        }
                    }
                }
            }

        rows, coverage = collect_organization_issues(
            "DreamCo-Technologies",
            repositories_api=repositories_api,
            issues_api=issues_api,
            per_page=2,
        )
        catalog = build_catalog(rows, coverage=coverage)
        serialized = json.dumps(catalog) + render_markdown(catalog)
        self.assertNotIn("SecretRepo", serialized)
        self.assertNotIn("private repo secret issue scan failed", serialized)
        self.assertEqual(catalog["coverage"]["private_scan_failures"], 1)
        self.assertFalse(catalog["coverage"]["organization_scan_complete"])
        self.assertTrue(catalog["coverage"]["public_catalog_complete"])

    def test_public_only_fallback_never_claims_private_coverage_complete(self):
        from tools.build_issue_catalog import collect_organization_issues

        def repositories_api(org, page, first):
            if page == 1:
                return [
                    {
                        "full_name": "DreamCo-Technologies/PublicRepo",
                        "archived": False,
                        "visibility": "public",
                    }
                ]
            return []

        def issues_api(owner, name, after, first):
            return {
                "data": {
                    "repository": {
                        "issues": {
                            "nodes": [
                                {
                                    "__typename": "Issue",
                                    "number": 11,
                                    "title": "Public CI issue",
                                    "body": "",
                                    "state": "OPEN",
                                    "url": f"https://github.com/{owner}/{name}/issues/11",
                                    "createdAt": "2026-12-01T00:00:00Z",
                                    "updatedAt": "2026-12-02T00:00:00Z",
                                    "labels": {
                                        "nodes": [],
                                        "pageInfo": {"hasNextPage": False},
                                    },
                                }
                            ],
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                        }
                    }
                }
            }

        with patch.dict(
            "os.environ", {"ISSUE_CATALOG_PRIVATE_COVERAGE_VERIFIED": "false"}
        ):
            rows, coverage = collect_organization_issues(
                "DreamCo-Technologies",
                repositories_api=repositories_api,
                issues_api=issues_api,
            )

        catalog = build_catalog(rows, coverage=coverage)
        self.assertTrue(catalog["coverage"]["public_catalog_complete"])
        self.assertFalse(catalog["coverage"]["organization_scan_complete"])
        self.assertFalse(catalog["coverage"]["private_coverage_verified"])
        self.assertEqual(
            catalog["coverage"]["private_repositories_redacted"], "unverified"
        )
        self.assertFalse(catalog["coverage"]["private_details_persisted"])
        self.assertFalse(catalog["coverage"]["complete"])
        self.assertIn("coverage verified = false", render_markdown(catalog))

    def test_public_only_fallback_queries_public_repository_inventory(self):
        from types import SimpleNamespace

        from tools.build_issue_catalog import gh_repositories_api

        with (
            patch.dict(
                "os.environ", {"ISSUE_CATALOG_PRIVATE_COVERAGE_VERIFIED": "false"}
            ),
            patch(
                "tools.build_issue_catalog.subprocess.run",
                return_value=SimpleNamespace(returncode=0, stdout="[]", stderr=""),
            ) as run,
        ):
            gh_repositories_api("DreamCo-Technologies", 1, 100)

        endpoint = run.call_args.args[0][2]
        self.assertIn("type=public", endpoint)

    def test_unknown_visibility_fails_closed(self):
        from tools.build_issue_catalog import collect_organization_issues

        with self.assertRaisesRegex(
            RuntimeError, "visibility is missing or unsupported"
        ):
            collect_organization_issues(
                "DreamCo-Technologies",
                repositories_api=lambda *args: (
                    [
                        {
                            "full_name": "DreamCo-Technologies/Unknown",
                            "visibility": "unknown",
                        }
                    ]
                    if args[1] == 1
                    else []
                ),
                issues_api=lambda *args: [],
            )

    def test_organization_scan_records_repository_failures_as_incomplete(self):
        from tools.build_issue_catalog import collect_organization_issues

        def repositories_api(org, page, first):
            return (
                [
                    {
                        "full_name": "DreamCo-Technologies/Visible",
                        "archived": False,
                        "visibility": "public",
                    }
                ]
                if page == 1
                else []
            )

        def issues_api(owner, name, after, first):
            raise RuntimeError("issues permission denied")

        rows, coverage = collect_organization_issues(
            "DreamCo-Technologies",
            repositories_api=repositories_api,
            issues_api=issues_api,
        )
        self.assertEqual(rows, [])
        self.assertFalse(coverage["organization_scan_complete"])
        self.assertFalse(coverage["public_catalog_complete"])
        self.assertEqual(coverage["repositories_failed"], 1)
        self.assertEqual(
            coverage["public_failures"][0]["repository_full_name"],
            "DreamCo-Technologies/Visible",
        )

    def test_organization_inventory_rejects_duplicate_repository_entries(self):
        from tools.build_issue_catalog import collect_organization_issues

        def repositories_api(org, page, first):
            if page == 1:
                return [
                    {"full_name": "DreamCo-Technologies/Alpha", "visibility": "public"}
                ]
            return [{"full_name": "DreamCo-Technologies/Alpha", "visibility": "public"}]

        with self.assertRaisesRegex(RuntimeError, "repeated repository"):
            collect_organization_issues(
                "DreamCo-Technologies",
                repositories_api=repositories_api,
                issues_api=lambda *args: [],
                per_page=1,
                max_pages=3,
            )

    def test_priority_respects_all_explicit_p0_p3_labels(self):
        for level in ("p0", "p1", "p2", "p3"):
            self.assertEqual(
                priority(
                    issue(10, "Generic issue", labels=[f"priority:{level}"]), "other"
                ),
                level.upper(),
            )

    def test_classifies_security_and_learning(self):
        self.assertEqual(
            classify_issue(issue(1, "Fix CodeQL security finding")), "security"
        )
        self.assertEqual(
            classify_issue(issue(2, "Complete division learning paths")),
            "division_learning",
        )

    def test_recurring_actions_runs_share_candidate_key(self):
        self.assertEqual(
            related_key("Actions run 123456 failed: Buddy Bootcamp"),
            related_key("Actions run 987654 failed: Buddy Bootcamp"),
        )

    def test_catalog_extracts_exact_evidence_and_explicit_triage_labels(self):
        body = (
            "Failed run https://github.com/DreamCo-Technologies/Dreamcobots/actions/runs/123456789; "
            "commit: cf2698042a1d1b06f01fee1e982d9a615497732d; "
            "file tools/build_issue_catalog.py; PR #19397"
        )
        row = issue(
            3,
            "Missing dependency in CI",
            labels=[
                "priority:p1",
                "root-cause:dependency",
                "subsystem:foundry",
                "division:DreamLoans",
                "failure:missing_dependency",
            ],
            body=body,
        )
        item = build_catalog([row], generated_at="2026-12-12T00:00:00+00:00")["issues"][
            0
        ]
        self.assertEqual(item["priority"], "P1")
        self.assertEqual(item["root_cause_family"], "dependency")
        self.assertEqual(item["affected_subsystem"], "foundry")
        self.assertEqual(item["affected_division"], "DreamLoans")
        self.assertEqual(item["failure_type"], "missing_dependency")
        self.assertEqual(item["evidence"]["workflow_run_ids"], ["123456789"])
        self.assertIn(
            "cf2698042a1d1b06f01fee1e982d9a615497732d", item["evidence"]["commit_shas"]
        )
        self.assertIn("tools/build_issue_catalog.py", item["evidence"]["file_paths"])
        self.assertIn(
            "https://github.com/DreamCo-Technologies/Dreamcobots/pull/19397",
            item["related_prs"],
        )
        self.assertFalse(item["root_cause_verified"])
        self.assertEqual(item["related_group_basis"], "normalized_title_only_candidate")

    def test_catalog_counts_related_records_and_omits_issue_body(self):
        catalog = build_catalog(
            [
                issue(3, "Actions run 123 failed: Buddy Bootcamp"),
                issue(2, "Actions run 456 failed: Buddy Bootcamp"),
                issue(1, "Add a division curriculum"),
            ],
            generated_at="2026-12-12T00:00:00+00:00",
        )
        self.assertEqual(catalog["counts"]["total"], 3)
        self.assertEqual(catalog["counts"]["open"], 3)
        self.assertEqual(catalog["issues"][0]["related_issue_count"], 2)
        self.assertNotIn("body", catalog["issues"][0])
        self.assertEqual(catalog["issues"][0]["category"], "ci_workflow")

    def test_large_recurring_failure_group_stores_each_member_once(self):
        # Reproduce the size of the real scheduled scan without network calls.
        total = 19181
        rows = [
            issue(i, f"Actions run {100000 + i} failed: Buddy CI")
            for i in range(1, total + 1)
        ]
        catalog = build_catalog(rows, generated_at="2026-12-12T00:00:00+00:00")
        self.assertEqual(catalog["schema"], "dreamco.github_issue_catalog.v3")
        self.assertEqual(catalog["counts"]["total"], total)
        groups = catalog["related_issue_groups"]
        self.assertEqual(len(groups), 1)
        members = next(iter(groups.values()))
        self.assertEqual(len(members), total)
        self.assertEqual(
            {member["number"] for member in members}, set(range(1, total + 1))
        )
        self.assertTrue(
            all(
                x["related_issue_count"] == total
                and "related_issue_urls" not in x
                and "related_issue_numbers" not in x
                for x in catalog["issues"]
            )
        )
        size = len(json.dumps(catalog, separators=(",", ":")).encode("utf-8"))
        self.assertLess(size, 30 * 1024 * 1024)

    def test_oversize_catalog_preserves_existing_files(self):
        catalog = build_catalog([issue(1, "Public issue")])
        with tempfile.TemporaryDirectory() as directory:
            json_path = Path(directory) / "catalog.json"
            md_path = Path(directory) / "catalog.md"
            json_path.write_text("previous", encoding="utf-8")
            md_path.write_text("previous", encoding="utf-8")
            with (
                patch("tools.build_issue_catalog.MAX_PUBLISH_BYTES", 10),
                self.assertRaisesRegex(
                    RuntimeError, "exceeds safe Git publication size"
                ),
            ):
                write_catalog(catalog, json_path, md_path)
            self.assertEqual(json_path.read_text(encoding="utf-8"), "previous")
            self.assertEqual(md_path.read_text(encoding="utf-8"), "previous")

    def test_group_members_preserve_cross_repository_identity(self):
        rows = [
            issue(7, "Same title", repository="DreamCo-Technologies/A"),
            issue(7, "Same title", repository="DreamCo-Technologies/B"),
            issue(
                7,
                "Same title",
                repository="DreamCo-Technologies/Private",
                visibility="private",
            ),
        ]
        catalog = build_catalog(rows)
        members = next(iter(catalog["related_issue_groups"].values()))
        self.assertEqual(
            members,
            [
                {"repository_full_name": "DreamCo-Technologies/A", "number": 7},
                {"repository_full_name": "DreamCo-Technologies/B", "number": 7},
            ],
        )
        self.assertNotIn("DreamCo-Technologies/Private", json.dumps(catalog))

    def test_markdown_links_to_public_canonical_issue_pages_and_discloses_redaction(
        self,
    ):
        markdown = render_markdown(
            build_catalog(
                [issue(42, "Fix issue catalog")],
                generated_at="2026-12-12T00:00:00+00:00",
            )
        )
        self.assertIn("# DreamCo public GitHub issue catalog", markdown)
        self.assertIn(
            "[DreamCo-Technologies/Dreamcobots #42 — Fix issue catalog](https://github.com/DreamCo-Technologies/Dreamcobots/issues/42)",
            markdown,
        )
        self.assertIn(
            "Search-engine crawling and indexing are not guaranteed", markdown
        )
        self.assertIn("Private repository names", markdown)

    def test_machine_readable_catalog_is_artifact_only(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/issue-catalog.yml").read_text(
            encoding="utf-8"
        )
        ignored = (root / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("/reports/issue-catalog.json", ignored)
        upload, publication = workflow.split(
            "      - name: Publish catalog updates as a reviewable pull request", 1
        )
        self.assertIn("uses: actions/upload-artifact@v4", upload)
        self.assertIn("path: reports/issue-catalog.json", upload)
        self.assertIn("if-no-files-found: error", upload)
        staged_paths = publication.split("add-paths: |", 1)[1]
        self.assertNotIn("reports/issue-catalog.json", staged_paths)
        self.assertIn("docs/ISSUE_CATALOG.md", staged_paths)


if __name__ == "__main__":
    unittest.main()
