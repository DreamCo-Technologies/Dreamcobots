# DreamCo Four-Language Training Arena

## Scope

The first checked-in challenge is RE-BIN-001, a six-byte binary-frame decoder
implemented in Python, C, Rust, and Swift. The same hexadecimal input and exact
JSON contract are used for each implementation. These are baseline fixtures
authored in Dreamcobots; they are not yet source submissions fetched from the
four specialist repositories. The owner-repository field is an attribution and
routing contract, not proof that those repositories supplied the fixture code.
The native comparison job installs Python, Clang, Rust, and Swift on one Ubuntu
runner so all four implementations execute on the same host. Apple Silicon and
Accelerate-specific results are a separate platform profile and must not be
compared directly with Linux measurements.

A follow-on integration must add explicit, versioned submission manifests or
release artifacts from each specialist repository, verify their commit and
license/provenance, and then run those immutable snapshots. Until that exists,
report this as a four-language baseline benchmark, not as a verified contest
between the specialist repositories.

## Evidence semantics

Each run records the challenge and track, language owner repository, toolchain
availability, compilation and execution timings, peak RSS when the host time
utility exposes a recognized format, artifact size, source SHA-256, input
SHA-256, environment identity, stdout, and failure details in
`artifacts/telemetry/buddy_evidence.db`.

A missing toolchain is a SKIP, never a pass. Correctness is a hard gate: only
passing submissions receive a non-zero score. Timing and memory are comparable
only within the same challenge, runner image, architecture, and environment.
RSS is zero when unavailable and must be treated as missing, not zero usage.

The first-pass score is a deterministic within-run ranking aid, not a universal
language ranking or an Elo rating. Compile time is recorded separately and is
not mixed into runtime score. Repeated samples, warmups, confidence intervals,
and workload scaling are required before making performance claims.

## Security boundary

The runner is intended only for reviewed, repository-owned fixtures executed
inside GitHub-hosted CI. Temporary directories do not sandbox malicious code.
Do not feed user prompts or model-generated submissions into this runner.
Before enabling autonomous candidate execution, integrate a separately
provisioned sandbox that enforces no network, read-only base filesystem,
restricted mounts, CPU/memory/process/file-size limits, and wall-clock timeout.
Sandbox identity and policy version must become part of every evidence receipt.

## Training governance

Passing code is exported to
`data/bootcamp/arena_winners_review_queue.jsonl` with status
`REVIEW_PENDING_NOT_TRAINING_APPROVED`. This is not an automatic SFT ingestion
path. Before training, verify authorship and license/provenance, remove secrets
and personal data, review clean-room compliance, and approve the exact immutable
source hash. Do not route code to specialist repositories or alter model weights
without a separate approved workflow.

## Run locally

```bash
PYTHONPATH=. python3 scripts/run_re_arena_demo.py
python3 -m pytest -q tests/test_language_arena_competition.py
```

The local machine reports unavailable toolchains as SKIP. For comparable
four-language results, use the pinned CI runner and compare only receipts with
matching environment identities.
