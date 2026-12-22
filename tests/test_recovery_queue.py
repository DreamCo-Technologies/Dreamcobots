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
                {"id": 10, "workflow_id": 5, "name": "Core Health", "head_branch": "main", "head_sha": "abc", "conclusion": "failure", "html_url": "https://example.test/run/10"},
                {"id": 11, "name": "Green", "head_branch": "main", "conclusion": "success"},
            ],
            "open_issues": [
                {"number": 20, "title": "CI root cause", "labels": ["CI-ROOT-CAUSE"], "html_url": "https://example.test/issues/20"},
            ],
            "open_pull_requests": [
                {"number": 30, "title": "Fix lint", "draft": True, "head_branch": "fix/lint", "head_sha": "def", "base_branch": "main", "base_sha": "abc", "html_url": "https://example.test/pull/30"},
            ],
        }
        queue = build_queue(snapshot)
        self.assertEqual(queue["summary"]["ci_failures"], 1)
        self.assertEqual(queue["summary"]["open_issues"], 1)
        self.assertEqual(queue["summary"]["open_pull_requests"], 1)
        self.assertEqual(queue["summary"]["branch_count"], 3210)
        self.assertEqual(queue["source_commit_sha"], "a" * 40)
        self.assertEqual(queue["source_head_sha"], "b" * 40)
        self.assertEqual(queue["source_tree_sha"], "c" * 40)
        self.assertEqual(len({task["id"] for task in queue["tasks"]}), 3)
        self.assertFalse(queue["safety"]["mutations_performed"])
        self.assertTrue(all(task["status"] != "DONE" for task in queue["tasks"]))

    def test_markdown_is_an_evidence_queue_not_a_success_report(self):
        queue = build_queue({
            "repository": "a/b",
            "collection": {},
            "workflow_runs": [{"id": 1, "name": "CI", "head_branch": "main", "conclusion": "failure"}],
            "open_issues": [],
            "open_pull_requests": [],
        })
        rendered = render_markdown(queue)
        self.assertIn("NEEDS_ROOT_CAUSE", str(queue))
        self.assertIn("triage artifact", rendered)
        self.assertIn("CI failures: 1", rendered)


if __name__ == "__main__":
    unittest.main()
