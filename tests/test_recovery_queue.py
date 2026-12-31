import unittest

from tools.recovery_queue import build_queue, render_markdown


class RecoveryQueueTests(unittest.TestCase):
    def test_builds_tasks_for_failures_issues_and_pull_requests(self):
        snapshot = {
            "repository": "DreamCo-Technologies/Dreamcobots",
            "source_commit_sha": "a" * 40,
            "source_head_sha": "b" * 40,
            "source_tree_sha": "c" * 40,
            "collected_at": "2026-12-21T00:00:00Z",
            "collection": {"branches": {"count": 3210, "complete": True}},
            "workflow_runs": [
                {
                    "id": 10,
                    "workflow_id": 5,
                    "name": "Core Health",
                    "head_branch": "main",
                    "head_sha": "abc",
                    "conclusion": "failure",
                    "html_url": "https://example.test/run/10",
                },
                {
                    "id": 11,
                    "name": "Green",
                    "head_branch": "main",
                    "conclusion": "success",
                },
            ],
            "open_issues": [
                {
                    "number": 20,
                    "title": "CI root cause",
                    "labels": ["CI-ROOT-CAUSE"],
                    "html_url": "https://example.test/issues/20",
                },
            ],
            "open_pull_requests": [
                {
                    "number": 30,
                    "title": "Fix lint",
                    "draft": True,
                    "head_branch": "fix/lint",
                    "head_sha": "def",
                    "base_branch": "main",
                    "base_sha": "abc",
                    "html_url": "https://example.test/pull/30",
                },
            ],
        }
        queue = build_queue(snapshot)
        self.assertEqual(queue["summary"]["ci_failure_occurrences_in_window"], 1)
        self.assertEqual(queue["summary"]["canonical_open_ci_incidents"], 1)
        self.assertEqual(queue["summary"]["open_issues"], 1)
        self.assertEqual(queue["summary"]["open_pull_requests"], 1)
        self.assertEqual(queue["summary"]["branch_count"], 3210)
        self.assertEqual(queue["source_commit_sha"], "a" * 40)
        self.assertEqual(queue["source_head_sha"], "b" * 40)
        self.assertEqual(queue["source_tree_sha"], "c" * 40)
        self.assertEqual(len({task["id"] for task in queue["tasks"]}), 2)
        self.assertEqual(queue["summary"]["task_count"], 2)
        self.assertFalse(queue["safety"]["mutations_performed"])
        self.assertTrue(all(task["status"] != "DONE" for task in queue["tasks"]))

    def test_repeated_failed_runs_are_occurrences_not_duplicate_incident_tasks(self):
        snapshot = {
            "repository": "a/b",
            "collection": {},
            "workflow_runs": [
                {
                    "id": 10,
                    "name": "Core Health",
                    "head_branch": "main",
                    "conclusion": "failure",
                },
                {
                    "id": 11,
                    "name": "Core Health",
                    "head_branch": "main",
                    "conclusion": "failure",
                },
            ],
            "open_issues": [
                {
                    "number": 20,
                    "title": "[CI-ROOT-CAUSE] Core Health: tests / failing step [abcdef1234567890]",
                    "labels": ["CI-ROOT-CAUSE"],
                    "html_url": "https://example.test/issues/20",
                }
            ],
            "open_pull_requests": [],
        }
        queue = build_queue(snapshot)
        self.assertEqual(queue["summary"]["ci_failure_occurrences_in_window"], 2)
        self.assertEqual(queue["summary"]["canonical_open_ci_incidents"], 1)
        self.assertEqual(
            queue["summary"]["ci_root_cause_status"], "LINKED_TO_CANONICAL_INCIDENT"
        )
        self.assertEqual(queue["summary"]["task_count"], 1)
        self.assertEqual(
            [task["source"]["issue_number"] for task in queue["tasks"]], [20]
        )
        self.assertTrue(
            queue["safety"]["workflow_run_occurrences_are_not_separate_incidents"]
        )
        self.assertTrue(queue["safety"]["ci_root_cause_engine_is_not_duplicated"])

    def test_markdown_is_an_evidence_queue_not_a_success_report(self):
        queue = build_queue(
            {
                "repository": "a/b",
                "collection": {},
                "workflow_runs": [
                    {
                        "id": 1,
                        "name": "CI",
                        "head_branch": "main",
                        "conclusion": "failure",
                    }
                ],
                "open_issues": [],
                "open_pull_requests": [],
            }
        )
        rendered = render_markdown(queue)
        self.assertEqual(queue["summary"]["ci_root_cause_status"], "NEEDS_ROOT_CAUSE")
        self.assertIn("NEEDS_ROOT_CAUSE", str(queue))
        self.assertIn("triage artifact", rendered)
        self.assertIn("CI occurrences in window: 1", rendered)


if __name__ == "__main__":
    unittest.main()
