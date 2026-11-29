"""Compatibility shim for importing the numeric-directory Foundry package."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/"stages/05_model_foundry"))
from guardrails import verify_signed_manifest, iter_authorized_records

def load_authorized_holdout(manifest_path,signature_path,public_key_path):
    manifest=verify_signed_manifest(manifest_path,signature_path,public_key_path,verify_dataset_hashes=False)
    rows=list(iter_authorized_records(manifest,categories={"holdout_benchmarks"},splits={"holdout"}))
    if not rows: raise ValueError("signed manifest contains no holdout benchmark rows")
    return rows
