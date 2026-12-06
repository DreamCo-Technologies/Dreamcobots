import unittest
from buddy.command_core.masterbot_orchestrator import CommandCoreMasterBotOrchestrator

class CommandCoreMasterBotOrchestratorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.orchestrator=CommandCoreMasterBotOrchestrator()
    def test_commandcore_prepares_reviewable_plan(self):
        result=self.orchestrator.plan_request("research data and benchmark an AI model")
        self.assertEqual(result["orchestrator"],"CommandCore")
        self.assertIn(result["status"],{"REVIEW_REQUIRED","NO_MATCH"})
        self.assertFalse(result["dispatch_authorized"])
        self.assertFalse(result["external_actions_authorized"])
        self.assertFalse(result["training_started"])
    def test_training_preparation_does_not_launch_training(self):
        result=self.orchestrator.prepare_training("DreamAIInfra")
        self.assertEqual(result["status"],"PREPARATION_ONLY")
        self.assertFalse(result["training_execution_started"])
        self.assertFalse(result["promotion_authorized"])
        self.assertFalse(result["training_plan"]["training_job_created"])
if __name__=="__main__": unittest.main()
