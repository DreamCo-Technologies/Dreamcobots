import importlib.util
import pathlib
import unittest
try:
    import torch
except ImportError:
    torch=None
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("distillation_losses",ROOT/"stages/05_model_foundry/distillation_losses.py")
module=importlib.util.module_from_spec(spec)
if torch is not None:
    spec.loader.exec_module(module)
    class DistillationLossTests(unittest.TestCase):
        def test_identical_logits_have_zero_kl(self):
            x=torch.randn(2,4,8)
            self.assertAlmostEqual(float(module.logits_kl_loss(x,x)),0.0,places=5)
        def test_feature_loss_is_nonnegative(self):
            self.assertGreaterEqual(float(module.feature_mse_loss([torch.zeros(2,3,4)],[torch.ones(2,3,4)])),0.0)
        def test_group_advantages_center_to_zero(self):
            rewards=torch.tensor([[1.,2.,3.],[2.,2.,2.]])
            self.assertTrue(torch.allclose(module.grpo_group_advantages(rewards).mean(1),torch.zeros(2),atol=1e-6))
        def test_clipped_grpo_policy_loss_has_finite_gradients(self):
            new=torch.tensor([[[-0.2,-0.3],[-0.1,-0.4]]],requires_grad=True)
            old=torch.tensor([[[-0.25,-0.35],[-0.15,-0.45]]])
            advantages=torch.tensor([[1.0,-1.0]])
            loss=module.grpo_clipped_policy_loss(new,old,advantages)
            loss.backward()
            self.assertTrue(torch.isfinite(loss))
            self.assertTrue(torch.isfinite(new.grad).all())
else:
    class DistillationLossTests(unittest.TestCase):
        def test_torch_is_optional_for_cpu_only_foundry_suite(self):
            self.assertIsNone(torch)
if __name__=="__main__": unittest.main()
