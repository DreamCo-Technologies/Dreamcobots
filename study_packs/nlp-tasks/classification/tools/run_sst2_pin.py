"""Day-1 pinned SST-2 eval (PR #14396). Usage: python run_sst2_pin.py <run_id>"""

import datetime
import hashlib
import json
import os
import platform
import random
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

MODEL = "distilbert/distilbert-base-uncased-finetuned-sst-2-english"
MREV = "714eb0fa89d2f80546fda750413ed43d93601a13"
DS = "stanfordnlp/sst2"
DREV = "8d51e7e4887a4caaa95b3fbebbf53c0490b58bbb"
SPLIT = "validation"
SEED = 0
LABELS = {"NEGATIVE": 0, "POSITIVE": 1}
ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = (
    "predictions.jsonl",
    "gold_labels.jsonl",
    "metrics.json",
    "env.json",
    "run.log",
)


def read_labels(path, field):
    """Return {example idx: label} from a JSON Lines file."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return {row["idx"]: row[field] for row in map(json.loads, lines)}


def compute_metrics(outdir):
    """Recompute every metric from the written prediction and gold files."""
    outdir = Path(outdir)
    pred = read_labels(outdir / "predictions.jsonl", "pred_label")
    gold = read_labels(outdir / "gold_labels.jsonl", "gold_label")
    if not gold or pred.keys() != gold.keys():
        raise ValueError("predictions and gold labels must cover the same examples")
    n = len(gold)
    tp = sum(1 for i in gold if gold[i] == 1 and pred[i] == 1)
    tn = sum(1 for i in gold if gold[i] == 0 and pred[i] == 0)
    fp = sum(1 for i in gold if gold[i] == 0 and pred[i] == 1)
    fn = sum(1 for i in gold if gold[i] == 1 and pred[i] == 0)
    prec = tp / (tp + fp) if tp + fp else 0
    rec = tp / (tp + fn) if tp + fn else 0
    return {
        "n": n,
        "correct": tp + tn,
        "accuracy": (tp + tn) / n,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "precision_pos": prec,
        "recall_pos": rec,
        "f1_pos": 2 * prec * rec / (prec + rec) if prec + rec else 0,
        "computed_from": ["predictions.jsonl", "gold_labels.jsonl"],
    }


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")


def write_json(path, value):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=2)


def cpu_name():
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor()


def main(run_id):
    import datasets
    import huggingface_hub
    import torch
    import transformers

    outdir = ROOT / "evidence" / "sst2" / run_id
    outdir.mkdir(parents=True, exist_ok=True)
    zone = ZoneInfo("America/Chicago")
    start = datetime.datetime.now(zone)
    random.seed(SEED)
    torch.manual_seed(SEED)
    torch.use_deterministic_algorithms(True)
    ds = datasets.load_dataset(DS, revision=DREV, split=SPLIT)
    clf = transformers.pipeline(
        "text-classification", model=MODEL, revision=MREV, device=-1
    )
    texts = list(ds["sentence"])
    outs = clf(texts, batch_size=32, truncation=True)
    keys = [
        {
            "idx": int(row["idx"]),
            "text_sha256": hashlib.sha256(text.encode()).hexdigest(),
        }
        for row, text in zip(ds, texts, strict=True)
    ]
    write_jsonl(
        outdir / "predictions.jsonl",
        (
            {
                **key,
                "pred_label": LABELS[out["label"]],
                "pred_label_name": out["label"],
                "score": float(out["score"]),
            }
            for key, out in zip(keys, outs, strict=True)
        ),
    )
    write_jsonl(
        outdir / "gold_labels.jsonl",
        (
            {**key, "gold_label": int(row["label"])}
            for key, row in zip(keys, ds, strict=True)
        ),
    )
    metrics = compute_metrics(outdir)
    write_json(outdir / "metrics.json", metrics)
    env = {
        "python": platform.python_version(),
        "torch": torch.__version__,
        "transformers": transformers.__version__,
        "datasets": datasets.__version__,
        "huggingface_hub": huggingface_hub.__version__,
        "platform": platform.platform(),
        "cpu": cpu_name(),
        "cpu_count": os.cpu_count(),
        "torch_threads": torch.get_num_threads(),
        "device": "cpu",
        "seed": SEED,
        "deterministic_algorithms": True,
        "batch_size": 32,
        "truncation": True,
    }
    write_json(outdir / "env.json", env)
    git = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    pack = "study_packs/nlp-tasks/classification"
    evidence = {
        "schema": "dreamco.hf_eval_evidence.v1",
        "run_id": run_id,
        "pin_source": "PR #14396 reports/HF_TOMORROW_SWARM_STATUS.md",
        "model_id": MODEL,
        "model_revision": MREV,
        "dataset_id": DS,
        "dataset_revision": DREV,
        "split": SPLIT,
        "dataset_use": "eval-only (license unknown)",
        "command": f"python {pack}/tools/run_sst2_pin.py {run_id}",
        "started_ct": start.isoformat(),
        "finished_ct": datetime.datetime.now(zone).isoformat(),
        "git_sha": git,
        "env": env,
        "metrics": metrics,
        "pass_floor": {
            "accuracy_min": 0.85,
            "meets_floor": metrics["accuracy"] >= 0.85,
        },
        "artifacts": {k: f"{pack}/evidence/sst2/{run_id}/{k}" for k in ARTIFACTS},
        "claimable": False,
        "production_ready": False,
        "mastered": False,
    }
    write_json(ROOT / "evidence" / f"run_{run_id}.json", evidence)
    print(json.dumps(metrics))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python run_sst2_pin.py <run_id>")
    main(sys.argv[1])
