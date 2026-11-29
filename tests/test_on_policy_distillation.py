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
    from types import SimpleNamespace
    class FakeModel(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.projection=torch.nn.Linear(8,8)
        def generate(self,input_ids,attention_mask,**kwargs):
            rows=[]
            for index in range(input_ids.shape[0]):
                rows.append([3,4] if index%2==0 else [5,6])
            completion=torch.tensor(rows,device=input_ids.device)
            sequences=torch.cat([input_ids,completion],dim=1)
            scores=tuple(torch.randn(input_ids.shape[0],8,device=input_ids.device) for _ in range(completion.shape[1]))
            return SimpleNamespace(sequences=sequences,scores=scores)
        def forward(self,input_ids,attention_mask):
            encoded=torch.nn.functional.one_hot(input_ids,num_classes=8).float()
            return SimpleNamespace(logits=self.projection(encoded))
    class FakeBatch(dict):
        def to(self,device):
            return FakeBatch({key:value.to(device) for key,value in self.items()})
    class FakeTokenizer:
        pad_token_id=0
        eos_token_id=0
        def __call__(self,prompts,**kwargs):
            ids=torch.tensor([[1,2] for _ in prompts])
            return FakeBatch({"input_ids":ids,"attention_mask":torch.ones_like(ids)})
        def batch_decode(self,tokens,skip_special_tokens=True):
            return ["good" if index%2==0 else "bad" for index in range(len(tokens))]
    class OnPolicyDistillationTests(unittest.TestCase):
        def test_optimizer_step_requires_run_ticket_and_teacher_rights(self):
            with self.assertRaises(PermissionError):
                module.train_on_policy_step(student=None,teacher=None,tokenizer=None,prompts=[],reward_fn=None,optimizer=None,authorization_reference="",teacher_rights_evidence_id="")
        def test_student_rollout_executes_grpo_optimizer_step(self):
            student=FakeModel()
            teacher=FakeModel()
            optimizer=torch.optim.Adam(student.parameters(),lr=1e-3)
            before=student.projection.weight.detach().clone()
            result=module.train_on_policy_step(
                student=student,teacher=teacher,tokenizer=FakeTokenizer(),
                prompts=["first","second"],
                reward_fn=lambda prompt,response: 1.0 if response=="good" else 0.0,
                optimizer=optimizer,authorization_reference="APPROVED-RUN-1",
                teacher_rights_evidence_id="TEACHER-RIGHTS-1",
                group_size=2,max_new_tokens=2,
            )
            self.assertTrue(result["optimizer_step_completed"])
            self.assertTrue(torch.isfinite(result["kl_loss"]))
            self.assertFalse(torch.equal(before,student.projection.weight.detach()))
else:
    class OnPolicyDistillationTests(unittest.TestCase):
        def test_torch_is_optional_for_cpu_only_foundry_suite(self):
            self.assertIsNone(torch)
if __name__=="__main__": unittest.main()
