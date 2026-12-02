import importlib.util
import sys
import unittest
from pathlib import Path

STAGE_DIR = Path(__file__).resolve().parents[1] / "stages/05_model_foundry"
sys.path.insert(0, str(STAGE_DIR))
spec = importlib.util.spec_from_file_location("dreamco_local_scratch_trainer", STAGE_DIR / "local_scratch_trainer.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class NativeLocalScratchTrainerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.torch, cls.nn, cls.functional, cls.Model = module._torch_components()

    def config(self):
        return {
            "model_type": "dreamco_local_llama", "vocab_size": 300,
            "hidden_size": 32, "intermediate_size": 64,
            "num_hidden_layers": 2, "num_attention_heads": 4,
            "max_position_embeddings": 16, "rope_theta": 10000.0,
        }

    def test_forward_logits_and_causal_loss(self):
        model = self.Model(self.config())
        ids = self.torch.randint(0, 300, (2, 8), dtype=self.torch.long)
        output = model(ids, ids.clone())
        self.assertEqual(tuple(output["logits"].shape), (2, 8, 300))
        self.assertTrue(self.torch.isfinite(output["loss"]).item())

    def test_context_window_is_enforced(self):
        model = self.Model(self.config())
        ids = self.torch.ones((1, 17), dtype=self.torch.long)
        with self.assertRaisesRegex(ValueError, "context window"):
            model(ids)

    def test_model_uses_tied_embedding_projection_without_duplicate_head_weights(self):
        model = self.Model(self.config())
        names = set(model.state_dict())
        self.assertIn("embed_tokens.weight", names)
        self.assertFalse(any(name.startswith("lm_head") for name in names))

    def test_local_training_module_has_no_hugging_face_imports(self):
        source = (STAGE_DIR / "local_scratch_trainer.py").read_text(encoding="utf-8")
        for forbidden in ("transformers", "huggingface_hub", "from trl", "from peft"):
            self.assertNotIn(forbidden, source)

    def test_train_weights_auto_selects_local_for_scratch(self):
        source = (STAGE_DIR / "train_weights.py").read_text(encoding="utf-8")
        self.assertIn('("local_torch" if recipe.get("mode") == "scratch" else "transformers")', source)
        self.assertIn("train_local_stage(", source)


if __name__ == "__main__":
    unittest.main()
