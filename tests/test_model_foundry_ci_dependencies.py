from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ModelFoundryCIDependencyTests(unittest.TestCase):
    def test_certification_declares_required_pinned_dependencies(self):
        requirements = (ROOT / "requirements/ci-model-foundry.txt").read_text(encoding="utf-8")
        self.assertIn("numpy==2.5.5", requirements)
        self.assertIn("cryptography==51.0.1", requirements)
        self.assertIn("PyYAML==6.0.3", requirements)

    def test_full_system_certification_installs_dependencies_before_tests(self):
        workflow = (ROOT / ".github/workflows/full-system-certification.yml").read_text(encoding="utf-8")
        install = workflow.index("pip install --disable-pip-version-check -r requirements/ci-model-foundry.txt")
        test = workflow.index("python3 -m unittest")
        self.assertLess(install, test)
        self.assertIn("tests.test_foundry_training_pipeline", workflow)
        self.assertIn("tests.test_buddy_private_holdout_benchmark", workflow)


if __name__ == "__main__":
    unittest.main()
