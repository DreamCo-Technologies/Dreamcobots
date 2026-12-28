# Optional R2 checkpoint evidence storage

DreamCo's PostgreSQL training queue remains the source of truth for job state. This adapter adds optional, private S3-compatible object storage for already-packaged training evidence. Cloudflare R2 is supported through its S3 API, but R2 is not required to enqueue or execute training.

## What is stored

Each upload uses an immutable run prefix:

\`dreamco/training-evidence/v1/masterbot-NNN/JOB_ID/RUN_ID/\`

The adapter uploads the evidence files first and writes \`manifest.json\` last. The manifest binds the MasterBot ID, training job ID, run ID, tested Git commit, checkpoint digest, every relative file path, byte length, and SHA-256 digest. An HMAC-SHA256 signature authenticates the manifest. Downloads verify the HMAC and every file digest before accepting the restored evidence.

A retry can reuse an already-uploaded object only when its stored SHA-256 metadata matches the local file. A different payload at the same object key is rejected. Use a new unique run ID for a new training attempt.

## Install

Install the optional training dependencies in the isolated training environment:

\`\`\`bash
python -m pip install -r requirements-foundry-training.txt
\`\`\`

## Required environment

Configure these only in the protected \`dreamco-training\` environment or the private operator runtime:

- \`DREAMCO_R2_ENDPOINT_URL\`: HTTPS R2 S3 endpoint for the account
- \`DREAMCO_R2_BUCKET\`: private bucket name
- \`DREAMCO_R2_ACCESS_KEY_ID\`: scoped R2 access key
- \`DREAMCO_R2_SECRET_ACCESS_KEY\`: corresponding secret
- \`DREAMCO_R2_MANIFEST_HMAC_KEY\`: independent random secret of at least 32 UTF-8 bytes
- \`DREAMCO_R2_PREFIX\` (optional): object prefix; defaults to \`dreamco/training-evidence/v1\`

Use a dedicated private bucket and credentials scoped to that bucket and prefix. Do not put credentials in job manifests, repository files, artifacts, or logs. The HMAC key should be stored separately from the R2 access key and rotated through a controlled key-version migration; do not silently replace it for existing manifests.

## Upload one completed run

After the existing worker has packaged a run:

\`\`\`bash
python tools/sync_training_checkpoints_r2.py \\
  --evidence-root artifacts/training-evidence/RUN_ID/JOB_ID \\
  --masterbot-id 7 \\
  --run-id RUN_ID
\`\`\`

The command reads job ID, tested commit SHA, and checkpoint digest from the packaged \`training-result.json\`. It rejects evidence that is not a valid v3 training result still pending independent evaluation, and rejects any result claiming production promotion.

## Restore and verify

Use the Python API:

\`\`\`python
from buddy.datasets.r2_checkpoint_store import R2CheckpointStore

store = R2CheckpointStore.from_env()
receipt = store.download_evidence(
    masterbot_id=7,
    job_id="train-0123456789abcdef",
    run_id="RUN_ID",
    destination="artifacts/restored-training-evidence",
)
print(receipt)
\`\`\`

A restore succeeds only after the signed manifest and all file hashes are verified. Do not load restored weights into production automatically.

## Operational boundaries

- This adapter does not update PostgreSQL queue status, mastery, benchmarks, or production model pointers.
- It does not create compute approvals or start training.
- It does not enable scheduled or recursive training.
- It does not make a public bucket or public object URL.
- R2 availability and credentials must be tested in the target protected environment before enabling it in a workflow.
- Configure bucket lifecycle/versioning/retention and least-privilege credentials in the provider account; this repository cannot verify those remote account policies.
