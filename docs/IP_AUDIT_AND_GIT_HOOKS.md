# Running the offline Bootcamp IP audit

This repository already owns the canonical asset-level rights engine
(`tools/license_provenance_gate.py`) and clean-room guide gate
(`stages/02_clean_room_synth/clean_room.py`). The local runner and Git hook
reuse those systems; they are orchestration, not replacement policy engines.

## Install the local hook

From a repository checkout:

```bash
make install-hooks
```

The installer uses `git rev-parse --git-path hooks`, so it works with normal
clones and linked worktrees. It preserves an existing different pre-commit
hook and stops rather than silently overwriting it; review and chain any
existing hook manually. Git does not copy `.git/hooks` when cloning; the
version-controlled source is `scripts/git_hooks/pre-commit`.

The hook runs only when staged changes touch Bootcamp curriculum, the Hub
manifest, rights/clean-room policy or implementation, their tests, notices,
or the Makefile. It refuses to audit if an audit input has unstaged changes.
For code/policy/manifest-only changes it runs regression tests and manifest
structure checks. When Bootcamp curriculum or reference-corpus files change,
it also runs the full clean-room screen and blocks the commit if the reference
corpus is missing or any gate fails.

## Run the audit

```bash
make audit-ip
make audit-ip-offline
make test-ip
```

`audit-ip` and `audit-ip-offline` intentionally run the same full offline
path. No live Hugging Face metadata lookup or model/data download is performed.
The report explicitly records Hub metadata verification as skipped. A
syntactically valid manifest and an `expected_license` field do not prove
that an asset is commercially licensed. An empty `data/hf_manifest.json`
is an explicit deny-all allowlist: no Hub asset is approved for ingestion.

For changes that do not modify curriculum/reference content, the hook and PR
workflow use `python scripts/run_ip_audit.py --skip-hub --tests-only`. This
does not claim a clean-room pass. Curriculum changes must use the full audit.

## Clean-room reference corpus

When `data/bootcamp/` contains JSON or JSONL guide records, the audit
requires a non-empty reference corpus. Keep restricted or licensed source
material outside the public repository and set:

```bash
export DREAMCO_CLEANROOM_REFERENCE_DIR=/secure/path/to/reviewed/reference-corpus
make audit-ip-offline
```

The current runner expects guide objects compatible with the existing
clean-room contract (`guide_id`, `title`, `learning_objectives`, `lesson`,
`practice_lab`, `assessment`, and `safety_notes`). Malformed records,
unreadable files, missing references, empty references, and detected
above-threshold overlap fail closed.

A similarity pass is only a heuristic screening result. It does not establish
originality, non-infringement, license compliance, or commercial clearance.
Human rights review remains required.

## What this audit does not certify

- Live Hugging Face repository metadata, exact asset revisions, or the rights
  of weights, tokenizer files, code, datasets, and training inputs.
- Permission to train, adapt, redistribute, or sell an asset.
- O*NET or other source-specific attribution obligations.
- Legal originality or ownership of generated curriculum.
- Model training, benchmark mastery, integration health, or production readiness.

Use the canonical asset-level rights gate with complete, pinned evidence for
each asset and obtain the required human approval. Do not treat an offline
audit receipt as a digital signature or legal opinion.

## Repository traceability

Existing components and directly related test files are linked for review. These links establish reference coverage only; they do not assert that the tests passed or that the entire documented capability is implemented or production-ready.

- Component: [tools/license_provenance_gate.py](../tools/license_provenance_gate.py); focused test: [tests/test_license_provenance_gate.py](../tests/test_license_provenance_gate.py).
