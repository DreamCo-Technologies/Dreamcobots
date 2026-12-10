# DreamCo Four-Language Training Arena

## Scope

The currently executable challenges are RE-BIN-001, a six-byte binary-frame
decoder, and VC-INDEX-001, a deterministic cosine-similarity top-k indexer.
Both are implemented independently in the Python, C, Rust, and Swift specialist
repositories. The same hexadecimal input and exact
JSON contract are used for each implementation. The arena checks out each independent specialist repository at an immutable
commit SHA and loads its challenge entrypoint only after validating the
submission manifest's schema, challenge identity, language, entrypoint,
determinism, network declaration, and expected output contract. Each evidence
row and review-queue record stores the exact source commit and source SHA-256.
The four specialist PRs are separately reviewed; their current commit pins are
updated only after their contents are accepted. The Linux comparison job installs Python, Clang, Rust, and Swift on one
Ubuntu 22.04 runner so all four implementations execute on the same host. A
separate macOS 15 job runs the same pinned source snapshots with native Apple
toolchains and records the host architecture. Treat results as an Apple Silicon
profile only when the recorded architecture is `arm64`; otherwise label it
macOS x86_64. Never compare Linux and macOS measurements as if they came from
the same environment.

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

The first-pass score is a deterministic within-run ranking aid. The SQLite
`language_arena_elo` table maintains a separate Elo rating for each
challenge/environment pair; ratings are never combined across different
workloads or runner environments. Duplicate competitions with identical
challenge, environment, source hashes, source commits, and input hashes are
idempotent and do not inflate ratings. Compile time is recorded separately and
is not mixed into runtime score. Repeated samples, warmups, confidence
intervals, and workload scaling are still required before making broad
performance claims.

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

The executable demo requires actual Git checkouts for all four specialist
repositories. It refuses to run from central fallback examples so evidence
cannot be misattributed to a specialist repository.

```bash
mkdir -p specialist-repos
git clone https://github.com/DreamCo-Technologies/dreamco-language-labs specialist-repos/python
git clone https://github.com/DreamCo-Technologies/dreamco-c-embedded specialist-repos/c
git clone https://github.com/DreamCo-Technologies/dreamco-rust-runtime specialist-repos/rust
git clone https://github.com/DreamCo-Technologies/dreamco-swift-platform specialist-repos/swift
PYTHONPATH=. python3 scripts/run_re_arena_demo.py --submission-root specialist-repos
python3 -m pytest -q tests/test_language_arena_competition.py
```

For reproducible results, check out the exact immutable revisions pinned in
`.github/workflows/language-arena.yml` rather than moving default branches.
The local machine reports unavailable toolchains as SKIP. Compare only receipts
with matching challenge and environment identities.
