import unittest
from types import SimpleNamespace
from stages_05_model_foundry_compat import load_authorized_holdout
from qlora_support import qlora_loading_kwargs
class QLoRAConfigTests(unittest.TestCase):
 def test_non_qlora_recipe_needs_no_quantization(self):
  fake=SimpleNamespace(cuda=SimpleNamespace(is_available=lambda:False))
  self.assertEqual(qlora_loading_kwargs({"architecture":{"adapter":"lora"}},fake),{})
 def test_qlora_fails_closed_without_cuda(self):
  fake=SimpleNamespace(cuda=SimpleNamespace(is_available=lambda:False))
  with self.assertRaisesRegex(RuntimeError,"CUDA GPU"):
   qlora_loading_kwargs({"architecture":{"adapter":"qlora"}},fake)
if __name__=="__main__":unittest.main()
