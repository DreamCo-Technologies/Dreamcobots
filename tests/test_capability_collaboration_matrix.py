import importlib.util,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; PATH=ROOT/"stages/02_curriculum/capability_matrix.py"
SPEC=importlib.util.spec_from_file_location("dreamco_capability_matrix",PATH)
matrix=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(matrix)
class CapabilityMatrixTests(unittest.TestCase):
 def test_default_matrix_has_all_layers_and_human_approval(self):
  value=matrix.default_capability_matrix(); self.assertEqual(matrix.validate_capability_matrix(value),[])
  self.assertTrue(value["human_approval_required"])
  self.assertEqual({x["task_layer"] for x in value["layers"]},{"cognitive_analytical","physical_precision","judgment_empathy","joint_workflow"})
 def test_missing_layer_rejected(self):
  value=matrix.default_capability_matrix(); value["layers"].pop()
  self.assertIn("capability_matrix_requires_exactly_four_layers",matrix.validate_capability_matrix(value))
 def test_robot_cannot_replace_human_judgment(self):
  value=matrix.default_capability_matrix(); value["layers"][2]["primary_executor"]="robots"
  self.assertTrue(any("primary_executor" in x for x in matrix.validate_capability_matrix(value)))
 def test_human_approval_cannot_be_disabled(self):
  value=matrix.default_capability_matrix(); value["human_approval_required"]=False
  self.assertIn("capability_matrix_human_approval_must_be_required",matrix.validate_capability_matrix(value))
if __name__=="__main__": unittest.main()
