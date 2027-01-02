# Buddy Four-Language Arena: Dual-Teacher Collection

This workflow adds ChatGPT/OpenAI and Grok/xAI as optional teacher providers for DreamCo-authored, rights-approved, non-holdout tasks in Python, C, Rust, and Swift.

## What it does

1. Reads a bounded JSONL task batch with exact stdin/stdout test cases.
2. Requires explicit per-provider model ID, terms review, output-training permission, owner approval, and the matching GitHub Actions secret.
3. Sends only rights-approved non-holdout prompts to both providers.
4. Extracts source code and grades it with the existing LanguageArenaEngine using the immutable Docker sandbox, no network, resource limits, and mandatory sandbox mode.
5. Writes candidate code, source hashes, sandbox receipts, and provisional same-environment preference pairs to a short-lived Actions artifact.

## What it deliberately does not do

- It does not send hidden holdouts or answer keys to teachers.
- It does not run teacher code on the host runner.
- It does not convert raw teacher output into an approved SFT or DPO dataset.
- It does not train a model, change weights, promote checkpoints, or commit artifacts.
- A passing sandbox run is correctness evidence, not proof of clean-room originality or legal clearance.

## Enablement

The provider policy ships disabled. The collector also enforces the canonical config/buddy-teacher-permissions.json default-DENY policy; a separate enabled flag cannot bypass it. Before enabling either provider, add a matching approved_teachers grant there and record the exact provider_id, model_id, timezone-aware terms review timestamp, terms reference, explicit permission for the intended output-training use, and owner approval ID. Add OPENAI_API_KEY and XAI_API_KEY as repository Actions secrets. Provider terms and output-use permission must be checked for the exact model and intended use; do not infer permission from API access.

Run the workflow manually with a prompt file that follows the sample at config/language_arena/teacher-prompts.jsonl. Each public task must state DreamCo ownership or documented assignment, permission_to_derive=true, holdout=false, contains_answer_key=false, sensitive=false, and public examples. Optional private assertions can be supplied through the BUDDY_ARENA_HIDDEN_TESTS_JSON Actions secret, keyed by task_id; the collector runs them in the sandbox but never includes them in teacher prompts. Do not commit private assertions to a public repository. Maximum batch size is 25 tasks.

## Training handoff

Only after independent provenance, clean-room, privacy, and owner review may a separate approved training workflow consume candidate hashes. That workflow must use the existing baseline/hidden-holdout/repeated-evaluation/promotion contracts. This collector intentionally has no training or promotion permission.


## Scope boundary

This phase has two manual operations: (1) solve an approved non-holdout prompt batch with both teachers, and (2) generate bounded task candidates plus four-language reference solutions from spec-only catalog entries, with Grok-generated adversarial assertions kept out of provider prompts and raw artifacts. Both operations sandbox-verify candidate code and can create bounded compiler-fix and preference-review candidates. It does not mark catalog challenges implemented, verify their full scale targets, run LoRA/full-weight training, or promote models.

The canonical challenge catalog currently contains 10 challenge definitions; only 2 are fully implemented for four-language execution. The other 8 remain specification-only, even where bounded Python reference kernels exist. Do not count a Python reference kernel as a verified C/Rust/Swift implementation. The task-generation operation generates public examples and reference implementations, obtains adversarial tests without exposing them to the solving teachers, and passes all four language implementations through the same sandbox. A human must review provenance and clean-room evidence before a separate change can update challenge status.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [server/buddy-arena-gateway.ts](server/buddy-arena-gateway.ts)
- [tools/audit_buddy_teacher_coverage.py](tools/audit_buddy_teacher_coverage.py)
- [tools/build_buddy_global_language_bootcamp.py](tools/build_buddy_global_language_bootcamp.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/buddy-arena-gateway.test.ts](tests/buddy-arena-gateway.test.ts)
- [tests/test_audit_buddy_teacher_coverage.py](tests/test_audit_buddy_teacher_coverage.py)
