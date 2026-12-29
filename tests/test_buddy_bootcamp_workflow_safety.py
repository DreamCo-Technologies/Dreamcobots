import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/buddy-bootcamp-curriculum.yml"


class BuddyBootcampWorkflowSafetyTests(unittest.TestCase):
    def test_curriculum_generation_is_read_only_and_artifact_based(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("permissions:" + chr(10) + "  contents: read", text)
        self.assertNotIn("pull-requests: write", text)
        self.assertNotIn("peter-evans/create-pull-request@", text)
        self.assertIn("actions/upload-artifact@v4", text)
        self.assertIn("Publish manual-review instructions", text)

    def test_make_test_entrypoints_install_required_dependencies_before_running(self):
        bootcamp = (ROOT / ".github/workflows/bootcamp-track-readiness.yml").read_text(
            encoding="utf-8"
        )
        reverse = (
            ROOT / ".github/workflows/reverse-engineer-clean-room.yml"
        ).read_text(encoding="utf-8")
        for source, command, requirements in (
            (bootcamp, "make test-bootcamp-tracks", ("pytest>=8,<10",)),
            (
                reverse,
                "make test-all",
                ("pytest>=8,<10", "jsonschema>=4.22,<5", "PyYAML>=6.0.2,<7"),
            ),
        ):
            install = source.index("python -m pip install")
            execute = source.index(command)
            self.assertLess(install, execute)
            install_step = source[install : source.index("\n", install)]
            for requirement in requirements:
                self.assertIn(requirement, install_step)

    def test_workflow_does_not_claim_training_or_model_promotion(self):
        text = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn(
            "No dataset downloads, training, certification, or model promotion occurred.",
            text,
        )
        self.assertIn("python tools/build_buddy_bootcamp_curriculum.py --check", text)


if __name__ == "__main__":
    unittest.main()
