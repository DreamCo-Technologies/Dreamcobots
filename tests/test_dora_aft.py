from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys
import types

import torch
from torch import nn

from training_college.college_2_supervised_peft.dora_aft import (
    AFTBatchCollator,
    DoRAAFTStrategy,
    DoRALinear,
    PEFTDoRABackend,
    frozen_base_fingerprint,
    _tensor_sha256,
    iter_dora_layers,
)
from training_college.core import (
    TrainingContractError, VerifiedDatasetSplit, VerifiedDataSplitBinding, certify_strategy,
)
from training_college.college_0_statistical.ngram_markov import NGramMarkovStrategy

TOKENIZER_SHA = "a" * 64


def record(record_id="r1", dataset_id="train-v1", split_id="train-split-v1", ids=None):
    ids = ids or [1, 2, 3, 4, 5, 6]
    return {
        "record_id": record_id,
        "dataset_id": dataset_id,
        "split_id": split_id,
        "tokenizer_sha256": TOKENIZER_SHA,
        "input_ids": ids,
        "attention_mask": [1] * len(ids),
        "role_spans": [
            {"start": 0, "end": 1, "role": "system"},
            {"start": 1, "end": 3, "role": "user"},
            {"start": 3, "end": 4, "role": "assistant_header"},
            {"start": 4, "end": len(ids), "role": "assistant"},
        ],
        "text": "red blue green",
    }


class TinyCausalLM(nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = nn.Embedding(32, 8)
        self.proj = nn.Linear(8, 8)
        self.lm_head = nn.Linear(8, 32)

    def forward(self, *, input_ids, attention_mask):
        hidden = torch.tanh(self.proj(self.embedding(input_ids)))
        return SimpleNamespace(logits=self.lm_head(hidden))


def make_binding(training_dataset="train-v1", training_split="train-split-v1", holdout_dataset="holdout-v1", holdout_split="sealed-holdout-v1"):
    training = VerifiedDatasetSplit(
        dataset_id=training_dataset, manifest_sha256="1" * 64,
        split_id=training_split, loader_split_id=training_split,
        data_plane="licensed_training", license_id="PUBLIC-DOMAIN",
        rights_verified=True, provenance_verified=True, split_hash_verified=True,
        rights_receipt_sha256="2" * 64, provenance_receipt_sha256="3" * 64,
        split_receipt_sha256="4" * 64, holdout=False, training_approved=True,
    )
    holdout = VerifiedDatasetSplit(
        dataset_id=holdout_dataset, manifest_sha256="5" * 64,
        split_id=holdout_split, loader_split_id=holdout_split,
        data_plane="evaluation_only_holdout", license_id="PUBLIC-DOMAIN",
        rights_verified=True, provenance_verified=True, split_hash_verified=True,
        rights_receipt_sha256="6" * 64, provenance_receipt_sha256="7" * 64,
        split_receipt_sha256="8" * 64, holdout=True, training_approved=False,
    )
    return VerifiedDataSplitBinding(training=training, private_holdout=holdout)


def strategy(seed=17, tokenizer_sha=TOKENIZER_SHA, revision="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", bind=True, scheduler_factory=None):
    torch.manual_seed(seed)
    model = TinyCausalLM()
    trainer = DoRAAFTStrategy(
        model=model,
        tokenizer_sha256=tokenizer_sha,
        base_model_id="dreamco/tiny-causal-test",
        base_model_revision=revision,
        target_modules=("proj", "lm_head"),
        rank=2,
        alpha=4.0,
        learning_rate=0.02,
        scheduler_factory=scheduler_factory,
    )
    if bind:
        trainer.bind_verified_data_binding(make_binding(), training_record_ids=("r1",), holdout_record_ids=("h1",))
    return trainer


class DoRAAFTTests(unittest.TestCase):
    def test_tensor_fingerprint_streams_exact_view_bytes(self):
        base = torch.arange(40, dtype=torch.float32)
        contiguous_offset_view = base[7:23]
        self.assertTrue(contiguous_offset_view.is_contiguous())
        self.assertGreater(contiguous_offset_view.storage_offset(), 0)
        self.assertEqual(
            _tensor_sha256(contiguous_offset_view),
            _tensor_sha256(contiguous_offset_view.clone()),
        )
        scalar_buffer = torch.tensor(3.0)
        self.assertEqual(_tensor_sha256(scalar_buffer), _tensor_sha256(scalar_buffer.clone()))
        non_contiguous_view = base.reshape(8, 5)[:, 1:4]
        self.assertEqual(
            _tensor_sha256(non_contiguous_view),
            _tensor_sha256(non_contiguous_view.clone()),
        )

    def test_dora_initialization_preserves_base_output_and_freezes_base(self):
        torch.manual_seed(5)
        base = nn.Linear(5, 4)
        sample = torch.randn(3, 5)
        expected = base(sample).detach()
        layer = DoRALinear(base, rank=2, alpha=4.0)
        self.assertTrue(torch.allclose(layer(sample), expected, atol=1e-6, rtol=1e-6))
        self.assertFalse(layer.base_layer.weight.requires_grad)
        self.assertFalse(layer.base_layer.bias.requires_grad)
        self.assertTrue(layer.lora_A.requires_grad)
        self.assertTrue(layer.lora_B.requires_grad)
        self.assertTrue(layer.magnitude.requires_grad)

    def test_training_requires_verified_data_binding_and_exact_training_split(self):
        unbound = strategy(bind=False)
        with self.assertRaisesRegex(
            TrainingContractError,
            "verified dataset binding and record-set binding",
        ):
            unbound.train_step(unbound.prepare_data([record()]))
        wrong = strategy()
        wrong_row = record("wrong", dataset_id="other-training", split_id="other-split")
        with self.assertRaisesRegex(TrainingContractError, "not bound to its verified dataset split"):
            wrong.train_step(wrong.prepare_data([wrong_row]))

    def test_batches_reject_record_ids_outside_verified_split_receipts(self):
        trainer = strategy()
        forged_train = trainer.prepare_data([record("not-in-verified-training-set")])
        with self.assertRaisesRegex(TrainingContractError, "outside its verified record-set receipt"):
            trainer.train_step(forged_train)
        forged_holdout = [record("not-in-verified-holdout-set", dataset_id="holdout-v1", split_id="sealed-holdout-v1")]
        with self.assertRaisesRegex(TrainingContractError, "outside its verified record-set receipt"):
            trainer.evaluate(forged_holdout, suite_id="dora-aft-v1", split_id="sealed-holdout-v1")

    def test_checkpoint_export_requires_verified_data_binding(self):
        unbound = strategy(bind=False)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(TrainingContractError, "checkpoint export requires a verified dataset binding"):
                unbound.export_checkpoint(Path(directory) / "unbound.pt")

    def test_dora_updates_real_adapter_parameters_and_keeps_base_frozen(self):
        trainer = strategy()
        before = [parameter.detach().clone() for parameter in trainer.adapter_parameters]
        base_hash = trainer.base_fingerprint
        stats = trainer.train_step(trainer.prepare_data([record()]))
        after = trainer.adapter_parameters
        self.assertGreater(stats["adapter_parameters_updated"], 0)
        self.assertGreater(stats["tokens_processed"], 0)
        self.assertTrue(any(not torch.equal(old, new.detach()) for old, new in zip(before, after)))
        self.assertEqual(frozen_base_fingerprint(trainer.model), base_hash)
        self.assertTrue(all(not p.requires_grad for name, p in trainer.model.named_parameters() if ".base_layer." in name))

    def test_dora_a_and_b_parameters_update_after_warm_start(self):
        trainer = strategy()
        layers = dict(iter_dora_layers(trainer.model))
        first = trainer.train_step(trainer.prepare_data([record()]))
        self.assertGreater(first["adapter_parameters_updated"], 0)
        before_a = {name: layer.lora_A.detach().clone() for name, layer in layers.items()}
        trainer.train_step(trainer.prepare_data([record()]))
        self.assertTrue(any(not torch.equal(before_a[name], layer.lora_A.detach()) for name, layer in layers.items()))

    def test_aft_rejects_duplicate_record_ids(self):
        with self.assertRaisesRegex(TrainingContractError, "record IDs must be unique"):
            AFTBatchCollator(tokenizer_sha256=TOKENIZER_SHA, pad_token_id=0)([record("same"), record("same", dataset_id="train-v2")])

    def test_aft_labels_only_assistant_role_spans_and_attention_is_separate(self):
        batch = AFTBatchCollator(tokenizer_sha256=TOKENIZER_SHA, pad_token_id=0)([record()])
        self.assertEqual(batch["attention_mask"].tolist(), [[1, 1, 1, 1, 1, 1]])
        self.assertEqual(batch["labels"].tolist(), [[-100, -100, -100, -100, 5, 6]])
        self.assertEqual(batch["input_ids"].tolist(), [[1, 2, 3, 4, 5, 6]])

    def test_aft_padding_is_attention_masked_and_label_masked(self):
        long_row = record("long", ids=[1, 2, 3, 4, 5, 6])
        short_row = record("short", ids=[1, 2, 3, 4, 5])
        short_row["role_spans"][-1] = {"start": 4, "end": 5, "role": "assistant"}
        batch = AFTBatchCollator(tokenizer_sha256=TOKENIZER_SHA, pad_token_id=0)([long_row, short_row])
        self.assertEqual(batch["attention_mask"][1].tolist(), [1, 1, 1, 1, 1, 0])
        self.assertEqual(batch["labels"][1].tolist(), [-100, -100, -100, -100, 5, -100])

    def test_role_spans_must_cover_every_token_without_overlap_or_gap(self):
        row = record()
        row["role_spans"] = [
            {"start": 0, "end": 2, "role": "user"},
            {"start": 3, "end": 6, "role": "assistant"},
        ]
        with self.assertRaisesRegex(TrainingContractError, "contiguous"):
            AFTBatchCollator(tokenizer_sha256=TOKENIZER_SHA, pad_token_id=0)([row])

    def test_tokenizer_fingerprint_mismatch_fails_closed(self):
        row = record()
        row["tokenizer_sha256"] = "b" * 64
        with self.assertRaisesRegex(TrainingContractError, "tokenizer fingerprint mismatch"):
            AFTBatchCollator(tokenizer_sha256=TOKENIZER_SHA, pad_token_id=0)([row])

    def test_assistant_header_is_not_supervised(self):
        row = record()
        row["role_spans"] = [
            {"start": 0, "end": 1, "role": "user"},
            {"start": 1, "end": 3, "role": "assistant_header"},
            {"start": 3, "end": 6, "role": "assistant"},
        ]
        batch = AFTBatchCollator(tokenizer_sha256=TOKENIZER_SHA, pad_token_id=0)([row])
        self.assertEqual(batch["labels"].tolist(), [[-100, -100, -100, 4, 5, 6]])

    def test_all_masked_or_no_assistant_examples_are_rejected(self):
        row = record()
        row["role_spans"][-1] = {"start": 4, "end": 6, "role": "tool"}
        with self.assertRaisesRegex(TrainingContractError, "assistant target"):
            AFTBatchCollator(tokenizer_sha256=TOKENIZER_SHA, pad_token_id=0)([row])

    def test_packed_sequences_have_block_diagonal_causal_attention(self):
        first = record("first")
        second = record("second", dataset_id="train-v2", split_id="train-split-v2")
        batch = AFTBatchCollator(tokenizer_sha256=TOKENIZER_SHA, pad_token_id=0, packed_sequences=True)([first, second])
        mask = batch["causal_attention_mask"][0, 0]
        self.assertTrue(mask[0, 0])
        self.assertFalse(mask[0, 1])
        self.assertFalse(mask[6, 5])
        self.assertTrue(mask[6, 6])
        self.assertFalse(mask[6, 7])
        self.assertFalse(mask[11, 0])
        self.assertEqual(batch["position_ids"].tolist(), [[0, 1, 2, 3, 4, 5, 0, 1, 2, 3, 4, 5]])

    def test_packed_training_fails_closed_when_model_backend_lacks_position_ids(self):
        trainer = strategy(bind=False)
        trainer.collator = AFTBatchCollator(tokenizer_sha256=TOKENIZER_SHA, pad_token_id=0, packed_sequences=True)
        trainer.bind_verified_data_binding(make_binding(), training_record_ids=("p1", "p2"), holdout_record_ids=("h1",))
        batch = trainer.prepare_data([record("p1"), record("p2", dataset_id="train-v1", split_id="train-split-v1")])
        with self.assertRaisesRegex(TrainingContractError, "packed AFT requires a model backend"):
            trainer.train_step(batch)

    def test_train_and_holdout_evaluation_use_assistant_token_perplexity(self):
        trainer = strategy()
        batch = trainer.prepare_data([record()])
        stats = trainer.train_step(batch)
        metric = trainer.evaluate(
            [record("h1", dataset_id="holdout-v1", split_id="sealed-holdout-v1")],
            suite_id="dora-aft-v1", split_id="sealed-holdout-v1",
        )
        self.assertGreater(stats["loss"], 0.0)
        self.assertEqual(metric.metric_name, "perplexity")
        self.assertGreater(metric.value, 0.0)
        self.assertGreater(trainer.last_eval_loss, 0.0)
        self.assertEqual(metric.direction, "minimize")
        self.assertEqual(metric.sample_count, 2)

    def test_end_to_end_certification_compares_dora_to_college_zero_markov(self):
        binding = make_binding("training-dora-v1", "train-dora-v1", "private-dora-v1", "sealed-dora-v1")
        train = [record("train-1", "training-dora-v1", "train-dora-v1"),
                 record("train-2", "training-dora-v1", "train-dora-v1")]
        holdout_rows = [record("holdout-1", "private-dora-v1", "sealed-dora-v1")]
        for row in train + holdout_rows:
            row["text"] = "red"
        candidate = strategy(bind=False)
        baseline = NGramMarkovStrategy(order=2, alpha=0.1)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            evidence = certify_strategy(
                candidate=candidate, baseline=baseline,
                train_records=train, holdout_records=holdout_rows,
                data_binding=binding, division_target="masterbot-001",
                suite_id="dora-aft-markov-v1", split_id="sealed-dora-v1",
                checkpoint_path=root / "dora" / "candidate.pt",
                evidence_ledger=root / "evidence.jsonl",
            )
            self.assertEqual(evidence.strategy_id, "dora_aft")
            self.assertEqual(evidence.baseline_strategy_id, "college0.ngram_markov")
            self.assertEqual(evidence.candidate_metric["metric_name"], "perplexity")
            self.assertEqual(evidence.candidate_metric["sample_count"], evidence.baseline_metric["sample_count"])
            self.assertTrue(evidence.checkpoint_sha256)
            self.assertTrue((root / "evidence.jsonl").is_file())

    def test_checkpoint_restore_recovers_adapter_optimizer_and_step_count(self):
        scheduler_factory = lambda optimizer: torch.optim.lr_scheduler.StepLR(optimizer, step_size=1, gamma=0.5)
        trainer = strategy(scheduler_factory=scheduler_factory)
        trainer.train_step(trainer.prepare_data([record()]))
        expected = {name: {key: value.clone() for key, value in state.items()} for name, state in __import__(
            "training_college.college_2_supervised_peft.dora_aft", fromlist=["adapter_state_dict"]
        ).adapter_state_dict(trainer.model).items()}
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = Path(directory) / "dora_adapter.pt"
            manifest = trainer.export_checkpoint(checkpoint)
            restored = strategy(scheduler_factory=scheduler_factory)
            restored.load_checkpoint(checkpoint, expected_sha256=manifest["sha256"])
            self.assertEqual(restored.scheduler.state_dict(), trainer.scheduler.state_dict())
            self.assertEqual(restored.step_count, 1)
            for name, state in expected.items():
                for key, value in state.items():
                    actual = dict(iter_dora_layers(restored.model))[name].adapter_state()[key]
                    self.assertTrue(torch.equal(value, actual))
            with self.assertRaisesRegex(TrainingContractError, "refusing to overwrite"):
                restored.export_checkpoint(checkpoint)

    def test_checkpoint_rejects_wrong_base_revision_and_tokenizer(self):
        trainer = strategy()
        trainer.train_step(trainer.prepare_data([record()]))
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = Path(directory) / "dora.pt"
            manifest = trainer.export_checkpoint(checkpoint)
            wrong_revision = strategy(revision="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb")
            with self.assertRaisesRegex(TrainingContractError, "base_model_revision"):
                wrong_revision.load_checkpoint(checkpoint, expected_sha256=manifest["sha256"])
            wrong_tokenizer = strategy(tokenizer_sha="c" * 64)
            with self.assertRaisesRegex(TrainingContractError, "tokenizer_sha256"):
                wrong_tokenizer.load_checkpoint(checkpoint, expected_sha256=manifest["sha256"])
            wrong_record_set = strategy(bind=False)
            wrong_record_set.bind_verified_data_binding(
                make_binding(), training_record_ids=("other-training-record",),
                holdout_record_ids=("h1",),
            )
            with self.assertRaisesRegex(TrainingContractError, "verified record-set binding mismatch"):
                wrong_record_set.load_checkpoint(checkpoint, expected_sha256=manifest["sha256"])
            wrong_binding = strategy(bind=False)
            wrong_binding.bind_verified_data_binding(make_binding("other-train", "other-train-split", "holdout-v1", "sealed-holdout-v1"), training_record_ids=("r1",), holdout_record_ids=("h1",))
            with self.assertRaisesRegex(TrainingContractError, "dataset binding mismatch"):
                wrong_binding.load_checkpoint(checkpoint, expected_sha256=manifest["sha256"])
            with self.assertRaisesRegex(TrainingContractError, "SHA-256 mismatch"):
                wrong_tokenizer.load_checkpoint(checkpoint, expected_sha256="f" * 64)

    def test_adapter_save_load_merge_and_unload(self):
        trainer = strategy()
        trainer.train_step(trainer.prepare_data([record()]))
        sample = torch.tensor([[1, 2, 3, 4]], dtype=torch.long)
        expected = trainer.model(input_ids=sample, attention_mask=torch.ones_like(sample)).logits.detach()
        merged = trainer.merge_adapter()
        merged_output = merged(input_ids=sample, attention_mask=torch.ones_like(sample)).logits.detach()
        self.assertTrue(torch.allclose(expected, merged_output, atol=1e-4, rtol=1e-4))
        unloaded = trainer.unload_adapter()
        self.assertEqual(list(iter_dora_layers(unloaded)), [])
        with tempfile.TemporaryDirectory() as directory:
            adapter_path = Path(directory) / "adapter.pt"
            adapter_manifest = trainer.save_adapter(adapter_path)
            fresh = strategy()
            fresh.load_adapter(adapter_path, expected_sha256=adapter_manifest["sha256"])
            actual = fresh.model(input_ids=sample, attention_mask=torch.ones_like(sample)).logits.detach()
            self.assertTrue(torch.allclose(expected, actual, atol=1e-6, rtol=1e-6))

    def test_peft_backend_enables_real_dora_config_and_limits_trainables(self):
        fake = types.ModuleType("peft")
        captured = {}

        class FakeLoraConfig:
            def __init__(self, **kwargs):
                self.kwargs = kwargs
                captured["config"] = kwargs

        def fake_get_peft_model(base_model, config):
            for parameter in base_model.parameters():
                parameter.requires_grad_(False)
            base_model.register_parameter("lora_A_test", nn.Parameter(torch.ones(2)))
            return base_model

        fake.LoraConfig = FakeLoraConfig
        fake.get_peft_model = fake_get_peft_model
        with patch.dict(sys.modules, {"peft": fake}):
            wrapped = PEFTDoRABackend.wrap(TinyCausalLM(), target_modules=("proj",), rank=2, alpha=4.0)
        self.assertTrue(captured["config"]["use_dora"])
        self.assertEqual(captured["config"]["target_modules"], ["proj"])
        trainable = [(name, parameter) for name, parameter in wrapped.named_parameters() if parameter.requires_grad]
        self.assertEqual([name for name, _ in trainable], ["lora_A_test"])

    def test_peft_backend_is_explicit_and_fails_closed_when_missing(self):
        with patch.dict(sys.modules, {"peft": None}):
            with self.assertRaisesRegex(TrainingContractError, "peft is not installed"):
                PEFTDoRABackend.wrap(TinyCausalLM(), target_modules=("proj",), rank=2, alpha=4.0)


    def test_tensor_fingerprint_does_not_require_numpy(self):
        tensor = torch.tensor([[1.0, -2.0], [3.5, 4.25]], dtype=torch.float32)
        # CPU-only PyTorch builds may not expose NumPy. Fingerprinting must
        # remain deterministic without calling Tensor.numpy().
        with patch.object(torch.Tensor, "numpy", side_effect=RuntimeError("NumPy is not available")):
            first = _tensor_sha256(tensor)
            second = _tensor_sha256(tensor.clone())
        self.assertEqual(first, second)
        self.assertEqual(len(first), 64)


if __name__ == "__main__":
    unittest.main()
