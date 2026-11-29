import unittest
try:
 import torch
except ImportError: torch=None
from stages_05_model_foundry_compat import load_authorized_holdout
class AdvancedObjectiveTests(unittest.TestCase):
 @unittest.skipIf(torch is None,"torch not installed")
 def test_logit_distillation_loss_is_finite(self):
  from stages_05_model_foundry.advanced_objectives import logit_distillation_loss
  s=torch.randn(2,4,20,requires_grad=True); t=torch.randn(2,4,20)
  loss=logit_distillation_loss(s,t); self.assertTrue(torch.isfinite(loss)); loss.backward(); self.assertIsNotNone(s.grad)
 @unittest.skipIf(torch is None,"torch not installed")
 def test_grpo_advantages_are_group_normalized(self):
  from stages_05_model_foundry.advanced_objectives import group_relative_advantages
  a=group_relative_advantages([1,3,2,2],["x","x","y","y"])
  self.assertAlmostEqual(float(a[0]),-1.0,places=4); self.assertAlmostEqual(float(a[1]),1.0,places=4)
if __name__=="__main__": unittest.main()
