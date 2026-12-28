"""Offline contracts for public Actions recovery metadata."""

import json
import tempfile
import unittest
from pathlib import Path

from scripts.dreamco_recovery_failures import (
    PageBudget,
    collect_failure_inventory,
    collect_jobs,
    discover_public_org_repositories,
    discover_repositories,
    public_run,
    read_pages,
    state_of,
)

REPO = "DreamCo-Technologies/Dreamcobots"
PRIVATE = "DreamCo-Technologies/dreamco-private"
EXTRA = "DreamCo-Technologies/dreamco-extra"
SHA = "a" * 40


class FakeAPI:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def get(self, path):
        self.calls.append(path)
        value = self.responses[path]
        if isinstance(value, Exception):
            raise value
        return value


def run_row(run_id, conclusion, *, status="completed", attempt=2):
    return {
        "id": run_id,
        "workflow_id": 9,
        "name": "Fleet Runtime",
        "status": status,
        "conclusion": conclusion,
        "run_attempt": attempt,
        "head_sha": SHA,
        "pull_requests": [{"number": 42, "head": {"sha": SHA}}],
        "display_title": "PRIVATE_FIXTURE_SENTINEL",
        "logs_url": "https://invalid.example/PRIVATE_FIXTURE_SENTINEL",
    }


def write_fixture(root):
    root = Path(root)
    (root / "config").mkdir()
    (root / "recovery").mkdir()
    (root / "config/specialist-repository-catalog.json").write_text(
        json.dumps(
            {
                "schema": "dreamco.specialist_repository_catalog.v1",
                "repositories": [
                    {"repository": PRIVATE},
                    {"repository": EXTRA},
                    {"repository": "OtherOrg/unrelated"},
                    {"repository": REPO.lower()},
                ],
            }
        )
    )
    (root / "config/specialist-repository-registry.json").write_text(
        json.dumps(
            {
                "schema": "dreamco.specialist_repository_registry.v1",
                "specialist_repositories": [{"repository": "dreamco-extra"}],
            }
        )
    )
    (root / "recovery/root_cause_repair_register.json").write_text(
        json.dumps(
            {
                "schema": "dreamco.root_cause_repair_register.v1",
                "authoritative_repository": REPO,
                "confirmed_root_causes": [
                    {
                        "id": "RC-20128-001",
                        "family": "runtime_regression",
                        "evidence": {
                            "workflow_run_id": 11,
                            "job_id": 111,
                            "observed_head_sha": SHA,
                        },
                        "status": "IMPLEMENTED_NOT_YET_RETESTED",
                        "finding": "PRIVATE_FIXTURE_SENTINEL",
                        "repair": ["PRIVATE_FIXTURE_SENTINEL"],
                        "repair_commits": ["b" * 40],
                    },
                    {
                        "id": "RC-20128-002",
                        "family": "different_sha",
                        "evidence": {
                            "workflow_run_id": 11,
                            "job_id": 111,
                            "observed_head_sha": "c" * 40,
                        },
                        "status": "IMPLEMENTED_NOT_YET_RETESTED",
                    },
                    {
                        "id": "RC-42-001",
                        "family": "unlinked_pr_evidence",
                        "evidence": {"pull_request": 42},
                        "status": "PLANNED",
                    },
                ],
            }
        )
    )


class RecoveryFailuresTests(unittest.TestCase):
    def test_explicit_status_taxonomy(self):
        for row, expected in [
            (run_row(1, "action_required"), "manual_action_required"),
            (run_row(1, "failure"), "failed"),
            (run_row(1, "timed_out"), "failed"),
            (run_row(1, "cancelled"), "non_passing"),
            (run_row(1, "neutral"), "non_passing"),
            (run_row(1, None, status="in_progress"), "pending"),
            (run_row(1, "success"), "passed"),
            (run_row(1, ["bad"]), "unknown"),
            (run_row(1, "success", status=[]), "unknown"),
        ]:
            with self.subTest(expected=expected):
                self.assertEqual(state_of(row)[2], expected)

    def test_page_limit_retains_observed_rows_and_exposes_incomplete_total(self):
        path = "/repos/owner/repo/actions/runs"
        api = FakeAPI(
            {
                f"{path}?per_page=100&page=1": {
                    "total_count": 101,
                    "workflow_runs": [run_row(i, "failure") for i in range(1, 101)],
                }
            }
        )
        rows, coverage = read_pages(api, path, "workflow_runs", max_pages=1)
        self.assertEqual(len(rows), 100)
        self.assertEqual(coverage["state"], "partial")
        self.assertEqual(coverage["reported_total"], 101)
        self.assertEqual(coverage["next_page"], 2)
        self.assertEqual(coverage["reason"], "page_limit")

    def test_api_failure_is_unknown_not_zero_or_raw_provider_error(self):
        path = "/repos/owner/repo/actions/runs"
        api = FakeAPI(
            {f"{path}?per_page=100&page=1": RuntimeError("PRIVATE_FIXTURE_SENTINEL")}
        )
        rows, coverage = read_pages(api, path, "workflow_runs", max_pages=1)
        self.assertEqual(rows, [])
        self.assertEqual(coverage["state"], "unavailable")
        self.assertIsNone(coverage["observed_count"])
        self.assertIsNone(coverage["reported_total"])
        self.assertNotIn("PRIVATE_FIXTURE_SENTINEL", json.dumps(coverage))

    def test_catalog_scope_deduplicates_and_ignores_unrelated_owner(self):
        with tempfile.TemporaryDirectory() as root:
            write_fixture(root)
            repos, errors = discover_repositories([REPO], root)
        self.assertEqual(set(repos), {REPO, PRIVATE, EXTRA})
        self.assertEqual(errors, [])

    def test_public_org_discovery_adds_verified_org_names_only(self):
        api = FakeAPI(
            {
                "/orgs/DreamCo-Technologies/repos?type=public&per_page=100&page=1": [
                    {"full_name": EXTRA, "private": False, "visibility": "public"},
                    {
                        "full_name": "OtherOrg/unrelated",
                        "private": False,
                        "visibility": "public",
                    },
                ]
            }
        )
        names, state = discover_public_org_repositories(api, [REPO])
        self.assertEqual(set(names), {REPO, EXTRA})
        self.assertEqual(state, "inconsistent_response")

    def test_projection_exact_jobs_causes_and_private_visibility(self):
        with tempfile.TemporaryDirectory() as root:
            write_fixture(root)
            observation = {
                REPO: {
                    "metadata": {"private": False, "visibility": "public"},
                    "runs": [
                        run_row(11, "failure"),
                        run_row(12, "action_required"),
                        run_row(13, None, status="queued"),
                        run_row(14, "success"),
                    ],
                    "pulls": [{"number": 42, "head": {"sha": SHA}}],
                    "run_coverage": {
                        "state": "complete",
                        "observed_count": 4,
                        "reported_total": 4,
                    },
                }
            }
            api = FakeAPI(
                {
                    "/orgs/DreamCo-Technologies/repos?type=public&per_page=100&page=1": [
                        {"full_name": EXTRA, "private": False, "visibility": "public"}
                    ],
                    f"/repos/{PRIVATE}": {
                        "private": True,
                        "visibility": "private",
                        "description": "PRIVATE_FIXTURE_SENTINEL",
                    },
                    f"/repos/{EXTRA}": {"private": False, "visibility": "public"},
                    f"/repos/{EXTRA}/actions/runs?per_page=100&page=1": {
                        "total_count": 0,
                        "workflow_runs": [],
                    },
                    f"/repos/{REPO}/actions/runs/11/attempts/2/jobs?per_page=100&page=1": {
                        "total_count": 2,
                        "jobs": [
                            {
                                "id": 111,
                                "run_id": 11,
                                "run_attempt": 2,
                                "head_sha": SHA,
                                "name": "Tests",
                                "status": "completed",
                                "conclusion": "failure",
                                "steps": ["PRIVATE_FIXTURE_SENTINEL"],
                            },
                            {
                                "id": 112,
                                "name": "Other",
                                "status": "completed",
                                "conclusion": "success",
                            },
                        ],
                    },
                    f"/repos/{REPO}/actions/runs/12/attempts/2/jobs?per_page=100&page=1": {
                        "total_count": 0,
                        "jobs": [],
                    },
                }
            )
            report = collect_failure_inventory(
                api, [REPO], root, observations=observation, max_job_pages=4
            )
        self.assertEqual(report["repository_count"], 3)
        self.assertFalse(report["coverage_complete"])
        self.assertEqual(
            report["observed_run_counts"],
            {
                "failed": 1,
                "manual_action_required": 1,
                "non_passing": 0,
                "pending": 1,
                "unknown": 0,
                "passed": 1,
            },
        )
        repo = next(
            item for item in report["repositories"] if item["repository"] == REPO
        )
        self.assertEqual(len(repo["workflows"]), 1)
        self.assertEqual(
            repo["workflows"][0]["observed_counts"]["manual_action_required"], 1
        )
        failed = next(item for item in repo["runs"] if item["run_id"] == 11)
        manual = next(item for item in repo["runs"] if item["run_id"] == 12)
        self.assertEqual(failed["matching_open_prs"], [42])
        self.assertEqual(failed["run_associated_prs"], [42])
        self.assertEqual(failed["head_sha"], SHA)
        self.assertEqual(failed["run_attempt"], 2)
        self.assertEqual(failed["job_counts"], {"failed": 1, "passed": 1})
        self.assertEqual(failed["jobs"][0]["job_id"], 111)
        self.assertEqual(len(failed["root_cause_evidence"]), 1)
        self.assertEqual(
            failed["jobs"][0]["root_cause_evidence"][0]["remediation_owner_pr"], 20128
        )
        self.assertEqual(manual["classification"], "manual_action_required")
        self.assertEqual(manual["job_coverage"]["observed_count"], 0)
        self.assertFalse(any("/actions/" in p and PRIVATE in p for p in api.calls))
        self.assertNotIn("PRIVATE_FIXTURE_SENTINEL", json.dumps(report))
        self.assertFalse(report["safety"]["mutations_performed"])
        self.assertFalse(report["safety"]["merge_ready_inferred"])
        self.assertEqual(len(report["registered_root_causes"]), 3)

    def test_budget_exhaustion_never_fabricates_job_count(self):
        row = public_run(REPO, run_row(11, "failure"), [], [])
        api = FakeAPI({})
        collect_jobs(api, row, PageBudget(0), max_pages=1)
        self.assertEqual(api.calls, [])
        self.assertEqual(row["job_coverage"]["reason"], "job_page_budget")
        self.assertIsNone(row["job_coverage"]["observed_count"])
        self.assertIsNone(row["job_counts"])

    def test_job_identity_conflict_fails_closed(self):
        row = public_run(REPO, run_row(11, "failure"), [], [])
        api = FakeAPI(
            {
                f"/repos/{REPO}/actions/runs/11/attempts/2/jobs?per_page=100&page=1": {
                    "total_count": 1,
                    "jobs": [{"id": 99, "run_id": 999, "run_attempt": 2}],
                }
            }
        )
        collect_jobs(api, row, PageBudget(1), max_pages=1)
        self.assertEqual(row["job_coverage"]["reason"], "job_identity_conflict")
        self.assertIsNone(row["job_counts"])
        self.assertEqual(row["jobs"], [])

    def test_scoped_workflow_pr_contracts_cannot_collect_or_publish(self):
        source = Path(".github/workflows/buddy-repository-recovery.yml").read_text()
        offline, inventory = source.split("  inventory:", 1)
        self.assertIn("pull_request:", offline)
        self.assertIn("contents: read", offline)
        self.assertIn("persist-credentials: false", offline)
        self.assertIn("tests.test_dreamco_recovery_failures", offline)
        self.assertIn("tests/repository-recovery-failures.test.mjs", offline)
        self.assertNotIn("secrets.", offline)
        self.assertNotIn("pull-requests: write", offline)
        self.assertIn("if: github.event_name != 'pull_request'", inventory)
        self.assertIn("needs: offline-contracts", inventory)
        self.assertIn("secrets.BUDDY_RECOVERY_TOKEN", inventory)
        self.assertIn("peter-evans/create-pull-request", inventory)

    def test_credential_like_public_metadata_labels_are_not_copied(self):
        source = run_row(11, "failure")
        source["name"] = "Bearer PRIVATE_FIXTURE_SENTINEL"
        result = public_run(REPO, source, [], [])
        self.assertIsNone(result["workflow_name"])
        self.assertNotIn("PRIVATE_FIXTURE_SENTINEL", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
