"""Train a real byte-level decoder model and export a valid Safetensors checkpoint.

This is an experimental 45M-class training entry point, not a claim of production
quality. It requires PyTorch and safetensors. The generated curriculum is synthetic;
meaningful model quality requires a separately curated, rights-reviewed corpus and
independent task benchmarks.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import random
from pathlib import Path

def load_texts(path: Path, limit: int | None):
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        rows.append((item["prompt"] + "\n" + item["completion"]).encode("utf-8"))
        if limit and len(rows) >= limit:
            break
    return rows

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--max-records", type=int, default=1200)
    parser.add_argument("--sequence-length", type=int, default=128)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-dir", default="artifacts/models")
    args = parser.parse_args()

    try:
        import torch
        from torch import nn
        from safetensors.torch import save_file
    except ImportError as exc:
        raise SystemExit("Install optional dependencies: pip install torch safetensors") from exc

    if args.epochs < 1 or args.sequence_length < 8 or args.batch_size < 1:
        raise SystemExit("epochs, batch-size, and sequence-length must be positive (sequence-length >= 8)")
    random.seed(args.seed)
    torch.manual_seed(args.seed)
    train_path = Path("data/curriculum/universal_train.jsonl")
    if not train_path.exists():
        raise SystemExit("Curriculum missing. Run scripts/build_universal_curriculum.py first.")
    texts = load_texts(train_path, args.max_records)
    if not texts:
        raise SystemExit("Training corpus is empty.")

    vocab_size, width, layers, heads, ff_width = 257, 512, 14, 8, 2048
    class DreamCoDecoder(nn.Module):
        def __init__(self):
            super().__init__()
            self.token_embedding = nn.Embedding(vocab_size, width)
            self.position_embedding = nn.Embedding(args.sequence_length, width)
            layer = nn.TransformerEncoderLayer(
                d_model=width, nhead=heads, dim_feedforward=ff_width,
                dropout=0.1, batch_first=True, norm_first=True, activation="gelu"
            )
            self.blocks = nn.TransformerEncoder(layer, num_layers=layers, enable_nested_tensor=False)
            self.final_norm = nn.LayerNorm(width)
            self.lm_head = nn.Linear(width, vocab_size, bias=False)
        def forward(self, tokens):
            length = tokens.size(1)
            positions = torch.arange(length, device=tokens.device).unsqueeze(0)
            x = self.token_embedding(tokens) + self.position_embedding(positions)
            mask = torch.triu(torch.ones(length, length, device=tokens.device, dtype=torch.bool), diagonal=1)
            x = self.blocks(x, mask=mask)
            return self.lm_head(self.final_norm(x))

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = DreamCoDecoder().to(device)
    parameter_count = sum(p.numel() for p in model.parameters() if p.requires_grad)
    if not 40_000_000 <= parameter_count <= 50_000_000:
        raise RuntimeError(f"Expected a 45M-class model; initialized {parameter_count:,} trainable parameters")
    optimizer = torch.optim.AdamW(model.parameters(), lr=2e-4)
    model.train()
    steps = 0
    total_loss = 0.0
    for epoch in range(args.epochs):
        random.shuffle(texts)
        for start in range(0, len(texts), args.batch_size):
            batch = texts[start:start + args.batch_size]
            sequences = []
            for raw in batch:
                ids = [b + 1 for b in raw[:args.sequence_length + 1]]
                ids = (ids + [0] * (args.sequence_length + 1 - len(ids)))
                sequences.append(ids)
            tensor = torch.tensor(sequences, dtype=torch.long, device=device)
            inputs, targets = tensor[:, :-1], tensor[:, 1:]
            optimizer.zero_grad(set_to_none=True)
            logits = model(inputs)
            loss = nn.functional.cross_entropy(logits.reshape(-1, vocab_size), targets.reshape(-1), ignore_index=0)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total_loss += float(loss.detach().cpu())
            steps += 1
        print(f"epoch={epoch + 1}/{args.epochs} mean_batch_loss={total_loss / max(steps, 1):.5f}")

    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    artifact = output / "buddy-core-45m-experimental.safetensors"
    state = {key: value.detach().cpu().contiguous() for key, value in model.state_dict().items()}
    save_file(state, str(artifact), metadata={
        "architecture": "DreamCoByteDecoder45MClass",
        "parameter_count": str(parameter_count),
        "training_status": "experimental",
        "dataset": "synthetic_generated_curriculum",
    })
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    manifest = {
        "artifact": str(artifact), "format": "safetensors",
        "sha256": digest, "bytes": artifact.stat().st_size,
        "architecture": "DreamCoByteDecoder45MClass",
        "trainable_parameters": parameter_count,
        "training_examples": len(texts), "epochs": args.epochs,
        "optimizer_steps": steps, "mean_batch_loss": total_loss / max(steps, 1),
        "device": device, "status": "experimental_not_production_certified",
        "limitations": ["synthetic curriculum only", "no independent capability benchmark", "no quantized export"],
    }
    (output / "buddy-core-45m-experimental.manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, indent=2))

if __name__ == "__main__":
    main()
