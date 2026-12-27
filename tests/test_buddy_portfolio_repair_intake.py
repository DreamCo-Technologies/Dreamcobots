import unittest
from pathlib import Path

from buddy.bootcamp.portfolio_repair_intake import build_learning_requests


def queue():
    return {
        "schema": "dreamco.buddy.portfolio_bootcamp_queue.v1",
        "tasks": [
            {
                "task_id": "portfolio-dreamco-demo-issue-12-quality",
                "repository": "DreamCo-Technologies/demo-repository",
                "source_url": "https://github.com/DreamCo-Technologies/demo-repository/issues/12",
                "source_title": "Add integration test coverage",
                "failure_family": "quality",
                "severity": "sev2",
                "priority": "P2",
                "training_eligible": False,
                "rights_status": "REVIEW_REQUIRED",
            }
        ],
    }


class PortfolioRepairIntakeTests(unittest.TestCase):
    def test_portfolio_findings_route_to_existing_bootcamp_bridge_without_execution(
        self,
    ):
        report = build_learning_requests(queue())
        self.assertEqual(report["request_count"], 1)
        packet = report["requests"][0]
        self.assertEqual(packet["schema"], "dreamco.learning_execution_request.v1")
        self.assertEqual(packet["status"], "awaiting_user_approval")
        self.assertEqual(packet["execution_mode"], "sandbox")
        self.assertTrue(packet["portfolio_source"]["source_url"].endswith("/issues/12"))
        self.assertFalse(packet["training_started"])
        self.assertFalse(packet["execution_started"])
        self.assertEqual(packet["allowed_tools"], [])
        self.assertEqual(
            packet["portfolio_source"]["repair_execution_status"], "DIAGNOSIS_PLAN_ONLY"
        )
        self.assertFalse(report["weights_trained"])

    def test_portfolio_learning_queue_cannot_self_authorize_training(self):
        payload = queue()
        payload["tasks"][0]["training_eligible"] = True
        with self.assertRaisesRegex(ValueError, "cannot self-authorize training"):
            build_learning_requests(payload)

    def test_portfolio_learning_request_requires_source_link_and_unique_task_id(self):
        payload = queue()
        payload["tasks"][0]["source_url"] = "file:///etc/passwd"
        with self.assertRaisesRegex(ValueError, "GitHub HTTPS URL"):
            build_learning_requests(payload)
        payload = queue()
        payload["tasks"].append(dict(payload["tasks"][0]))
        with self.assertRaisesRegex(ValueError, "unique"):
            build_learning_requests(payload)

    def test_daily_workflow_sets_repo_root_and_gates_dependent_steps(self):
        workflow = Path(
            ".github/workflows/buddy-trusted-daily-distillation.yml"
        ).read_text(encoding="utf-8")
        self.assertIn(
            """    env:
      PYTHONPATH: ${{ github.workspace }}
    steps:""",
            workflow,
        )
        self.assertIn("&& steps.metadata_scan.outcome == 'success'", workflow)
        self.assertIn("&& steps.source_scan.outcome == 'success'", workflow)
        self.assertIn("&& steps.package_builder_full.outcome == 'success'", workflow)


if __name__ == "__main__":
    unittest.main()
