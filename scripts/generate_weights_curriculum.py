#!/usr/bin/env python3
"""Generate original model-weights study material without certifying it for training."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/curriculum/model_weights_mastery.jsonl"
RECORDS = [
  {
    "record_id": "weights-mastery-001",
    "topic": "tokenization_and_embedding_tables",
    "prompt": "Explain how a tokenizer maps text to token IDs and how an embedding table maps those IDs into vectors in a decoder-only language model.",
    "completion": "A tokenizer applies a versioned vocabulary and normalization/segmentation rules to convert text into token IDs. The embedding matrix has one row per vocabulary item; lookup maps each token ID to a learned hidden-size vector. Tokenizer files and revisions must be pinned with the model because changing token-to-ID mappings changes the meaning of every embedding row. A byte-to-integer shortcut is not a substitute for a trained, versioned tokenizer.",
    "learning_objectives": [
      "distinguish token IDs from embedding vectors",
      "explain why tokenizer revision is part of model identity"
    ],
    "assessment": "Given a tokenizer revision and vocabulary size, identify the corresponding embedding-table dimensions.",
    "source_type": "dreamco_original_draft",
    "review_state": "PENDING_OWNER_REVIEW",
    "training_eligible": false
  },
  {
    "record_id": "weights-mastery-002",
    "topic": "attention_and_mlp_weights",
    "prompt": "Describe the roles of Wq, Wk, Wv, Wo and the feed-forward network in a transformer block.",
    "completion": "For a hidden state x, learned projections form queries Q=xWq, keys K=xWk, and values V=xWv. Attention scores compare queries with keys, apply masking and softmax, and use the resulting weights to combine values. Wo projects the attention result back into the residual-stream width. The feed-forward network applies learned transformations independently at each sequence position; SwiGLU uses a gated activation with separate projection matrices. These parameters learn useful transformations from training data; they are not literal addressable storage slots for facts.",
    "learning_objectives": [
      "trace the attention projection path",
      "distinguish attention weights from MLP weights"
    ],
    "assessment": "Label Q, K, V and output projection operations in a transformer block.",
    "source_type": "dreamco_original_draft",
    "review_state": "PENDING_OWNER_REVIEW",
    "training_eligible": false
  },
  {
    "record_id": "weights-mastery-003",
    "topic": "causal_language_model_training_loop",
    "prompt": "Explain a correct next-token training step, including labels, attention masks, cross-entropy, backpropagation, gradient clipping and AdamW.",
    "completion": "A causal language model receives token IDs and an attention mask. The training objective predicts the next token: logits at position t are compared with the target token at t+1, with padding and ignored positions excluded from loss. Cross-entropy measures prediction error. Backpropagation computes gradients; optional gradient clipping limits their global norm; AdamW updates parameters using adaptive moment estimates and decoupled weight decay. Validation data is used for model selection, while a sealed test/holdout split must not be used for training or tuning.",
    "learning_objectives": [
      "explain causal label shifting",
      "identify padding and holdout leakage risks"
    ],
    "assessment": "Inspect a batch and identify which target positions must be ignored.",
    "source_type": "dreamco_original_draft",
    "review_state": "PENDING_OWNER_REVIEW",
    "training_eligible": false
  },
  {
    "record_id": "weights-mastery-004",
    "topic": "lora_adapters_and_distillation",
    "prompt": "Explain LoRA, adapter merging and teacher-student distillation, including their limits.",
    "completion": "LoRA freezes a base weight matrix W and learns a low-rank update, commonly W' = W + (alpha/r)BA, where A and B have a small rank r. This can reduce trainable parameter count and optimizer memory, but the resulting adapter remains dependent on the exact base-model revision and compatible tokenizer. Adapter merging combines the learned update with base weights for supported architectures. Distillation trains a student against teacher-generated targets or probability distributions; teacher outputs require provenance, rights review and independent quality checks and are not automatically ground truth.",
    "learning_objectives": [
      "explain low-rank updates",
      "state adapter/base compatibility requirements",
      "identify teacher-output provenance risks"
    ],
    "assessment": "Given base revision, adapter rank and tokenizer revision, decide whether an adapter package is reproducible.",
    "source_type": "dreamco_original_draft",
    "review_state": "PENDING_OWNER_REVIEW",
    "training_eligible": false
  },
  {
    "record_id": "weights-mastery-005",
    "topic": "precision_and_quantization",
    "prompt": "Compare FP32, FP16, BF16, INT8 and 4-bit quantized model weights for deployment.",
    "completion": "FP32 stores four bytes per scalar; FP16 and BF16 use two bytes, with BF16 retaining a wider exponent range than FP16. INT8 commonly uses about one byte per quantized weight plus scales and metadata. Four-bit formats approach half a byte per weight before block scales, metadata and alignment. Actual memory also includes activations, KV cache, temporary buffers and runtime overhead. Quantization can reduce memory and bandwidth but may affect quality; calibration, format compatibility and benchmark evidence are required. GGUF is a container format used by llama.cpp and can carry quantized tensors and model metadata; it is not itself a quantization algorithm.",
    "learning_objectives": [
      "estimate raw weight storage",
      "distinguish precision formats from container formats",
      "identify deployment memory beyond weights"
    ],
    "assessment": "Estimate raw storage for 44 million parameters at FP32, BF16, INT8 and idealized 4-bit precision.",
    "source_type": "dreamco_original_draft",
    "review_state": "PENDING_OWNER_REVIEW",
    "training_eligible": false
  },
  {
    "record_id": "weights-mastery-006",
    "topic": "safetensors_gguf_and_artifact_integrity",
    "prompt": "Explain how to package and verify model weights with Safetensors and GGUF.",
    "completion": "Safetensors stores named tensors with typed metadata and offsets in a format designed to avoid executable pickle deserialization. A reproducible model release should include configuration, tokenizer files, base-model identity where relevant, training recipe, dataset and split hashes, software versions, weight-file hashes, evaluation evidence and a model card. GGUF conversion should use a compatible, pinned converter and verify tensor names, dimensions, tokenizer metadata, quantization type and inference behavior. A successful file conversion is packaging evidence, not proof of training quality or production readiness.",
    "learning_objectives": [
      "describe why pickle loading is unsafe for untrusted weights",
      "list artifacts required for reproducibility"
    ],
    "assessment": "Review an artifact manifest and identify missing files or hashes.",
    "source_type": "dreamco_original_draft",
    "review_state": "PENDING_OWNER_REVIEW",
    "training_eligible": false
  }
]

def build_curriculum(output: Path = OUTPUT) -> dict[str, object]:
    output.parent.mkdir(parents=True, exist_ok=True)
    content = "".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\\n" for row in RECORDS)
    output.write_text(content, encoding="utf-8")
    return {
        "status": "STUDY_MATERIAL_GENERATED_NOT_TRAINING_CERTIFIED",
        "records_written": len(RECORDS),
        "training_eligible_records": sum(row["training_eligible"] is True for row in RECORDS),
        "review_pending_records": sum(row["review_state"] == "PENDING_OWNER_REVIEW" for row in RECORDS),
        "path": str(output.relative_to(ROOT)) if output.is_relative_to(ROOT) else str(output),
    }

if __name__ == "__main__":
    print(json.dumps(build_curriculum(), indent=2))
