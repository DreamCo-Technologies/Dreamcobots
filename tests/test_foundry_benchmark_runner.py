import importlib.util
import pathlib
import sys
import unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
STAGE=ROOT/"stages/05_model_foundry"
sys.path.insert(0,str(STAGE))
spec=importlib.util.spec_from_file_location("benchmark_runner",STAGE/"benchmark_runner.py")
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
class BenchmarkRunnerTests(unittest.TestCase):
    def test_normalization_is_case_and_whitespace_stable(self):
        self.assertEqual(module.normalize("  HELLO\n world "), "hello world")
    def test_teacher_student_metrics_use_same_expected_answer_contract(self):
        rows=[{"task_id":"1","prompt":"hello","expected_answer":"hello"},{"task_id":"2","prompt":"world","expected_answer":"world"}]
        result=module.evaluate(lambda prompt,model_path: prompt.upper(), "fixture", rows)
        self.assertEqual(result["examples"],2)
        self.assertEqual(result["exact_match"],1.0)
        self.assertEqual(result["answer_contains"],1.0)
        self.assertEqual(len(result["outputs"]),2)
if __name__=="__main__": unittest.main()
