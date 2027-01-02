# Buddy Agentic Workbench and Review Engine — 2026-12-14

## Objective

Build a local-first engineering runtime that combines repository intelligence, safe multi-file editing, bounded verification, evidence capture, and deterministic PR review. This is a platform foundation, not a claim of full Copilot, Claude Code, CodeRabbit, or Grok parity.

## Implemented in this change

- Python AST indexing for classes, functions, async functions, imports, and lexical call sites.
- Bounded regular-expression repository search and line-numbered file reads.
- Multi-file SEARCH/REPLACE transactions with exact-one-match semantics, Python syntax validation, same-directory atomic replacement, rollback, path traversal checks, symlink rejection, and protected-path rules.
- Terminal execution by argv only, with no shell, a small read/test/lint allowlist, sanitized environment, and bounded timeout/output.
- Append-only local SQLite workbench event table with a SHA-256 hash chain.
- Deterministic PR review for protected-path edits, high-confidence secret patterns, Python syntax, bare except, dynamic execution, and subprocess shell=True.
- Repository operating contract in BUDDY.md.

## Deliberately not enabled

- No OpenAI or xAI API calls. The supplied sample endpoints were not valid API endpoints and model calls are not needed for deterministic work.
- No autonomous mission reasoning. Without an explicitly configured reasoning adapter, missions are reported as PLANNED_NOT_EXECUTED.
- No FIM inference. A local model must first prove exact architecture/checkpoint/tokenizer compatibility and pass real completion-quality tests; a 45M target record or adapter file alone is not proof.
- No MCP server is auto-launched. Server commands and tool permissions require an owner-reviewed registry and separate integration tests.
- No GitHub issue/PR writes, branch pushes, review approvals, or auto-merges. A safe publisher must be isolated from untrusted PR execution and must validate exact head SHA and diff positions.
- No workflow with write credentials executes code from a PR branch.

## Security model

The editor defaults to write roots under buddy/, tests/, docs/, and BUDDY.md. Protected paths are separately blocked. Expanding write roots is an explicit configuration change requiring review. The terminal accepts only read/test/lint argv prefixes and never invokes a shell. These controls reduce risk but are not an OS/container sandbox; hostile code still requires an isolated, network-restricted worker with CPU, memory, filesystem, and process limits.

The SQLite hash chain is tamper-evident for ordinary append operations but is not a cryptographic signature or external immutable ledger. It must not be represented as a signed certification receipt.

## Next gated phases

1. Add an owner-managed MCP registry and protocol conformance tests.
2. Integrate the existing local model runtime through an explicit FIM adapter only after checkpoint compatibility is proven.
3. Add a reasoning-provider interface with optional local teacher adapters and strict redaction/budget controls.
4. Add a read-only GitHub mission adapter for issue/PR context, exact-SHA planning, and evidence retrieval.
5. Add a separate least-privilege publisher for comments and PR creation. It must not share credentials with code execution.
6. Add benchmark fixtures with seeded defects and human-adjudicated findings to measure precision, recall, false positives, fix acceptance, latency, and resource cost.

## Production readiness boundary

The new modules require repository CI, security review, sandbox validation, and integration evidence. No production-ready claim is made by this PR. No deployment is triggered.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [shared/buddy-role-engine-contract.ts](shared/buddy-role-engine-contract.ts)
- [tools/buddy_bootcamp_engine.py](tools/buddy_bootcamp_engine.py)
- [tools/buddy_learning_income_engine.py](tools/buddy_learning_income_engine.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_buddy_learning_income_engine.py](tests/test_buddy_learning_income_engine.py)
