"""Upload one packaged training evidence directory to optional R2 storage."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

from buddy.datasets.r2_checkpoint_store import R2CheckpointStore, R2CheckpointStoreError


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--masterbot-id", type=int, required=True, choices=range(1, 66))
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    try:
        result_path = args.evidence_root / "training-result.json"
        result = json.loads(result_path.read_text(encoding="utf-8"))
        store = R2CheckpointStore.from_env()
        uploaded = store.upload_evidence(
            args.evidence_root,
            masterbot_id=args.masterbot_id,
            job_id=str(result.get("job_id", "")),
            run_id=args.run_id,
            tested_commit_sha=str(result.get("tested_commit_sha", "")),
            checkpoint_sha256=str(result.get("checkpoint_sha256", "")),
        )
    except (OSError, json.JSONDecodeError, KeyError, R2CheckpointStoreError) as exc:
        raise SystemExit(f"BLOCKED: {exc}") from None
    print(json.dumps(uploaded, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
