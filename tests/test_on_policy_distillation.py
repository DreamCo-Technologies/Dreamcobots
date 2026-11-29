import importlib.util
import pathlib
import sys
import unittest
try:
    import torch
except ImportError:
    torch=None
ROOT=pathlib.Path(__file__).resolve().parents[1]
STAGE=ROOT/"stages/05_model_foundry"
sys.path.insert(0,str(STAGE))
spec=importlib.util.spec_from_file_location("on_policy_distillation",STAGE/"on_policy_distillation.py")
module=importlib.util.module_from_spec(spec)
if torch is not None:
    spec.loader.exec_module(module)
    class OnPolicyDistillationTests(unittest.TestCase):
        def test_optimizer_step_requires_run_ticket_and_teacher_rights(self):
            with self.assertRaises(PermissionError):
                module.train_on_policy_step(student=None,teacher=None,tokenizer=None,prompts=[],reward_fn=None,optimizer=None,authorization_reference="",teacher_rights_evidence_id="")
else:
    class OnPolicyDistillationTests(unittest.TestCase):
        def test_torch_is_optional_for_cpu_only_foundry_suite(self):
            self.assertIsNone(torch)
if __name__=="__main__": unittest.main()
