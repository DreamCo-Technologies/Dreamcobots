# Golden Division Blueprint

## Status and scope

This document defines the shared, evidence-first blueprint for DreamCo divisions. The canonical identity source is config/masterbot-65-registry.json (65 MasterBots). Existing Division Superbot configuration remains in config/divisions/; the shared Python execution primitive remains buddy/runtime/revolutionary_division.py; the TypeScript capability contract remains shared/bot-contract-v2.ts and shared/division-production-contract.ts.

This blueprint is additive. It does not create a second orchestrator, replace the existing runtime, rewrite existing specialist code, or claim that a division is operational merely because a manifest exists.

## Canonical count

The checked-in MasterBot registry declares 65 numbered divisions. The repository also contains a smaller set of Division Superbot configuration files and owner proposals that refer to other counts (including 45 and 55). These are different catalog layers and must not be silently conflated:

- 65 MasterBots: canonical runtime/model-lifecycle identities from config/masterbot-65-registry.json.
- Division Superbot configurations: records under config/divisions/; these are not proof that all 65 have executable folders.
- O*NET-aligned learning divisions: must be mapped explicitly to the canonical registry and O*NET task/source records; a proposed count is not itself a registry.
- 14 specialist repositories: independent repositories with their own ownership and release boundaries. A folder in this repository cannot certify a specialist repository.

The audit tool reports observed coverage and refuses duplicate or malformed canonical identities. It does not invent missing division records.

## Target folder layout

When a division folder is provisioned, it follows this contract:

    divisions/
    └── <three_digit_masterbot_id>_<stable_slug>/
        ├── .dreamco/capability.json
        ├── src/__init__.py
        ├── src/engine.py
        ├── src/synthesizer.py
        ├── src/evaluator.py
        ├── schemas/io_contract.json
        ├── tests/test_contract.py
        ├── tests/test_execution.py
        └── README.md

The folder is an adapter/configuration boundary. Shared policy, execution, retry, sandbox, evidence, and routing logic stays in canonical Buddy infrastructure. Domain-specific code must be implemented by the owning division and may not be replaced by a generic echo handler.

## Capability manifest contract

Each .dreamco/capability.json must include schema_version, division_id, division_name, division_number, owner_repo, lifecycle_stage, capabilities, forbidden_actions, required_permissions, entrypoint, and evidence. specialist_repo is optional and may be populated only when the owning specialist repository is explicitly mapped.

Allowed lifecycle stages are DISCOVERED, CONFIGURED, IMPLEMENTED, REPOSITORY_TESTED, SANDBOX_VERIFIED, INTEGRATION_VERIFIED, LIVE_VERIFIED, and PRODUCTION_READY.

A stage at or beyond SANDBOX_VERIFIED requires an evidence record with a passing result, verifier identity/version, tested commit SHA, receipt SHA-256, and timestamp. A manifest cannot self-certify. A successful health check proves only that the baseline can start; it does not prove domain capability correctness.

## Runtime and receipts

Use the existing buddy.runtime.revolutionary_division.RevolutionaryDivisionBase and governed Buddy OS routing/sandbox boundary. Division adapters must:

1. Validate input and output against the versioned I/O contract.
2. Require explicitly granted permissions; never infer permissions from a manifest.
3. Default to dry-run and synthetic fixtures. External writes, hardware actuation, publishing, spending, or network writes require separate policy and approval checks.
4. Use a stable idempotency key for retries and preserve task-store idempotency semantics.
5. Emit a canonical receipt containing division identity, task ID, commit SHA, status, duration, input/output hashes, verifier references, and provenance references.
6. Hash canonical JSON with deterministic UTF-8 serialization. Use the approved evidence signer/key service for authenticity; a bare SHA-256 digest detects content changes but does not authenticate the producer.
7. Never place secrets, raw credentials, private holdout content, or sensitive raw logs in receipts.

A receipt is execution evidence, not automatically training data. Buddy Master Teacher ingestion requires a separate opt-in and rights/privacy gate.

## Clean-room synthesis and holdouts

Synthetic examples must be generated from DreamCo-authored task templates or explicitly authorized source facts. Every generated record carries opaque example and group IDs; generator name/version and timestamp; source and rights-review references; data classification and privacy review state; intended-use state defaulting to NOT_APPROVED_FOR_TRAINING; split assignment; and a content hash.

Holdout data is generated from separate seeds/templates or isolated group partitions. Holdout examples are never sent to training, synthesis feedback, prompt optimization, or model selection. Synthetic origin alone is not proof of commercial rights clearance.

## Evaluation and promotion

Evaluators score domain acceptance criteria and report sample counts, denominators, metric definitions, baseline, holdout status, and limitations. Empty or missing evidence is a failure, not a zero-cost pass. Static checks, tool-unavailable results, and skipped checks remain distinct from sandbox/runtime passes.

Promotion order:

DISCOVERED → CONFIGURED → IMPLEMENTED → REPOSITORY_TESTED → SANDBOX_VERIFIED → INTEGRATION_VERIFIED → LIVE_VERIFIED → PRODUCTION_READY

No skipped stage, fabricated receipt, or self-authored manifest flag can promote a division.

## Shared baseline runtime and bootstrap

The shared baseline runtime is buddy/runtime/golden_division.py. It validates the declared I/O contract, supports a process-local deterministic idempotency key, emits canonical SHA-256 receipts, and adds HMAC-SHA256 authenticity when DREAMCO_RECEIPT_HMAC_KEY is configured. Unsigned receipts remain explicitly marked UNSIGNED. The health check returns BASELINE_ONLY; unimplemented domain actions return NOT_IMPLEMENTED. Neither result certifies a domain capability.

The bootstrapper is tools/bootstrap_golden_divisions.py. It is dry-run by default:

    python tools/bootstrap_golden_divisions.py

To create only missing files:

    python tools/bootstrap_golden_divisions.py --apply

To generate into a temporary or review directory:

    python tools/bootstrap_golden_divisions.py --apply --output-dir /path/to/review/divisions

The bootstrapper never overwrites existing regular files, rejects symlinked paths, and reports conflicts for human review. Generated templates are baseline scaffolding only and must not advertise domain capabilities that have no implementation. The CI workflow generates all 65 folders in a temporary directory, runs the generated division contract tests, and applies the strict layout audit to that output; it does not write 65 unreviewed folders into the source tree.

## CI acceptance

The Golden Division audit validates the 65-entry canonical registry, existing Division Superbot configurations, and any provisioned divisions/ folders. Use --require-layout when the complete folder rollout is ready to be enforced. Until that rollout is merged, CI validates registry integrity and reports folder rollout as pending rather than falsely claiming that all folders exist.

Specialist repositories require their own CI attestations and explicit cross-repository evidence. This repository's workflow cannot certify those repositories by proxy.

## Plan-to-runtime evidence audit

Use `python -m tools.audit_division_plan_runtime --run-smoke` from the
trusted repository checkout. It reconciles 45 configured programs, 10
supplemental domains, 55 domain identities, 65 MasterBot lanes and 57 runtime
division labels (including the adjacent/shared groups). It does not conflate
these rosters. Every planned capability is checked against the expanded
source bot profile. A linked declaration establishes metadata linkage, not
feature execution. Use `--division DreamCodeLab --feature-offset 200` for a
bounded page of feature linkage reasons. A missing or mismatched declaration
must be reviewed by its owner and cannot be marked verified.

The optional run executes only fixed synthetic generic offline smoke tasks
for allowed known-engine entries. Blocked/unmapped entries remain blocked;
the report does not bypass the runtime permission policy. The 20 shared
platform MasterBots require separately reviewed independent runtime evidence.
A Golden baseline handler cannot mark itself production-ready or domain
verified. Receipts include exact revision and source digests; review a clean
checkout (the report marks tracked worktree changes). Actual task-specific
benchmarks, training receipts, permissions, deployment evidence and independent
validation still gate production.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [buddy/runtime/golden_division.py](buddy/runtime/golden_division.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_golden_division_blueprint.py](tests/test_golden_division_blueprint.py)
- [tests/test_golden_division_plan_runtime.py](tests/test_golden_division_plan_runtime.py)
- [tests/test_golden_division_runtime.py](tests/test_golden_division_runtime.py)
