import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/dreamco-division-mastery-engine.yml"


class DivisionResourceReadinessWorkflowTests(unittest.TestCase):
    def test_resource_map_is_regenerated_after_taxonomy_map(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        taxonomy = workflow.index(
            "python tools/build_division_huggingface_taxonomy_map.py --check"
        )
        regenerate = workflow.index(
            "python tools/build_division_resource_readiness_map.py\n", taxonomy
        )
        verify = workflow.index(
            "python tools/build_division_resource_readiness_map.py --check", regenerate
        )
        self.assertLess(taxonomy, regenerate)
        self.assertLess(regenerate, verify)


if __name__ == "__main__":
    unittest.main()
